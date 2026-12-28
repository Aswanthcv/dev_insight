"""End-to-end ingestion pipeline with real stage progress.

Stages: staging -> enumerating -> parsing -> resolving -> graph -> chunking
-> embedding -> indexing -> activating.

Guarantees:
- Jobs are idempotent: derived data for the snapshot is reset on start.
- Activation is atomic; a failed run never replaces the active snapshot.
- Source code is only read, never executed.
- Failures are sanitised and logged with full detail server side.
"""
from __future__ import annotations

import hashlib
import logging
import shutil
import time
from pathlib import Path

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.digital_twin.models import (
    CodeChunk,
    Commit,
    Dependency,
    GraphEdge,
    GraphNode,
    SourceFile,
    Symbol,
)
from apps.intelligence.models import GeneratedDocument, ImpactReport
from apps.projects.models import IngestionJob, Project, Snapshot

from .chunking import build_chunks
from .git_history import capture_commits
from .languages import PARSER_SUPPORTED_LANGUAGES, classify
from .parsers import parse_source
from .parsers.manifests import parse_manifest
from .prepare_input import clone_github, extract_zip, move_directory
from .references import GraphBuilder, LineIndex
from apps.projects.services.ingest_source import IngestionValidationError, clear_staging

logger = logging.getLogger("devinsight.ingestion")

Stage = IngestionJob.Stage


class JobFailure(Exception):
    """User-facing ingestion failure with a sanitised message."""


def snapshot_storage_root(project_id, snapshot_id) -> Path:
    return (
        Path(settings.PRIVATE_ROOT)
        / "projects"
        / str(project_id)
        / f"snap_{str(snapshot_id).replace('-', '')}"
    )


def _progress(job: IngestionJob, stage: str, percent: int, message: str = "") -> None:
    IngestionJob.objects.filter(pk=job.pk).update(
        stage=stage,
        progress=max(0, min(100, int(percent))),
        message=message[:255],
        status=IngestionJob.Status.RUNNING,
    )


def _reset_snapshot(snapshot: Snapshot) -> None:
    """Remove derived rows and vectors so retries are idempotent."""
    SourceFile.objects.filter(snapshot=snapshot).delete()
    GraphNode.objects.filter(snapshot=snapshot).delete()
    Dependency.objects.filter(snapshot=snapshot).delete()
    Commit.objects.filter(snapshot=snapshot).delete()
    GeneratedDocument.objects.filter(snapshot=snapshot).delete()
    ImpactReport.objects.filter(snapshot=snapshot).delete()
    try:
        from apps.intelligence.vector_store import get_vector_store

        get_vector_store().delete_collection(snapshot.vector_collection)
    except Exception as exc:
        logger.warning("Vector reset failed for %s: %s", snapshot.pk, exc)


def run_ingestion_job(job_id) -> None:
    """Entry point invoked by the Celery task (or eager/thread runner)."""
    claimed = IngestionJob.objects.filter(
        pk=job_id, status=IngestionJob.Status.QUEUED
    ).update(
        status=IngestionJob.Status.RUNNING,
        stage=Stage.STAGING,
        progress=1,
        started_at=timezone.now(),
        message="Starting…",
    )
    if not claimed:
        return  # another worker already claimed this job

    job = IngestionJob.objects.select_related("project", "snapshot").get(pk=job_id)
    project, snapshot = job.project, job.snapshot
    started = time.monotonic()
    limitations: list[str] = []

    try:
        snapshot.status = Snapshot.Status.PROCESSING
        snapshot.error_summary = ""
        snapshot.save(update_fields=["status", "error_summary"])
        project.status = Project.Status.PROCESSING
        project.save(update_fields=["status", "updated_at"])
        _reset_snapshot(snapshot)

        root = snapshot_storage_root(project.pk, snapshot.pk)
        _stage_input(job, project, root, limitations)
        files, skipped = _stage_enumerate(job, snapshot, root, limitations)
        parse_results = _stage_parse(job, snapshot, root, files, skipped,
                                     limitations)
        _stage_resolve(job, snapshot, root, files, parse_results, limitations)
        metrics_graph = _stage_graph_metrics(snapshot)
        chunk_stats = _stage_chunk(job, snapshot, root)
        embed_stats = _stage_embed_index(job, snapshot, root)
        _stage_activate(job, project, snapshot, root, files, skipped,
                        parse_results, limitations, metrics_graph,
                        chunk_stats, embed_stats, started)
    except JobFailure as exc:
        _fail(job, project, snapshot, str(exc))
    except IngestionValidationError as exc:
        _fail(job, project, snapshot, str(exc))
    except Exception as exc:
        logger.exception("Ingestion job %s failed", job_id)
        _fail(
            job, project, snapshot,
            f"Unexpected {type(exc).__name__} during "
            f"{job.stage}: {str(exc)[:400]}",
        )


