"""Pasang berkas EPUB/PDF/CBZ ke buku yang sudah ada di katalog.

Contoh:
    python scripts/attach_file.py 12 ~/Unduhan/student-hidjo.epub --domain-publik
    python scripts/attach_file.py "Student Hidjo" ~/Unduhan/student-hidjo.epub --domain-publik
    python scripts/attach_file.py 30 jilid1.cbz --izin --sampul-baru

Buku hanya bisa dibaca di web kalau hak aksesnya domain_publik atau izin.
Pakai --domain-publik hanya untuk karya yang benar-benar sudah bebas hak cipta
(misalnya unduhan dari Wikisource), dan --izin kalau Anda punya izin penerbit/penulis.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select  # noqa: E402

from app.db import engine, init_db  # noqa: E402
from app.models import Book  # noqa: E402
from app.services.author_index import slugify  # noqa: E402
from app.services.ebook_service import EbookError, attach, record_lampiran  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("buku", help="id atau slug buku")
    ap.add_argument("berkas", type=Path)
    hak = ap.add_mutually_exclusive_group()
    hak.add_argument("--domain-publik", action="store_const", const="domain_publik", dest="hak")
    hak.add_argument("--izin", action="store_const", const="izin", dest="hak")
    ap.add_argument("--sampul-baru", action="store_true", help="ganti sampul dengan sampul dari berkas")
    args = ap.parse_args()

    init_db()
    with Session(engine) as s:
        # bisa id, slug, atau judul ("Student Hidjo"); ejaan lama ikut dinormalkan
        book = s.get(Book, int(args.buku)) if args.buku.isdigit() else \
            s.exec(select(Book).where(Book.slug.in_([args.buku, slugify(args.buku)]))).first()
        if not book:
            print(f"Buku '{args.buku}' tidak ada di katalog.")
            return 1
        try:
            attach(book, args.berkas.expanduser(), hak_akses=args.hak, replace_cover=args.sampul_baru)
        except EbookError as e:
            print(f"Gagal: {e}")
            return 1
        s.add(book)
        s.commit()
        record_lampiran(book, file=book.file_path, hak_akses=book.hak_akses,
                        sampul=book.cover_path if args.sampul_baru else None)
        bisa = book.hak_akses in ("domain_publik", "izin")
        print(f"OK  {book.judul}: {book.format.upper()}, {book.file_size // 1024} KB, hak akses {book.hak_akses}")
        if not bisa:
            print("    Catatan: hak akses masih 'katalog', jadi tombol Baca belum muncul. "
                  "Tambahkan --domain-publik atau --izin bila memang boleh.")
        print("    Mulai ulang server supaya indeks diperbarui.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
