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
    # --- tambahan Desember 2026: judul fiksi dari katalog publicdomainlibrary.org ---
    "anna-karenina": ("leo-tolstoy_anna-karenina_constance-garnett",
        {"Leo Tolstoy": 1910, "Constance Garnett (penerjemah)": 1946, "John Singer Sargent (lukisan sampul)": 1925}),
    "jane-eyre": ("charlotte-bronte_jane-eyre",
        {"Charlotte Brontë": 1855, "Vilhelm Hammershøi (lukisan sampul)": 1916}),
    "a-tale-of-two-cities": ("charles-dickens_a-tale-of-two-cities",
        {"Charles Dickens": 1870, "Félix-Joseph Barrias (lukisan sampul)": 1907}),
    "the-adventures-of-huckleberry-finn": ("mark-twain_the-adventures-of-huckleberry-finn",
        {"Mark Twain": 1910, "N. C. Wyeth (lukisan sampul)": 1945}),
    "the-count-of-monte-cristo": ("alexandre-dumas_the-count-of-monte-cristo_chapman-and-hall",
        {"Alexandre Dumas": 1870, "penerjemah anonim (terbit 1846)": 1846}),
    "the-call-of-the-wild": ("jack-london_the-call-of-the-wild",
        {"Jack London": 1916, "Alfred Wierusz-Kowalski (lukisan sampul)": 1915}),
    "moby-dick": ("herman-melville_moby-dick",
        {"Herman Melville": 1891, "Albert Pinkham Ryder (lukisan sampul)": 1917}),
    "les-miserables": ("victor-hugo_les-miserables_isabel-f-hapgood",
        {"Victor Hugo": 1885, "Isabel F. Hapgood (penerjemah)": 1928, "Ernest Meissonier (lukisan sampul)": 1891}),
    "the-great-gatsby": ("f-scott-fitzgerald_the-great-gatsby",
        {"F. Scott Fitzgerald": 1940}),
    "wuthering-heights": ("emily-bronte_wuthering-heights",
        {"Emily Brontë": 1848, "George Frederic Watts (lukisan sampul)": 1904}),
    "the-wonderful-wizard-of-oz": ("l-frank-baum_the-wonderful-wizard-of-oz",
        {"L. Frank Baum": 1919, "Joseph Anton Koch (lukisan sampul)": 1839}),
    "war-and-peace": ("leo-tolstoy_war-and-peace_louise-maude_aylmer-maude",
        {"Leo Tolstoy": 1910, "Louise Maude (penerjemah)": 1939, "Aylmer Maude (penerjemah)": 1938,
         "Ernest Meissonier (lukisan sampul)": 1891}),
    "twenty-years-after": ("alexandre-dumas_twenty-years-after_estes-and-lauriat",
        {"Alexandre Dumas": 1870, "penerjemah anonim (terbit 1893)": 1893, "Rembrandt (lukisan sampul)": 1669}),
    "the-war-of-the-worlds": ("h-g-wells_the-war-of-the-worlds",
        {"H. G. Wells": 1946, "pelukis anonim abad ke-17 (lukisan sampul)": 1700}),
    "the-turn-of-the-screw": ("henry-james_the-turn-of-the-screw",
        {"Henry James": 1916, "John Atkinson Grimshaw (lukisan sampul)": 1893}),
    "the-odyssey": ("homer_the-odyssey_william-cullen-bryant",
        {"Homeros": -700, "William Cullen Bryant (penerjemah)": 1878, "John William Waterhouse (lukisan sampul)": 1917}),
    "le-morte-darthur": ("thomas-malory_le-morte-darthur",
        {"Thomas Malory": 1471, "A. W. Pollard (penyunting)": 1944, "N. C. Wyeth (lukisan sampul)": 1945}),
}

# Lukisan sampul edisi Standard Ebooks untuk buku-buku ini karya pelukis yang wafat kurang dari 70 tahun lalu
# (Francis Cugat †1981, Mead Schaeffer †1980). Sampulnya diganti gambar buatan Tim Bookshelf
# (scripts/make_pd_covers.py) di rak DAN di dalam EPUB, dan keterangan pelukisnya dihapus dari kolofon & metadata.
SAMPUL_SENDIRI = {"the-great-gatsby", "the-count-of-monte-cristo"}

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