def _fail(job: IngestionJob, project: Project, snapshot: Snapshot,
          message: str) -> None:
    message = " ".join(message.split())[:900]
    IngestionJob.objects.filter(pk=job.pk).update(
        status=IngestionJob.Status.FAILED,
        stage=Stage.FAILED,
        error_summary=message,
        message="Failed",
        finished_at=timezone.now(),
    )
    snapshot.status = Snapshot.Status.FAILED
    snapshot.error_summary = message
    snapshot.save(update_fields=["status", "error_summary"])
    if project.active_snapshot_id is not None:
        project.status = Project.Status.READY
    else:
        project.status = Project.Status.FAILED
    project.save(update_fields=["status", "updated_at"])


# --------------------------------------------------------------------------- #
# Stage 1 — input preparation
# --------------------------------------------------------------------------- #
def _stage_input(job: IngestionJob, project: Project, root: Path,
                 limitations: list[str]) -> None:
    _progress(job, Stage.STAGING, 2, "Preparing input…")
    staging = Path(settings.PRIVATE_ROOT) / "_staging" / str(project.pk)

    if project.source_type == Project.SourceType.GITHUB:
        git_dir = root / ".git"
        if git_dir.exists():
            limitations.append("Reusing the previously cloned repository.")
            return
        previous = _previous_snapshot_source(
            project, job.snapshot, with_git=True
        )
        if previous is not None:
            _reuse_source(previous, root)
            limitations.append(
                "Reusing the repository captured by the previous snapshot."
            )
            return
        try:
            clone_github(
                project.source_url, root,
                progress=lambda p, m: _progress(
                    job, Stage.STAGING, 2 + int(p * 0.13), m
                ),
            )
        except IngestionValidationError as exc:
            raise JobFailure(str(exc)) from exc
        return

    zip_path = staging / "upload.zip"
    staged_src = staging / "src"
    root_has_files = root.exists() and any(root.iterdir())

    def do_extract():
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        try:
            extract_zip(
                zip_path, root,
                progress=lambda p, m: _progress(
                    job, Stage.STAGING, 2 + int(p * 0.13), m
                ),
            )
        except IngestionValidationError as exc:
            raise JobFailure(str(exc)) from exc

    if zip_path.exists():
        do_extract()
    elif staged_src.exists():
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        try:
            move_directory(
                staged_src, root,
                progress=lambda p, m: _progress(
                    job, Stage.STAGING, 2 + int(p * 0.13), m
                ),
            )
        except OSError as exc:
            raise JobFailure(f"Could not stage uploaded folder: {exc}") from exc
    elif root_has_files:
        limitations.append(
            "Reusing files already staged for this snapshot (retry)."
        )
    else:
        previous = _previous_snapshot_source(project, job.snapshot)
        if previous is None:
            raise JobFailure(
                "The original upload is no longer available. Create the project "
                "again with a fresh upload."
            )
        _reuse_source(previous, root)
        limitations.append(
            "Reusing the source captured by the previous snapshot (re-index)."
        )
    _progress(job, Stage.STAGING, 15, "Input staged")


def _previous_snapshot_source(project: Project, snapshot: Snapshot,
                              with_git: bool = False) -> Path | None:
    """Locate the stored source of an earlier snapshot for re-indexing."""
    candidates = project.snapshots.exclude(pk=snapshot.pk).order_by("-revision")
    for candidate in candidates:
        path = snapshot_storage_root(project.pk, candidate.pk)
        if not path.exists():
            continue
        try:
            has_files = any(p.is_file() for p in path.iterdir())
        except OSError:
            continue
        if not has_files:
            continue
        if with_git and not (path / ".git").exists():
            continue
        return path
    return None


def _reuse_source(previous: Path, root: Path) -> None:
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(previous, root)


