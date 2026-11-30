"""Uji tahap 3: halaman admin, unggahan, dan buku admin yang bertahan saat katalog dimuat ulang."""
from bantu import KlienMasuk as TestClient
from sqlmodel import Session

from app.config import ADMIN_ID_START, BOOKS_JSON, DATA_DIR
from app.db import engine
from app.main import app
from app.routers.admin import admin_token
from app.services.ebook_service import read_lampiran
from app.services.seed import seed

DEMO = DATA_DIR / "demo"


def H():
    return {"X-Admin-Token": admin_token()}


def test_token_wajib():
    with TestClient(app) as c:
        assert c.get("/api/admin/cek").status_code == 401
        assert c.get("/api/admin/cek", headers={"X-Admin-Token": "salah"}).status_code == 401
        assert c.get("/api/admin/cek", headers=H()).json()["ok"]
        assert c.get("/admin").headers["content-type"].startswith("text/html")


def test_tambah_buku_dengan_berkas_lalu_hapus():
    with TestClient(app) as c:
        with open(DEMO / "surat-dari-kota-hujan.epub", "rb") as f:
            r = c.post("/api/admin/books", headers=H(), data={
                "judul": "Hikayat Uji Coba", "pengarang": "Penulis Uji; Ilustrator Uji", "jenis": "novel",
                "genre": "Fantasi", "genre_tambahan": "Komedi", "sinopsis": "Seekor kancil menipu buaya di sungai.",
                "kata_kunci": "kancil, buaya", "hak_akses": "izin", "suasana": "Lucu, Hangat, Asal",
            }, files={"berkas": ("apa-saja.bin", f, "application/octet-stream")})
        assert r.status_code == 201, r.text
        b = r.json()
        assert b["id"] >= ADMIN_ID_START and b["sumber"] == "admin" and b["format"] == "epub" and b["bisa_dibaca"]
        full = c.get(f"/api/books/{b['id']}").json()
        assert full["suasana"] == ["Hangat", "Lucu"]          # nilai tak dikenal dibuang
        assert full["sampul"]                                 # sampul diambil dari EPUB
        # langsung bisa dicari, termasuk dari cerita
        assert c.get("/api/search", params={"q": "hikayat"}).json()["results"][0]["id"] == b["id"]
        assert c.get("/api/cari-cerita", params={"q": "kancil menipu buaya"}).json()["results"][0]["id"] == b["id"]
        assert c.get(f"/api/books/{b['id']}/manifest").status_code == 200

        # bertahan saat katalog dimuat ulang dari books.json
        with Session(engine) as s:
            seed(s, BOOKS_JSON)
        c.app.state.search.rebuild()
        assert c.get(f"/api/books/{b['id']}").status_code == 200
        assert c.get("/api/books/1").json()["judul"] == "Laskar Pelangi"   # id buku JSON tetap

        assert c.delete(f"/api/books/{b['id']}", headers=H()).status_code in (404, 405)  # bukan rute publik
        assert c.delete(f"/api/admin/books/{b['id']}", headers=H()).json()["ok"]
        assert c.get(f"/api/books/{b['id']}").status_code == 404
        assert not c.get("/api/authors/penulis-uji").status_code == 200


def test_berkas_buku_json_bertahan_saat_seed_ulang():
    with TestClient(app) as c:
        bid = next(b["id"] for b in c.get("/api/books").json()["results"] if b["judul"] == "Student Hidjo")
        with open(DEMO / "catatan-dari-bukit-kapur.pdf", "rb") as f:
            r = c.post(f"/api/admin/books/{bid}/berkas", headers=H(), data={"hak_akses": "domain_publik"},
                       files={"berkas": ("x.pdf", f, "application/pdf")})
        assert r.json()["bisa_dibaca"]
        assert "student-hijo" in read_lampiran() or any("hidjo" in k or "hijo" in k for k in read_lampiran())
        with Session(engine) as s:
            seed(s, BOOKS_JSON)
        c.app.state.search.rebuild()
        assert c.get(f"/api/books/{bid}").json()["bisa_dibaca"]


def test_validasi_unggahan():
    with TestClient(app) as c:
        r = c.post("/api/admin/books", headers=H(), data={"judul": "X", "pengarang": "Y", "genre": "Bukan"})
        assert r.status_code == 422
        r = c.post("/api/admin/books", headers=H(), data={"judul": "X", "pengarang": "Y", "genre": "Fantasi"},
                   files={"berkas": ("x.epub", b"bukan ebook", "application/epub+zip")})
        assert r.status_code == 422
        assert c.get("/api/search", params={"q": "X"}).json()["total"] == 0 or \
            all(b["judul"] != "X" for b in c.get("/api/search", params={"q": "X"}).json()["results"])
        json_book = c.get("/api/books/1").json()["id"]
        assert c.delete(f"/api/admin/books/{json_book}", headers=H()).status_code == 409
