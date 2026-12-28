"""Organizational memory: project decisions with provenance and status."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class MemoryEntry(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="memory_entries"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memory_entries",
    )
    title = models.CharField(max_length=200)
    decision = models.TextField()
    rationale = models.TextField(blank=True)
    alternatives = models.TextField(blank=True)
    tags = models.CharField(
        max_length=300, blank=True, help_text="Comma separated tags"
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["project", "status", "-updated_at"])]

    def __str__(self) -> str:
        return self.title

    @property
    def tag_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    @property
    def summary(self) -> str:
        return self.decision.strip().splitlines()[0][:180] if self.decision.strip() else ""
