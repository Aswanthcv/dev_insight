"""Presentation adapters for the live workspace UI.

Maps real ``Project``, ``Snapshot``, ``IngestionJob`` and cleanup rows onto the
shape the redesigned Overview and Project settings templates render. Formatting
and status mapping live here so the views stay thin and the templates stay
plain. No business logic or persistence lives in this module.
"""
from __future__ import annotations

import re
from datetime import timedelta

from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils import timezone
from django.utils.timesince import timesince

from .models import IngestionJob, Project, Snapshot

LANGUAGE_LABELS = {
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "markdown": "Markdown",
    "json": "JSON",
    "yaml": "YAML",
    "yml": "YAML",
    "html": "HTML",
    "css": "CSS",
    "scss": "SCSS",
    "sql": "SQL",
    "shell": "Shell",
    "bash": "Shell",
    "dockerfile": "Dockerfile",
    "text": "Text",
    "java": "Java",
    "kotlin": "Kotlin",
    "go": "Go",
    "rust": "Rust",
    "ruby": "Ruby",
    "php": "PHP",
    "c": "C",
    "cpp": "C++",
    "csharp": "C#",
}

PROJECT_STATUS_CLASS = {
    Project.Status.READY: "ok",
    Project.Status.FAILED: "danger",
    Project.Status.PROCESSING: "accent",
    Project.Status.QUEUED: "accent",
    Project.Status.DRAFT: "neutral",
}

PIPELINE_STEPS = (
    (IngestionJob.Stage.STAGING, "staging"),
    (IngestionJob.Stage.ENUMERATING, "enumerating"),
    (IngestionJob.Stage.PARSING, "parsing"),
    (IngestionJob.Stage.RESOLVING, "resolving"),
    (IngestionJob.Stage.CHUNKING, "chunking"),
    (IngestionJob.Stage.EMBEDDING, "embedding"),
    (IngestionJob.Stage.INDEXING, "indexing"),
    (IngestionJob.Stage.ACTIVATING, "activating"),
)

SETUP_STEPS = [
    {
        "icon": "upload",
        "title": "1. Source received",
        "text": (
            "A copy of the source is stored for this project; retries and "
            "re-indexing reuse it. Source code is analysed statically and never "
            "executed."
        ),
    },
    {
        "icon": "network",
        "title": "2. Build the model",
        "text": (
            "Files are enumerated, parsed and linked into a digital twin, then "
            "chunked and indexed for search."
        ),
    },
    {
        "icon": "layers",
        "title": "3. Open the workspace",
        "text": (
            "Overview metrics, explorer, documentation, change impact and "
            "grounded chat switch on for the new snapshot."
        ),
    },
]


# --------------------------------------------------------------------------- #
# Small formatting helpers
# --------------------------------------------------------------------------- #


def initials_for(value: str, fallback: str = "DI") -> str:
    tokens = [token for token in re.split(r"[^A-Za-z0-9]+", value or "") if token]
    if not tokens:
        return fallback
    if len(tokens) == 1:
        return tokens[0][:2].upper()
    return (tokens[0][0] + tokens[1][0]).upper()


def project_section_context(
    project: Project,
    section: str,
    label: str,
    parent: tuple[str, str] | None = None,
) -> dict:
    """Shell context (active nav section + breadcrumbs) for a project page."""
    crumbs = [
        {"label": "Projects", "url": reverse("projects:list")},
        {
            "label": project.name,
            "url": reverse("dashboard:overview", args=[project.pk]),
        },
    ]
    if parent is not None:
        parent_label, parent_route = parent
        crumbs.append(
            {"label": parent_label, "url": reverse(parent_route, args=[project.pk])}
        )
    crumbs.append({"label": label})
    return {"active_section": section, "breadcrumbs": crumbs}


def project_status_class(status: str) -> str:
    return PROJECT_STATUS_CLASS.get(status, "neutral")


def project_status_label(status: str) -> str:
    try:
        return Project.Status(status).label
    except ValueError:
        return (status or "Unknown").replace("_", " ").title()


def snapshot_label(project: Project) -> str:
    if project.active_snapshot_id and project.active_snapshot is not None:
        return f"Revision {project.active_snapshot.revision}"
    return "No snapshot yet"


def language_label(name: str) -> str:
    key = (name or "text").lower()
    return LANGUAGE_LABELS.get(key, key[:1].upper() + key[1:])


