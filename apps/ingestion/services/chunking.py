"""Symbol-aware chunking for retrieval.

Chunks carry exact line ranges so every citation can be verified against the
snapshot. Long symbols are split into bounded overlapping chunks.
"""
from __future__ import annotations

import logging
from pathlib import Path

from apps.digital_twin.models import CodeChunk, SourceFile, Symbol

logger = logging.getLogger("devinsight.ingestion")

MAX_CHUNK_CHARS = 3000
OVERLAP_LINES = 12
REGION_WINDOW_LINES = 60
MAX_CHUNKS_PER_FILE = 80
MIN_REGION_LINES = 2


def _split_long_lines(lines: list[str], start_line: int) -> list[tuple[int, int, list[str]]]:
    """Split a long line block into bounded chunks with line overlap."""
    chunks: list[tuple[int, int, list[str]]] = []
    current: list[str] = []
    size = 0
    for line in lines:
        line_len = len(line) + 1
        if current and size + line_len > MAX_CHUNK_CHARS:
            chunks.append((start_line, start_line + len(current) - 1, current))
            overlap = current[-OVERLAP_LINES:]
            start_line = start_line + len(current) - len(overlap)
            current = overlap
            size = sum(len(l) + 1 for l in current)
        current.append(line)
        size += line_len
    if current:
        chunks.append((start_line, start_line + len(current) - 1, current))
    return chunks


def build_chunks(snapshot, storage_root: Path) -> dict:
    """Create CodeChunk rows for every extracted file. Returns counters."""
    files = SourceFile.objects.filter(snapshot=snapshot).order_by("relative_path")
    symbols_by_file: dict[str, list[Symbol]] = {}
    for sym in Symbol.objects.filter(snapshot=snapshot).exclude(kind="route"):
        symbols_by_file.setdefault(sym.file.relative_path, []).append(sym)

    created = 0
    skipped_files = 0
    chunk_limit_hits = 0

    for file_obj in files:
        if file_obj.kind not in ("source", "document", "config"):
            continue
        path = storage_root / file_obj.relative_path
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            skipped_files += 1
            continue
        if not text.strip():
            continue

        lines = text.splitlines()
        if not lines:
            continue
        file_chunks: list[tuple[str, int, int, str, Symbol | None]] = []

        symbols = [
            s for s in symbols_by_file.get(file_obj.relative_path, [])
            if s.kind in ("function", "method", "class", "module")
        ]
        symbols.sort(key=lambda s: (s.start_line, -(s.end_line - s.start_line)))

        covered: set[int] = set()
        for sym in symbols:
            if sym.kind == "module":
                continue
            if sym.end_line < sym.start_line:
                continue
            block = lines[sym.start_line - 1: sym.end_line]
            if not any(l.strip() for l in block):
                continue
            for i in range(sym.start_line, sym.end_line + 1):
                covered.add(i)
            if len(block) <= MIN_REGION_LINES and sym.kind != "class":
                # tiny helpers still matter for retrieval
                pass
            for start, end, sub in _split_long_lines(block, sym.start_line):
                file_chunks.append(
                    ("symbol", start, end, "\n".join(sub), sym)
                )

        # Uncovered module-level regions (imports, assignments, routes).
        region: list[str] = []
        region_start = None
        for idx, line in enumerate(lines, start=1):
            if idx in covered:
                if region and any(l.strip() for l in region):
                    for start, end, sub in _split_long_lines(region, region_start):
                        file_chunks.append(("region", start, end, "\n".join(sub), None))
                region, region_start = [], None
                continue
            if region_start is None:
                region_start = idx
            region.append(line)
            if len(region) >= REGION_WINDOW_LINES and any(
                l.strip() for l in region
            ):
                for start, end, sub in _split_long_lines(region, region_start):
                    file_chunks.append(("region", start, end, "\n".join(sub), None))
                region, region_start = [], None
        if region and any(l.strip() for l in region):
            for start, end, sub in _split_long_lines(region, region_start or 1):
                file_chunks.append(("region", start, end, "\n".join(sub), None))

        # Documents chunk purely by line windows.
        if file_obj.kind == "document" and not file_chunks:
            window = REGION_WINDOW_LINES
            for start in range(1, len(lines) + 1, window):
                block = lines[start - 1: start + window - 1]
                if any(l.strip() for l in block):
                    file_chunks.append(
                        ("document", start, start + len(block) - 1,
                         "\n".join(block), None)
                    )

        written = 0
        for kind, start, end, body, symbol in file_chunks:
            if written >= MAX_CHUNKS_PER_FILE:
                chunk_limit_hits += 1
                break
            if not body.strip():
                continue
            header = f"File: {file_obj.relative_path} (lines {start}-{end})\n"
            CodeChunk.objects.create(
                snapshot=snapshot,
                file=file_obj,
                symbol=symbol,
                kind=kind,
                text=(header + body)[:20000],
                start_line=start,
                end_line=end,
            )
            written += 1
        created += written

    return {
        "chunks": created,
        "files_without_chunks": skipped_files,
        "chunk_limit_hits": chunk_limit_hits,
    }
