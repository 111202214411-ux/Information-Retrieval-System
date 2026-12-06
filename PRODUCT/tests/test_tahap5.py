"""Tahap lanjutan: lupa kata sandi, lokasi halaman bersama, pencarian cerita (pintu ajaib)."""
import json
import re
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(autouse=True)
def bersihkan_pembatas():
    from app.routers import akun
    akun._GAGAL.clear()
    yield
    akun._GAGAL.clear()


def akun_baru(c, sandi="rahasia12345"):
    u = "uji_" + uuid.uuid4().hex[:8]
    r = c.post("/api/akun/daftar", json={"username": u, "sandi": sandi})
    assert r.status_code == 201
    kode = r.json()["kode_pemulihan"]                  # ditunjukkan sekali saat daftar
    assert len(kode.replace("-", "")) == 16
    return u, kode


@pytest.fixture
def kotak(monkeypatch):
    """Server "bisa mengirim email": email ditampung di KOTAK_UJI, bukan dikirim."""
    from app.routers import akun
    from app.services import surel
    monkeypatch.setenv("BOOKSHELF_SMTP_UJI", "1")
    surel.KOTAK_UJI.clear()
    akun._SUREL.clear()
    yield surel.KOTAK_UJI
    surel.KOTAK_UJI.clear()
    akun._SUREL.clear()


def _kode_email(kotak, ke):
    surat = [m for m in kotak if m["ke"] == ke][-1]
    return re.search(r"\b(\d{6})\b", surat["teks"]).group(1)


def test_kode_pemulihan_dari_daftar_tanpa_akun_lain():
    """Lupa kata sandi cukup dengan nama pengguna + kode yang disimpan saat daftar (tidak butuh perangkat
    atau akun lain). Kode sekali pakai, memutus semua sesi lama, lalu kode baru diberikan."""
    with TestClient(app) as hp, TestClient(app) as laptop:
        u, kode = akun_baru(hp)
        assert hp.get("/api/akun/saya").json()["punya_kode"] is True
        # kode salah / nama salah
        assert laptop.post("/api/akun/pulihkan", json={"username": u, "kode": "AAAA-AAAA-AAAA-AAAA", "baru": "sandibaru123"}).status_code == 401
        assert laptop.post("/api/akun/pulihkan", json={"username": "tidak_ada", "kode": kode, "baru": "sandibaru123"}).status_code == 401
        # kode benar (huruf kecil & tanpa tanda hubung juga diterima)
        r = laptop.post("/api/akun/pulihkan", json={"username": u, "kode": kode.replace("-", "").lower(), "baru": "sandibaru123"})
        assert r.status_code == 200
        kode2 = r.json()["kode_pemulihan"]
        assert kode2 != kode and len(kode2.replace("-", "")) == 16
        assert laptop.get("/api/akun/saya").json()["masuk"]
        assert hp.get("/api/akun/saya").json() == {"masuk": False}          # sesi lain diputus
        # kode lama hangus, kode baru berlaku, sandi lama tidak berlaku
        laptop.post("/api/akun/keluar")
        assert laptop.post("/api/akun/pulihkan", json={"username": u, "kode": kode, "baru": "x" * 10}).status_code == 401
        assert laptop.post("/api/akun/masuk", json={"username": u, "sandi": "rahasia12345"}).status_code == 401
        assert laptop.post("/api/akun/masuk", json={"username": u, "sandi": "sandibaru123"}).status_code == 200
        assert laptop.post("/api/akun/keluar").status_code == 200
        assert laptop.post("/api/akun/pulihkan", json={"username": u, "kode": kode2, "baru": "sandiketiga1"}).status_code == 200


def test_buat_kode_pemulihan_baru_dari_menu_akun():
    with TestClient(app) as c, TestClient(app) as lain:
        u, kode = akun_baru(c)
        assert lain.post("/api/akun/kode-pemulihan", json={}).status_code == 401      # tamu tidak bisa
        r = c.post("/api/akun/kode-pemulihan", json={}).json()
        assert r["berlaku_sampai"] is None                                          # tidak kedaluwarsa
        # kode lama langsung hangus
        assert lain.post("/api/akun/pulihkan", json={"username": u, "kode": kode, "baru": "sandibaru123"}).status_code == 401
        assert lain.post("/api/akun/pulihkan", json={"username": u, "kode": r["kode_pemulihan"], "baru": "sandibaru123"}).status_code == 200