def _normalize_ws(value: str) -> str:
    return " ".join((value or "").split())


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    return singular if count == 1 else (plural or f"{singular}s")


def format_when(value) -> str:
    """Compact human timestamp: Today, Yesterday, or 'Dec 27, 19:07'."""
    if value is None:
        return "—"
    local = timezone.localtime(value)
    now = timezone.localtime(timezone.now())
    if local.date() == now.date():
        return f"Today, {local:%H:%M}"
    if local.date() == (now - timedelta(days=1)).date():
        return f"Yesterday, {local:%H:%M}"
    return f"{local:%b} {local.day}, {local:%H:%M}"


def format_timestamp(value) -> str:
    if value is None:
        return "—"
    local = timezone.localtime(value)
    return f"{local:%b} {local.day}, {local.year} · {local:%H:%M}"


def format_ago(value) -> str:
    if value is None:
        return "—"
    now = timezone.now()
    if value > now or (now - value).total_seconds() < 60:
        return "just now"
    return f"{timesince(value, now)} ago"


def _duration_seconds(metrics: dict) -> float | None:
    value = metrics.get("duration_seconds")
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Jobs and pipelines
# --------------------------------------------------------------------------- #


def pipeline_steps(job: IngestionJob) -> list[dict]:
    """Eight real pipeline stages marked done / active / todo for this job."""
    stage = job.stage
    labels = dict(IngestionJob.Stage.choices)
    if job.status == IngestionJob.Status.SUCCEEDED or stage == IngestionJob.Stage.DONE:
        return [
            {"key": key, "label": labels[value], "state": "done"}
            for value, key in PIPELINE_STEPS
        ]
    order = [value for value, _ in PIPELINE_STEPS]
    index = order.index(stage) if stage in order else -1
    steps = []
    for position, (value, key) in enumerate(PIPELINE_STEPS):
        if index < 0:
            state = "todo"
        elif position < index:
            state = "done"
        elif position == index:
            state = "active"
        else:
            state = "todo"
        steps.append({"key": key, "label": labels[value], "state": state})
    return steps


def active_job_view(job: IngestionJob, project: Project) -> dict:
    return {
        "revision": job.snapshot.revision,
        "stage": job.get_stage_display(),
        "progress": job.progress,
        "message": job.message or "Waiting for the pipeline to start.",
        "started": (
            f"Started {format_ago(job.started_at or job.created_at)} · "
            f"attempt {job.attempts}"
        ),
        "steps": pipeline_steps(job),
        "status_url": reverse("projects:job-status", args=[project.pk, job.pk]),
    }


def job_view(
    job: IngestionJob,
    *,
    project: Project,
    active_job_present: bool = False,
) -> dict:
    status_classes = {
        IngestionJob.Status.SUCCEEDED: "ok",
        IngestionJob.Status.FAILED: "danger",
        IngestionJob.Status.RUNNING: "accent",
        IngestionJob.Status.QUEUED: "neutral",
    }
    running = job.status in (
        IngestionJob.Status.QUEUED,
        IngestionJob.Status.RUNNING,
    )
    can_retry_now = job.can_retry and not active_job_present
    return {
        "id": job.pk,
        "revision": job.snapshot.revision,
        "stage": job.get_stage_display(),
        "status": job.get_status_display(),
        "status_raw": job.status,
        "status_class": status_classes.get(job.status, "neutral"),
        "running": running,
        "is_reindex": job.is_reindex,
        "progress": job.progress,
        "message": job.message,
        "finished": format_when(job.finished_at),
        "finished_ago": format_ago(job.finished_at or job.created_at),
        "attempts": job.attempts,
        "failed": job.status == IngestionJob.Status.FAILED,
        "error": _normalize_ws(job.error_summary),
        "can_retry": job.can_retry,
        "can_retry_now": can_retry_now,
        "retry_url": (
            reverse("projects:job-retry", args=[project.pk, job.pk])
            if can_retry_now
            else ""
        ),
        "status_url": reverse("projects:job-status", args=[project.pk, job.pk]),
    }


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #


def _source_fact(project: Project) -> dict:
    if project.source_type == Project.SourceType.GITHUB and project.source_url:
        label = project.source_url.replace("https://", "").replace("http://", "")
        return {"icon": "github", "label": label.rstrip("/")}
    if project.source_type == Project.SourceType.DIRECTORY:
        return {"icon": "upload", "label": f"Folder upload · {project.name}"}
    if project.source_type == Project.SourceType.ZIP:
        return {"icon": "upload", "label": f"ZIP archive · {project.name}"}
    return {"icon": "folder", "label": project.get_source_type_display()}


