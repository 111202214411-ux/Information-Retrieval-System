from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from ..config import COVER_DIR, GENRE_LAMA, GENRE_NAMES, SUASANA, SUBGENRE_INDUK

router = APIRouter(prefix="/api", tags=["buku"])

Jenis = Optional[Literal["novel", "komik"]]
Urut = Literal["judul", "tahun", "baru", "relevan"]


def _svc(request: Request):
    return request.app.state.search


@router.get("/books")
def list_books(request: Request, genre: Optional[str] = None, jenis: Jenis = None,
               penulis: Optional[str] = None, urut: Urut = "judul", suasana: Optional[str] = None,
               subgenre: Optional[str] = None):
    """Semua buku, bisa disaring genre, subgenre, jenis (novel/komik), penulis, atau suasana cerita."""
    genre = GENRE_LAMA.get(genre, genre)
    if genre and genre not in GENRE_NAMES:
        raise HTTPException(422, f"Genre tidak dikenal: {genre}")
    if subgenre and subgenre not in SUBGENRE_INDUK:
        raise HTTPException(422, f"Subgenre tidak dikenal: {subgenre}")
    if suasana and suasana not in SUASANA:
        raise HTTPException(422, f"Suasana tidak dikenal: {suasana}")
    rows = _svc(request).list_books(genre=genre, jenis=jenis, penulis=penulis, urut=urut, suasana=suasana,
                                    subgenre=subgenre)
    return {"total": len(rows), "results": rows}


@router.get("/books/{book_id}")
def get_book(request: Request, book_id: int):
    book = _svc(request).by_id.get(book_id)
    if not book:
        raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
    return book


@router.get("/books/{book_id}/cover")
def get_cover(request: Request, book_id: int):
    book = _svc(request).by_id.get(book_id)
    if not book or not book["sampul"]:
        raise HTTPException(404, "Sampul tidak ada")
    from sqlmodel import Session
    from ..db import engine
    from ..models import Book
    with Session(engine) as s:
        path = (COVER_DIR / s.get(Book, book_id).cover_path).resolve()
    if COVER_DIR.resolve() not in path.parents:
        raise HTTPException(404, "Sampul tidak ada")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/books/{book_id}/mirip")
def similar(request: Request, book_id: int, limit: int = 6):
    """Buku yang berkaitan: seri yang sama, penulis yang sama, genre/suasana, dan cerita yang mirip."""
    if book_id not in _svc(request).by_id:
        raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
    return {"results": _svc(request).similar_books(book_id, limit=max(1, min(limit, 20)))}


def _ids(text: Optional[str]) -> list[int]:
    return [int(x) for x in (text or "").split(",") if x.strip().isdigit()][:200]


@router.get("/rekomendasi")
def recommend(request: Request, selesai: Optional[str] = None, sedang: Optional[str] = None,
              ingin: Optional[str] = None, jenis: Jenis = None, suasana: Optional[str] = None, limit: int = 12):
    """Rekomendasi dari Rak Saya pembaca (daftar id dipisah koma). Rak Saya disimpan di browser,
    jadi browser mengirimkannya di sini. Buku yang sudah ada di Rak Saya tidak disarankan lagi."""
    suka: dict[int, float] = {}
    for ids, w in ((ingin, 0.5), (sedang, 0.8), (selesai, 1.0)):
        for i in _ids(ids):
            suka[i] = w
    rows = _svc(request).recommend(suka, jenis=jenis, suasana=suasana, limit=max(1, min(limit, 30)))
    return {"total": len(rows), "results": rows}


@router.get("/suasana")
def moods(request: Request):
    """Daftar suasana cerita beserta jumlah bukunya."""
    return _svc(request).moods()


@router.get("/genres")
def genres(request: Request):
    """Daftar genre beserta jumlah novel dan komiknya."""
    return _svc(request).genres()


@router.get("/authors/{slug}")
def author(request: Request, slug: str):
    data = _svc(request).author(slug)
    if not data:
        raise HTTPException(404, "Penulis ini tidak ditemukan")
    return data
