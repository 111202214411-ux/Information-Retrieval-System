"""Indeks nama penulis: tanpa stemming, dengan penyeragaman ejaan lama."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_OLD_SPELLING = (("oe", "u"), ("dj", "j"), ("tj", "c"))


def normalize_name(name: str) -> str:
    """Huruf kecil, tanpa aksen/tanda baca, ejaan lama diseragamkan."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    for old, new in _OLD_SPELLING:
        text = text.replace(old, new)
    return " ".join(text.split())


def slugify(name: str) -> str:
    return "-".join(normalize_name(name).split()) or "penulis"


def _lev1(a: str, b: str) -> bool:
    """True bila jarak Levenshtein a dan b paling banyak 1."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = j = diff = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            diff += 1
            if diff > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return diff + (len(b) - j) + (len(a) - i) <= 1


@dataclass
class AuthorHit:
    key: int      # indeks penulis di daftar
    score: float


class AuthorIndex:
    def __init__(self, names: list[str]):
        self.names = names
        self.norm = [normalize_name(n) for n in names]
        self.tokens = [n.split() for n in self.norm]

    def search(self, query: str) -> list[AuthorHit]:
        q = normalize_name(query)
        if not q:
            return []
        qtok = q.split()
        hits = []
        for i, (full, toks) in enumerate(zip(self.norm, self.tokens)):
            if full == q:
                score = 4.0
            elif all(t in toks for t in qtok):
                score = 3.0
            elif all(any(w.startswith(t) for w in toks) for t in qtok) and len(q) >= 2:
                score = 2.0
            elif all(len(t) >= 5 and any(_lev1(t, w) for w in toks) for t in qtok):
                score = 1.0
            else:
                continue
            hits.append(AuthorHit(i, score))
        return sorted(hits, key=lambda h: (-h.score, self.names[h.key]))
