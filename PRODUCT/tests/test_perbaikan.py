"""Regresi dari pemeriksaan bug menyeluruh (Desember 2026)."""
from fastapi.testclient import TestClient

from app import gerbang
from app.main import app
from bantu import KlienMasuk


def test_tujuan_setelah_masuk_tidak_bisa_ke_situs_lain():
    for jahat in ("//evil.com", "/\t/evil.com", "/\n/evil.com", "/\r\n/evil.com", "/\\evil.com", "/\x00/evil.com",
                  "https://evil.com", "evil.com", "/%09/evil.com".replace("%09", "\t")):
        assert gerbang.tujuan_aman(jahat) == "/", repr(jahat)
    for baik in ("/", "/baca/12", "/?rak=sedang", "/?seri=Serial%20Bumi", "/?q=a b"):
        assert gerbang.tujuan_aman(baik) == baik
    with KlienMasuk(app) as c:
        r = c.get("/masuk", params={"lanjut": "/\t/evil.com"}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"


def test_alamat_rusak_tetap_membuka_halaman():
    with TestClient(app) as c:
        r = c.get("/?buku=abc")
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        r = c.get("/baca/abc", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"
        assert c.get("/?buku=46").status_code == 200


def test_lokasi_halaman_belum_dihitung_bukan_galat():
    with KlienMasuk(app) as c:
        r = c.get("/api/books/17/lokasi", params={"n": 1234})
        assert r.status_code == 204 and not r.content
