"""Presentation models for the live Documentation Centre.

Turns persisted ``GeneratedDocument`` rows into grouped, searchable view
models: sanitised HTML with unique heading anchors, an "On this page" outline,
citation metadata and deep links back into the Explorer.
"""
from __future__ import annotations

import json
import re
from urllib.parse import urlencode

from django.urls import reverse

from apps.digital_twin.models import GraphNode, Symbol
from apps.projects.presentation import format_when

from .rendering import render_document

GROUP_ORDER = (
    ("project", "Project"),
    ("file", "Files"),
    ("symbol", "Symbols"),
    ("api", "API"),
    ("other", "Other"),
)
SCOPE_KINDS = {key for key, _label in GROUP_ORDER}
SCOPE_BADGES = {
    "project": "Project",
    "file": "File",
    "symbol": "Symbol",
    "api": "API",
    "other": "Document",
}
STATUS_CLASSES = {
    "ready": "ok",
    "failed": "danger",
    "generating": "accent",
}
_WHITESPACE_RE = re.compile(r"\s+")


def _scope_parts(doc) -> tuple[str, str]:
    raw = (doc.scope or "project").strip()
    if ":" in raw:
        kind, target = raw.split(":", 1)
    else:
        kind, target = raw, ""
    kind = kind if kind in SCOPE_KINDS else "other"
    target = target.strip()
    if kind == "project":
        return kind, ""
    if not target:
        label = (doc.scope_label or "").strip()
        if label.lower() not in ("", "project", "whole project"):
            target = label
    return kind, target


def _target_label(kind: str, target: str, scope_label: str) -> str:
    if kind == "project":
        return "Whole project"
    if kind == "file":
        return target or (scope_label or "").strip() or "File"
    if kind == "symbol":
        return target or (scope_label or "").strip() or "Symbol"
    if kind == "api":
        return "API reference"
    return target or (scope_label or "").strip() or "Document"


def _citation_search_text(citations) -> str:
    parts: list[str] = []
    for item in citations or []:
        if not isinstance(item, dict):
            continue
        for key in ("file_path", "file", "symbol"):
            value = item.get(key)
            if value:
                parts.append(str(value))
    return " ".join(parts)


def build_documentation_presentation(project, snapshot, documents, active_doc=None) -> dict:
    """Build everything the Documentation Centre template needs."""
    documents = list(documents)
    explorer_url = reverse("digital_twin:explorer", args=[project.pk])

    symbol_targets = {
        target
        for doc in documents
        for kind, target in [_scope_parts(doc)]
        if kind == "symbol" and target
    }
    symbol_locations: dict[str, tuple[str, int]] = {}
    if symbol_targets:
        rows = (
            Symbol.objects.filter(
                snapshot=snapshot, qualified_name__in=symbol_targets
            )
            .values_list("qualified_name", "file__relative_path", "start_line")
            .order_by("qualified_name", "start_line")
        )
        for qualified_name, file_path, start_line in rows:
            symbol_locations.setdefault(qualified_name, (file_path, start_line))

    docs = []
    grouped: dict[str, list[dict]] = {key: [] for key, _label in GROUP_ORDER}
    for doc in documents:
        kind, target = _scope_parts(doc)
        target_label = _target_label(kind, target, doc.scope_label)
        citations = doc.citations if isinstance(doc.citations, list) else []
        html, toc = render_document(doc.markdown or "", id_prefix=f"doc-{doc.pk}-")

        target_href = ""
        if kind == "file" and target:
            target_href = explorer_url + "?" + urlencode({"file": target})
        elif kind == "symbol" and target in symbol_locations:
            file_path, start_line = symbol_locations[target]
            query = {"file": file_path}
            if start_line:
                query["line"] = start_line
            target_href = explorer_url + "?" + urlencode(query)

        status = doc.status or ""
        scope_badge = SCOPE_BADGES[kind]
        status_label = doc.get_status_display()
        search_text = _WHITESPACE_RE.sub(
            " ",
            " ".join(
                [
                    doc.title or "",
                    target_label,
                    scope_badge,
                    status_label,
                    target,
                    doc.markdown or "",
                    _citation_search_text(citations),
                ]
            ),
        ).strip().lower()

        item = {
            "id": str(doc.pk),
            "title": doc.title,
            "scope_kind": kind,
            "scope_badge": scope_badge,
            "scope_label": scope_badge,
            "target": target,
            "target_label": target_label,
            "target_href": target_href,
            "status": status,
            "status_label": status_label,
            "status_class": STATUS_CLASSES.get(status, "neutral"),
            "deterministic": doc.deterministic,
            "updated_label": format_when(doc.updated_at),
            "citation_count": len(citations),
            "citations_json": json.dumps(citations),
            "html": html,
            "toc": toc,
            "error_summary": doc.error_summary,
            "search": search_text,
            "is_active": False,
        }
        docs.append(item)
        grouped[kind].append(item)

    docs = [
        item
        for key, _label in GROUP_ORDER
        for item in grouped[key]
    ]
    active_id = None
    if active_doc is not None:
        candidate = str(active_doc.pk)
        if any(item["id"] == candidate for item in docs):
            active_id = candidate
    if active_id is None and docs:
        project_doc = next(
            (item for item in docs if item["scope_kind"] == "project"), None
        )
        active_id = (project_doc or docs[0])["id"]
    for item in docs:
        item["is_active"] = item["id"] == active_id

    groups = [
        {"key": key, "label": label, "docs": grouped[key]}
        for key, label in GROUP_ORDER
        if grouped[key]
    ]
    has_routes = GraphNode.objects.filter(snapshot=snapshot, kind="route").exists()
    return {
        "docs": docs,
        "groups": groups,
        "active_doc_id": active_id,
        "doc_total": len(docs),
        "citation_total": sum(item["citation_count"] for item in docs),
        "has_api_documents": (
            has_routes or any(item["scope_kind"] == "api" for item in docs)
        ),
    }


def merge_target_options(preferred, available, limit: int = 300) -> list[str]:
    """Keep current document targets first, then fill up to ``limit``."""
    result: list[str] = []
    seen: set[str] = set()
    for value in preferred:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    for value in available:
        if len(result) >= limit:
            break
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
