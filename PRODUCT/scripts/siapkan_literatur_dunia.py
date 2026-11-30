"""Siapkan EPUB & sampul literatur dunia (domain publik) dari edisi Standard Ebooks.

    # 1. ambil sumbernya (GitHub) dan bangun EPUB "advanced" dengan alat resmi Standard Ebooks
    pip install standardebooks
    git clone --depth 1 https://github.com/standardebooks/<repo>.git SE/<repo>
    se build --output-dir=SE/out SE/<repo>          # cukup berkas *_advanced.epub
    # 2. salin ke Bookshelf
    python scripts/siapkan_literatur_dunia.py SE

Standard Ebooks (https://standardebooks.org) menerbitkan ulang karya domain publik dengan teks yang
sudah dikoreksi dan sampul dari lukisan domain publik; hasil kerja mereka sendiri dilepas dengan CC0.
Yang dimasukkan ke Bookshelf hanya karya yang pengarang, penerjemah, ilustrator, DAN pelukis sampulnya
wafat lebih dari 70 tahun lalu (lihat kolom "wafat" di DAFTAR).

Yang diubah dari EPUB aslinya:
- ilustrasi SVG hasil trace yang besar (>300 KB, mis. gambar John Tenniel di Alice) diganti PNG dari
  pindaian sumbernya (tinta hitam di atas latar transparan, sisi terpanjang 1000 px), supaya berkasnya
  kecil dan halaman cepat dibuka;
- sampul SVG dirender menjadi JPEG 600×900 untuk rak buku Bookshelf.
Teks, kolofon, dan halaman lisensi Standard Ebooks tetap utuh.
"""
from __future__ import annotations

import io
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TUJUAN = ROOT / "data" / "domain-publik"
SAMPUL = TUJUAN / "sampul"

# slug Bookshelf: (repo Standard Ebooks, pencipta & tahun wafat — semuanya harus < tahun ini − 70)
DAFTAR = {
    "alices-adventures-in-wonderland": ("lewis-carroll_alices-adventures-in-wonderland",
        {"Lewis Carroll": 1898, "John Tenniel (ilustrasi)": 1914, "Ivan Shishkin (lukisan sampul)": 1898}),
    "the-adventures-of-sherlock-holmes": ("arthur-conan-doyle_the-adventures-of-sherlock-holmes",
        {"Arthur Conan Doyle": 1930, "Thomas Eakins (lukisan sampul)": 1916}),
    "frankenstein": ("mary-shelley_frankenstein",
        {"Mary Shelley": 1851, "Giuseppe Arcimboldo (lukisan sampul)": 1593}),
    "dracula": ("bram-stoker_dracula",
        {"Bram Stoker": 1912, "Joseph Magnus Stäck (lukisan sampul)": 1868}),
    "pride-and-prejudice": ("jane-austen_pride-and-prejudice",
        {"Jane Austen": 1817, "Edmund Blair Leighton (lukisan sampul)": 1922}),
    "the-time-machine": ("h-g-wells_the-time-machine",
        {"H. G. Wells": 1946, "Paul Cézanne (lukisan sampul)": 1906}),
    "around-the-world-in-eighty-days": ("jules-verne_around-the-world-in-eighty-days_george-makepeace-towle",
        {"Jules Verne": 1905, "George Makepeace Towle (penerjemah)": 1893, "Isaac Levitan (lukisan sampul)": 1900}),
    "crime-and-punishment": ("fyodor-dostoevsky_crime-and-punishment_constance-garnett",
        {"Fyodor Dostoevsky": 1881, "Constance Garnett (penerjemah)": 1946, "Edvard Munch (lukisan sampul)": 1944}),
    "treasure-island": ("robert-louis-stevenson_treasure-island",
        {"Robert Louis Stevenson": 1894, "N. C. Wyeth (lukisan sampul)": 1945}),
    "the-strange-case-of-dr-jekyll-and-mr-hyde": ("robert-louis-stevenson_the-strange-case-of-dr-jekyll-and-mr-hyde",
        {"Robert Louis Stevenson": 1894, "Hans von Marées (lukisan sampul)": 1887}),
    "the-jungle-book": ("rudyard-kipling_the-jungle-book",
        {"Rudyard Kipling": 1936, "Cuthbert Edmund Swan (lukisan sampul)": 1931}),
    "anne-of-green-gables": ("l-m-montgomery_anne-of-green-gables",
        {"L. M. Montgomery": 1942, "Jacob Maris (lukisan sampul)": 1899}),
    "the-home-and-the-world": ("rabindranath-tagore_the-home-and-the-world_surendranath-tagore",
        {"Rabindranath Tagore": 1941, "Surendranath Tagore (penerjemah)": 1940,
         "Abanindranath Tagore (lukisan sampul)": 1951}),
    "household-tales": ("jacob-grimm_wilhelm-grimm_household-tales_margaret-hunt",
        {"Jacob Grimm": 1863, "Wilhelm Grimm": 1859, "Margaret Hunt (penerjemah)": 1912,
         "John Everett Millais (lukisan sampul)": 1896}),
    "peter-and-wendy": ("j-m-barrie_peter-and-wendy",
        {"J. M. Barrie": 1937, "Pieter Bruegel tua (lukisan sampul)": 1569}),
}

BATAS_SVG = 300_000      # ilustrasi SVG lebih besar dari ini diganti PNG
SISI_PNG = 1000


