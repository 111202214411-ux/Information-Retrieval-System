"""semantik.py — pencarian makna (opsional) dan penggabungan peringkat RRF.

Pencarian dari cerita utamanya memakai TF-IDF + sinonim (cerita.py), yang
cepat, bisa dijelaskan, dan tidak butuh unduhan. Kalau diaktifkan, kalimat
pembaca juga dibandingkan maknanya dengan sinopsis memakai model embedding
multibahasa (default: intfloat/multilingual-e5-small, ~120 MB), lalu kedua
peringkat digabung dengan Reciprocal Rank Fusion:

    skor_rrf(d) = Σ 1 / (k + peringkat_d)      dengan k = 60

Mengaktifkan:
    pip install sentence-transformers
    BOOKSHELF_SEMANTIK=1 uvicorn app.main:app
Model diunduh sekali dari Hugging Face saat server pertama kali mulai.
Tanpa itu, aplikasi otomatis memakai pencarian leksikal saja.
"""
from __future__ import annotations

import math
import os
from typing import Callable, Sequence

Encoder = Callable[[list[str]], Sequence[Sequence[float]]]
RRF_K = 60

_encoder_cache: dict[str, Encoder | None] = {}


def rrf(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Gabungkan beberapa daftar peringkat (id dokumen, urut terbaik dulu)."""
    score: dict[int, float] = {}
    for ranking in rankings:
        for pos, doc in enumerate(ranking, 1):
            score[doc] = score.get(doc, 0.0) + 1.0 / (k + pos)
    return sorted(score.items(), key=lambda x: -x[1])


def _unit(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class SemanticIndex:
    """Embedding sinopsis. Model e5 butuh awalan "passage: " dan "query: "."""

    def __init__(self, texts: list[str], encoder: Encoder):
        self.encoder = encoder
        self.vectors = [_unit(v) for v in encoder([f"passage: {t}" for t in texts])]

    def search(self, query: str, top_k: int = 20) -> list[tuple[int, float]]:
        q = _unit(self.encoder([f"query: {query}"])[0])
        sims = [(d, sum(a * b for a, b in zip(q, v))) for d, v in enumerate(self.vectors)]
        sims.sort(key=lambda x: -x[1])
        return sims[:top_k]


def load_encoder() -> Encoder | None:
    """Encoder sentence-transformers bila BOOKSHELF_SEMANTIK=1 dan modelnya bisa dimuat; selain itu None."""
    if os.environ.get("BOOKSHELF_SEMANTIK") != "1":
        return None
    name = os.environ.get("BOOKSHELF_MODEL", "intfloat/multilingual-e5-small")
    if name not in _encoder_cache:
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(name)
            _encoder_cache[name] = lambda texts: model.encode(texts, normalize_embeddings=True).tolist()
            print(f"[semantik] model {name} dimuat: pencarian cerita memakai hibrida TF-IDF + embedding")
        except Exception as e:  # paket belum dipasang, model tidak bisa diunduh, dll.
            print(f"[semantik] tidak aktif ({e.__class__.__name__}: {e}); memakai TF-IDF + sinonim saja")
            _encoder_cache[name] = None
    return _encoder_cache[name]
