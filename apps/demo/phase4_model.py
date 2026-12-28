"""Assemble Phase 4 preview contexts from the sample content.

``phase4_data`` holds the illustrative documentation, impact reports, chat
transcripts and memory records. This module validates every citation against
the sample source files, resolves ``[[n]]`` markers into renderable segments
and shapes the context dictionaries expected by the four Phase 4 templates and
their vanilla-JS controllers. It never imports Django models or touches the
database.
"""
from __future__ import annotations

from urllib.parse import quote

from . import phase4_data as content
from .phase3_data import BILLING_FILES
from .phase3_mobile import MOBILE_FILES
from .phase3_model import (
    MOBILE_LIVE_NOTICE,
    SNAPSHOT_TOTALS,
    VERIFICATION_BADGE,
    VERIFICATION_LABELS,
)

BILLING_FILE_MAP = {item["path"]: item for item in BILLING_FILES}
MOBILE_FILE_MAP = {item["path"]: item for item in MOBILE_FILES}

STATUS_META = {
    "ok": ("Answered", "ok", ""),
    "insufficient_evidence": (
        "Insufficient evidence",
        "warn",
        "Insufficient evidence in this snapshot - the answer is deliberately limited.",
    ),
    "error": ("Error", "danger", "The agent could not complete this answer."),
}

RISK_META = {
    "high": {"label": "High risk", "class": "danger", "tone": "high"},
    "medium": {"label": "Medium risk", "class": "warn", "tone": "medium"},
    "low": {"label": "Low risk", "class": "ok", "tone": "low"},
}

FILE_STATUS_CLASS = {
    "direct": "accent",
    "transitive": "neutral",
    "inferred": "warn",
}

DRAFT_CHAT_EXAMPLES = [
    {
        "question": "How is <behaviour> implemented?",
        "why": "Starts from behaviour you can observe, not from a guessed file name.",
    },
    {
        "question": "Which files depend on <symbol>?",
        "why": "Asks for a dependency list the graph can answer.",
    },
    {
        "question": "What happens when <event> occurs?",
        "why": "Points at a concrete event and its handler.",
    },
    {
        "question": "What would break if I changed <file>?",
        "why": "Connects the question to Change impact.",
    },
]

MOBILE_DOCS_CURATED_NOTE = (
    "Revision 1 snapshot: 3 generated documents over 8 of 44 files. "
    "Revision 2 is building (64%)."
)

MOBILE_CHAT_CURATED_NOTE = (
    "Revision 1 snapshot: answers cite 8 of 44 files. "
    "Revision 2 is building (64%)."
)

MOBILE_IMPACT_CURATED_NOTE = (
    "Revision 1 snapshot: 1 report over 8 of 44 files. "
    "Revision 2 is building (64%)."
)

MOBILE_MEMORY_LIVE_NOTICE = {
    "title": "Revision 1 is live while Revision 2 builds",
    "text": (
        "Memory entries belong to the project and stay available across snapshots. "
        "Revision 2 is 64% complete (Resolving references); nothing here changes "
        "while it builds."
    ),
}


# --------------------------------------------------------------------------- #
# Citation and source helpers
# --------------------------------------------------------------------------- #


def _line_bounds(lines, file_map, file_path):
    source_file = file_map.get(file_path)
    if source_file is None:
        raise ValueError(f"Unknown sample file for citation: {file_path}")
    parts = str(lines).split("-")
    try:
        start = int(parts[0])
        end = int(parts[-1]) if len(parts) > 1 else start
    except ValueError as exc:
        raise ValueError(f"Invalid line range {lines!r} for {file_path}") from exc
    if start < 1 or end < start or end > len(source_file["lines"]):
        raise ValueError(
            f"Line range {lines!r} is outside {file_path} "
            f"({len(source_file['lines'])} lines)"
        )
    return start, end


def _range_label(start, end):
    return str(start) if start == end else f"{start}-{end}"


def _explorer_href(explorer_url, file_path, lines=None):
    href = explorer_url + "?file=" + quote(file_path, safe="")
    if lines:
        href += "&lines=" + quote(lines, safe="")
    return href


