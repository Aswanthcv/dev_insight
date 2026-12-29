"""Project lifecycle services: creation, re-indexing and deletion."""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..models import IngestionJob, Project, Snapshot
from .fsutil import rmtree_force
from .ingest_source import (
    IngestionValidationError,
    clear_staging,
    validate_directory_upload,
    validate_github_url,
    validate_zip_archive,
)

logger = logging.getLogger("devinsight.projects")


class ProjectLifecycleError(Exception):
    """Business-rule violation during project lifecycle operations."""


def create_project(user, cleaned: dict) -> tuple[Project, IngestionJob]:
    """Create project + first snapshot + ingestion job from validated input.

    Staging/validation errors raise ``IngestionValidationError`` before any
    database row is written.
    """
    project_id = uuid.uuid4()
    source_type = cleaned["source_type"]
    source_url = ""
    warnings: list[str] = []

    try:
        if source_type == Project.SourceType.ZIP:
            staged = validate_zip_archive(project_id, cleaned["archive"])
            warnings = staged.warnings
        elif source_type == Project.SourceType.DIRECTORY:
            staged = validate_directory_upload(
                project_id,
                cleaned["directory_files"],
                cleaned.get("directory_paths"),
            )
            warnings = staged.warnings
        else:
            source_url = validate_github_url(cleaned.get("github_url", ""))

        with transaction.atomic():
            project = Project.objects.create(
                id=project_id,
                owner=user,
                name=cleaned["name"],
                description=cleaned.get("description", "").strip(),
                source_type=source_type,
                source_url=source_url,
                status=Project.Status.QUEUED,
            )
            snapshot = Snapshot.objects.create(
                project=project,
                revision=1,
                status=Snapshot.Status.PENDING,
                parser_version=settings.PARSER_VERSION,
            )
            job = IngestionJob.objects.create(
                project=project,
                snapshot=snapshot,
                status=IngestionJob.Status.QUEUED,
                stage=IngestionJob.Stage.QUEUED,
                message=("Input validated. " + " ".join(warnings)).strip(),
            )
    except Exception:
        # Staged bytes must not outlive a failed creation (including rejected
        # archives or folder paths caught during validation).
        clear_staging(project_id)
        raise

    return project, job


def start_reindex(project: Project) -> IngestionJob:
    """Queue a new snapshot revision, preserving the current active snapshot."""
    if project.jobs.filter(
        status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING]
    ).exists():
        raise ProjectLifecycleError(
            "An ingestion job is already running for this project."
        )
    next_revision = (project.snapshots.order_by("-revision")
                     .values_list("revision", flat=True).first() or 0) + 1
    snapshot = Snapshot.objects.create(
        project=project,
        revision=next_revision,
        status=Snapshot.Status.PENDING,
        parser_version=settings.PARSER_VERSION,
    )
    job = IngestionJob.objects.create(
        project=project,
        snapshot=snapshot,
        status=IngestionJob.Status.QUEUED,
        stage=IngestionJob.Stage.QUEUED,
        is_reindex=True,
        message="Re-index queued.",
    )
    project.status = Project.Status.PROCESSING
    project.save(update_fields=["status", "updated_at"])
    return job


def retry_job(job: IngestionJob) -> IngestionJob:
    """Re-queue a failed job (same snapshot, derived data reset by the task)."""
    if not job.can_retry:
        raise ProjectLifecycleError("Only failed jobs can be retried.")
    if job.project.jobs.filter(
        status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING]
    ).exclude(pk=job.pk).exists():
        raise ProjectLifecycleError("Another job is already running for this project.")
    job.status = IngestionJob.Status.QUEUED
    job.stage = IngestionJob.Stage.QUEUED
    job.progress = 0
    job.error_summary = ""
    job.message = "Retry queued."
    job.attempts += 1
    job.started_at = None
    job.finished_at = None
    job.save(
        update_fields=[
            "status", "stage", "progress", "error_summary", "message",
            "attempts", "started_at", "finished_at",
        ]
    )
    return job


def expire_stale_jobs(project: Project | None = None) -> int:
    """Mark jobs that died with the process as failed (crash recovery)."""
    cutoff = timezone.now() - timezone.timedelta(seconds=settings.INGEST_JOB_TIMEOUT)
    qs = IngestionJob.objects.filter(
        status=IngestionJob.Status.RUNNING, started_at__lt=cutoff
    )
    if project is not None:
        qs = qs.filter(project=project)
    count = 0
    for job in qs:
        job.status = IngestionJob.Status.FAILED
        job.stage = IngestionJob.Stage.FAILED
        job.error_summary = "Job timed out or the worker stopped unexpectedly."
        job.finished_at = timezone.now()
        job.save(
            update_fields=[
                "status", "stage", "error_summary", "finished_at", "updated_at",
            ]
        )
        _restore_project_status(job.project)
        count += 1
    return count


def _restore_project_status(project: Project) -> None:
    if project.active_snapshot_id is not None:
        project.status = Project.Status.READY
    else:
        project.status = Project.Status.FAILED
    project.save(update_fields=["status", "updated_at"])


