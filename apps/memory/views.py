"""Organizational memory views: search, detail, create/edit, archive."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.projects.presentation import project_section_context
from apps.projects.services.access import get_owned_project

from .forms import MemoryEntryForm
from .models import MemoryEntry


def _filtered(project, request):
    queryset = MemoryEntry.objects.filter(project=project).select_related("author")
    status = request.GET.get("status", "active")
    if status in ("active", "archived", "all"):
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
    all_tags = sorted(
        {
            t.strip()
            for row in MemoryEntry.objects.filter(project=project)
            .values_list("tags", flat=True)
            if row
            for t in row.split(",")
            if t.strip()
        }
    )
    return render(
        request,
        "memory/list.html",
        {
            "project": project,
            "entries": entries,
            "query": query,
            "active_tag": tag,
            "status": status,
            "all_tags": all_tags,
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
    if request.method == "POST" and form.is_valid():
        entry = form.save(commit=False)
        entry.project = project
        entry.author = request.user
        entry.save()
        messages.success(request, "Decision saved to organizational memory.")
        return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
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
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Decision updated.")
        return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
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
    messages.success(
        request,
        "Entry archived." if entry.status == "archived" else "Entry restored.",
    )
    return redirect("memory:detail", project_id=project.pk, entry_id=entry.pk)
