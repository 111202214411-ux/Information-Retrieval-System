"""Jalankan Bookshelf dengan HTTPS.

    python run.py                    # https://127.0.0.1:8443  (http://127.0.0.1:8000 dialihkan ke sana)
    python run.py --host 0.0.0.0     # juga bisa dibuka dari HP / perangkat lain di Wi-Fi yang sama

Sertifikat dibuat otomatis di storage/tls/ (lihat app/tls.py). Supaya browser tidak memberi peringatan,
pasang mkcert sekali:  sudo apt install mkcert libnss3-tools && mkcert -install
lalu jalankan ulang run.py. Tanpa mkcert, Bookshelf memakai CA lokalnya sendiri (storage/tls/ca.pem).

Port HTTP tetap melayani permintaan dari tunnel/proxy HTTPS (Cloudflare Tunnel ke http://localhost:8000),
selain itu semuanya dialihkan ke HTTPS.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys

import uvicorn

from app.config import STORAGE_DIR
from app.tls import pintu_http, siapkan


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Jalankan Bookshelf dengan HTTPS.")
    ap.add_argument("--host", default="127.0.0.1", help="127.0.0.1 (default) atau 0.0.0.0 untuk jaringan lokal")
    ap.add_argument("--port", type=int, default=8443, help="port HTTPS (default 8443)")
    ap.add_argument("--http-port", type=int, default=8000,
                    help="port HTTP yang mengalihkan ke HTTPS (default 8000; 0 = tidak dibuka)")
    ap.add_argument("--tanpa-mkcert", action="store_true", help="selalu pakai CA lokal Bookshelf")
    a = ap.parse_args(argv)

    tls = siapkan(STORAGE_DIR / "tls", pakai_mkcert=not a.tanpa_mkcert)
    from app.main import app

    tampil = "127.0.0.1" if a.host in ("0.0.0.0", "::") else a.host
    print(f"[https] Bookshelf: https://{tampil}:{a.port}")
    if a.host in ("0.0.0.0", "::"):
        lan = [n for n in tls["nama"] if n.count(".") == 3 and not n.startswith("127.")]
        for ip in lan:
            print(f"[https] dari perangkat lain di Wi-Fi yang sama: https://{ip}:{a.port}")
    if tls["sumber"] == "mkcert":
        print("[https] sertifikat dari mkcert (dipercaya browser di komputer ini)")
    else:
        print(f"[https] sertifikat dari CA lokal Bookshelf: {tls['ca']}")
        print("[https] browser akan memberi peringatan sampai CA itu dipercaya; cara termudah: "
              "sudo apt install mkcert libnss3-tools && mkcert -install, lalu jalankan ulang")
    if a.http_port:
        print(f"[https] http://{tampil}:{a.http_port} dialihkan ke HTTPS; sertifikat CA untuk HP: "
              f"http://<alamat>:{a.http_port}/ca.crt")

    utama = uvicorn.Server(uvicorn.Config(app, host=a.host, port=a.port, ssl_certfile=str(tls["cert"]),
                                         ssl_keyfile=str(tls["key"])))
    pintu = None
    if a.http_port:
        pintu = uvicorn.Server(uvicorn.Config(pintu_http(app, a.port, tls["ca"]), host=a.host,
                                              port=a.http_port, lifespan="off"))
        pintu.capture_signals = contextlib.nullcontext   # Ctrl+C ditangani server utama, lalu pintu ikut berhenti

    async def jalan():
        tugas = asyncio.create_task(pintu.serve()) if pintu else None
        try:
            await utama.serve()
        finally:
            if pintu:
                pintu.should_exit = True
                await tugas

    try:
        asyncio.run(jalan())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