def test_tanpa_pengaturan_email_pilihan_email_tidak_ada(monkeypatch):
    monkeypatch.delenv("BOOKSHELF_SMTP_UJI", raising=False)
    from app.services import surel
    monkeypatch.setattr(surel, "pengaturan", lambda: None)
    with TestClient(app) as c:
        assert c.get("/api/akun/lupa").json() == {"email_aktif": False}
        assert c.post("/api/akun/lupa/kirim", json={"username": "siapa"}).status_code == 503
        akun_baru(c)
        assert c.get("/api/akun/saya").json()["email_aktif"] is False
        assert c.post("/api/akun/email", json={"email": "a@contoh.id", "sandi": "rahasia12345"}).status_code == 503


def test_email_pemulihan_dipasang_diverifikasi_lalu_dipakai(kotak):
    with TestClient(app) as c, TestClient(app) as lain:
        assert c.get("/api/akun/lupa").json() == {"email_aktif": True}
        u, kode = akun_baru(c)
        # perlu kata sandi & alamat yang sah
        assert c.post("/api/akun/email", json={"email": "bukan-email", "sandi": "rahasia12345"}).status_code == 422
        assert c.post("/api/akun/email", json={"email": "saya@contoh.id", "sandi": "salah"}).status_code == 401
        r = c.post("/api/akun/email", json={"email": "saya@contoh.id", "sandi": "rahasia12345"}).json()
        assert r["email"] is None and r["email_tunda"] == "saya@contoh.id"
        # belum terverifikasi: kode lupa sandi tidak dikirim ke alamat itu
        kotak_awal = len(kotak)
        assert lain.post("/api/akun/lupa/kirim", json={"username": u}).json() == {"ok": True}
        assert len(kotak) == kotak_awal
        # verifikasi
        assert c.post("/api/akun/email/verifikasi", json={"kode": "000000" if _kode_email(kotak, "saya@contoh.id") != "000000" else "111111"}).status_code == 401
        r = c.post("/api/akun/email/verifikasi", json={"kode": _kode_email(kotak, "saya@contoh.id")}).json()
        assert r["email"] == "saya@contoh.id" and r["email_tunda"] is None
        # lupa kata sandi lewat email: jawaban sama untuk akun ada / tidak ada (tidak membocorkan akun)
        assert lain.post("/api/akun/lupa/kirim", json={"username": "tidak_ada_" + u}).json() == {"ok": True}
        assert lain.post("/api/akun/lupa/kirim", json={"username": u}).json() == {"ok": True}
        kode_email = _kode_email(kotak, "saya@contoh.id")
        r = lain.post("/api/akun/pulihkan", json={"username": u, "kode": kode_email, "baru": "sandibaru123"})
        assert r.status_code == 200 and r.json()["kode_pemulihan"]
        # kode email sekali pakai; kode pemulihan lama ikut diganti
        lain.post("/api/akun/keluar")
        assert lain.post("/api/akun/pulihkan", json={"username": u, "kode": kode_email, "baru": "x" * 10}).status_code == 401
        assert lain.post("/api/akun/pulihkan", json={"username": u, "kode": kode, "baru": "x" * 10}).status_code == 401
        assert lain.post("/api/akun/masuk", json={"username": u, "sandi": "sandibaru123"}).status_code == 200
        # hapus email (perlu kata sandi)
        assert lain.post("/api/akun/email/hapus", json={"sandi": "salah"}).status_code == 401
        assert lain.post("/api/akun/email/hapus", json={"sandi": "sandibaru123"}).json()["email"] is None


