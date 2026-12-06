"""isi.py — mencari dari ISI buku domain publik (teks lengkapnya), bukan hanya sinopsis.

Untuk buku yang teks lengkapnya boleh dipakai (domain publik, misalnya Azab dan
Sengsara dan Student Hidjo), sistem membaca berkas EPUB-nya, memotongnya menjadi
penggalan (±120 kata, tidak melewati batas bab), lalu mencocokkan kueri ke
penggalan-penggalan itu. Dengan begitu pembaca bisa menemukan buku dari adegan,
tokoh, atau tempat yang tidak disebut di sinopsis.

Skor penggalan = cakupan berbobot IDF:
    jumlah idf kata kueri yang ada di penggalan (atau sinonimnya)
    -------------------------------------------------------------
    jumlah idf semua kata kueri
Kata yang tidak ada di buku mana pun diberi idf tertinggi, sehingga kueri yang
sebagian besar katanya tidak ada di isi buku tidak akan lolos. Kata yang sangat
umum ("rumah", "hari") hanya menyumbang sedikit. Skor buku = skor penggalan
terbaiknya, ditampilkan bersama bab dan kutipan singkatnya sebagai alasan.

Satu indeks = satu bahasa. Buku berbahasa Indonesia memakai stemmer + sinonim bahasa
Indonesia; buku berbahasa lain (literatur dunia dari Standard Ebooks, bahasa Inggris)
memakai tokenisasi bahasa itu dari multibahasa.py. Selain teks lengkap, sebuah indeks
juga bisa menerima penggalan tambahan (mis. ringkasan alur per adegan yang ditulis
dalam bahasa Indonesia untuk buku berbahasa Inggris).
"""
from __future__ import annotations

import html
import math
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from posixpath import dirname, join, normpath

from .cerita import STOP_CERITA
from .ir import stem, tokenize
from . import multibahasa

PANJANG = 120          # target kata per penggalan
MIN_KATA_BAB = 150     # dokumen lebih pendek dari ini (sampul, daftar isi, lisensi) dilewati
LEWATI = re.compile(r"(^|/)(nav|toc|title|cover|about|catatan[-_]bookshelf)[^/]*\.x?html?$", re.I)

_cache: dict[tuple[str, float], list[tuple[str, str]]] = {}


@dataclass
class Penggalan:
    buku: int            # indeks buku di daftar dokumen pencarian
    bab: str
    teks: str


@dataclass
class IsiHit:
    doc: int
    score: float
    bab: str
    kutipan: str
    cocok: list[str] = field(default_factory=list)
    kata: set[str] = field(default_factory=set)      # stem kueri yang tertutup
    rapat: float = 0.0
    dekat: bool = False      # semua kata kueri yang cocok muncul berdekatan (dalam satu frasa/kalimat pendek)
    jumlah: int = 1          # berapa penggalan di buku ini yang lolos (adegan yang sama disebut berulang)
    unik: bool = False       # kueri satu kata yang hanya ada di satu buku (mis. nama tokoh "Weena")
    langka: bool = False     # salah satu kata yang cocok hanya ada di sedikit buku (mis. "doubloon", "Thunder Child")


def _teks(fragmen: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragmen))).strip()


