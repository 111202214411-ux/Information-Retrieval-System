"""Tahap 4: akun, sinkronisasi, OPDS."""
import uuid
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.akun import cek_sandi, hash_sandi
from bantu import UJI, KlienMasuk

ATOM = "{http://www.w3.org/2005/Atom}"


@pytest.fixture(autouse=True)
def bersihkan_pembatas():
    from app.routers import akun
    akun._GAGAL.clear()
    yield
    akun._GAGAL.clear()


def nama():
    return "uji_" + uuid.uuid4().hex[:8]


def daftar(c, username=None, sandi="rahasia123"):
    username = username or nama()
    r = c.post("/api/akun/daftar", json={"username": username, "email": f"{username}@contoh.id", "sandi": sandi, "nama": "Pembaca Uji"})
    assert r.status_code == 201, r.text
    return username


# ------------------------------------------------------------------ akun

def test_hash_sandi():
    h = hash_sandi("kata sandi panjang")
    assert h.startswith("scrypt$") and "kata" not in h
    assert cek_sandi("kata sandi panjang", h)
    assert not cek_sandi("salah", h)
    assert hash_sandi("x" * 8) != hash_sandi("x" * 8)          # garam acak


def test_daftar_masuk_keluar():
    with TestClient(app) as c:
        assert c.get("/api/akun/saya").json() == {"masuk": False}
        u = daftar(c)
        saya = c.get("/api/akun/saya").json()
        assert saya["masuk"] and saya["username"] == u and saya["nama"] == "Pembaca Uji"
        assert c.cookies.get("bookshelf_sesi")
        c.post("/api/akun/keluar")
        assert c.get("/api/akun/saya").json() == {"masuk": False}
        r = c.post("/api/akun/masuk", json={"username": u.upper(), "sandi": "rahasia123"})
        assert r.status_code == 200 and c.get("/api/akun/saya").json()["masuk"]


def test_cookie_httponly_dan_samesite():
    with TestClient(app) as c:
        u = nama()
        r = c.post("/api/akun/daftar", json={"username": u, "email": f"{u}@contoh.id", "sandi": "rahasia123"})
        cookie = r.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie


def test_validasi_daftar():
    with TestClient(app) as c:
        assert c.post("/api/akun/daftar", json={"username": "ab", "email": "ab@contoh.id", "sandi": "rahasia123"}).status_code == 422
        assert c.post("/api/akun/daftar", json={"username": nama(), "email": "x@contoh.id", "sandi": "pendek"}).status_code == 422
        assert c.post("/api/akun/daftar", json={"username": nama(), "email": "bukan-email", "sandi": "rahasia123"}).status_code == 422
        assert c.post("/api/akun/daftar", json={"username": nama(), "sandi": "rahasia123"}).status_code == 422    # email wajib
        u = daftar(c)
        assert c.post("/api/akun/daftar", json={"username": u, "email": "lain@contoh.id", "sandi": "rahasia123"}).status_code == 409
        # email yang sama tidak boleh dipakai dua akun (huruf besar/kecil dianggap sama)
        r = c.post("/api/akun/daftar", json={"username": nama(), "email": f"{u.upper()}@Contoh.id", "sandi": "rahasia123"})
        assert r.status_code == 409 and "Email" in r.json()["detail"]


def test_sandi_salah_dan_pembatasan():
    with TestClient(app) as c:
        u = daftar(c)
        c.post("/api/akun/keluar")
        codes = [c.post("/api/akun/masuk", json={"username": u, "sandi": "salah-salah"}).status_code for _ in range(11)]
        assert codes[0] == 401 and codes[-1] == 429


def test_hanya_json():
    """Formulir dari situs lain tidak bisa memakai sesi pembaca (CSRF)."""
    with TestClient(app) as c:
        daftar(c)
        r = c.post("/api/sinkron", data={"sejak": "0"})
        assert r.status_code in (415, 422)


def test_sinkron_wajib_masuk():
    with TestClient(app) as c:
        assert c.post("/api/sinkron", json={"sejak": 0, "data": []}).status_code == 401


# ------------------------------------------------------------------ sinkronisasi

