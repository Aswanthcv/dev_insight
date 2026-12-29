"""View-model helpers for the live Digital Twin and Architecture pages.

Turns persisted snapshot rows into plain dictionaries the templates and the
small vanilla-JS controllers render. No business logic or persistence lives
here; all queries are snapshot-scoped and read-only.
"""
from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import Count
from django.template.defaultfilters import filesizeformat
from django.urls import reverse

from apps.projects.presentation import format_timestamp

from .models import GraphEdge, GraphNode, SourceFile

VERIFICATION_TONES = {
    "verified": "ok",
    "inferred": "warn",
    "unresolved": "danger",
}

VERIFICATION_NOTES = {
    "verified": "A direct reference was found in the parsed source of this snapshot.",
    "inferred": "No direct statement was found; the link is inferred from naming or usage patterns.",
    "unresolved": "A reference exists in the code, but the target could not be resolved inside this snapshot.",
}

KIND_LEGEND = (
    ("file", "file", "#6b7280"),
    ("symbol", "symbol", "#7c3aed"),
    ("package", "package", "#2f5bd0"),
    ("route_external", "route / external", "#0e7490"),
    ("unresolved", "unresolved", "#b3261e"),
)

VERIFICATION_LEGEND = (
    ("verified", "verified"),
    ("inferred", "inferred"),
    ("unresolved", "unresolved"),
)


def explorer_file_url(project, path: str, line: int | None = None) -> str:
    base = reverse("digital_twin:explorer", args=[project.pk])
    params = {"file": path}
    if line is not None:
        params["line"] = str(line)
    return f"{base}?{urlencode(params)}"


# --------------------------------------------------------------------------- #
# Digital Twin summary, tabs and row inspector
# --------------------------------------------------------------------------- #


def build_twin_tabs(snapshot) -> dict:
    """Tab definitions with real counts plus parser coverage for the summary."""
    labels = (
        ("files", "Files"),
        ("symbols", "Symbols"),
        ("edges", "Relationships"),
        ("dependencies", "Dependencies"),
        ("commits", "Commits"),
        ("unresolved", "Unresolved"),
    )
    if snapshot is None:
        return {"tabs": [], "tab_counts": {}, "parser_coverage": None}

    counts = {
        "files": SourceFile.objects.filter(snapshot=snapshot).count(),
        "symbols": snapshot.symbols.count(),
        "edges": snapshot.graph_edges.count(),
        "dependencies": snapshot.dependencies.count(),
        "commits": snapshot.commits.count(),
        "unresolved": snapshot.graph_edges.filter(
            verification=GraphEdge.Verification.UNRESOLVED
        ).count(),
    }
    parsed = SourceFile.objects.filter(
        snapshot=snapshot, parse_status="parsed"
    ).count()
    tabs = [
        {"key": key, "label": label, "count": counts[key]} for key, label in labels
    ]
    coverage = {
        "parsed": parsed,
        "total": counts["files"],
        "issues": max(0, counts["files"] - parsed),
    }
    return {"tabs": tabs, "tab_counts": counts, "parser_coverage": coverage}


def _evidence_text(evidence: list) -> str:
    lines: list[str] = []
    for item in (evidence or [])[:8]:
        if isinstance(item, dict):
            path = item.get("file") or item.get("path") or ""
            line = item.get("line") or item.get("start_line") or ""
            snippet = (item.get("text") or item.get("snippet") or "").strip()
            where = f"{path}:{line}" if path and line else str(path or "")
            if where and snippet:
                lines.append(f"{where} — {snippet}")
            elif where or snippet:
                lines.append(where or snippet)
        elif item:
            lines.append(str(item))
    return "\n".join(lines) or "No line evidence was recorded for this relationship."


