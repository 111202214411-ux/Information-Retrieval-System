"""Klien uji yang sudah masuk ke akun (aplikasi wajib masuk sejak tahap 4)."""
from fastapi.testclient import TestClient

UJI = {"username": "pembaca_uji", "email": "pembaca_uji@contoh.id", "sandi": "rahasia12345", "nama": "Pembaca Uji"}


class KlienMasuk(TestClient):
    """TestClient yang langsung masuk dengan akun uji (dibuat sekali bila belum ada)."""

    def __enter__(self):
        c = super().__enter__()
        r = c.post("/api/akun/masuk", json={"username": UJI["username"], "sandi": UJI["sandi"]})
        if r.status_code == 401:
            r = c.post("/api/akun/daftar", json=UJI)
        assert r.status_code in (200, 201), r.text
        return c


# ------------------------------------------------------------------ server HTTPS sungguhan untuk uji browser
import contextlib  # noqa: E402
import os  # noqa: E402
import socket  # noqa: E402
import ssl  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import urllib.request  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@contextlib.contextmanager
def server_https(env=None):
    """Menyalakan `python run.py` (HTTPS, CA lokal) di port acak; menghasilkan alamat dasarnya, atau None."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, **(env or {})}
    proc = subprocess.Popen([sys.executable, "run.py", "--port", str(port), "--tanpa-mkcert"],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"https://127.0.0.1:{port}"
    ca = Path(env.get("BOOKSHELF_STORAGE", ROOT / "storage")) / "tls" / "ca.pem"
    siap = False
    for _ in range(120):
        try:
            urllib.request.urlopen(base + "/api/health", timeout=1, context=ssl.create_default_context(cafile=str(ca)))
            siap = True
            break
        except (OSError, ssl.SSLError):
            time.sleep(0.25)
    try:
        yield base if siap else None
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:       # koneksi browser yang masih terbuka menahan penutupan
            proc.kill()
            proc.wait(timeout=10)


class Peramban:
    """Browser Playwright yang menerima sertifikat CA lokal uji (konteks dibuat dengan ignore_https_errors).

    Bahasa tampilan awal Bookshelf adalah bahasa Inggris. Uji yang dibuka dengan locale="id-ID" memang
    ditulis untuk tampilan berbahasa Indonesia, jadi bahasa itu dipilihkan dulu (seperti pembaca yang
    memilihnya lewat tombol bola dunia), kecuali halaman itu sendiri sudah menyimpan pilihan lain."""

    def __init__(self, b):
        self._b = b

    @staticmethod
    def _indonesia(ctx, locale):
        if locale == "id-ID":
            ctx.add_init_script("try { if (!localStorage.getItem('bookshelf-bahasa')) "
                                "localStorage.setItem('bookshelf-bahasa', 'id') } catch (e) {}")
        return ctx

    def new_page(self, **kw):
        ctx = self.new_context(**{k: v for k, v in kw.items()})
        page = ctx.new_page()
        page.on("close", lambda _: ctx.close())
        return page

    def new_context(self, **kw):
        kw.setdefault("ignore_https_errors", True)
        # uji fungsi berjalan tanpa animasi (seperti pengguna dengan "kurangi gerakan"), supaya pengecekan
        # "sudah tertutup" tidak perlu menunggu animasi keluar. Animasinya sendiri diuji di test_halus.py.
        kw.setdefault("reduced_motion", "reduce")
        return self._indonesia(self._b.new_context(**kw), kw.get("locale"))

    def __getattr__(self, nama):
        return getattr(self._b, nama)



def isi_daftar(page, nama, sandi="rahasia12345"):
    """Isi formulir Daftar di /masuk?daftar (nama pengguna, email, kata sandi) lalu kirim."""
    page.fill("input[name=username]", nama)
    page.fill("input[name=email]", f"{nama}@contoh.id")
    page.fill("input[name=sandi]", sandi)
    page.click("#kirim")