def _source_value(project: Project) -> str:
    if project.source_type == Project.SourceType.GITHUB and project.source_url:
        return project.source_url.replace("https://", "").replace("http://", "").rstrip("/")
    if project.source_type == Project.SourceType.DIRECTORY:
        return f"{project.name}/ (uploaded copy)"
    if project.source_type == Project.SourceType.ZIP:
        return f"{project.name}.zip (uploaded copy)"
    return "Not connected"


def _source_hint(project: Project) -> str:
    if project.source_type == Project.SourceType.GITHUB:
        return (
            "The source repository is fixed for this project. Add a new project "
            "to connect a different repository."
        )
    return "Re-indexing reuses the stored copy of the uploaded source."


def _metric_cards(metrics: dict) -> list[dict]:
    files = int(metrics.get("files") or 0)
    source_files = int(metrics.get("source_files") or 0)
    documents = int(metrics.get("documents") or 0)
    symbols = int(metrics.get("symbols_total") or 0)
    chunks = int(metrics.get("chunks") or 0)
    nodes = int(metrics.get("graph_nodes") or 0)
    edges = int(metrics.get("graph_edges") or 0)
    dependencies = int(metrics.get("dependencies") or 0)
    unresolved = int(metrics.get("unresolved_references") or 0)
    commit_count = int(metrics.get("commits") or 0)
    components = metrics.get("components")
    duration = _duration_seconds(metrics)

    commit_note = (
        "Captured from the repository's git history."
        if commit_count
        else "No git history captured — the source was not a repository."
    )
    if unresolved:
        dependency_note = (
            f"{dependencies} declared in manifests · {unresolved} unresolved "
            f"{_plural(unresolved, 'reference')} in the graph."
        )
    else:
        dependency_note = (
            f"{dependencies} declared in manifests · no unresolved references."
        )
    components_note = (
        f"Found in {duration:g} seconds of pipeline time."
        if duration is not None
        else "Computed from the relationship graph."
    )

    return [
        {
            "label": "Files",
            "value": str(files),
            "note": (
                f"{source_files} source {_plural(source_files, 'file')} and "
                f"{documents} {_plural(documents, 'document')} were analysed."
            ),
        },
        {
            "label": "Symbols",
            "value": str(symbols),
            "note": (
                f"Functions, classes and constants, indexed across {chunks} chunks."
                if chunks
                else "Parsed from supported source files."
            ),
        },
        {
            "label": "Graph edges",
            "value": str(edges),
            "note": f"Relationships between {nodes} nodes in the digital twin.",
        },
        {
            "label": "Dependencies",
            "value": str(dependencies),
            "note": dependency_note,
            "tone": "warn" if unresolved else "",
        },
        {
            "label": "Commits",
            "value": str(commit_count),
            "note": commit_note,
            "tone": "" if commit_count else "muted",
        },
        {
            "label": "Weak components",
            "value": "—" if components is None else str(components),
            "note": components_note,
        },
    ]


def _language_rows(languages: list[dict]) -> list[dict]:
    items = list(languages or [])
    total = sum(int(item.get("bytes") or 0) for item in items) or 1
    rows = []
    for item in items:
        size = int(item.get("bytes") or 0)
        count = int(item.get("files") or 0)
        share = int(round(size / total * 100))
        if size > 0 and share == 0:
            share = 1
        rows.append(
            {
                "name": language_label(item.get("name", "text")),
                "files": count,
                "bytes": size,
                "share": min(share, 100),
                "meta": (
                    f"{count} {_plural(count, 'file')} · "
                    f"{filesizeformat(size)}"
                ),
            }
        )
    return rows


def _commit_rows(commits: list) -> list[dict]:
    return [
        {
            "sha": commit.sha[:8],
            "subject": commit.subject,
            "author": commit.author or "—",
            "when": format_ago(commit.timestamp),
            "when_exact": format_timestamp(commit.timestamp),
        }
        for commit in commits
    ]