def test_sinkron_antar_perangkat_dan_yang_terbaru_menang():
    with TestClient(app) as hp, TestClient(app) as laptop:
        u = daftar(hp)
        laptop.post("/api/akun/masuk", json={"username": u, "sandi": "rahasia123"})

        r = hp.post("/api/sinkron", json={"sejak": 0, "data": [
            {"jenis": "rak", "kunci": "17", "isi": {"status": "sedang"}, "t": 1000},
            {"jenis": "progres", "kunci": "17", "isi": {"pos": "epubcfi(/6/4!/4/2)", "persen": 0.1}, "t": 1000},
            {"jenis": "sorotan", "kunci": "s1", "isi": {"buku": 17, "cfi": "epubcfi(/6/6!/4/2,/1:0,/1:20)",
                                                         "teks": "Hari yang panas", "warna": "kuning"}, "t": 1000},
        ]}).json()
        hp_sejak = r["sekarang"]

        r = laptop.post("/api/sinkron", json={"sejak": 0, "data": []}).json()
        got = {(d["jenis"], d["kunci"]): d for d in r["data"]}
        assert got[("rak", "17")]["isi"] == {"status": "sedang"}
        assert got[("sorotan", "s1")]["isi"]["teks"] == "Hari yang panas"
        laptop_sejak = r["sekarang"]

        # laptop: buku selesai dan sorotan dihapus (lebih baru)
        laptop.post("/api/sinkron", json={"sejak": laptop_sejak, "data": [
            {"jenis": "rak", "kunci": "17", "isi": {"status": "selesai"}, "t": 2000},
            {"jenis": "sorotan", "kunci": "s1", "isi": None, "t": 2000},
        ]})
        # hp: perubahan lama (t lebih kecil) tidak menimpa
        r = hp.post("/api/sinkron", json={"sejak": hp_sejak, "data": [
            {"jenis": "rak", "kunci": "17", "isi": {"status": "ingin"}, "t": 1500},
        ]}).json()
        got = {(d["jenis"], d["kunci"]): d for d in r["data"]}
        assert got[("rak", "17")]["isi"] == {"status": "selesai"}
        assert got[("sorotan", "s1")]["isi"] is None              # penghapusan ikut tersinkron

        # sinkron berikutnya tanpa perubahan: tidak ada data lama yang dikirim ulang
        r2 = hp.post("/api/sinkron", json={"sejak": r["sekarang"] + 1, "data": []}).json()
        assert r2["data"] == []


def test_data_akun_terpisah():
    with TestClient(app) as a, TestClient(app) as b:
        daftar(a)
        daftar(b)
        a.post("/api/sinkron", json={"sejak": 0, "data": [{"jenis": "rak", "kunci": "3", "isi": {"status": "ingin"}, "t": 5}]})
        assert b.post("/api/sinkron", json={"sejak": 0, "data": []}).json()["data"] == []


def test_sinkron_menolak_jenis_asing_dan_data_besar():
    with TestClient(app) as c:
        daftar(c)
        assert c.post("/api/sinkron", json={"data": [{"jenis": "rahasia", "kunci": "1", "isi": {}, "t": 1}]}).status_code == 422
        besar = {"catatan": "x" * 30_000}
        assert c.post("/api/sinkron", json={"data": [{"jenis": "sorotan", "kunci": "1", "isi": besar, "t": 1}]}).status_code == 413


def test_ekspor_ganti_sandi_hapus_akun():
    with TestClient(app) as c, TestClient(app) as lain:
        u = daftar(c)
        lain.post("/api/akun/masuk", json={"username": u, "sandi": "rahasia123"})
        c.post("/api/sinkron", json={"data": [{"jenis": "penanda", "kunci": "p1", "isi": {"buku": 1, "pos": 3}, "t": 9}]})
        e = c.get("/api/akun/ekspor")
        assert e.json()["penanda"]["p1"]["pos"] == 3 and "attachment" in e.headers["content-disposition"]

        assert c.post("/api/akun/ganti-sandi", json={"lama": "salah123", "baru": "sandibaru99"}).status_code == 401
        assert c.post("/api/akun/ganti-sandi", json={"lama": "rahasia123", "baru": "sandibaru99"}).status_code == 200
        assert c.get("/api/akun/saya").json()["masuk"]
        assert lain.get("/api/akun/saya").json() == {"masuk": False}   # sesi perangkat lain diputus

        assert c.post("/api/akun/hapus", json={"sandi": "rahasia123"}).status_code == 401
        assert c.post("/api/akun/hapus", json={"sandi": "sandibaru99"}).status_code == 200
        assert c.post("/api/akun/masuk", json={"username": u, "sandi": "sandibaru99"}).status_code == 401


# ------------------------------------------------------------------ OPDS

def parse(r):
    assert r.status_code == 200, r.text
    assert "application/atom+xml" in r.headers["content-type"]
    return ET.fromstring(r.content)


def test_opds_akar_dan_navigasi():
    with KlienMasuk(app) as c:
        feed = parse(c.get("/opds"))
        titles = [e.find(ATOM + "title").text for e in feed.findall(ATOM + "entry")]
        assert "Bisa dibaca gratis" in titles and "Menurut genre" in titles
        assert any(l.get("rel") == "search" for l in feed.findall(ATOM + "link"))
        genre = parse(c.get("/opds/genre"))
        assert genre.findall(ATOM + "entry")


def test_opds_bisa_dibaca_punya_tautan_unduh():
    with KlienMasuk(app) as c:
        feed = parse(c.get("/opds/baca"))
        entries = feed.findall(ATOM + "entry")
        assert entries
        judul = {e.find(ATOM + "title").text: e for e in entries}
        azab = judul["Azab dan Sengsara"]
        acq = [l for l in azab.findall(ATOM + "link") if l.get("rel") == "http://opds-spec.org/acquisition"]
        assert acq and acq[0].get("type") == "application/epub+zip"
        assert c.get(acq[0].get("href").replace("https://testserver", "")).status_code == 200


