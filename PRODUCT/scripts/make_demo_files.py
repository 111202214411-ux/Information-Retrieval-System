"""Membuat berkas buku CONTOH untuk menguji pembaca (EPUB, PDF, CBZ).

Semua cerita dan gambar di sini dibuat khusus untuk Bookshelf, jadi aman
dipakai sebagai contoh. Ganti dengan karya domain publik (misalnya dari
Wikisource) memakai scripts/attach_file.py.

Pemakaian:  python scripts/make_demo_files.py
Hasil:      data/demo/*.epub, *.pdf, *.cbz

Sampul bergambar diambil dari data/demo/sampul/<nama-berkas>.jpg (600x900).
Kalau gambarnya tidak ada, sampul polos dibuat dari judul dan penulis.
"""
from __future__ import annotations

import io
import textwrap
import uuid
import zipfile
from html import escape
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "demo"
COVERS = OUT / "sampul"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def font(size: int, bold: bool = False, serif: bool = False):
    name = ("DejaVuSerif" if serif else "DejaVuSans") + ("-Bold" if bold else "") + ".ttf"
    try:
        return ImageFont.truetype(str(FONT_DIR / name), size)
    except OSError:
        return ImageFont.load_default(size)


# ---------------------------------------------------------------- cerita
SURAT = {
    "judul": "Surat dari Kota Hujan",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Amplop Biru", [
            "Setiap Kamis sore, Laras menunggu tukang pos di depan warung kopi milik ibunya. Kota mereka kecil dan basah; hujan turun hampir setiap hari, sehingga orang-orang menamainya Kota Hujan.",
            "Kamis itu tukang pos datang terlambat. Jas hujannya meneteskan air ke lantai papan ketika ia menyodorkan sebuah amplop biru. Tidak ada nama pengirim, hanya tulisan tangan rapi: untuk Laras, yang selalu menunggu.",
            "Laras membukanya di bawah lampu warung. Isinya satu halaman pendek. Seseorang bercerita tentang menara jam di alun-alun, yang jarumnya berhenti sejak banjir besar dua puluh tahun lalu.",
            "\"Kalau jam itu berjalan lagi,\" tulis si pengirim, \"aku akan pulang.\"",
        ]),
        ("Menara Jam", [
            "Keesokan paginya Laras pergi ke alun-alun. Menara jam berdiri miring sedikit, catnya mengelupas, dan pintunya dikunci rantai berkarat. Pak Darto, penjaga taman, menggeleng ketika Laras bertanya.",
            "\"Tidak ada yang naik ke sana sejak banjir,\" katanya. \"Kuncinya hilang bersama arsip kelurahan.\"",
            "Tetapi Laras melihat sesuatu yang tidak dilihat Pak Darto: di celah pintu terselip sobekan kertas biru, sama persis dengan amplop kemarin. Di baliknya tertulis satu kata, gudang.",
            "Gudang kelurahan ada di ujung jalan, di belakang sekolah lama. Laras berlari ke sana sambil memeluk payungnya.",
        ]),
        ("Jarum yang Bergerak", [
            "Di gudang yang lembap, di antara tumpukan map basah, Laras menemukan kotak kayu kecil. Di dalamnya ada kunci kuningan dan foto lama: seorang anak laki-laki berdiri di depan menara jam, tersenyum lebar.",
            "Laras mengenali senyum itu dari foto di dinding warung. Itu kakaknya, Bima, yang pergi merantau sebelum Laras cukup besar untuk mengingatnya.",
            "Sore itu, dengan bantuan Pak Darto dan dua tukang kayu, pintu menara akhirnya terbuka. Mesin jamnya hanya butuh dibersihkan dan diberi minyak. Ketika lonceng berdentang pertama kali, seluruh alun-alun menoleh.",
            "Kamis berikutnya tidak ada amplop biru. Yang datang justru seorang laki-laki dengan ransel basah, berdiri di depan warung, menatap menara jam yang kembali berjalan.",
        ]),
    ],
}

BUKIT = {
    "judul": "Catatan dari Bukit Kapur",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Jejak di Tanah Putih", [
            "Rombongan pramuka sampai di Bukit Kapur menjelang magrib. Dimas, yang paling muda, ditugasi mencatat semua yang mereka temukan di buku harian regu.",
            "Malam pertama, Dimas mendengar bunyi ketukan dari arah gua di lereng timur. Tiga ketukan, jeda, lalu tiga ketukan lagi. Ketika ia membangunkan Raka, bunyinya sudah berhenti.",
            "Pagi harinya mereka menemukan jejak kaki di tanah kapur yang putih. Jejak itu berjalan dari gua ke tenda mereka, lalu kembali lagi.",
        ]),
        ("Pesan dalam Ketukan", [
            "Kak Wulan, pembina mereka, mengajari regu itu sandi Morse sejak hari pertama. Dimas membuka buku catatannya dan mencocokkan pola ketukan semalam.",
            "Tiga pendek, tiga panjang, tiga pendek. Itu tanda minta tolong.",
            "Mereka menyusuri jejak ke gua dan menemukan Pak Karta, penjaga bukit, terjebak di balik batu yang runtuh. Ia memakai senter yang hampir habis untuk mengetuk dinding gua sepanjang malam.",
            "Malam itu Dimas menulis kalimat terakhir di buku harian regu: kadang yang terdengar menakutkan hanyalah seseorang yang menunggu ditemukan.",
        ]),
    ],
}

