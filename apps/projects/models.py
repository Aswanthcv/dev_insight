"""Project lifecycle models: projects, versioned snapshots and ingestion jobs."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Project(TimeStampedModel):
    """A software project owned by a single user."""

    class SourceType(models.TextChoices):
        ZIP = "zip", "ZIP archive"
        DIRECTORY = "directory", "Folder upload"
        GITHUB = "github", "GitHub repository"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="projects",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=16, choices=SourceType.choices)
    source_url = models.URLField(blank=True, max_length=500)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    active_snapshot = models.ForeignKey(
        "Snapshot",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["owner", "-updated_at"])]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self, section: str = "overview") -> str:
        """Canonical URL for one of the dashboard sections."""
        return f"/projects/{self.pk}/{section}/"

    @property
    def is_ready(self) -> bool:
        return self.status == self.Status.READY and self.active_snapshot_id is not None


class Snapshot(models.Model):
    """Immutable analysis result set for a project at a point in time."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="snapshots"
    )
    revision = models.PositiveIntegerField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    parser_version = models.CharField(max_length=16, blank=True)
    metrics = models.JSONField(default=dict, blank=True)
    limitations = models.JSONField(default=list, blank=True)
    error_summary = models.TextField(blank=True)
    embedding_model = models.CharField(max_length=200, blank=True)
    embedding_provider = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-revision"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "revision"], name="unique_snapshot_revision"
            )
        ]
        indexes = [models.Index(fields=["project", "status"])]

    def __str__(self) -> str:
        return f"{self.project.name} rev{self.revision}"

    @property
    def vector_collection(self) -> str:
        """Server-generated vector collection identifier for this snapshot."""
        return f"di_snap_{self.id.hex}"


class IngestionJob(models.Model):
    """Tracks one ingestion run with real stage progress and errors."""

    class Stage(models.TextChoices):
        QUEUED = "queued", "Queued"
        STAGING = "staging", "Staging input"
        ENUMERATING = "enumerating", "Enumerating files"
        PARSING = "parsing", "Parsing source"
        RESOLVING = "resolving", "Resolving references"
        GRAPH = "graph", "Building graph"
        CHUNKING = "chunking", "Chunking code"
        EMBEDDING = "embedding", "Computing embeddings"
        INDEXING = "indexing", "Indexing vectors"
        ACTIVATING = "activating", "Activating snapshot"
        DONE = "done", "Complete"
        FAILED = "failed", "Failed"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="jobs"
    )
    snapshot = models.ForeignKey(
        Snapshot, on_delete=models.CASCADE, related_name="jobs"
    )
    stage = models.CharField(
        max_length=16, choices=Stage.choices, default=Stage.QUEUED, db_index=True
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.QUEUED, db_index=True
    )
    progress = models.PositiveSmallIntegerField(default=0)
    message = models.CharField(max_length=255, blank=True)
    error_summary = models.TextField(blank=True)
    attempts = models.PositiveSmallIntegerField(default=1)
    is_reindex = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["project", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.project.name} · {self.stage} ({self.progress}%)"

    @property
    def stage_choices(self) -> list[tuple[str, str]]:
        """Stage list for templates (Django would try to call the enum class)."""
        return list(self.Stage.choices)

    @property
    def is_terminal(self) -> bool:
        return self.status in (self.Status.SUCCEEDED, self.Status.FAILED)

    @property
    def can_retry(self) -> bool:
        return self.status == self.Status.FAILED

    @property
    def active(self) -> bool:
        return self.status in (self.Status.QUEUED, self.Status.RUNNING)


class CleanupRecord(models.Model):
    """Tracked cleanup failure for retryable deletion of derived data."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The owning project may already be deleted, so this is a raw UUID and the
    # owner is retained separately to keep orphaned cleanup reachable.
    project_id = models.UUIDField(db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cleanup_records",
    )
    collection = models.CharField(max_length=120, blank=True)
    target = models.CharField(
        max_length=16,
        choices=[("database", "Database"), ("storage", "Storage"), ("vector", "Vectors")],
    )
    error = models.TextField()
    resolved = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.target} cleanup failed for {self.project_id}"
