"""Laman pantau admin: ringkasan pemakaian Bookshelf (butuh token admin).

Privasi: yang ditampilkan hanya angka gabungan dan nama pengguna. Isi sorotan/catatan pribadi
tidak pernah ditampilkan per orang; "sorotan populer" hanya memuat kutipan yang disorot oleh
minimal 2 pengguna berbeda (seperti "popular highlights" di aplikasi ebook lain).
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlmodel import Session, select

from ..config import DB_PATH, STORAGE_DIR
from ..db import engine
from ..models import DataPembaca, Peristiwa, Sesi, User
from .admin import require_admin

router = APIRouter(tags=["admin"])
MULAI = time.time()
MIN_PENYOROT = 2


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _ukuran(path) -> int:
    try:
        if path.is_file():
            return path.stat().st_size
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    except OSError:
        return 0


@router.get("/api/admin/pantau", dependencies=[Depends(require_admin)])
def pantau(request: Request, hari: int = Query(30, ge=7, le=180)):
    svc = request.app.state.search
    books = {b["id"]: b for b in svc.books}
    now = datetime.now(timezone.utc)
    sejak = now - timedelta(days=hari)
    hari_ini = now.astimezone().date()
    tanggal = [(hari_ini - timedelta(days=i)).isoformat() for i in range(hari - 1, -1, -1)]

    with Session(engine) as s:
        users = s.exec(select(User)).all()
        sesi = s.exec(select(Sesi)).all()
        data = s.exec(select(DataPembaca)).all()
        peristiwa = s.exec(select(Peristiwa).where(Peristiwa.t >= sejak)).all()

    # ------------------------------------------------ data pembaca (gabungan)
    rak = defaultdict(Counter)                 # buku -> {ingin, sedang, selesai}
    pembaca = Counter()                        # buku -> jumlah pengguna dengan posisi baca
    sorot_buku = Counter()                     # buku -> jumlah sorotan
    kutipan = defaultdict(set)                 # (buku, teks kecil) -> {user}
    kutipan_asli = {}                          # (buku, teks kecil) -> teks seperti disorot
    per_user = defaultdict(Counter)            # user -> jumlah per jenis
    terakhir = {}                              # user -> waktu data terakhir diterima (ms)
    halaman_hari = Counter()                   # tanggal -> halaman
    target = 0
    for r in data:
        terakhir[r.user_id] = max(terakhir.get(r.user_id, 0), r.diterima)
        if r.isi is None:
            continue
        isi = json.loads(r.isi)
        per_user[r.user_id][r.jenis] += 1
        if r.jenis == "rak" and isi.get("status") in ("ingin", "sedang", "selesai"):
            rak[int(r.kunci)][isi["status"]] += 1
        elif r.jenis == "progres":
            pembaca[int(r.kunci)] += 1
        elif r.jenis == "sorotan" and isi.get("buku") is not None:
            b = int(isi["buku"])
            sorot_buku[b] += 1
            teks = " ".join(str(isi.get("teks", "")).split())
            if 12 <= len(teks) <= 400:
                kutipan[(b, teks.lower())].add(r.user_id)
                kutipan_asli.setdefault((b, teks.lower()), teks)
        elif r.jenis == "harian":
            halaman_hari[r.kunci.split(":")[0]] += int(isi.get("halaman", 0) or 0)
        elif r.jenis == "pengaturan" and r.kunci == "target":
            target += 1

    # ------------------------------------------------ peristiwa
    per_hari = defaultdict(Counter)            # tanggal -> jenis -> n
    dibuka = Counter()
    unduh = Counter()
    kueri = {"cari_judul": defaultdict(list), "cari_cerita": defaultdict(list)}
    for e in peristiwa:
        tgl = _utc(e.t).astimezone().date().isoformat()
        per_hari[tgl][e.jenis] += 1
        if e.jenis == "buka_buku" and e.kunci:
            dibuka[int(e.kunci)] += 1
        elif e.jenis == "unduh_opds" and e.kunci:
            unduh[int(e.kunci)] += 1
        elif e.jenis in kueri and e.kunci:
            kueri[e.jenis][" ".join(e.kunci.lower().split())].append(e.nilai or 0)

    def top_kueri(jenis, nol=False):
        rows = [{"kueri": q, "jenis": jenis, "jumlah": len(v), "hasil": round(sum(v) / len(v), 1)}
                for q, v in kueri[jenis].items() if (max(v) == 0) == nol]
        return sorted(rows, key=lambda r: (-r["jumlah"], r["kueri"]))[:15]

    # ------------------------------------------------ buku populer
    ids = set(dibuka) | set(rak) | set(pembaca) | set(sorot_buku) | set(unduh)
    populer = []
    for i in ids:
        b = books.get(i)
        if not b:
            continue
        populer.append({
            "id": i, "judul": b["judul"], "pengarang": b["pengarang"], "jenis": b["jenis"],
            "dibuka": dibuka[i], "pembaca": pembaca[i], "ingin": rak[i]["ingin"], "sedang": rak[i]["sedang"],
            "selesai": rak[i]["selesai"], "sorotan": sorot_buku[i], "unduh_opds": unduh[i],
        })
    populer.sort(key=lambda r: -(r["dibuka"] + 2 * r["pembaca"] + r["ingin"] + r["sedang"] + 2 * r["selesai"] + r["sorotan"]))

    sorotan_populer = sorted(
        ({"buku": books[b]["judul"], "buku_id": b, "teks": kutipan_asli[(b, t)], "pengguna": len(u)}
         for (b, t), u in kutipan.items() if len(u) >= MIN_PENYOROT and b in books),
        key=lambda r: -r["pengguna"])[:10]

    # ------------------------------------------------ akun
    sesi_aktif = [x for x in sesi if _utc(x.expires_at) > now]
    aktif_7 = {x.user_id for x in sesi if _utc(x.created_at) > now - timedelta(days=7)}
    batas_ms = (now - timedelta(days=7)).timestamp() * 1000
    aktif_7 |= {u for u, t in terakhir.items() if t >= batas_ms}
    sesi_user = defaultdict(list)
    for x in sesi:
        sesi_user[x.user_id].append(_utc(x.created_at))

    def aktif_terakhir(u):
        t = [*sesi_user.get(u.id, [])]
        if terakhir.get(u.id):
            t.append(datetime.fromtimestamp(terakhir[u.id] / 1000, timezone.utc))
        return max(t).isoformat() if t else None

    akun = sorted(({
        "username": u.username, "nama": u.nama, "avatar": u.avatar, "warna": u.warna, "dibuat": _utc(u.created_at).isoformat(),
        "aktif": aktif_terakhir(u), "punya_kode": bool(u.pemulihan_hash),
        "rak": per_user[u.id]["rak"], "sorotan": per_user[u.id]["sorotan"], "penanda": per_user[u.id]["penanda"],
        "koleksi": per_user[u.id]["koleksi"],
    } for u in users), key=lambda a: a["aktif"] or a["dibuat"], reverse=True)

    from .akun import BATAS, JENDELA, _GAGAL
    t0 = time.time() - JENDELA
    terkunci = sum(1 for k, q in _GAGAL.items() if k.startswith("u:") and sum(1 for x in q if x >= t0) >= BATAS)

    # ------------------------------------------------ deret harian
    baru = Counter(_utc(u.created_at).astimezone().date().isoformat() for u in users)
    harian = [{
        "tgl": t, "halaman": halaman_hari.get(t, 0),
        "pencarian": per_hari[t]["cari_judul"] + per_hari[t]["cari_cerita"],
        "dibuka": per_hari[t]["buka_buku"], "daftar": baru.get(t, 0),
    } for t in tanggal]

    lokasi_dir = STORAGE_DIR / "lokasi"
    jumlah = lambda j: sum(v[j] for v in per_hari.values())   # noqa: E731
    return {
        "hari": hari,
        "dibuat": now.isoformat(),
        "ringkasan": {
            "pengguna": len(users),
            "pengguna_baru": sum(1 for u in users if _utc(u.created_at) >= sejak),
            "aktif_7_hari": len(aktif_7),
            "sesi_aktif": len(sesi_aktif),
            "buku": len(books),
            "bisa_dibaca": sum(1 for b in books.values() if b["bisa_dibaca"]),
            "halaman_dibaca": sum(h["halaman"] for h in harian),
            "buku_dibuka": jumlah("buka_buku"),
            "pencarian": jumlah("cari_judul") + jumlah("cari_cerita"),
            "pencarian_tanpa_hasil": sum(len(v) for j in kueri for v in kueri[j].values() if max(v) == 0),
            "unduh_opds": jumlah("unduh_opds"),
            "sorotan": sum(sorot_buku.values()),
            "penanda": sum(c["penanda"] for c in per_user.values()),
            "koleksi": sum(c["koleksi"] for c in per_user.values()),
            "punya_target": target,
        },
        "harian": harian,
        "buku_populer": populer[:15],
        "kueri_judul": top_kueri("cari_judul"),
        "kueri_cerita": top_kueri("cari_cerita"),
        "kueri_nol": sorted(top_kueri("cari_judul", True) + top_kueri("cari_cerita", True),
                            key=lambda r: -r["jumlah"])[:15],
        "sorotan_populer": sorotan_populer,
        "akun": akun[:30],
        "keamanan": {
            "masuk": jumlah("masuk"), "masuk_gagal": jumlah("masuk_gagal"), "pulihkan": jumlah("pulihkan"),
            "akun_terkunci_sekarang": terkunci, "tanpa_kode_pemulihan": sum(1 for u in users if not u.pemulihan_hash),
        },
        "sistem": {
            "versi": request.app.version, "python": platform.python_version(),
            "nyala_sejak": datetime.fromtimestamp(MULAI, timezone.utc).isoformat(),
            "database": _ukuran(DB_PATH), "berkas_buku": _ukuran(STORAGE_DIR / "ebooks"),
            "sampul": _ukuran(STORAGE_DIR / "covers"), "lokasi_tersimpan": len(list(lokasi_dir.glob("*.json"))) if lokasi_dir.is_dir() else 0,
            "peristiwa": len(peristiwa), "pid": os.getpid(), "platform": sys.platform,
        },
    }
