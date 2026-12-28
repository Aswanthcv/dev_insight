"""Intelligence views: documentation centre, change impact, repository chat
and the explain API used by the Explorer."""
from __future__ import annotations

import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.digital_twin.models import SourceFile, Symbol
from apps.projects.presentation import project_section_context
from apps.projects.services.access import get_owned_project, get_owned_snapshot

from .models import ChatMessage, ChatSession, GeneratedDocument, ImpactReport
from .orchestration import OrchestrationError, provider_info, run_agent
from .rendering import render_markdown

logger = logging.getLogger("devinsight.intelligence")


def _snapshot_of(project, request):
    snapshot_id = request.GET.get("snapshot") or request.POST.get("snapshot")
    if snapshot_id in (None, "", "active"):
        return project.active_snapshot
    try:
        return get_owned_snapshot(project, snapshot_id)
    except Http404:
        return None


# --------------------------------------------------------------------------- #
# Documentation centre
# --------------------------------------------------------------------------- #
@login_required
def documentation(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot = _snapshot_of(project, request)
    documents = []
    active_doc = None
    if snapshot is not None:
        documents = list(
            GeneratedDocument.objects.filter(snapshot=snapshot).order_by("scope")
        )
        doc_id = request.GET.get("doc")
        if doc_id:
            active_doc = next(
                (d for d in documents if str(d.pk) == doc_id), None
            )
        if active_doc is None:
            active_doc = next(
                (d for d in documents if d.scope == "project"), None
            ) or (documents[0] if documents else None)

    if request.method == "POST":
        if snapshot is None:
            messages.error(request, "This project has no analysed snapshot yet.")
            return redirect("dashboard:overview", project_id=project.pk)
        action = request.POST.get("action", "generate")
        scope = request.POST.get("scope", "project")
        target = (request.POST.get("target") or "").strip()
        if scope in ("file", "symbol") and not target:
            messages.error(request, "Choose a target for this documentation scope.")
            return redirect("intelligence:documentation", project_id=project.pk)
        if scope == "file" and not SourceFile.objects.filter(
            snapshot=snapshot, relative_path=target
        ).exists():
            messages.error(request, "That file is not part of this snapshot.")
            return redirect("intelligence:documentation", project_id=project.pk)
        if scope == "symbol" and not Symbol.objects.filter(
            snapshot=snapshot, qualified_name=target
        ).exists():
            messages.error(request, "That symbol is not part of this snapshot.")
            return redirect("intelligence:documentation", project_id=project.pk)

        try:
            result = run_agent(
                "documentation",
                request.user,
                project,
                snapshot,
                {"scope": scope, "target": target},
            )
        except OrchestrationError as exc:
            messages.error(request, str(exc))
            return redirect("intelligence:documentation", project_id=project.pk)

        if result.status == "ok":
            doc_id = result.data.get("document_id")
            mode = "Regenerated" if action == "regenerate" else "Generated"
            messages.success(
                request,
                f"{mode} documentation · {result.summary}",
            )
            url = f"/projects/{project.pk}/documentation/?doc={doc_id}"
            return redirect(url)
        messages.error(request, f"Generation failed: {result.summary}")
        return redirect("intelligence:documentation", project_id=project.pk)

    active_html = render_markdown(active_doc.markdown) if active_doc else ""
    return render(
        request,
        "intelligence/documentation.html",
        {
            "project": project,
            "snapshot": snapshot,
            "documents": documents,
            "active_doc": active_doc,
            "active_html": active_html,
            "active_citations_json": (
                json.dumps(active_doc.citations or []) if active_doc else "[]"
            ),
            "provider": provider_info(),
            "file_targets": list(
                SourceFile.objects.filter(snapshot=snapshot, kind="source")
                .values_list("relative_path", flat=True)[:300]
            )
            if snapshot else [],
            "symbol_targets": list(
                Symbol.objects.filter(snapshot=snapshot)
                .exclude(kind="route")
                .values_list("qualified_name", flat=True)[:300]
            )
            if snapshot else [],
            **project_section_context(project, "documentation", "Documentation"),
        },
    )


@login_required
@require_http_methods(["GET"])
def documentation_download(request, project_id, doc_id):
    project = get_owned_project(project_id, request.user)
    snapshot = project.active_snapshot
    if snapshot is None:
        raise Http404("No snapshot")
    doc = get_object_or_404(GeneratedDocument, pk=doc_id, snapshot=snapshot)
    filename = (
        doc.scope.replace(":", "_").replace("/", "_")[:80] or "documentation"
    )
    response = HttpResponse(doc.markdown, content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.md"'
    return response


# --------------------------------------------------------------------------- #
# Change impact analysis
# --------------------------------------------------------------------------- #
@login_required
def impact(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot = _snapshot_of(project, request)
    reports = []
    if snapshot is not None:
        reports = list(
            ImpactReport.objects.filter(snapshot=snapshot).order_by("-created_at")[:20]
        )

    if request.method == "POST":
        if snapshot is None:
            messages.error(request, "This project has no analysed snapshot yet.")
            return redirect("dashboard:overview", project_id=project.pk)
        target_kind = request.POST.get("target_kind", "file")
        target_key = (request.POST.get("target_key") or "").strip()
        proposed_change = (request.POST.get("proposed_change") or "").strip()
        depth = request.POST.get("depth") or ""

        errors = []
        if target_kind not in ("file", "symbol"):
            errors.append("Choose a file or symbol target.")
        if not target_key:
            errors.append("Choose the component you want to change.")
        elif target_kind == "file" and not SourceFile.objects.filter(
            snapshot=snapshot, relative_path=target_key
        ).exists():
            errors.append("That file is not part of this snapshot.")
        elif target_kind == "symbol" and not Symbol.objects.filter(
            snapshot=snapshot, qualified_name=target_key
        ).exists():
            errors.append("That symbol is not part of this snapshot.")
        if len(proposed_change) < 10:
            errors.append("Describe the proposed change (at least 10 characters).")
        if errors:
            for error in errors:
                messages.error(request, error)
            return redirect("intelligence:impact", project_id=project.pk)

        try:
            result = run_agent(
                "change_impact",
                request.user,
                project,
                snapshot,
                {
                    "target_kind": target_kind,
                    "target_key": target_key,
                    "proposed_change": proposed_change,
                    "depth": depth,
                },
            )
        except OrchestrationError as exc:
            messages.error(request, str(exc))
            return redirect("intelligence:impact", project_id=project.pk)

        if result.status == "ok" and result.data.get("report_id"):
            messages.success(request, f"Impact analysis complete · {result.summary}")
            return redirect(
                "intelligence:impact_report",
                project_id=project.pk,
                report_id=result.data["report_id"],
            )
        messages.error(request, f"Impact analysis failed: {result.summary}")
        return redirect("intelligence:impact", project_id=project.pk)

    return render(
        request,
        "intelligence/impact.html",
        {
            "project": project,
            "snapshot": snapshot,
            "reports": reports,
            "provider": provider_info(),
            **project_section_context(project, "impact", "Change impact"),
        },
    )


@login_required
def impact_report(request, project_id, report_id):
    project = get_owned_project(project_id, request.user)
    report = get_object_or_404(
        ImpactReport, pk=report_id, snapshot__project=project
    )
    narrative = (report.findings or {}).get("narrative") or ""
    return render(
        request,
        "intelligence/impact_report.html",
        {
            "project": project,
            "report": report,
            "snapshot": report.snapshot,
            "narrative_html": render_markdown(narrative),
            "findings": report.findings or {},
            "report_citations_json": json.dumps(report.citations or []),
            **project_section_context(
                project,
                "impact",
                "Impact report",
                parent=("Change impact", "intelligence:impact"),
            ),
        },
    )


# --------------------------------------------------------------------------- #
# Repository chat
# --------------------------------------------------------------------------- #
@login_required
def chat(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot = project.active_snapshot
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if request.method == "POST":
        question = (request.POST.get("question") or "").strip()
        if snapshot is None:
            payload = {"error": "This project has no analysed snapshot yet."}
            if is_ajax:
                return JsonResponse(payload, status=400)
            messages.error(request, payload["error"])
            return redirect("dashboard:overview", project_id=project.pk)
        if len(question) < 3:
            payload = {"error": "Ask a question about the repository (3+ characters)."}
            if is_ajax:
                return JsonResponse(payload, status=400)
            messages.error(request, payload["error"])
            return redirect("intelligence:chat", project_id=project.pk)
        if len(question) > 2000:
            question = question[:2000]

        session_id = request.POST.get("session") or request.GET.get("session")
        session = None
        if session_id:
            session = ChatSession.objects.filter(
                pk=session_id, project=project, user=request.user,
                snapshot=snapshot,
            ).first()
        if session is None:
            session = ChatSession.objects.create(
                project=project,
                snapshot=snapshot,
                user=request.user,
                title=question[:120],
            )
        history = [
            {"role": m.role, "content": m.content}
            for m in session.messages.order_by("-created_at")[:8:][::-1]
        ]
        ChatMessage.objects.create(
            session=session, role=ChatMessage.Role.USER, content=question
        )

        try:
            result = run_agent(
                "repository_qa",
                request.user,
                project,
                snapshot,
                {"question": question, "history": history},
            )
        except OrchestrationError as exc:
            result = None
            assistant_content = str(exc)
            assistant_status = ChatMessage.Status.ERROR
            assistant_citations = []
            assistant_meta = {}
        if result is not None:
            assistant_content = (
                result.data.get("answer") or result.summary or "No answer produced."
            )
            assistant_status = {
                "ok": ChatMessage.Status.OK,
                "insufficient_evidence": ChatMessage.Status.INSUFFICIENT,
            }.get(result.status, ChatMessage.Status.ERROR)
            assistant_citations = result.citations
            assistant_meta = {
                "run_id": result.run_id,
                "provider": result.provider,
                "deterministic": result.deterministic,
                "limitations": result.limitations,
                "source": result.data.get("source", ""),
                "evidence_count": len(result.data.get("evidence") or []),
            }

        assistant = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.ASSISTANT,
            content=assistant_content,
            citations=assistant_citations,
            status=assistant_status,
            meta=assistant_meta,
        )
        session.updated_at = assistant.created_at
        session.save(update_fields=["updated_at"])

        if is_ajax:
            return JsonResponse(
                {
                    "session_id": str(session.pk),
                    "message": _message_payload(project, assistant),
                    "user_message": _message_payload(
                        project,
                        session.messages.filter(role=ChatMessage.Role.USER)
                        .order_by("-created_at").first()
                    ),
                }
            )
        return redirect(
            "intelligence:chat", project_id=project.pk, session=session.pk
        )

    sessions = []
    active_session = None
    chat_messages = []
    if snapshot is not None:
        sessions = list(
            ChatSession.objects.filter(
                project=project, user=request.user, snapshot=snapshot
            ).order_by("-updated_at")[:30]
        )
        session_id = request.GET.get("session")
        if session_id:
            active_session = next(
                (s for s in sessions if str(s.pk) == session_id), None
            )
        if active_session is None and sessions:
            active_session = sessions[0]
        if active_session is not None:
            chat_messages = [
                payload for payload in (
                    _message_payload(project, m)
                    for m in active_session.messages.order_by("created_at")
                )
                if payload is not None
            ]

    return render(
        request,
        "intelligence/chat.html",
        {
            "project": project,
            "snapshot": snapshot,
            "sessions": sessions,
            "active_session": active_session,
            "chat_messages": chat_messages,
            "provider": provider_info(),
            **project_section_context(project, "chat", "Ask repository"),
        },
    )


def _message_payload(project, message) -> dict | None:
    if message is None:
        return None
    from urllib.parse import quote

    citations = []
    for citation in message.citations or []:
        item = dict(citation)
        if item.get("memory_entry_id"):
            item["url"] = (
                f"/projects/{project.pk}/memory/{item['memory_entry_id']}/"
            )
        else:
            path = item.get("file_path") or item.get("file") or ""
            if path:
                line = int(item.get("start_line") or item.get("line") or 1)
                item["url"] = (
                    f"/projects/{project.pk}/explorer/"
                    f"?file={quote(str(path))}&line={line}"
                )
        citations.append(item)
    return {
        "id": str(message.pk),
        "role": message.role,
        "content": message.content,
        "status": message.status,
        "citations": citations,
        "meta": message.meta or {},
        "created_at": message.created_at.strftime("%H:%M:%S"),
        "html": render_markdown(message.content),
    }


# --------------------------------------------------------------------------- #
# Explain API (Explorer integration)
# --------------------------------------------------------------------------- #
@login_required
@require_http_methods(["POST"])
def api_explain(request, project_id):
    import json

    project = get_owned_project(project_id, request.user)
    snapshot = project.active_snapshot
    if snapshot is None:
        return JsonResponse(
            {"status": "error",
             "summary": "This project has no analysed snapshot yet."},
            status=400,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        payload = {}
    kind = (payload.get("kind") or request.POST.get("kind") or "file").strip()
    target = (payload.get("target") or request.POST.get("target") or "").strip()
    if not target:
        return JsonResponse(
            {"status": "error", "summary": "No target provided."}, status=400
        )
    try:
        result = run_agent(
            "code_understanding",
            request.user,
            project,
            snapshot,
            {"kind": kind, "target": target},
        )
    except OrchestrationError as exc:
        return JsonResponse(
            {"status": "error", "summary": str(exc)}, status=400
        )
    return JsonResponse(
        {
            "status": result.status,
            "summary": result.summary,
            "explanation": result.data.get("explanation", ""),
            "explanation_html": render_markdown(
                result.data.get("explanation", "")
            ),
            "citations": result.citations,
            "limitations": result.limitations,
            "deterministic": result.deterministic,
            "provider": result.provider,
            "run_id": result.run_id,
        }
    )
