"""Halaman admin: menambah buku, memasang berkas/sampul, dan menghapus buku tambahan.

Semua endpoint /api/admin/* butuh header X-Admin-Token. Tokennya diambil dari variabel
lingkungan ADMIN_TOKEN; kalau kosong, token acak dibuat sekali dan disimpan di
storage/.admin-token (hanya bisa dibaca dari komputer server).

Selain token, laman /admin dan /api/admin/* secara bawaan HANYA melayani permintaan dari komputer
server itu sendiri: alamat loopback (127.0.0.1 / ::1) tanpa header proxy. Permintaan dari Wi-Fi,
internet, atau lewat tunnel/proxy (Cloudflare Tunnel, ngrok, nginx: semuanya menambahkan header
seperti X-Forwarded-For / CF-Connecting-IP) dijawab 404, seolah-olah laman ini tidak ada.
BOOKSHELF_ADMIN_JARAK_JAUH=1 mematikan pembatasan ini.
"""
from __future__ import annotations

import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, delete, select

from ..config import (ADMIN_ID_START, ADMIN_JARAK_JAUH, ADMIN_TOKEN, COVER_DIR, EBOOK_DIR, GENRE_NAMES, HAK_AKSES, JENIS,
                      MAKS_GENRE_TAMBAHAN, MAX_UPLOAD_MB, PERINGATAN, STATIC_DIR, STORAGE_DIR, SUASANA, GENRE_TREE)
from ..db import engine
from ..models import Author, Book, BookAuthor, BookGenre, User
from ..services import akun as A
from ..services.author_index import slugify
from ..services.ebook_service import EbookError, attach, record_lampiran, save_cover
from ..services.seed import clean_list, clean_subgenres, link_authors, set_genres

router = APIRouter(tags=["admin"])
TOKEN_FILE = STORAGE_DIR / ".admin-token"
ARAH = ("ltr", "rtl", "gulir")


def admin_token() -> str:
    if ADMIN_TOKEN:
        return ADMIN_TOKEN
    try:
        tok = TOKEN_FILE.read_text().strip()
        if tok:
            return tok
    except OSError:
        pass
    tok = secrets.token_urlsafe(18)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(tok)
    return tok


_LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient"}       # "testclient" = TestClient (bukan alamat jaringan)
_HEADER_PROXY = ("tailscale-funnel-request", "x-forwarded-for", "x-forwarded-host", "forwarded", "x-real-ip",
                 "cf-connecting-ip", "cf-ray", "true-client-ip")


def dari_komputer_server(request: Request) -> bool:
    """Permintaan datang langsung dari komputer server (bukan dari jaringan, proxy, atau tunnel)?"""
    host = request.client.host if request.client else ""
    if host not in _LOOPBACK and not host.startswith("127."):
        return False
    if any(h in request.headers for h in _HEADER_PROXY):
        return False
    # Tunnel yang berjalan di komputer ini (Tailscale Funnel, Cloudflare Tunnel) juga tersambung dari 127.0.0.1.
    # Pembeda yang tidak bergantung pada header tambahan: alamat yang diketik pembaca (Host) harus alamat lokal.
    alamat = (request.headers.get("host") or "").lower()
    alamat = alamat[1:alamat.index("]")] if alamat.startswith("[") and "]" in alamat else alamat.rsplit(":", 1)[0]
    if host == "testclient" and alamat == "testserver":      # TestClient bawaan Starlette (uji otomatis)
        return True
    return alamat in _LOOPBACK or alamat.startswith("127.")


def hanya_dari_server(request: Request) -> None:
    if not ADMIN_JARAK_JAUH and not dari_komputer_server(request):
        raise HTTPException(404, "Not Found")


def require_admin(request: Request, x_admin_token: Optional[str] = Header(None)) -> None:
    hanya_dari_server(request)
    if not x_admin_token or not secrets.compare_digest(x_admin_token, admin_token()):
        raise HTTPException(401, "Token admin belum diisi atau tidak cocok")


def _save_upload(up: UploadFile) -> Path:
    """Simpan unggahan ke berkas sementara sambil membatasi ukurannya."""
    limit = MAX_UPLOAD_MB * 1024 * 1024
    tmp_dir = STORAGE_DIR / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=tmp_dir, suffix=Path(up.filename or "").suffix[:8])
    size = 0
    with open(fd, "wb") as out:
        while chunk := up.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                out.close()
                Path(name).unlink(missing_ok=True)
                raise HTTPException(413, f"Berkas lebih dari {MAX_UPLOAD_MB} MB")
            out.write(chunk)
    return Path(name)


