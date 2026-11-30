"""Pencatat aktivitas ringan untuk laman pantau admin (tanpa data pribadi).

Pencarian ketik-langsung memanggil API di setiap jeda ketikan ("a", "az", "azab"). Supaya yang
tercatat adalah kueri akhirnya, kueri yang masih "lanjutan" dari kueri sebelumnya dari klien yang
sama dalam 15 detik memperbarui baris lama, bukan menambah baris baru. Alamat klien hanya dipakai
di memori untuk penggabungan ini dan tidak pernah disimpan.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, delete, select

from ..db import engine
from ..models import Peristiwa

SIMPAN_HARI = 180
_terakhir: dict[tuple[str, str], tuple[int, str, float]] = {}    # (klien, jenis) -> (id baris, kueri, waktu)
_hitung = 0


def catat(jenis: str, kunci: str | None = None, nilai: int | None = None, klien: str | None = None) -> None:
    global _hitung
    try:
        kunci = (kunci or "").strip()[:200] or None
        with Session(engine) as s:
            now = time.time()
            if klien and kunci and jenis.startswith("cari_"):
                prev = _terakhir.get((klien, jenis))
                q = kunci.lower()
                if prev and now - prev[2] < 15 and (q.startswith(prev[1]) or prev[1].startswith(q)):
                    row = s.get(Peristiwa, prev[0])
                    if row:
                        row.kunci, row.nilai, row.t = kunci, nilai, datetime.now(timezone.utc)
                        s.add(row)
                        s.commit()
                        _terakhir[(klien, jenis)] = (row.id, q, now)
                        return
            row = Peristiwa(jenis=jenis, kunci=kunci, nilai=nilai)
            s.add(row)
            s.commit()
            if klien and kunci and jenis.startswith("cari_"):
                _terakhir[(klien, jenis)] = (row.id, kunci.lower(), now)
                if len(_terakhir) > 5000:
                    _terakhir.clear()
            _hitung += 1
            if _hitung % 500 == 0:          # buang catatan yang sudah sangat lama
                batas = datetime.now(timezone.utc) - timedelta(days=SIMPAN_HARI)
                s.exec(delete(Peristiwa).where(Peristiwa.t < batas))
                s.commit()
    except Exception:
        pass                                 # pencatatan tidak boleh mengganggu pembaca


def klien(request) -> str:
    return request.client.host if request.client else "?"
