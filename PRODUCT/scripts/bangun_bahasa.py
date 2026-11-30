"""Kamus bahasa tampilan Bookshelf.

Teks sumber berbahasa Indonesia dan dipakai langsung sebagai kunci terjemahan (lihat static/i18n.js).

    python scripts/bangun_bahasa.py kunci     # kumpulkan semua teks sumber -> i18n/kunci.txt
    python scripts/bangun_bahasa.py           # i18n/<kode>.txt -> static/lang/<kode>.js (+ cek kelengkapan)

Format i18n/<kode>.txt: satu baris per teks, "<id> <terjemahan>" (spasi atau tab). <id> adalah 6 huruf pertama
sha1 dari teks sumber (sama dengan kolom pertama i18n/kunci.txt), jadi urutan baris tidak penting.
Variabel {x} harus tetap ada. Bentuk jamak dipisah " ‖ " (urutan: lihat JAMAK di static/i18n.js).
Teks sumber yang berubah otomatis dianggap kunci baru: terjemahannya perlu ditulis ulang.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
I18N = ROOT / "i18n"
LANG_OUT = STATIC / "lang"
sys.path.insert(0, str(ROOT))

from app.config import BAHASA, GENRE_TREE, PERINGATAN, SUASANA  # noqa: E402

JS_FILES = ["i18n.js", "store.js", "script.js", "akun.js", "masuk.js", "reader.js", "admin.js", "admin-pantau.js"]
HTML_FILES = ["index.html", "masuk.html", "reader.html", "admin.html"]
JAMAK_N = {"ru": 4, "ar": 6, "zh": 1, "ja": 1, "ko": 1}   # jumlah bentuk jamak maksimal per bahasa


def kid(teks: str) -> str:
    return hashlib.sha1(teks.encode("utf-8")).hexdigest()[:6]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _unjs(s: str) -> str:
    return s.encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8") if "\\" in s else s


def dari_js() -> list[str]:
    out = []
    for f in JS_FILES:
        src = (STATIC / f).read_text(encoding="utf-8")
        out += [_unjs(m) for m in re.findall(r'\bT\(\s*"((?:[^"\\]|\\.)*)"', src)]
    return out


def dari_html() -> list[str]:
    out = []
    for f in HTML_FILES:
        src = (STATIC / f).read_text(encoding="utf-8")
        # data-i18n (teks polos) dan data-i18n-html (isi HTML): ambil isi elemen sampai tag penutupnya
        for m in re.finditer(r"<([a-z0-9]+)\b([^<>]*?)\sdata-i18n(-html)?(?=[\s>])([^<>]*)>", src):
            tag, html_mode = m.group(1), bool(m.group(3))
            if "data-i18n=\"" in m.group(0) or "data-i18n-html=\"" in m.group(0):
                continue
            depth, i = 1, m.end()
            pola = re.compile(rf"<(/?){tag}\b[^>]*>")
            while depth:
                n = pola.search(src, i)
                depth += -1 if n.group(1) else 1
                i = n.end()
            isi = src[m.end():n.start()]
            if html_mode:
                if "&" in isi:
                    raise SystemExit(f"{f}: data-i18n-html tidak boleh memakai entitas HTML: {isi[:60]}")
                out.append(_norm(isi))
            else:
                if "<" in isi:
                    raise SystemExit(f"{f}: data-i18n hanya untuk teks polos (pakai data-i18n-html): {isi[:60]}")
                out.append(_norm(html.unescape(isi)))
        for m in re.finditer(r"<[a-z][^<>]*data-i18n-attr=\"([^\"]+)\"[^<>]*>", src):
            for a in m.group(1).split():
                v = re.search(rf'\s{a}="([^"]*)"', m.group(0))
                if v and v.group(1):
                    out.append(html.unescape(v.group(1)))
    return out


def dari_server() -> list[str]:
    """Pesan galat API (diterjemahkan di browser lewat I18n.tPesan) dan templat alasan rekomendasi."""
    out = []
    for f in (ROOT / "app").rglob("*.py"):
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r'HTTPException\(\s*\d+\s*,\s*(f?)"([^"]+)"', src):
            teks = m.group(2)
            if m.group(1):                      # f-string: "x: {nilai}" -> "x"; angka -> {n}
                if re.search(r":\s*\{[^}]+\}$", teks):
                    teks = re.sub(r":\s*\{[^}]+\}$", "", teks)
                else:
                    teks = re.sub(r"\{[^}]+\}", "{n}", teks)
            out.append(teks)
        out += re.findall(r'"k":\s*"([^"]+)"', src)
        out += re.findall(r'^DEFAULT_TITLE = "([^"]+)"', src, re.M)       # judul halaman beranda
    return out


def dari_data() -> list[str]:
    out = []
    for g, d, subs in GENRE_TREE:
        out += [g, d, *subs]
    out += SUASANA + PERINGATAN
    av = (STATIC / "avatar.js").read_text(encoding="utf-8")
    out += re.findall(r'\bnama: "([^"]+)"', av)
    out += re.findall(r'\["[a-z]+", "([^"]+)"\]', av)          # nama kelompok karakter
    return out


def kumpulkan() -> list[str]:
    seen, out = set(), []
    for k in dari_html() + dari_js() + dari_server() + dari_data():
        if k and k not in seen and re.search(r"[A-Za-z]", k):
            seen.add(k)
            out.append(k)
    return out


def tulis_kunci() -> list[str]:
    kunci = kumpulkan()
    I18N.mkdir(exist_ok=True)
    ids = {}
    for k in kunci:
        i = kid(k)
        if i in ids and ids[i] != k:
            raise SystemExit(f"bentrok id {i}: {k!r} / {ids[i]!r}")
        ids[i] = k
    (I18N / "kunci.txt").write_text("".join(f"{kid(k)}\t{k}\n" for k in kunci), encoding="utf-8")
    return kunci


_VAR = re.compile(r"\{(\w+)\}")
_TAG = re.compile(r"</?([a-z]+)\b")


def baca(kode: str) -> dict[str, str]:
    p = I18N / f"{kode}.txt"
    out = {}
    if not p.exists():
        return out
    for no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-f]{6})\s+(.+)$", line)
        if not m:
            raise SystemExit(f"{p.name}:{no}: baris harus berbentuk '<id> <terjemahan>'")
        if m.group(1) in out:
            raise SystemExit(f"{p.name}:{no}: id {m.group(1)} ganda")
        out[m.group(1)] = m.group(2).strip()
    return out


def periksa(kode: str, kunci: list[str], tr: dict[str, str]) -> list[str]:
    masalah = []
    by_id = {kid(k): k for k in kunci}
    for i in tr:
        if i not in by_id:
            masalah.append(f"{kode}: id {i} tidak dikenal (teks sumbernya berubah?)")
    for k in kunci:
        t = tr.get(kid(k))
        if t is None:
            masalah.append(f"{kode}: belum diterjemahkan [{kid(k)}] {k}")
            continue
        bentuk = [x.strip() for x in t.split("‖")]
        if len(bentuk) > JAMAK_N.get(kode, 2):
            masalah.append(f"{kode}: terlalu banyak bentuk jamak [{kid(k)}] {t}")
        for b in bentuk:
            if set(_VAR.findall(b)) - set(_VAR.findall(k)):
                masalah.append(f"{kode}: variabel asing [{kid(k)}] {b}")
            hilang = set(_VAR.findall(k)) - set(_VAR.findall(b)) - ({"n"} if len(bentuk) > 1 else set())
            if hilang:
                masalah.append(f"{kode}: variabel hilang {hilang} [{kid(k)}] {b}")
            if sorted(_TAG.findall(b)) != sorted(_TAG.findall(k)):
                masalah.append(f"{kode}: tag HTML berbeda [{kid(k)}] {b}")
    return masalah


def bangun(ketat: bool = True) -> int:
    kunci = tulis_kunci()
    LANG_OUT.mkdir(exist_ok=True)
    semua = []
    for kode in BAHASA:
        if kode == "id":
            continue
        tr = baca(kode)
        masalah = periksa(kode, kunci, tr)
        semua += masalah
        kamus = {}
        for k in kunci:
            t = tr.get(kid(k))
            if t is None:
                continue
            bentuk = [x.strip() for x in t.split("‖")]
            kamus[k] = bentuk if len(bentuk) > 1 else bentuk[0]
        js = ("/* Dibuat otomatis oleh scripts/bangun_bahasa.py dari i18n/%s.txt. Jangan diubah langsung. */\n"
              "I18n.kamus(%s);\n") % (kode, json.dumps(kamus, ensure_ascii=False, indent=0, sort_keys=True))
        (LANG_OUT / f"{kode}.js").write_text(js, encoding="utf-8")
        print(f"{kode}: {len(kamus)}/{len(kunci)} teks")
    for m in semua[:60]:
        print(" ", m)
    if len(semua) > 60:
        print(f"  … dan {len(semua) - 60} lainnya")
    return 1 if (semua and ketat) else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["kunci"]:
        k = tulis_kunci()
        print(f"{len(k)} teks sumber -> i18n/kunci.txt")
    else:
        sys.exit(bangun())
