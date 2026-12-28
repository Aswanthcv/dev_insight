"""Shared helpers: fixture archives, project creation and agent invocation."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile

FIXTURE_ROOT = Path(__file__).resolve().parent.parent / "fixtures" / "demo_project"


def build_zip(entries: dict[str, bytes]) -> bytes:
    """Build an in-memory ZIP from ``{archive path: content}``."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def demo_entries() -> dict[str, bytes]:
    """Every file in the demo fixture, keyed by its archive path."""
    entries: dict[str, bytes] = {}
    for path in sorted(FIXTURE_ROOT.rglob("*")):
        if path.is_file():
            entries[path.relative_to(FIXTURE_ROOT).as_posix()] = path.read_bytes()
    return entries


def demo_zip() -> bytes:
    return build_zip(demo_entries())


def zip_upload(name: str = "demo.zip", payload: bytes | None = None) -> SimpleUploadedFile:
    return SimpleUploadedFile(
        name, payload if payload is not None else demo_zip(),
        content_type="application/zip",
    )


def create_project(user, name: str = "billing-service", run: bool = True):
    """Create a project from the demo fixture and (by default) ingest it."""
    from apps.projects.services import project_service

    project, job = project_service.create_project(
        user,
        {
            "name": name,
            "description": "Demo fixture",
            "source_type": "zip",
            "archive": zip_upload(),
        },
    )
    if run:
        run_project_ingestion(job)
    project.refresh_from_db()
    job.refresh_from_db()
    return project, job


def run_project_ingestion(job) -> None:
    """Execute an ingestion job synchronously (the eager dev path)."""
    from apps.ingestion.services.pipeline import run_ingestion_job

    run_ingestion_job(str(job.pk))


def make_user(username: str = "alice", password: str = "s3cure-passw0rd"):
    from django.contrib.auth.models import User

    return User.objects.create_user(
        username=username, password=password, email=f"{username}@example.com"
    )