MENARA = {
    "judul": "Penjaga Menara Angin",
    "jilid": {
        1: [
            ("Di puncak bukit berdiri Menara Angin.", "Raka menjaganya sejak kakeknya pergi."),
            ("Setiap pagi Raka memutar baling-baling.", "Angin membawa kabar dari desa-desa jauh."),
            ("Hari ini anginnya diam.", "\"Aneh... baling-baling tidak bergerak.\""),
            ("Seekor burung jatuh di jendela.", "Di kakinya terikat gulungan kertas."),
            ("\"Angin dicuri oleh Raja Kabut.\"", "\"Pergilah ke Lembah Sunyi.\""),
            ("Raka mengemasi tasnya.", "Bersambung ke jilid 2..."),
        ],
        2: [
            ("Lembah Sunyi tertutup kabut tebal.", "Raka nyaris tidak melihat tangannya sendiri."),
            ("Burung kecil itu menunjukkan jalan.", "\"Ikuti bunyi lonceng angin!\""),
            ("Di tengah lembah ada istana kabut.", "Raja Kabut menyimpan angin dalam botol."),
            ("\"Angin bukan milik siapa pun!\"", "Raka membuka botol-botol itu satu per satu."),
            ("Angin berhembus kembali.", "Kabut tersapu, lembah menjadi terang."),
            ("Baling-baling menara berputar lagi.", "Tamat."),
        ],
    },
}

PAYUNG = {
    "judul": "Payung Kuning di Halte Sembilan",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Halte Sembilan", [
            "Angin pagi itu datang tiba-tiba. Payung kuning Nadia terlepas dari tangannya, berguling di trotoar, lalu berhenti di kaki seorang pemuda yang sedang menggambar di buku sketsa.",
            "Pemuda itu mengembalikannya sambil tersenyum. \"Warnanya bagus. Gampang dicari kalau hilang,\" katanya.",
            "Namanya Arga, mahasiswa arsitektur yang naik bus nomor sembilan setiap pukul tujuh, sama seperti Nadia. Dan seperti kebanyakan orang yang terlalu sibuk menggambar, ia selalu lupa membawa payung.",
            "Hari itu hujan turun sebelum bus datang. Nadia mengangkat payung kuningnya sedikit lebih tinggi supaya cukup untuk berdua.",
        ]),
        ("Gambar di Tiang Halte", [
            "Selama tiga minggu mereka berbagi payung, bangku halte, dan cerita. Nadia belajar biola di sekolah musik; Arga menggambar gedung-gedung tua yang mereka lewati.",
            "Lalu suatu Senin, Arga tidak datang. Begitu juga Selasa dan Rabu.",
            "Kamis pagi, Nadia melihat selembar kertas ditempel di tiang halte. Isinya gambar halte itu sendiri, lengkap dengan seorang gadis berpayung kuning. Di bawahnya tertulis: Jadwal kuliahku pindah ke siang. Sabtu, taman kota, jam empat?",
            "Nadia melepas kertas itu pelan-pelan dan menyimpannya di tas biolanya.",
        ]),
        ("Dua Payung", [
            "Sabtu sore langit mendung. Nadia datang ke taman kota sepuluh menit lebih awal, membawa payung kuning dan biolanya.",
            "Arga sudah menunggu di dekat air mancur. Untuk pertama kalinya ia membawa payung sendiri, dan warnanya kuning juga.",
            "\"Supaya gampang dicari kalau hilang,\" katanya, sedikit malu.",
            "Ketika gerimis turun, mereka tetap membuka satu payung saja. Ternyata kebiasaan lama memang susah hilang.",
        ]),
    ],
}