def _register_source(sources, file_map, explorer_url, file_path, lines):
    start, end = _line_bounds(lines, file_map, file_path)
    label_lines = _range_label(start, end)
    source_id = file_path + ":" + label_lines
    if source_id not in sources:
        source_file = file_map[file_path]
        excerpt = [
            {"num": index, "text": source_file["lines"][index - 1]}
            for index in range(start, end + 1)
        ]
        sources[source_id] = {
            "id": source_id,
            "file": file_path,
            "lines": label_lines,
            "label": file_path + ":" + label_lines,
            "excerpt": excerpt,
            "explorerHref": _explorer_href(explorer_url, file_path, label_lines),
        }
    return source_id


def _enrich_citation(raw, sources, file_map, explorer_url):
    source_id = _register_source(
        sources, file_map, explorer_url, raw["file"], raw["lines"]
    )
    label = sources[source_id]["label"]
    if raw.get("symbol"):
        label += " \u00b7 " + raw["symbol"]
    return {
        "n": raw["n"],
        "sourceId": source_id,
        "label": label,
        "sourceLabel": sources[source_id]["label"],
        "explorerHref": sources[source_id]["explorerHref"],
        "claim": raw.get("claim", ""),
        "file": raw["file"],
        "lines": sources[source_id]["lines"],
        "symbol": raw.get("symbol", ""),
    }


def _segments(text, cites_by_n, used):
    parts = []
    rest = text
    while "[[" in rest:
        before, _, after = rest.partition("[[")
        num, separator, tail = after.partition("]]")
        if not separator or not num.isdigit():
            raise ValueError(f"Malformed citation marker in text: {text!r}")
        number = int(num)
        if number not in cites_by_n:
            raise ValueError(f"Citation [[{number}]] is not defined in text: {text!r}")
        if before:
            parts.append({"type": "text", "text": before})
        cite = cites_by_n[number]
        parts.append(
            {
                "type": "cite",
                "n": number,
                "sourceId": cite["sourceId"],
                "label": cite["label"],
                "claim": cite.get("claim", ""),
            }
        )
        used.add(number)
        rest = tail
    if rest:
        parts.append({"type": "text", "text": rest})
    return parts


def _build_blocks(raw_blocks, cites_by_n, used):
    blocks = []
    for index, raw in enumerate(raw_blocks):
        block = {
            "id": raw.get("id") or f"section-{index + 1}",
            "heading": raw["heading"],
            "paragraphs": [
                _segments(text, cites_by_n, used)
                for text in raw.get("paragraphs", [])
            ],
            "bullets": [
                _segments(text, cites_by_n, used) for text in raw.get("bullets", [])
            ],
            "hasNote": bool(raw.get("note")),
        }
        if raw.get("note"):
            note = raw["note"]
            block["note"] = {
                "tone": note.get("tone", "info"),
                "title": note.get("title", ""),
                "segments": _segments(note.get("text", ""), cites_by_n, used),
            }
        blocks.append(block)
    return blocks


# --------------------------------------------------------------------------- #
# Documentation
# --------------------------------------------------------------------------- #


def _build_doc(raw, file_map, sources, explorer_url):
    citations = [
        _enrich_citation(item, sources, file_map, explorer_url)
        for item in raw["citations"]
    ]
    cites_by_n = {item["n"]: item for item in citations}
    if len(cites_by_n) != len(citations):
        raise ValueError(f"Duplicate citation numbers in {raw['id']}")
    used = set()
    blocks = _build_blocks(raw["blocks"], cites_by_n, used)
    if used != set(cites_by_n):
        raise ValueError(
            f"Unused citations in {raw['id']}: {sorted(set(cites_by_n) - used)}"
        )
    doc = {
        "id": raw["id"],
        "title": raw["title"],
        "scope": raw["scope"],
        "scopeLabel": raw["scope_label"],
        "target": raw["target"],
        "targetLabel": raw["target_label"],
        "status": raw["status"],
        "statusLabel": raw["status_label"],
        "deterministic": raw.get("deterministic", True),
        "updated": raw["updated"],
        "revision": raw["revision"],
        "summary": raw["summary"],
        "citations": citations,
        "citationCount": len(citations),
        "blocks": blocks,
    }
    doc["search"] = " ".join(
        [
            doc["title"],
            doc["targetLabel"],
            doc["scopeLabel"],
            doc["summary"],
            " ".join(item["claim"] for item in citations),
        ]
    ).lower()
    doc["targetHref"] = ""
    if raw["scope"] == "file" and raw["target"] in file_map:
        doc["targetHref"] = _explorer_href(explorer_url, raw["target"])
    elif raw["scope"] == "symbol":
        symbol_file = raw["target"].split("::", 1)[0]
        if symbol_file in file_map:
            doc["targetHref"] = _explorer_href(explorer_url, symbol_file)
    return doc


