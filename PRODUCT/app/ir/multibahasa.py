"""Cari dari cerita dalam bahasa selain Indonesia.

Setiap bahasa punya indeks TF-IDF sendiri yang dibangun dari terjemahan sinopsis, kata kunci cerita,
serta nama genre dan subgenre buku (i18n/buku/<kode>.txt dan i18n/<kode>.txt). Kueri dalam bahasa itu
dicocokkan ke indeks bahasanya; hasilnya digabung (skor tertinggi) dengan indeks bahasa Indonesia,
jadi kueri berbahasa Indonesia dan nama diri (Belitong, Naruto) tetap ditemukan dari bahasa apa pun.

Tokenisasi mengikuti aksaranya, tanpa kamus atau stemmer berat:
- aksara Latin & Kirilik: huruf kecil, diakritik dibuang, kata umum dibuang, lalu dipotong 5 huruf
  (pemotongan awalan adalah stemmer sederhana yang cukup baik untuk bahasa Eropa);
- Arab: harakat dibuang, alif diseragamkan, awalan al-/wa-/bi- dilepas;
- Devanagari (Hindi): akhiran infleksi umum dilepas;
- Han (Tionghoa), Kana (Jepang), Hangul (Korea): bigram karakter (dan unigram untuk Han), sebab kata
  tidak dipisah spasi dan partikel melekat pada kata.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
I18N = ROOT / "i18n"

STOP = {
    "en": "a an the of to in on at by for with from and or but is are was were be been it its this that these those who whom "
          "which what as into about his her their there he she they them him we you your i my me can could will would "
          "has have had do does did not no so than then up out over after before one".split(),
    "es": "el la los las un una unos unas de del al a en y o que con por para su sus se es son lo le les como mas pero "
          "sin sobre entre muy ya cuando donde quien".split(),
    "fr": "le la les un une des de du d l a au aux en et ou que qui qu avec par pour sur dans son sa ses se s est sont "
          "ce cette ces il elle ils elles ne pas plus mais leur leurs y".split(),
    "de": "gegen der die das den dem des ein eine einen einem einer eines und oder zu zum zur im in am an auf aus mit von fur "
          "ist sind war wird sich sein seine ihr ihre er sie es nicht als wie bei nach vor dass".split(),
    "pt": "o a os as um uma uns umas de do da dos das em no na nos nas e ou que com por para pelo pela seu sua seus "
          "suas se e sao como mas ao aos".split(),
    "ru": "и в во на с со к ко о об от до по за из у а но что как это его ее их он она они который которая которые "
          "не для же бы ли".split(),
    "ar": "في من على الى إلى عن مع و او أو ثم هو هي هم التي الذي الذين ان أن".split(),
    "hi": "का की के को में से पर और है हैं था थी थे एक यह वह जो ने भी तो कि लिए तक".split(),
}

_ACAK = re.compile(r"[̀-ͯ]")
_HARAKAT = re.compile(r"[ً-ْـ]")
_HI_AKHIR = ("ियों", "ाओं", "ाएं", "ाएँ", "ों", "ें", "ीं", "ाँ", "ा", "ी", "े")


def _latin(word: str) -> str:
    return _ACAK.sub("", unicodedata.normalize("NFKD", word))


def tokens(text: str, kode: str) -> list[tuple[str, str]]:
    """Daftar (istilah, bentuk asli) dari teks dalam bahasa `kode`."""
    text = (text or "").lower()
    out: list[tuple[str, str]] = []
    stop = set(STOP.get(kode, ()))
    for m in re.finditer(r"[\w\u0900-\u097f\u3040-\u30ff]+", text):
        w = m.group(0)
        if re.fullmatch(r"[\d_]+", w):
            if len(w) == 4:
                out.append((w, w))            # tahun (1965, 1998) tetap berguna
            continue
        if re.search(r"[぀-ヿ㐀-鿿가-힯]", w):
            # CJK & Hangul: bigram per rangkaian aksara yang sama, ditambah unigram Han
            for run in re.findall(r"[぀-ヿ㐀-鿿]+|[가-힯]+|[a-z0-9]+", w):
                if re.fullmatch(r"[a-z0-9]+", run):
                    out.append((run[:5], run))
                    continue
                if len(run) == 1:
                    out.append((run, run))
                for i in range(len(run) - 1):
                    out.append((run[i:i + 2], run))
                if re.match(r"[㐀-鿿]", run):
                    out += [(c, run) for c in run if re.match(r"[㐀-鿿]", c) and c not in "的了是在和与为一个中"]
            continue
        if re.search(r"[؀-ۿ]", w):
            t = _HARAKAT.sub("", w).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
            if t in stop or len(t) < 2:
                continue
            for p in ("وال", "بال", "فال", "كال", "لل", "ال"):
                if t.startswith(p) and len(t) - len(p) >= 3:
                    t = t[len(p):]
                    break
            else:
                if t[0] in "وبفل" and len(t) >= 5:
                    t = t[1:]
            out.append((t[:5], w))
            continue
        if re.search(r"[ऀ-ॿ]", w):
            if w in stop:
                continue
            t = w
            for s in _HI_AKHIR:
                if t.endswith(s) and len(t) - len(s) >= 2:
                    t = t[: -len(s)]
                    break
            out.append((t, w))
            continue
        t = _latin(w).replace("ё", "е")
        if t in stop or len(t) < 2:
            continue
        if kode == "en" and len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
            t = t[:-1]                        # jamak sederhana: bets -> bet, hands -> hand
        out.append((t[:5], w))
    return out


# ------------------------------------------------------------------ berkas terjemahan

def _kid(teks: str) -> str:
    return hashlib.sha1(teks.encode("utf-8")).hexdigest()[:6]


def kamus_ui(kode: str) -> dict[str, str]:
    """Teks antarmuka (bahasa Indonesia -> bahasa `kode`) dari i18n/<kode>.txt, bentuk tunggal saja."""
    p, k = I18N / f"{kode}.txt", I18N / "kunci.txt"
    if not p.exists() or not k.exists():
        return {}
    sumber = {}
    for line in k.read_text(encoding="utf-8").splitlines():
        if "\t" in line:
            i, t = line.split("\t", 1)
            sumber[i] = t
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([0-9a-f]{6})\s+(.+)$", line)
        if m and m.group(1) in sumber:
            out[sumber[m.group(1)]] = m.group(2).split("‖")[-1].strip()
    return out


@dataclass
class TerjemahanBuku:
    buku: dict[str, dict] = field(default_factory=dict)      # judul -> {sinopsis, kata_kunci, keterangan_*}
    contoh: list[str] = field(default_factory=list)          # contoh kueri di kotak cari dari cerita
    uji: list[tuple[str, str]] = field(default_factory=list)  # (kueri, judul benar) untuk evaluasi


def baca_terjemahan(kode: str) -> TerjemahanBuku:
    """Baca i18n/buku/<kode>.txt (lihat contoh formatnya di i18n/buku/en.txt)."""
    p = I18N / "buku" / f"{kode}.txt"
    hasil = TerjemahanBuku()
    if not p.exists():
        return hasil
    alias: dict[str, str] = {}
    judul = None
    uji = False
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.rstrip()
        if not line or line.startswith("#") and not line.startswith("##"):
            continue
        if line.startswith("@") and " = " in line:
            k, v = line[1:].split(" = ", 1)
            alias[k.strip()] = v.strip()
            continue
        if line.startswith("CONTOH:"):
            hasil.contoh = [x.strip() for x in line[7:].split("|") if x.strip()]
            continue
        if line.startswith("## "):
            judul = line[3:].strip()
            uji = judul == "UJI"
            if not uji:
                hasil.buku[judul] = {}
            continue
        if uji:
            if "=>" in line:
                q, j = line.split("=>", 1)
                hasil.uji.append((q.strip(), j.strip()))
            continue
        m = re.match(r"^(S|K|KI|KS):\s*(.+)$", line)
        if not m or judul is None:
            continue
        nilai = m.group(2).strip()
        if nilai.startswith("@"):
            nilai = alias.get(nilai[1:], nilai)
        kolom = {"S": "sinopsis", "K": "kata_kunci", "KI": "keterangan_isi", "KS": "keterangan_sampul"}[m.group(1)]
        hasil.buku[judul][kolom] = [x.strip() for x in nilai.split("|") if x.strip()] if kolom == "kata_kunci" else nilai
    return hasil


# ------------------------------------------------------------------ indeks

@dataclass
class HitBahasa:
    doc: int
    score: float
    cocok: list[str]


class IndeksBahasa:
    """BM25 atas teks cerita terjemahan satu bahasa.

    Skor dinormalisasi ke 0..1 (dibagi skor maksimum yang mungkin untuk kueri itu), supaya bisa
    digabung dengan skor indeks bahasa Indonesia. BM25 dipilih karena buku dengan banyak kata kunci
    tidak dirugikan seperti pada cosine biasa."""
    K1, B = 1.2, 0.75

    def __init__(self, kode: str, books: list[dict], terj: TerjemahanBuku, ui: dict[str, str]):
        self.kode = kode
        self.docs: list[Counter] = []
        df: Counter = Counter()
        for b in books:
            t = terj.buku.get(b["judul"], {})
            bagian = [(t.get("sinopsis", ""), 1)]
            bagian += [(k, 2) for k in t.get("kata_kunci", [])]          # kata kunci cerita lebih berbobot
            bagian += [(ui.get(x, ""), 1) for x in [b["genre"], *b.get("genre_tambahan", []), *b.get("subgenre", [])]]
            bagian.append((b["judul"], 1))
            tf: Counter = Counter()
            for teks, w in bagian:
                for term, _ in tokens(teks, kode):
                    tf[term] += w
            self.docs.append(tf)
            df.update(tf.keys())
        n = max(1, len(books))
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.len = [sum(tf.values()) for tf in self.docs]
        self.avg = (sum(self.len) / n) or 1.0

    def dikenal(self, q: str) -> float:
        """Bagian istilah kueri yang ada di kosakata indeks ini (0..1): petunjuk bahasa kuerinya."""
        toks = tokens(q, self.kode)
        return sum(t in self.idf for t, _ in toks) / len(toks) if toks else 0.0

    def search(self, q: str, top_k: int = 30) -> tuple[list[HitBahasa], list[str]]:
        toks = tokens(q, self.kode)
        qt = list(dict.fromkeys(t for t, _ in toks if t in self.idf))
        tak_dikenal = list(dict.fromkeys(s for t, s in toks if t not in self.idf))
        if not qt:
            return [], tak_dikenal
        maks = sum(self.idf[t] * (self.K1 + 1) for t in qt) or 1.0
        hits = []
        for d, tf in enumerate(self.docs):
            s = 0.0
            for t in qt:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.K1 + 1) / (f + self.K1 * (1 - self.B + self.B * self.len[d] / self.avg))
            if s > 0:
                cocok = list(dict.fromkeys(src for t, src in toks if t in tf))
                hits.append(HitBahasa(d, s / maks, cocok))
        hits.sort(key=lambda h: -h.score)
        return hits[:top_k], tak_dikenal