RUMAH = {
    "judul": "Rumah Nomor Tiga Belas",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Pukul Dua Malam", [
            "Keluarga Bayu pindah ke rumah nomor tiga belas di Jalan Kenanga pada awal musim hujan. Rumah itu tua tapi terawat, dan di ruang tengahnya ada sebuah piano hitam yang tutupnya terkunci.",
            "\"Kuncinya tidak ada di daftar serah terima,\" kata Ayah. \"Biarkan saja dulu.\"",
            "Malam ketiga, Bayu terbangun. Dari ruang tengah terdengar denting piano, pelan dan ragu-ragu, seperti seseorang yang mencoba mengingat sebuah lagu.",
            "Ia menyalakan lampu. Ruang tengah kosong, dan tutup piano masih terkunci.",
        ]),
        ("Murid Terakhir", [
            "Esok paginya Bayu dan adiknya, Sari, bertanya kepada Bu Ratna, tetangga sebelah yang sudah tinggal di Jalan Kenanga sejak muda.",
            "Bu Ratna terdiam sebentar. \"Dulu itu rumah Pak Hendra, guru piano. Beliau meninggal seminggu sebelum resital murid terakhirnya. Lagunya belum selesai beliau tulis.\"",
            "Sore itu, saat membersihkan gudang, Sari menemukan kotak kaleng berlabel tulisan tangan: untuk murid terakhir. Di dalamnya ada sebuah kunci kecil dan beberapa lembar partitur.",
            "Partitur itu berhenti di tengah halaman, tepat di bagian yang setiap malam terdengar dari ruang tengah.",
        ]),
        ("Lagu yang Selesai", [
            "Sari sudah tiga tahun belajar piano. Ia membuka tutup piano dengan kunci kecil itu dan memainkan partitur Pak Hendra pelan-pelan.",
            "Ketika sampai di bagian yang terputus, ia tidak berhenti. Ia meneruskannya dengan nada-nada yang menurutnya paling cocok, lalu menutup lagu itu dengan akor yang tenang.",
            "Malam itu, untuk pertama kalinya sejak mereka pindah, rumah nomor tiga belas sunyi sampai pagi.",
            "Ketika Bayu turun untuk sarapan, tutup piano terbuka. Di atas tuts putih ada setangkai melati kering, dan di sampingnya selembar kertas kecil bertuliskan: terima kasih.",
        ]),
    ],
}

SINYAL = {
    "judul": "Sinyal dari Orbit Tujuh",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Satelit yang Sudah Mati", [
            "Tahun 2089. Laila bertugas malam di stasiun bumi Biak, memantau ratusan satelit yang melintas di atas Samudra Pasifik.",
            "Pukul 02.14, layar di depannya berkedip. Sebuah sinyal masuk dengan kode pengenal Orbit Tujuh, satelit cuaca yang dinyatakan mati empat puluh tahun lalu.",
            "Sinyal itu pendek dan berulang setiap sembilan puluh detik. Isinya bukan data cuaca, melainkan pola: tiga denyut pendek, satu panjang, lalu sunyi.",
            "Laila mencatat semuanya, lalu membangunkan kepala stasiun.",
        ]),
        ("Bukan dari Langit", [
            "Kepala stasiun, Pak Yohanes, mula-mula tidak percaya. Tetapi ketika mereka mengukur arah sinyal dengan dua antena, hasilnya mengejutkan: sinyal itu tidak datang dari orbit.",
            "Sumbernya ada di permukaan bumi, di sebuah pulau karang kecil delapan ratus kilometer di utara Biak. Pulau itu tidak bernama di peta mana pun.",
            "Seseorang, atau sesuatu, sedang memancar memakai frekuensi lama Orbit Tujuh.",
            "Laila membuka arsip proyek satelit itu. Di daftar teknisinya ada satu nama yang membuatnya berhenti membaca: Marta Rumbiak, neneknya.",
        ]),
        ("Stasiun Nenek", [
            "Tiga hari kemudian kapal penelitian merapat di pulau itu. Di balik semak, mereka menemukan sebuah stasiun cuaca kecil yang setengah terkubur pasir.",
            "Badai bulan lalu telah mengikis pasir yang menutupi panel suryanya. Begitu terkena matahari, stasiun itu menyala lagi dan mulai memanggil satelit pasangannya, persis seperti yang diprogram nenek Laila puluhan tahun lalu.",
            "Di dalamnya tersimpan catatan suhu laut, angin, dan tekanan udara selama bertahun-tahun sebelum stasiun itu tertimbun, data yang selama ini hilang dari arsip mana pun.",
            "Laila menempelkan telapak tangannya di kotak logam itu. Pola tiga pendek dan satu panjang ternyata huruf V dalam sandi Morse, huruf pertama nama proyek neneknya: Vigil.",
        ]),
    ],
}

KURIR = {
    "judul": "Kurir Sepeda dari Kotagede",
    "pengarang": "Tim Bookshelf",
    "bab": [
        ("Surat di Setang Sepeda", [
            "Yogyakarta, awal 1949. Kota sedang diduduki, dan setiap pagi Tono, empat belas tahun, mengayuh sepeda tuanya berkeliling menjual koran.",
            "Suatu pagi Pak Darmo, guru sekolahnya dulu, memanggilnya ke belakang rumah. Ia menyerahkan segulung kertas tipis. \"Daftar obat untuk dapur umum di Kotagede. Jangan sampai basah, jangan sampai hilang.\"",
            "Tono membuka tutup karet di ujung setang sepedanya, menggulung kertas itu sekecil mungkin, lalu menyelipkannya ke dalam pipa setang.",
        ]),
        ("Pemeriksaan di Jembatan", [
            "Di jembatan menuju selatan, patroli menghentikan setiap orang yang lewat. Tono mengantre di belakang seorang ibu yang membawa bakul sayur.",
            "Seorang penjaga membolak-balik tumpukan korannya, memeriksa tas kainnya, lalu menepuk sadel sepedanya.",
            "Tono berusaha tetap bernapas biasa. Ia menawarkan koran pagi kepada penjaga itu, seperti yang biasa ia lakukan kepada pembeli mana pun.",
            "Penjaga itu menggeleng dan melambaikan tangan. Tono kembali mengayuh, pelan dulu, baru lebih cepat setelah tikungan.",
        ]),
        ("Dapur Umum", [
            "Dapur umum di Kotagede tersembunyi di balik rumah joglo tua. Bu Sum, yang mengurus para relawan, membuka gulungan kertas itu dan membacanya dengan teliti.",
            "\"Kamu tahu isinya?\" tanyanya. Tono menggeleng. Ia hanya tahu bahwa kertas itu penting bagi orang-orang yang sakit.",
            "Sore itu ia pulang dengan perut kenyang dan tas koran yang kosong, karena Bu Sum membeli semua korannya.",
            "Bertahun-tahun kemudian, setang sepeda itu masih tergantung di dinding rumah Tono. Setiap kali cucunya bertanya, ia membuka tutup karetnya dan bercerita tentang pagi di jembatan itu.",
        ]),
    ],
}

