"""Titik masuk aplikasi Bookshelf.

Jalankan:  python run.py      (HTTPS; permintaan HTTP biasa ditolak)
"""
import ipaddress
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .config import BOOKS_JSON, STATIC_DIR, STORAGE_DIR
from . import gerbang, tls
from .db import engine, init_db
from .routers import admin, akun, books, opds, pantau, reader, search
from .services import meta
from .services.search_service import SearchService
from .services.seed import seed_if_changed


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_if_changed(engine, BOOKS_JSON)
    app.state.search = SearchService(engine)
    admin.admin_token()
    if not admin.ADMIN_TOKEN:
        print(f"[admin] halaman /admin aktif; tokennya ada di {admin.TOKEN_FILE}")
    if not admin.ADMIN_JARAK_JAUH:
        print("[admin] /admin hanya bisa dibuka dari komputer ini (https://127.0.0.1:<port>/admin); "
              "dari jaringan atau tunnel dijawab 404")
    yield


app = FastAPI(title="Bookshelf", version="0.4.0", lifespan=lifespan,
              description="Rak buku digital untuk pembaca fiksi: novel dan komik.")
app.include_router(books.router)
app.include_router(search.router)
app.include_router(reader.router)
app.include_router(admin.router)
app.include_router(akun.router)
app.include_router(opds.router)
app.include_router(pantau.router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def selalu_cek_versi_terbaru(request, call_next):
    """Halaman dan berkas tampilan (HTML/JS/CSS) selalu dicek ulang ke server (304 bila tidak berubah),
    supaya browser tidak menjalankan reader.js atau script.js lama setelah proyek diperbarui."""
    response = await call_next(request)
    path = request.url.path
    if path in ("/", "/masuk") or path.startswith("/baca/") or path.endswith((".html", ".js", ".mjs", ".css")):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


def lewat_https(request) -> bool:
    """HTTPS langsung (run.py), atau lewat tunnel/proxy HTTPS (Cloudflare Tunnel, Nginx) yang mengirim X-Forwarded-Proto."""
    return (request.url.scheme in ("https", "wss")
            or request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https")


async def hanya_https(request, call_next):
    """Bookshelf hanya melayani HTTPS: permintaan HTTP biasa ditolak, tidak dialihkan
    (pengalihan pun berarti kata sandi dan cookie sempat lewat tanpa enkripsi)."""
    if not lewat_https(request):
        return PlainTextResponse(
            "Bookshelf hanya bisa dibuka lewat HTTPS.\n"
            "Jalankan:  python run.py\nlalu buka:  https://127.0.0.1:8443\n", status_code=400)
    return await call_next(request)


@app.middleware("http")
async def hsts(request, call_next):
    """Lewat HTTPS dengan nama domain (misalnya tunnel), browser diminta selalu memakai HTTPS untuk domain itu.
    Tidak dikirim untuk localhost/alamat IP, supaya proyek lain di localhost tidak ikut terpaksa HTTPS."""
    response = await call_next(request)
    host = (request.url.hostname or "").strip("[]")
    try:
        ipaddress.ip_address(host)
        lokal = True
    except ValueError:
        lokal = host == "localhost" or host.endswith((".localhost", ".local")) or "." not in host
    if not lokal and host and lewat_https(request):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


@app.middleware("http")
async def wajib_masuk(request, call_next):
    """Katalog terbuka untuk tamu; membaca, Rak Saya, dan sinkron wajib masuk (lihat app/gerbang.py)."""
    return await gerbang.periksa(request, call_next)


app.middleware("http")(hanya_https)     # didaftarkan terakhir = dijalankan paling awal


def render_page(name: str, request: Request, **kw) -> HTMLResponse:
    """index.html / reader.html dengan tag judul & Open Graph yang sesuai halaman."""
    html = (STATIC_DIR / name).read_text(encoding="utf-8")
    base = str(request.base_url).rstrip("/")
    tags = meta.for_page(app.state.search, base, request.url.path, **kw)
    return HTMLResponse(html.replace("<!--META-->", tags, 1))


@app.get("/ca.crt", include_in_schema=False)
def sertifikat_ca():
    """Sertifikat CA lokal (bagian publiknya saja), untuk dipasang di HP/perangkat lain supaya HTTPS-nya dipercaya."""
    ca = tls.ca_aktif(STORAGE_DIR / "tls")
    if not ca:
        raise HTTPException(404, "Sertifikat CA belum dibuat; jalankan python run.py")
    return FileResponse(ca, media_type="application/x-x509-ca-cert", filename="bookshelf-ca.crt")


@app.get("/", include_in_schema=False)
def home(request: Request, buku: str | None = None, seri: str | None = None):
    # ?buku= yang bukan angka (tautan rusak) tetap membuka beranda, bukan pesan galat JSON
    nomor = int(buku) if buku and re.fullmatch(r"-?\d{1,9}", buku) else None
    return render_page("index.html", request, buku=nomor, seri=seri)


@app.get("/masuk", include_in_schema=False)
def halaman_masuk(request: Request, lanjut: str = "/"):
    tujuan = gerbang.tujuan_aman(lanjut)
    # sudah masuk: langsung ke tujuan
    if gerbang.pengguna(request) not in (None, "terlalu-sering"):
        return RedirectResponse(tujuan, status_code=303)
    # tautan /baca/12 yang dibagikan tetap menampilkan pratinjau (Open Graph) buku itu
    m = re.match(r"^/baca/(\d+)", tujuan)
    resp = render_page("masuk.html", request, **({"buku": int(m.group(1)), "membaca": True} if m else {}))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    # di akar situs supaya cakupannya seluruh aplikasi (/ dan /baca/...)
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.get("/api/health", tags=["lain"])
def health():
    return {"status": "ok", "buku": len(app.state.search.books)}
