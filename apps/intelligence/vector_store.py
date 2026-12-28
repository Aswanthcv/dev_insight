"""Vector storage facade.

Primary backend: ChromaDB with one persistent collection per snapshot
(``di_snap_<uuid>``, generated server-side). Every query carries mandatory
``project_id``/``snapshot_id`` metadata filters so cross-project retrieval is
structurally impossible.

Fallback backend: a local NumPy store used automatically when ChromaDB is not
available (labelled in the UI via snapshot metadata).
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

import numpy as np
from django.conf import settings

logger = logging.getLogger("devinsight.intelligence")

_store_lock = threading.Lock()
_store_instance = None
_store_key = None


class VectorStoreError(Exception):
    pass


class LocalVectorStore:
    """NumPy-backed vector store (offline fallback, same semantics)."""

    backend_name = "local"

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _paths(self, collection: str) -> tuple[Path, Path]:
        safe = "".join(c for c in collection if c.isalnum() or c in "-_")
        return self.root / f"{safe}.npy", self.root / f"{safe}.meta.json"

    def _load(self, collection: str) -> tuple[np.ndarray | None, list[dict]]:
        npy_path, meta_path = self._paths(collection)
        if not npy_path.exists():
            return None, []
        try:
            matrix = np.load(npy_path)
            metas = json.loads(meta_path.read_text(encoding="utf-8"))
            return matrix, metas
        except Exception as exc:
            raise VectorStoreError(f"Corrupt local vector store: {exc}") from exc

    def _save(self, collection: str, matrix: np.ndarray, metas: list[dict]) -> None:
        npy_path, meta_path = self._paths(collection)
        np.save(npy_path, matrix)
        meta_path.write_text(json.dumps(metas), encoding="utf-8")

    def add(self, collection: str, ids: list[str], embeddings: list[list[float]],
            documents: list[str], metadatas: list[dict]) -> None:
        with self._lock:
            matrix, metas = self._load(collection)
            new = np.asarray(embeddings, dtype=np.float32)
            if matrix is None or matrix.size == 0:
                matrix = new
            else:
                if matrix.shape[1] != new.shape[1]:
                    raise VectorStoreError(
                        "Embedding dimension changed; re-index the snapshot."
                    )
                matrix = np.vstack([matrix, new])
            for i, _ in enumerate(ids):
                metas.append(
                    {
                        "id": ids[i],
                        "document": documents[i],
                        **metas_format(metadatas[i]),
                    }
                )
            self._save(collection, matrix, metas)

    def query(self, collection: str, embedding: list[float], k: int,
              where: dict | None = None) -> list[dict]:
        matrix, metas = self._load(collection)
        if matrix is None or matrix.size == 0 or not metas:
            return []
        query = np.asarray(embedding, dtype=np.float32)
        if query.shape[0] != matrix.shape[1]:
            raise VectorStoreError(
                "Embedding dimension mismatch; re-index the snapshot."
            )
        scores = matrix @ query
        candidates = list(range(len(metas)))
        if where:
            candidates = [
                i for i in candidates
                if all(str(metas[i].get(k2)) == str(v) for k2, v in where.items())
            ]
        candidates.sort(key=lambda i: scores[i], reverse=True)
        results = []
        for i in candidates[:k]:
            meta = dict(metas[i])
            doc = meta.pop("document", "")
            results.append(
                {
                    "id": meta.pop("id"),
                    "document": doc,
                    "metadata": meta,
                    "score": float(scores[i]),
                }
            )
        return results

    def delete_collection(self, collection: str) -> None:
        npy_path, meta_path = self._paths(collection)
        npy_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)

    def count(self, collection: str) -> int:
        _, metas = self._load(collection)
        return len(metas)


def metas_format(meta: dict) -> dict:
    formatted = {}
    for key, value in meta.items():
        if value is None:
            formatted[key] = ""
        elif isinstance(value, (str, int, float, bool)):
            formatted[key] = value
        else:
            formatted[key] = str(value)
    return formatted


def _chroma_where(where: dict) -> dict:
    """Chroma requires multi-key filters to be wrapped in an explicit ``$and``."""
    if len(where) <= 1:
        return where
    return {"$and": [{key: value} for key, value in where.items()]}


class ChromaVectorStore:
    """ChromaDB persistent backend."""

    backend_name = "chroma"

    def __init__(self, path: Path):
        import chromadb

        self.client = chromadb.PersistentClient(path=str(path))

    def _collection(self, name: str, create: bool = True):
        try:
            return self.client.get_collection(name)
        except Exception:
            if not create:
                raise
            return self.client.create_collection(
                name, metadata={"hnsw:space": "cosine"}
            )

    def add(self, collection: str, ids: list[str], embeddings: list[list[float]],
            documents: list[str], metadatas: list[dict]) -> None:
        coll = self._collection(collection)
        coll.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=[metas_format(m) for m in metadatas],
        )

    def query(self, collection: str, embedding: list[float], k: int,
              where: dict | None = None) -> list[dict]:
        try:
            coll = self._collection(collection, create=False)
        except Exception:
            return []
        kwargs = {"where": _chroma_where(where)} if where else {}
        try:
            result = coll.query(
                query_embeddings=[embedding],
                n_results=max(1, k),
                include=["documents", "metadatas", "distances"],
                **kwargs,
            )
        except Exception as exc:
            logger.warning("Vector query failed: %s", exc)
            return []
        ids = (result.get("ids") or [[]])[0]
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        dists = (result.get("distances") or [[]])[0]
        out = []
        for i, doc_id in enumerate(ids):
            out.append(
                {
                    "id": doc_id,
                    "document": docs[i] or "",
                    "metadata": metas[i] or {},
                    "score": float(1.0 - dists[i]) if i < len(dists) else 0.0,
                }
            )
        return out

    def delete_collection(self, collection: str) -> None:
        try:
            self.client.delete_collection(collection)
        except Exception:
            pass  # already gone

    def count(self, collection: str) -> int:
        try:
            return self._collection(collection, create=False).count()
        except Exception:
            return 0


def get_vector_store():
    """Return the configured vector store (cached per settings key)."""
    global _store_instance, _store_key
    key = (settings.VECTOR_BACKEND, str(settings.CHROMA_DIR))
    with _store_lock:
        if _store_instance is not None and _store_key == key:
            return _store_instance
        backend = (settings.VECTOR_BACKEND or "chroma").lower()
        if backend == "local":
            _store_instance = LocalVectorStore(Path(settings.CHROMA_DIR) / "local")
        else:
            try:
                _store_instance = ChromaVectorStore(Path(settings.CHROMA_DIR))
            except Exception as exc:
                logger.warning(
                    "ChromaDB unavailable (%s); using the local vector store.",
                    exc,
                )
                _store_instance = LocalVectorStore(Path(settings.CHROMA_DIR) / "local")
        _store_key = key
        return _store_instance