def _snapshot_provenance(snapshot: Snapshot) -> list[dict]:
    metrics = snapshot.metrics or {}
    chunks = int(metrics.get("chunks") or 0)
    model = snapshot.embedding_model or metrics.get("embedding_model") or ""
    dim = metrics.get("embedding_dim")
    embedding_value = "—"
    if model:
        embedding_value = f"{model} · {dim} dimensions" if dim else model
    provider = snapshot.embedding_provider or metrics.get("embedding_provider") or ""
    vector_backend = metrics.get("vector_backend") or ""
    if vector_backend:
        vector_value = f"{vector_backend} · {chunks} chunks"
    elif chunks:
        vector_value = f"{chunks} chunks"
    else:
        vector_value = "—"

    items = [
        {"label": "Active snapshot", "value": f"Revision {snapshot.revision}"},
        {"label": "Parser", "value": snapshot.parser_version or "—", "mono": True},
        {"label": "Embeddings", "value": embedding_value},
    ]
    if provider:
        items.append({"label": "Embedding provider", "value": provider})
    items.extend(
        [
            {"label": "Vector index", "value": vector_value},
            {
                "label": "Completed",
                "value": format_timestamp(snapshot.completed_at),
            },
        ]
    )
    return items


def _quick_links(project: Project, snapshot: Snapshot) -> list[dict]:
    metrics = snapshot.metrics or {}
    revision = snapshot.revision
    files = int(metrics.get("files") or 0)
    symbols = int(metrics.get("symbols_total") or 0)
    edges = int(metrics.get("graph_edges") or 0)
    return [
        {
            "icon": "folder-tree",
            "title": "Explorer",
            "sub": f"{files} {_plural(files, 'file')} in Revision {revision}",
            "url": reverse("digital_twin:explorer", args=[project.pk]),
        },
        {
            "icon": "network",
            "title": "Digital twin",
            "sub": f"{symbols} symbols · {edges} edges",
            "url": reverse("digital_twin:twin", args=[project.pk]),
        },
        {
            "icon": "file-text",
            "title": "Documentation",
            "sub": "Generated documents for this snapshot",
            "url": reverse("intelligence:documentation", args=[project.pk]),
        },
        {
            "icon": "git-branch",
            "title": "Change impact",
            "sub": "Plan and review proposed changes",
            "url": reverse("intelligence:impact", args=[project.pk]),
        },
        {
            "icon": "message-square",
            "title": "Ask repository",
            "sub": f"Answers grounded in Revision {revision}",
            "url": reverse("intelligence:chat", args=[project.pk]),
        },
        {
            "icon": "bookmark",
            "title": "Memory",
            "sub": "Decisions, context and trade-offs",
            "url": reverse("memory:list", args=[project.pk]),
        },
    ]