def svg_dari_jpeg(jpg: bytes) -> bytes:
    """Sampul pengganti dalam bentuk SVG (EPUB Standard Ebooks merujuk images/cover.svg)."""
    import base64
    data = base64.b64encode(jpg).decode()
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" viewBox="0 0 1400 2100">'
            f'<image width="1400" height="2100" xlink:href="data:image/jpeg;base64,{data}"/></svg>').encode()


def ganti_kredit_sampul(nama: str, teks: str) -> str:
    """Hapus kredit lukisan sampul lama dari kolofon dan metadata EPUB."""
    if nama.endswith("colophon.xhtml"):
        teks = re.sub(r"<p>\s*The cover page is adapted from.*?by<br/>\s*<a [^>]*>[^<]*</a>\.<br/>\s*",
                      "<p>The cover page of this copy was replaced by Bookshelf with its own illustration,<br/>\n"
                      "\t\t\tbecause the painting on the Standard Ebooks cover is not yet in the public domain everywhere.<br/>\n\t\t\t",
                      teks, count=1, flags=re.S)
        teks = teks.replace("The cover and title pages feature the", "The title page features the")
    if nama.endswith(".opf"):
        teks = re.sub(r'\s*<dc:contributor id="artist">[^<]*</dc:contributor>', "", teks)
        teks = re.sub(r'\s*<meta [^>]*refines="#artist"[^>]*>[^<]*</meta>', "", teks)
        teks = re.sub(r'\s*<link [^>]*refines="#artist"[^>]*/>', "", teks)
    return teks


def rapikan(epub: Path, repo_dir: Path, sampul_baru: bytes | None = None) -> tuple[bytes, bytes]:
    """Kembalikan (epub baru, svg sampul). `sampul_baru` (JPEG) menggantikan sampul edisi aslinya."""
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
            if sampul_baru is not None:
                if nama == "epub/images/cover.svg":
                    data = svg_dari_jpeg(sampul_baru)
                elif nama.endswith("colophon.xhtml") or nama.endswith(".opf"):
                    data = ganti_kredit_sampul(nama, data.decode("utf-8")).encode("utf-8")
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
    return buf.getvalue(), (svg_dari_jpeg(sampul_baru) if sampul_baru is not None else zin.read("epub/images/cover.svg"))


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


def main(se: Path, hanya: set[str] | None = None) -> None:
    import datetime
    batas = datetime.date.today().year - 70
    SAMPUL.mkdir(parents=True, exist_ok=True)
    svgs = {}
    for slug, (repo, pencipta) in DAFTAR.items():
        if hanya and slug not in hanya:
            continue
        belum = {n: t for n, t in pencipta.items() if t >= batas}
        if belum:
            print(f"!! {slug} dilewati: belum domain publik ({belum})")
            continue
        sendiri = SAMPUL / f"{slug}.jpg" if slug in SAMPUL_SENDIRI else None
        if sendiri and not sendiri.exists():
            raise SystemExit(f"Sampul {sendiri.name} belum dibuat (jalankan scripts/make_pd_covers.py).")
        data, svg = rapikan(cari_epub(se, repo), se / repo, sendiri.read_bytes() if sendiri else None)
        (TUJUAN / f"{slug}.epub").write_bytes(data)
        if not sendiri:                      # sampul buatan sendiri sudah berupa JPEG di rak
            svgs[slug] = svg
        print(f"ok {slug}: {len(data) / 1e6:.1f} MB")
    for slug, jpg in render_sampul(svgs).items():
        (SAMPUL / f"{slug}.jpg").write_bytes(jpg)


if __name__ == "__main__":
    # python scripts/siapkan_literatur_dunia.py SE [slug ...]   (tanpa slug: semua buku di DAFTAR)
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "SE").resolve(), set(sys.argv[2:]) or None)
