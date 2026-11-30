"""cerita.py — mencari buku dari ingatan pembaca tentang ceritanya.

Contoh: "tentara yang melawan para raksasa" -> Attack on Titan,
        "geng motor mengalahkan kekuatan supernatural" -> Akira.

Dokumen = sinopsis + kata kunci buku (kata kunci diberi bobot dua kali, karena
kata kunci memang dipilih sebagai ciri khas cerita). Prapemrosesan sama dengan
pencarian judul (ir.py): case folding, tokenisasi, stopword, stemming yang
divalidasi kamus. Bedanya:

1. Pembobotan TF-IDF sublinear: w = (1 + log10 tf) × log10(N / df).
   Sinopsis lebih panjang dari judul, jadi kata yang muncul berkali-kali
   tidak boleh terlalu mendominasi.
2. Ekspansi sinonim (data/sinonim.json): "tentara" ikut mencari "pasukan",
   "supernatural" ikut mencari "psikis". Kata hasil ekspansi berbobot 0,6.
3. Skor akhir = cosine + bonus cakupan + bonus frasa kata kunci:
   - cakupan: bagian kata kueri (bukan sinonim) yang ditemukan di dokumen,
     supaya buku yang cocok dengan "tentara" DAN "raksasa" mengalahkan buku
     yang hanya cocok satu kata tetapi kebetulan bobotnya tinggi;
   - frasa: kata kunci dua kata atau lebih ("motor merah", "geng motor")
     yang semua katanya ada di kueri.

Hasil membawa `cocok` (kata di sinopsis/kata kunci yang cocok) dan `frasa`
(kata kunci yang cocok utuh), untuk ditampilkan sebagai alasan.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .ir import STOPWORDS, stem, tokenize

# Kata yang sering muncul di kalimat pembaca tapi tidak membedakan cerita.
STOP_CERITA = STOPWORDS | {
    "seorang", "sebuah", "seekor", "mereka", "ia", "dia", "nya", "kami", "kita", "aku", "saya",
    "bisa", "dapat", "harus", "ingin", "mau", "jadi", "menjadi", "ada", "punya", "lalu", "kemudian",
    "setelah", "sebelum", "sambil", "bersama", "masing", "sendiri", "sangat", "lebih", "paling",
    "banyak", "semua", "setiap", "sang", "si", "tokoh", "cerita", "kisah", "novel", "komik",
    "tentang", "soal", "gitu", "gak", "nggak", "tidak", "yg", "dgn", "utk", "tapi", "namun",
    "itu", "ini", "pernah", "baca", "lupa", "judul", "judulnya", "orang",
    # keterangan format di sinopsis buku contoh, bukan isi cerita
    "contoh", "dibaca", "kanan", "kiri", "gulir", "digulir", "format", "jilid", "penutup", "mencoba", "berformat",
}

W_KUNCI = 2          # kata kunci dihitung dua kali
W_SINONIM = 0.6      # bobot kata hasil ekspansi sinonim
BONUS_CAKUPAN = 0.25
BONUS_FRASA = 0.15
BATAS_FRASA = 0.3
RASIO_MIN = 0.35     # hasil di bawah 35% skor teratas tidak ditampilkan


def load_synonyms(path: Path | None) -> list[list[str]]:
    if not path or not Path(path).exists():
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [g for g in data.get("kelompok", []) if isinstance(g, list)]


@dataclass
class StoryHit:
    doc: int
    score: float
    cocok: list[str] = field(default_factory=list)
    frasa: list[str] = field(default_factory=list)
    cakupan: int = 0          # berapa kata kueri (bukan sinonim) yang ditemukan di buku ini


class StoryIndex:
    def __init__(self, docs: list[dict], synonyms: list[list[str]] | None = None):
        """docs: [{"sinopsis": str, "kata_kunci": [str, ...]}, ...]"""
        self.N = len(docs)
        raw = [(tokenize(d.get("sinopsis") or ""), [tokenize(k) for k in d.get("kata_kunci") or []]) for d in docs]
        vocab = {t for syn, keys in raw for t in syn + [w for k in keys for w in k]}
        for group in synonyms or []:
            for phrase in group:
                vocab.update(tokenize(phrase))
        self.dictionary = vocab
        self._stem_cache: dict[str, str] = {}

        self.tf: list[dict[str, float]] = []
        self.surface: list[dict[str, set[str]]] = []
        self.phrases: list[list[tuple[str, frozenset[str]]]] = []
        for d, (syn, keys) in zip(docs, raw):
            tf: dict[str, float] = {}
            surf: dict[str, set[str]] = {}
            for t in syn:
                if t in STOP_CERITA:
                    continue
                s = self.stem(t)
                tf[s] = tf.get(s, 0) + 1
                surf.setdefault(s, set()).add(t)
            phr = []
            for text, toks in zip(d.get("kata_kunci") or [], keys):
                stems = [self.stem(t) for t in toks if t not in STOP_CERITA]
                for s, t in zip(stems, [t for t in toks if t not in STOP_CERITA]):
                    tf[s] = tf.get(s, 0) + W_KUNCI
                    surf.setdefault(s, set()).add(t)
                if len(set(stems)) >= 2:
                    phr.append((text, frozenset(stems)))
            self.tf.append(tf)
            self.surface.append(surf)
            self.phrases.append(phr)

        df: dict[str, int] = {}
        for tf in self.tf:
            for t in tf:
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log10(self.N / n) for t, n in df.items()}
        self.vec: list[dict[str, float]] = []
        self.norm: list[float] = []
        for tf in self.tf:
            v = {t: (1 + math.log10(c)) * self.idf[t] for t, c in tf.items() if self.idf[t] > 0}
            self.vec.append(v)
            self.norm.append(math.sqrt(sum(w * w for w in v.values())) or 1.0)

        # sinonim: stem -> stem lain dalam kelompoknya
        self.syn: dict[str, set[str]] = {}
        for group in synonyms or []:
            stems = {self.stem(t) for phrase in group for t in tokenize(phrase) if t not in STOP_CERITA}
            for s in stems:
                self.syn.setdefault(s, set()).update(stems - {s})

    def stem(self, word: str) -> str:
        if word not in self._stem_cache:
            self._stem_cache[word] = stem(word, self.dictionary)
        return self._stem_cache[word]

    # ---------- kueri ----------
    def query_terms(self, query: str) -> list[str]:
        return [self.stem(t) for t in tokenize(query) if t not in STOP_CERITA and len(t) > 1]

    def unmatched(self, query: str, hits: list["StoryHit"]) -> list[str]:
        """Kata kueri (bentuk aslinya) yang tidak muncul, termasuk lewat sinonim, di hasil mana pun.
        Ditampilkan supaya pembaca tahu bagian mana dari ingatannya yang tidak dikenali sistem."""
        out = []
        for w in tokenize(query):
            if w in STOP_CERITA or len(w) <= 1:
                continue
            t = self.stem(w)
            alts = {t} | self.syn.get(t, set())
            if not any(any(a in self.vec[h.doc] for a in alts) for h in hits) and w not in out:
                out.append(w)
        return out

    def query_vector(self, query: str) -> tuple[dict[str, float], set[str]]:
        terms = self.query_terms(query)
        original = set(terms)
        q: dict[str, float] = {}
        for t in terms:
            q[t] = q.get(t, 0) + 1.0
        for t in original:
            for s in self.syn.get(t, ()):
                if s not in original:
                    q[s] = max(q.get(s, 0), W_SINONIM)
        return {t: w * self.idf.get(t, 0.0) for t, w in q.items() if self.idf.get(t, 0.0) > 0}, original

    def search(self, query: str, top_k: int = 10, min_score: float = 0.05) -> list[StoryHit]:
        qvec, original = self.query_vector(query)
        if not qvec:
            return []
        qnorm = math.sqrt(sum(w * w for w in qvec.values()))
        # kata kueri dianggap "tertutup" bila kata itu sendiri atau sinonimnya ada di dokumen
        cover_sets = {t: {t} | self.syn.get(t, set()) for t in original if t in self.idf or t in self.syn}
        hits = []
        for d, vec in enumerate(self.vec):
            dot = sum(w * vec.get(t, 0.0) for t, w in qvec.items())
            if dot <= 0:
                continue
            cos = dot / (qnorm * self.norm[d])
            covered = [t for t, alts in cover_sets.items() if any(a in vec for a in alts)]
            cakupan = len(covered) / max(1, len(cover_sets))
            frasa = [text for text, stems in self.phrases[d] if stems <= (original | {s for t in original for s in self.syn.get(t, ())})]
            score = cos + BONUS_CAKUPAN * cakupan + min(BATAS_FRASA, BONUS_FRASA * len(frasa))
            cocok = sorted({w for t in qvec if t in vec for w in self.surface[d].get(t, ())})
            hits.append(StoryHit(d, score, cocok, frasa, len(covered)))
        hits.sort(key=lambda h: -h.score)
        hits = [h for h in hits if h.score >= min_score]
        if hits:
            # Buang hasil yang jauh lebih lemah dari hasil teratas, dan hasil yang hanya cocok satu
            # kata padahal hasil teratas cocok dengan beberapa bagian cerita. Contoh: "si rambut kuning
            # yang ingin menjadi kepala desa" -> Naruto, tanpa buku lain yang kebetulan memuat "desa".
            top = hits[0]
            hits = [h for h in hits if h.score >= RASIO_MIN * top.score
                    and not (top.cakupan >= 2 and h.cakupan <= 1)]
        return hits[:top_k]

    def similar(self, d: int) -> list[tuple[int, float, list[str]]]:
        """Kemiripan cerita buku d dengan buku lain (cosine), beserta kata yang sama."""
        a = self.vec[d]
        out = []
        for e, b in enumerate(self.vec):
            if e == d:
                continue
            common = [t for t in a if t in b]
            if not common:
                continue
            cos = sum(a[t] * b[t] for t in common) / (self.norm[d] * self.norm[e])
            words = sorted({w for t in common for w in self.surface[e].get(t, ())},
                           key=lambda w: -b.get(self.stem(w), 0))
            out.append((e, cos, words[:3]))
        out.sort(key=lambda x: -x[1])
        return out
