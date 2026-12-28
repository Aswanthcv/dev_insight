"""UI preview views.

The preview renders the design foundation and the complete Phase 2–4 workspace
screens with clearly labelled sample data. It never authenticates, queries
project models or writes to the database. Access is controlled by
``settings.DEMO_UI_ENABLED`` (on by default only while ``DEBUG`` is true).
"""
from __future__ import annotations

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from .phase3_model import architecture_context, explorer_context, twin_context
from .phase4_model import (
    chat_context,
    documentation_context,
    impact_context,
    memory_context,
)
from .sample_data import (
    ICON_NAMES,
    NAV_GROUPS,
    PROJECT_BY_ID,
    SAMPLE_PROJECTS,
    SAMPLE_USER,
    SCREENS,
    SECTION_ORDER,
    WORKSPACES,
)

# The phase whose screens are fully designed in the preview.
DEMO_PHASE = 4


def _ensure_enabled() -> None:
    if not getattr(settings, "DEMO_UI_ENABLED", False):
        raise Http404("Not found.")


def _screen_url(sample_id: str, section: str) -> str:
    return reverse(
        "demo:screen", kwargs={"sample_id": sample_id, "section": section}
    )


def _with_section_urls(sample_id: str, links: list[dict]) -> list[dict]:
    items = []
    for link in links:
        item = dict(link)
        item["url"] = _screen_url(sample_id, link["section"])
        items.append(item)
    return items


def _projects_with_urls(section: str) -> list[dict]:
    projects = []
    for project in SAMPLE_PROJECTS:
        item = dict(project)
        item["url"] = _screen_url(project["id"], section)
        projects.append(item)
    return projects


def _base_context(
    *,
    active_nav: str,
    current_project: dict | None = None,
    active_section: str = "overview",
    breadcrumbs: list[dict] | None = None,
) -> dict:
    return {
        "active_nav": active_nav,
        "active_section": active_section,
        "current_project": current_project,
        "demo_projects": _projects_with_urls(active_section),
        "demo_user": SAMPLE_USER,
        "demo_nav_groups": NAV_GROUPS,
        "demo_screens": SCREENS,
        "breadcrumbs": breadcrumbs or [],
        "demo_root_url": reverse("demo:projects"),
        "demo_add_project_url": reverse("demo:add-project"),
        "demo_styleguide_url": reverse("demo:styleguide"),
        "demo_phase": DEMO_PHASE,
        "demo_icons": ICON_NAMES,
    }


def _add_project_sources(max_upload_mb: int, max_files: int) -> list[dict]:
    file_limit = f"{max_files:,}"
    return [
        {
            "key": "zip",
            "label": "ZIP archive",
            "icon": "upload",
            "tone": "coral",
            "summary": f".zip only · up to {max_upload_mb} MB",
            "panel_title": "Upload a ZIP archive",
            "panel_desc": (
                f"Choose a project archive up to {max_upload_mb} MB compressed. "
                "It is validated before extraction."
            ),
            "rules": [
                "Only .zip archives are accepted.",
                f"Maximum {max_upload_mb} MB compressed and {file_limit} files.",
                "Path traversal, symlinks and secret files are rejected.",
            ],
        },
        {
            "key": "directory",
            "label": "Folder upload",
            "icon": "folder",
            "tone": "amber",
            "summary": f"Folder picker · up to {file_limit} files",
            "panel_title": "Choose a project folder",
            "panel_desc": (
                "Pick a folder in your browser. The server re-archives it with "
                "the same checks as a ZIP upload."
            ),
            "rules": [
                "Select the project folder directly in your browser.",
                f"Up to {file_limit} files from the selected folder are accepted.",
                "The server applies the same safety checks as a ZIP archive.",
            ],
        },
        {
            "key": "github",
            "label": "GitHub repository",
            "icon": "github",
            "tone": "violet",
            "summary": "Public HTTPS repository",
            "panel_title": "Point at a GitHub repository",
            "panel_desc": (
                "Paste a public repository URL. DevInsight clones it server-side "
                "using credentials from the environment, never the browser."
            ),
            "rules": [
                "HTTPS only, shaped https://github.com/owner/repo.",
                "No credentials, custom ports, query strings or fragments.",
                "Only repositories on github.com are supported.",
            ],
        },
    ]


