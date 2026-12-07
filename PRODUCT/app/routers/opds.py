"""Katalog OPDS 1.2 (tahap 4).

Aplikasi pembaca ebook (KOReader, Thorium Reader, Moon+ Reader, Calibre, ...) bisa menambahkan
alamat  https://<server>:8443/opds  sebagai katalog untuk menelusuri, mencari, dan mengunduh buku.

- /opds                     umpan navigasi (akar)
- /opds/baca                buku yang bisa dibaca/diunduh (domain publik & berizin)
- /opds/semua, /opds/jenis/{novel|komik}, /opds/genre, /opds/genre/{nama}
- /opds/cari?q=...          pencarian judul/penulis (VSM), atau gambaran cerita bila tidak ada judul yang cocok
- /opds/opensearch.xml      deskripsi OpenSearch untuk kotak cari di aplikasi

Menelusuri katalog boleh tanpa akun (sama seperti beranda). Hanya buku yang boleh dibaca yang
punya tautan unduhan (acquisition), dan mengunduhnya wajib masuk: /opds/unduh/{id} meminta nama
pengguna + kata sandi akun lewat HTTP Basic (lihat app/gerbang.py), yang didukung aplikasi OPDS.
Buku katalog tetap tampil dengan sampul dan sinopsis.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote
from xml.sax.saxutils import escape

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response

from ..config import GENRE_LAMA, GENRE_NAMES, JENIS
from ..services import pantau
from ..services.ebook_service import MEDIA_TYPES

router = APIRouter(tags=["opds"])

NAV = "application/atom+xml;profile=opds-catalog;kind=navigation"
ACQ = "application/atom+xml;profile=opds-catalog;kind=acquisition"
PER_HALAMAN = 50
JUDUL_JENIS = {"novel": "Novel", "komik": "Komik"}


def _svc(request: Request):
    return request.app.state.search


def _base(request: Request) -> str:
    return str(request.base_url).rstrip("/")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _a(s) -> str:
    return escape(str(s), {'"': "&quot;"})


def _feed(request: Request, fid: str, title: str, entries: list[str], kind: str, self_path: str,
          extra_links: str = "") -> Response:
    base = _base(request)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/terms/"
      xmlns:opds="http://opds-spec.org/2010/catalog" xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <id>urn:bookshelf:{_a(fid)}</id>
  <title>{escape(title)}</title>
  <updated>{_now()}</updated>
  <author><name>Bookshelf</name><uri>{_a(base)}/</uri></author>
  <icon>{_a(base)}/static/icons/icon-192.png</icon>
  <link rel="self" href="{_a(base + self_path)}" type="{kind}"/>
  <link rel="start" href="{_a(base)}/opds" type="{NAV}"/>
  <link rel="search" href="{_a(base)}/opds/opensearch.xml" type="application/opensearchdescription+xml"/>
  <link rel="search" href="{_a(base)}/opds/cari?q={{searchTerms}}" type="{ACQ}"/>
{extra_links}{"".join(entries)}
</feed>"""
    return Response(xml, media_type=f"{kind};charset=utf-8")


def _nav_entry(request: Request, eid: str, title: str, path: str, content: str, kind: str = ACQ) -> str:
    return f"""
  <entry>
    <title>{escape(title)}</title>
    <id>urn:bookshelf:{_a(eid)}</id>
    <updated>{_now()}</updated>
    <content type="text">{escape(content)}</content>
    <link rel="subsection" href="{_a(_base(request) + path)}" type="{kind}"/>
  </entry>"""