def build_overview_view_model(
    *,
    project: Project,
    snapshot: Snapshot | None,
    active_job: IngestionJob | None,
    failed_jobs: list[dict],
    metrics: dict,
    languages: list[dict],
    commits: list,
    frameworks: list[str],
    top_files: list,
) -> dict:
    source = _source_fact(project)
    has_snapshot = snapshot is not None
    active_job_data = (
        active_job_view(active_job, project) if active_job is not None else None
    )
    primary_failed = failed_jobs[0] if failed_jobs else None

    model: dict = {
        "state": "draft",
        "headline": "No snapshot yet",
        "summary": (
            "This project has no analysis snapshot yet. Review project settings "
            "or re-index once a source is available."
        ),
        "facts": [],
        "active_job": None,
        "live_notice": None,
        "has_snapshot": has_snapshot,
        "metrics_title": "Snapshot metrics",
        "metrics_sub": "",
        "metrics": [],
        "languages_title": "Language composition",
        "languages_sub": "",
        "languages": [],
        "frameworks": [],
        "commits": [],
        "commits_empty": None,
        "provenance": [],
        "limitations": [],
        "quick_links": [],
        "top_files": [],
        "primary_failed_job": primary_failed,
        "setup_title": "What happens next",
        "setup_steps": SETUP_STEPS,
    }

    if has_snapshot and active_job is not None:
        job_revision = active_job.snapshot.revision
        model.update(
            {
                "state": "processing",
                "headline": f"Revision {job_revision} is being built",
                "summary": (
                    f"Revision {snapshot.revision} stays live across the workspace "
                    "until the new snapshot finishes. You can keep reading files, "
                    "documentation and answers without waiting."
                ),
                "facts": [
                    {
                        "icon": "layers",
                        "label": f"Revision {snapshot.revision} live",
                    },
                    {
                        "icon": "clock",
                        "label": (
                            "Started "
                            + format_ago(active_job.started_at or active_job.created_at)
                        ),
                    },
                    source,
                ],
                "active_job": active_job_data,
                "live_notice": (
                    f"Showing numbers from Revision {snapshot.revision}, the previous "
                    f"snapshot. The workspace keeps serving it until Revision "
                    f"{job_revision} is activated."
                ),
                "metrics_title": f"Revision {snapshot.revision} metrics",
                "metrics_sub": (
                    "The snapshot currently powering the workspace while "
                    f"Revision {job_revision} builds."
                ),
            }
        )
    elif active_job is not None:
        job_revision = active_job.snapshot.revision
        model.update(
            {
                "state": "processing",
                "headline": f"Revision {job_revision} is being built",
                "summary": (
                    "The first snapshot is being built. Overview metrics, explorer, "
                    "documentation, change impact and grounded chat switch on as "
                    "soon as analysis finishes."
                ),
                "facts": [
                    {
                        "icon": "layers",
                        "label": f"Revision {job_revision} building",
                    },
                    {
                        "icon": "clock",
                        "label": (
                            "Started "
                            + format_ago(active_job.started_at or active_job.created_at)
                        ),
                    },
                    source,
                ],
                "active_job": active_job_data,
                "metrics_title": "Snapshot metrics",
                "metrics_sub": (
                    f"Metrics will appear when Revision {job_revision} is ready."
                ),
            }
        )
    elif primary_failed is not None:
        if has_snapshot:
            model.update(
                {
                    "state": "failed",
                    "headline": f"Revision {primary_failed['revision']} failed",
                    "summary": (
                        f"Revision {snapshot.revision} stays live across the "
                        f"workspace. The latest build did not finish, so nothing "
                        f"from Revision {primary_failed['revision']} was "
                        "activated. Retry the run below or review the ingestion "
                        "history in project settings."
                    ),
                    "facts": [
                        {
                            "icon": "layers",
                            "label": f"Revision {snapshot.revision} live",
                        },
                        {
                            "icon": "alert-triangle",
                            "label": "Latest build failed",
                        },
                        {
                            "icon": "clock",
                            "label": f"Failed {primary_failed['finished_ago']}",
                        },
                        source,
                    ],
                    "live_notice": (
                        f"Showing numbers from Revision {snapshot.revision}, the "
                        "active snapshot. Retry the failed build to produce a "
                        "newer snapshot."
                    ),
                    "metrics_title": f"Revision {snapshot.revision} metrics",
                    "metrics_sub": (
                        "The snapshot currently powering the workspace while "
                        f"Revision {primary_failed['revision']} needs a retry."
                    ),
                }
            )
        else:
            model.update(
                {
                    "state": "failed",
                    "headline": f"Revision {primary_failed['revision']} failed",
                    "summary": (
                        "The first ingestion attempt did not finish, so the "
                        "workspace has no active snapshot yet. Retry the run "
                        "below or review the project settings."
                    ),
                    "facts": [
                        {"icon": "alert-triangle", "label": "Ingestion failed"},
                        {
                            "icon": "clock",
                            "label": f"Failed {primary_failed['finished_ago']}",
                        },
                        source,
                    ],
                }
            )
    elif has_snapshot:
        completed_ago = format_ago(snapshot.completed_at)
        model.update(
            {
                "state": "ready",
                "headline": f"Revision {snapshot.revision} is ready",
                "summary": (
                    f"The active snapshot finished {completed_ago}. The workspace "
                    f"is serving Revision {snapshot.revision}, with documentation "
                    "and grounded answers available for this snapshot."
                ),
                "facts": [
                    {
                        "icon": "layers",
                        "label": f"Revision {snapshot.revision} · active",
                    },
                    {
                        "icon": "clock",
                        "label": f"Completed {completed_ago}",
                    },
                    source,
                ],
                "metrics_title": "Snapshot metrics",
                "metrics_sub": (
                    "Six ranked numbers that summarise what "
                    f"Revision {snapshot.revision} contains."
                ),
            }
        )
    else:
        model.update(
            {
                "state": "draft",
                "facts": [
                    {"icon": "layers", "label": "No snapshot yet"},
                    {
                        "icon": "clock",
                        "label": f"Created {format_ago(project.created_at)}",
                    },
                    source,
                ],
            }
        )

    if has_snapshot:
        model.update(
            {
                "metrics": _metric_cards(metrics),
                "languages": _language_rows(languages),
                "languages_sub": (
                    f"Measured by file size in Revision {snapshot.revision}."
                ),
                "frameworks": list(frameworks or []),
                "commits": _commit_rows(commits),
                "provenance": _snapshot_provenance(snapshot),
                "limitations": list(snapshot.limitations or []),
                "quick_links": _quick_links(project, snapshot),
                "top_files": [
                    {
                        "path": source_file.relative_path,
                        "language": language_label(source_file.language),
                        "lines": source_file.line_count,
                        "size": filesizeformat(source_file.size),
                    }
                    for source_file in top_files
                ],
            }
        )
        if not commits:
            recorded = int(metrics.get("commits") or 0)
            if recorded:
                model["commits_empty"] = {
                    "title": "Commit history unavailable",
                    "text": (
                        "This snapshot recorded commits but their details could "
                        "not be loaded."
                    ),
                }
            else:
                model["commits_empty"] = {
                    "title": "No git history captured",
                    "text": (
                        "The source did not include a Git repository, so commits "
                        "are not available."
                    ),
                }

    return model


