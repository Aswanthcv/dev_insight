"""Hybrid retrieval over a snapshot: semantic + lexical + graph expansion.

All queries are scoped to the snapshot (and project) both in SQL and in the
vector store metadata filter, so cross-project retrieval is impossible.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from django.conf import settings
from django.db.models import Q

from apps.digital_twin.models import CodeChunk, GraphEdge, GraphNode

logger = logging.getLogger("devinsight.intelligence")

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_./-]{2,}")


@dataclass
class RetrievedChunk:
    chunk_id: str
    file_path: str
    start_line: int
    end_line: int
    symbol: str
    text: str
    score: float
    source: str  # semantic | lexical | graph

    @property
    def citation(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "symbol": self.symbol,
        }

    def as_dict(self) -> dict:
        return {
            **self.citation,
            "score": round(self.score, 4),
            "source": self.source,
            "excerpt": self.text[:600],
        }


def tokens_for(query: str) -> list[str]:
    return list(dict.fromkeys(TOKEN_RE.findall(query)))[:12]


class RetrievalService:
    def __init__(self, project, snapshot):
        self.project = project
        self.snapshot = snapshot

    # ------------------------------------------------------------------ #
    def retrieve(self, query: str, k: int | None = None,
                 expand_graph: bool = True) -> tuple[list[RetrievedChunk], list[str]]:
        k = k or settings.RETRIEVAL_TOP_K
        notes: list[str] = []
        merged: dict[str, RetrievedChunk] = {}

        # ---- lexical ---------------------------------------------------- #
        lexical = self._lexical(query, k * 3)
        token_count = max(1, len(tokens_for(query)))
        for chunk, matches in lexical:
            merged[str(chunk.pk)] = RetrievedChunk(
                chunk_id=str(chunk.pk),
                file_path=chunk.file.relative_path,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                symbol=chunk.symbol.qualified_name if chunk.symbol_id else "",
                text=chunk.text,
                score=min(1.0, matches / token_count),
                source="lexical",
            )

        # ---- semantic ---------------------------------------------------- #
        semantic = self._semantic(query, k * 3, notes)
        for item in semantic:
            existing = merged.get(item.chunk_id)
            if existing is None:
                merged[item.chunk_id] = item
            else:
                existing.score = max(existing.score, item.score)
                existing.score = min(
                    1.0, existing.score + 0.15
                )  # multi-source bonus
                existing.source = "semantic+lexical"

        # ---- graph expansion --------------------------------------------- #
        if expand_graph and merged:
            for chunk in self._graph_expansion(list(merged.values()), k):
                if str(chunk.chunk_id) not in merged:
                    merged[str(chunk.chunk_id)] = chunk

        ranked = sorted(merged.values(), key=lambda c: c.score, reverse=True)
        # Keep the prompt/evidence context bounded by the configured budget.
        budget = max(1, int(settings.RETRIEVAL_MAX_CONTEXT_CHARS))
        selected: list[RetrievedChunk] = []
        used = 0
        for chunk in ranked:
            size = len(chunk.text or "")
            if selected and used + size > budget:
                break
            selected.append(chunk)
            used += size
            if len(selected) >= k * 2:
                break
        return selected, notes

    # ------------------------------------------------------------------ #
    def _lexical(self, query: str, limit: int):
        tokens = tokens_for(query)
        if not tokens:
            return []
        condition = Q()
        for token in tokens:
            condition |= Q(text__icontains=token) | Q(
                file__relative_path__icontains=token
            )
        qs = (
            CodeChunk.objects.filter(snapshot=self.snapshot)
            .filter(condition)
            .select_related("file", "symbol")
        )[: max(limit, 30)]
        results = []
        lower_query = query.lower()
        for chunk in qs:
            haystack = chunk.text.lower()
            matches = sum(1 for t in tokens if t.lower() in haystack)
            if matches == 0 and any(
                t.lower() in chunk.file.relative_path.lower() for t in tokens
            ):
                matches = 1
            if matches:
                results.append((chunk, matches))
        results.sort(key=lambda pair: -pair[1])
        return results[:limit]

    # ------------------------------------------------------------------ #
    def _semantic(self, query: str, limit: int, notes: list[str]):
        from .embeddings import EmbeddingService
        from .vector_store import get_vector_store, VectorStoreError

        metrics = self.snapshot.metrics or {}
        stored_dim = metrics.get("embedding_dim")
        stored_provider = (
            self.snapshot.embedding_provider
            or metrics.get("embedding_provider")
            or ""
        )
        stored_model = (
            self.snapshot.embedding_model
            or metrics.get("embedding_model")
            or ""
        )
        service = EmbeddingService()
        try:
            embedding, meta = service.encode_one(query)
        except Exception as exc:
            notes.append(f"Semantic search unavailable ({type(exc).__name__}).")
            return []
        mismatch = False
        if stored_dim and int(stored_dim) != len(embedding):
            mismatch = True
        if stored_provider and meta.provider != stored_provider:
            mismatch = True
        if stored_model and meta.model != stored_model:
            mismatch = True
        if mismatch:
            notes.append(
                "Embedding model changed since indexing; semantic search "
                "skipped (re-index to restore it)."
            )
            return []
        if meta.degraded and meta.note:
            notes.append(meta.note)

        store = get_vector_store()
        where = {
            "project_id": str(self.project.pk),
            "snapshot_id": str(self.snapshot.pk),
        }
        try:
            hits = store.query(
                self.snapshot.vector_collection, embedding, limit, where=where
            )
        except VectorStoreError as exc:
            notes.append(f"Vector search failed: {exc}")
            return []
        if not hits:
            return []

        chunk_ids = []
        for hit in hits:
            try:
                chunk_ids.append(hit["id"])
            except (KeyError, TypeError):
                continue
        chunks = {
            str(c.pk): c
            for c in CodeChunk.objects.filter(
                pk__in=chunk_ids, snapshot=self.snapshot
            ).select_related("file", "symbol")
        }
        results = []
        for hit in hits:
            chunk = chunks.get(str(hit.get("id")))
            if chunk is None:
                continue  # foreign/outdated vector id — never returned
            results.append(
                RetrievedChunk(
                    chunk_id=str(chunk.pk),
                    file_path=chunk.file.relative_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    symbol=chunk.symbol.qualified_name if chunk.symbol_id else "",
                    text=chunk.text,
                    score=max(0.0, min(1.0, float(hit.get("score", 0.0)))),
                    source="semantic",
                )
            )
        return results

    # ------------------------------------------------------------------ #
    def _graph_expansion(self, seed: list[RetrievedChunk], k: int):
        """Pull chunks from files that directly import the top hit files."""
        seed_paths = {c.file_path for c in seed[:3]}
        if not seed_paths:
            return []
        file_nodes = {
            n.pk: n
            for n in GraphNode.objects.filter(
                snapshot=self.snapshot, kind="file",
                file__relative_path__in=seed_paths,
            )
        }
        if not file_nodes:
            return []
        importer_keys = set(
            GraphEdge.objects.filter(
                snapshot=self.snapshot,
                target__in=list(file_nodes.keys()),
                type__in=["IMPORTS", "DEPENDS_ON"],
            ).values_list("source__file__relative_path", flat=True)
        ) - seed_paths
        if not importer_keys:
            return []
        tokens = tokens_for(" ".join(c.file_path for c in seed))
        condition = Q()
        for token in tokens[:6]:
            condition |= Q(text__icontains=token)
        qs = (
            CodeChunk.objects.filter(
                snapshot=self.snapshot,
                file__relative_path__in=list(importer_keys)[:5],
            )
            .filter(condition)
            .select_related("file", "symbol")
        )[: max(1, k // 2)]
        out = []
        for chunk in qs:
            out.append(
                RetrievedChunk(
                    chunk_id=str(chunk.pk),
                    file_path=chunk.file.relative_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    symbol=chunk.symbol.qualified_name if chunk.symbol_id else "",
                    text=chunk.text,
                    score=0.35,
                    source="graph",
                )
            )
        return out


def retrieve_memory(project, query: str, limit: int | None = None):
    """Project-scoped, active-only memory search with relevance ordering."""
    from apps.memory.models import MemoryEntry

    limit = limit or settings.MEMORY_RETRIEVAL_LIMIT
    qs = MemoryEntry.objects.filter(
        project=project, status=MemoryEntry.Status.ACTIVE
    )
    tokens = tokens_for(query)
    if tokens:
        condition = Q()
        for token in tokens:
            condition |= (
                Q(title__icontains=token)
                | Q(decision__icontains=token)
                | Q(rationale__icontains=token)
                | Q(tags__icontains=token)
            )
        qs = qs.filter(condition)
    entries = list(qs.order_by("-updated_at")[: limit * 2])
    if tokens:
        def score(entry: MemoryEntry) -> int:
            haystack = " ".join(
                [entry.title, entry.decision, entry.rationale, entry.tags]
            ).lower()
            return sum(1 for t in tokens if t.lower() in haystack)

        entries.sort(key=score, reverse=True)
    return entries[:limit]