def _book_entry(request: Request, b: dict) -> str:
    base = _base(request)
    authors = "".join(f"<author><name>{escape(p['nama'])}</name></author>" for p in b["penulis"]) \
        or f"<author><name>{escape(b['pengarang'])}</name></author>"
    cats = "".join(f'<category term="{_a(g)}" label="{_a(g)}"/>' for g in [b["genre"], *b["genre_tambahan"], *b.get("subgenre", [])] if g)
    links = [f'<link rel="alternate" href="{_a(base)}/?buku={b["id"]}" type="text/html" title="Detail buku"/>']
    if b.get("sampul"):
        img = base + b["sampul"]
        links += [f'<link rel="http://opds-spec.org/image" href="{_a(img)}" type="image/jpeg"/>',
                  f'<link rel="http://opds-spec.org/image/thumbnail" href="{_a(img)}" type="image/jpeg"/>']
    if b["bisa_dibaca"] and b["format"] in MEDIA_TYPES:
        links.append(f'<link rel="http://opds-spec.org/acquisition" '
                     f'href="{_a(base)}/opds/unduh/{b["id"]}" type="{MEDIA_TYPES[b["format"]]}"/>')
    ringkas = b.get("sinopsis") or ""
    if b.get("tidak_lengkap") and b.get("keterangan_isi"):
        ringkas = f"[Belum lengkap] {b['keterangan_isi']}\n\n{ringkas}"
    meta = []
    if b.get("tahun"):
        meta.append(f"<dc:issued>{b['tahun']}</dc:issued>")
    if b.get("penerbit"):
        meta.append(f"<dc:publisher>{escape(b['penerbit'])}</dc:publisher>")
    return f"""
  <entry>
    <title>{escape(b['judul'])}</title>
    <id>urn:bookshelf:buku:{b['id']}</id>
    <updated>{_now()}</updated>
    {authors}
    <dc:language>id</dc:language>{"".join(meta)}
    {cats}
    <summary type="text">{escape(ringkas)}</summary>
    {"".join(links)}
  </entry>"""


def _acq(request: Request, fid: str, title: str, rows: list[dict], path: str, halaman: int) -> Response:
    total = len(rows)
    start = (halaman - 1) * PER_HALAMAN
    page = rows[start:start + PER_HALAMAN]
    if halaman > 1 and not page:
        raise HTTPException(404, "Halaman katalog ini tidak ditemukan.")
    sep = "&" if "?" in path else "?"
    links = (f'  <opensearch:totalResults>{total}</opensearch:totalResults>\n'
             f'  <opensearch:itemsPerPage>{PER_HALAMAN}</opensearch:itemsPerPage>\n')
    if start + PER_HALAMAN < total:
        links += f'  <link rel="next" href="{_a(_base(request) + path + sep)}halaman={halaman + 1}" type="{ACQ}"/>\n'
    if halaman > 1:
        links += f'  <link rel="previous" href="{_a(_base(request) + path + sep)}halaman={halaman - 1}" type="{ACQ}"/>\n'
    self_path = path if halaman == 1 else f"{path}{sep}halaman={halaman}"
    return _feed(request, fid, title, [_book_entry(request, b) for b in page], ACQ, self_path, links)


@router.get("/opds", summary="Akar katalog OPDS")
def akar(request: Request):
    svc = _svc(request)
    n_baca = sum(b["bisa_dibaca"] for b in svc.books)
    entries = [
        _nav_entry(request, "baca", "Bisa dibaca gratis", "/opds/baca",
                   f"{n_baca} buku domain publik dan berizin yang bisa diunduh."),
        _nav_entry(request, "semua", "Semua buku", "/opds/semua", f"{len(svc.books)} buku, A–Z."),
        *[_nav_entry(request, f"jenis:{j}", JUDUL_JENIS[j], f"/opds/jenis/{j}",
                     f"{sum(b['jenis'] == j for b in svc.books)} {j}.") for j in JENIS],
        _nav_entry(request, "genre", "Menurut genre", "/opds/genre", "Fantasi, romansa, misteri, dan lainnya.", NAV),
    ]
    return _feed(request, "akar", "Bookshelf", entries, NAV, "/opds")


