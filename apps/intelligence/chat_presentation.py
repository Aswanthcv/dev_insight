"""Presentation models for the live AI Chatbot / Ask repository page.

Turns persisted ``ChatSession`` and ``ChatMessage`` rows (plus snapshot file
excerpts for their citations) into the demo-compatible view model and JSON
payload. Every title, message, citation, excerpt and example is derived from
real database rows for the active snapshot; nothing is fabricated and no demo
fixture identifiers are used.
"""
from __future__ import annotations

import html as html_lib
import re
from pathlib import Path
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.digital_twin.models import SourceFile, Symbol
from apps.memory.models import MemoryEntry
from apps.projects.presentation import format_when

from .rendering import render_markdown

STATUS_META = {
    "ok": ("Answered", "ok", ""),
    "insufficient_evidence": (
        "Insufficient evidence",
        "warn",
        "Insufficient evidence in this snapshot — the answer is deliberately limited.",
    ),
    "error": (
        "Error",
        "danger",
        "The agent could not complete this answer.",
    ),
}

MAX_SOURCE_LINES = 160
_CHUNK_MARKER_RE = re.compile(r"\[chunk:([0-9A-Za-z_-]+)\]")


def _clean(value) -> str:
    return " ".join(str(value or "").split())


def _to_int(value, default: int = 1) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default


def _range_label(start: int, end: int) -> str:
    if end <= start:
        return str(start)
    return f"{start}-{end}"


def _status_meta(status: str) -> tuple[str, str, str]:
    key = status or "ok"
    if key in STATUS_META:
        return STATUS_META[key]
    label = key.replace("_", " ").title()
    return label, "neutral", ""


def _button_html(citation: dict) -> str:
    n = citation.get("n") or 1
    source_id = html_lib.escape(str(citation.get("sourceId") or ""), quote=True)
    claim = html_lib.escape(str(citation.get("claim") or ""), quote=True)
    label = html_lib.escape(
        str(citation.get("label") or f"source {n}"), quote=True
    )
    return (
        f'<button type="button" class="pv-cite" '
        f'data-cite-source="{source_id}" data-cite-claim="{claim}" '
        f'aria-label="View source {n}: {label}">{n}</button>'
    )


def _render_answer(content: str, citations: list[dict]) -> tuple[str, list[dict]]:
    """Render assistant Markdown and turn valid inline chunk markers into
    clickable source buttons. No marker is invented or rewritten unless the
    citation exists in the persisted message."""
    by_chunk = {}
    for citation in citations:
        chunk_id = str(citation.get("chunk_id") or "")
        if chunk_id and chunk_id not in by_chunk:
            by_chunk[chunk_id] = citation

    if not by_chunk or "[chunk:" not in content:
        segments = [{"type": "text", "text": content}] if content else []
        return render_markdown(content), segments

    segments: list[dict] = []
    render_parts: list[str] = []
    tokens: list[tuple[str, dict]] = []
    last = 0
    for match in _CHUNK_MARKER_RE.finditer(content):
        citation = by_chunk.get(match.group(1))
        if citation is None:
            continue
        before = content[last:match.start()]
        if before:
            segments.append({"type": "text", "text": before})
            render_parts.append(before)
        n = citation.get("n") or 1
        token = f"DEVINSIGHTCITETOKEN{n}END"
        while token in content:
            token += "X"
        render_parts.append(token)
        tokens.append((token, citation))
        segments.append(
            {
                "type": "cite",
                "n": n,
                "sourceId": citation.get("sourceId") or "",
                "label": citation.get("label") or "",
                "claim": citation.get("claim") or "",
            }
        )
        last = match.end()
    tail = content[last:]
    if tail:
        segments.append({"type": "text", "text": tail})
        render_parts.append(tail)
    if not segments and content:
        segments.append({"type": "text", "text": content})

    rendered = render_markdown("".join(render_parts)) if tokens else render_markdown(content)
    for token, citation in tokens:
        rendered = rendered.replace(token, _button_html(citation))
    return rendered, segments