# --------------------------------------------------------------------------- #
# Project settings
# --------------------------------------------------------------------------- #


def _snapshot_limits(snapshot: Snapshot | None) -> list[dict]:
    if snapshot is None:
        return [
            {"label": "Active snapshot", "value": "None yet"},
            {"label": "Parser", "value": "—"},
            {"label": "Embeddings", "value": "—"},
            {"label": "Vector index", "value": "—"},
        ]
    metrics = snapshot.metrics or {}
    chunks = int(metrics.get("chunks") or 0)
    model = snapshot.embedding_model or metrics.get("embedding_model") or ""
    dim = metrics.get("embedding_dim")
    embedding = "—"
    if model:
        embedding = f"{model} · {dim} dimensions" if dim else model
    vector_backend = metrics.get("vector_backend") or ""
    if vector_backend:
        vector_value = f"{vector_backend} · {chunks} chunks"
    elif chunks:
        vector_value = f"{chunks} chunks"
    else:
        vector_value = "—"
    items = [
        {"label": "Active snapshot", "value": f"Revision {snapshot.revision}"},
        {"label": "Parser", "value": snapshot.parser_version or "—", "mono": True},
        {"label": "Embeddings", "value": embedding},
        {"label": "Vector index", "value": vector_value},
        {"label": "Vector collection", "value": snapshot.vector_collection, "mono": True},
    ]
    return items


def _snapshot_timeline(
    *,
    project: Project,
    snapshots: list[Snapshot],
    active_job: IngestionJob | None,
    active_snapshot: Snapshot | None,
) -> list[dict]:
    rows = []
    for snap in snapshots:
        snapshot_jobs = list(snap.jobs.all())
        running_job = None
        if active_job is not None and active_job.snapshot_id == snap.id:
            running_job = active_job
        else:
            running_job = next(
                (
                    job
                    for job in snapshot_jobs
                    if job.status
                    in (IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING)
                ),
                None,
            )
        is_active = (
            project.active_snapshot_id == snap.id
            and snap.status == Snapshot.Status.READY
        )
        if is_active:
            state, status, status_class = "active", "Active", "ok"
        elif snap.status == Snapshot.Status.FAILED:
            state, status, status_class = "failed", "Failed", "danger"
        elif running_job is not None or snap.status in (
            Snapshot.Status.PENDING,
            Snapshot.Status.PROCESSING,
        ):
            state, status, status_class = "building", "Building", "accent"
        elif snap.status == Snapshot.Status.READY:
            state, status, status_class = "superseded", "Superseded", "neutral"
        else:
            state = "superseded"
            status = snap.get_status_display()
            status_class = "neutral"

        metrics = snap.metrics or {}
        parts: list[str] = []
        if state == "building": 
            if metrics.get("files"):
                parts.append(
                    f"{metrics['files']} {_plural(int(metrics['files']), 'file')} discovered"
                )
            if running_job is not None:
                parts.append(running_job.get_stage_display())
                parts.append(f"{running_job.progress}%")
        else:
            files = int(metrics.get("files") or 0)
            symbols = int(metrics.get("symbols_total") or 0)
            edges = int(metrics.get("graph_edges") or 0)
            if files:
                parts.append(f"{files} {_plural(files, 'file')}")
            if symbols:
                parts.append(f"{symbols} symbols")
            if edges:
                parts.append(f"{edges} edges")
            duration = _duration_seconds(metrics)
            if state == "active" and duration is not None:
                parts.append(f"completed in {duration:g}s")

        if state == "active":
            when = format_when(snap.completed_at or snap.created_at)
            note = "The workspace is serving this snapshot."
        elif state == "building":
            if running_job is not None:
                when = (
                    "Started "
                    + format_ago(running_job.started_at or running_job.created_at)
                )
            else:
                when = f"Created {format_ago(snap.created_at)}"
            if active_snapshot is not None:
                note = (
                    f"Revision {active_snapshot.revision} stays live until this "
                    "build finishes."
                )
            else:
                note = "The first snapshot will be activated when this build finishes."
        elif state == "failed":
            when = format_when(snap.created_at)
            note = _normalize_ws(snap.error_summary) or (
                "The build failed before this snapshot was activated."
            )
        else:
            when = format_when(snap.completed_at or snap.created_at)
            note = ""

        rows.append(
            {
                "revision": snap.revision,
                "rev_id": f"rev{snap.revision}",
                "status": status,
                "status_class": status_class,
                "state": state,
                "when": when,
                "meta": " · ".join(parts),
                "note": note,
                "progress": running_job.progress if running_job is not None else 0,
                "show_progress": state == "building" and running_job is not None,
                "limitations": list(snap.limitations or []),
            }
        )
    return rows