# --------------------------------------------------------------------------- #
# Stage 2 — enumeration
# --------------------------------------------------------------------------- #
def _stage_enumerate(job: IngestionJob, snapshot: Snapshot, root: Path,
                     limitations: list[str]) -> tuple[list[SourceFile], dict]:
    _progress(job, Stage.ENUMERATING, 16, "Enumerating files…")
    from .languages import IGNORED_DIRS

    decisions = []
    skipped: dict[str, int] = {}
    max_files = settings.INGEST_MAX_FILES
    truncated = False

    for dirpath, dirnames, filenames in root.walk() if hasattr(root, "walk") else _os_walk(root):
        rel_dir = dirpath.relative_to(root).as_posix()
        dirnames[:] = [
            d for d in dirnames
            if d not in IGNORED_DIRS and not d.endswith(".egg-info")
        ]
        for filename in filenames:
            if len(decisions) >= max_files:
                truncated = True
                break
            rel = filename if rel_dir in (".", "") else f"{rel_dir}/{filename}"
            try:
                size = (dirpath / filename).stat().st_size
            except OSError:
                continue
            decision = classify(rel, size, settings.INGEST_MAX_FILE_BYTES)
            if decision.skip:
                skipped[decision.reason] = skipped.get(decision.reason, 0) + 1
                continue
            decisions.append((rel, decision, size))
        if truncated:
            break

    if truncated:
        limitations.append(
            f"File limit reached: only the first {max_files} files were indexed."
        )
    for reason, count in skipped.items():
        limitations.append(f"{count} file(s) skipped ({reason}).")

    files: list[SourceFile] = []
    batch: list[SourceFile] = []
    total = len(decisions) or 1
    for idx, (rel, decision, size) in enumerate(decisions):
        batch.append(
            SourceFile(
                snapshot=snapshot,
                relative_path=rel[:500],
                language=decision.language,
                kind=decision.kind,
                size=size,
                storage_key=rel[:500],
                parse_status="pending",
            )
        )
        if len(batch) >= 500:
            SourceFile.objects.bulk_create(batch)
            files.extend(batch)
            batch = []
        if idx % 100 == 0:
            _progress(
                job, Stage.ENUMERATING,
                16 + int(9 * (idx + 1) / total),
                f"Enumerating files ({idx + 1}/{total})",
            )
    if batch:
        SourceFile.objects.bulk_create(batch)
        files.extend(batch)

    _progress(job, Stage.ENUMERATING, 25,
              f"{len(files)} files indexed, {sum(skipped.values())} skipped")
    return files, skipped


def _os_walk(root: Path):
    import os

    for dirpath, dirnames, filenames in os.walk(root):
        yield Path(dirpath), dirnames, filenames


