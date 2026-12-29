"""Organizational memory views: search, detail, create/edit, archive."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.projects.presentation import project_section_context
from apps.projects.services.access import get_owned_project

from .forms import MemoryEntryForm
from .models import MemoryEntry
from .presentation import build_memory_entry, build_memory_presentation


def _is_ajax(request) -> bool:
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _first_form_error(form) -> str:
    for errors in form.errors.values():
        for error in errors:
            return str(error)
    return "Could not save this decision."


def _form_errors(form) -> dict:
    return {
        field: [str(error) for error in errors]
        for field, errors in form.errors.items()
    }


def _filtered(project, request):
    queryset = MemoryEntry.objects.filter(project=project).select_related("author")
    status = request.GET.get("status", "active")
    if status not in ("active", "archived", "all"):
        status = "active"
    if status != "all":
        queryset = queryset.filter(status=status)
    query = (request.GET.get("q") or "").strip()
    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(decision__icontains=query)
            | Q(rationale__icontains=query)
            | Q(tags__icontains=query)
        )
    tag = (request.GET.get("tag") or "").strip()
    if tag:
        queryset = queryset.filter(tags__icontains=tag)
    return queryset, query, tag, status


@login_required
def memory_list(request, project_id):
    project = get_owned_project(project_id, request.user)
    entries, query, tag, status = _filtered(project, request)
    all_entries = list(
        MemoryEntry.objects.filter(project=project)
        .select_related("author")
        .order_by("-updated_at")
    )
    memory = build_memory_presentation(
        project,
        project.active_snapshot,
        list(entries),
        all_entries,
        query=query,
        tag=tag,
        status=status,
    )
    if request.GET.get("format") == "json":
        return JsonResponse(
            memory["payload"]
            or {
                "entries": [],
                "counts": {"active": 0, "archived": 0, "all": 0},
                "tags": [],
            }
        )
    return render(
        request,
        "memory/list.html",
        {
            "project": project,
            "snapshot": project.active_snapshot,
            "memory": memory,
            "entries": entries,
            "query": query,
            "active_tag": tag,
            "status": status,
            "all_tags": [item["name"] for item in memory["tags"]],
            **project_section_context(project, "memory", "Memory"),
        },
    )


@login_required
def memory_detail(request, project_id, entry_id):
    project = get_owned_project(project_id, request.user)
    entry = get_object_or_404(
        MemoryEntry, pk=entry_id, project=project
    )
    return render(
        request,
        "memory/detail.html",
        {
            "project": project,
            "entry": entry,
            **project_section_context(
                project,
                "memory",
                entry.title,
                parent=("Memory", "memory:list"),
            ),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def memory_create(request, project_id):
    project = get_owned_project(project_id, request.user)
    form = MemoryEntryForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            entry = form.save(commit=False)
            entry.project = project
            entry.author = request.user
            entry.save()
            if _is_ajax(request):
                return JsonResponse(
                    {
                        "ok": True,
                        "entry": build_memory_entry(entry, project),
                        "detail_url": reverse(
                            "memory:detail",
                            args=[project.pk, entry.pk],
                        ),
                        "message": "Decision saved to organizational memory.",
                    }
                )
            messages.success(request, "Decision saved to organizational memory.")
            return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
        if _is_ajax(request):
            return JsonResponse(
                {
                    "ok": False,
                    "error": _first_form_error(form),
                    "errors": _form_errors(form),
                },
                status=400,
            )
    return render(
        request,
        "memory/form.html",
        {
            "project": project,
            "form": form,
            "mode": "create",
            **project_section_context(
                project,
                "memory",
                "Record a decision",
                parent=("Memory", "memory:list"),
            ),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def memory_edit(request, project_id, entry_id):
    project = get_owned_project(project_id, request.user)
    entry = get_object_or_404(MemoryEntry, pk=entry_id, project=project)
    form = MemoryEntryForm(request.POST or None, instance=entry)
    if request.method == "POST":
        if form.is_valid():
            entry = form.save()
            if _is_ajax(request):
                return JsonResponse(
                    {
                        "ok": True,
                        "entry": build_memory_entry(entry, project),
                        "detail_url": reverse(
                            "memory:detail",
                            args=[project.pk, entry.pk],
                        ),
                        "message": "Decision updated.",
                    }
                )
            messages.success(request, "Decision updated.")
            return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
        if _is_ajax(request):
            return JsonResponse(
                {
                    "ok": False,
                    "error": _first_form_error(form),
                    "errors": _form_errors(form),
                },
                status=400,
            )
    return render(
        request,
        "memory/form.html",
        {
            "project": project,
            "form": form,
            "mode": "edit",
            "entry": entry,
            **project_section_context(
                project,
                "memory",
                "Edit decision",
                parent=("Memory", "memory:list"),
            ),
        },
    )


@login_required
@require_http_methods(["POST"])
def memory_archive(request, project_id, entry_id):
    project = get_owned_project(project_id, request.user)
    entry = get_object_or_404(MemoryEntry, pk=entry_id, project=project)
    entry.status = (
        MemoryEntry.Status.ARCHIVED
        if entry.status == MemoryEntry.Status.ACTIVE
        else MemoryEntry.Status.ACTIVE
    )
    entry.save(update_fields=["status", "updated_at"])
    message = (
        "Entry archived." if entry.status == "archived" else "Entry restored."
    )
    if _is_ajax(request):
        return JsonResponse(
            {
                "ok": True,
                "entry": build_memory_entry(entry, project),
                "message": message,
            }
        )
    messages.success(request, message)
    return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