# Komik komedi, dibaca kiri ke kanan. (teks atas, teks bawah) per halaman.
ROBO = {
    "judul": "Robo Warung",
    "halaman": [
        ("Pak Darmin membeli robot bekas untuk menjaga warungnya.", "Namanya Robo. Tugasnya melayani pembeli."),
        ("\"Kopi satu, gulanya sedikit, ya.\"", "Robo menuang gula... tepat satu butir."),
        ("\"Pahit sekali!\"", "\"Mi goreng, pedasnya sedang.\" Robo: \"Menghitung... cabai 7,5 buah.\""),
        ("\"Tolong dibungkus, ya.\"", "Robo membungkus... pembelinya."),
        ("Pak Darmin memberi Robo buku: Arti Kata Sehari-hari.", "Robo membacanya semalaman."),
        ("Besoknya: \"Kopi, gulanya sedikit?\"", "\"Satu sendok, siap!\" Warung pun ramai. Tamat."),
    ],
}

# Komik aksi format gulir (webtoon): panel bertumpuk ke bawah.
LAYANG = {
    "judul": "Pendekar Layang-Layang",
    "panel": [
        "Musim kemarau. Semua anak di Desa Watu menerbangkan layang-layang.",
        "Tiba-tiba benang Seto putus!",
        "Layang-layangnya tersangkut di puncak Tebing Gagak.",
        "Seto memanjat. Tangannya gemetar, tapi ia terus naik.",
        "Di puncak, seorang kakek menangkap layang-layang itu dengan satu tangan.",
        "\"Kau memanjat tanpa menyerah. Mau belajar silat angin?\"",
        "Setiap sore Seto berlatih: kuda-kuda, napas, keseimbangan.",
        "Hari lomba tiba. Angin kencang memutus banyak benang.",
        "Seto berdiri kokoh. Layang-layangnya terbang paling tinggi. Tamat.",
    ],
}


# ---------------------------------------------------------------- sampul
def make_cover(title: str, author: str, bg: tuple, fg: tuple, kind: str = "Novel") -> bytes:
    w, h = 600, 900
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    for x in range(0, 28):  # bayangan punggung
        shade = tuple(max(0, c - (28 - x) * 2) for c in bg)
        d.line([(x, 0), (x, h)], fill=shade)
    d.line([(70, 110), (w - 60, 110)], fill=fg, width=3)
    # pecah judul per kata sesuai lebar sampul; perkecil huruf bila perlu
    for size in (64, 56, 48, 42):
        f = font(size, True, True)
        lines, cur = [], ""
        for word in title.split():
            trial = f"{cur} {word}".strip()
            if d.textlength(trial, font=f) <= w - 130 or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
        if all(d.textlength(l, font=f) <= w - 130 for l in lines) and len(lines) <= 4:
            break
    y = 330 - len(lines) * size * 0.6
    for line in lines:
        d.text((70, y), line, font=f, fill=fg)
        y += size * 1.22
    d.text((70, h - 120), author.upper(), font=font(26), fill=fg)
    d.text((70, h - 80), kind.upper(), font=font(20, True), fill=fg)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


