"""Ownership helpers — every project resource is scoped to its owner."""
from __future__ import annotations

import uuid

from django.http import Http404

from ..models import Project, Snapshot


def get_owned_project(project_id, user) -> Project:
    """Return the project or raise 404 (never leak existence across owners)."""
    if not getattr(user, "is_authenticated", False):
        raise Http404("Project not found")
    try:
        pk = uuid.UUID(str(project_id))
    except (ValueError, TypeError, AttributeError):
        raise Http404("Project not found")
    try:
        return Project.objects.get(pk=pk, owner=user)
    except Project.DoesNotExist:
        raise Http404("Project not found")


def get_owned_snapshot(project: Project, snapshot_id) -> Snapshot:
    """Return a snapshot belonging to the given project or raise 404."""
    if snapshot_id in (None, "", "active"):
        if project.active_snapshot_id is None:
            raise Http404("Snapshot not found")
        return project.active_snapshot
    try:
        pk = uuid.UUID(str(snapshot_id))
    except (ValueError, TypeError, AttributeError):
        raise Http404("Snapshot not found")
    try:
        return project.snapshots.get(pk=pk)
    except Snapshot.DoesNotExist:
        raise Http404("Snapshot not found")