def delete_project(project: Project) -> list[str]:
    """Delete a project and everything derived from it.

    Database rows are removed first (cascade), then stored source files and
    vector collections. Any failure is recorded in ``CleanupRecord`` so it can
    be retried; the function returns a list of human-readable errors.
    """
    from apps.digital_twin.models import SourceFile  # noqa: F401  (cascade scope)

    project_id = project.pk
    owner_id = project.owner_id
    snapshot_ids = list(project.snapshots.values_list("id", flat=True))

    try:
        with transaction.atomic():
            project.delete()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Database deletion failed for %s", project_id)
        _record_cleanup_failure(
            project_id, None, "database", str(exc), owner_id=owner_id
        )
        return [f"Database deletion failed: {exc}"]

    return _cleanup_derived_resources(project_id, snapshot_ids, owner_id)


def _cleanup_derived_resources(project_id, snapshot_ids: list,
                               owner_id) -> list[str]:
    """Remove stored files and vector collections for a deleted project."""
    storage_path = Path(settings.PRIVATE_ROOT) / "projects" / str(project_id)
    staging_path = Path(settings.PRIVATE_ROOT) / "_staging" / str(project_id)
    errors: list[str] = []

    for path in (storage_path, staging_path):
        try:
            if path.exists():
                rmtree_force(path)
        except OSError as exc:
            logger.warning("Storage cleanup failed for %s: %s", path, exc)
            _record_cleanup_failure(
                project_id, None, "storage", str(exc), owner_id=owner_id
            )
            errors.append(f"Could not fully remove stored files: {exc}")

    for sid in snapshot_ids:
        collection = f"di_snap_{sid.hex}"
        try:
            from apps.intelligence.vector_store import get_vector_store

            get_vector_store().delete_collection(collection)
        except Exception as exc:
            logger.warning("Vector cleanup failed for %s: %s", collection, exc)
            _record_cleanup_failure(
                project_id, collection, "vector", str(exc), owner_id=owner_id
            )
            errors.append(f"Could not fully remove vectors: {exc}")

    return errors


def retry_cleanup_record(record) -> list[str]:
    """Retry one tracked cleanup failure; returns remaining error messages."""
    from ..models import CleanupRecord, Project, Snapshot

    if record.resolved:
        return []

    record.attempts += 1
    owner_id = record.owner_id
    project = Project.objects.filter(pk=record.project_id).only("owner_id").first()
    if owner_id is None and project is not None:
        owner_id = project.owner_id

    errors: list[str] = []
    if record.target == "database":
        snapshot_ids = list(
            Snapshot.objects.filter(project_id=record.project_id).values_list(
                "id", flat=True
            )
        )
        try:
            with transaction.atomic():
                Project.objects.filter(pk=record.project_id).delete()
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Database deletion retry failed for %s", record.project_id)
            errors.append(f"Database deletion failed: {exc}")
        else:
            # The database row is gone. Any remaining storage/vector failure
            # creates its own trackable record, so this one is resolved.
            _cleanup_derived_resources(record.project_id, snapshot_ids, owner_id)
    elif record.target == "storage":
        for path in (
            Path(settings.PRIVATE_ROOT) / "projects" / str(record.project_id),
            Path(settings.PRIVATE_ROOT) / "_staging" / str(record.project_id),
        ):
            try:
                if path.exists():
                    rmtree_force(path)
            except OSError as exc:
                errors.append(f"Could not fully remove stored files: {exc}")
    elif record.target == "vector":
        collection = (record.collection or "").strip()
        if not collection:
            errors.append("No vector collection was recorded for this cleanup.")
        else:
            try:
                from apps.intelligence.vector_store import get_vector_store

                get_vector_store().delete_collection(collection)
            except Exception as exc:
                errors.append(f"Could not fully remove vectors: {exc}")
    else:
        errors.append(f"Unknown cleanup target: {record.target}")

    if errors:
        record.error = "; ".join(errors)[:1000]
        record.save(update_fields=["attempts", "error"])
    else:
        record.resolved = True
        record.resolved_at = timezone.now()
        record.save(update_fields=["attempts", "resolved", "resolved_at"])
    return errors


def _record_cleanup_failure(project_id, collection: str | None, target: str,
                            error: str, owner_id=None) -> None:
    """Track a cleanup failure without ever breaking the deletion itself.

    ``CleanupRecord.collection`` is NOT NULL (blank means "not collection
    specific"), so a ``None`` used to raise ``IntegrityError`` at the worst
    moment: after the project rows were gone, turning a partial cleanup into a
    500 with no record of what was left behind.
    """
    from ..models import CleanupRecord

    try:
        CleanupRecord.objects.create(
            project_id=project_id,
            owner_id=owner_id,
            collection=collection or "",
            target=target,
            error=error[:1000],
        )
    except Exception:  # pragma: no cover - recording must not propagate
        logger.exception(
            "Could not record %s cleanup failure for %s", target, project_id
        )