@router.get("/opds/baca", summary="Buku yang bisa diunduh")
def bisa_dibaca(request: Request, halaman: int = Query(1, ge=1)):
    rows = [b for b in _svc(request).list_books() if b["bisa_dibaca"]]
    return _acq(request, "baca", "Bisa dibaca gratis", rows, "/opds/baca", halaman)


@router.get("/opds/semua", summary="Semua buku")
def semua(request: Request, halaman: int = Query(1, ge=1)):
    return _acq(request, "semua", "Semua buku", _svc(request).list_books(), "/opds/semua", halaman)


@router.get("/opds/jenis/{jenis}", summary="Novel atau komik")
def per_jenis(request: Request, jenis: str, halaman: int = Query(1, ge=1)):
    if jenis not in JENIS:
        raise HTTPException(404, "Jenis buku ini tidak dikenali.")
    return _acq(request, f"jenis:{jenis}", JUDUL_JENIS[jenis], _svc(request).list_books(jenis=jenis),
                f"/opds/jenis/{jenis}", halaman)


@router.get("/opds/genre", summary="Daftar genre")
def daftar_genre(request: Request):
    entries = [_nav_entry(request, f"genre:{g['nama']}", g["nama"], f"/opds/genre/{quote(g['nama'])}",
                          f"{g['deskripsi']} · {g['jumlah']} buku")
               for g in _svc(request).genres() if g["jumlah"]]
    return _feed(request, "genre", "Menurut genre", entries, NAV, "/opds/genre")


@router.get("/opds/genre/{nama}", summary="Buku per genre")
def per_genre(request: Request, nama: str, halaman: int = Query(1, ge=1)):
    nama = GENRE_LAMA.get(nama, nama)
    if nama not in GENRE_NAMES:
        raise HTTPException(404, "Genre ini tidak dikenali.")
    return _acq(request, f"genre:{nama}", nama, _svc(request).list_books(genre=nama),
                f"/opds/genre/{quote(nama)}", halaman)


@router.get("/opds/cari", summary="Cari di katalog OPDS")
def cari(request: Request, q: str = Query("", max_length=200), halaman: int = Query(1, ge=1)):
    svc = _svc(request)
    q = q.strip()
    rows = svc.search(q)["results"] if q else []
    judul = f"Hasil pencarian: {q}"
    if q and not rows:
        # tidak ada judul/penulis yang cocok: coba cari dari gambaran cerita
        rows = svc.story_search(q)["results"]
        judul = f"Cerita yang mirip: {q}"
    return _acq(request, f"cari:{q}", judul, rows, f"/opds/cari?q={quote(q)}", halaman)


@router.get("/opds/opensearch.xml", summary="Deskripsi OpenSearch")
def opensearch(request: Request):
    base = _base(request)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
  <ShortName>Bookshelf</ShortName>
  <Description>Cari novel dan komik di Bookshelf (judul, penulis, atau gambaran cerita).</Description>
  <InputEncoding>UTF-8</InputEncoding>
  <OutputEncoding>UTF-8</OutputEncoding>
  <Language>id</Language>
  <Url type="{ACQ}" template="{_a(base)}/opds/cari?q={{searchTerms}}"/>
</OpenSearchDescription>"""
    return Response(xml, media_type="application/opensearchdescription+xml; charset=utf-8")


@router.get("/opds/unduh/{book_id}", summary="Unduh buku (wajib masuk, HTTP Basic)")
def unduh(request: Request, book_id: int):
    svc = _svc(request)
    b = svc.by_id.get(book_id)
    path = svc.file_path(book_id)
    if not b or not path:
        raise HTTPException(404, "Maaf, buku ini tidak bisa diunduh.")
    pantau.catat("unduh_opds", str(book_id))
    nama = f"{b['slug']}.{b['format']}"
    return FileResponse(path, media_type=MEDIA_TYPES[b["format"]], filename=nama,
                        headers={"Cache-Control": "private, no-store"})