def test_kode_email_kedaluwarsa_dan_pengiriman_dibatasi(kotak):
    from sqlmodel import Session, select
    from app.db import engine
    from app.models import User
    with TestClient(app) as c, TestClient(app) as lain:
        u, _ = akun_baru(c)
        c.post("/api/akun/email", json={"email": "b@contoh.id", "sandi": "rahasia12345"})
        c.post("/api/akun/email/verifikasi", json={"kode": _kode_email(kotak, "b@contoh.id")})
        assert lain.post("/api/akun/lupa/kirim", json={"username": u}).status_code == 200
        kode_email = _kode_email(kotak, "b@contoh.id")
        with Session(engine) as s:
            row = s.exec(select(User).where(User.username == u)).one()
            row.surel_kode_sampai = time.time() - 1
            s.add(row); s.commit()
        r = lain.post("/api/akun/pulihkan", json={"username": u, "kode": kode_email, "baru": "sandibaru123"})
        assert r.status_code == 401 and "kedaluwarsa" in r.json()["detail"]
        # paling banyak 3 email per 10 menit (verifikasi tadi + 2 permintaan lagi)
        assert lain.post("/api/akun/lupa/kirim", json={"username": u}).status_code == 200
        assert lain.post("/api/akun/lupa/kirim", json={"username": u}).status_code == 429


def test_admin_membuat_sandi_sementara():
    from app.routers.admin import admin_token
    with TestClient(app) as c:
        u, _ = akun_baru(c)
        tok = admin_token()
        assert c.post(f"/api/admin/akun/{u}/reset-sandi").status_code == 401
        r = c.post(f"/api/admin/akun/{u}/reset-sandi", headers={"X-Admin-Token": tok}).json()
        assert c.get("/api/akun/saya").json() == {"masuk": False}            # sesi diputus
        assert c.post("/api/akun/masuk", json={"username": u, "sandi": r["sandi_sementara"]}).status_code == 200
        assert c.post("/api/admin/akun/tidak_ada/reset-sandi", headers={"X-Admin-Token": tok}).status_code == 404


# ------------------------------------------------------------------ lokasi halaman bersama

def test_lokasi_halaman_dibagi_antarpembaca():
    from tests.bantu import KlienMasuk
    lok = ["epubcfi(/6/2!/4/1:0)", "epubcfi(/6/4!/4/2/1:0)"]
    with TestClient(app) as tamu:
        assert tamu.get("/api/books/17/lokasi").status_code == 401           # wajib masuk
    with KlienMasuk(app) as c:
        n = 1000 + int(uuid.uuid4().int % 500)                               # kunci baru tiap uji
        assert c.get(f"/api/books/17/lokasi?n={n}").status_code == 204          # belum dihitung
        assert c.put(f"/api/books/17/lokasi?n={n}", content="[1,2]", headers={"Content-Type": "application/json"}).status_code == 422
        assert c.put(f"/api/books/17/lokasi?n={n}", content="x", headers={"Content-Type": "text/plain"}).status_code == 415
        r = c.put(f"/api/books/17/lokasi?n={n}", json=lok)
        assert r.status_code == 201 and r.json()["baru"]
        assert c.put(f"/api/books/17/lokasi?n={n}", json=["epubcfi(/6/8!)"]).json()["baru"] is False   # yang pertama dipakai
        assert c.get(f"/api/books/17/lokasi?n={n}").json() == lok
        assert c.get("/api/books/38/lokasi").status_code == 404                # bukan EPUB


# ------------------------------------------------------------------ data baru ikut tersinkron

def test_sinkron_koleksi_harian_target():
    with TestClient(app) as c:
        akun_baru(c)
        data = [
            {"jenis": "koleksi", "kunci": "k1", "isi": {"nama": "Bacaan liburan", "buku": [17, 16]}, "t": 5},
            {"jenis": "harian", "kunci": "2026-11-28:abc", "isi": {"halaman": 12}, "t": 5},
            {"jenis": "pengaturan", "kunci": "target", "isi": {"buku": 12, "tahun": 2026}, "t": 5},
        ]
        got = {d["jenis"]: d["isi"] for d in c.post("/api/sinkron", json={"sejak": 0, "data": data}).json()["data"]}
        assert got["koleksi"]["nama"] == "Bacaan liburan" and got["harian"]["halaman"] == 12 and got["pengaturan"]["buku"] == 12