def test_opds_buku_katalog_tanpa_unduhan():
    with KlienMasuk(app) as c:
        feed = parse(c.get("/opds/semua", params={"halaman": 1}))
        for e in feed.findall(ATOM + "entry"):
            if e.find(ATOM + "title").text == "Bumi Manusia":
                assert not [l for l in e.findall(ATOM + "link") if "acquisition" in (l.get("rel") or "")]
                break
        else:
            raise AssertionError("Bumi Manusia tidak ada di /opds/semua")


def test_opds_cari_judul_dan_cerita():
    with KlienMasuk(app) as c:
        feed = parse(c.get("/opds/cari", params={"q": "azab"}))
        assert feed.find(ATOM + "entry/" + ATOM + "title").text == "Azab dan Sengsara"
        cerita = parse(c.get("/opds/cari", params={"q": "ninja yang ingin menjadi hokage"}))
        assert "Cerita yang mirip" in cerita.find(ATOM + "title").text
        assert cerita.findall(ATOM + "entry")
        osd = c.get("/opds/opensearch.xml")
        assert "{searchTerms}" in osd.text


def test_opds_genre_tidak_dikenal():
    with KlienMasuk(app) as c:
        assert c.get("/opds/genre/Tidak Ada").status_code == 404
        assert c.get("/opds/jenis/majalah").status_code == 404


# ------------------------------------------------------------------ tamu vs masuk

def test_tamu_boleh_menjelajah_katalog():
    with TestClient(app) as c:
        for path in ("/", "/?buku=17", "/?seri=x", "/opds", "/opds/baca", "/opds/genre", "/opds/opensearch.xml"):
            assert c.get(path).status_code == 200, path
        assert 'id="judulMasuk"' not in c.get("/").text
        assert c.get("/api/books").status_code == 200
        assert c.get("/api/books/17").json()["judul"] == "Azab dan Sengsara"
        assert c.get("/api/search", params={"q": "azab"}).json()["results"]
        assert c.get("/api/cari-cerita", params={"q": "ninja ingin menjadi hokage"}).json()["results"]
        assert c.get("/api/genres").status_code == 200
        assert c.get("/api/books/17/mirip").status_code == 200
        assert c.get("/api/books/17/cover").status_code in (200, 404)
        assert c.get("/api/akun/saya").json() == {"masuk": False}
        assert c.get("/masuk").status_code == 200


def test_tamu_tidak_bisa_membaca_dan_menyimpan():
    with TestClient(app) as c:
        r = c.get("/baca/17", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/masuk?lanjut=/baca/17"
        for path in ("/api/books/17/file", "/api/books/17/manifest", "/api/books/38/pages/1", "/api/rekomendasi"):
            assert c.get(path).status_code == 401, path
        assert c.post("/api/sinkron", json={"data": []}).status_code == 401
        # halaman masuk untuk tautan /baca tetap membawa pratinjau buku itu
        r = c.get("/masuk", params={"lanjut": "/baca/17"})
        assert 'property="og:title"' in r.text and "Azab dan Sengsara" in r.text
        assert r.headers["cache-control"] == "no-store"


def test_setelah_masuk_bisa_membaca_dan_masuk_mengalihkan():
    with KlienMasuk(app) as c:
        assert c.get("/baca/17").status_code == 200
        assert c.get("/api/books/17/manifest").status_code == 200
        assert c.get("/api/books/17/file").status_code == 200
        r = c.get("/masuk", params={"lanjut": "/baca/17"}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/baca/17"
        r = c.get("/masuk", params={"lanjut": "//situs-lain.com"}, follow_redirects=False)
        assert r.headers["location"] == "/"


def test_opds_menelusuri_bebas_mengunduh_minta_sandi():
    with KlienMasuk(app):
        pass                                          # pastikan akun uji ada
    with TestClient(app) as c:
        feed = parse(c.get("/opds/baca"))
        azab = {e.find(ATOM + "title").text: e for e in feed.findall(ATOM + "entry")}["Azab dan Sengsara"]
        href = [l.get("href") for l in azab.findall(ATOM + "link") if l.get("rel", "").startswith("http://opds-spec.org/acquisition")][0]
        path = href.replace("https://testserver", "")
        assert path == "/opds/unduh/17"
        r = c.get(path)
        assert r.status_code == 401 and r.headers["www-authenticate"].startswith("Basic")
        assert c.get(path, auth=(UJI["username"], "salah-salah")).status_code == 401
        r = c.get(path, auth=(UJI["username"], UJI["sandi"]))
        assert r.status_code == 200 and r.headers["content-type"] == "application/epub+zip"
        assert "azab-dan-sengsara.epub" in r.headers["content-disposition"]
