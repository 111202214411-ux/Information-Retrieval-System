"""Klien uji yang sudah masuk ke akun (aplikasi wajib masuk sejak tahap 4)."""
from fastapi.testclient import TestClient

UJI = {"username": "pembaca_uji", "sandi": "rahasia12345", "nama": "Pembaca Uji"}


class KlienMasuk(TestClient):
    """TestClient yang langsung masuk dengan akun uji (dibuat sekali bila belum ada)."""

    def __enter__(self):
        c = super().__enter__()
        r = c.post("/api/akun/masuk", json={"username": UJI["username"], "sandi": UJI["sandi"]})
        if r.status_code == 401:
            r = c.post("/api/akun/daftar", json=UJI)
        assert r.status_code in (200, 201), r.text
        return c