# ---------------------------------------------------------------- EPUB
def make_epub(story: dict, path: Path, cover: bytes) -> None:
    uid = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, story['judul'])}"
    chapters = []
    for i, (title, paras) in enumerate(story["bab"], 1):
        body = "\n".join(f"<p>{escape(p)}</p>" for p in paras)
        chapters.append((f"bab{i}.xhtml", title, f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="id" xml:lang="id">
<head><title>{escape(title)}</title><link rel="stylesheet" href="style.css" type="text/css"/></head>
<body><section epub:type="chapter"><p class="bab">Bab {i}</p><h1>{escape(title)}</h1>
{body}
</section></body></html>"""))
    nav_items = "\n".join(f'<li><a href="{f}">Bab {i}: {escape(t)}</a></li>' for i, (f, t, _) in enumerate(chapters, 1))
    nav = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="id" xml:lang="id">
<head><title>Daftar isi</title></head>
<body><nav epub:type="toc" id="toc"><h1>Daftar isi</h1><ol>
{nav_items}
</ol></nav></body></html>"""
    manifest = "\n".join(f'<item id="c{i}" href="{f}" media-type="application/xhtml+xml"/>' for i, (f, _, _) in enumerate(chapters, 1))
    spine = "\n".join(f'<itemref idref="c{i}"/>' for i in range(1, len(chapters) + 1))
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">{uid}</dc:identifier>
<dc:title>{escape(story['judul'])}</dc:title>
<dc:creator>{escape(story['pengarang'])}</dc:creator>
<dc:language>id</dc:language>
<meta property="dcterms:modified">2026-11-26T00:00:00Z</meta>
<meta name="cover" content="cover-image"/>
</metadata>
<manifest>
<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
<item id="css" href="style.css" media-type="text/css"/>
<item id="cover-image" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>
{manifest}
</manifest>
<spine>
{spine}
</spine>
</package>"""
    css = "body{line-height:1.7} h1{font-size:1.6em;margin:.2em 0 1em} p.bab{text-transform:uppercase;letter-spacing:.12em;font-size:.8em;margin:0} p{margin:0 0 1em;text-align:justify}"
    container = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", css, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/cover.jpg", cover, compress_type=zipfile.ZIP_STORED)
        for f, _, xhtml in chapters:
            z.writestr(f"OEBPS/{f}", xhtml, compress_type=zipfile.ZIP_DEFLATED)


# ---------------------------------------------------------------- PDF
def make_pdf(story: dict, path: Path, cover: bytes) -> None:
    from reportlab.lib.pagesizes import A5
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer
    from reportlab.lib.styles import ParagraphStyle

    pdfmetrics.registerFont(TTFont("Serif", str(FONT_DIR / "DejaVuSerif.ttf")))
    pdfmetrics.registerFont(TTFont("Serif-Bold", str(FONT_DIR / "DejaVuSerif-Bold.ttf")))
    body = ParagraphStyle("body", fontName="Serif", fontSize=11, leading=17, spaceAfter=8, alignment=4)
    h1 = ParagraphStyle("h1", fontName="Serif-Bold", fontSize=18, leading=22, spaceAfter=14)
    small = ParagraphStyle("small", fontName="Serif", fontSize=8, leading=10, textColor="#666666")

    def cover_page(canvas, doc):
        canvas.drawImage(ImageReader(io.BytesIO(cover)), 0, 0, *A5)

    flow = [PageBreak()]
    for i, (title, paras) in enumerate(story["bab"], 1):
        flow += [Paragraph(f"BAB {i}", small), Paragraph(escape(title), h1)]
        flow += [Paragraph(escape(p), body) for p in paras]
        flow.append(PageBreak())
    class Doc(SimpleDocTemplate):
        # setiap judul bab menjadi bookmark PDF, supaya daftar isi pembaca terisi
        def afterFlowable(self, fl):
            if isinstance(fl, Paragraph) and fl.style.name == "h1":
                key = f"bab{self.page}"
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(fl.getPlainText(), key, level=0)

    doc = Doc(str(path), pagesize=A5, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm, title=story["judul"], author=story["pengarang"])
    doc.build(flow[:-1], onFirstPage=cover_page)


# ---------------------------------------------------------------- CBZ (manga, kanan ke kiri)
def bubble(d: ImageDraw.ImageDraw, box, text: str, size: int = 26):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=28, fill="white", outline="black", width=4)
    f = font(size, True)
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) <= (x1 - x0) - 40 or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    ty = y0 + ((y1 - y0) - len(lines) * (size + 6)) / 2
    for line in lines:
        tw = d.textlength(line, font=font(size, True))
        d.text((x0 + (x1 - x0 - tw) / 2, ty), line, font=font(size, True), fill="black")
        ty += size + 6


def scene(d: ImageDraw.ImageDraw, box, kind: int, vol: int):
    """Gambar latar sederhana di dalam panel: menara, bukit, burung, kabut."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    sky = ["#cfe3ec", "#f3e3c2", "#d9d4e8"][(kind + vol) % 3] if vol == 1 else "#d7dbe0"
    d.rectangle(box, fill=sky)
    d.polygon([(x0, y1), (x0 + w * .35, y0 + h * .55), (x0 + w * .7, y1)], fill="#8fb28a")
    d.polygon([(x0 + w * .4, y1), (x0 + w * .75, y0 + h * .6), (x1, y0 + h * .8), (x1, y1)], fill="#6f9a6c")
    if kind % 2 == 0:  # menara
        tx = x0 + w * .62
        d.rectangle([tx, y0 + h * .3, tx + w * .12, y1 - h * .15], fill="#7a5a3a")
        d.polygon([(tx - w * .03, y0 + h * .3), (tx + w * .06, y0 + h * .16), (tx + w * .15, y0 + h * .3)], fill="#7a2e2e")
        cx, cy = tx + w * .06, y0 + h * .24
        for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
            d.line([(cx, cy), (cx + dx * w * .09, cy + dy * w * .09)], fill="#3f444d", width=6)
    else:  # burung / angin
        for k in range(3):
            bx, by = x0 + w * (.2 + .2 * k), y0 + h * (.25 + .07 * k)
            d.arc([bx, by, bx + 40, by + 24], 200, 340, fill="#3f444d", width=4)
            d.arc([bx + 36, by, bx + 76, by + 24], 200, 340, fill="#3f444d", width=4)
    if vol == 2:  # kabut
        for k in range(4):
            d.ellipse([x0 + w * (k * .25 - .1), y0 + h * .55, x0 + w * (k * .25 + .3), y0 + h * .8], fill="#eef0f2")


# ---------------------------------------------------------------- halaman komik dua arah
# Setiap komik contoh dibuat dalam DUA tata letak, disimpan di folder ltr/ dan rtl/ di dalam CBZ.
# Untuk kanan→kiri hanya POSISI panel yang dicerminkan (panel 1 pindah ke kanan); ilustrasi di
# dalam tiap panel dan balon teksnya tetap sama persis, hanya ikut berpindah bersama panelnya.
PAGE_W, PAGE_H = 900, 1350
PANELS_LTR = [(40, 40, 450, 640), (470, 40, 860, 640), (40, 670, 860, 1270)]  # urutan baca 1, 2, 3


def _mirror_box(box, w):
    x0, y0, x1, y1 = box
    return (w - x1, y0, w - x0, y1)


def comic_page(draw_scene, bubbles, n: int, rtl: bool) -> bytes:
    """draw_scene(d, box, k) menggambar panel ke-k.

    bubbles = [(k, kotak_ltr, teks), ...]: balon teks milik panel ke-k, dengan posisi untuk tata
    letak kiri→kanan. Pada kanan→kiri balon digeser sejauh panelnya berpindah, tidak dicerminkan.
    """
    boxes = [_mirror_box(b, PAGE_W) if rtl else b for b in PANELS_LTR]
    art = Image.new("RGB", (PAGE_W, PAGE_H), "white")
    d = ImageDraw.Draw(art)
    for k, box in enumerate(boxes):
        layer = Image.new("RGB", (PAGE_W, PAGE_H), "white")   # gambar dipotong tepat di batas panel
        draw_scene(ImageDraw.Draw(layer), box, k)
        art.paste(layer.crop(box), box[:2])
        d.rectangle(box, outline="black", width=6)
    for k, (bx0, by0, bx1, by1), text in bubbles:
        dx = boxes[k][0] - PANELS_LTR[k][0]
        bubble(d, (bx0 + dx, by0, bx1 + dx, by1), text)
    page_number(d, PAGE_W, PAGE_H, n)
    buf = io.BytesIO()
    art.save(buf, "JPEG", quality=82)
    return buf.getvalue()


def write_cbz(path: Path, cover: bytes, layouts: dict) -> None:
    """layouts = {"ltr": [halaman...], "rtl": [halaman...]}; sampul ikut di tiap folder."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for arah, pages in layouts.items():
            z.writestr(f"{arah}/000_sampul.jpg", cover)
            for n, data in enumerate(pages, 1):
                z.writestr(f"{arah}/{n:03d}.jpg", data)


def make_cbz(vol: int, path: Path, cover: bytes) -> None:
    """Penjaga Menara Angin (aslinya manga, kanan→kiri)."""
    pages = MENARA["jilid"][vol]
    layouts = {}
    for arah in ("ltr", "rtl"):
        layouts[arah] = [
            comic_page(lambda d, box, k, n=n: scene(d, box, n + k, vol),
                       [(0, (70, 70, 420, 260), t1), (2, (90, 720, 520, 900), t2)], n, arah == "rtl")
            for n, (t1, t2) in enumerate(pages, 1)
        ]
    write_cbz(path, cover, layouts)


# ---------------------------------------------------------------- tokoh & latar komik
def person(d, cx, base, s, shirt="#2f5d50", skin="#e0b48a", hair="#2b2620"):
    d.ellipse([cx - 18 * s, base - 110 * s, cx + 18 * s, base - 74 * s], fill=skin, outline="black", width=3)
    d.chord([cx - 19 * s, base - 112 * s, cx + 19 * s, base - 84 * s], 180, 360, fill=hair)
    d.rounded_rectangle([cx - 24 * s, base - 72 * s, cx + 24 * s, base - 20 * s], radius=10 * s, fill=shirt, outline="black", width=3)
    d.rectangle([cx - 16 * s, base - 22 * s, cx - 4 * s, base], fill="#3f444d")
    d.rectangle([cx + 4 * s, base - 22 * s, cx + 16 * s, base], fill="#3f444d")


def robot(d, cx, base, s, mood=0):
    d.line([(cx, base - 150 * s), (cx, base - 130 * s)], fill="black", width=4)
    d.ellipse([cx - 8 * s, base - 160 * s, cx + 8 * s, base - 144 * s], fill="#d94f3d", outline="black", width=2)
    d.rounded_rectangle([cx - 40 * s, base - 130 * s, cx + 40 * s, base - 80 * s], radius=10 * s, fill="#9fb3c2", outline="black", width=4)
    for ex in (-18, 18):
        d.ellipse([cx + (ex - 8) * s, base - 115 * s, cx + (ex + 8) * s, base - 99 * s], fill="#ffe27a", outline="black", width=2)
    if mood:  # senyum
        d.arc([cx - 14 * s, base - 104 * s, cx + 14 * s, base - 86 * s], 20, 160, fill="black", width=3)
    else:
        d.line([(cx - 12 * s, base - 92 * s), (cx + 12 * s, base - 92 * s)], fill="black", width=3)
    d.rounded_rectangle([cx - 46 * s, base - 76 * s, cx + 46 * s, base], radius=8 * s, fill="#7f97a8", outline="black", width=4)
    d.ellipse([cx - 10 * s, base - 50 * s, cx + 10 * s, base - 30 * s], fill="#d94f3d", outline="black", width=2)


def kite(d, cx, cy, s, color="#d94f3d"):
    d.polygon([(cx, cy - 40 * s), (cx + 30 * s, cy), (cx, cy + 46 * s), (cx - 30 * s, cy)], fill=color, outline="black")
    d.line([(cx, cy - 40 * s), (cx, cy + 46 * s)], fill="black", width=2)
    d.line([(cx - 30 * s, cy), (cx + 30 * s, cy)], fill="black", width=2)
    for k in range(4):
        d.line([(cx + 6 * k * s, cy + (46 + 14 * k) * s), (cx + 6 * (k + 1) * s, cy + (60 + 14 * k) * s)], fill="#2b2620", width=3)


def scene_warung(d, box, n, k):
    """Warung Pak Darmin: dinding, tenda bergaris, meja, Robo, dan pembeli."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    d.rectangle(box, fill=["#f3e3c2", "#e8efe3", "#f6dccf"][(n + k) % 3])
    stripe = w / 8
    for i in range(8):
        d.rectangle([x0 + i * stripe, y0, x0 + (i + 1) * stripe, y0 + h * .12], fill="#d94f3d" if i % 2 == 0 else "#fbf8f1")
    base = y1 - h * .22
    robot(d, x0 + w * .68, base, min(w, h) / 420, mood=(n >= 6))
    d.rectangle([x0, base, x1, y1], fill="#84573a")
    d.rectangle([x0, base, x1, base + 10], fill="#5e3c27")
    if k != 1:  # cangkir kopi di meja
        cx = x0 + w * .45
        d.rounded_rectangle([cx - 16, base - 34, cx + 16, base], radius=5, fill="white", outline="black", width=3)
    if k != 1 or n == 1:  # pembeli berdiri di depan meja
        person(d, x0 + w * .22, y1 - 8, min(w, h) / 250, shirt=["#2f4f6f", "#a0522d", "#3e6b48"][(n + k) % 3])
    if n == 6 and k == 2:  # halaman terakhir: warung ramai
        person(d, x0 + w * .08, y1 - 4, min(w, h) / 270, shirt="#5b3f6b")
        person(d, x0 + w * .36, y1 - 2, min(w, h) / 280, shirt="#c99a3b")


def scene_pesisir(d, box, i):
    """Desa pesisir: langit, laut, Tebing Gagak, layang-layang, Seto, kakek.

    Balon teks ada di kiri atas, jadi layang-layang digambar di kanan.
    """
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    X = lambda f: x0 + w * f  # noqa: E731
    Y = lambda f: y0 + h * f  # noqa: E731
    s = h / 520
    d.rectangle(box, fill=["#cfe3ec", "#f3e3c2", "#d9d4e8"][(i // 3) % 3])
    d.rectangle([x0, Y(.62), x1, y1], fill="#6ea3b5")
    d.polygon([(X(.55), y1), (X(.68), Y(.4)), (X(.9), Y(.36)), (x1, Y(.46)), (x1, y1)], fill="#8a7a63")
    d.rectangle([x0, Y(.82), X(.6), y1], fill="#e9d9b4")
    seto = dict(shirt="#d94f3d")
    kakek = dict(shirt="#f2eadf", hair="#d9d9d9")
    beach = y1 - 8
    if i == 0:
        kite(d, X(.72), Y(.18), s)
        person(d, X(.28), beach, s * 1.4, **seto)
    elif i == 1:  # benang putus, layang-layang terbawa angin
        kite(d, X(.88), Y(.12), s * .7)
        person(d, X(.28), beach, s * 1.4, **seto)
    elif i == 2:  # tersangkut di puncak tebing
        kite(d, X(.82), Y(.27), s * .8)
    elif i == 3:  # memanjat
        person(d, X(.68), Y(.72), s * 1.1, **seto)
    elif i == 4:  # kakek di puncak menangkap layang-layang
        person(d, X(.82), Y(.37), s * 1.1, **kakek)
        kite(d, X(.67), Y(.2), s * .8)
    elif i == 5:
        person(d, X(.82), Y(.37), s * 1.1, **kakek)
        person(d, X(.68), Y(.6), s * 1.0, **seto)
    elif i == 6:  # berlatih
        person(d, X(.22), beach, s * 1.4, **seto)
        person(d, X(.42), beach, s * 1.4, **kakek)
    elif i == 7:  # lomba, banyak layang-layang
        kite(d, X(.7), Y(.2), s * .9)
        kite(d, X(.88), Y(.3), s * .8, "#2f4f6f")
        person(d, X(.28), beach, s * 1.4, **seto)
    else:  # layang-layang Seto paling tinggi
        kite(d, X(.72), Y(.1), s * .9)
        kite(d, X(.9), Y(.34), s * .6, "#2f4f6f")
        person(d, X(.28), beach, s * 1.4, **seto)


def page_number(d, w, h, n):
    t = f"— {n} —"
    d.text((w / 2 - d.textlength(t, font=font(28)) / 2, h - 60), t, font=font(28), fill="black")


def make_cbz_ltr(story: dict, path: Path, cover: bytes) -> None:
    """Robo Warung (aslinya kiri→kanan)."""
    layouts = {}
    for arah in ("ltr", "rtl"):
        layouts[arah] = [
            comic_page(lambda d, box, k, n=n: scene_warung(d, box, n, k),
                       [(0, (60, 100, 430, 280), t1), (2, (90, 720, 560, 900), t2)], n, arah == "rtl")
            for n, (t1, t2) in enumerate(story["halaman"], 1)
        ]
    write_cbz(path, cover, layouts)


def make_webtoon(story: dict, path: Path, cover: bytes, per_page: int = 3) -> None:
    """Komik gulir: gambar tinggi berisi panel yang bertumpuk ke bawah.

    Panelnya satu kolom, jadi tidak ada posisi yang perlu dibalik: ltr/ dan rtl/ berisi halaman yang sama.
    """
    panels = story["panel"]
    pages = []
    for n in range(0, len(panels), per_page):
        w, ph, gap = 800, 620, 120
        group = panels[n:n + per_page]
        im = Image.new("RGB", (w, gap + len(group) * (ph + gap)), "white")
        d = ImageDraw.Draw(im)
        for k, text in enumerate(group):
            y = gap + k * (ph + gap)
            box = (40, y, w - 40, y + ph)
            scene_pesisir(d, box, n + k)
            d.rectangle(box, outline="black", width=6)
            bubble(d, (70, y + 30, 470, y + 200), text, size=25)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82)
        pages.append(buf.getvalue())
    write_cbz(path, cover, {"ltr": pages, "rtl": pages})


def cover_for(slug: str, title: str, bg: tuple, fg: tuple, kind: str = "Novel") -> bytes:
    """Sampul bergambar dari data/demo/sampul/<slug>.jpg; kalau tidak ada, sampul polos."""
    path = COVERS / f"{slug}.jpg"
    if path.exists():
        im = Image.open(path).convert("RGB")
        if im.size != (600, 900):
            im = im.resize((600, 900), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        return buf.getvalue()
    return make_cover(title, "Tim Bookshelf", bg, fg, kind)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    make_epub(SURAT, OUT / "surat-dari-kota-hujan.epub",
              cover_for("surat-dari-kota-hujan", SURAT["judul"], (47, 79, 111), (238, 240, 230)))
    make_pdf(BUKIT, OUT / "catatan-dari-bukit-kapur.pdf",
             cover_for("catatan-dari-bukit-kapur", BUKIT["judul"], (63, 68, 77), (233, 228, 214)))
    for vol, col in [(1, (91, 63, 107)), (2, (46, 110, 110))]:
        cv = cover_for(f"penjaga-menara-angin-{vol}", f"{MENARA['judul']} {vol}", col, (242, 234, 223), "Komik")
        make_cbz(vol, OUT / f"penjaga-menara-angin-{vol}.cbz", cv)
    novels = [
        (PAYUNG, "payung-kuning-di-halte-sembilan", (201, 154, 59), (42, 32, 20)),
        (RUMAH, "rumah-nomor-tiga-belas", (42, 45, 53), (226, 221, 208)),
        (SINYAL, "sinyal-dari-orbit-tujuh", (46, 110, 110), (237, 242, 233)),
    ]
    for story, slug, bg, fg in novels:
        make_epub(story, OUT / f"{slug}.epub", cover_for(slug, story["judul"], bg, fg))
    make_pdf(KURIR, OUT / "kurir-sepeda-dari-kotagede.pdf",
             cover_for("kurir-sepeda-dari-kotagede", KURIR["judul"], (132, 87, 58), (246, 231, 210)))
    make_cbz_ltr(ROBO, OUT / "robo-warung.cbz",
                 cover_for("robo-warung", ROBO["judul"], (217, 79, 61), (251, 248, 241), "Komik"))
    make_webtoon(LAYANG, OUT / "pendekar-layang-layang.cbz",
                 cover_for("pendekar-layang-layang", LAYANG["judul"], (160, 82, 45), (247, 237, 223), "Komik"))
    for f in sorted(OUT.iterdir()):
        if f.is_file():
            print(f"{f.name:36s} {f.stat().st_size // 1024:5d} KB")


if __name__ == "__main__":
    main()
