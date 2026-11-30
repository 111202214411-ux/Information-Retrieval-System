"""Uji tahap 2: pemeriksaan berkas, sampul, dan endpoint pembaca."""
import io
import zipfile
from pathlib import Path

import pytest
from bantu import KlienMasuk as TestClient
from PIL import Image

from app.config import COVER_DIR, DATA_DIR
from app.main import app
from app.services.ebook_service import EbookError, cbz_pages, detect_format, extract_cover

DEMO = DATA_DIR / "demo"


def book_id(c, judul):
    return next(b["id"] for b in c.get("/api/books").json()["results"] if b["judul"] == judul)


# ---------------------------------------------------------------- EbookService
@pytest.mark.parametrize("name, fmt", [
    ("surat-dari-kota-hujan.epub", "epub"),
    ("catatan-dari-bukit-kapur.pdf", "pdf"),
    ("penjaga-menara-angin-1.cbz", "cbz"),
])
def test_format_dikenali_dari_isi(name, fmt, tmp_path):
    # nama berkas sengaja dibuat menyesatkan: format tetap dikenali dari isinya
    src = tmp_path / "buku.txt"
    src.write_bytes((DEMO / name).read_bytes())
    assert detect_format(src) == fmt


def test_berkas_palsu_ditolak(tmp_path):
    bad = tmp_path / "palsu.epub"
    bad.write_bytes(b"bukan ebook")
    with pytest.raises(EbookError):
        detect_format(bad)
    z = tmp_path / "kosong.cbz"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("catatan.txt", "tidak ada gambar")
    with pytest.raises(EbookError):
        detect_format(z)


def test_halaman_komik_urut_alami(tmp_path):
    z = tmp_path / "k.cbz"
    buf = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buf, "PNG")
    with zipfile.ZipFile(z, "w") as f:
        for n in ["10.png", "2.png", "1.png", "__MACOSX/1.png", ".DS_Store"]:
            f.writestr(n, buf.getvalue())
    assert cbz_pages(z) == ("1.png", "2.png", "10.png")


@pytest.mark.parametrize("name, fmt", [
    ("surat-dari-kota-hujan.epub", "epub"),
    ("catatan-dari-bukit-kapur.pdf", "pdf"),
    ("penjaga-menara-angin-2.cbz", "cbz"),
])
def test_sampul_diambil_dari_berkas(name, fmt):
    data = extract_cover(DEMO / name, fmt)
    img = Image.open(io.BytesIO(data))
    assert img.height > img.width  # sampul buku berbentuk tegak


# ---------------------------------------------------------------- API
def test_buku_contoh_bisa_dibaca_dan_punya_sampul():
    with TestClient(app) as c:
        b = c.get(f"/api/books/{book_id(c, 'Surat dari Kota Hujan')}").json()
        assert b["bisa_dibaca"] and b["format"] == "epub"
        assert c.get(b["sampul"]).headers["content-type"] == "image/jpeg"
        assert (COVER_DIR / f"{b['id']}.jpg").exists()


