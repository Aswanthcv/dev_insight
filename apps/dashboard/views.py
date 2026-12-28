"""Project overview dashboard — real metrics from the active snapshot."""
from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse

from apps.projects.models import IngestionJob
from apps.projects.presentation import build_overview_view_model, job_view
from apps.projects.services import project_service
from apps.projects.services.access import get_owned_project


@login_required
def overview(request, project_id):
    project = get_owned_project(project_id, request.user)
    project_service.expire_stale_jobs(project)
    project.refresh_from_db()

    snapshot = project.active_snapshot
    jobs = project.jobs.select_related("snapshot")
    active_job = (
        jobs.filter(
            status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING]
        )
        .order_by("-created_at")
        .first()
    )
    latest_job = jobs.order_by("-created_at").first()

    # Only the newest failed run is actionable; once a later run succeeds the
    # project is healthy again and the old failure stays in settings history.
    failed_jobs = []
    if (
        active_job is None
        and latest_job is not None
        and latest_job.status == IngestionJob.Status.FAILED
    ):
        failed_jobs = [
            job_view(latest_job, project=project, active_job_present=False)
        ]

    metrics = snapshot.metrics if snapshot else {}
    languages = metrics.get("languages", []) if snapshot else []
    frameworks = metrics.get("frameworks", []) if snapshot else []

    commits = []
    top_files = []
    if snapshot:
        from apps.digital_twin.models import SourceFile

        top_files = list(
            SourceFile.objects.filter(
                snapshot=snapshot, kind=SourceFile.Kind.SOURCE
            ).order_by("-size")[:6]
        )
        commits = list(snapshot.commits.order_by("-timestamp")[:8])

    overview = build_overview_view_model(
        project=project,
        snapshot=snapshot,
        active_job=active_job,
        failed_jobs=failed_jobs,
        metrics=metrics,
        languages=languages,
        commits=commits,
        frameworks=frameworks,
        top_files=top_files,
    )

    breadcrumbs = [
        {"label": "Projects", "url": reverse("projects:list")},
        {
            "label": project.name,
            "url": reverse("dashboard:overview", args=[project.pk]),
        },
        {"label": "Overview"},
    ]

    return render(
        request,
        "dashboard/overview.html",
        {
            "project": project,
            "snapshot": snapshot,
            "active_job": active_job,
            "latest_job": latest_job,
            "failed_jobs": failed_jobs,
            "overview": overview,
            "active_section": "overview",
            "breadcrumbs": breadcrumbs,
            "settings_url": reverse("projects:settings", args=[project.pk]),
            "chat_url": reverse("intelligence:chat", args=[project.pk]),
            "reindex_url": reverse("projects:reindex", args=[project.pk]),
            "new_project_url": reverse("projects:new"),
        },
    )