class SourceRegistry:
    """Snapshot-scoped citation excerpts; reads source files safely."""

    def __init__(self, project, snapshot):
        self.project = project
        self.snapshot = snapshot
        self.sources: dict[str, dict] = {}
        self._file_paths: set[str] | None = None
        self._lines_cache: dict[str, list[str]] = {}
        self.explorer_url = reverse("digital_twin:explorer", args=[project.pk])
        self._storage_root = (
            Path(settings.PRIVATE_ROOT)
            / "projects"
            / str(project.pk)
            / f"snap_{str(snapshot.pk).replace('-', '')}"
        )

    def _snapshot_paths(self) -> set[str]:
        if self._file_paths is None:
            self._file_paths = set(
                SourceFile.objects.filter(snapshot=self.snapshot).values_list(
                    "relative_path", flat=True
                )
            )
        return self._file_paths

    def _file_lines(self, path: str) -> list[str]:
        if path in self._lines_cache:
            return self._lines_cache[path]
        lines: list[str] = []
        if path and path in self._snapshot_paths():
            try:
                target = (self._storage_root / path).resolve()
                target.relative_to(self._storage_root.resolve())
                raw = target.read_bytes()
            except (OSError, ValueError):
                raw = b""
            if raw and b"\x00" not in raw[:8192]:
                lines = raw.decode("utf-8", errors="replace").splitlines()
        self._lines_cache[path] = lines
        return lines

    def register_file(self, path: str, start: int, end: int) -> dict:
        path = _clean(path)
        lines_label = _range_label(start, end) if path else ""
        source_id = f"{path}:{lines_label}" if lines_label else (path or "source")
        existing = self.sources.get(source_id)
        if existing is not None:
            return existing
        excerpt: list[dict] = []
        if path:
            file_lines = self._file_lines(path)
            if file_lines:
                last_line = len(file_lines)
                bounded_start = min(max(1, start), last_line)
                bounded_end = min(max(bounded_start, end), last_line)
                for number in range(
                    bounded_start,
                    min(bounded_end, bounded_start + MAX_SOURCE_LINES - 1) + 1,
                ):
                    excerpt.append(
                        {"num": number, "text": file_lines[number - 1]}
                    )
        in_snapshot = bool(path) and path in self._snapshot_paths()
        params = {"file": path}
        if path:
            params["line"] = str(start)
        explorer_href = (
            self.explorer_url + "?" + urlencode(params) if in_snapshot else ""
        )
        source = {
            "id": source_id,
            "kind": "file",
            "file": path or "Source",
            "lines": lines_label,
            "label": source_id,
            "excerpt": excerpt,
            "explorerHref": explorer_href,
        }
        self.sources[source_id] = source
        return source

    def register_memory(self, memory_id: str, fallback_title: str = "") -> dict:
        source_id = f"memory:{memory_id}"
        existing = self.sources.get(source_id)
        if existing is not None:
            return existing
        entry = None
        try:
            entry = MemoryEntry.objects.filter(
                project=self.project, pk=memory_id
            ).first()
        except (ValidationError, ValueError):
            entry = None
        title = entry.title if entry is not None else (
            _clean(fallback_title) or "Recorded decision"
        )
        excerpt: list[dict] = []
        decision = ""
        if entry is not None:
            decision = (entry.decision or "").strip()
            for number, line in enumerate(decision.splitlines(), start=1):
                if number > MAX_SOURCE_LINES:
                    break
                excerpt.append({"num": number, "text": line})
        detail_href = ""
        if entry is not None:
            detail_href = reverse("memory:detail", args=[self.project.pk, entry.pk])
        source = {
            "id": source_id,
            "kind": "memory",
            "file": title,
            "lines": "",
            "label": title,
            "excerpt": excerpt,
            "explorerHref": "",
            "detailHref": detail_href,
        }
        self.sources[source_id] = source
        return source

    def register_fallback(self, source_id: str, label: str) -> dict:
        existing = self.sources.get(source_id)
        if existing is not None:
            return existing
        source = {
            "id": source_id,
            "kind": "text",
            "file": label or "Source",
            "lines": "",
            "label": label or "Source",
            "excerpt": [],
            "explorerHref": "",
        }
        self.sources[source_id] = source
        return source