def cari_epub(se: Path, repo: str) -> Path:
    # nama berkas hasil `se build` mengikuti pengenal buku, bukan nama repo (mis. "jacob-grimm-wilhelm-grimm_…")
    kunci = re.sub(r"[^a-z]", "", repo.split("_", 1)[1])
    for f in sorted((se / "out").glob("*_advanced.epub")):
        if kunci in re.sub(r"[^a-z]", "", f.name):
            return f
    raise SystemExit(f"EPUB untuk {repo} belum dibangun (jalankan se build).")


def tinta_png(sumber: Path) -> bytes:
    """Pindaian hitam-putih → tinta hitam di atas latar transparan (cocok untuk tema gelap pembaca)."""
    im = Image.open(sumber)
    if im.mode in ("RGBA", "LA"):
        latar = Image.new("RGBA", im.size, "white")
        latar.alpha_composite(im.convert("RGBA"))
        im = latar
    im = im.convert("L")
    im.thumbnail((SISI_PNG, SISI_PNG), Image.LANCZOS)
    # latar kertas (terang) jadi transparan; tinta dibulatkan ke 4 tingkat supaya PNG-nya kecil
    alfa = im.point(lambda v: 0 if v > 215 else min(255, ((255 - v) // 64) * 64 + 63))
    hasil = Image.merge("LA", (Image.new("L", im.size, 0), alfa))
    buf = io.BytesIO()
    hasil.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def rapikan(epub: Path, repo_dir: Path) -> tuple[bytes, bytes]:
    """Kembalikan (epub baru, svg sampul)."""
    zin = zipfile.ZipFile(epub)
    ganti: dict[str, tuple[str, bytes]] = {}          # images/x.svg -> (images/x.png, data)
    for info in zin.infolist():
        m = re.fullmatch(r"epub/images/(illustration-[\w-]+)\.svg", info.filename)
        if m and info.file_size > BATAS_SVG:
            src = repo_dir / "images" / f"{m.group(1)}.png"
            if not src.exists():
                src = repo_dir / "images" / f"{m.group(1)}.jpg"
            if src.exists():
                ganti[f"images/{m.group(1)}.svg"] = (f"images/{m.group(1)}.png", tinta_png(src))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zout:
        for info in zin.infolist():
            nama = info.filename
            if nama.startswith("epub/") and nama[5:] in ganti:
                baru, data = ganti[nama[5:]]
                zout.writestr(zipfile.ZipInfo("epub/" + baru, info.date_time), data, zipfile.ZIP_STORED)
                continue
            data = zin.read(nama)
            if ganti and (nama.endswith(".xhtml") or nama.endswith(".opf")):
                teks = data.decode("utf-8")
                for lama, (baru, _) in ganti.items():
                    nm_lama, nm_baru = lama.split("/")[-1], baru.split("/")[-1]
                    teks = teks.replace(nm_lama, nm_baru)
                teks = re.sub(r'(href="images/illustration-[\w-]+\.png" id="illustration-[\w-]+\.png" media-type=")image/svg\+xml"',
                              r'\1image/png"', teks)
                data = teks.encode("utf-8")
            tipe = zipfile.ZIP_STORED if nama == "mimetype" else zipfile.ZIP_DEFLATED
            # ZipInfo baru: writestr() mengubah offset ZipInfo yang diberikan, jadi jangan pakai milik zin
            zout.writestr(zipfile.ZipInfo(nama, info.date_time), data, tipe)
    return buf.getvalue(), zin.read("epub/images/cover.svg")


def render_sampul(svgs: dict[str, bytes]) -> dict[str, bytes]:
    """SVG sampul (teksnya sudah berupa path) → JPEG 600×900, lewat Chromium (Playwright)."""
    from playwright.sync_api import sync_playwright
    hasil = {}
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 600, "height": 900})
        for slug, svg in svgs.items():
            f = Path(tmp) / f"{slug}.svg"
            f.write_bytes(svg)
            h = Path(tmp) / f"{slug}.html"
            h.write_text(f'<html><body style="margin:0"><img src="{f.name}" style="width:600px;height:900px;display:block"></body></html>')
            page.goto(h.as_uri())
            page.wait_for_function("document.images[0].complete && document.images[0].naturalWidth > 0")
            png = page.screenshot(type="png")
            im = Image.open(io.BytesIO(png)).convert("RGB")
            out = io.BytesIO()
            im.save(out, "JPEG", quality=86, optimize=True, progressive=True)
            hasil[slug] = out.getvalue()
        b.close()
    return hasil


def main(se: Path) -> None:
    import datetime
    batas = datetime.date.today().year - 70
    SAMPUL.mkdir(parents=True, exist_ok=True)
    svgs = {}
    for slug, (repo, pencipta) in DAFTAR.items():
        belum = {n: t for n, t in pencipta.items() if t >= batas}
        if belum:
            print(f"!! {slug} dilewati: belum domain publik ({belum})")
            continue
        data, svg = rapikan(cari_epub(se, repo), se / repo)
        (TUJUAN / f"{slug}.epub").write_bytes(data)
        svgs[slug] = svg
        print(f"ok {slug}: {len(data) / 1e6:.1f} MB")
    for slug, jpg in render_sampul(svgs).items():
        (SAMPUL / f"{slug}.jpg").write_bytes(jpg)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "SE").resolve())