# ------------------------------------------------------------------ "pintu ajaib"

def test_pintu_ajaib_hanya_doraemon_dan_kata_tak_cocok():
    with TestClient(app) as c:
        r = c.get("/api/cari-cerita", params={"q": "pintu ajaib"}).json()
        assert [b["judul"] for b in r["results"]] == ["Doraemon"] and r["tak_cocok"] == []
        r = c.get("/api/cari-cerita", params={"q": "pintu ajaib naga terbang"}).json()
        assert r["results"][0]["judul"] == "Doraemon"
        assert r["tak_cocok"] == ["naga", "terbang"]


# ------------------------------------------------------------------ laman pantau admin

def test_pantau_admin_mencatat_tanpa_data_pribadi():
    from app.routers.admin import admin_token
    with TestClient(app) as c, TestClient(app) as d:
        tok = {"X-Admin-Token": admin_token()}
        assert c.get("/api/admin/pantau").status_code == 401
        # dua pengguna menyorot kutipan yang sama; satu kutipan pribadi hanya disorot satu orang
        sama = {"buku": 17, "cfi": "x", "teks": "Hari yang panas itu berangsur-angsur menjadi dingin", "warna": "kuning"}
        for k in (c, d):
            akun_baru(k)
            k.post("/api/sinkron", json={"data": [
                {"jenis": "sorotan", "kunci": uuid.uuid4().hex, "isi": sama, "t": 1},
                {"jenis": "rak", "kunci": "17", "isi": {"status": "sedang"}, "t": 1}]})
        d.post("/api/sinkron", json={"data": [{"jenis": "sorotan", "kunci": "rahasia", "t": 1,
                                                "isi": {**sama, "teks": "Kalimat yang hanya disorot satu orang saja", "catatan": "pribadi"}}]})
        # pencarian ketik-langsung digabung menjadi kueri akhir
        for q in ("az", "aza", "azab"):
            c.get("/api/search", params={"q": q})
        c.get("/api/cari-cerita", params={"q": "zzqx qwvbn"})
        r = c.get("/api/admin/pantau", headers=tok, params={"hari": 7}).json()
        assert r["ringkasan"]["pengguna"] >= 2 and r["ringkasan"]["sorotan"] >= 3
        assert len(r["harian"]) == 7
        teks = [x["teks"] for x in r["sorotan_populer"]]
        assert any("hari yang panas" in t.lower() for t in teks)
        assert not any("hanya disorot satu orang" in t for t in teks)       # privasi
        assert "pribadi" not in json.dumps(r)
        judul = [x["kueri"] for x in r["kueri_judul"]]
        assert "azab" in judul and "az" not in judul and "aza" not in judul
        assert any(x["kueri"].startswith("zzqx") for x in r["kueri_nol"])
        azab = next(b for b in r["buku_populer"] if b["id"] == 17)
        assert azab["sedang"] >= 2


