"""
vectorstore.py: a small in-memory vector store with the same interface as a ChromaDB collection.

    store = VectorStore("bookshelf", encoder)
    store.add(ids=[...], documents=[...], metadatas=[...])
    store.query(query_texts=["..."], n_results=5, where={"kind": "catalog"})
        -> {"ids": [[...]], "documents": [[...]], "metadatas": [[...]], "distances": [[...]]}

Chroma's default distance for a collection is squared L2; with normalized vectors that ranks exactly like
cosine distance (||a-b||² = 2 - 2·cos). This store reports cosine distance (1 - cosine similarity), which
is what a collection created with metadata={"hnsw:space": "cosine"} returns. Search is exact (brute force):
with a few thousand chunks there is no need for an approximate index like Chroma's HNSW.
This module does not depend on Streamlit.
"""

from __future__ import annotations

import time

import numpy as np

from embeddings import Encoder


class VectorStore:
    def __init__(self, name: str, encoder: Encoder):
        self.name = name
        self.encoder = encoder
        self.ids: list[str] = []
        self.documents: list[str] = []
        self.metadatas: list[dict] = []
        self.embeddings = np.zeros((0, 0), dtype=np.float32)
        self.index_seconds = 0.0

    def add(self, ids: list[str], documents: list[str], metadatas: list[dict] | None = None,
            embeddings: np.ndarray | None = None) -> None:
        t = time.perf_counter()
        if embeddings is None:
            if not self.encoder.fitted:
                self.encoder.fit(self.documents + documents)
            embeddings = self.encoder.passages(documents)
        self.ids += ids
        self.documents += documents
        self.metadatas += metadatas or [{} for _ in ids]
        self.embeddings = embeddings if self.embeddings.size == 0 else np.vstack([self.embeddings, embeddings])
        self.index_seconds += time.perf_counter() - t

    def count(self) -> int:
        return len(self.ids)

    def _mask(self, where: dict | None) -> np.ndarray:
        if not where:
            return np.ones(len(self.ids), dtype=bool)
        keep = np.ones(len(self.ids), dtype=bool)
        for k, v in where.items():
            if isinstance(v, dict) and "$in" in v:
                keep &= np.array([m.get(k) in v["$in"] for m in self.metadatas])
            else:
                keep &= np.array([m.get(k) == v for m in self.metadatas])
        return keep

    def similarities(self, query_embedding: np.ndarray, where: dict | None = None) -> np.ndarray:
        sims = self.embeddings @ query_embedding
        sims[~self._mask(where)] = -np.inf
        return sims

    def query(self, query_texts: list[str] | None = None, n_results: int = 5, where: dict | None = None,
              query_embeddings: np.ndarray | None = None) -> dict:
        if query_embeddings is None:
            query_embeddings = self.encoder.queries(query_texts)
        out = {"ids": [], "documents": [], "metadatas": [], "distances": [], "rows": []}
        for q in query_embeddings:
            sims = self.similarities(q, where)
            n = min(n_results, int(np.isfinite(sims).sum()))
            top = np.argsort(-sims, kind="stable")[:n]
            out["ids"].append([self.ids[i] for i in top])
            out["documents"].append([self.documents[i] for i in top])
            out["metadatas"].append([self.metadatas[i] for i in top])
            out["distances"].append([float(1 - sims[i]) for i in top])
            out["rows"].append([int(i) for i in top])
        return out