def baca_epub(path: Path) -> list[tuple[str, str]]:
    """[(judul bab, paragraf)] sesuai urutan spine; halaman non-cerita dilewati. Disimpan di cache per mtime."""
    key = (str(path), path.stat().st_mtime)
    if key in _cache:
        return _cache[key]
    out: list[tuple[str, str]] = []
    with zipfile.ZipFile(path) as z:
        container = z.read("META-INF/container.xml").decode("utf-8", "ignore")
        opf_path = re.search(r'full-path="([^"]+)"', container).group(1)
        opf = z.read(opf_path).decode("utf-8", "ignore")
        base = dirname(opf_path)
        items = {m.group(1): m.group(2) for m in re.finditer(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', opf)}
        items.update({m.group(2): m.group(1) for m in re.finditer(r'<item\b[^>]*\bhref="([^"]+)"[^>]*\bid="([^"]+)"', opf)})
        spine = re.findall(r'<itemref\b[^>]*\bidref="([^"]+)"', opf)
        for idref in spine:
            href = items.get(idref)
            if not href or LEWATI.search(href):
                continue
            raw = z.read(normpath(join(base, href))).decode("utf-8", "ignore")
            # Standard Ebooks: halaman depan/belakang (kolofon, lisensi, daftar ilustrasi, catatan akhir) dilewati,
            # dan nama bab diambil dari <title> berkas ("I: Down the Rabbit-Hole", "A Scandal in Bohemia")
            body = re.search(r"<body\b[^>]*>", raw)
            se_bab = None
            if body and "epub:type" in body.group(0):
                if re.search(r"frontmatter|backmatter", body.group(0)):
                    continue
                t = re.search(r"<title>(.*?)</title>", raw, flags=re.S)
                se_bab = _teks(t.group(1)) if t else ""
            raw = re.sub(r"<(aside|nav|script|style|figure)\b.*?</\1>", " ", raw, flags=re.S | re.I)
            raw = re.sub(r'<(section|div)\b[^>]*class="[^"]*(catatan|footnote|bs-kaki)[^"]*".*?</\1>', " ", raw, flags=re.S | re.I)
            if len(_teks(raw).split()) < MIN_KATA_BAB:
                continue
            bab = se_bab or ""
            if se_bab is not None:
                raw = re.sub(r"<hgroup\b.*?</hgroup>|<h[1-6]\b.*?</h[1-6]>|<header\b.*?</header>", " ", raw, flags=re.S | re.I)
            for m in re.finditer(r"<(h[1-3])\b[^>]*>(.*?)</\1>|<p\b[^>]*>(.*?)</p>", raw, flags=re.S | re.I):
                if m.group(1):
                    judul = m.group(2)
                    no = re.search(r'bs-bab__no">(.*?)</span>', judul)
                    nama = re.search(r'bs-bab__judul">(.*?)</span>', judul)
                    bab = f"{_teks(no.group(1))}: {_teks(nama.group(1))}" if no and nama else _teks(judul)
                    if bab.lower().startswith(("catatan", "daftar isi")):
                        bab = "__lewati__"
                    continue
                if bab == "__lewati__":
                    continue
                p = _teks(m.group(3))
                if len(p.split()) >= 4:
                    out.append((bab, p))
    _cache[key] = out
    return out


def potong(paragraf: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Gabungkan paragraf menjadi penggalan ±PANJANG kata tanpa melewati batas bab."""
    out, buf, bab_buf, n = [], [], None, 0
    for bab, p in paragraf:
        if buf and (bab != bab_buf or n >= PANJANG):
            out.append((bab_buf, " ".join(buf)))
            buf, n = [], 0
        bab_buf = bab
        buf.append(p)
        n += len(p.split())
    if buf:
        out.append((bab_buf, " ".join(buf)))
    return out


class IsiIndex:
    def __init__(self, sumber: dict[int, Path], kamus: set[str] | None = None,
                 synonyms: list[list[str]] | None = None, bahasa: str = "id",
                 tambahan: list[tuple[int, str, str]] | None = None):
        """sumber: {indeks buku: path EPUB}. kamus: kosakata tambahan untuk validasi stemming.
        bahasa: bahasa teksnya ("id" = stemmer bahasa Indonesia, selain itu tokenisasi multibahasa.py).
        tambahan: penggalan lain [(indeks buku, label, teks)], mis. ringkasan alur per adegan."""
        self.bahasa = bahasa
        self.penggalan: list[Penggalan] = []
        for doc, path in sumber.items():
            try:
                for bab, teks in potong(baca_epub(path)):
                    self.penggalan.append(Penggalan(doc, bab, teks))
            except (OSError, KeyError, AttributeError, zipfile.BadZipFile):
                continue                                   # berkas rusak/hilang: buku itu tidak diindeks isinya
        for doc, label, teks in tambahan or []:
            self.penggalan.append(Penggalan(doc, label, teks))
        # judul bab ikut dihitung ("Banjir", "Dalam Rumah Bambu Mariamin") karena merangkum isi bab itu
        teks_p = [f"{re.sub(r'^Bab [^:]*:', '', p.bab or '')} {p.teks}" for p in self.penggalan]
        toks = [tokenize(t) for t in teks_p] if bahasa == "id" else [[] for _ in teks_p]
        self.kamus = set(kamus or ()) | {t for ts in toks for t in ts}
        self._stem: dict[str, str] = {}
        self.sets: list[dict[str, int]] = []      # stem -> jumlah kemunculan di penggalan
        self.surface: list[dict[str, str]] = []
        self.urut: list[list[str]] = []           # stem sesuai urutan di penggalan (untuk mengukur kedekatan)
        df: dict[str, int] = {}
        for i, ts in enumerate(toks):
            st, surf = {}, {}
            pasangan = self._istilah(ts) if bahasa == "id" else multibahasa.tokens(teks_p[i], bahasa)
            self.urut.append([s for s, _ in pasangan])
            for s, t in pasangan:
                st[s] = st.get(s, 0) + 1
                surf.setdefault(s, t)
            self.sets.append(st)
            self.surface.append(surf)
            for s in st:
                df[s] = df.get(s, 0) + 1
        self.N = len(self.penggalan)
        self.idf = {s: math.log10((self.N + 1) / (n + 0.5)) for s, n in df.items()}
        self.idf_maks = math.log10((self.N + 1) / 0.5) if self.N else 1.0
        self.syn: dict[str, set[str]] = {}
        for group in (synonyms or []) if bahasa == "id" else []:
            stems = {self.stem(t) for phrase in group for t in tokenize(phrase) if t not in STOP_CERITA}
            for s in stems:
                self.syn.setdefault(s, set()).update(stems - {s})
        self.buku = {p.buku for p in self.penggalan}
        # di buku mana saja sebuah istilah muncul (kueri satu kata yang hanya ada di satu buku = khas buku itu)
        self.buku_istilah: dict[str, set[int]] = {}
        for p, st in zip(self.penggalan, self.sets):
            for s in st:
                self.buku_istilah.setdefault(s, set()).add(p.buku)

    def stem(self, word: str) -> str:
        if self.bahasa != "id":
            t = multibahasa.tokens(word, self.bahasa)
            return t[0][0] if t else word.lower()
        if word not in self._stem:
            self._stem[word] = stem(word, self.kamus)
        return self._stem[word]

    def _istilah(self, ts: list[str]) -> list[tuple[str, str]]:
        """[(stem, kata asli)] untuk kata bahasa Indonesia yang sudah ditokenisasi (tanpa stopword)."""
        return [(self.stem(t), t) for t in ts if t not in STOP_CERITA and len(t) > 1]

    def istilah_kueri(self, query: str) -> list[str]:
        """Istilah kueri menurut indeks ini (urut, tanpa duplikat)."""
        pasangan = self._istilah(tokenize(query)) if self.bahasa == "id" else multibahasa.tokens(query, self.bahasa)
        return list(dict.fromkeys(s for s, _ in pasangan))

    def search(self, query: str, ambang: float = 0.6) -> dict[int, IsiHit]:
        """{indeks buku: hit terbaik} untuk buku yang punya penggalan dengan skor >= ambang."""
        if not self.N:
            return {}
        terms = self.istilah_kueri(query)
        if not terms:
            return {}
        alts = {t: {t} | self.syn.get(t, set()) for t in terms}
        bobot = {t: max((self.idf.get(a, 0.0) for a in alts[t] if a in self.idf), default=self.idf_maks) for t in terms}
        total = sum(bobot.values()) or 1.0
        minimal = 1 if len(terms) == 1 else 2
        unik = len(terms) == 1 and len(set().union(*(self.buku_istilah.get(a, set()) for a in alts[terms[0]]))) == 1
        best: dict[int, IsiHit] = {}
        jumlah: dict[int, int] = {}
        for i, st in enumerate(self.sets):
            covered = [t for t in terms if any(a in st for a in alts[t])]
            if len(covered) < minimal:
                continue
            kata = {a for t in covered for a in alts[t] if a in st}
            if len(kata) < minimal:               # satu kata yang kebetulan sinonim dua kata kueri tidak cukup
                continue
            score = sum(bobot[t] for t in covered) / total
            if score < ambang:
                continue
            p = self.penggalan[i]
            jumlah[p.buku] = jumlah.get(p.buku, 0) + 1
            # skor sama: penggalan yang lebih sering menyebut kata-kata itu lebih mewakili
            rapat = sum(math.log1p(st.get(a, 0)) for t in covered for a in alts[t])
            dekat = self._dekat(i, [alts[t] for t in covered])
            cur = best.get(p.buku)
            if cur and (cur.score, cur.dekat, cur.rapat) >= (round(score, 4), dekat, rapat):
                continue
            cocok = sorted({self.surface[i][a] for a in kata})
            langka = any(len(self.buku_istilah.get(a, ())) <= 2 for a in kata)
            best[p.buku] = IsiHit(p.buku, round(score, 4), p.bab, self.kutipan(p.teks, cocok), cocok, set(covered),
                                  rapat=rapat, dekat=dekat, unik=unik, langka=langka)
        for d, h in best.items():
            h.jumlah = jumlah[d]
        return best

    def _dekat(self, i: int, kelompok: list[set[str]]) -> bool:
        """Apakah ada jendela pendek di penggalan i yang memuat semua kelompok kata (masing-masing satu)?"""
        if len(kelompok) < 2:
            return True
        lebar = 2 * len(kelompok) + 3
        pos = [(j, k) for j, s in enumerate(self.urut[i]) for k, g in enumerate(kelompok) if s in g]
        terakhir: dict[int, int] = {}
        for j, k in pos:
            terakhir[k] = j
            if len(terakhir) == len(kelompok) and j - min(terakhir.values()) < lebar:
                return True
        return False

    @staticmethod
    def kutipan(teks: str, cocok: list[str], lebar: int = 28) -> str:
        """Potongan ±lebar kata di sekitar tempat kata-kata yang cocok paling rapat."""
        kata = teks.split()
        if len(kata) <= lebar:
            return teks
        target = {c.lower() for c in cocok}
        pos = [i for i, w in enumerate(kata) if any(t in w.lower() for t in target)]
        if not pos:
            return " ".join(kata[:lebar]) + " …"
        mulai, terbaik = 0, -1
        for i in range(0, len(kata) - lebar + 1):
            n = sum(1 for p in pos if i <= p < i + lebar)
            if n > terbaik:
                terbaik, mulai = n, i
        awal = "… " if mulai > 0 else ""
        akhir = " …" if mulai + lebar < len(kata) else ""
        return awal + " ".join(kata[mulai:mulai + lebar]) + akhir
