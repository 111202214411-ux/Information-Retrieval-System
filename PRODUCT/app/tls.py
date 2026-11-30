"""HTTPS untuk Bookshelf: sertifikat lokal dan pintu HTTP yang mengalihkan ke HTTPS.

Dipakai oleh run.py. Ada dua cara mendapatkan sertifikat:

1. mkcert (disarankan). Bila perintah `mkcert` terpasang dan `mkcert -install` sudah dijalankan sekali,
   sertifikatnya langsung dipercaya browser di komputer ini, tanpa peringatan.
2. CA lokal Bookshelf. Bila mkcert tidak ada, dibuat CA sendiri (storage/tls/ca.pem) yang menandatangani
   sertifikat server. Browser memberi peringatan sampai ca.pem diimpor sebagai otoritas tepercaya;
   berkasnya bisa diunduh dari http://<alamat>:<port-http>/ca.crt (misalnya untuk dipasang di HP).

Sertifikat server memuat localhost, 127.0.0.1, ::1, nama komputer, dan alamat IP jaringan lokal, dan
dibuat ulang otomatis bila nama/alamat itu berubah atau masa berlakunya tinggal kurang dari 30 hari.
"""
from __future__ import annotations

import datetime as dt
import ipaddress
import json
import shutil
import socket
import subprocess
from pathlib import Path
from urllib.parse import quote

CA_NAMA = "Bookshelf Local CA"
HARI_SERVER = 397          # batas umur sertifikat server yang diterima browser
HARI_CA = 3650
SISA_MINIMAL = 30          # hari; kurang dari ini, sertifikat server dibuat ulang


def nama_lokal() -> list[str]:
    """Nama dan alamat yang dipakai untuk membuka server ini dari komputer sendiri dan jaringan lokal."""
    nama = ["localhost", "127.0.0.1", "::1"]
    host = socket.gethostname()
    if host:
        nama += [host, f"{host}.local"]
    try:  # alamat jaringan lokal (tidak ada paket yang dikirim: UDP connect hanya memilih antarmuka)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        nama.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            nama.append(info[4][0])
    except OSError:
        pass
    return list(dict.fromkeys(n for n in nama if n))


def _ip(nama: str):
    try:
        return ipaddress.ip_address(nama)
    except ValueError:
        return None


def _masih_berlaku(cert_path: Path, nama: list[str]) -> bool:
    from cryptography import x509
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    except (OSError, ValueError):
        return False
    sisa = cert.not_valid_after_utc - dt.datetime.now(dt.timezone.utc)
    if sisa < dt.timedelta(days=SISA_MINIMAL):
        return False
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return False
    ada = {str(v) for v in san.get_values_for_type(x509.DNSName)} | \
          {str(v) for v in san.get_values_for_type(x509.IPAddress)}
    return all(str(_ip(n) or n) in ada for n in nama)


