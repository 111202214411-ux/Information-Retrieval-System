"""HTTPS (run.py / app/tls.py) dan pergantian nama genre Silat & wuxia -> Bela diri."""
import ssl

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import tls


def test_sertifikat_lokal_dibuat_sekali_dan_memuat_semua_alamat(tmp_path):
    from cryptography import x509
    nama = ["localhost", "127.0.0.1", "::1", "laptop", "192.168.1.23"]
    info = tls.siapkan(tmp_path, nama, pakai_mkcert=False)
    assert info["sumber"] == "sendiri" and info["ca"] == tmp_path / "ca.pem"
    cert = x509.load_pem_x509_certificate(info["cert"].read_bytes())
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert {"localhost", "laptop"} <= set(san.get_values_for_type(x509.DNSName))
    assert {"127.0.0.1", "::1", "192.168.1.23"} <= {str(i) for i in san.get_values_for_type(x509.IPAddress)}
    # ditandatangani CA lokal, dan sertifikat + kuncinya bisa dimuat untuk TLS
    ca = x509.load_pem_x509_certificate((tmp_path / "ca.pem").read_bytes())
    assert cert.issuer == ca.subject
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(info["cert"], info["key"])
    assert oct((tmp_path / "key.pem").stat().st_mode)[-3:] == "600"

    waktu = info["cert"].stat().st_mtime_ns
    assert tls.siapkan(tmp_path, nama, pakai_mkcert=False)["cert"].stat().st_mtime_ns == waktu   # dipakai ulang
    # alamat baru (pindah Wi-Fi) -> dibuat ulang, CA tetap sama
    tls.siapkan(tmp_path, nama + ["10.0.0.5"], pakai_mkcert=False)
    assert x509.load_pem_x509_certificate((tmp_path / "ca.pem").read_bytes()) == ca
    assert info["cert"].stat().st_mtime_ns != waktu


def _app():
    a = FastAPI()

    @a.get("/x")
    def x():
        return {"ok": True}
    return a


def test_port_http_mengalihkan_ke_https(tmp_path):
    (tmp_path / "ca.pem").write_text("-----BEGIN CERTIFICATE-----\n")
    c = TestClient(tls.pintu_http(_app(), 8443, tmp_path / "ca.pem"), base_url="http://127.0.0.1:8000")
    r = c.post("/baca/12?a=1&b=dua", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "https://127.0.0.1:8443/baca/12?a=1&b=dua"
    r = c.get("/", headers={"host": "[::1]:8000"}, follow_redirects=False)
    assert r.headers["location"] == "https://[::1]:8443/"
    r = c.get("/", headers={"host": "bookshelf.lan"}, follow_redirects=False)
    assert r.headers["location"] == "https://bookshelf.lan:8443/"
    # sertifikat CA untuk dipasang di perangkat lain
    r = c.get("/ca.crt")
    assert r.status_code == 200 and r.headers["content-type"] == "application/x-x509-ca-cert"
    # tunnel/proxy yang sudah HTTPS di sisi pembaca diteruskan ke aplikasi, tidak dialihkan
    assert c.get("/x", headers={"x-forwarded-proto": "https"}).json() == {"ok": True}
    assert c.get("/x", headers={"cf-visitor": '{"scheme":"https"}'}).json() == {"ok": True}
    # tunnel yang masih http tetap dialihkan
    assert c.get("/x", headers={"x-forwarded-proto": "http"}, follow_redirects=False).status_code == 307


def test_hsts_hanya_untuk_domain_lewat_https():
    from app.main import app
    with TestClient(app, base_url="https://bookshelf.example.org") as c:
        assert c.get("/api/health").headers.get("strict-transport-security") == "max-age=31536000"
    with TestClient(app, base_url="https://127.0.0.1:8443") as c:
        assert "strict-transport-security" not in c.get("/api/health").headers
    with TestClient(app, base_url="https://localhost:8443") as c:
        assert "strict-transport-security" not in c.get("/api/health").headers
    with TestClient(app) as c:
        assert "strict-transport-security" not in c.get("/api/health").headers


def test_genre_bela_diri_dan_nama_lamanya():
    from app.main import app
    with TestClient(app) as c:
        nama = [g["nama"] for g in c.get("/api/genres").json()]
        assert "Bela diri" in nama and "Silat & wuxia" not in nama
        baru = c.get("/api/books", params={"genre": "Bela diri"}).json()
        lama = c.get("/api/books", params={"genre": "Silat & wuxia"}).json()
        assert baru["total"] >= 3 and lama == baru
        assert {"Si Buta dari Gua Hantu", "Panji Tengkorak"} <= {b["judul"] for b in baru["results"]}
        assert c.get("/opds/genre/Silat%20%26%20wuxia").status_code == 200
