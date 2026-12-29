"""Presentation models for the live Organizational Memory page.

Turns persisted ``MemoryEntry`` rows into the demo-compatible view model and
JSON payload used by the filter toolbar, cards, detail drawer and form modal.
Everything is derived from real project entries; no sample/fixture content is
used.
"""
from __future__ import annotations

import re

from django.urls import reverse

from apps.projects.presentation import format_when

AGENTS_NOTE = [
    {
        "title": "Labelled organisational source",
        "text": (
            "Agents retrieve memory entries alongside code chunks and present "
            "them separately, clearly labelled as team memory."
        ),
    },
    {
        "title": "Never code evidence",
        "text": (
            "A memory entry explains why a choice was made; it is never "
            "presented as a citation for what the code does."
        ),
    },
    {
        "title": "Archived stays auditable",
        "text": (
            "Archived entries are excluded from retrieval but kept in the "
            "project for the audit trail and can be restored."
        ),
    },
]

SUMMARY_LIMIT = 170


def _initials(name: str) -> str:
    parts = [part for part in re.split(r"[^A-Za-z0-9]+", name or "") if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _summary(decision: str) -> str:
    if len(decision) <= SUMMARY_LIMIT:
        return decision
    return decision[: SUMMARY_LIMIT - 3].rstrip() + "..."


def build_memory_entry(entry, project) -> dict:
    active = entry.status == "active"
    decision = (entry.decision or "").strip()
    rationale = (entry.rationale or "").strip()
    alternatives = (entry.alternatives or "").strip()
    tags = list(entry.tag_list)
    author = entry.author.username if entry.author_id else ""
    status_label = "Active" if active else "Archived"
    return {
        "id": str(entry.pk),
        "title": entry.title,
        "decision": decision,
        "decisionSummary": _summary(decision),
        "rationale": rationale,
        "alternatives": alternatives,
        "tags": tags,
        "status": entry.status,
        "statusLabel": status_label,
        "statusClass": "ok" if active else "neutral",
        "toggleLabel": "Archive" if active else "Restore",
        "author": author,
        "author_initials": _initials(author),
        "created": format_when(entry.created_at),
        "updated": format_when(entry.updated_at),
        "created_at": entry.created_at.isoformat() if entry.created_at else "",
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else "",
        "retrievalNote": (
            "Eligible for retrieval by the documentation, understanding and "
            "chat agents as a labelled organisational source."
            if active
            else "Archived entries are excluded from retrieval and kept for "
            "the record only."
        ),
        "search": " ".join(
            [
                entry.title or "",
                decision,
                rationale,
                alternatives,
                " ".join(tags),
                author,
                entry.status or "",
            ]
        ).lower(),
        "detailUrl": reverse("memory:detail", args=[project.pk, entry.pk]),
        "editUrl": reverse("memory:edit", args=[project.pk, entry.pk]),
        "archiveUrl": reverse("memory:archive", args=[project.pk, entry.pk]),
    }


def _counts(items: list[dict]) -> dict:
    return {
        "active": sum(1 for item in items if item["status"] == "active"),
        "archived": sum(1 for item in items if item["status"] == "archived"),
        "all": len(items),
    }


def _tags(items: list[dict], active_tag: str) -> list[dict]:
    counts: dict[str, int] = {}
    seen: dict[str, str] = {}
    for item in items:
        for tag in item["tags"]:
            key = tag.lower()
            seen.setdefault(key, tag)
            counts[key] = counts.get(key, 0) + 1
    ordered = sorted(
        counts.items(), key=lambda pair: (-pair[1], seen[pair[0]].lower())
    )
    return [
        {
            "name": seen[key],
            "count": count,
            "active": bool(active_tag)
            and seen[key].lower() == active_tag.lower(),
        }
        for key, count in ordered
    ]


def build_memory_presentation(
    project,
    snapshot,
    entries,
    all_entries,
    query: str = "",
    tag: str = "",
    status: str = "active",
) -> dict:
    all_items = [build_memory_entry(entry, project) for entry in all_entries]
    entry_items = [build_memory_entry(entry, project) for entry in entries]
    counts = _counts(all_items)
    tags = _tags(all_items, tag)
    state = "draft" if snapshot is None and not all_items else "ready"
    revision_label = (
        f"Revision {snapshot.revision}" if snapshot is not None else "No active snapshot"
    )
    live_notice = None
    if snapshot is None and all_items:
        live_notice = {
            "title": "No active snapshot yet",
            "text": (
                "Decisions are saved with this project and will be available "
                "to agents after the first analysis completes."
            ),
        }
    payload = {
        "entries": entry_items,
        "tags": [{"name": item["name"], "count": item["count"]} for item in tags],
        "counts": counts,
        "revisionLabel": revision_label,
        "state": state,
        "query": query,
        "activeTag": tag,
        "status": status,
        "showing": len(entry_items),
        "listUrl": reverse("memory:list", args=[project.pk]),
        "createUrl": reverse("memory:create", args=[project.pk]),
    }
    return {
        "state": state,
        "entries": entry_items,
        "tags": tags,
        "counts": counts,
        "showing": len(entry_items),
        "agents_note": [dict(item) for item in AGENTS_NOTE],
        "live_notice": live_notice,
        "revision_label": revision_label,
        "query": query,
        "active_tag": tag,
        "status": status,
        "payload": payload if state == "ready" else None,
    }