def test_cari_cerita_dari_isi_buku_domain_publik():
    """Adegan yang tidak disebut di sinopsis tetap menemukan buku domain publik lewat isinya,
    lengkap dengan bab dan kutipan; kueri buku lain tetap mendahulukan sinopsisnya."""
    from app.config import DATA_DIR
    from app.routers.admin import admin_token
    with TestClient(app) as c:
        # tes admin lain sempat mengganti berkas Student Hidjo dengan PDF contoh: pasang lagi EPUB aslinya
        hidjo = next(b["id"] for b in c.get("/api/books").json()["results"] if b["judul"] == "Student Hidjo")
        with open(DATA_DIR / "domain-publik" / "student-hidjo.epub", "rb") as f:
            c.post(f"/api/admin/books/{hidjo}/berkas", headers={"X-Admin-Token": admin_token()},
                   data={"hak_akses": "domain_publik"}, files={"berkas": ("student-hidjo.epub", f, "application/epub+zip")})
        svc = app.state.search
        # teks lengkap berbahasa Indonesia (di luar ringkasan alur buku berbahasa asing)
        teks_id = svc.isi.buku
        assert {svc.books[d]["judul"] for d in teks_id} == {
            "Azab dan Sengsara", "Student Hidjo", "Memutuskan Pertalian", "Tjerita Si Umbut Muda",
            "Si Djamin dan Si Djohan", "Zonder Lentera", "Pembalesan Kedji"}
        assert {svc.books[d]["judul"] for d in svc.isi_lain["en"].buku} == {
            b["judul"] for b in svc.books if b["bahasa"] == "en"}
        # hanya buku domain publik yang isinya diindeks
        assert all(svc.books[d]["hak_akses"] == "domain_publik"
                   for d in svc.isi.buku | svc.isi_lain["en"].buku)

        r = c.get("/api/cari-cerita", params={"q": "anak muda pergi ke negeri belanda untuk belajar"}).json()
        top = r["results"][0]
        assert top["judul"] == "Student Hidjo"
        assert top["isi"]["bab"].startswith("Bab I") and "belanda" in [w.lower() for w in top["isi"]["cocok"]]
        assert "Belanda" in top["isi"]["kutipan"]

        r = c.get("/api/cari-cerita", params={"q": "sungai di sipirok"}).json()
        assert r["results"][0]["judul"] == "Azab dan Sengsara" and "sungai" not in r["tak_cocok"]

        # kueri yang sinopsisnya jelas milik buku lain: buku domain publik tidak menyalip
        for q, benar in (("santri di pondok pesantren", "Negeri 5 Menara"),
                         ("bisa melihat hantu anak belanda", "Danur"),
                         ("tentara yang melawan para raksasa", "Attack on Titan")):
            hasil = c.get("/api/cari-cerita", params={"q": q}).json()["results"]
            assert hasil[0]["judul"] == benar
            assert all(not b.get("isi") or b["judul"] != benar for b in hasil)


def test_profil_karakter_warna_dan_nama():
    with TestClient(app) as c:
        akun_baru(c)
        me = c.get("/api/akun/saya").json()
        assert me["avatar"] is None and me["warna"] is None
        r = c.post("/api/akun/profil", json={"avatar": "naga", "warna": "ungu", "nama": "  Pembaca   Naga "})
        assert r.status_code == 200 and r.json()["avatar"] == "naga" and r.json()["nama"] == "Pembaca Naga"
        me = c.get("/api/akun/saya").json()
        assert (me["avatar"], me["warna"], me["nama"]) == ("naga", "ungu", "Pembaca Naga")
        # yang tidak dikirim tidak berubah; "" = kembali ke huruf awal
        assert c.post("/api/akun/profil", json={"warna": "biru"}).json()["avatar"] == "naga"
        assert c.post("/api/akun/profil", json={"avatar": ""}).json()["avatar"] is None
        # karakter/warna asing, nama kosong, dan formulir non-JSON ditolak
        assert c.post("/api/akun/profil", json={"avatar": "<script>"}).status_code == 422
        assert c.post("/api/akun/profil", json={"warna": "red; x"}).status_code == 422
        assert c.post("/api/akun/profil", json={"nama": "   "}).status_code == 422
        assert c.post("/api/akun/profil", data={"avatar": "naga"}).status_code in (400, 415, 422)
        # daftar karakter server sama dengan gambar di static/avatar.js
        from app.config import STATIC_DIR
        from app.routers.akun import KARAKTER, WARNA
        js = (STATIC_DIR / "avatar.js").read_text()
        assert all(f"{k}: {{" in js for k in KARAKTER) and all(f"{w}: {{ nama" in js for w in WARNA)
    with TestClient(app) as tamu:
        assert tamu.post("/api/akun/profil", json={"avatar": "naga"}).status_code == 401


