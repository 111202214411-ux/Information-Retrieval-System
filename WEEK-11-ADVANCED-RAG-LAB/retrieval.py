"""
retrieval.py: indexing and retrieval for the Bookshelf collection (the standard pipeline of Session 10).

  Indexing (offline)      documents -> chunks -> embeddings -> vector store
  Retrieval (online)      query -> query embedding -> similarity search -> top-k context
  Generation (online)     prompt = template.format(context, question) -> LLM -> answer

  score(q, d)    = cosine(Encode(q), Encode(d))

This module does not depend on Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import chunking as C
import embeddings as E
import kb
import llm as L
from vectorstore import VectorStore


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class IndexSettings:
    strategy: str = "recursive"
    size: int = 800
    overlap: int = 100
    catalog: bool = True
    plots: bool = True
    fulltexts: tuple = ("alices-adventures-in-wonderland", "the-time-machine",
                        "the-strange-case-of-dr-jekyll-and-mr-hyde", "azab-dan-sengsara", "memutuskan-pertalian")
    chunk_cards: bool = False        # catalog cards are short: by default each card is one chunk
    sentence_level: bool = False     # recursive: add ". " between line and word
    percentile: float = 90.0         # semantic chunking threshold


def chunk_docs(docs: list[kb.Doc], s: IndexSettings, encoder: E.Encoder | None = None) -> list[dict]:
    out = []
    for d in docs:
        if d.kind == "catalog" and not s.chunk_cards:
            pieces = [C.Chunk(d.text, 0, len(d.text))]
        elif s.strategy == "recursive":
            pieces = C.recursive(d.text, s.size, s.overlap,
                                 C.SENTENCE_SEPARATORS if s.sentence_level else C.DEFAULT_SEPARATORS)
        elif s.strategy == "semantic":
            pieces = C.semantic(d.text, lambda t: E.standalone(encoder, t), s.percentile, max_size=s.size)[0]
        else:
            pieces = C.split(d.text, s.strategy, s.size, s.overlap)
        for j, p in enumerate(pieces):
            out.append({"id": f"{d.doc_id}#{j:04d}", "doc_id": d.doc_id, "title": d.title, "kind": d.kind,
                        "kind_label": kb.KIND_LABEL[d.kind], "lang": d.lang, "text": p.text,
                        "start": p.start, "end": p.end, "n": j, "of": len(pieces)})
    return out


def build_store(s: IndexSettings, encoder: E.Encoder) -> tuple[VectorStore, list[dict]]:
    docs = kb.load(s.catalog, s.plots, list(s.fulltexts))
    chunks = chunk_docs(docs, s, encoder)
    store = VectorStore("bookshelf", encoder)
    store.add(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
              metadatas=[{k: c[k] for k in ("title", "kind", "lang", "doc_id")} for c in chunks])
    return store, chunks


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
def retrieve(store: VectorStore, chunks: list[dict], query: str, k: int = 5, where: dict | None = None,
             tau: float = 0.05) -> list[dict]:
    res = store.query(query_texts=[query], n_results=k, where=where)
    hits = []
    for rank, (row, dist) in enumerate(zip(res["rows"][0], res["distances"][0]), 1):
        hits.append({**chunks[row], "rank": rank, "row": row, "score": 1 - dist, "distance": dist})
    if hits:
        p = L.softmax(np.array([h["score"] for h in hits]), tau)
        for h, pi in zip(hits, p):
            h["p_doc"] = float(pi)
    return hits


def rank_of(store: VectorStore, chunks: list[dict], query: str, gold: set[str], depth: int = 20) -> int | None:
    """1-based rank of the first chunk from a gold book, or None if not in the top `depth`."""
    res = store.query(query_texts=[query], n_results=depth)
    for r, row in enumerate(res["rows"][0], 1):
        if chunks[row]["title"] in gold:
            return r
    return None


def evaluate(store: VectorStore, chunks: list[dict], queries: list[dict], depth: int = 20) -> dict:
    """queries: [{"query": ..., "book": ...}] or [{"question": ..., "books": [...]}]."""
    ranks = []
    for q in queries:
        text = q.get("query") or q["question"]
        gold = {q["book"]} if "book" in q else set(q["books"])
        ranks.append(rank_of(store, chunks, text, gold, depth))
    def hit(k):
        return float(np.mean([r is not None and r <= k for r in ranks])) if ranks else 0.0
    mrr = float(np.mean([1 / r if r else 0 for r in ranks])) if ranks else 0.0
    return {"Hit@1": hit(1), "Hit@3": hit(3), "Hit@5": hit(5), "Hit@10": hit(10), "MRR": mrr, "ranks": ranks}