def _attach_upload(book: Book, up: UploadFile, hak_akses: Optional[str]) -> None:
    tmp = _save_upload(up)
    try:
        attach(book, tmp, hak_akses=hak_akses)
    except EbookError as e:
        raise HTTPException(422, str(e))
    finally:
        tmp.unlink(missing_ok=True)


def _cover_upload(book: Book, up: UploadFile) -> None:
    data = up.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Sampul lebih dari 10 MB")
    try:
        book.cover_path = save_cover(data, book.id)
    except OSError:
        raise HTTPException(422, "Sampul harus berupa gambar JPG, PNG, atau WebP")


def _summary(svc, book_id: int) -> dict:
    b = svc.by_id[book_id]
    return {k: b[k] for k in ("id", "judul", "pengarang", "jenis", "genre", "format", "hak_akses",
                              "bisa_dibaca", "sumber", "sampul")}


@router.get("/admin", include_in_schema=False, dependencies=[Depends(hanya_dari_server)])
def admin_page():
    return FileResponse(STATIC_DIR / "admin.html")


@router.get("/api/admin/cek", dependencies=[Depends(require_admin)])
def check():
    return {"ok": True, "maks_mb": MAX_UPLOAD_MB, "genre": GENRE_NAMES, "suasana": SUASANA,
            "subgenre": {g: subs for g, _, subs in GENRE_TREE}, "maks_genre_tambahan": MAKS_GENRE_TAMBAHAN,
            "peringatan": PERINGATAN, "hak_akses": list(HAK_AKSES)}


@router.get("/api/admin/books", dependencies=[Depends(require_admin)])
def admin_books(request: Request):
    svc = request.app.state.search
    rows = sorted(svc.books, key=lambda b: (b["sumber"] != "admin", b["judul"].lower()))
    return {"results": [_summary(svc, b["id"]) for b in rows]}


@router.post("/api/admin/books", dependencies=[Depends(require_admin)], status_code=201)
def create_book(request: Request,
                judul: str = Form(..., min_length=1, max_length=200),
                pengarang: str = Form(..., min_length=1, max_length=200),
                jenis: str = Form("novel"), genre: str = Form(...),
                genre_tambahan: str = Form(""), subgenre: str = Form(""), tahun: Optional[int] = Form(None),
                penerbit: str = Form(""), sinopsis: str = Form("", max_length=3000),
                kata_kunci: str = Form(""), seri: str = Form(""), nomor_seri: Optional[int] = Form(None),
                arah_baca: str = Form("ltr"), hak_akses: str = Form("katalog"),
                suasana: str = Form(""), peringatan: str = Form(""),
                keterangan_sampul: str = Form("", max_length=300),
                berkas: Optional[UploadFile] = File(None), sampul: Optional[UploadFile] = File(None)):
    if jenis not in JENIS:
        raise HTTPException(422, "Jenis harus novel atau komik")
    if genre not in GENRE_NAMES:
        raise HTTPException(422, f"Genre tidak dikenal: {genre}")
    if arah_baca not in ARAH:
        raise HTTPException(422, "Arah baca harus ltr, rtl, atau gulir")
    if hak_akses not in HAK_AKSES:
        raise HTTPException(422, "Hak akses harus domain_publik, izin, atau katalog")
    with Session(engine) as s:
        max_id = max(s.exec(select(Book.id)).all() or [0])
        used = set(s.exec(select(Book.slug)).all())
        base, slug, n = slugify(judul), slugify(judul), 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        book = Book(
            id=max(ADMIN_ID_START, max_id + 1), slug=slug, judul=judul.strip(),
            pengarang=pengarang.replace(";", ",").strip(), jenis=jenis, genre=genre, tahun=tahun,
            penerbit=penerbit.strip() or None, sinopsis=sinopsis.strip() or None,
            kata_kunci=", ".join(k.strip() for k in kata_kunci.split(",") if k.strip()) or None,
            seri=seri.strip() or None, nomor_seri=nomor_seri, arah_baca=arah_baca, hak_akses=hak_akses,
            suasana=", ".join(clean_list(suasana, SUASANA)) or None,
            peringatan=", ".join(clean_list(peringatan, PERINGATAN)) or None, sumber="admin",
            keterangan_sampul=keterangan_sampul.strip() or None,
        )
        s.add(book)
        s.flush()
        tambahan = [g.strip() for g in genre_tambahan.split(",") if g.strip() in GENRE_NAMES]
        set_genres(s, book, tambahan)
        book.subgenre = ", ".join(clean_subgenres(subgenre, {genre, *tambahan[:MAKS_GENRE_TAMBAHAN]})) or None
        link_authors(s, book, pengarang)
        try:
            if sampul and sampul.filename:
                _cover_upload(book, sampul)
            if berkas and berkas.filename:
                _attach_upload(book, berkas, None)
        except HTTPException:
            s.rollback()
            raise
        s.add(book)
        s.commit()
        book_id = book.id
    request.app.state.search.rebuild()
    return _summary(request.app.state.search, book_id)


