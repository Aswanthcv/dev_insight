"""Embedding providers.

Primary provider: Sentence Transformers (model downloaded from Hugging Face on
first use). Fallback: a deterministic hashing embedder that keeps retrieval
functional offline. The provider actually used is recorded on every snapshot
so a model change triggers re-indexing and the UI can label it honestly.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
import threading
from dataclasses import dataclass

from django.conf import settings

logger = logging.getLogger("devinsight.intelligence")

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")

_model = None
_model_lock = threading.Lock()
_model_failed = False


@dataclass
class EmbeddingMeta:
    provider: str
    model: str
    dim: int
    degraded: bool = False
    note: str = ""


def _hashing_encode(texts: list[str], dim: int) -> list[list[float]]:
    """Deterministic signed feature hashing (words + bigrams)."""
    vectors: list[list[float]] = []
    for text in texts:
        vec = [0.0] * dim
        tokens = TOKEN_RE.findall(text.lower())[:400]
        bigrams = [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])][:200]
        features = tokens + bigrams
        for feature in features:
            digest = hashlib.md5(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vec[index] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        vectors.append([v / norm for v in vec])
    return vectors


def _get_sentence_transformer():
    """Lazily load the model once per process."""
    global _model, _model_failed
    with _model_lock:
        if _model is not None:
            return _model
        if _model_failed:
            return None
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model %s", settings.EMBEDDING_MODEL)
            _model = SentenceTransformer(settings.EMBEDDING_MODEL)
            return _model
        except Exception as exc:
            _model_failed = True
            logger.warning(
                "Sentence Transformers unavailable (%s); falling back to the "
                "deterministic hashing embedder.",
                exc,
            )
            return None


class EmbeddingService:
    """Encodes text with the configured provider, degrading honestly."""

    def __init__(self):
        self.requested = (settings.EMBEDDING_PROVIDER or "sentence-transformers").lower()

    @property
    def is_degraded(self) -> bool:
        if self.requested == "hashing":
            return True
        return _get_sentence_transformer() is None

    def encode(self, texts: list[str]) -> tuple[list[list[float]], EmbeddingMeta]:
        if not texts:
            return [], EmbeddingMeta(
            provider="none", model="", dim=settings.EMBEDDING_DIM
            )

        if self.requested == "hashing":
            vectors = _hashing_encode(texts, settings.EMBEDDING_DIM)
            return vectors, EmbeddingMeta(
                provider="hashing",
                model=f"hashing-v1-{settings.EMBEDDING_DIM}d",
                dim=settings.EMBEDDING_DIM,
                degraded=True,
                note="Deterministic hashing embedder (offline mode).",
            )

        model = _get_sentence_transformer()
        if model is None:
            vectors = _hashing_encode(texts, settings.EMBEDDING_DIM)
            return vectors, EmbeddingMeta(
                provider="hashing",
                model=f"hashing-v1-{settings.EMBEDDING_DIM}d",
                dim=settings.EMBEDDING_DIM,
                degraded=True,
                note=(
                    "Sentence Transformer model unavailable; used the "
                    "deterministic hashing embedder instead."
                ),
            )

        try:
            embeddings = model.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
                batch_size=settings.EMBEDDING_BATCH_SIZE,
            )
            vectors = [[float(v) for v in row] for row in embeddings]
            dim = len(vectors[0]) if vectors else settings.EMBEDDING_DIM
            return vectors, EmbeddingMeta(
                provider="sentence-transformers",
                model=settings.EMBEDDING_MODEL,
                dim=dim,
            )
        except Exception as exc:
            logger.warning("Embedding failed (%s); using hashing fallback.", exc)
            vectors = _hashing_encode(texts, settings.EMBEDDING_DIM)
            return vectors, EmbeddingMeta(
                provider="hashing",
                model=f"hashing-v1-{settings.EMBEDDING_DIM}d",
                dim=settings.EMBEDDING_DIM,
                degraded=True,
                note=f"Model encoding failed ({type(exc).__name__}); hashing fallback used.",
            )

    def encode_one(self, text: str) -> tuple[list[float], EmbeddingMeta]:
        vectors, meta = self.encode([text])
        return vectors[0], meta


def embedding_meta_for_snapshot(snapshot) -> EmbeddingMeta:
    return EmbeddingMeta(
        provider=snapshot.embedding_provider or "unknown",
        model=snapshot.embedding_model or "unknown",
        dim=snapshot.metrics.get("embedding_dim", settings.EMBEDDING_DIM),
    )