def test_buku_domain_publik_baru_bisa_dibaca_dan_bersih():
    """Lima buku domain publik tambahan: bisa dibaca, bersampul buatan sendiri, dan bagian
    karya orang lain (kata pengantar cetakan ulang, karangan J. Paimin) tidak ikut."""
    import zipfile
    from app.config import DATA_DIR
    judul = {"Memutuskan Pertalian": "memutuskan-pertalian", "Tjerita Si Umbut Muda": "tjerita-si-umbut-muda",
             "Si Djamin dan Si Djohan": "si-djamin-dan-si-djohan", "Zonder Lentera": "zonder-lentera",
             "Pembalesan Kedji": "pembalesan-kedji"}
    with TestClient(app) as c:
        rows = {b["judul"]: b for b in c.get("/api/books").json()["results"]}
        for j in judul:
            b = rows[j]
            assert b["bisa_dibaca"] and b["hak_akses"] == "domain_publik" and b["format"] == "epub"
            assert b["sampul"] and b["keterangan_sampul"].startswith("Bukan sampul asli")
    for slug in judul.values():
        with zipfile.ZipFile(DATA_DIR / "domain-publik" / f"{slug}.epub") as z:
            semua = " ".join(z.read(n).decode("utf8", "ignore") for n in z.namelist() if n.endswith((".xhtml", ".ncx", ".opf")))
        assert "Kata_Pengantar" not in semua and "Penghiboer_hati" not in semua
        assert "Hak pengarang dilindungi" not in semua and "Hak Pengarang dilindungi" not in semua


# ------------------------------------------------------------------ admin hanya dari komputer server

def test_admin_hanya_dari_komputer_server(monkeypatch):
    from app.routers import admin
    from app.routers.admin import admin_token
    tok = {"X-Admin-Token": admin_token()}
    with TestClient(app) as lokal, TestClient(app, client=("192.168.1.23", 51000)) as wifi:
        # dari komputer server: laman & API admin jalan
        assert lokal.get("/admin").status_code == 200
        assert lokal.get("/api/admin/pantau", headers=tok).status_code == 200
        # lewat tunnel/proxy (alamatnya tetap loopback, tapi ada header proxy): seolah tidak ada
        for h in ({"X-Forwarded-For": "203.0.113.9"}, {"CF-Connecting-IP": "203.0.113.9"}, {"Forwarded": "for=203.0.113.9"}):
            assert lokal.get("/admin", headers=h).status_code == 404
            assert lokal.get("/api/admin/pantau", headers={**tok, **h}).status_code == 404
            assert lokal.get("/api/admin/akun", headers={**tok, **h}).status_code == 404
        # tunnel yang berjalan di komputer ini (Tailscale Funnel, Cloudflare Tunnel) tersambung dari 127.0.0.1,
        # tapi alamat yang dibuka pembaca adalah nama domain publik: 404, juga tanpa header proxy
        for alamat in ("laptop.contoh.ts.net", "abc.trycloudflare.com", "192.168.1.6:8443"):
            assert lokal.get("/admin", headers={"host": alamat}).status_code == 404
            assert lokal.get("/api/admin/pantau", headers={**tok, "host": alamat}).status_code == 404
        assert lokal.get("/admin", headers={"Tailscale-Funnel-Request": "?1"}).status_code == 404
        for alamat in ("127.0.0.1:8443", "localhost:8443", "[::1]:8443"):
            assert lokal.get("/admin", headers={"host": alamat}).status_code == 200
        # dari perangkat lain di Wi-Fi: 404 juga, walau tokennya benar
        assert wifi.get("/admin").status_code == 404
        assert wifi.get("/api/admin/akun", headers=tok).status_code == 404
        assert wifi.post("/api/admin/akun/siapa/reset-sandi", headers=tok).status_code == 404
        # katalog untuk pembaca tetap terbuka dari mana saja
        assert wifi.get("/api/books").status_code == 200
        # bisa dibuka dari jaringan kalau sengaja diizinkan
        monkeypatch.setattr(admin, "ADMIN_JARAK_JAUH", True)
        assert wifi.get("/admin").status_code == 200
        assert wifi.get("/api/admin/akun", headers=tok).status_code == 200


def test_cookie_secure_lewat_tunnel_https():
    with TestClient(app) as c:
        u = "uji_" + uuid.uuid4().hex[:8]
        r = c.post("/api/akun/daftar", json={"username": u, "sandi": "rahasia12345"}, headers={"X-Forwarded-Proto": "https"})
        assert "secure" in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()
