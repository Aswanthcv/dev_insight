"""Project views: list, create, settings, re-index, deletion and job status."""
from __future__ import annotations

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from .forms import ProjectCreateForm, ProjectSettingsForm
from .models import CleanupRecord, IngestionJob, Project
from .presentation import build_settings_view_model
from .services import project_service
from .services.access import get_owned_project
from .services.ingest_source import IngestionValidationError

logger = logging.getLogger("devinsight.projects")


@require_safe
def about(request):
    """Public overview of DevInsight, its workflow and privacy posture."""
    from django.conf import settings

    context = {
        "active_section": "about",
        "breadcrumbs": [
            {"label": "About DevInsight"},
        ],
        "demo_enabled": bool(getattr(settings, "DEMO_UI_ENABLED", False)),
        "demo_url": reverse("demo:projects"),
    }
    return render(request, "about.html", context)


@login_required
def project_list(request):
    """List the signed-in user's projects with real snapshot data."""
    project_service.expire_stale_jobs()
    projects = (
        Project.objects.filter(owner=request.user)
        .select_related("active_snapshot")
        .annotate(
            file_count=Count(
                "active_snapshot__files", distinct=True, filter=Q(active_snapshot__files__isnull=False)
            ),
            symbol_count=Count(
                "active_snapshot__symbols", distinct=True, filter=Q(active_snapshot__symbols__isnull=False)
            ),
        )
        .order_by("-updated_at")
    )
    latest_jobs = {
        job.project_id: job
        for job in IngestionJob.objects.filter(project__owner=request.user)
        .order_by("-created_at")[:50]
    }
    rows = []
    for project in projects:
        snapshot = project.active_snapshot
        languages = []
        commit_count = None
        if snapshot:
            languages = snapshot.metrics.get("languages", [])[:5]
            commit_count = snapshot.metrics.get("commits")
        rows.append(
            {
                "project": project,
                "snapshot": snapshot,
                "languages": languages,
                "commit_count": commit_count,
                "job": latest_jobs.get(project.pk),
            }
        )
    active_jobs = list(
        IngestionJob.objects.filter(
            project__owner=request.user,
            status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING],
        )
        .select_related("project")
        .order_by("-created_at")
    )
    cleanup_failures = list(
        CleanupRecord.objects.filter(resolved=False)
        .filter(
            Q(owner=request.user)
            | Q(
                owner__isnull=True,
                project_id__in=Project.objects.filter(owner=request.user).values(
                    "pk"
                ),
            )
        )
        .order_by("-created_at")[:30]
    )
    return render(
        request,
        "projects/list.html",
        {
            "rows": rows,
            "active_jobs": active_jobs,
            "cleanup_failures": cleanup_failures,
            "active_section": "projects",
            "breadcrumbs": [{"label": "Projects"}],
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def project_new(request):
    """Create a project from a ZIP, folder upload or GitHub URL."""
    form = ProjectCreateForm(
        request.POST or None,
        request.FILES or None,
    )
    if request.method == "POST":
        if form.is_valid():
            try:
                project, job = project_service.create_project(
                    request.user, form.cleaned_data
                )
            except IngestionValidationError as exc:
                form.add_error(None, str(exc))
            else:
                from apps.ingestion.tasks import enqueue_ingestion

                enqueue_ingestion(job)
                messages.success(
                    request,
                    f"“{project.name}” queued for analysis. "
                    "Progress is shown on the project overview.",
                )
                return redirect("dashboard:overview", project_id=project.pk)
        else:
            messages.error(request, "Please fix the errors below.")
    from django.conf import settings
    from apps.intelligence.orchestration import provider_info

    return render(
        request,
        "projects/new.html",
        {
            "form": form,
            "provider": provider_info(),
            "max_upload_mb": settings.INGEST_MAX_UPLOAD_BYTES // (1024 * 1024),
            "max_files": settings.INGEST_MAX_FILES,
            "active_section": "new-project",
            "breadcrumbs": [
                {"label": "Projects", "url": reverse("projects:list")},
                {"label": "Add project"},
            ],
        },
    )


@login_required
def project_detail_redirect(request, project_id):
    project = get_owned_project(project_id, request.user)
    return redirect("dashboard:overview", project_id=project.pk)


@login_required
@require_http_methods(["GET", "POST"])
def project_settings(request, project_id):
    """Project metadata, snapshots, limits and danger zone."""
    project = get_owned_project(project_id, request.user)
    project_service.expire_stale_jobs(project)
    project.refresh_from_db()
    form = ProjectSettingsForm(request.POST or None, instance=project)
    snapshots = list(
        project.snapshots.order_by("-revision").prefetch_related("jobs")
    )
    active_job = (
        project.jobs.filter(
            status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING]
        )
        .select_related("snapshot")
        .order_by("-created_at")
        .first()
    )
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Project settings saved.")
            return redirect("projects:settings", project_id=project.pk)
        messages.error(request, "Please fix the errors below.")

    cleanup_failures = list(
        CleanupRecord.objects.filter(project_id=project.pk, resolved=False)
    )
    jobs = list(
        project.jobs.select_related("snapshot").order_by("-created_at")[:12]
    )
    owner_name = (project.owner.get_full_name() or "").strip() or project.owner.username
    settings_view = build_settings_view_model(
        project=project,
        snapshots=snapshots,
        active_job=active_job,
        jobs=jobs,
        cleanup_failures=cleanup_failures,
        owner_name=owner_name,
    )
    breadcrumbs = [
        {"label": "Projects", "url": reverse("projects:list")},
        {
            "label": project.name,
            "url": reverse("dashboard:overview", args=[project.pk]),
        },
        {"label": "Project settings"},
    ]

    return render(
        request,
        "projects/settings.html",
        {
            "project": project,
            "form": form,
            "snapshots": snapshots,
            "active_job": active_job,
            "cleanup_failures": cleanup_failures,
            "settings": settings_view,
            "active_section": "settings",
            "breadcrumbs": breadcrumbs,
            "overview_url": reverse("dashboard:overview", args=[project.pk]),
        },
    )


@login_required
@require_http_methods(["POST"])
def project_reindex(request, project_id):
    project = get_owned_project(project_id, request.user)
    try:
        job = project_service.start_reindex(project)
    except project_service.ProjectLifecycleError as exc:
        messages.error(request, str(exc))
        return redirect("projects:settings", project_id=project.pk)
    from apps.ingestion.tasks import enqueue_ingestion

    enqueue_ingestion(job)
    messages.success(
        request,
        "Re-index started. The current snapshot stays active until the new "
        "one is ready.",
    )
    return redirect("dashboard:overview", project_id=project.pk)


@login_required
@require_http_methods(["POST"])
def job_retry(request, project_id, job_id):
    project = get_owned_project(project_id, request.user)
    job = get_object_or_404(IngestionJob, pk=job_id, project=project)
    try:
        job = project_service.retry_job(job)
    except project_service.ProjectLifecycleError as exc:
        messages.error(request, str(exc))
        return redirect("dashboard:overview", project_id=project.pk)
    from apps.ingestion.tasks import enqueue_ingestion

    enqueue_ingestion(job)
    messages.success(request, "Retry queued.")
    return redirect("dashboard:overview", project_id=project.pk)


@login_required
@require_http_methods(["POST"])
def project_delete(request, project_id):
    project = get_owned_project(project_id, request.user)
    confirm = (request.POST.get("confirm") or "").strip()
    if confirm != project.name:
        messages.error(
            request, "Type the project name exactly to confirm deletion."
        )
        return redirect("projects:settings", project_id=project.pk)
    if project.jobs.filter(
        status__in=[IngestionJob.Status.QUEUED, IngestionJob.Status.RUNNING]
    ).exists():
        messages.error(
            request, "Wait for the running ingestion job to finish, then delete."
        )
        return redirect("projects:settings", project_id=project.pk)

    errors = project_service.delete_project(project)
    if errors:
        if Project.objects.filter(pk=project.pk).exists():
            messages.warning(
                request,
                "Project deletion did not complete: "
                + "; ".join(errors)
                + " Retry cleanup from settings.",
            )
            return redirect("projects:settings", project_id=project.pk)
        messages.warning(
            request,
            "Project deleted, but some cleanup needs a retry: " + "; ".join(errors),
        )
    else:
        messages.success(request, "Project and all derived data deleted.")
    return redirect("projects:list")


@login_required
@require_http_methods(["POST"])
def cleanup_retry(request, record_id):
    """Retry one unresolved cleanup record owned by (or tied to) this user."""
    record = get_object_or_404(CleanupRecord, pk=record_id, resolved=False)
    project = Project.objects.filter(
        pk=record.project_id, owner=request.user
    ).first()
    if record.owner_id != request.user.pk and project is None:
        raise Http404
    errors = project_service.retry_cleanup_record(record)
    if errors:
        messages.warning(
            request, "Cleanup retry did not finish: " + "; ".join(errors)
        )
    else:
        messages.success(
            request,
            f"Cleanup retried: {record.get_target_display().lower()} removed.",
        )
    if Project.objects.filter(pk=record.project_id, owner=request.user).exists():
        return redirect("projects:settings", project_id=record.project_id)
    return redirect("projects:list")


@login_required
@require_http_methods(["GET"])
def job_status(request, project_id, job_id):
    """JSON status for ingestion progress polling."""
    project = get_owned_project(project_id, request.user)
    job = get_object_or_404(IngestionJob, pk=job_id, project=project)
    project_service.expire_stale_jobs(project)
    job.refresh_from_db()
    return JsonResponse(
        {
            "id": str(job.pk),
            "status": job.status,
            "stage": job.stage,
            "stage_label": job.get_stage_display(),
            "progress": job.progress,
            "message": job.message,
            "error_summary": job.error_summary,
            "attempts": job.attempts,
            "is_terminal": job.is_terminal,
            "can_retry": job.can_retry,
            "project_status": project.status,
            "snapshot_ready": project.active_snapshot_id == job.snapshot_id
            and job.status == IngestionJob.Status.SUCCEEDED,
            "redirect": None
            if not job.is_terminal
            else f"/projects/{project.pk}/overview/",
        }
    )


# --------------------------------------------------------------------------- #
# Error handlers
# --------------------------------------------------------------------------- #
def page_not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    return render(request, "errors/500.html", status=500)