def _doc_target_options(files):
    file_options = []
    symbol_options = []
    for item in files:
        file_options.append({"value": item["path"], "label": item["path"]})
        for symbol in item["symbols"]:
            symbol_options.append(
                {
                    "value": item["path"] + "::" + symbol["name"],
                    "label": symbol["name"] + " \u2014 " + item["path"],
                }
            )
    return {"file": file_options, "symbol": symbol_options}


def documentation_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {"state": "draft", "payload": None}

    if sample_id == "billing-service":
        files = BILLING_FILES
        file_map = BILLING_FILE_MAP
        raw_docs = content.BILLING_DOCS
        totals = SNAPSHOT_TOTALS["billing-service"]
        state = "ready"
        live_notice = None
        curated_note = None
        revision_label = totals["revision"]
    else:
        files = MOBILE_FILES
        file_map = MOBILE_FILE_MAP
        raw_docs = content.MOBILE_DOCS
        totals = SNAPSHOT_TOTALS["mobile-gateway"]
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        curated_note = MOBILE_DOCS_CURATED_NOTE
        revision_label = "Revision 1 live \u00b7 Revision 2 building (64%)"

    explorer_url = urls["explorer"]
    sources: dict = {}
    docs = [_build_doc(raw, file_map, sources, explorer_url) for raw in raw_docs]
    groups = []
    for key, label in (("project", "Project"), ("file", "Files"), ("symbol", "Symbols")):
        group_docs = [doc for doc in docs if doc["scope"] == key]
        if group_docs:
            groups.append({"key": key, "label": label, "docs": group_docs})

    payload = {
        "docs": docs,
        "sources": sources,
        "targetOptions": _doc_target_options(files),
        "explorerUrl": explorer_url,
        "defaultDocId": docs[0]["id"],
        "revisionLabel": revision_label,
        "state": state,
    }
    return {
        "state": state,
        "revision_label": revision_label,
        "live_notice": live_notice,
        "curated_note": curated_note,
        "docs": docs,
        "groups": groups,
        "default_doc": docs[0],
        "doc_total": len(docs),
        "citation_total": sum(doc["citationCount"] for doc in docs),
        "file_total": totals["files"],
        "payload": payload,
    }


# --------------------------------------------------------------------------- #
# Change impact
# --------------------------------------------------------------------------- #


def _impact_target_options(files):
    file_options = [item["path"] for item in files]
    symbol_options = []
    seen = set()
    for item in files:
        for symbol in item["symbols"]:
            if symbol["kind"] in ("function", "method"):
                label = symbol["name"] + "()"
            else:
                label = symbol["name"]
            if label not in seen:
                seen.add(label)
                symbol_options.append(label)
    return {"file": file_options, "symbol": symbol_options}


def _impact_href(explorer_url, file_map, file_path, lines=None):
    if lines:
        start, end = _line_bounds(lines, file_map, file_path)
        link_lines = _range_label(start, end)
        return _explorer_href(explorer_url, file_path, link_lines)
    if file_path not in file_map:
        raise ValueError(f"Unknown sample file for impact report: {file_path}")
    return _explorer_href(explorer_url, file_path)