def _add_project_steps() -> list[dict]:
    return [
        {
            "title": "Validate and stage",
            "text": (
                "The archive, folder or repository is checked for archive limits, "
                "unsafe paths, symlinks and secret files, then staged."
            ),
        },
        {
            "title": "Parse the repository",
            "text": (
                "Files are enumerated and classified; Python and JavaScript are "
                "parsed for symbols, imports and calls."
            ),
        },
        {
            "title": "Build the Digital Twin",
            "text": (
                "References resolve into a dependency graph, code is chunked and "
                "semantic embeddings are indexed."
            ),
        },
        {
            "title": "Activate a snapshot",
            "text": (
                "The new snapshot goes live atomically — the previous snapshot "
                "stays available until then."
            ),
        },
    ]


@require_safe
def projects(request):
    """Preview hub: choose a sample project or open the UI kit."""
    _ensure_enabled()
    projects_with_urls = _projects_with_urls("overview")
    featured = next((p for p in projects_with_urls if p["is_featured"]), None)
    screen_list = []
    for key in SECTION_ORDER:
        item = {
            "key": key,
            "title": SCREENS[key]["title"],
            "icon": SCREENS[key]["icon"],
            "phase": SCREENS[key]["phase"],
            "description": SCREENS[key]["description"],
            "url": _screen_url("billing-service", key),
        }
        item["is_built"] = SCREENS[key]["phase"] <= DEMO_PHASE
        screen_list.append(item)
    built_count = sum(1 for item in screen_list if item["is_built"])
    context = _base_context(
        active_nav="projects",
        breadcrumbs=[
            {"label": "Projects", "url": reverse("demo:projects")},
            {"label": "Projects"},
        ],
    )
    context.update(
        {
            "projects": projects_with_urls,
            "featured": featured,
            "screen_count": len(SECTION_ORDER),
            "screen_list": screen_list,
            "built_count": built_count,
            "preview_count": len(screen_list) - built_count,
        }
    )
    return render(request, "demo/projects.html", context)