def enrich_citation(raw_citation, n: int, registry: SourceRegistry) -> dict:
    raw = dict(raw_citation) if isinstance(raw_citation, dict) else {
        "label": str(raw_citation or "")
    }
    memory_id = str(raw.get("memory_entry_id") or "").strip()
    if memory_id:
        source = registry.register_memory(
            memory_id, str(raw.get("title") or "")
        )
        label = str(raw.get("title") or source["label"])
        item = dict(raw)
        item.update(
            {
                "n": n,
                "sourceId": source["id"],
                "label": label,
                "sourceLabel": source["label"],
                "explorerHref": "",
                "claim": "",
                "file": source["file"],
                "lines": "",
                "symbol": "",
                "url": source.get("detailHref") or "",
                "detailHref": source.get("detailHref") or "",
            }
        )
        return item

    path = _clean(raw.get("file_path") or raw.get("file") or "")
    symbol = _clean(raw.get("symbol") or "")
    if path:
        start = _to_int(raw.get("start_line") or raw.get("line"), 1)
        end = _to_int(raw.get("end_line"), start)
        if end < start:
            end = start
        source = registry.register_file(path, start, end)
        lines_label = source["lines"]
        source_label = source["label"]
        label = source_label + (f" · {symbol}" if symbol else "")
        item = dict(raw)
        item.update(
            {
                "n": n,
                "sourceId": source["id"],
                "label": label,
                "sourceLabel": source_label,
                "explorerHref": source["explorerHref"],
                "claim": symbol,
                "file": path,
                "lines": lines_label,
                "symbol": symbol,
                "url": source["explorerHref"],
            }
        )
        return item

    source_id = f"citation-{n}"
    label = _clean(raw.get("label") or raw.get("title") or "Source")
    source = registry.register_fallback(source_id, label)
    item = dict(raw)
    item.update(
        {
            "n": n,
            "sourceId": source_id,
            "label": label,
            "sourceLabel": label,
            "explorerHref": "",
            "claim": "",
            "file": label,
            "lines": "",
            "symbol": "",
            "url": str(raw.get("url") or ""),
        }
    )
    return item


def _message_meta(message) -> str:
    meta = message.meta if isinstance(message.meta, dict) else {}
    parts: list[str] = []
    if message.created_at is not None:
        parts.append(format_when(message.created_at))
    provider = _clean(meta.get("provider"))
    if provider:
        parts.append(provider)
    run_id = _clean(meta.get("run_id"))
    if run_id:
        parts.append("run " + run_id[:8])
    return " · ".join(parts)


def build_message_payload(message, registry: SourceRegistry) -> dict:
    role = message.role
    content = message.content or ""
    created_at = message.created_at
    meta_data = message.meta if isinstance(message.meta, dict) else {}
    base = {
        "id": str(message.pk),
        "role": role,
        "content": content,
        "created_at": created_at.strftime("%H:%M:%S") if created_at else "",
        "created_label": format_when(created_at) if created_at else "",
        "meta": meta_data,
        "metaLabel": _message_meta(message),
    }
    if role == "user":
        base.update(
            {
                "who": "You",
                "text": content,
            }
        )
        return base

    raw_citations = message.citations if isinstance(message.citations, list) else []
    citations = [
        enrich_citation(raw, index + 1, registry)
        for index, raw in enumerate(raw_citations)
    ]
    html, segments = _render_answer(content, citations)
    status = message.status or "ok"
    status_label, status_class, status_note = _status_meta(status)
    if status == "ok":
        status_note = ""
    text = content
    base.update(
        {
            "who": "DevInsight",
            "text": text,
            "html": html,
            "segments": segments,
            "citations": citations,
            "status": status,
            "statusLabel": status_label,
            "statusClass": status_class,
            "statusNote": status_note,
            "meta_data": meta_data,
        }
    )
    return base


def _session_messages(session) -> list:
    if hasattr(session, "ordered_messages"):
        return list(session.ordered_messages)
    return list(session.messages.order_by("created_at"))


def _session_title(session) -> str:
    title = _clean(session.title)
    return title or "Untitled conversation"


def _session_meta(messages: list, session) -> str:
    count = len(messages)
    return (
        f"{count} message{'s' if count != 1 else ''} · updated "
        f"{format_when(session.updated_at)}"
    )


def build_session_payload(session, registry: SourceRegistry) -> dict:
    messages = _session_messages(session)
    message_items = [
        build_message_payload(message, registry) for message in messages
    ]
    title = _session_title(session)
    search_parts = [title]
    for item in message_items:
        if item["role"] == "user":
            search_parts.append(item.get("text") or "")
        else:
            search_parts.extend(
                str(citation.get("label") or "")
                for citation in item.get("citations") or []
            )
    return {
        "id": str(session.pk),
        "title": title,
        "updated": format_when(session.updated_at),
        "meta": _session_meta(messages, session),
        "messageCount": len(message_items),
        "messages": message_items,
        "search": " ".join(search_parts).lower(),
        "is_active": False,
    }


