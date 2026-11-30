"""Bangun ulang EPUB domain publik di data/domain-publik/ dari hasil ekspor Wikisumber mentahnya.

    python scripts/siapkan_domain_publik.py

Mentah (data/domain-publik/mentah/, diekspor dengan https://ws-export.wmcloud.org, format EPUB 3):
- azab-dan-sengsara.wikisumber.epub
- student-hidjo.wikisumber.epub  (Wikisumber baru memuat bab I–IV)
- memutuskan-pertalian.wikisumber.epub      (Tulis Sutan Sati; kata pengantar cetakan 1978 dibuang)
- tjerita-si-umbut-muda.wikisumber.epub     (kaba Minangkabau, diindonesiakan Tulis Sutan Sati)
- si-djamin-dan-si-djohan.wikisumber.epub   (Merari Siregar; karangan tambahan J. Paimin dibuang)
- zonder-lentera.wikisumber.epub            (Kwee Tek Hoay)
- pembalesan-kedji.wikisumber.epub          (Hauw San Liang, nama samaran Tjoe Bou San)

Hanya karya yang penciptanya wafat lebih dari 70 tahun lalu yang dimasukkan. Bagian yang ditulis
orang lain (kata pengantar penerbit cetakan ulang, karangan tambahan) dibuang dengan `buang_bagian`.
"""
import html
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DP = ROOT / "data" / "domain-publik"
MENTAH = DP / "mentah"
PY = sys.executable

CATATAN_HIDJO = """Berkas ini baru memuat bab I–IV dari novel Student Hidjo (cerita bersambung di Sinar Hindia, 1918; terbit sebagai buku, 1919).

Alasannya: teks kami ambil dari Wikisumber bahasa Indonesia, yang sejauh ini baru menyalin bab I–IV (dari militanindonesia.org). Bab V dan seterusnya belum tersedia sebagai teks domain publik; edisi cetak yang beredar sekarang terbitan modern, jadi tidak kami salin. Bab berikutnya akan ditambahkan kalau teks lengkapnya sudah tersedia."""


# slug: (pengarang, terbit, anak judul, bagian yang dibuang: pola nama berkas bab, atau "DEPAN" untuk
#        mengosongkan halaman depan cetakan ulang modern)
BUKU_BARU = {
    "memutuskan-pertalian": ("Tulis Sutan Sati", "Balai Pustaka, 1932 · teks dari cetakan Depdikbud 1978",
                             "Kisah perceraian bapak dengan anak", [r"_Kata_Pengantar", "DEPAN"]),
    "tjerita-si-umbut-muda": ("Diindonesiakan oleh Tulis Sutan Sati", "Balai Pustaka · teks dari cetakan keempat, 1969",
                              "Kaba dari ranah Minangkabau", ["DEPAN"]),
    "si-djamin-dan-si-djohan": ("Merari Siregar", "Kho Tjeng Bie & Co., Batavia, 1918",
                                "Dikarangkan meniroe tjerita Belanda", [r"_Penghiboer_hati"]),
    "zonder-lentera": ("Kwee Tek Hoay", "Moestika-Panorama No. 5, Batavia, 1930", "Tjerita loetjoe", []),
    "pembalesan-kedji": ("Hauw San Liang (Tjoe Bou San)", "Batavia", None, []),
}


def kosongkan_depan(data: bytes) -> bytes:
    """Halaman depan cetakan ulang modern (sampul, kolofon penerbit, daftar isi bernomor halaman cetak)
    dibuang; yang tersisa hanya kotak lisensi domain publik."""
    from lxml import etree
    X = "{http://www.w3.org/1999/xhtml}"
    root = etree.fromstring(data)
    body = root.find(X + "body")
    for el in list(body.iter()):
        cls = el.get("class") or ""
        pindah_halaman = el.tag == X + "p" and el.find(f'{X}span[@class="pagebreak"]') is not None
        if ("prp-pages-output" in cls or pindah_halaman) and el.getparent() is not None:
            el.getparent().remove(el)
    return etree.tostring(root, xml_declaration=True, encoding="utf-8")


# catatan Bookshelf untuk buku yang ada bagiannya dibuang atau sumbernya perlu dijelaskan
CATATAN_BARU = {
    "memutuskan-pertalian": ("Catatan Bookshelf: tentang teks ini",
        """Teks Memutuskan Pertalian (Balai Pustaka, 1932) kami ambil dari Wikisumber bahasa Indonesia, yang menyalinnya dari cetakan ulang Departemen Pendidikan dan Kebudayaan tahun 1978. Ejaannya mengikuti cetakan ulang itu.

Halaman depan dan kata pengantar cetakan 1978 tidak kami sertakan, karena bukan bagian dari karya Tulis Sutan Sati. Isi ketujuh babnya utuh."""),
    "tjerita-si-umbut-muda": ("Catatan Bookshelf: tentang teks ini",
        """Si Umbut Muda adalah kaba, cerita rakyat Minangkabau yang semula dituturkan, lalu diindonesiakan oleh Tulis Sutan Sati (wafat 1942). Teksnya kami ambil dari Wikisumber bahasa Indonesia, yang menyalinnya dari cetakan keempat Balai Pustaka tahun 1969, sehingga ejaannya ejaan lama sebelum EYD.

Halaman depan cetakan 1969 tidak kami sertakan. Kesebelas bagian ceritanya utuh."""),
    "si-djamin-dan-si-djohan": ("Catatan Bookshelf: tentang teks ini",
        """Cetakan asli tahun 1918 juga memuat karangan pendek "Penghiboer Hati" oleh J. Paimin, pemenang lomba karangan tentang bahaya madat. Karangan itu tidak kami sertakan karena ditulis oleh orang lain yang tahun wafatnya tidak kami ketahui, jadi status hak ciptanya belum bisa dipastikan.

Cerita Si Djamin dan Si Djohan sendiri, dari Pendahoeloean sampai Penoetoep, utuh beserta gambar-gambar dari cetakan aslinya."""),
}