@router.post("/api/admin/books/{book_id}/berkas", dependencies=[Depends(require_admin)])
def upload_file(request: Request, book_id: int, berkas: UploadFile = File(...),
                hak_akses: Optional[str] = Form(None)):
    """Pasang/ganti berkas EPUB, PDF, atau CBZ untuk buku mana pun."""
    if hak_akses and hak_akses not in HAK_AKSES:
        raise HTTPException(422, "Hak akses tidak dikenal")
    with Session(engine) as s:
        book = s.get(Book, book_id)
        if not book:
            raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
        _attach_upload(book, berkas, hak_akses)
        s.add(book)
        s.commit()
        record_lampiran(book, file=book.file_path, hak_akses=book.hak_akses)
    request.app.state.search.rebuild()
    return _summary(request.app.state.search, book_id)


@router.post("/api/admin/books/{book_id}/sampul", dependencies=[Depends(require_admin)])
def upload_cover(request: Request, book_id: int, sampul: UploadFile = File(...)):
    with Session(engine) as s:
        book = s.get(Book, book_id)
        if not book:
            raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
        _cover_upload(book, sampul)
        s.add(book)
        s.commit()
        record_lampiran(book, sampul=book.cover_path)
    request.app.state.search.rebuild()
    return _summary(request.app.state.search, book_id)


@router.delete("/api/admin/books/{book_id}", dependencies=[Depends(require_admin)])
def delete_book(request: Request, book_id: int):
    """Hapus buku tambahan admin. Buku dari books.json dihapus dengan mengedit books.json."""
    with Session(engine) as s:
        book = s.get(Book, book_id)
        if not book:
            raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
        if book.sumber != "admin":
            raise HTTPException(409, "Buku ini berasal dari data/books.json; hapus dari berkas itu")
        for path in ([EBOOK_DIR / book.file_path] if book.file_path else []) + \
                    ([COVER_DIR / book.cover_path] if book.cover_path else []):
            path.unlink(missing_ok=True)
        s.exec(delete(BookAuthor).where(BookAuthor.book_id == book_id))
        s.exec(delete(BookGenre).where(BookGenre.book_id == book_id))
        s.delete(book)
        s.flush()
        linked = set(s.exec(select(BookAuthor.author_id)).all())
        for a in s.exec(select(Author)).all():
            if a.id not in linked:
                s.delete(a)
        s.commit()
    request.app.state.search.rebuild()
    return {"ok": True}


# ------------------------------------------------------------------ akun pembaca (tahap 4)

@router.post("/api/admin/akun/{username}/reset-sandi", dependencies=[Depends(require_admin)])
def reset_sandi(username: str):
    """Untuk pembaca yang lupa kata sandi DAN tidak bisa menerima email reset: buat kata sandi sementara.
    Semua sesi akun itu diputus; pembaca sebaiknya segera mengganti sandinya di jendela akun."""
    with Session(engine) as s:
        u = s.exec(select(User).where(User.username == A.normal_username(username))).first()
        if not u:
            raise HTTPException(404, "Akun tidak ditemukan.")
        sementara = A.sandi_sementara()
        u.sandi_hash = A.hash_sandi(sementara)
        s.add(u)
        s.commit()
        A.hapus_semua_sesi(s, u.id)
        A.lupakan_basic(u.id)
        return {"username": u.username, "sandi_sementara": sementara}


@router.get("/api/admin/akun", dependencies=[Depends(require_admin)])
def daftar_akun(q: str = ""):
    with Session(engine) as s:
        rows = s.exec(select(User).order_by(User.created_at.desc())).all()
        q = q.strip().lower()
        rows = [u for u in rows if not q or q in u.username or q in u.nama.lower()][:50]
        return [{"username": u.username, "nama": u.nama, "dibuat": u.created_at.isoformat()} for u in rows]