def _ca_sendiri(folder: Path):
    """CA lokal Bookshelf (dibuat sekali, berlaku 10 tahun)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    ca_cert, ca_key = folder / "ca.pem", folder / "ca-key.pem"
    if ca_cert.exists() and ca_key.exists():
        return (x509.load_pem_x509_certificate(ca_cert.read_bytes()),
                serialization.load_pem_private_key(ca_key.read_bytes(), None))
    key = ec.generate_private_key(ec.SECP256R1())
    nama = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"{CA_NAMA} ({socket.gethostname()})"),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Bookshelf")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nama).issuer_name(nama).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=HARI_CA))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True,
                                         content_commitment=False, key_encipherment=False, data_encipherment=False,
                                         key_agreement=False, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .sign(key, hashes.SHA256()))
    ca_key.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
    ca_key.chmod(0o600)
    ca_cert.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert, key


def _server_sendiri(folder: Path, nama: list[str]) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    ca_cert, ca_key = _ca_sendiri(folder)
    key = ec.generate_private_key(ec.SECP256R1())
    now = dt.datetime.now(dt.timezone.utc)
    san = [x509.IPAddress(_ip(n)) if _ip(n) else x509.DNSName(n) for n in nama]
    cert = (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Bookshelf")]))
            .issuer_name(ca_cert.subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=HARI_SERVER))
            .add_extension(x509.SubjectAlternativeName(san), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_cert.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    (folder / "key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                                       serialization.PrivateFormat.PKCS8,
                                                       serialization.NoEncryption()))
    (folder / "key.pem").chmod(0o600)
    (folder / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def _mkcert(folder: Path, nama: list[str]) -> Path | None:
    """Sertifikat dari mkcert; mengembalikan lokasi CA-nya, atau None bila mkcert tidak bisa dipakai."""
    exe = shutil.which("mkcert")
    if not exe:
        return None
    try:
        root = Path(subprocess.run([exe, "-CAROOT"], capture_output=True, text=True, check=True).stdout.strip())
        if not (root / "rootCA.pem").exists():
            return None          # mkcert -install belum pernah dijalankan
        subprocess.run([exe, "-cert-file", str(folder / "cert.pem"), "-key-file", str(folder / "key.pem"), *nama],
                       capture_output=True, check=True)
        return root / "rootCA.pem"
    except (OSError, subprocess.CalledProcessError):
        return None


def siapkan(folder: Path, nama: list[str] | None = None, pakai_mkcert: bool = True) -> dict:
    """Pastikan folder berisi cert.pem + key.pem yang cocok; kembalikan {cert, key, ca, sumber, nama}."""
    folder.mkdir(parents=True, exist_ok=True)
    try:
        folder.chmod(0o700)
    except OSError:
        pass
    nama = nama or nama_lokal()
    info_path = folder / "info.json"
    try:
        info = json.loads(info_path.read_text())
    except (OSError, ValueError):
        info = {}
    mau = "mkcert" if pakai_mkcert and shutil.which("mkcert") else "sendiri"
    cert, key = folder / "cert.pem", folder / "key.pem"
    if not (key.exists() and info.get("sumber") == mau and _masih_berlaku(cert, nama)):
        ca = _mkcert(folder, nama) if mau == "mkcert" else None
        if ca is None:
            mau = "sendiri"
            _server_sendiri(folder, nama)
            ca = folder / "ca.pem"
        info = {"sumber": mau, "ca": str(ca), "nama": nama}
        info_path.write_text(json.dumps(info, indent=1))
    return {"cert": cert, "key": key, "ca": Path(info["ca"]), "sumber": info["sumber"], "nama": nama}


# ------------------------------------------------------------------ pintu HTTP

def _diteruskan_https(headers: dict[bytes, bytes]) -> bool:
    """Permintaan dari tunnel/proxy yang sudah HTTPS di sisi pembaca (Cloudflare Tunnel, Nginx, ...)."""
    proto = headers.get(b"x-forwarded-proto", b"").decode("latin-1").split(",")[0].strip().lower()
    if proto == "https":
        return True
    return b"cf-visitor" in headers and b'"https"' in headers[b"cf-visitor"]


def pintu_http(app, port_https: int, ca_path: Path | None = None):
    """Aplikasi ASGI untuk port HTTP.

    - Permintaan dari tunnel/proxy HTTPS diteruskan ke aplikasi (jadi tunnel lama yang menunjuk ke
      http://localhost:8000 tetap jalan, dan pembaca tetap memakai HTTPS di sisi tunnel).
    - /ca.crt mengunduh sertifikat CA lokal (untuk dipasang di HP/perangkat lain).
    - Selain itu dialihkan (307: sementara, jadi browser tidak menyimpannya bila nanti port ini dipakai HTTP biasa) ke https://<host>:<port_https>/<jalur>.
    """
    async def asgi(scope, receive, send):
        if scope["type"] == "lifespan":           # siklus hidup aplikasi diurus server HTTPS
            msg = await receive()
            while msg["type"] != "lifespan.shutdown":
                if msg["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                msg = await receive()
            await send({"type": "lifespan.shutdown.complete"})
            return
        headers = dict(scope.get("headers") or [])
        if scope["type"] in ("http", "websocket") and _diteruskan_https(headers):
            return await app(scope, receive, send)
        if scope["type"] != "http":
            return
        path = scope.get("path") or "/"
        if path == "/ca.crt" and ca_path and ca_path.exists():
            isi = ca_path.read_bytes()
            await send({"type": "http.response.start", "status": 200, "headers": [
                (b"content-type", b"application/x-x509-ca-cert"),
                (b"content-disposition", b'attachment; filename="bookshelf-ca.crt"'),
                (b"content-length", str(len(isi)).encode())]})
            await send({"type": "http.response.body", "body": isi})
            return
        host = headers.get(b"host", b"localhost").decode("latin-1")
        if host.startswith("["):                       # IPv6: [::1]:8000
            host = host[: host.index("]") + 1]
        else:
            host = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        tujuan = f"https://{host}{'' if port_https == 443 else f':{port_https}'}{quote(path, safe='/%:@!$&()*+,;=-._~')}"
        if scope.get("query_string"):
            tujuan += "?" + scope["query_string"].decode("latin-1")
        teks = f"Bookshelf memakai HTTPS: {tujuan}\n".encode()
        await send({"type": "http.response.start", "status": 307, "headers": [
            (b"location", tujuan.encode("latin-1")), (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(teks)).encode()), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": teks})
    return asgi