def _build_report(raw, file_map, explorer_url):
    target = dict(raw["target"])
    start, end = _line_bounds(target["lines"], file_map, target["file"])
    target["lines"] = _range_label(start, end)
    target["href"] = _impact_href(explorer_url, file_map, target["file"], target["lines"])
    target["fileHref"] = _impact_href(explorer_url, file_map, target["file"])

    risk = RISK_META[raw["risk"]]

    direct = []
    for item in raw["direct"]:
        row = dict(item)
        row["lines"] = _range_label(*_line_bounds(row["lines"], file_map, row["file"]))
        row["href"] = _impact_href(explorer_url, file_map, row["file"], row["lines"])
        row["verificationLabel"] = VERIFICATION_LABELS[row["verification"]]
        row["verificationClass"] = VERIFICATION_BADGE[row["verification"]]
        direct.append(row)

    transitive = []
    for item in raw["transitive"]:
        row = dict(item)
        row["lines"] = _range_label(*_line_bounds(row["lines"], file_map, row["file"]))
        row["href"] = _impact_href(explorer_url, file_map, row["file"], row["lines"])
        row["verificationLabel"] = VERIFICATION_LABELS[row["verification"]]
        row["verificationClass"] = VERIFICATION_BADGE[row["verification"]]
        row_risk = RISK_META[row["risk"]]
        row["riskLabel"] = row_risk["label"]
        row["riskClass"] = row_risk["class"]
        transitive.append(row)

    evidence = []
    for item in raw["evidence"]:
        path = dict(item)
        path["verificationLabel"] = VERIFICATION_LABELS[path["verification"]]
        path["verificationClass"] = VERIFICATION_BADGE[path["verification"]]
        steps = []
        for step in path["steps"]:
            if "edge" in step:
                steps.append({"type": "edge", "label": step["edge"]})
            else:
                href = _impact_href(
                    explorer_url, file_map, step["file"], step.get("lines")
                )
                steps.append(
                    {
                        "type": "node",
                        "label": step["label"],
                        "href": href,
                        "file": step["file"],
                    }
                )
        path["steps"] = steps
        evidence.append(path)

    impacted_files = []
    for item in raw["impacted_files"]:
        row = dict(item)
        lines = row.get("lines")
        if lines:
            row["lines"] = _range_label(*_line_bounds(lines, file_map, row["path"]))
        row["href"] = _impact_href(explorer_url, file_map, row["path"], lines)
        row["statusClass"] = FILE_STATUS_CLASS[row["status"]]
        impacted_files.append(row)

    suggested_tests = [dict(item) for item in raw["suggested_tests"]]

    report = {
        "id": raw["id"],
        "title": raw["title"],
        "target": target,
        "proposed_change": raw["proposed_change"],
        "depth": raw["depth"],
        "max_depth": raw["max_depth"],
        "risk": raw["risk"],
        "riskLabel": risk["label"],
        "riskClass": risk["class"],
        "riskTone": risk["tone"],
        "risk_reason": raw["risk_reason"],
        "summary": raw["summary"],
        "created_at": raw["created_at"],
        "deterministic": raw.get("deterministic", True),
        "edges_traversed": raw["edges_traversed"],
        "cycles_detected": raw["cycles_detected"],
        "truncated": raw["truncated"],
        "direct": direct,
        "directCount": len(direct),
        "transitive": transitive,
        "transitiveCount": len(transitive),
        "evidence": evidence,
        "impacted_files": impacted_files,
        "impactedFileCount": len(impacted_files),
        "suggested_tests": suggested_tests,
        "tests_note": raw.get("tests_note", ""),
        "uncertainty": list(raw["uncertainty"]),
        "limits": list(raw["limits"]),
        "depthLabel": "Max depth " + str(raw["max_depth"]),
        "cyclesLabel": "Cycles detected" if raw["cycles_detected"] else "No cycles detected",
        "cyclesClass": "warn" if raw["cycles_detected"] else "neutral",
        "truncatedLabel": (
            raw.get("truncation_note") or ("Truncated at depth " + str(raw["max_depth"]))
            if raw["truncated"]
            else "Not truncated"
        ),
        "truncatedClass": "warn" if raw["truncated"] else "neutral",
    }
    return report