@require_safe
def add_project(request):
    """Read-only walkthrough of the live Add project form and accepted sources."""
    _ensure_enabled()
    max_upload_mb = max(1, settings.INGEST_MAX_UPLOAD_BYTES // (1024 * 1024))
    max_files = settings.INGEST_MAX_FILES
    context = _base_context(
        active_nav="add-project",
        breadcrumbs=[
            {"label": "Projects", "url": reverse("demo:projects")},
            {"label": "Add project"},
        ],
    )
    context.update(
        {
            "add_sources": _add_project_sources(max_upload_mb, max_files),
            "pipeline_steps": _add_project_steps(),
            "max_upload_mb": max_upload_mb,
            "max_files": max_files,
            "sample_overview_url": _screen_url("billing-service", "overview"),
        }
    )
    return render(request, "demo/add_project.html", context)


@require_safe
def styleguide(request):
    """Internal component gallery for reviewing the design foundation."""
    _ensure_enabled()
    context = _base_context(
        active_nav="ui",
        breadcrumbs=[
            {"label": "Projects", "url": reverse("demo:projects")},
            {"label": "Design system"},
        ],
    )
    context.update({"component_count": 18})
    return render(request, "demo/ui.html", context)


@require_safe
def screen(request, sample_id: str, section: str):
    """Project workspace screen: a full sample-data screen for every module.

    Phase 2 rendered Overview and Project settings, Phase 3 added Explorer, the
    Digital twin and Architecture, and Phase 4 completes Documentation, Change
    impact, Ask repository and Memory for the sample lifecycle states.
    """
    _ensure_enabled()
    project = PROJECT_BY_ID.get(sample_id)
    if project is None or section not in SCREENS:
        raise Http404("Unknown screen.")

    screen_data = dict(SCREENS[section])
    index = SECTION_ORDER.index(section)
    previous_key = SECTION_ORDER[index - 1] if index > 0 else None
    next_key = SECTION_ORDER[index + 1] if index < len(SECTION_ORDER) - 1 else None

    def neighbour(key: str | None) -> dict | None:
        if key is None:
            return None
        item = dict(SCREENS[key])
        item["key"] = key
        item["url"] = _screen_url(sample_id, key)
        return item

    overview_url = _screen_url(sample_id, "overview")
    screen_urls = {
        "overview": overview_url,
        "explorer": _screen_url(sample_id, "explorer"),
        "twin": _screen_url(sample_id, "twin"),
        "architecture": _screen_url(sample_id, "architecture"),
        "settings": _screen_url(sample_id, "settings"),
        "documentation": _screen_url(sample_id, "documentation"),
        "impact": _screen_url(sample_id, "impact"),
        "chat": _screen_url(sample_id, "chat"),
        "memory": _screen_url(sample_id, "memory"),
    }
    workspace = WORKSPACES[sample_id]
    overview = dict(workspace["overview"])
    if overview.get("quick_links"):
        overview["quick_links"] = _with_section_urls(
            sample_id, overview["quick_links"]
        )
    settings_data = dict(workspace["settings"])
    failed_job = next(
        (job for job in settings_data.get("jobs", []) if job.get("failed")),
        None,
    )

    context = _base_context(
        active_nav=section,
        current_project=project,
        active_section=section,
        breadcrumbs=[
            {"label": "Projects", "url": reverse("demo:projects")},
            {"label": project["name"], "url": overview_url},
            {"label": screen_data["title"]},
        ],
    )
    context.update(
        {
            "screen": screen_data,
            "section": section,
            "project": project,
            "previous_screen": neighbour(previous_key),
            "next_screen": neighbour(next_key),
            "demo_projects": _projects_with_urls(section),
            "workspace": workspace,
            "overview": overview,
            "settings": settings_data,
            "failed_job": failed_job,
            "overview_url": overview_url,
            "settings_url": screen_urls["settings"],
            "chat_url": screen_urls["chat"],
            "explorer_url": screen_urls["explorer"],
            "twin_url": screen_urls["twin"],
            "architecture_url": screen_urls["architecture"],
            "documentation_url": screen_urls["documentation"],
            "impact_url": screen_urls["impact"],
            "memory_url": screen_urls["memory"],
        }
    )

    if section == "overview":
        template = "demo/screens/overview.html"
    elif section == "settings":
        template = "demo/screens/settings.html"
    elif section == "explorer":
        context["explorer"] = explorer_context(sample_id, screen_urls)
        template = "demo/screens/explorer.html"
    elif section == "twin":
        context["twin"] = twin_context(sample_id, screen_urls)
        template = "demo/screens/twin.html"
    elif section == "architecture":
        context["architecture"] = architecture_context(sample_id, screen_urls)
        template = "demo/screens/architecture.html"
    elif section == "documentation":
        context["documentation"] = documentation_context(sample_id, screen_urls)
        template = "demo/screens/documentation.html"
    elif section == "impact":
        context["impact"] = impact_context(sample_id, screen_urls)
        template = "demo/screens/impact.html"
    elif section == "chat":
        context["chat"] = chat_context(sample_id, screen_urls)
        template = "demo/screens/chat.html"
    elif section == "memory":
        context["memory"] = memory_context(sample_id, screen_urls)
        template = "demo/screens/memory.html"
    else:
        template = "demo/screen.html"
    return render(request, template, context)
