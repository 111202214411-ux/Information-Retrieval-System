"""Pengaturan aplikasi. Nilai bisa ditimpa lewat variabel lingkungan."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
STORAGE_DIR = Path(os.environ.get("BOOKSHELF_STORAGE", BASE_DIR / "storage"))
EBOOK_DIR = STORAGE_DIR / "ebooks"
COVER_DIR = STORAGE_DIR / "covers"

DB_PATH = Path(os.environ.get("BOOKSHELF_DB", DATA_DIR / "bookshelf.db"))
BOOKS_JSON = Path(os.environ.get("BOOKSHELF_BOOKS_JSON", DATA_DIR / "books.json"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
# Laman admin hanya bisa dibuka dari komputer server itu sendiri (localhost, tanpa proxy/tunnel).
# Set BOOKSHELF_ADMIN_JARAK_JAUH=1 untuk mengizinkannya dari jaringan (pakai HTTPS dan ADMIN_TOKEN yang kuat).
ADMIN_JARAK_JAUH = os.environ.get("BOOKSHELF_ADMIN_JARAK_JAUH", "") == "1"
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "50"))

# Genre yang dipakai seluruh aplikasi (urutan = urutan tampil): nama, deskripsi singkat, dan subgenre.
# Setiap buku punya satu genre utama, paling banyak tiga genre tambahan, dan beberapa subgenre.
# Nama subgenre unik di seluruh daftar, jadi subgenre selalu tahu genre induknya.
GENRE_TREE = [
    ("Fantasi", "Dunia ajaib, sihir, makhluk mitos",
     ["Fantasi epik", "Dunia lain", "Sihir", "Mitologi", "Cerita rakyat"]),
    ("Fiksi ilmiah", "Teknologi, masa depan, luar angkasa",
     ["Luar angkasa", "Distopia", "Pascaapokaliptik", "Cyberpunk", "Steampunk", "Robot & mecha", "Perjalanan waktu"]),
    ("Horor", "Hantu dan hal yang menakutkan",
     ["Hantu", "Supranatural", "Mistis Nusantara", "Gotik", "Monster", "Zombi"]),
    ("Misteri", "Teka-teki, detektif, kejahatan",
     ["Detektif", "Kriminal", "Misteri ringan", "Hukum & pengadilan"]),
    ("Thriller", "Tegang, kejar-kejaran, permainan pikiran",
     ["Psikologis", "Spionase", "Konspirasi", "Bencana & bertahan hidup"]),
    ("Romansa", "Kisah cinta",
     ["Romansa remaja", "Komedi romantis", "Romansa sejarah", "Romansa religi", "Cinta tragis"]),
    ("Aksi & petualangan", "Perjalanan, pertarungan, penjelajahan",
     ["Penjelajahan", "Bajak laut & lautan", "Perang", "Koboi", "Perjalanan"]),
    ("Bela diri", "Pendekar, jurus, dunia persilatan",
     ["Silat Nusantara", "Wuxia", "Kultivasi", "Ninja & samurai"]),
    ("Superhero", "Kekuatan super, pahlawan bertopeng",
     ["Pahlawan lokal", "Tim pahlawan", "Antihero"]),
    ("Komedi", "Cerita lucu",
     ["Komedi situasi", "Satire", "Parodi", "Slapstick"]),
    ("Drama & keseharian", "Keluarga, sekolah, persahabatan",
     ["Keluarga", "Sekolah", "Persahabatan", "Irisan kehidupan", "Kuliner", "Musik & seni", "Olahraga",
      "Dunia kerja", "Medis"]),
    ("Remaja", "Tumbuh dewasa, mimpi, dan jati diri",
     ["Tumbuh dewasa", "Teenlit", "Kehidupan kampus", "Mengejar mimpi"]),
    ("Anak-anak", "Cerita untuk pembaca cilik",
     ["Dongeng", "Fabel", "Petualangan anak", "Cerita bergambar"]),
    ("Religi & spiritual", "Iman, pesantren, perjalanan batin",
     ["Pesantren", "Perjalanan batin", "Kisah teladan"]),
    ("Sejarah", "Cerita berlatar masa lalu",
     ["Kerajaan Nusantara", "Masa kolonial", "Perang kemerdekaan", "Sejarah dunia", "Biografi fiksi"]),
    ("Sastra", "Karya sastra klasik dan kritik sosial",
     ["Sastra klasik", "Sastra dunia", "Sastra kontemporer", "Realisme magis", "Kritik sosial", "Politik & eksil", "Kisah lewat surat"]),
]
GENRES = [(g, d) for g, d, _ in GENRE_TREE]
SUBGENRE_INDUK = {sub: g for g, _, subs in GENRE_TREE for sub in subs}
SUBGENRES = list(SUBGENRE_INDUK)
MAKS_GENRE_TAMBAHAN = 3
GENRE_NAMES = [g for g, _ in GENRES]
# nama genre lama -> nama sekarang (tautan lama dan database lama tetap jalan)
GENRE_LAMA = {"Silat & wuxia": "Bela diri"}
JENIS = ("novel", "komik")

# Buku karya tim sendiri (contoh yang bisa dibaca) selalu ditaruh paling depan di rak.
TIM_BOOKSHELF = "Tim Bookshelf"
HAK_AKSES = ("domain_publik", "izin", "katalog")

# Suasana cerita: untuk menjelajah berdasarkan "lagi ingin baca yang ..." (urutan = urutan tampil).
SUASANA = ["Hangat", "Lucu", "Romantis", "Menegangkan", "Seram", "Sedih", "Penuh petualangan", "Bikin mikir"]

# Peringatan konten: ditampilkan tersembunyi di detail buku supaya tidak jadi bocoran cerita.
PERINGATAN = ["Kekerasan", "Darah & gore", "Kematian", "Kekerasan seksual", "Narkoba", "Perang", "Diskriminasi"]

# Buku yang ditambah lewat halaman admin memakai id mulai dari sini, supaya id buku dari
# books.json (1, 2, 3, ...) tidak pernah bergeser walaupun katalog dimuat ulang.
ADMIN_ID_START = 10001


# bahasa tampilan yang tersedia (kamusnya di static/lang/<kode>.js; teks sumber berbahasa Indonesia)
BAHASA = ("id", "en", "es", "fr", "de", "pt", "ru", "ar", "hi", "zh", "ja", "ko")
# bahasa isi buku yang dikenal (bahasa tampilan + bahasa asli buku yang ada di katalog)
BAHASA_BUKU = BAHASA
