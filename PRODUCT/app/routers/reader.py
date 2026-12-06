"""Endpoint pembaca: halaman /baca, berkas buku, manifest, halaman komik, dan seri.

Semua endpoint berkas memeriksa hak akses lewat SearchService.file_path():
buku berstatus 'katalog' tidak pernah dikirim isinya.
"""
import json
import os
import tempfile

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from ..config import STATIC_DIR, STORAGE_DIR
from ..services import pantau
from ..services.ebook_service import MEDIA_TYPES, cbz_layouts, cbz_page

router = APIRouter(tags=["pembaca"])


def _svc(request: Request):
    return request.app.state.search


def _readable(request: Request, book_id: int):
    svc = _svc(request)
    book = svc.by_id.get(book_id)
    if not book:
        raise HTTPException(404, "Maaf, buku ini tidak ditemukan")
    path = svc.file_path(book_id)
    if not path:
        raise HTTPException(403, "Buku ini hanya tersedia sebagai katalog, jadi isinya belum bisa dibaca")
    return book, path


@router.get("/baca/{book_id}", include_in_schema=False)
def reader_page(request: Request, book_id: str):
    """Halaman pembaca. Buku yang tidak bisa dibaca dialihkan ke detailnya di rak."""
    if not book_id.isdigit() or len(book_id) > 9:          # /baca/abc: alamat rusak -> beranda
        return RedirectResponse("/", status_code=303)
    book_id = int(book_id)
    if not _svc(request).file_path(book_id):
        return RedirectResponse(f"/?buku={book_id}", status_code=303)
    from ..main import render_page
    return render_page("reader.html", request, buku=book_id, membaca=True)


@router.get("/api/books/{book_id}/file")
def book_file(request: Request, book_id: int):
    book, path = _readable(request, book_id)
    return FileResponse(path, media_type=MEDIA_TYPES[book["format"]],
                        headers={"Cache-Control": "private, max-age=3600"})


@router.get("/api/books/{book_id}/manifest")
def manifest(request: Request, book_id: int):
    """Ringkasan yang dibutuhkan pembaca: format, arah baca, jumlah halaman, jilid sebelum/sesudah."""
    book, path = _readable(request, book_id)
    pantau.catat("buka_buku", str(book_id))
    prev, nxt = _svc(request).neighbours_in_series(book_id)

    def short(b):
        return b and {"id": b["id"], "judul": b["judul"], "nomor_seri": b["nomor_seri"],
                      "bisa_dibaca": b["bisa_dibaca"]}

    # ?v= ikut berubah setiap berkas buku diganti, jadi browser tidak memakai halaman/sampul lama dari cache
    v = int(path.stat().st_mtime)
    data = {
        "id": book["id"], "slug": book["slug"], "judul": book["judul"], "pengarang": book["pengarang"],
        "jenis": book["jenis"], "format": book["format"], "arah_baca": book["arah_baca"],
        "bahasa": book.get("bahasa", "id"),
        "seri": book["seri"], "seri_slug": book["seri_slug"], "nomor_seri": book["nomor_seri"],
        "sampul": book["sampul"], "berkas": f"/api/books/{book_id}/file?v={v}",
        "sebelumnya": short(prev), "berikutnya": short(nxt),
    }
    if book["format"] == "cbz":
        lay = cbz_layouts(path)
        if "asli" in lay:
            n = len(lay["asli"])
            data["gambar"] = [f"/api/books/{book_id}/pages/{i}?v={v}" for i in range(1, n + 1)]
            data["tata_letak"] = None   # panel hanya satu susunan; arah baca cuma membalik urutan halaman
        else:
            n = len(lay["ltr"])
            data["tata_letak"] = {a: [f"/api/books/{book_id}/pages/{i}?arah={a}&v={v}" for i in range(1, n + 1)]
                                  for a in lay}
            asal = book["arah_baca"] if book["arah_baca"] in lay else "ltr"
            data["gambar"] = data["tata_letak"][asal]
        data["halaman"] = n
    return data


@router.get("/api/books/{book_id}/pages/{n}")
def comic_page(request: Request, book_id: int, n: int, arah: str | None = None):
    """Halaman ke-n komik. `arah` (ltr/rtl) memilih tata letak panel bila komiknya punya dua."""
    book, path = _readable(request, book_id)
    if book["format"] != "cbz":
        raise HTTPException(400, "Halaman gambar hanya untuk komik CBZ")
    if arah not in (None, "ltr", "rtl"):
        raise HTTPException(422, "arah harus ltr atau rtl")
    try:
        data, media = cbz_page(path, n, arah or book["arah_baca"])
    except IndexError:
        raise HTTPException(404, "Halaman ini tidak ditemukan")
    return Response(data, media_type=media, headers={"Cache-Control": "private, max-age=86400"})


@router.get("/api/series/{slug}")
def series(request: Request, slug: str):
    data = _svc(request).series(slug)
    if not data:
        raise HTTPException(404, "Seri ini tidak ditemukan")
    return data


# ------------------------------------------------------------------ pembagian halaman EPUB bersama
# Membagi EPUB menjadi "halaman" (lokasi epub.js) butuh beberapa detik di browser. Pembaca pertama
# menghitungnya lalu mengirimkannya ke sini; pembaca berikutnya tinggal mengambil. Kuncinya memuat
# waktu ubah berkas dan jumlah huruf per halaman, jadi berkas yang diganti otomatis dihitung ulang.
LOKASI_DIR = STORAGE_DIR / "lokasi"
MAKS_LOKASI = 2 * 1024 * 1024


def _lokasi_path(request: Request, book_id: int, n: int):
    book, path = _readable(request, book_id)
    if book["format"] != "epub":
        raise HTTPException(404, "Hanya untuk EPUB.")
    if not 200 <= n <= 20000:
        raise HTTPException(422, "n tidak wajar.")
    return LOKASI_DIR / f"{book_id}-{int(path.stat().st_mtime)}-{n}.json"


@router.get("/api/books/{book_id}/lokasi")
def get_lokasi(request: Request, book_id: int, n: int = 1500):
    p = _lokasi_path(request, book_id, n)
    if not p.is_file():
        # belum dihitung: bukan galat (browser lalu menghitung dan mengirimkannya), jadi 204, bukan 404
        return Response(status_code=204, headers={"Cache-Control": "no-store"})
    return FileResponse(p, media_type="application/json", headers={"Cache-Control": "private, max-age=86400"})


@router.put("/api/books/{book_id}/lokasi", status_code=201)
async def put_lokasi(request: Request, book_id: int, n: int = 1500):
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "Kirim data sebagai JSON.")
    p = _lokasi_path(request, book_id, n)
    if p.is_file():
        return {"ok": True, "baru": False}          # yang pertama dipakai
    raw = await request.body()
    if len(raw) > MAKS_LOKASI:
        raise HTTPException(413, "Terlalu besar.")
    try:
        data = json.loads(raw)
    except ValueError:
        raise HTTPException(422, "Bukan JSON.")
    if not (isinstance(data, list) and 1 <= len(data) <= 50000
            and all(isinstance(x, str) and x.startswith("epubcfi(") and len(x) < 400 for x in data)):
        raise HTTPException(422, "Bentuk data lokasi tidak dikenal.")
    LOKASI_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=LOKASI_DIR, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, p)
    return {"ok": True, "baru": True}
