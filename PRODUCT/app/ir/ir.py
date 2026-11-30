"""
ir.py — mesin temu kembali judul buku (Vector Space Model).

Tahapan:
  1. Case folding        : semua huruf menjadi huruf kecil.
  2. Tokenisasi          : teks dipecah menjadi kata.
  3. Stopword removal    : kata umum bahasa Indonesia dibuang.
  4. Stemming            : Nazief–Adriani yang disederhanakan, divalidasi kamus.
  5. Inverted index      : term -> {id dokumen: tf}.
  6. Pembobotan TF-IDF   : w = tf × log10(N / df).
  7. Perankingan         : cosine similarity antara vektor kueri dan dokumen.
  8. Potongan kata       : 1 huruf = awal judul, 2+ huruf = awal kata,
                           3+ huruf = di dalam kata.

Catatan: berkas ini sengaja berdiri sendiri (tanpa library) supaya bisa
ditukar dengan ir.py milik proyek STKI. Yang dipakai aplikasi hanya kelas
`IRIndex` dan fungsi `normalize`, `tokenize`, `stem`.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field

STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "pada", "dalam", "atau",
    "ini", "itu", "adalah", "akan", "juga", "tidak", "sudah", "telah", "oleh", "para",
    "sebagai", "karena", "agar", "bagi", "tentang", "hingga", "sampai", "saat", "ketika",
    "the", "of", "a", "an", "and", "on", "in", "to",
}

# Kamus kata dasar kecil. Kamus ini digabung dengan kata-kata korpus saat
# indeks dibangun, supaya stemmer hanya memotong imbuhan bila hasilnya
# memang kata yang dikenal.
KATA_DASAR = {
    "cerita", "mimpi", "cinta", "hujan", "bulan", "bumi", "matahari", "pulang", "perahu",
    "kertas", "menara", "negeri", "ayat", "luka", "cantik", "manusia", "pelangi", "laskar",
    "petir", "hantu", "buta", "gua", "tengkorak", "raksasa", "tentara", "lawan", "jaga",
    "angin", "baca", "tulis", "buku", "rumah", "jalan", "lari", "pergi", "datang", "hidup",
    "mati", "jatuh", "bintang", "putri", "ksatria", "dukuh", "ronggeng", "azab", "sengsara",
    "asuh", "salah", "layar", "kembang", "kenang", "rindu", "sunyi", "nyanyi", "kenal",
    "temu", "cari", "lihat", "dengar", "rasa", "pikir", "kata", "dunia", "kota", "desa",
    "laut", "darat", "api", "air", "tanah", "langit", "malam", "pagi", "siang", "sore",
}

_TOKEN = re.compile(r"[a-z0-9]+")
_PARTICLE = ("lah", "kah", "tah", "pun")
_POSSESSIVE = ("ku", "mu", "nya")
_SUFFIX = ("kan", "an", "i")


def normalize(text: str) -> str:
    """Huruf kecil, buang aksen dan apostrof."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower().replace("'", "").replace("’", "")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(normalize(text))


def _strip_prefix(word: str) -> list[str]:
    """Kandidat kata setelah awalan dibuang (dengan peluluhan Nazief–Adriani)."""
    out: list[str] = []
    rules = [
        ("meng", ["", "k"]), ("meny", ["s"]), ("mem", ["", "p"]), ("men", ["", "t"]), ("me", [""]),
        ("peng", ["", "k"]), ("peny", ["s"]), ("pem", ["", "p"]), ("pen", ["", "t"]),
        ("per", [""]), ("pe", [""]), ("ber", [""]), ("be", [""]), ("ter", [""]),
        ("di", [""]), ("ke", [""]), ("se", [""]),
    ]
    for prefix, recodes in rules:
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            rest = word[len(prefix):]
            out.extend(r + rest for r in recodes)
    return out


def stem(word: str, dictionary: set[str] | frozenset[str] = frozenset()) -> str:
    """Stemming yang hanya menerima hasil yang ada di kamus."""
    if len(word) <= 3 or word in KATA_DASAR:
        return word
    candidates = [word]
    for group in (_PARTICLE, _POSSESSIVE, _SUFFIX):
        nxt = []
        for c in candidates:
            for suf in group:
                if c.endswith(suf) and len(c) - len(suf) >= 3:
                    nxt.append(c[: -len(suf)])
        candidates += nxt
    with_prefix = []
    for c in candidates:
        for p in _strip_prefix(c):
            with_prefix.append(p)
            with_prefix.extend(_strip_prefix(p))  # awalan ganda: memper-, diper-
    for c in [*with_prefix, *candidates[1:]]:
        if c in KATA_DASAR:
            return c
    for c in [*with_prefix, *candidates[1:]]:
        if (c in KATA_DASAR or c in dictionary) and c != word and len(c) >= 3:
            return c
    return word


