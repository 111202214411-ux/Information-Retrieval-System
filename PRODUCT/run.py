"""Jalankan Bookshelf. Bookshelf hanya melayani HTTPS; tidak ada port HTTP.

    python run.py                    # https://127.0.0.1:8443
    python run.py --host 0.0.0.0     # juga bisa dibuka dari HP / perangkat lain di Wi-Fi yang sama

Sertifikat dibuat otomatis di storage/tls/ (lihat app/tls.py). Supaya browser tidak memberi peringatan,
pasang mkcert sekali:  sudo apt install mkcert libnss3-tools && mkcert -install
lalu jalankan ulang run.py. Tanpa mkcert, Bookshelf memakai CA lokalnya sendiri (storage/tls/ca.pem),
yang bisa diunduh dari https://<alamat>:8443/ca.crt untuk dipasang di perangkat lain.

Cloudflare Tunnel diarahkan ke HTTPS juga:
    cloudflared tunnel --url https://localhost:8443 --origin-ca-pool "$(mkcert -CAROOT)/rootCA.pem"
"""
from __future__ import annotations

import argparse
import sys

import uvicorn

from app.config import STORAGE_DIR
from app.tls import siapkan


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Jalankan Bookshelf (HTTPS).")
    ap.add_argument("--host", default="127.0.0.1", help="127.0.0.1 (default) atau 0.0.0.0 untuk jaringan lokal")
    ap.add_argument("--port", type=int, default=8443, help="port HTTPS (default 8443)")
    ap.add_argument("--tanpa-mkcert", action="store_true", help="selalu pakai CA lokal Bookshelf")
    ap.add_argument("--reload", action="store_true", help="muat ulang otomatis saat kode berubah (pengembangan)")
    a = ap.parse_args(argv)

    tls = siapkan(STORAGE_DIR / "tls", pakai_mkcert=not a.tanpa_mkcert)

    tampil = "127.0.0.1" if a.host in ("0.0.0.0", "::") else a.host
    print(f"[https] Bookshelf: https://{tampil}:{a.port}")
    if a.host in ("0.0.0.0", "::"):
        for ip in [n for n in tls["nama"] if n.count(".") == 3 and not n.startswith("127.")]:
            print(f"[https] dari perangkat lain di Wi-Fi yang sama: https://{ip}:{a.port}  "
                  f"(sertifikat CA untuk dipasang di HP: https://{ip}:{a.port}/ca.crt)")
    if tls["sumber"] == "mkcert":
        print("[https] sertifikat dari mkcert (dipercaya browser di komputer ini)")
    else:
        print(f"[https] sertifikat dari CA lokal Bookshelf: {tls['ca']}")
        print("[https] browser akan memberi peringatan sampai CA itu dipercaya; cara termudah: "
              "sudo apt install mkcert libnss3-tools && mkcert -install, lalu jalankan ulang")

    uvicorn.run("app.main:app", host=a.host, port=a.port, reload=a.reload,
                ssl_certfile=str(tls["cert"]), ssl_keyfile=str(tls["key"]))


if __name__ == "__main__":
    sys.exit(main())