# --------------------------------------------------------------------------- #
# Stage 3 — parsing
# --------------------------------------------------------------------------- #
def _stage_parse(job: IngestionJob, snapshot: Snapshot, root: Path,
                 files: list[SourceFile], skipped: dict,
                 limitations: list[str]) -> dict:
    _progress(job, Stage.PARSING, 26, "Parsing source…")
    parse_results: dict[str, object] = {}
    parse_errors = 0
    unsupported = 0
    symbol_count = 0
    dependencies: list[Dependency] = []
    frameworks: set[str] = set()
    total = len(files) or 1
    updates: list[SourceFile] = []

    for idx, file_obj in enumerate(files):
        path = root / file_obj.relative_path
        try:
            raw = path.read_bytes()
        except OSError:
            file_obj.parse_status = "missing"
            updates.append(file_obj)
            continue

        if b"\x00" in raw[:8192]:
            file_obj.parse_status = "binary"
            updates.append(file_obj)
            continue

        text = raw.decode("utf-8", errors="replace")
        file_obj.content_hash = hashlib.sha256(raw).hexdigest()
        file_obj.line_count = text.count("\n") + (
            1 if text and not text.endswith("\n") else 0
        )

        if file_obj.kind == "manifest":
            try:
                for dep in parse_manifest(file_obj.relative_path, text):
                    dependencies.append(
                        Dependency(
                            snapshot=snapshot,
                            package=dep.package[:200],
                            version_constraint=dep.version_constraint,
                            manifest_path=file_obj.relative_path,
                            ecosystem=dep.ecosystem,
                            kind=dep.kind,
                        )
                    )
                file_obj.parse_status = "parsed"
            except Exception as exc:
                file_obj.parse_status = "error"
                file_obj.parse_error = f"Manifest parse failed: {str(exc)[:200]}"
                parse_errors += 1
            updates.append(file_obj)
            continue

        if file_obj.language in PARSER_SUPPORTED_LANGUAGES:
            parsed = parse_source(file_obj.relative_path, text)
            if parsed is None:
                file_obj.parse_status = "unsupported"
                unsupported += 1
            elif parsed.error and not parsed.symbols:
                file_obj.parse_status = "error"
                file_obj.parse_error = parsed.error[:300]
                parse_errors += 1
                parse_results[file_obj.relative_path] = parsed
            else:
                file_obj.parse_status = "parsed"
                if parsed.error:
                    file_obj.parse_error = parsed.error[:300]
                if parsed.framework:
                    frameworks.add(parsed.framework)
                parse_results[file_obj.relative_path] = parsed
                symbol_count += _persist_symbols(snapshot, file_obj, parsed)
        elif file_obj.kind == "source":
            file_obj.parse_status = "unsupported"
            unsupported += 1
        else:
            file_obj.parse_status = "parsed"
        updates.append(file_obj)

        if idx % 25 == 0:
            _progress(
                job, Stage.PARSING, 26 + int(29 * (idx + 1) / total),
                f"Parsing source ({idx + 1}/{total})",
            )

    if updates:
        SourceFile.objects.bulk_update(
            updates,
            ["parse_status", "parse_error", "content_hash", "line_count"],
            batch_size=200,
        )

    # Dependencies (dedupe by unique constraint).
    if dependencies:
        Dependency.objects.bulk_create(dependencies, ignore_conflicts=True)

    # Git history (only when present).
    commits, git_note = capture_commits(root)
    if git_note:
        limitations.append(git_note)
    if commits:
        Commit.objects.bulk_create(
            [
                Commit(
                    snapshot=snapshot,
                    sha=c["sha"],
                    author=c["author"],
                    timestamp=c["timestamp"],
                    subject=c["subject"],
                    body=c["body"],
                )
                for c in commits
            ],
            ignore_conflicts=True,
        )

    if parse_errors:
        limitations.append(
            f"{parse_errors} file(s) could not be parsed (syntax errors); "
            "they remain browsable."
        )
    if unsupported:
        limitations.append(
            f"{unsupported} source file(s) in unsupported languages were "
            "indexed but not parsed (browsable only)."
        )
    from .parsers import TREE_SITTER_AVAILABLE

    if not TREE_SITTER_AVAILABLE:
        limitations.append(
            "Tree-sitter grammar unavailable; JavaScript/TypeScript files used "
            "the lexical fallback parser."
        )

    snapshot.metrics["frameworks"] = sorted(frameworks)
    _progress(job, Stage.PARSING, 55,
              f"Parsed {symbol_count} symbols from {total} files")
    return parse_results


def _persist_symbols(snapshot, file_obj, parsed) -> int:
    """Create Symbol rows for one parsed file; returns count created."""
    created = 0
    by_qualified: dict[str, Symbol] = {}
    for psym in parsed.symbols:
        qualified = psym.qualified_name[:500]
        symbol = Symbol(
            snapshot=snapshot,
            file=file_obj,
            name=psym.name[:255],
            qualified_name=qualified,
            kind=psym.kind if psym.kind in
            {"module", "class", "function", "method", "route"} else "function",
            signature=(psym.signature or "")[:500],
            docstring=(psym.docstring or "")[:2000],
            start_line=max(1, psym.start_line),
            end_line=max(psym.start_line, psym.end_line),
        )
        parent_sym = by_qualified.get(psym.parent) if psym.parent else None
        if parent_sym is not None:
            symbol.parent = parent_sym
        try:
            symbol.save()
        except IntegrityError:
            # Duplicate qualified name (re-declared symbol) — keep both.
            symbol.qualified_name = f"{qualified}@{psym.start_line}"[:500]
            try:
                symbol.save()
            except IntegrityError:
                continue
        by_qualified[psym.qualified_name] = symbol
        by_qualified[symbol.qualified_name] = symbol
        created += 1
    return created