def build_settings_view_model(
    *,
    project: Project,
    snapshots: list[Snapshot],
    active_job: IngestionJob | None,
    jobs: list[IngestionJob],
    cleanup_failures: list,
    owner_name: str,
) -> dict:
    active_snapshot = project.active_snapshot
    job_views = [
        job_view(job, project=project, active_job_present=active_job is not None)
        for job in jobs
    ]
    retryable_job = next(
        (job for job in job_views if job["can_retry_now"]),
        None,
    )

    if active_job is not None:
        can_reindex = False
        if active_snapshot is not None:
            reindex_hint = (
                f"A build is already running and Revision "
                f"{active_snapshot.revision} stays live until it finishes"
            )
        else:
            reindex_hint = (
                "A build is already running for Revision "
                f"{active_job.snapshot.revision}"
            )
    else:
        can_reindex = bool(snapshots)
        reindex_hint = "" if can_reindex else "Connect a source before re-indexing"

    cleanup = [
        {
            "id": record.pk,
            "target": record.get_target_display(),
            "collection": record.collection or "—",
            "attempts": record.attempts,
            "error": _normalize_ws(record.error),
            "created": format_when(record.created_at),
            "retry_url": reverse("projects:cleanup-retry", args=[record.pk]),
        }
        for record in cleanup_failures
    ]

    return {
        "record": [
            {"label": "Project ID", "value": str(project.pk), "mono": True},
            {"label": "Created", "value": format_timestamp(project.created_at)},
            {"label": "Last updated", "value": format_timestamp(project.updated_at)},
            {"label": "Owner", "value": owner_name},
        ],
        "source_type": project.get_source_type_display(),
        "source_value": _source_value(project),
        "source_hint": _source_hint(project),
        "limits": _snapshot_limits(active_snapshot),
        "limits_note": "Analysis is static — uploaded code is never executed.",
        "snapshots": _snapshot_timeline(
            project=project,
            snapshots=snapshots,
            active_job=active_job,
            active_snapshot=active_snapshot,
        ),
        "snapshots_empty": {
            "title": "No snapshots yet",
            "text": (
                "Once a source is connected, each analysis run appears here with "
                "its files, symbols and status."
            ),
        },
        "jobs": job_views,
        "jobs_empty": {
            "title": "No ingestion runs yet",
            "text": (
                "Pipeline stages and retries are recorded here after the first "
                "source is connected."
            ),
        },
        "can_reindex": can_reindex,
        "reindex_hint": reindex_hint,
        "cleanup_failures": cleanup,
        "job_status_url": (
            reverse("projects:job-status", args=[project.pk, active_job.pk])
            if active_job is not None
            else ""
        ),
        "retryable_job": retryable_job,
        "has_active_job": active_job is not None,
    }