def buang_bagian(src: Path, dst: Path, pola: list[str], depan: bool = False):
    """Buang bab yang namanya cocok dengan salah satu pola: berkasnya, butir manifest/spine, dan
    entri daftar isinya (nav dan ncx). Dengan depan=True, halaman depan cetakan ulang ikut dikosongkan."""
    with zipfile.ZipFile(src) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    buang = {Path(i.filename).name for i, _ in items
             if i.filename.endswith(".xhtml") and any(re.search(p, i.filename) for p in pola)}
    out = []
    for info, data in items:
        name = Path(info.filename).name
        if name in buang:
            continue
        if depan and re.fullmatch(r"c0_.+\.xhtml", name):
            data = kosongkan_depan(data)
        if name.endswith((".opf", ".ncx", ".xhtml")) and buang:
            t = data.decode()
            for b in buang:
                ident = b.removesuffix(".xhtml")
                t = re.sub(rf'<item [^>]*href="{re.escape(b)}"[^>]*/>\s*', "", t)
                t = re.sub(rf'<itemref idref="{re.escape(ident)}"[^>]*/>', "", t)
                t = re.sub(rf'<li[^>]*>\s*<a href="{re.escape(b)}[^"]*">.*?</a>\s*</li>', "", t, flags=re.S)
                # baris daftar isi (tabel) yang menunjuk ke bagian yang dibuang ikut hilang
                t = re.sub(rf'<tr[^>]*>(?:(?!</tr>).)*?href="{re.escape(b)}[^"]*"(?:(?!</tr>).)*?</tr>', "", t, flags=re.S)
                t = re.sub(rf'<a [^>]*href="{re.escape(b)}[^"]*"[^>]*>(.*?)</a>', r"\1", t, flags=re.S)
                t = re.sub(rf'<navPoint[^>]*>(?:(?!</navPoint>).)*?<content src="{re.escape(b)}[^"]*"\s*/>\s*</navPoint>',
                           "", t, flags=re.S)
            data = t.encode()
        out.append((info, data))
    with zipfile.ZipFile(dst, "w") as z:
        for info, data in sorted(out, key=lambda x: x[0].filename != "mimetype"):
            z.writestr(info, data, compress_type=zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)


def run(*args):
    subprocess.run([PY, *map(str, args)], check=True)


def potong_hidjo(src: Path, dst: Path):
    """Buang judul bab V yang tanpa isi, beri penutup, dan isi daftar isi dengan keempat bab."""
    with zipfile.ZipFile(src) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
    out = []
    heads = []
    for info, data in items:
        if info.filename.endswith("c0_Student_Hidjo.xhtml"):
            c = data.decode()
            c = re.sub(r'<section data-mw-section-id="5">.*?</section>',
                       '<section><p style="text-align:center;margin-top:2em">* * *</p>'
                       '<p style="text-align:center;font-style:italic">Bab I–IV berakhir di sini. Bab V dan seterusnya '
                       'belum tersedia; lihat “Catatan Bookshelf” di awal buku.</p></section>', c, count=1, flags=re.S)
            heads = [(i, re.sub(r"^\s*([IVXLC]+)\.\s+", r"Bab \1: ", t))
                     for i, t in re.findall(r'<h2[^>]*id="([^"]+)"[^>]*>(?:<span[^>]*/>)?([^<]+)</h2>', c)]
            data = c.encode()
        out.append((info, data))
    final = []
    for info, data in out:
        if info.filename.endswith("nav.xhtml"):
            items_ = "".join(f'<li><a href="c0_Student_Hidjo.xhtml#{i}">{html.escape(t.strip())}</a></li>' for i, t in heads)
            data = data.decode().replace('<a href="c0_Student_Hidjo.xhtml">Student Hidjo</a>',
                                         f'<a href="c0_Student_Hidjo.xhtml">Student Hidjo (bab I–IV)</a><ol>{items_}</ol>', 1).encode()
        elif info.filename.endswith(".ncx"):
            pts = "".join(f'<navPoint id="bab{n}" playOrder="{2 + n}"><navLabel><text>{html.escape(t.strip())}</text></navLabel>'
                          f'<content src="c0_Student_Hidjo.xhtml#{i}"/></navPoint>' for n, (i, t) in enumerate(heads, 1))
            data = data.decode().replace('<content src="c0_Student_Hidjo.xhtml" />', '<content src="c0_Student_Hidjo.xhtml" />' + pts, 1).encode()
        final.append((info, data))
    with zipfile.ZipFile(dst, "w") as z:
        for info, data in sorted(final, key=lambda x: x[0].filename != "mimetype"):
            z.writestr(info, data, compress_type=zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)


