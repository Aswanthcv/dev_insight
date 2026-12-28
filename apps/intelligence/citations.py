"""Citation validation — every citation must point at real snapshot data."""
from __future__ import annotations

from django.core.exceptions import ValidationError

from apps.digital_twin.models import CodeChunk


def citation_from_chunk(chunk: CodeChunk) -> dict:
    return {
        "chunk_id": str(chunk.pk),
        "file_path": chunk.file.relative_path,
        "start_line": chunk.start_line,
        "end_line": chunk.end_line,
        "symbol": chunk.symbol.qualified_name if chunk.symbol_id else "",
    }


def validate_citations(snapshot, citations, retrieved_ids: set[str] | None = None,
                       require_retrieved: bool = True) -> tuple[list[dict], list[dict]]:
    """Split citations into verified and rejected.

    A citation is accepted only when the chunk exists in this snapshot, its
    file path matches, its line range is inside the file, and (when required)
    the chunk was part of the retrieved evidence set.
    """
    valid: list[dict] = []
    invalid: list[dict] = []
    if not isinstance(citations, list):
        return [], [{"reason": "citations must be a list"}]

    seen: set[str] = set()
    for raw in citations:
        if not isinstance(raw, dict):
            invalid.append({"citation": raw, "reason": "not an object"})
            continue
        chunk_id = str(raw.get("chunk_id") or raw.get("id") or "")
        if not chunk_id or chunk_id in seen:
            continue
        seen.add(chunk_id)
        try:
            chunk = (
                CodeChunk.objects.filter(pk=chunk_id, snapshot=snapshot)
                .select_related("file", "symbol")
                .first()
            )
        except ValidationError:
            # Fabricated or malformed identifiers are never valid citations.
            invalid.append(
                {"citation": raw, "reason": "chunk id is not a valid identifier"}
            )
            continue
        if chunk is None:
            invalid.append(
                {"citation": raw, "reason": "chunk not in this snapshot"}
            )
            continue
        expected_path = chunk.file.relative_path
        given_path = str(raw.get("file_path") or expected_path)
        if given_path != expected_path:
            invalid.append(
                {"citation": raw, "reason": "file path does not match chunk"}
            )
            continue
        try:
            start = int(raw.get("start_line") or chunk.start_line)
            end = int(raw.get("end_line") or chunk.end_line)
        except (TypeError, ValueError):
            invalid.append({"citation": raw, "reason": "invalid line range"})
            continue
        line_count = chunk.file.line_count or 10**9
        if not (1 <= start <= end <= max(line_count, chunk.end_line)):
            invalid.append({"citation": raw, "reason": "line range out of bounds"})
            continue
        if require_retrieved and retrieved_ids is not None and chunk_id not in retrieved_ids:
            invalid.append(
                {"citation": raw, "reason": "chunk was not part of retrieved evidence"}
            )
            continue
        valid.append(
            {
                "chunk_id": chunk_id,
                "file_path": expected_path,
                "start_line": start,
                "end_line": end,
                "symbol": chunk.symbol.qualified_name if chunk.symbol_id else "",
            }
        )
    return valid, invalid


def validate_source_refs(snapshot, refs) -> tuple[list[dict], list[dict]]:
    """Validate file/line references against snapshot files (symbol-level
    citations produced by deterministic analysis)."""
    from apps.digital_twin.models import SourceFile

    valid: list[dict] = []
    invalid: list[dict] = []
    if not isinstance(refs, list):
        return [], [{"reason": "references must be a list"}]
    file_cache: dict[str, object] = {}
    seen: set[tuple] = set()
    for raw in refs:
        if not isinstance(raw, dict):
            invalid.append({"ref": raw, "reason": "not an object"})
            continue
        path = str(raw.get("file_path") or raw.get("file") or "")
        try:
            start = int(raw.get("start_line") or raw.get("line") or 1)
            end = int(raw.get("end_line") or start)
        except (TypeError, ValueError):
            invalid.append({"ref": raw, "reason": "invalid line range"})
            continue
        if path not in file_cache:
            file_cache[path] = SourceFile.objects.filter(
                snapshot=snapshot, relative_path=path
            ).first()
        file_obj = file_cache[path]
        if file_obj is None:
            invalid.append({"ref": raw, "reason": "file not in snapshot"})
            continue
        line_count = file_obj.line_count or 10**9
        if not (1 <= start <= end <= max(line_count, 10**9)):
            invalid.append({"ref": raw, "reason": "line range out of bounds"})
            continue
        key = (path, start, end)
        if key in seen:
            continue
        seen.add(key)
        valid.append(
            {
                "file_path": path,
                "start_line": start,
                "end_line": end,
                "symbol": str(raw.get("symbol") or ""),
            }
        )
    return valid, invalid