def test_berkas_hanya_untuk_buku_yang_boleh_dibaca():
    with TestClient(app) as c:
        katalog = book_id(c, "Bumi Manusia")
        assert c.get(f"/api/books/{katalog}/file").status_code == 403
        assert c.get(f"/api/books/{katalog}/manifest").status_code == 403
        r = c.get(f"/baca/{katalog}", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == f"/?buku={katalog}"

        boleh = book_id(c, "Catatan dari Bukit Kapur")
        r = c.get(f"/api/books/{boleh}/file")
        assert r.status_code == 200 and r.content.startswith(b"%PDF-")
        assert c.get(f"/baca/{boleh}").headers["content-type"].startswith("text/html")


def test_manifest_dan_halaman_komik():
    with TestClient(app) as c:
        j1, j2 = book_id(c, "Penjaga Menara Angin 1"), book_id(c, "Penjaga Menara Angin 2")
        m = c.get(f"/api/books/{j1}/manifest").json()
        assert m["format"] == "cbz" and m["arah_baca"] == "rtl"
        assert m["halaman"] == len(m["gambar"]) == 7
        assert m["berikutnya"]["id"] == j2 and m["sebelumnya"] is None
        page = c.get(m["gambar"][1])
        assert page.headers["content-type"] == "image/jpeg"
        assert c.get(f"/api/books/{j1}/pages/99").status_code == 404
        assert c.get(f"/api/books/{book_id(c, 'Surat dari Kota Hujan')}/pages/1").status_code == 400


def test_halaman_seri():
    with TestClient(app) as c:
        s = c.get("/api/series/penjaga-menara-angin").json()
        assert [b["nomor_seri"] for b in s["buku"]] == [1, 2]
        assert s["bisa_dibaca"] == 2
        lp = c.get("/api/series/tetralogi-laskar-pelangi").json()
        assert [b["nomor_seri"] for b in lp["buku"]] == sorted(b["nomor_seri"] for b in lp["buku"])
        assert c.get("/api/series/tidak-ada").status_code == 404


def test_semua_genre_punya_contoh_yang_bisa_dibaca():
    with TestClient(app) as c:
        rows = c.get("/api/books").json()["results"]
        daftar = c.get("/api/genres").json()
        # sembilan genre awal masing-masing punya contoh yang bisa dibaca sebagai genre utamanya
        awal = {"Fantasi", "Romansa", "Misteri", "Horor", "Aksi & petualangan", "Fiksi ilmiah", "Komedi",
                "Drama & keseharian", "Sejarah"}
        bisa = {b["genre"] for b in rows if b["bisa_dibaca"]}
        assert awal <= bisa
        # semua genre (termasuk yang baru) punya minimal satu buku di katalog
        assert all(g["jumlah"] >= 1 for g in daftar), [g["nama"] for g in daftar if not g["jumlah"]]
        arah = {b["arah_baca"] for b in rows if b["bisa_dibaca"] and b["format"] == "cbz"}
        assert arah == {"ltr", "rtl", "gulir"}


def test_sampul_tim_bookshelf_dari_folder_sampul_dan_url_berversi():
    with TestClient(app) as c:
        b = c.get(f"/api/books/{book_id(c, 'Kurir Sepeda dari Kotagede')}").json()
        assert "?v=" in b["sampul"]
        img = Image.open(io.BytesIO(c.get(b["sampul"]).content))
        # sampul diambil dari data/demo/sampul (2:3), bukan hasil render halaman PDF (A5)
        assert abs(img.width / img.height - 2 / 3) < 0.01


def test_katalog_dimuat_ulang_bila_sampul_berubah(tmp_path, monkeypatch):
    import json, shutil
    from sqlmodel import create_engine
    from app.services import seed as seedmod

    data = tmp_path / "data"
    (data / "demo" / "sampul").mkdir(parents=True)
    shutil.copy(DEMO / "sampul" / "robo-warung.jpg", data / "demo" / "sampul" / "robo-warung.jpg")
    (data / "books.json").write_text(json.dumps([{
        "judul": "Robo Warung", "pengarang": "Tim Bookshelf", "jenis": "komik", "genre": "Komedi",
        "sampul": "demo/sampul/robo-warung.jpg"}]))
    eng = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
    monkeypatch.setattr(seedmod, "FINGERPRINT_FILE", tmp_path / "sidik")
    assert seedmod.seed_if_changed(eng, data / "books.json") is True       # kosong -> diisi
    assert seedmod.seed_if_changed(eng, data / "books.json") is False      # tidak berubah
    Image.new("RGB", (600, 900), "red").save(data / "demo" / "sampul" / "robo-warung.jpg")
    assert seedmod.seed_if_changed(eng, data / "books.json") is True       # sampul diganti -> dimuat ulang


def test_alamat_berkas_dan_halaman_berversi():
    with TestClient(app) as c:
        m = c.get(f"/api/books/{book_id(c, 'Robo Warung')}/manifest").json()
        assert "?v=" in m["berkas"] and all("v=" in g for g in m["gambar"])
        assert c.get(m["gambar"][0]).headers["content-type"] == "image/jpeg"



def test_komik_punya_tata_letak_untuk_dua_arah():
    with TestClient(app) as c:
        for judul, asal, beda in [("Penjaga Menara Angin 1", "rtl", True), ("Robo Warung", "ltr", True),
                                  ("Pendekar Layang-Layang", "ltr", False)]:   # webtoon: satu kolom panel
            m = c.get(f"/api/books/{book_id(c, judul)}/manifest").json()
            assert set(m["tata_letak"]) == {"ltr", "rtl"}
            assert m["gambar"] == m["tata_letak"][asal]
            kiri = c.get(m["tata_letak"]["ltr"][1]).content
            kanan = c.get(m["tata_letak"]["rtl"][1]).content
            assert (kiri != kanan) is beda            # posisi panel berbeda, kecuali webtoon
            sampul_l = c.get(m["tata_letak"]["ltr"][0]).content
            assert sampul_l == c.get(m["tata_letak"]["rtl"][0]).content   # sampulnya sama
        assert c.get(f"/api/books/{book_id(c, 'Robo Warung')}/pages/1?arah=atas").status_code == 422


def test_cbz_biasa_tanpa_folder_arah(tmp_path):
    from app.services.ebook_service import cbz_layouts
    z = tmp_path / "biasa.cbz"
    buf = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buf, "PNG")
    with zipfile.ZipFile(z, "w") as f:
        for n in ["a/1.png", "a/2.png"]:
            f.writestr(n, buf.getvalue())
    assert cbz_layouts(z) == {"asli": ("a/1.png", "a/2.png")}


def test_berkas_tampilan_selalu_dicek_ulang():
    with TestClient(app) as c:
        for url in ["/", "/static/reader.js", "/static/script.js", "/static/style.css"]:
            assert c.get(url).headers["cache-control"] == "no-cache"
