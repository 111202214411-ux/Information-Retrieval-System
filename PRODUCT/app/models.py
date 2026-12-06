"""Tabel database (SQLModel)."""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Book(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True)
    judul: str
    pengarang: str                       # nama tampilan; relasi ada di BookAuthor
    jenis: str = "novel"                 # novel / komik
    genre: str                           # genre utama; tambahan di BookGenre
    subgenre: Optional[str] = None       # "Detektif, Kriminal" (lihat GENRE_TREE di config.py)
    tahun: Optional[int] = None
    penerbit: Optional[str] = None
    sinopsis: Optional[str] = None
    kata_kunci: Optional[str] = None     # dipisah koma
    seri: Optional[str] = None
    nomor_seri: Optional[int] = None
    arah_baca: str = "ltr"               # ltr / rtl / gulir
    bahasa: str = "id"                   # bahasa isi buku (kode 2 huruf, lihat config.BAHASA_BUKU)
    format: Optional[str] = None         # epub / pdf / cbz / None = katalog
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    cover_path: Optional[str] = None
    keterangan_sampul: Optional[str] = None  # mis. "bukan sampul asli"
    keterangan_isi: Optional[str] = None     # mis. "hanya bab I–IV karena ..."
    tidak_lengkap: bool = False              # berkasnya belum memuat seluruh cerita
    hak_akses: str = "katalog"           # domain_publik / izin / katalog
    suasana: Optional[str] = None        # dipisah koma, dari config.SUASANA
    peringatan: Optional[str] = None     # dipisah koma, dari config.PERINGATAN
    sumber: str = "json"                 # json (dari books.json) / admin (diunggah lewat /admin)
    created_at: datetime = Field(default_factory=_now)


class BookGenre(SQLModel, table=True):
    """Genre tambahan (paling banyak dua per buku)."""
    book_id: int = Field(foreign_key="book.id", primary_key=True)
    genre: str = Field(primary_key=True)


class Author(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    nama: str
    slug: str = Field(index=True, unique=True)
    nama_cari: str                       # nama yang sudah dinormalisasi


class BookAuthor(SQLModel, table=True):
    book_id: int = Field(foreign_key="book.id", primary_key=True)
    author_id: int = Field(foreign_key="author.id", primary_key=True)
    peran: str = "penulis"


# ---------------------------------------------------------------- tahap 4: akun & data pembaca

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)   # huruf kecil, 3–32 karakter
    nama: str                                        # nama tampilan
    sandi_hash: str                                  # scrypt$n$r$p$salt$hash
    pemulihan_hash: Optional[str] = None             # hash kode pemulihan (untuk lupa kata sandi)
    pemulihan_sampai: Optional[float] = None         # kode pemulihan berlaku sampai (unix detik); None = tidak kedaluwarsa
    email: Optional[str] = None                      # email pemulihan yang sudah diverifikasi (opsional)
    email_tunda: Optional[str] = None                # email baru yang menunggu verifikasi
    surel_kode_hash: Optional[str] = None            # hash kode 6 angka yang dikirim lewat email
    surel_kode_sampai: Optional[float] = None        # kode email berlaku sampai (unix detik)
    surel_kode_untuk: Optional[str] = None           # "verifikasi" (pasang email) atau "pulih" (lupa kata sandi)
    avatar: Optional[str] = None                     # karakter profil (lihat KARAKTER di routers/akun.py)
    warna: Optional[str] = None                      # warna latar karakter profil
    bahasa: Optional[str] = None                     # bahasa tampilan (lihat BAHASA di config.py)
    created_at: datetime = Field(default_factory=_now)


class Sesi(SQLModel, table=True):
    """Sesi masuk. Yang disimpan hanya hash token; tokennya sendiri ada di cookie pembaca."""
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=_now)
    expires_at: datetime


class DataPembaca(SQLModel, table=True):
    """Satu baris per data yang disinkronkan, mis. jenis="rak", kunci="12".

    jenis: rak | progres | sorotan | penanda
    isi:   JSON dari browser (mis. {"status": "sedang"}); None = dihapus (tombstone),
           supaya penghapusan di satu perangkat ikut terhapus di perangkat lain.
    t:     waktu perubahan (milidetik, dari perangkat yang mengubah); yang lebih baru menang.
    """
    user_id: int = Field(foreign_key="user.id", primary_key=True)
    jenis: str = Field(primary_key=True)
    kunci: str = Field(primary_key=True)
    isi: Optional[str] = None
    t: int = 0
    diterima: int = Field(default=0, index=True)    # waktu server menerima (untuk sinkron bertahap)


class Peristiwa(SQLModel, table=True):
    """Catatan aktivitas untuk laman pantau admin. Sengaja TANPA id pengguna atau alamat IP:
    yang disimpan hanya jenis kejadian, kunci (kueri / id buku), angka (jumlah hasil), dan waktu.

    jenis: cari_judul | cari_cerita | buka_buku | unduh_opds | daftar | masuk | masuk_gagal | pulihkan
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    jenis: str = Field(index=True)
    kunci: Optional[str] = None
    nilai: Optional[int] = None
    t: datetime = Field(default_factory=_now, index=True)
