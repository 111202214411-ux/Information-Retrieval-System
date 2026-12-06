"""Gerbang akun: menjelajah katalog bebas, fitur lainnya wajib masuk.

Tanpa masuk (tamu) boleh: beranda, cari judul/penulis, cari dari cerita, genre, suasana, seri,
detail buku, sampul, dan katalog OPDS (menelusuri saja).

Wajib masuk:
- membaca: halaman /baca/{id}, berkas buku, manifest, halaman komik;
- rekomendasi dari Rak Saya, sinkronisasi (Rak Saya, posisi baca, sorotan, penanda), data akun;
- mengunduh dari aplikasi OPDS (/opds/unduh/{id}).

Cara masuk yang diterima:
- cookie sesi (browser), dari /api/akun/masuk atau /api/akun/daftar;
- HTTP Basic (nama pengguna + kata sandi akun), untuk aplikasi OPDS seperti KOReader dan Thorium.

Tamu yang membuka halaman wajib masuk dialihkan ke /masuk?lanjut=<alamat tadi>; API membalas 401;
unduhan OPDS membalas 401 + WWW-Authenticate supaya aplikasi meminta nama pengguna dan sandi.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlmodel import Session

from .db import engine
from .services import akun as A

WAJIB = [
    re.compile(r"^/baca/\d+$"),                                   # halaman pembaca
    re.compile(r"^/api/books/\d+/(file|manifest|lokasi|pages/\d+)$"),    # isi buku
    re.compile(r"^/api/rekomendasi$"),
    re.compile(r"^/api/sinkron$"),
    re.compile(r"^/opds/unduh/\d+$"),
]


def wajib(path: str) -> bool:
    return any(p.match(path) for p in WAJIB)


def pengguna(request: Request):
    """User yang sedang masuk (cookie sesi atau HTTP Basic), None, atau "terlalu-sering"."""
    with Session(engine) as s:
        u = A.user_dari_token(s, request.cookies.get(A.COOKIE))
        if u:
            return u
        auth = request.headers.get("authorization")
        if auth and auth.lower().startswith("basic "):
            from .routers.akun import _catat_gagal, _terlalu_sering   # pembatas percobaan yang sama
            ip = request.client.host if request.client else "?"
            if _terlalu_sering(f"ip:{ip}"):
                return "terlalu-sering"
            u = A.user_dari_basic(s, auth)
            if not u:
                _catat_gagal(f"ip:{ip}")
            return u
    return None


def tujuan_aman(lanjut: str | None) -> str:
    """Hanya alamat di situs ini (bukan //situs-lain atau http://...)."""
    lanjut = lanjut or "/"
    # browser membuang tab/baris baru dari alamat, jadi "/\t/situs-lain" menjadi "//situs-lain": tolak
    # semua karakter kendali dan garis miring terbalik
    if re.search(r"[\x00-\x1f\x7f\\]", lanjut):
        return "/"
    return lanjut if lanjut.startswith("/") and not lanjut.startswith("//") else "/"


async def periksa(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS" or not wajib(path):
        return await call_next(request)
    u = pengguna(request)
    if u == "terlalu-sering":
        return JSONResponse({"detail": "Terlalu banyak percobaan. Demi keamanan akun Anda, tunggu beberapa menit lalu coba lagi."}, status_code=429)
    if u:
        request.state.user = u
        return await call_next(request)
    if path.startswith("/opds/"):
        return Response("Masuk dengan akun Bookshelf (nama pengguna dan kata sandi) untuk mengunduh.", status_code=401,
                        headers={"WWW-Authenticate": 'Basic realm="Bookshelf", charset="UTF-8"'},
                        media_type="text/plain; charset=utf-8")
    if path.startswith("/api/"):
        return JSONResponse({"detail": "Silakan masuk ke akun Anda terlebih dahulu."}, status_code=401)
    lanjut = path + (f"?{request.url.query}" if request.url.query else "")
    return RedirectResponse(f"/masuk?lanjut={quote(lanjut, safe='/')}", status_code=303)
