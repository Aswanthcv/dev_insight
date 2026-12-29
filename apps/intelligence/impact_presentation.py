"""Presentation models for the live Change Impact experience.

Turns persisted ``ImpactReport`` rows and their deterministic ``findings``
JSON into the same compose/results/report view shapes the demo uses: risk
labels, direct and transitive cards, evidence paths, files to review,
suggested tests, uncertainty and explicit analysis limits. Nothing here
invents findings or metrics; every value is derived from the stored report
and the snapshot it belongs to.
"""
from __future__ import annotations

import json
from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse

from apps.digital_twin.models import SourceFile, Symbol
from apps.projects.presentation import format_timestamp, format_when

from .documentation_presentation import merge_target_options
from .rendering import render_markdown

RISK_META = {
    "high": {"label": "High risk", "class": "danger", "tone": "high"},
    "medium": {"label": "Medium risk", "class": "warn", "tone": "medium"},
    "low": {"label": "Low risk", "class": "ok", "tone": "low"},
}
UNRATED_RISK = {"label": "Unrated", "class": "neutral", "tone": "unknown"}

VERIFICATION_META = {
    "verified": ("Verified", "ok"),
    "inferred": ("Inferred", "warn"),
    "unresolved": ("Unresolved", "danger"),
}

KIND_LABELS = {
    "file": "File",
    "symbol": "Symbol",
    "class": "Class",
    "function": "Function",
    "method": "Method",
    "module": "Module",
    "route": "Route",
    "package": "Package",
    "external": "External",
    "unresolved": "Unresolved",
}

EDGE_VERBS = {
    "CALLS": "Calls",
    "IMPORTS": "Imports",
    "INHERITS": "Inherits from",
    "REFERENCES": "References",
    "DEPENDS_ON": "Depends on",
    "DEFINES_ROUTE": "Defines a route for",
    "CONTAINS": "Contains",
}

FILE_STATUS_CLASS = {
    "direct": "accent",
    "transitive": "neutral",
    "inferred": "warn",
}

REPORT_STATUS_CLASS = {
    "ready": "ok",
    "running": "accent",
    "failed": "danger",
}


def _clean(value) -> str:
    return " ".join(str(value or "").split())