def build_session_summary(session) -> dict:
    messages = _session_messages(session)
    return {
        "id": str(session.pk),
        "title": _session_title(session),
        "updated": format_when(session.updated_at),
        "meta": _session_meta(messages, session),
        "messageCount": len(messages),
    }


def build_chat_examples(snapshot) -> list[dict]:
    """Example questions derived from real files/symbols in this snapshot."""
    if snapshot is None:
        return []
    examples: list[dict] = []
    seen: set[str] = set()

    def add(question: str, why: str) -> None:
        question = _clean(question)
        if not question or question in seen or len(examples) >= 4:
            return
        seen.add(question)
        examples.append({"question": question, "why": why})

    source_files = list(
        SourceFile.objects.filter(snapshot=snapshot)
        .exclude(kind=SourceFile.Kind.MANIFEST)
        .order_by("relative_path")
    )
    preferred_files = [
        row for row in source_files
        if row.kind == SourceFile.Kind.SOURCE
        and not row.relative_path.endswith("__init__.py")
    ]
    files = preferred_files or source_files
    symbols = list(
        Symbol.objects.filter(snapshot=snapshot)
        .exclude(kind="module")
        .select_related("file")
        .order_by("file__relative_path", "start_line")
    )

    if files:
        first_file = files[0].relative_path
        add(f"What does {first_file} do?", "Starts from a file in this snapshot.")
    if symbols:
        first_symbol = symbols[0]
        add(
            f"How does {first_symbol.qualified_name} work?",
            f"Explains a symbol recorded in {first_symbol.file.relative_path}.",
        )
    if len(files) > 1:
        second_file = files[1].relative_path
        add(
            f"What would break if {second_file} changed?",
            "Connects the question to Change impact.",
        )
    elif files:
        first_file = files[0].relative_path
        add(
            f"Which files import {first_file}?",
            "Uses the import relationships recorded in this snapshot.",
        )
    if len(symbols) > 1:
        second_symbol = symbols[1]
        add(
            f"Where is {second_symbol.name} used?",
            f"Asks about usages of a symbol in {second_symbol.file.relative_path}.",
        )
    memory_entry = (
        MemoryEntry.objects.filter(
            project=snapshot.project, status=MemoryEntry.Status.ACTIVE
        )
        .order_by("-updated_at")
        .first()
    )
    if memory_entry is not None:
        add(
            f"What did we decide about {memory_entry.title}?",
            "Grounds a recorded decision from organisational memory.",
        )
    return examples


def build_chat_presentation(
    project,
    snapshot,
    sessions,
    active_session=None,
) -> dict:
    if snapshot is None:
        return {
            "state": "draft",
            "sessions": [],
            "default_session": None,
            "default_session_id": None,
            "session_total": 0,
            "examples": [],
            "sources": {},
            "payload": None,
            "snapshot_label": "No active snapshot",
            "revision_label": "No active snapshot",
            "active_messages": [],
        }

    registry = SourceRegistry(project, snapshot)
    session_items = [
        build_session_payload(session, registry) for session in sessions
    ]
    active_id = str(active_session.pk) if active_session is not None else None
    default_session = None
    for item in session_items:
        if item["id"] == active_id:
            default_session = item
            break
    if default_session is None and session_items:
        default_session = session_items[0]
    if default_session is not None:
        active_id = default_session["id"]
    for item in session_items:
        item["is_active"] = item["id"] == active_id

    examples = build_chat_examples(snapshot)
    snapshot_label = f"Revision {snapshot.revision}"
    explorer_url = reverse("digital_twin:explorer", args=[project.pk])
    payload = {
        "sessions": session_items,
        "defaultSessionId": active_id,
        "examples": examples,
        "scripted": [],
        "insufficient": None,
        "sources": registry.sources,
        "snapshotLabel": snapshot_label,
        "revisionLabel": snapshot_label,
        "explorerUrl": explorer_url,
        "state": "ready",
    }
    return {
        "state": "ready",
        "sessions": session_items,
        "default_session": default_session,
        "default_session_id": active_id,
        "session_total": len(session_items),
        "examples": examples,
        "sources": registry.sources,
        "payload": payload,
        "snapshot_label": snapshot_label,
        "revision_label": snapshot_label,
        "active_messages": default_session["messages"] if default_session else [],
    }


def build_message_for_ajax(project, message, snapshot=None) -> tuple[dict, dict]:
    if snapshot is None:
        snapshot = message.session.snapshot
    registry = SourceRegistry(project, snapshot)
    payload = build_message_payload(message, registry)
    return payload, registry.sources