def impact_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {"state": "draft", "payload": None}

    if sample_id == "billing-service":
        files = BILLING_FILES
        file_map = BILLING_FILE_MAP
        raw_reports = content.BILLING_IMPACT_REPORTS
        totals = SNAPSHOT_TOTALS["billing-service"]
        state = "ready"
        live_notice = None
        curated_note = None
        revision_label = totals["revision"]
    else:
        files = MOBILE_FILES
        file_map = MOBILE_FILE_MAP
        raw_reports = content.MOBILE_IMPACT_REPORTS
        totals = SNAPSHOT_TOTALS["mobile-gateway"]
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        curated_note = MOBILE_IMPACT_CURATED_NOTE
        revision_label = "Revision 1 live \u00b7 Revision 2 building (64%)"

    explorer_url = urls["explorer"]
    reports = [_build_report(raw, file_map, explorer_url) for raw in raw_reports]
    samples = []
    for report in reports:
        samples.append(
            {
                "reportId": report["id"],
                "kind": report["target"]["kind"],
                "kindLabel": report["target"]["kind_label"],
                "value": report["target"]["key"],
                "file": report["target"]["file"],
                "label": report["target"]["label"],
                "title": report["title"],
                "proposedChange": report["proposed_change"],
                "depth": report["depth"],
            }
        )
    default_report = reports[0]
    payload = {
        "reports": reports,
        "samples": samples,
        "targetOptions": _impact_target_options(files),
        "defaultReportId": default_report["id"],
        "defaultKind": default_report["target"]["kind"],
        "explorerUrl": explorer_url,
        "revisionLabel": revision_label,
        "state": state,
    }
    return {
        "state": state,
        "revision_label": revision_label,
        "live_notice": live_notice,
        "curated_note": curated_note,
        "reports": reports,
        "report": default_report,
        "samples": samples,
        "target_options": payload["targetOptions"],
        "report_total": len(reports),
        "payload": payload,
    }


# --------------------------------------------------------------------------- #
# Ask repository
# --------------------------------------------------------------------------- #


def _build_message(raw, sources, file_map, explorer_url):
    if raw["role"] == "user":
        return {"role": "user", "who": "You", "text": raw["text"]}

    citations = [
        _enrich_citation(item, sources, file_map, explorer_url)
        for item in raw.get("citations", [])
    ]
    cites_by_n = {item["n"]: item for item in citations}
    if len(cites_by_n) != len(citations):
        raise ValueError("Duplicate citation numbers in chat message")
    used = set()
    segments = _segments(raw["text"], cites_by_n, used)
    if used != set(cites_by_n):
        raise ValueError(
            f"Unused chat citations: {sorted(set(cites_by_n) - used)} in {raw['text']!r}"
        )
    status = raw.get("status", "ok")
    if status not in STATUS_META:
        raise ValueError(f"Unknown chat message status: {status}")
    status_label, status_class, default_note = STATUS_META[status]
    status_note = raw.get("status_note") or default_note
    return {
        "role": "assistant",
        "who": "DevInsight",
        "segments": segments,
        "citations": citations,
        "status": status,
        "statusLabel": status_label,
        "statusClass": status_class,
        "statusNote": status_note if status != "ok" else "",
        "meta": raw.get("meta", ""),
    }


def _build_session(raw, sources, file_map, explorer_url):
    messages = [
        _build_message(item, sources, file_map, explorer_url)
        for item in raw["messages"]
    ]
    meta = (
        str(len(messages))
        + (" message" if len(messages) == 1 else " messages")
        + " \u00b7 updated "
        + raw["updated"]
    )
    search_parts = [raw["title"]]
    for message in messages:
        if message["role"] == "user":
            search_parts.append(message["text"])
        else:
            search_parts.extend(item["label"] for item in message["citations"])
    return {
        "id": raw["id"],
        "title": raw["title"],
        "updated": raw["updated"],
        "meta": meta,
        "messageCount": len(messages),
        "messages": messages,
        "search": " ".join(search_parts).lower(),
    }