def _file_item(project, row) -> dict:
    parse_label = {
        "parsed": "Parsed",
        "skipped": "Skipped",
    }.get(row.parse_status, row.parse_status.title())
    tone = {"parsed": "ok", "skipped": "neutral"}.get(
        row.parse_status, "danger"
    )
    symbol_count = getattr(row, "symbol_count", None)
    if symbol_count is None:
        symbol_count = row.symbols.count()
    directory = row.relative_path.rsplit("/", 1)[0] if "/" in row.relative_path else ""
    facts = [
        {"label": "Path", "value": row.relative_path, "mono": True},
        {
            "label": "Directory",
            "value": directory or "Project root",
            "mono": bool(directory),
        },
        {"label": "Language", "value": row.language},
        {"label": "Kind", "value": row.get_kind_display()},
        {"label": "Lines", "value": str(row.line_count)},
        {"label": "Size", "value": filesizeformat(row.size)},
        {"label": "Symbols", "value": str(symbol_count)},
        {"label": "Parse status", "value": parse_label},
    ]
    sections = []
    if row.parse_error:
        sections.append(
            {"title": "Parse note", "body": row.parse_error, "code": False}
        )
    return {
        "eyebrow": "File",
        "title": row.relative_path.rsplit("/", 1)[-1],
        "subtitle": row.relative_path,
        "badges": [
            {"text": row.language, "tone": "neutral"},
            {"text": row.get_kind_display(), "tone": "outline"},
            {"text": parse_label, "tone": tone},
        ],
        "facts": facts,
        "sections": sections,
        "link": {
            "href": explorer_file_url(project, row.relative_path),
            "label": "Open file in Explorer",
        },
    }


def _symbol_item(project, row) -> dict:
    sections = []
    if row.signature:
        sections.append(
            {"title": "Signature", "body": row.signature, "code": True}
        )
    if row.docstring:
        sections.append(
            {"title": "Docstring", "body": row.docstring, "code": False}
        )
    return {
        "eyebrow": "Symbol",
        "title": row.name,
        "subtitle": row.qualified_name,
        "badges": [
            {"text": row.get_kind_display(), "tone": "outline"},
            {
                "text": f"Lines {row.start_line}–{row.end_line}",
                "tone": "neutral",
            },
        ],
        "facts": [
            {"label": "Name", "value": row.name, "mono": True},
            {"label": "Qualified name", "value": row.qualified_name, "mono": True},
            {"label": "Kind", "value": row.get_kind_display()},
            {"label": "File", "value": row.file.relative_path, "mono": True},
            {
                "label": "Lines",
                "value": f"{row.start_line}–{row.end_line}",
            },
        ],
        "sections": sections,
        "link": {
            "href": explorer_file_url(
                project, row.file.relative_path, row.start_line
            ),
            "label": "Open lines in Explorer",
        },
    }


def _node_file_path(node) -> str:
    """Best source file path for a graph node (symbols store a qualified name in ``path``)."""
    if node.file_id:
        return node.file.relative_path
    if node.kind in ("file", "package") and node.path:
        return node.path
    return ""


def _edge_item(project, row, tab: str) -> dict:
    verification = row.verification
    tone = VERIFICATION_TONES.get(verification, "neutral")
    verification_label = row.get_verification_display()
    link_path = _node_file_path(row.source) or _node_file_path(row.target)
    link = None
    if link_path:
        line = None
        if row.source.symbol_id and row.source.symbol:
            line = row.source.symbol.start_line
        link = {
            "href": explorer_file_url(project, link_path, line),
            "label": "Open source file in Explorer",
        }
    sections = [
        {
            "title": "Evidence",
            "body": _evidence_text(row.evidence),
            "code": True,
        },
        {
            "title": "What the verification means",
            "body": VERIFICATION_NOTES.get(verification, ""),
            "code": False,
        },
    ]
    return {
        "eyebrow": "Unresolved reference" if tab == "unresolved" else "Relationship",
        "title": f"{row.source.label} → {row.target.label}",
        "subtitle": f"{row.get_type_display()} · {verification_label}",
        "badges": [
            {"text": row.get_type_display(), "tone": "outline"},
            {"text": verification_label, "tone": tone},
            {"text": f"source · {row.source.get_kind_display()}", "tone": "neutral"},
            {"text": f"target · {row.target.get_kind_display()}", "tone": "neutral"},
        ],
        "facts": [
            {"label": "Source", "value": row.source.label, "mono": True},
            {"label": "Source kind", "value": row.source.get_kind_display()},
            {"label": "Relationship", "value": row.get_type_display()},
            {"label": "Target", "value": row.target.label, "mono": True},
            {"label": "Target kind", "value": row.target.get_kind_display()},
            {
                "label": "Confidence",
                "value": f"{round(float(row.confidence) * 100)}%",
            },
        ],
        "sections": sections,
        "link": link,
    }


