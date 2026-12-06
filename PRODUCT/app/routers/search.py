from typing import Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Query, Request

from ..services import pantau

router = APIRouter(prefix="/api", tags=["pencarian"])


@router.get("/search")
def search(request: Request, q: str = Query("", max_length=200),
           jenis: Optional[Literal["novel", "komik"]] = None,
           urut: Literal["relevan", "judul", "tahun", "baru"] = "relevan",
           limit: int = Query(50, ge=1, le=100), bg: BackgroundTasks = None):
    """Hasil berperingkat dari ir.py (VSM + potongan kata) dan penulis yang cocok."""
    r = request.app.state.search.search(q, jenis=jenis, urut=urut, limit=limit)
    if q.strip() and bg is not None:
        bg.add_task(pantau.catat, "cari_judul", q, r["total"] if "total" in r else len(r["results"]), pantau.klien(request))
    return r


@router.get("/terjemahan/{kode}")
def terjemahan(request: Request, kode: str):
    """Sinopsis & keterangan buku dalam bahasa tampilan `kode` (per id buku) dan contoh kueri cari dari cerita.
    Teksnya ditulis tangan di i18n/buku/<kode>.txt; buku tanpa terjemahan tetap memakai teks aslinya."""
    from ..config import BAHASA
    if kode not in BAHASA:
        from fastapi import HTTPException
        raise HTTPException(404, "Bahasa ini tidak dikenali.")
    return request.app.state.search.terjemahan(kode)


@router.get("/suggest")
def suggest(request: Request, q: str = Query("", max_length=100)):
    """Saran saat mengetik: paling banyak 5 judul dan 2 penulis."""
    return request.app.state.search.suggest(q)


@router.get("/cari-cerita")
def story_search(request: Request, q: str = Query("", max_length=300),
                 jenis: Optional[Literal["novel", "komik"]] = None,
                 limit: int = Query(10, ge=1, le=30),
                 bahasa: Optional[str] = Query(None, max_length=8, pattern="^[a-z]{2}$"),
                 bg: BackgroundTasks = None):
    """Cari buku dari gambaran ceritanya, misalnya "tentara yang melawan para raksasa".

    Setiap hasil membawa `cocok` (kata yang cocok di sinopsis/kata kunci) dan `frasa`
    (kata kunci yang cocok utuh) untuk ditampilkan sebagai alasan. Buku domain publik juga
    dicari dari isi lengkapnya; kalau cocok di sana, hasil membawa `isi` = {bab, kutipan, cocok}.
    """
    r = request.app.state.search.story_search(q, jenis=jenis, limit=limit, bahasa=bahasa)
    if q.strip() and bg is not None:
        bg.add_task(pantau.catat, "cari_cerita", q, r["total"], pantau.klien(request))
    return r
