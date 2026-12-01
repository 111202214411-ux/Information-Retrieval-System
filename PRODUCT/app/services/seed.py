"""Mengisi database dari books.json.

Mendukung dua bentuk data:
- bentuk baru (dengan jenis, genre_tambahan, sinopsis, kata_kunci, seri, ...)
- bentuk lama proyek STKI (judul, pengarang, genre, tahun, penerbit)
  -> jenis dan genre ditebak dari isi kolom genre.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from sqlmodel import Session, SQLModel, delete, select

from ..config import (BAHASA_BUKU, GENRE_LAMA, COVER_DIR, DATA_DIR, GENRE_NAMES, HAK_AKSES, MAKS_GENRE_TAMBAHAN, PERINGATAN, STORAGE_DIR,
                      SUASANA, SUBGENRE_INDUK, SUBGENRES)
from ..models import Author, Book, BookAuthor, BookGenre
from .author_index import normalize_name, slugify
from .ebook_service import COVER_DIR as _COVERS, EBOOK_DIR, EbookError, attach, read_lampiran, save_cover

_GENRE_HINTS = [
    ("fantasi", "Fantasi"), ("fantasy", "Fantasi"),
    ("roman", "Romansa"),
    ("misteri", "Misteri"), ("detektif", "Misteri"),
    ("horor", "Horor"), ("horror", "Horor"),
    ("thriller", "Thriller"), ("silat", "Bela diri"), ("wuxia", "Bela diri"), ("pendekar", "Bela diri"), ("bela diri", "Bela diri"), ("martial", "Bela diri"),
    ("superhero", "Superhero"), ("pahlawan super", "Superhero"),
    ("remaja", "Remaja"), ("teen", "Remaja"), ("young adult", "Remaja"),
    ("anak", "Anak-anak"), ("children", "Anak-anak"), ("dongeng", "Anak-anak"),
    ("religi", "Religi & spiritual"), ("islami", "Religi & spiritual"), ("spiritual", "Religi & spiritual"),
    ("sastra", "Sastra"), ("literary", "Sastra"), ("klasik", "Sastra"),
    ("aksi", "Aksi & petualangan"), ("petualangan", "Aksi & petualangan"),
    ("ilmiah", "Fiksi ilmiah"), ("sci", "Fiksi ilmiah"),
    ("komedi", "Komedi"), ("humor", "Komedi"),
    ("sejarah", "Sejarah"), ("histori", "Sejarah"),
    ("drama", "Drama & keseharian"), ("keluarga", "Drama & keseharian"),
]


def guess_genre(text: str | None) -> str:
    if text in GENRE_NAMES:
        return text
    if text in GENRE_LAMA:
        return GENRE_LAMA[text]
    low = (text or "").lower()
    for hint, genre in _GENRE_HINTS:
        if hint in low:
            return genre
    return "Drama & keseharian"


def guess_jenis(item: dict) -> str:
    if item.get("jenis") in ("novel", "komik"):
        return item["jenis"]
    low = str(item.get("genre", "")).lower()
    return "komik" if any(k in low for k in ("manga", "komik", "comic", "manhwa")) else "novel"


def _unique_slug(base: str, used: set[str]) -> str:
    slug, n = base, 2
    while slug in used:
        slug, n = f"{base}-{n}", n + 1
    used.add(slug)
    return slug


def clean_list(values, allowed: list[str]) -> list[str]:
    """Ambil nilai yang dikenal saja (tidak peka huruf besar/kecil), urut sesuai daftar resmi."""
    if isinstance(values, str):
        values = values.split(",")
    want = {str(v).strip().lower() for v in values or [] if str(v).strip()}
    return [a for a in allowed if a.lower() in want]


def set_genres(session: Session, book: Book, extra) -> None:
    seen = {book.genre}
    for g in extra or []:
        g = guess_genre(g)
        if g not in seen and len(seen) <= MAKS_GENRE_TAMBAHAN:
            seen.add(g)
            session.add(BookGenre(book_id=book.id, genre=g))


def clean_subgenres(values, genres: set[str]) -> list[str]:
    """Subgenre yang dikenal saja, dan hanya yang genre induknya dimiliki buku itu."""
    return [s for s in clean_list(values, SUBGENRES) if SUBGENRE_INDUK[s] in genres]


def link_authors(session: Session, book: Book, pengarang: str) -> None:
    """Hubungkan buku dengan penulisnya ("A; B"). Penulis yang sudah ada dipakai ulang."""
    names = [n.strip() for n in (pengarang or "").split(";") if n.strip()]
    for idx, name in enumerate(names):
        key = normalize_name(name)
        author = session.exec(select(Author).where(Author.nama_cari == key)).first()
        if not author:
            used = set(session.exec(select(Author.slug)).all())
            author = Author(nama=name, slug=_unique_slug(slugify(name), used), nama_cari=key)
            session.add(author)
            session.flush()
        peran = "penulis" if idx == 0 else ("ilustrator" if book.jenis == "komik" else "penulis")
        session.add(BookAuthor(book_id=book.id, author_id=author.id, peran=peran))


def seed(session: Session, path: Path) -> int:
    """Isi ulang buku dari berkas JSON. Mengembalikan jumlah buku.

    Hanya buku yang berasal dari JSON yang diganti. Buku yang diunggah lewat halaman admin
    (sumber="admin") tetap ada. Buku JSON selalu mendapat id 1, 2, 3, ... sesuai urutan di
    berkas, sehingga tautan /?buku=12 dan data Rak Saya di browser tidak bergeser.
    """
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    old_ids = list(session.exec(select(Book.id).where(Book.sumber != "admin")).all())
    if old_ids:
        session.exec(delete(BookAuthor).where(BookAuthor.book_id.in_(old_ids)))
        session.exec(delete(BookGenre).where(BookGenre.book_id.in_(old_ids)))
        session.exec(delete(Book).where(Book.id.in_(old_ids)))
    # penulis yang tidak lagi punya buku ikut dihapus
    linked = set(session.exec(select(BookAuthor.author_id)).all())
    for a in session.exec(select(Author)).all():
        if a.id not in linked:
            session.delete(a)
    session.commit()

    used_slugs: set[str] = set(session.exec(select(Book.slug)).all())
    for i, item in enumerate(items, 1):
        jenis = guess_jenis(item)
        hak = item.get("hak_akses", "katalog")
        book = Book(
            id=i,
            slug=_unique_slug(slugify(item["judul"]), used_slugs),
            judul=item["judul"].strip(),
            pengarang=item.get("pengarang", "").replace(";", ",").strip(),
            jenis=jenis,
            genre=guess_genre(item.get("genre")),
            tahun=item.get("tahun"),
            penerbit=item.get("penerbit"),
            sinopsis=item.get("sinopsis"),
            kata_kunci=", ".join(item.get("kata_kunci", [])) or None,
            seri=item.get("seri"),
            nomor_seri=item.get("nomor_seri"),
            arah_baca=item.get("arah_baca") or ("rtl" if "manga" in str(item.get("genre", "")).lower() else "ltr"),
            hak_akses=hak if hak in HAK_AKSES else "katalog",
            suasana=", ".join(clean_list(item.get("suasana"), SUASANA)) or None,
            peringatan=", ".join(clean_list(item.get("peringatan"), PERINGATAN)) or None,
            keterangan_sampul=(item.get("keterangan_sampul") or "").strip() or None,
            keterangan_isi=(item.get("keterangan_isi") or "").strip() or None,
            tidak_lengkap=bool(item.get("tidak_lengkap")),
            bahasa=item.get("bahasa") if item.get("bahasa") in BAHASA_BUKU else "id",
            sumber="json",
        )
        session.add(book)
        session.flush()
        # "sampul": gambar di folder data/ (mis. demo/sampul/x.jpg) atau nama berkas di storage/covers/
        if item.get("sampul"):
            src = _resolve(path, item["sampul"])
            if src:
                try:
                    book.cover_path = save_cover(src.read_bytes(), book.id)
                except OSError as e:
                    print(f"[seed] {book.judul}: sampul dilewati ({e})")
            elif (COVER_DIR / item["sampul"]).exists():
                book.cover_path = item["sampul"]
        if item.get("file"):
            src = _resolve(path, item["file"]) or Path(item["file"])
            try:
                attach(book, src)
            except EbookError as e:
                print(f"[seed] {book.judul}: berkas dilewati ({e})")
        set_genres(session, book, item.get("genre_tambahan"))
        semua = {book.genre, *(guess_genre(g) for g in item.get("genre_tambahan") or [])}
        book.subgenre = ", ".join(clean_subgenres(item.get("subgenre"), semua)) or None
        link_authors(session, book, item.get("pengarang", ""))
    apply_lampiran(session)
    session.commit()
    return len(items)


def apply_lampiran(session: Session) -> None:
    """Pasang lagi berkas/sampul yang dulu ditambahkan lewat /admin atau attach_file.py."""
    for slug, info in read_lampiran().items():
        book = session.exec(select(Book).where(Book.slug == slug, Book.sumber != "admin")).first()
        if not book:
            continue
        if info.get("file") and (EBOOK_DIR / info["file"]).is_file():
            try:
                attach(book, EBOOK_DIR / info["file"], hak_akses=info.get("hak_akses"))
            except EbookError as e:
                print(f"[seed] {book.judul}: lampiran dilewati ({e})")
        elif info.get("hak_akses"):
            book.hak_akses = info["hak_akses"]
        if info.get("sampul") and (_COVERS / info["sampul"]).is_file():
            book.cover_path = info["sampul"]
        session.add(book)


def _resolve(json_path: Path, rel: str) -> Path | None:
    """Berkas yang disebut di books.json dicari relatif ke folder books.json, lalu ke data/."""
    p = Path(rel)
    for cand in ([p] if p.is_absolute() else [Path(json_path).parent / p, DATA_DIR / p]):
        if cand.is_file():
            return cand
    return None


def fingerprint(path: Path) -> str:
    """Sidik books.json beserta berkas buku dan sampul yang dirujuknya.

    Kalau salah satunya berubah (misalnya sampul diganti), katalog dimuat ulang saat server mulai.
    """
    h = hashlib.sha256(Path(path).read_bytes())
    for item in json.loads(Path(path).read_text(encoding="utf-8")):
        for key in ("file", "sampul"):
            src = item.get(key) and _resolve(path, item[key])
            if src:
                st = src.stat()
                h.update(f"{key}:{src.name}:{st.st_size}:{st.st_mtime_ns}".encode())
    return h.hexdigest()


FINGERPRINT_FILE = STORAGE_DIR / ".seed-sidik"


def seed_if_changed(engine, path: Path) -> bool:
    """Isi database bila kosong, atau bila books.json / berkas rujukannya berubah sejak seed terakhir."""
    from ..db import init_db
    init_db(engine)
    if not Path(path).exists():
        return False
    current = fingerprint(path)
    try:
        previous = FINGERPRINT_FILE.read_text().strip()
    except OSError:
        previous = ""
    with Session(engine) as s:
        empty = s.exec(select(Book).where(Book.sumber != "admin")).first() is None
        if not empty and previous == current:
            return False
        if not empty:
            print("[seed] books.json atau berkas buku/sampul berubah: katalog dimuat ulang")
        seed(s, path)
    FINGERPRINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    FINGERPRINT_FILE.write_text(current)
    return True


def seed_if_empty(engine, path: Path) -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        if s.exec(select(Book)).first() is None and Path(path).exists():
            seed(s, path)