@dataclass
class Hit:
    doc: int
    score: float
    matched: list[str] = field(default_factory=list)  # kata asli di judul yang cocok
    kind: str = "vsm"                                 # "vsm" atau "potongan"


class IRIndex:
    """Indeks terbalik + TF-IDF untuk sekumpulan dokumen pendek (judul)."""

    def __init__(self, docs: list[str]):
        self.docs = docs
        self.N = len(docs)
        raw_tokens = [tokenize(d) for d in docs]
        self.dictionary = {t for toks in raw_tokens for t in toks}
        self.doc_terms: list[list[str]] = []
        self.surface: list[dict[str, list[str]]] = []  # stem -> kata asli
        for toks in raw_tokens:
            terms, surf = [], {}
            for t in toks:
                if t in STOPWORDS:
                    continue
                s = stem(t, self.dictionary)
                terms.append(s)
                surf.setdefault(s, []).append(t)
            self.doc_terms.append(terms)
            self.surface.append(surf)

        self.index: dict[str, dict[int, int]] = {}
        for i, terms in enumerate(self.doc_terms):
            for t in terms:
                self.index.setdefault(t, {})
                self.index[t][i] = self.index[t].get(i, 0) + 1
        self.idf = {t: math.log10(self.N / len(p)) if p else 0.0 for t, p in self.index.items()}
        self.doc_vec: list[dict[str, float]] = []
        self.doc_norm: list[float] = []
        for i, terms in enumerate(self.doc_terms):
            vec = {t: self.index[t][i] * self.idf[t] for t in set(terms)}
            self.doc_vec.append(vec)
            self.doc_norm.append(math.sqrt(sum(w * w for w in vec.values())))

    # ---------- kueri ----------
    def query_terms(self, query: str) -> list[str]:
        return [stem(t, self.dictionary) for t in tokenize(query) if t not in STOPWORDS]

    def vsm(self, query: str) -> list[Hit]:
        terms = self.query_terms(query)
        if not terms:
            return []
        qtf: dict[str, int] = {}
        for t in terms:
            qtf[t] = qtf.get(t, 0) + 1
        qvec = {t: tf * self.idf.get(t, 0.0) for t, tf in qtf.items()}
        qnorm = math.sqrt(sum(w * w for w in qvec.values()))
        candidates = {d for t in qvec for d in self.index.get(t, {})}
        hits = []
        for d in candidates:
            dot = sum(qvec[t] * self.doc_vec[d].get(t, 0.0) for t in qvec)
            if dot <= 0 or qnorm == 0 or self.doc_norm[d] == 0:
                # term muncul di semua dokumen (idf 0): tetap dianggap cocok, skor kecil
                dot = 1e-6
                cos = dot
            else:
                cos = dot / (qnorm * self.doc_norm[d])
            matched = sorted({w for t in qvec for w in self.surface[d].get(t, [])})
            hits.append(Hit(d, cos, matched, "vsm"))
        hits.sort(key=lambda h: (-h.score, self.docs[h.doc]))
        return hits

    def partial(self, query: str) -> list[Hit]:
        """Potongan kata, untuk kueri yang belum berupa kata utuh."""
        q = normalize(query).strip()
        if not q:
            return []
        last = tokenize(q)[-1] if tokenize(q) else ""
        hits = []
        for d, title in enumerate(self.docs):
            words = tokenize(title)
            flat = normalize(title)
            matched, score = [], 0.0
            if flat.startswith(q):
                score, matched = 0.9, words[:1]
            elif len(last) >= 2 and any(w.startswith(last) for w in words):
                score, matched = 0.6, [w for w in words if w.startswith(last)]
            elif len(last) >= 3 and any(last in w for w in words):
                score, matched = 0.3, [w for w in words if last in w]
            if score:
                hits.append(Hit(d, score, matched, "potongan"))
        hits.sort(key=lambda h: (-h.score, self.docs[h.doc]))
        return hits

    def search(self, query: str, top_k: int | None = None) -> list[Hit]:
        """VSM lebih dulu, lalu hasil potongan kata yang belum muncul."""
        out = self.vsm(query)
        seen = {h.doc for h in out}
        for h in self.partial(query):
            if h.doc not in seen:
                h.score *= 0.5  # selalu di bawah hasil VSM yang skornya wajar
                out.append(h)
                seen.add(h.doc)
        return out[:top_k] if top_k else out