def _dependency_item(row) -> dict:
    version = row.version_constraint or "any version"
    return {
        "eyebrow": "Dependency",
        "title": row.package,
        "subtitle": f"{version} · {row.get_ecosystem_display()}",
        "badges": [
            {"text": row.get_ecosystem_display(), "tone": "neutral"},
            {"text": row.get_kind_display(), "tone": "outline"},
        ],
        "facts": [
            {"label": "Package", "value": row.package, "mono": True},
            {"label": "Version", "value": version, "mono": True},
            {"label": "Ecosystem", "value": row.get_ecosystem_display()},
            {"label": "Scope", "value": row.get_kind_display()},
            {"label": "Manifest", "value": row.manifest_path, "mono": True},
        ],
        "sections": [],
        "link": None,
    }


def _commit_item(row) -> dict:
    sections = []
    if row.body:
        sections.append({"title": "Commit message", "body": row.body, "code": False})
    return {
        "eyebrow": "Commit",
        "title": row.subject,
        "subtitle": f"{row.sha[:12]} · {row.author or 'Unknown author'}",
        "badges": [
            {"text": row.sha[:8], "tone": "outline"},
        ],
        "facts": [
            {"label": "SHA", "value": row.sha, "mono": True},
            {"label": "Author", "value": row.author or "—"},
            {"label": "When", "value": format_timestamp(row.timestamp)},
        ],
        "sections": sections,
        "link": None,
    }


def build_twin_inspector_items(project, tab: str, rows: list) -> list[dict]:
    """Row-inspector payload for the current page of a Digital Twin tab."""
    items: list[dict] = []
    for row in rows:
        if tab == "files":
            items.append(_file_item(project, row))
        elif tab == "symbols":
            items.append(_symbol_item(project, row))
        elif tab in ("edges", "unresolved"):
            items.append(_edge_item(project, row, tab))
        elif tab == "dependencies":
            items.append(_dependency_item(row))
        elif tab == "commits":
            items.append(_commit_item(row))
    return items


# --------------------------------------------------------------------------- #
# Architecture legends
# --------------------------------------------------------------------------- #


def build_architecture_model(snapshot) -> dict:
    """Legend counts and edge-type filters for the live Architecture page."""
    if snapshot is None:
        return {
            "legend_kinds": [],
            "verification_legend": [],
            "edge_type_rows": [],
        }
    kind_counts = {
        row["kind"]: row["n"]
        for row in GraphNode.objects.filter(snapshot=snapshot)
        .values("kind")
        .annotate(n=Count("id"))
    }
    verification_counts = {
        row["verification"]: row["n"]
        for row in GraphEdge.objects.filter(snapshot=snapshot)
        .values("verification")
        .annotate(n=Count("id"))
    }
    edge_type_counts = {
        row["type"]: row["n"]
        for row in GraphEdge.objects.filter(snapshot=snapshot)
        .values("type")
        .annotate(n=Count("id"))
    }
    legend_kinds = []
    for key, label, color in KIND_LEGEND:
        if key == "route_external":
            if not (kind_counts.get("route", 0) or kind_counts.get("external", 0)):
                continue
            count = kind_counts.get("route", 0) + kind_counts.get("external", 0)
        else:
            count = kind_counts.get(key, 0)
            if not count:
                continue
        legend_kinds.append({"key": key, "label": label, "color": color, "count": count})
    verification_legend = [
        {"key": key, "label": label, "count": verification_counts.get(key, 0)}
        for key, label in VERIFICATION_LEGEND
        if verification_counts.get(key, 0)
    ]
    edge_type_rows = [
        {
            "value": value,
            "key": value.lower(),
            "label": label,
            "count": edge_type_counts.get(value, 0),
        }
        for value, label in GraphEdge.Type.choices
    ]
    return {
        "legend_kinds": legend_kinds,
        "verification_legend": verification_legend,
        "edge_type_rows": edge_type_rows,
    }