# --------------------------------------------------------------------------- #
# Stage 4 — reference resolution / graph persistence
# --------------------------------------------------------------------------- #
def _stage_resolve(job: IngestionJob, snapshot: Snapshot, root: Path,
                   files: list[SourceFile], parse_results: dict,
                   limitations: list[str]) -> None:
    _progress(job, Stage.RESOLVING, 56, "Resolving references…")
    dependencies = list(Dependency.objects.filter(snapshot=snapshot))
    line_index = LineIndex(root)
    builder = GraphBuilder(snapshot, files, parse_results, dependencies, line_index)
    nodes, edges, stats = builder.build()

    GraphNode.objects.bulk_create(nodes, batch_size=500)
    GraphEdge.objects.bulk_create(edges, batch_size=500)

    if stats.unresolved_references:
        limitations.append(
            f"{len(stats.unresolved_references)} reference(s) could not be "
            "resolved inside the project (recorded as unresolved)."
        )
    snapshot.metrics["frameworks"] = sorted(
        set(snapshot.metrics.get("frameworks", [])) | set(stats.frameworks)
    )
    _progress(job, Stage.RESOLVING, 70,
              f"{len(nodes)} nodes, {len(edges)} relationships")


# --------------------------------------------------------------------------- #
# Stage 5 — graph metrics (NetworkX analysis layer)
# --------------------------------------------------------------------------- #
def _stage_graph_metrics(snapshot: Snapshot) -> dict:
    import networkx as nx

    nodes = GraphNode.objects.filter(snapshot=snapshot).values_list(
        "node_key", "label", "kind"
    )
    edges = GraphEdge.objects.filter(snapshot=snapshot).values_list(
        "source__node_key", "target__node_key", "type"
    )
    graph = nx.DiGraph()
    labels: dict[str, str] = {}
    kinds: dict[str, str] = {}
    for key, label, kind in nodes:
        graph.add_node(key)
        labels[key] = label
        kinds[key] = kind
    edge_type_counts: dict[str, int] = {}
    for src, dst, etype in edges:
        graph.add_edge(src, dst)
        edge_type_counts[etype] = edge_type_counts.get(etype, 0) + 1

    components = (
        nx.number_weakly_connected_components(graph) if graph.number_of_nodes() else 0
    )
    in_degree = sorted(
        graph.in_degree, key=lambda item: item[1], reverse=True
    )[:5]
    return {
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "edge_types": edge_type_counts,
        "components": components,
        "most_depended_upon": [
            {"label": labels.get(k, k), "kind": kinds.get(k, ""),
             "in_degree": int(d)}
            for k, d in in_degree
        ],
    }


# --------------------------------------------------------------------------- #
# Stage 6 — chunking
# --------------------------------------------------------------------------- #
def _stage_chunk(job: IngestionJob, snapshot: Snapshot, root: Path) -> dict:
    _progress(job, Stage.CHUNKING, 76, "Chunking code…")
    stats = build_chunks(snapshot, root)
    _progress(job, Stage.CHUNKING, 85, f"{stats['chunks']} chunks created")
    return stats


# --------------------------------------------------------------------------- #
# Stage 7 — embeddings + vector index
# --------------------------------------------------------------------------- #
def _stage_embed_index(job: IngestionJob, snapshot: Snapshot,
                       root: Path) -> dict:
    from apps.intelligence.embeddings import EmbeddingService
    from apps.intelligence.vector_store import get_vector_store

    _progress(job, Stage.EMBEDDING, 86, "Computing embeddings…")
    chunks = list(
        CodeChunk.objects.filter(snapshot=snapshot)
        .select_related("file", "symbol")
        .order_by("file__relative_path", "start_line")
    )
    if not chunks:
        return {"chunks": 0, "backend": "", "model": "", "dim": 0,
                "provider": "", "degraded": False}

    store = get_vector_store()
    collection = snapshot.vector_collection
    service = EmbeddingService()
    batch_size = max(8, settings.EMBEDDING_BATCH_SIZE)
    total = len(chunks)
    meta = None
    indexed = 0

    for start in range(0, total, batch_size):
        batch = chunks[start:start + batch_size]
        vectors, meta = service.encode([c.text for c in batch])
        store.add(
            collection,
            ids=[str(c.pk) for c in batch],
            embeddings=vectors,
            documents=[c.text for c in batch],
            metadatas=[
                {
                    "project_id": str(snapshot.project_id),
                    "snapshot_id": str(snapshot.pk),
                    "chunk_id": str(c.pk),
                    "file_path": c.file.relative_path,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "symbol": c.symbol.qualified_name if c.symbol_id else "",
                    "kind": c.kind,
                }
                for c in batch
            ],
        )
        for c in batch:
            c.vector_id = f"{collection}:{c.pk}"
        CodeChunk.objects.bulk_update(batch, ["vector_id"], batch_size=200)
        indexed += len(batch)
        _progress(
            job, Stage.EMBEDDING,
            86 + int(8 * indexed / total),
            f"Embedding chunks ({indexed}/{total})",
        )

    _progress(job, Stage.INDEXING, 95, f"Indexed {indexed} vectors")
    return {
        "chunks": total,
        "backend": store.backend_name,
        "model": meta.model if meta else "",
        "dim": meta.dim if meta else 0,
        "provider": meta.provider if meta else "",
        "degraded": bool(meta and meta.degraded),
        "note": (meta.note if meta else ""),
    }