def _to_int(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _range_label(start: int | None, end: int | None) -> str:
    if not start:
        return ""
    if not end or end == start:
        return str(start)
    return f"{start}-{end}"


def _kind_label(kind: str) -> str:
    key = (kind or "").lower()
    if key in KIND_LABELS:
        return KIND_LABELS[key]
    return key.replace("_", " ").title() if key else "Component"


def _verification(value) -> tuple[str, str]:
    key = _clean(value).lower() or "verified"
    return VERIFICATION_META.get(
        key, (key.replace("_", " ").title(), "neutral")
    )


def _risk_meta(risk_key: str) -> dict:
    return RISK_META.get(risk_key) or UNRATED_RISK


def _risk_for_score(score) -> tuple[str, dict]:
    try:
        numeric = float(score)
    except (TypeError, ValueError):
        numeric = 0.0
    if numeric >= 7:
        key = "high"
    elif numeric >= 3.5:
        key = "medium"
    else:
        key = "low"
    return key, _risk_meta(key)


def _explorer_href(explorer_url: str, path: str, line: int | None = None) -> str:
    params: dict[str, str] = {}
    if path:
        params["file"] = path
    if line:
        params["line"] = str(line)
    if not params:
        return explorer_url
    return explorer_url + "?" + urlencode(params)


def _first_evidence(step) -> dict:
    if not isinstance(step, dict):
        return {}
    evidence = step.get("evidence") or []
    for item in evidence:
        if isinstance(item, dict):
            return item
    return {}


def _load_lookups(snapshot):
    file_rows = SourceFile.objects.filter(snapshot=snapshot).values_list(
        "relative_path", "kind", "line_count"
    )
    file_map = {
        path: {"kind": kind or "", "line_count": line_count or 0}
        for path, kind, line_count in file_rows
    }

    symbol_map: dict[str, dict] = {}
    symbols_by_file_name: dict[tuple[str, str], list[dict]] = {}
    rows = Symbol.objects.filter(snapshot=snapshot).values_list(
        "qualified_name",
        "name",
        "kind",
        "file__relative_path",
        "start_line",
        "end_line",
    )
    for qualified_name, name, kind, file_path, start_line, end_line in rows:
        info = {
            "qualified_name": qualified_name,
            "name": name or "",
            "kind": kind or "",
            "file": file_path or "",
            "start_line": start_line,
            "end_line": end_line,
        }
        symbol_map[qualified_name] = info
        symbols_by_file_name.setdefault(
            (info["file"], info["name"]), []
        ).append(info)
    return file_map, symbol_map, symbols_by_file_name


def _resolve_file_path(path: str, file_map: dict, symbol_map: dict) -> str:
    """Map symbol qualified names stored as ``file_path`` back to real files."""
    path = _clean(path)
    if not path:
        return ""
    if path in file_map:
        return path
    info = symbol_map.get(path)
    if info and info.get("file") in file_map:
        return info["file"]
    return path


def _item_href(
    explorer_url: str,
    raw: dict,
    file_map: dict,
    symbol_map: dict,
    symbols_by_file_name: dict,
):
    file_path = _resolve_file_path(raw.get("file_path"), file_map, symbol_map)
    path = raw.get("path") if isinstance(raw.get("path"), list) else []
    step = path[-1] if path and isinstance(path[-1], dict) else {}
    evidence = _first_evidence(step)
    evidence_file = _resolve_file_path(
        evidence.get("file"), file_map, symbol_map
    )
    if file_path not in file_map and evidence_file:
        file_path = evidence_file
    if not file_path:
        file_path = evidence_file
    if not file_path and _clean(raw.get("kind")).lower() == "file":
        file_path = _clean(raw.get("label"))
    line = _to_int(evidence.get("line"))
    lines = ""
    if _clean(raw.get("kind")).lower() == "symbol" and file_path:
        candidates = symbols_by_file_name.get(
            (file_path, _clean(raw.get("label"))), []
        )
        if candidates:
            chosen = candidates[0]
            if line:
                for candidate in candidates:
                    start = candidate.get("start_line") or 0
                    end = candidate.get("end_line") or start
                    if start and start <= line <= (end or start):
                        chosen = candidate
                        break
            lines = _range_label(
                chosen.get("start_line"), chosen.get("end_line")
            )
            line = line or chosen.get("start_line")
    if not lines and line:
        lines = str(line)
    return file_path, lines, line, _explorer_href(explorer_url, file_path, line)


def _node_display(label: str, file_path: str, line: int | None) -> str:
    label = _clean(label) or "Component"
    file_path = _clean(file_path)
    if file_path and line:
        if label == file_path:
            return f"{file_path}:{line}"
        return f"{file_path}:{line} {label}"
    if file_path and label != file_path:
        return f"{file_path} — {label}"
    return label


def _direct_why(
    raw: dict,
    target_label: str,
    file_map: dict | None = None,
    symbol_map: dict | None = None,
) -> str:
    path = raw.get("path") if isinstance(raw.get("path"), list) else []
    if path and isinstance(path[-1], dict):
        step = path[-1]
        edge = _clean(step.get("type")) or "RELATIONSHIP"
        verb = EDGE_VERBS.get(edge, edge.replace("_", " ").title())
        to_label = _clean(step.get("to")) or target_label or "the target"
        phrase = f"{verb} {to_label}"
        evidence = _first_evidence(step)
        file_path = _resolve_file_path(
            evidence.get("file"), file_map or {}, symbol_map or {}
        )
        line = evidence.get("line")
        if file_path and line:
            phrase += f" at {file_path}:{line}"
        text = _clean(evidence.get("text"))
        if text:
            if len(text) > 140:
                text = text[:137].rstrip() + "…"
            phrase += f" — {text}"
        return phrase + "."
    verification, _label = _verification(raw.get("verification"))
    return (
        f"Directly connected to {target_label or 'the target'} "
        f"({verification.lower()} relationship)."
    )


def _via_label(raw: dict, target_label: str) -> str:
    path = raw.get("path") if isinstance(raw.get("path"), list) else []
    if path and isinstance(path[-1], dict):
        via = _clean(path[-1].get("to"))
        if via:
            return via
    return target_label or "the target"


def _evidence_path(
    raw: dict,
    target: dict,
    explorer_url: str,
    file_map: dict,
    symbol_map: dict,
    symbols_by_file_name: dict,
) -> dict | None:
    path = raw.get("path") if isinstance(raw.get("path"), list) else []
    if not path:
        return None
    label = _clean(raw.get("label")) or _clean(raw.get("node_key")) or "Component"
    verification = _clean(raw.get("verification")) or "verified"
    verification_label, verification_class = _verification(verification)

    steps = [
        {
            "type": "node",
            "label": _node_display(
                target.get("label") or target.get("key"),
                target.get("file") or "",
                target.get("line") or None,
            ),
            "href": target.get("href") or explorer_url,
        }
    ]
    note_parts: list[str] = []
    ordered = [step for step in path if isinstance(step, dict)]
    for step in ordered:
        edge = _clean(step.get("type")) or "REFERENCES"
        edge_verification = _clean(step.get("verification")) or "verified"
        edge_label = edge
        if edge_verification != "verified":
            edge_label += f" · {edge_verification}"
        steps.append({"type": "edge", "label": edge_label})

        from_label = _clean(step.get("from")) or "Component"
        evidence = _first_evidence(step)
        file_path = _resolve_file_path(
            evidence.get("file"), file_map, symbol_map
        )
        line = _to_int(evidence.get("line"))
        lines = ""
        if file_path:
            candidates = symbols_by_file_name.get((file_path, from_label), [])
            if candidates and line:
                for candidate in candidates:
                    start = candidate.get("start_line") or 0
                    end = candidate.get("end_line") or start
                    if start and start <= line <= (end or start):
                        lines = _range_label(start, end)
                        break
        display_line = line
        if lines:
            first = _to_int(str(lines).split("-")[0])
            display_line = first or display_line
        steps.append(
            {
                "type": "node",
                "label": _node_display(from_label, file_path, display_line),
                "href": _explorer_href(explorer_url, file_path, line),
            }
        )

        quote = _clean(evidence.get("text"))
        if len(quote) > 120:
            quote = quote[:117].rstrip() + "…"
        location = f"{file_path}:{line}" if file_path and line else file_path
        note_part = f"{edge} ({edge_verification})"
        if location:
            note_part += f" at {location}"
        if quote:
            note_part += f" — {quote}"
        note_parts.append(note_part)

    note = "Path: " + "; ".join(note_parts) + "." if note_parts else (
        f"{verification_label} relationship recorded in this snapshot."
    )
    return {
        "label": label,
        "verification": verification,
        "verificationLabel": verification_label,
        "verificationClass": verification_class,
        "steps": steps,
        "note": note,
    }


def _report_title(target_label: str, proposed_change: str) -> str:
    text = _clean(proposed_change)
    if not text:
        return target_label or "Impact report"
    if len(text) <= 78:
        return text
    shortened = text[:75]
    cut = shortened.rfind(" ")
    if cut >= 35:
        shortened = shortened[:cut]
    return shortened.rstrip(" .,:;") + "…"


def _risk_reason(
    risk_key: str,
    direct_count: int,
    transitive_count: int,
    edges: int,
    cycles: bool,
    truncated: bool,
    uncertainty: list[str],
) -> str:
    total = direct_count + transitive_count
    if total == 0:
        return (
            "No statically resolvable dependents were found for this target "
            "in this snapshot."
        )
    parts = [
        f"The traversal reached {direct_count} direct and "
        f"{transitive_count} transitive dependent"
        f"{'' if total == 1 else 's'} across {edges} edge"
        f"{'' if edges == 1 else 's'}."
    ]
    if risk_key == "high":
        parts.append(
            "The change is rated high risk because it reaches several "
            "dependents through strongly weighted relationships."
        )
    elif risk_key == "medium":
        parts.append(
            "The change is rated medium risk because its dependency surface "
            "is limited but real."
        )
    elif risk_key == "low":
        parts.append(
            "The change is rated low risk because it touches a small, lightly "
            "connected surface."
        )
    else:
        parts.append("No qualitative risk rating was recorded for this report.")
    if cycles:
        parts.append("A cycle was detected during traversal.")
    if truncated:
        parts.append(
            "Traversal stopped at the configured depth, so deeper impacts may exist."
        )
    joined_uncertainty = " ".join(uncertainty).lower()
    if "inferred" in joined_uncertainty or "unresolved" in joined_uncertainty:
        parts.append(
            "Some relationships are inferred or unresolved, so treat the list "
            "as partial."
        )
    return " ".join(parts)


def _build_report_view(
    report,
    project,
    snapshot,
    explorer_url: str,
    file_map: dict,
    symbol_map: dict,
    symbols_by_file_name: dict,
) -> dict:
    findings = report.findings if isinstance(report.findings, dict) else {}
    raw_target = findings.get("target")
    if not isinstance(raw_target, dict):
        raw_target = {}

    target_kind = _clean(report.target_kind).lower()
    if target_kind not in ("file", "symbol"):
        target_kind = "file"
    target_key = _clean(report.target_key) or _clean(raw_target.get("path"))
    target_label = (
        _clean(report.target_label)
        or _clean(raw_target.get("label"))
        or target_key
    )
    target_kind_label = _kind_label(target_kind)

    file_path = ""
    target_lines = ""
    target_line: int | None = None
    if target_kind == "file":
        file_path = target_key
    else:
        info = symbol_map.get(target_key)
        if info:
            file_path = info.get("file") or ""
            target_lines = _range_label(
                info.get("start_line"), info.get("end_line")
            )
            target_line = _to_int(info.get("start_line"))
        else:
            fallback_path = _clean(raw_target.get("path"))
            if fallback_path and "/" in fallback_path:
                file_path = fallback_path

    target = {
        "kind": target_kind,
        "kind_label": target_kind_label,
        "key": target_key,
        "label": target_label,
        "file": file_path or target_key,
        "lines": target_lines,
        "line": target_line or 0,
        "href": _explorer_href(explorer_url, file_path, target_line),
        "fileHref": _explorer_href(explorer_url, file_path),
    }

    risk_key = _clean(findings.get("risk")).lower()
    risk = _risk_meta(risk_key)
    risk_value = risk_key if risk_key in RISK_META else "unknown"

    raw_direct = [
        item
        for item in (findings.get("direct") or [])
        if isinstance(item, dict)
    ]
    raw_transitive = [
        item
        for item in (findings.get("transitive") or [])
        if isinstance(item, dict)
    ]

    direct: list[dict] = []
    for raw in raw_direct:
        label = _clean(raw.get("label")) or _clean(raw.get("node_key")) or "Component"
        kind = _clean(raw.get("kind")) or "component"
        verification = _clean(raw.get("verification")) or "verified"
        verification_label, verification_class = _verification(verification)
        item_file, lines, line, href = _item_href(
            explorer_url, raw, file_map, symbol_map, symbols_by_file_name
        )
        direct.append(
            {
                "label": label,
                "kind": kind,
                "kind_label": _kind_label(kind),
                "file": item_file,
                "lines": lines,
                "line": line or 0,
                "href": href,
                "verification": verification,
                "verificationLabel": verification_label,
                "verificationClass": verification_class,
                "risk_score": raw.get("risk_score"),
                "why": _direct_why(
                    raw, target_label, file_map, symbol_map
                ),
            }
        )

    transitive: list[dict] = []
    for raw in raw_transitive:
        label = _clean(raw.get("label")) or _clean(raw.get("node_key")) or "Component"
        kind = _clean(raw.get("kind")) or "component"
        verification = _clean(raw.get("verification")) or "verified"
        verification_label, verification_class = _verification(verification)
        item_file, lines, line, href = _item_href(
            explorer_url, raw, file_map, symbol_map, symbols_by_file_name
        )
        raw_path = raw.get("path") if isinstance(raw.get("path"), list) else []
        hops = _to_int(raw.get("depth")) or len(raw_path) or 1
        row_risk_key, row_risk = _risk_for_score(raw.get("risk_score"))
        transitive.append(
            {
                "label": label,
                "kind": kind,
                "kind_label": _kind_label(kind),
                "file": item_file,
                "lines": lines,
                "line": line or 0,
                "href": href,
                "verification": verification,
                "verificationLabel": verification_label,
                "verificationClass": verification_class,
                "risk": row_risk_key,
                "riskLabel": row_risk["label"],
                "riskClass": row_risk["class"],
                "hops": hops,
                "via": _via_label(raw, target_label),
                "why": (
                    f"Reached through {_via_label(raw, target_label)} · "
                    f"{hops} hop{'' if hops == 1 else 's'} from your target."
                ),
            }
        )

    evidence: list[dict] = []
    for raw in raw_direct + raw_transitive:
        path_view = _evidence_path(
            raw, target, explorer_url, file_map, symbol_map,
            symbols_by_file_name,
        )
        if path_view is not None:
            evidence.append(path_view)

    direct_by_file: dict[str, list[dict]] = {}
    for item in direct:
        if item["file"]:
            direct_by_file.setdefault(item["file"], []).append(item)
    transitive_by_file: dict[str, list[dict]] = {}
    for item in transitive:
        if item["file"]:
            transitive_by_file.setdefault(item["file"], []).append(item)

    raw_files = findings.get("impacted_files")
    if not isinstance(raw_files, list) or not raw_files:
        derived: list[str] = []
        if file_path:
            derived.append(file_path)
        for item in direct + transitive:
            if item["file"] and item["file"] not in derived:
                derived.append(item["file"])
        raw_files = derived

    resolved_order: list[str] = []
    seen_files: set[str] = set()
    for raw_file in raw_files:
        if isinstance(raw_file, dict):
            path = _clean(
                raw_file.get("path") or raw_file.get("file_path")
            )
        else:
            path = _clean(raw_file)
        path = _resolve_file_path(path, file_map, symbol_map)
        if not path:
            continue
        if path not in seen_files:
            seen_files.add(path)
            resolved_order.append(path)

    impacted_files: list[dict] = []
    for path in resolved_order:
        direct_items = direct_by_file.get(path, [])
        transitive_items = transitive_by_file.get(path, [])
        lines = ""
        line = None
        if path == file_path and target_lines:
            lines = target_lines
            line = target_line
        elif direct_items:
            lines = direct_items[0].get("lines") or ""
            line = direct_items[0].get("line") or None
        elif transitive_items:
            lines = transitive_items[0].get("lines") or ""
            line = transitive_items[0].get("line") or None

        def _vias(items: list[dict]) -> str:
            names: list[str] = []
            for item in items:
                via = _clean(item.get("via"))
                if via and via != path and via not in names:
                    names.append(via)
            if not names:
                return ""
            shown = ", ".join(names[:3])
            if len(names) > 3:
                shown += "…"
            return shown

        def _labels(items: list[dict]) -> str:
            names: list[str] = []
            for item in items:
                label = item["label"]
                if label and label != path and label not in names:
                    names.append(label)
            if not names:
                return ""
            shown = ", ".join(names[:3])
            if len(names) > 3:
                shown += "…"
            return shown

        if path == file_path:
            status = "direct"
            status_label = "Direct"
            reason = "Target file for this change."
            if direct_items:
                names = _labels(direct_items)
                if names:
                    reason = f"Target file; contains direct dependents: {names}."
        elif direct_items:
            status = "direct"
            status_label = "Direct"
            names = _labels(direct_items)
            if names:
                reason = f"Contains direct dependents: {names}."
            else:
                vias = _vias(direct_items)
                reason = (
                    f"Directly depends on {vias}."
                    if vias
                    else "Direct dependents of the target live in this file."
                )
        elif transitive_items:
            names = _labels(transitive_items)
            all_inferred = all(
                item.get("verification") == "inferred"
                for item in transitive_items
            )
            if all_inferred:
                status = "inferred"
                status_label = "Inferred"
                prefix = "Only inferred transitive links reach this file"
            else:
                status = "transitive"
                status_label = "Transitive"
                prefix = "Contains transitive dependents"
            if names:
                reason = f"{prefix}: {names}."
            else:
                vias = _vias(transitive_items)
                reason = f"{prefix} via {vias}." if vias else f"{prefix}."
        else:
            status = "transitive"
            status_label = "Transitive"
            reason = "Listed in the impacted files for this report."

        impacted_files.append(
            {
                "path": path,
                "lines": lines,
                "line": line or 0,
                "status": status,
                "status_label": status_label,
                "statusClass": FILE_STATUS_CLASS.get(status, "neutral"),
                "reason": reason,
                "href": _explorer_href(explorer_url, path, line or None),
            }
        )

    raw_tests = findings.get("suggested_tests") or []
    if not isinstance(raw_tests, list):
        raw_tests = []
    suggested_tests: list[dict] = []
    seen_test_files: set[str] = set()
    for raw_test in raw_tests:
        if isinstance(raw_test, dict):
            test_file = _resolve_file_path(
                raw_test.get("file") or raw_test.get("path"),
                file_map,
                symbol_map,
            )
            suggestion = _clean(raw_test.get("suggestion"))
            focus = _clean(raw_test.get("focus")) or "Suggested test"
        else:
            test_file = ""
            suggestion = _clean(raw_test)
            focus = "Suggested test"
        if not test_file and not suggestion:
            continue
        if test_file and test_file in seen_test_files:
            continue
        if test_file:
            seen_test_files.add(test_file)
        suggested_tests.append(
            {"file": test_file, "suggestion": suggestion, "focus": focus}
        )

    uncertainty = [
        _clean(item)
        for item in (findings.get("uncertainty") or [])
        if _clean(item)
    ]
    if not uncertainty:
        uncertainty = ["No additional uncertainty notes were recorded for this report."]

    depth_value = _to_int(findings.get("max_depth"))
    if depth_value is None:
        depth_value = settings.IMPACT_MAX_DEPTH
    cycles = bool(findings.get("cycles_detected"))
    truncated = bool(findings.get("truncated"))
    edges = _to_int(findings.get("edges_traversed")) or 0

    limits = [
        _clean(item)
        for item in (findings.get("limits") or [])
        if _clean(item)
    ]
    if not limits:
        stop_note = (
            "stopped at the depth limit, so deeper impacts may exist"
            if truncated
            else "finished without truncation"
        )
        limits = [
            f"Traversal ran to depth {depth_value} along {edges} edge"
            f"{'' if edges == 1 else 's'} and {stop_note}.",
            "Only static relationships in revision "
            f"{snapshot.revision} are included; runtime dispatch, reflection "
            "and external callers are not analysed.",
            (
                "Cycles were detected during traversal; already-visited nodes "
                "were not revisited."
                if cycles
                else "No cycles were detected in the traversed subgraph."
            ),
        ]

    risk_reason = _risk_reason(
        risk_value,
        len(direct),
        len(transitive),
        edges,
        cycles,
        truncated,
        uncertainty,
    )
    tests_note = _clean(findings.get("tests_note")) or (
        "These are suggested places to add or extend tests; the snapshot is "
        "not guaranteed to contain these test files."
    )
    narrative = _clean(findings.get("narrative"))
    narrative_html = render_markdown(findings.get("narrative") or "")
    title = _report_title(target_label, report.proposed_change)
    citations = report.citations if isinstance(report.citations, list) else []
    status = report.status or ""
    return {
        "id": str(report.pk),
        "title": title,
        "target": target,
        "proposed_change": report.proposed_change,
        "depth": depth_value,
        "max_depth": depth_value,
        "risk": risk_value,
        "riskLabel": risk["label"],
        "riskClass": risk["class"],
        "riskTone": risk["tone"],
        "risk_reason": risk_reason,
        "summary": narrative or risk_reason,
        "created_at": format_when(report.created_at),
        "created_at_full": format_timestamp(report.created_at),
        "deterministic": bool(report.deterministic),
        "edges_traversed": edges,
        "cycles_detected": cycles,
        "truncated": truncated,
        "direct": direct,
        "directCount": len(direct),
        "transitive": transitive,
        "transitiveCount": len(transitive),
        "evidence": evidence,
        "impacted_files": impacted_files,
        "impactedFileCount": len(impacted_files),
        "suggested_tests": suggested_tests,
        "tests_note": tests_note,
        "uncertainty": uncertainty,
        "limits": limits,
        "depthLabel": f"Max depth {depth_value}",
        "cyclesLabel": "Cycles detected" if cycles else "No cycles detected",
        "cyclesClass": "warn" if cycles else "neutral",
        "truncatedLabel": (
            f"Truncated at depth {depth_value}"
            if truncated
            else "Not truncated"
        ),
        "truncatedClass": "warn" if truncated else "neutral",
        "status": status,
        "status_label": report.get_status_display(),
        "status_class": REPORT_STATUS_CLASS.get(status, "neutral"),
        "error_summary": report.error_summary or "",
        "narrative": narrative,
        "narrative_html": narrative_html,
        "citations": citations,
        "citations_json": json.dumps(citations),
        "is_active": False,
    }


def _payload_report(view: dict) -> dict:
    return {
        "id": view["id"],
        "title": view["title"],
        "target": {
            "kind": view["target"]["kind"],
            "kind_label": view["target"]["kind_label"],
            "key": view["target"]["key"],
            "label": view["target"]["label"],
            "file": view["target"]["file"],
            "lines": view["target"]["lines"],
        },
        "proposed_change": view["proposed_change"],
        "depth": view["depth"],
        "risk": view["risk"],
        "riskLabel": view["riskLabel"],
        "riskClass": view["riskClass"],
        "summary": view["summary"],
    }


def build_impact_presentation(
    project,
    snapshot,
    reports,
    active_report_id: str | None = None,
) -> dict:
    explorer_url = reverse("digital_twin:explorer", args=[project.pk])
    report_rows = list(reports)
    if snapshot is None:
        payload = {
            "reports": [],
            "samples": [],
            "targetOptions": {"file": [], "symbol": []},
            "defaultReportId": None,
            "defaultKind": "file",
            "explorerUrl": explorer_url,
            "revisionLabel": "No snapshot yet",
            "state": "draft",
        }
        return {
            "impact_reports": [],
            "samples": [],
            "file_targets": [],
            "symbol_targets": [],
            "target_options": payload["targetOptions"],
            "impact_payload": payload,
            "report_total": 0,
            "active_report_id": None,
            "default_kind": "file",
            "report_view": None,
        }

    file_map, symbol_map, symbols_by_file_name = _load_lookups(snapshot)
    views = [
        _build_report_view(
            report,
            project,
            snapshot,
            explorer_url,
            file_map,
            symbol_map,
            symbols_by_file_name,
        )
        for report in report_rows
    ]
    active_id = None
    if active_report_id:
        candidate = str(active_report_id)
        if any(view["id"] == candidate for view in views):
            active_id = candidate
    if active_id is None and views:
        active_id = views[0]["id"]
    active_view = None
    for view in views:
        view["is_active"] = view["id"] == active_id
        if view["is_active"]:
            active_view = view

    existing_files = list(
        SourceFile.objects.filter(snapshot=snapshot, kind="source")
        .order_by("relative_path")
        .values_list("relative_path", flat=True)[:300]
    )
    file_targets = merge_target_options(
        [
            view["target"]["key"]
            for view in views
            if view["target"]["kind"] == "file"
        ],
        existing_files,
    )
    existing_symbols = list(
        Symbol.objects.filter(snapshot=snapshot)
        .exclude(kind="route")
        .order_by("file__relative_path", "start_line")
        .values_list("qualified_name", flat=True)[:300]
    )
    symbol_targets = merge_target_options(
        [
            view["target"]["key"]
            for view in views
            if view["target"]["kind"] == "symbol"
        ],
        existing_symbols,
    )

    samples = [
        {
            "reportId": view["id"],
            "kind": view["target"]["kind"],
            "kindLabel": view["target"]["kind_label"],
            "value": view["target"]["key"],
            "file": view["target"]["file"],
            "label": view["target"]["label"],
            "title": view["title"],
            "proposedChange": view["proposed_change"],
            "depth": view["depth"],
        }
        for view in views
    ]
    default_kind = (
        active_view["target"]["kind"]
        if active_view and active_view["target"]["kind"] in ("file", "symbol")
        else "file"
    )
    target_options = {"file": file_targets, "symbol": symbol_targets}
    payload = {
        "reports": [_payload_report(view) for view in views],
        "samples": samples,
        "targetOptions": target_options,
        "defaultReportId": active_id,
        "defaultKind": default_kind,
        "explorerUrl": explorer_url,
        "revisionLabel": f"rev{snapshot.revision}",
        "state": "ready",
    }
    return {
        "impact_reports": views,
        "samples": samples,
        "file_targets": file_targets,
        "symbol_targets": symbol_targets,
        "target_options": target_options,
        "impact_payload": payload,
        "report_total": len(views),
        "active_report_id": active_id,
        "default_kind": default_kind,
        "report_view": active_view,
    }


def build_impact_report_presentation(project, snapshot, report) -> dict:
    explorer_url = reverse("digital_twin:explorer", args=[project.pk])
    file_map, symbol_map, symbols_by_file_name = _load_lookups(snapshot)
    view = _build_report_view(
        report,
        project,
        snapshot,
        explorer_url,
        file_map,
        symbol_map,
        symbols_by_file_name,
    )
    view["is_active"] = True
    return view
