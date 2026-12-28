"""Template context: workspace navigation data."""
from __future__ import annotations

from .models import Project
from .presentation import (
    initials_for,
    project_status_class,
    project_status_label,
    snapshot_label,
)

# Sidebar navigation for the workspace shell. ``route`` is resolved in the
# template with the current project id so the shell never hard-codes URLs.
WORKSPACE_NAV_GROUPS = [
    {
        "label": "Workspace",
        "tone": "coral",
        "items": [
            {"section": "overview", "label": "Overview", "icon": "layout-grid", "tone": "coral", "route": "dashboard:overview"},
            {"section": "explorer", "label": "Explorer", "icon": "folder-tree", "tone": "amber", "route": "digital_twin:explorer"},
            {"section": "twin", "label": "Digital twin", "icon": "network", "tone": "teal", "route": "digital_twin:twin"},
            {"section": "architecture", "label": "Architecture", "icon": "blocks", "tone": "violet", "route": "digital_twin:architecture"},
        ],
    },
    {
        "label": "Intelligence",
        "tone": "violet",
        "items": [
            {"section": "documentation", "label": "Documentation", "icon": "file-text", "tone": "pink", "route": "intelligence:documentation"},
            {"section": "impact", "label": "Change impact", "icon": "git-branch", "tone": "coral", "route": "intelligence:impact"},
            {"section": "chat", "label": "Ask repository", "icon": "message-square", "tone": "blue", "route": "intelligence:chat"},
        ],
    },
    {
        "label": "Knowledge",
        "tone": "amber",
        "items": [
            {"section": "memory", "label": "Memory", "icon": "bookmark", "tone": "amber", "route": "memory:list"},
        ],
    },
    {
        "label": "Manage",
        "tone": "teal",
        "items": [
            {"section": "settings", "label": "Project settings", "icon": "sliders", "tone": "teal", "route": "projects:settings"},
        ],
    },
]


def workspace(request):
    """Expose the user's projects and the active project to every template."""
    context = {
        "workspace_projects": [],
        "workspace_nav_groups": WORKSPACE_NAV_GROUPS,
        "current_project": None,
        "workspace_user": None,
    }
    # The /demo/ preview renders sample data only; never mix live projects into it.
    resolver = getattr(request, "resolver_match", None)
    if resolver is not None and resolver.namespace == "demo":
        return context

    user = getattr(request, "user", None)
    if not (user and user.is_authenticated):
        return context

    display_name = (user.get_full_name() or "").strip() or user.username
    context["workspace_user"] = {
        "name": display_name,
        "username": user.username,
        "initials": initials_for(display_name),
    }

    projects = []
    rows = (
        user.projects.order_by("name")
        .values("id", "name", "status", "active_snapshot__revision")[:100]
    )
    for row in rows:
        revision = row["active_snapshot__revision"]
        projects.append(
            {
                "id": row["id"],
                "name": row["name"],
                "status": row["status"],
                "initials": initials_for(row["name"]),
                "status_label": project_status_label(row["status"]),
                "status_class": project_status_class(row["status"]),
                "snapshot": (
                    f"Revision {revision}" if revision else "No snapshot yet"
                ),
            }
        )
    context["workspace_projects"] = projects

    project_id = resolver.kwargs.get("project_id") if resolver else None
    if project_id is not None:
        project = (
            Project.objects.filter(pk=project_id, owner=user)
            .select_related("active_snapshot")
            .first()
        )
        if project is not None:
            # Presentation-only labels attached for the shell templates.
            project.initials = initials_for(project.name)
            project.snapshot = snapshot_label(project)
            project.status_label = project_status_label(project.status)
            project.status_class = project_status_class(project.status)
        context["current_project"] = project
    return context