def chat_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {
            "state": "draft",
            "payload": None,
            "examples": DRAFT_CHAT_EXAMPLES,
        }

    if sample_id == "billing-service":
        file_map = BILLING_FILE_MAP
        raw_chat = content.BILLING_CHAT
        state = "ready"
        live_notice = None
        curated_note = None
        revision_label = SNAPSHOT_TOTALS["billing-service"]["revision"]
        snapshot_label = "Revision 3"
    else:
        file_map = MOBILE_FILE_MAP
        raw_chat = content.MOBILE_CHAT
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        curated_note = MOBILE_CHAT_CURATED_NOTE
        revision_label = "Revision 1 live \u00b7 Revision 2 building (64%)"
        snapshot_label = "Revision 1"

    explorer_url = urls["explorer"]
    sources: dict = {}
    sessions = [
        _build_session(raw, sources, file_map, explorer_url)
        for raw in raw_chat["sessions"]
    ]
    scripted = []
    for rule in raw_chat["scripted"]:
        scripted.append(
            {
                "keywords": list(rule["keywords"]),
                "message": _build_message(rule["message"], sources, file_map, explorer_url),
            }
        )
    insufficient = _build_message(
        raw_chat["insufficient"], sources, file_map, explorer_url
    )
    examples = [dict(item) for item in raw_chat["examples"]]

    payload = {
        "sessions": sessions,
        "defaultSessionId": sessions[0]["id"],
        "examples": examples,
        "scripted": scripted,
        "insufficient": insufficient,
        "sources": sources,
        "snapshotLabel": snapshot_label,
        "revisionLabel": revision_label,
        "explorerUrl": explorer_url,
        "state": state,
    }
    return {
        "state": state,
        "revision_label": revision_label,
        "snapshot_label": snapshot_label,
        "live_notice": live_notice,
        "curated_note": curated_note,
        "sessions": sessions,
        "default_session": sessions[0],
        "examples": examples,
        "session_total": len(sessions),
        "payload": payload,
    }


# --------------------------------------------------------------------------- #
# Memory
# --------------------------------------------------------------------------- #


def _build_memory_entry(raw):
    entry = dict(raw)
    entry["tags"] = list(raw["tags"])
    active = raw["status"] == "active"
    entry["statusLabel"] = "Active" if active else "Archived"
    entry["statusClass"] = "ok" if active else "neutral"
    entry["toggleLabel"] = "Archive" if active else "Restore"
    decision = raw["decision"]
    if len(decision) > 170:
        entry["decisionSummary"] = decision[:167].rstrip() + "..."
    else:
        entry["decisionSummary"] = decision
    entry["retrievalNote"] = (
        "Eligible for retrieval by the documentation, understanding and chat "
        "agents as a labelled organisational source."
        if active
        else "Archived entries are excluded from retrieval and kept for the record only."
    )
    entry["search"] = " ".join(
        [
            raw["title"],
            raw["decision"],
            raw["rationale"],
            raw["alternatives"],
            " ".join(raw["tags"]),
            raw["author"],
            raw["status"],
        ]
    ).lower()
    return entry


def memory_context(sample_id: str, urls: dict | None = None) -> dict:
    agents_note = [dict(item) for item in content.MEMORY_AGENT_NOTE]
    if sample_id == "design-notes":
        return {
            "state": "draft",
            "payload": None,
            "entries": [],
            "tags": [],
            "counts": {"active": 0, "archived": 0, "all": 0},
            "agents_note": agents_note,
            "live_notice": None,
            "revision_label": "No snapshot yet",
        }

    if sample_id == "billing-service":
        raw_entries = content.BILLING_MEMORY
        state = "ready"
        live_notice = None
        revision_label = SNAPSHOT_TOTALS["billing-service"]["revision"]
    else:
        raw_entries = content.MOBILE_MEMORY
        state = "processing"
        live_notice = MOBILE_MEMORY_LIVE_NOTICE
        revision_label = "Revision 1 live \u00b7 Revision 2 building (64%)"

    entries = [_build_memory_entry(raw) for raw in raw_entries]
    tag_counts = {}
    for entry in entries:
        for tag in entry["tags"]:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    tags = [
        {"name": name, "count": count}
        for name, count in sorted(tag_counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    counts = {
        "active": sum(1 for entry in entries if entry["status"] == "active"),
        "archived": sum(1 for entry in entries if entry["status"] == "archived"),
        "all": len(entries),
    }
    payload = {
        "entries": entries,
        "tags": tags,
        "counts": counts,
        "revisionLabel": revision_label,
        "state": state,
    }
    return {
        "state": state,
        "payload": payload,
        "entries": entries,
        "tags": tags,
        "counts": counts,
        "agents_note": agents_note,
        "live_notice": live_notice,
        "revision_label": revision_label,
    }