# --------------------------------------------------------------------------- #
# Stage 8 — atomic activation
# --------------------------------------------------------------------------- #
def _stage_activate(job: IngestionJob, project: Project, snapshot: Snapshot,
                    root: Path, files: list[SourceFile], skipped: dict,
                    parse_results: dict, limitations: list[str],
                    graph_metrics: dict, chunk_stats: dict,
                    embed_stats: dict, started: float) -> None:
    _progress(job, Stage.ACTIVATING, 96, "Activating snapshot…")

    languages: dict[str, dict] = {}
    for f in files:
        entry = languages.setdefault(
            f.language, {"count": 0, "bytes": 0, "files": 0}
        )
        entry["files"] += 1
        entry["bytes"] += f.size
    symbol_counts = _symbol_kind_counts(snapshot)
    parse_status_counts = _parse_status_counts(snapshot)

    metrics = {
        **snapshot.metrics,
        "files": len(files),
        "source_files": sum(1 for f in files if f.kind == "source"),
        "documents": sum(1 for f in files if f.kind == "document"),
        "languages": [
            {"name": name, **data}
            for name, data in sorted(
                languages.items(), key=lambda kv: -kv[1]["bytes"]
            )
        ],
        "symbols": symbol_counts,
        "symbols_total": sum(symbol_counts.values()),
        "dependencies": Dependency.objects.filter(snapshot=snapshot).count(),
        "commits": Commit.objects.filter(snapshot=snapshot).count(),
        "chunks": chunk_stats.get("chunks", 0),
        "skipped": skipped,
        "parse_status": parse_status_counts,
        "unresolved_references": len(
            GraphEdge.objects.filter(
                snapshot=snapshot, verification="unresolved"
            )
        ),
        "duration_seconds": round(time.monotonic() - started, 1),
        **graph_metrics,
        **{f"embedding_{k}": v for k, v in embed_stats.items()
           if k in ("backend", "dim", "provider", "degraded")},
        "embedding_model": embed_stats.get("model", ""),
        "embedding_dim": embed_stats.get("dim", 0),
        "vector_backend": embed_stats.get("backend", ""),
        "chunk_files_without": chunk_stats.get("files_without_chunks", 0),
    }

    with transaction.atomic():
        snapshot.metrics = metrics
        snapshot.limitations = limitations
        snapshot.status = Snapshot.Status.READY
        snapshot.completed_at = timezone.now()
        snapshot.parser_version = settings.PARSER_VERSION
        snapshot.embedding_provider = embed_stats.get("provider", "")
        snapshot.embedding_model = embed_stats.get("model", "")
        snapshot.error_summary = ""
        snapshot.save()
        project.active_snapshot = snapshot
        project.status = Project.Status.READY
        project.save(update_fields=[
            "active_snapshot", "status", "updated_at",
        ])

    clear_staging(project.pk)
    IngestionJob.objects.filter(pk=job.pk).update(
        status=IngestionJob.Status.SUCCEEDED,
        stage=Stage.DONE,
        progress=100,
        message="Snapshot activated",
        finished_at=timezone.now(),
    )


def _symbol_kind_counts(snapshot) -> dict:
    from django.db.models import Count

    counts: dict[str, int] = {}
    for row in Symbol.objects.filter(snapshot=snapshot).values("kind").annotate(
        n=Count("id")
    ):
        counts[row["kind"]] = row["n"]
    return counts


def _parse_status_counts(snapshot) -> dict:
    from django.db.models import Count

    counts: dict[str, int] = {}
    for row in SourceFile.objects.filter(snapshot=snapshot).values(
        "parse_status"
    ).annotate(n=Count("id")):
        counts[row["parse_status"]] = row["n"]
    return counts
