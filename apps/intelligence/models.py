"""Intelligence models: generated documents, impact reports, chat and agent runs."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class GeneratedDocument(models.Model):
    """Markdown documentation generated for a snapshot scope."""

    class Scope(models.TextChoices):
        PROJECT = "project", "Project overview"
        FILE = "file", "File"
        SYMBOL = "symbol", "Symbol"
        API = "api", "API reference"

    class Status(models.TextChoices):
        GENERATING = "generating", "Generating"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="documents"
    )
    scope = models.CharField(
        max_length=500,
        help_text="project | file:<path> | symbol:<qualified name> | api",
    )
    scope_label = models.CharField(max_length=300)
    title = models.CharField(max_length=300)
    markdown = models.TextField(blank=True)
    citations = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.READY, db_index=True
    )
    deterministic = models.BooleanField(
        default=True,
        help_text="True when produced without an external LLM provider.",
    )
    agent = models.CharField(max_length=64, default="documentation")
    error_summary = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="generated_documents",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scope"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "scope"], name="unique_document_per_scope"
            )
        ]
        indexes = [models.Index(fields=["snapshot", "status"])]

    def __str__(self) -> str:
        return f"{self.title} ({self.scope})"


class ImpactReport(models.Model):
    """Saved result of a change impact analysis run."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="impact_reports"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="impact_reports",
    )
    target_kind = models.CharField(max_length=16)  # file | symbol
    target_key = models.CharField(max_length=500)  # path or qualified name
    target_label = models.CharField(max_length=300, blank=True)
    proposed_change = models.TextField()
    findings = models.JSONField(default=dict, blank=True)
    citations = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.RUNNING, db_index=True
    )
    deterministic = models.BooleanField(default=True)
    error_summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["snapshot", "-created_at"])]

    def __str__(self) -> str:
        return f"Impact: {self.target_label or self.target_key}"


class ChatSession(models.Model):
    """A bounded conversation scoped to one user, project and snapshot."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="chat_sessions"
    )
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="chat_sessions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chat_sessions",
    )
    title = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["project", "user", "-updated_at"])]

    def __str__(self) -> str:
        return self.title or f"Session {str(self.pk)[:8]}"


class ChatMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    class Status(models.TextChoices):
        OK = "ok", "Answered"
        INSUFFICIENT = "insufficient_evidence", "Insufficient evidence"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ChatSession, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.OK
    )
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["session", "created_at"])]

    def __str__(self) -> str:
        return f"{self.role}: {self.content[:60]}"


class AgentRun(models.Model):
    """Audit record of one agent execution."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="agent_runs"
    )
    agent = models.CharField(max_length=64, db_index=True)
    task_type = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.RUNNING, db_index=True
    )
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    error_summary = models.TextField(blank=True)
    provider = models.CharField(max_length=64, blank=True)
    model = models.CharField(max_length=120, blank=True)
    deterministic = models.BooleanField(default=True)
    input_summary = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="agent_runs",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["snapshot", "agent", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.agent} · {self.status} · {self.created_at:%H:%M:%S}"