def tambah_lisensi(sumber: Path, tujuan: Path, halaman: str = "catatan-bookshelf.xhtml"):
    """Salin kotak lisensi domain publik Wikisumber (beserta ikonnya) dari EPUB `sumber`
    ke bagian atas `halaman` di EPUB `tujuan`, sama seperti di Azab dan Sengsara."""
    from lxml import etree
    X = "{http://www.w3.org/1999/xhtml}"
    with zipfile.ZipFile(sumber) as z:
        c0 = next(n for n in z.namelist() if re.search(r"/c0_[^/]+\.xhtml$", n))
        root = etree.fromstring(z.read(c0))
        lic = root.xpath('//*[contains(concat(" ", @class, " "), " licenseContainer ")]')[0]
        lic.tail = None
        gambar = {}
        for img in lic.iter(X + "img"):
            old = img.get("src")
            new = "images/" + ("ikon-domain-publik.png" if "PD_icon" in old else "bendera-indonesia.png")
            gambar[new] = z.read(str(Path(c0).parent / old))
            img.set("src", new)
            for k in ("srcset", "resource"):
                img.attrib.pop(k, None)
        for a in lic.iter(X + "a"):              # tautan wiki relatif tidak berguna di dalam buku
            if not a.get("href", "").startswith("http"):
                a.attrib.pop("href", None)
        kotak = etree.tostring(lic, encoding="unicode")
    with zipfile.ZipFile(tujuan) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    out = []
    for info, data in items:
        name = Path(info.filename).name
        if name.endswith(".opf"):
            t = data.decode()
            for g in gambar:
                if g not in t:
                    t = t.replace("</manifest>", f'<item id="{Path(g).stem}" href="{g}" media-type="image/png"/>\n</manifest>', 1)
            data = t.encode()
        elif name == halaman:
            t = data.decode()
            if "licenseContainer" not in t:
                t = t.replace("</head>", '<link rel="stylesheet" type="text/css" href="bookshelf.css"/></head>', 1)
                t = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + kotak, t, count=1)
            data = t.encode()
        out.append((info, data))
    base = next(Path(i.filename).parent for i, _ in items if i.filename.endswith(".opf"))
    have = {i.filename for i, _ in items}
    with zipfile.ZipFile(tujuan, "w") as z:
        for info, data in sorted(out, key=lambda x: x[0].filename != "mimetype"):
            z.writestr(info, data, compress_type=zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)
        for g, data in gambar.items():
            if str(base / g) not in have:
                z.writestr(str(base / g), data)


def main():
    rapikan = ROOT / "scripts" / "rapikan_wikisumber.py"
    catatan = ROOT / "scripts" / "catatan_epub.py"
    run(rapikan, MENTAH / "azab-dan-sengsara.wikisumber.epub", DP / "azab-dan-sengsara.epub",
        "--pengarang", "Merari Siregar", "--terbit", "Balai Pustaka, 1920",
        "--anak-judul", "Kisah kehidupan seorang anak gadis")
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.epub", Path(tmp) / "b.epub"
        potong_hidjo(MENTAH / "student-hidjo.wikisumber.epub", a)
        run(rapikan, a, b, "--pengarang", "Mas Marco Kartodikromo",
            "--terbit", "Sinar Hindia, 1918 · Masman & Stroink, 1919")
        run(catatan, b, DP / "student-hidjo.epub", "Catatan Bookshelf: cerita ini belum lengkap", CATATAN_HIDJO)
    tambah_lisensi(DP / "azab-dan-sengsara.epub", DP / "student-hidjo.epub")
    print("ok:", DP / "azab-dan-sengsara.epub", DP / "student-hidjo.epub")
    for slug, (pengarang, terbit, anak, pola) in BUKU_BARU.items():
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.epub"
            buang_bagian(MENTAH / f"{slug}.wikisumber.epub", a, [p for p in pola if p != "DEPAN"], "DEPAN" in pola)
            b = Path(tmp) / "b.epub"
            args = [rapikan, a, b if slug in CATATAN_BARU else DP / f"{slug}.epub",
                    "--pengarang", pengarang, "--terbit", terbit]
            if anak:
                args += ["--anak-judul", anak]
            run(*args)
            if slug in CATATAN_BARU:
                run(catatan, b, DP / f"{slug}.epub", *CATATAN_BARU[slug])
        if slug == "tjerita-si-umbut-muda":      # cetakan 1969 tidak membawa kotak lisensi Wikisumber
            tambah_lisensi(DP / "azab-dan-sengsara.epub", DP / f"{slug}.epub")
        print("ok:", DP / f"{slug}.epub")


if __name__ == "__main__":
    main()
