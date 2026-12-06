"""Akun pembaca dan sinkronisasi data (tahap 4).

Menjelajah katalog boleh tanpa akun; membaca, Rak Saya, sorotan, penanda, dan sinkronisasi wajib masuk
(lihat app/gerbang.py). Data baca disinkronkan lewat /api/sinkron sehingga ikut ke perangkat lain.

Keamanan:
- kata sandi disimpan sebagai hash scrypt; sesi disimpan sebagai hash token;
- cookie sesi HttpOnly + SameSite=Lax (+ Secure di HTTPS);
- endpoint yang mengubah data hanya menerima JSON (formulir dari situs lain tidak bisa mengirim JSON
  tanpa izin CORS), jadi tidak bisa dipicu dari situs lain;
- percobaan masuk yang gagal dibatasi per nama pengguna dan per alamat IP.
"""
from __future__ import annotations

import json
import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, delete, select

from ..config import BAHASA
from ..db import engine
from ..models import DataPembaca, User
from ..services import akun as A
from ..services import pantau, surat_akun, surel

router = APIRouter(tags=["akun"])

JENIS_DATA = ("rak", "progres", "sorotan", "penanda", "koleksi", "harian", "pengaturan")
MAKS_ITEM = 5000            # per permintaan sinkron
MAKS_ISI = 20_000           # byte JSON per item (sorotan + catatan panjang masih muat)
MAKS_PER_JENIS = 20_000     # per akun

# ------------------------------------------------------------------ pembatas percobaan masuk
_GAGAL: dict[str, deque] = defaultdict(deque)
JENDELA, BATAS = 10 * 60, 10


def _terlalu_sering(*kunci: str) -> bool:
    now = time.time()
    for k in kunci:
        q = _GAGAL[k]
        while q and q[0] < now - JENDELA:
            q.popleft()
        if len(q) >= BATAS:
            return True
    return False


def _catat_gagal(*kunci: str) -> None:
    for k in kunci:
        _GAGAL[k].append(time.time())


# ------------------------------------------------------------------ bantu

def _json_saja(request: Request) -> None:
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "Kirim data sebagai JSON.")


def _token(request: Request) -> str | None:
    return request.cookies.get(A.COOKIE)


def pengguna(request: Request, s: Session) -> User | None:
    return A.user_dari_token(s, _token(request))


def wajib_masuk(request: Request, s: Session) -> User:
    u = pengguna(request, s)
    if not u:
        raise HTTPException(401, "Silakan masuk ke akun Anda terlebih dahulu.")
    return u


def _pasang_cookie(resp: Response, request: Request, token: str) -> None:
    resp.set_cookie(A.COOKIE, token, max_age=int(A.UMUR_SESI.total_seconds()), httponly=True,
                    samesite="lax", secure=_https(request), path="/")


def _https(request: Request) -> bool:
    """HTTPS langsung, atau lewat tunnel/proxy HTTPS (Cloudflare Tunnel meneruskan sebagai http + X-Forwarded-Proto)."""
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"


# karakter profil yang boleh dipilih (gambarnya ada di static/avatar.js)
KARAKTER = ("kesatria", "penyihir", "astronot", "detektif", "ninja", "beo",
            "penyelam", "pesulap", "anjingpilot", "ratulebah",
            "kucing", "burunghantu", "rubah", "beruang", "panda", "penguin", "kelinci", "orangutan", "komodo", "katak",
            "gajah", "harimau", "koala", "rusa", "bebek", "kurakura",
            "naga", "robot", "unicorn", "alien", "burungapi", "jamur", "bintang", "ufo",
            "hantu", "tawa", "vampir", "labu", "mumi", "kelelawar", "roti", "donat")
WARNA = ("hijau", "biru", "ungu", "merah", "jingga", "kuning", "merahmuda", "abu",
         "toska", "birutua", "coklat", "zaitun")


def _profil(u: User) -> dict:
    return {"masuk": True, "username": u.username, "nama": u.nama,
            "avatar": u.avatar, "warna": u.warna, "bahasa": u.bahasa,
            # email akun (untuk lupa kata sandi), email baru yang menunggu kode verifikasi, dan apakah server bisa mengirim email
            "email": u.email, "email_tunda": u.email_tunda, "email_aktif": surel.aktif()}


def _email_dipakai(s: Session, alamat: str, kecuali: int | None = None) -> bool:
    for u in s.exec(select(User).where(User.email == alamat)):
        if u.id != kecuali:
            return True
    return False


# pengiriman email dibatasi tersendiri, per JENDELA: paling banyak BATAS_SUREL per akun/alamat dan
# BATAS_SUREL_IP per IP (lebih longgar: lewat tunnel, semua pembaca bisa tampak dari IP yang sama)
_SUREL: dict[str, deque] = defaultdict(deque)
BATAS_SUREL = 3
BATAS_SUREL_IP = 10


def _boleh_kirim_surel(*kunci: str) -> bool:
    now = time.time()
    for k in kunci:
        q = _SUREL[k]
        while q and q[0] < now - JENDELA:
            q.popleft()
        if len(q) >= (BATAS_SUREL if k.startswith("u:") else BATAS_SUREL_IP):
            return False
    for k in kunci:
        _SUREL[k].append(now)
    return True


def _kirim_reset(u: User, bahasa: str | None = None) -> None:
    """Kirim tautan reset kata sandi ke email akun (token lama, kalau ada, langsung tidak berlaku)."""
    token = A.buat_token_reset()
    tautan = f"{surel.pengaturan()['alamat']}/masuk?reset={token}"
    subjek, teks, html = surat_akun.reset(u.nama, u.username, tautan, A.RESET_BERLAKU // 60, bahasa or u.bahasa)
    surel.kirim(u.email, subjek, teks, html)
    u.surel_kode_hash, u.surel_kode_sampai, u.surel_kode_untuk = A.hash_token_reset(token), time.time() + A.RESET_BERLAKU, "reset"


def _kirim_verifikasi(u: User, ke: str, bahasa: str | None = None) -> None:
    kode = A.buat_kode_surel()
    subjek, teks, html = surat_akun.verifikasi(u.nama, u.username, kode, A.SUREL_BERLAKU // 60, bahasa or u.bahasa)
    surel.kirim(ke, subjek, teks, html)
    u.surel_kode_hash, u.surel_kode_sampai, u.surel_kode_untuk = A.hash_sandi(kode), time.time() + A.SUREL_BERLAKU, "verifikasi"


# ------------------------------------------------------------------ akun

class Daftar(BaseModel):
    username: str = Field(max_length=64)
    email: str = Field(max_length=254)
    sandi: str = Field(max_length=256)
    nama: str = Field("", max_length=60)


class Masuk(BaseModel):
    username: str = Field(max_length=254)          # nama pengguna atau email
    sandi: str = Field(max_length=256)


class GantiSandi(BaseModel):
    lama: str = Field(max_length=256)
    baru: str = Field(max_length=256)


class Konfirmasi(BaseModel):
    sandi: str = Field(max_length=256)


class Reset(BaseModel):
    token: str = Field(max_length=128)
    baru: str = Field(max_length=256)


class CekReset(BaseModel):
    token: str = Field(max_length=128)


class Profil(BaseModel):
    nama: str | None = Field(None, max_length=200)
    avatar: str | None = Field(None, max_length=32)     # "" = kembali ke huruf awal nama
    warna: str | None = Field(None, max_length=32)
    bahasa: str | None = Field(None, max_length=8)


@router.post("/api/akun/profil")
def ubah_profil(body: Profil, request: Request):
    """Ubah nama tampilan, karakter profil, warna latarnya, dan bahasa tampilan (yang tidak dikirim tidak berubah)."""
    _json_saja(request)
    if body.avatar not in (None, "", *KARAKTER):
        raise HTTPException(422, "Karakter tidak dikenal.")
    if body.warna not in (None, *WARNA):
        raise HTTPException(422, "Warna tidak dikenal.")
    if body.bahasa not in (None, *BAHASA):
        raise HTTPException(422, "Bahasa ini tidak dikenali.")
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        if body.nama is not None:
            nama = " ".join(body.nama.split())
            if not nama:
                raise HTTPException(422, "Silakan isi nama tampilan Anda.")
            if len(nama) > 60:
                raise HTTPException(422, "Nama tampilan paling banyak 60 karakter.")
            u.nama = nama
        if body.avatar is not None:
            u.avatar = body.avatar or None
        if body.warna is not None:
            u.warna = body.warna
        if body.bahasa is not None:
            u.bahasa = body.bahasa
        s.add(u)
        s.commit()
        s.refresh(u)
        return _profil(u)


@router.get("/api/akun/saya")
def saya(request: Request):
    with Session(engine) as s:
        u = pengguna(request, s)
        return _profil(u) if u else {"masuk": False}


@router.post("/api/akun/daftar", status_code=201)
def daftar(body: Daftar, request: Request, response: Response):
    _json_saja(request)
    username = A.normal_username(body.username)
    if not A.USERNAME_RE.match(username):
        raise HTTPException(422, "Nama pengguna 3–32 karakter: huruf kecil, angka, titik, atau garis bawah.")
    if len(body.sandi) < A.SANDI_MIN:
        raise HTTPException(422, f"Kata sandi perlu minimal {A.SANDI_MIN} karakter.")
    if body.sandi.strip().lower() == username:
        raise HTTPException(422, "Demi keamanan, kata sandi tidak boleh sama dengan nama pengguna.")
    email = A.normal_email(body.email)
    if not surel.email_sah(email):
        raise HTTPException(422, "Alamat email sepertinya belum benar. Coba periksa lagi.")
    with Session(engine) as s:
        if s.exec(select(User).where(User.username == username)).first():
            raise HTTPException(409, "Nama pengguna ini sudah dipakai. Coba nama lain.")
        if _email_dipakai(s, email):
            raise HTTPException(409, "Email ini sudah terdaftar di akun lain. Kalau itu akun Anda, silakan masuk atau pakai Lupa kata sandi.")
        u = User(username=username, email=email, nama=(body.nama.strip() or username)[:60], sandi_hash=A.hash_sandi(body.sandi))
        s.add(u)
        s.commit()
        s.refresh(u)
        _pasang_cookie(response, request, A.buat_sesi(s, u))
        pantau.catat("daftar")
        return _profil(u)


@router.post("/api/akun/masuk")
def masuk(body: Masuk, request: Request, response: Response):
    _json_saja(request)
    username = A.normal_email(body.username) if "@" in body.username else A.normal_username(body.username)
    ip = request.client.host if request.client else "?"
    if _terlalu_sering(f"u:{username}", f"ip:{ip}"):
        raise HTTPException(429, "Terlalu banyak percobaan. Demi keamanan akun Anda, tunggu beberapa menit lalu coba lagi.")
    with Session(engine) as s:
        kolom = User.email if "@" in username else User.username        # masuk dengan nama pengguna atau email
        u = s.exec(select(User).where(kolom == username)).first()
        if not u or not A.cek_sandi(body.sandi, u.sandi_hash):
            _catat_gagal(f"u:{username}", f"ip:{ip}")
            pantau.catat("masuk_gagal")
            raise HTTPException(401, "Nama pengguna atau kata sandi belum cocok. Silakan periksa lagi.")
        _pasang_cookie(response, request, A.buat_sesi(s, u))
        pantau.catat("masuk")
        return _profil(u)


@router.post("/api/akun/keluar")
def keluar(request: Request, response: Response):
    with Session(engine) as s:
        A.hapus_sesi(s, _token(request))
    response.delete_cookie(A.COOKIE, path="/")
    return {"masuk": False}


@router.post("/api/akun/ganti-sandi")
def ganti_sandi(body: GantiSandi, request: Request, response: Response):
    _json_saja(request)
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        if not A.cek_sandi(body.lama, u.sandi_hash):
            raise HTTPException(401, "Kata sandi lama belum cocok.")
        if len(body.baru) < A.SANDI_MIN:
            raise HTTPException(422, f"Kata sandi perlu minimal {A.SANDI_MIN} karakter.")
        u.sandi_hash = A.hash_sandi(body.baru)
        s.add(u)
        s.commit()
        A.hapus_semua_sesi(s, u.id)              # perangkat lain harus masuk ulang
        A.lupakan_basic(u.id)
        _pasang_cookie(response, request, A.buat_sesi(s, u))
        return {"ok": True}


@router.get("/api/akun/lupa")
def lupa_info():
    """Apakah server ini bisa mengirim tautan reset lewat email."""
    return {"email_aktif": surel.aktif()}


class LupaKirim(BaseModel):
    email: str = Field(max_length=254)             # email akun (nama pengguna juga diterima)
    bahasa: str | None = Field(None, max_length=8) # bahasa tampilan saat meminta (bahasa emailnya)


@router.post("/api/akun/lupa/kirim")
def lupa_kirim(body: LupaKirim, request: Request):
    """Kirim tautan reset ke email akun. Jawabannya selalu sama, akunnya ada atau tidak,
    supaya halaman ini tidak bisa dipakai untuk menebak siapa yang punya akun."""
    _json_saja(request)
    if not surel.aktif():
        raise HTTPException(503, "Maaf, Bookshelf belum bisa mengirim email saat ini.")
    isian = body.email.strip()
    kunci = A.normal_email(isian) if "@" in isian else A.normal_username(isian)
    ip = request.client.host if request.client else "?"
    if not _boleh_kirim_surel(f"u:{kunci}", f"ip:{ip}"):
        raise HTTPException(429, "Permintaan Anda sudah cukup banyak. Tunggu beberapa menit lalu coba lagi.")
    with Session(engine) as s:
        kolom = User.email if "@" in kunci else User.username
        u = s.exec(select(User).where(kolom == kunci)).first()
        if u and u.email:
            try:
                _kirim_reset(u, body.bahasa)
                s.add(u)
                s.commit()
            except RuntimeError:
                raise HTTPException(502, "Maaf, email belum berhasil dikirim. Silakan coba lagi sebentar lagi.")
        pantau.catat("lupa_email")
    return {"ok": True}


def _user_reset(s: Session, token: str) -> User | None:
    if not token or len(token) < 20:
        return None
    u = s.exec(select(User).where(User.surel_kode_hash == A.hash_token_reset(token))).first()
    if u and u.surel_kode_untuk == "reset" and (u.surel_kode_sampai or 0) > time.time():
        return u
    return None


@router.post("/api/akun/reset/cek")
def cek_reset(body: CekReset, request: Request):
    """Dipanggil saat tautan reset dibuka: masih berlaku? (untuk menampilkan nama akunnya)."""
    _json_saja(request)
    with Session(engine) as s:
        u = _user_reset(s, body.token)
        if not u:
            raise HTTPException(410, "Tautan ini sudah kedaluwarsa atau sudah pernah dipakai. Silakan minta tautan baru.")
        return {"username": u.username}


@router.post("/api/akun/reset")
def reset_sandi(body: Reset, request: Request, response: Response):
    """Tautan reset dari email -> kata sandi baru. Tautan langsung hangus, semua sesi lama diputus."""
    _json_saja(request)
    ip = request.client.host if request.client else "?"
    if _terlalu_sering(f"ip:{ip}"):
        raise HTTPException(429, "Terlalu banyak percobaan. Demi keamanan akun Anda, tunggu beberapa menit lalu coba lagi.")
    if len(body.baru) < A.SANDI_MIN:
        raise HTTPException(422, f"Kata sandi baru perlu minimal {A.SANDI_MIN} karakter.")
    with Session(engine) as s:
        u = _user_reset(s, body.token)
        if not u:
            _catat_gagal(f"ip:{ip}")
            raise HTTPException(410, "Tautan ini sudah kedaluwarsa atau sudah pernah dipakai. Silakan minta tautan baru.")
        u.sandi_hash = A.hash_sandi(body.baru)
        u.surel_kode_hash = u.surel_kode_sampai = u.surel_kode_untuk = None
        s.add(u)
        s.commit()
        A.hapus_semua_sesi(s, u.id)
        A.lupakan_basic(u.id)
        _pasang_cookie(response, request, A.buat_sesi(s, u))
        pantau.catat("pulihkan")
        return _profil(u)


class PasangEmail(BaseModel):
    email: str = Field(max_length=254)
    sandi: str = Field(max_length=256)
    bahasa: str | None = Field(None, max_length=8)


class VerifikasiEmail(BaseModel):
    kode: str = Field(max_length=16)


@router.post("/api/akun/email")
def pasang_email(body: PasangEmail, request: Request):
    """Pasang/ganti email akun (perlu kata sandi). Kalau server bisa mengirim email, alamat baru diverifikasi
    dulu dengan kode 6 angka (email lama tetap berlaku sampai saat itu); kalau belum, langsung disimpan."""
    _json_saja(request)
    alamat = A.normal_email(body.email)
    if not surel.email_sah(alamat):
        raise HTTPException(422, "Alamat email sepertinya belum benar. Coba periksa lagi.")
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        if not A.cek_sandi(body.sandi, u.sandi_hash):
            raise HTTPException(401, "Kata sandi belum cocok.")
        if _email_dipakai(s, alamat, kecuali=u.id):
            raise HTTPException(409, "Email ini sudah terdaftar di akun lain. Kalau itu akun Anda, silakan masuk atau pakai Lupa kata sandi.")
        if alamat == u.email:
            u.email_tunda = None
        elif not surel.aktif():
            u.email, u.email_tunda = alamat, None
        else:
            ip = request.client.host if request.client else "?"
            if not _boleh_kirim_surel(f"u:{u.username}", f"ip:{ip}"):
                raise HTTPException(429, "Permintaan Anda sudah cukup banyak. Tunggu beberapa menit lalu coba lagi.")
            try:
                _kirim_verifikasi(u, alamat, body.bahasa)
            except RuntimeError:
                raise HTTPException(502, "Maaf, email belum berhasil dikirim. Periksa alamatnya, lalu coba lagi.")
            u.email_tunda = alamat
        s.add(u)
        s.commit()
        return _profil(u)


@router.post("/api/akun/email/verifikasi")
def verifikasi_email(body: VerifikasiEmail, request: Request):
    _json_saja(request)
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        k = f"u:{u.username}:email"
        if _terlalu_sering(k):
            raise HTTPException(429, "Terlalu banyak percobaan. Demi keamanan akun Anda, tunggu beberapa menit lalu coba lagi.")
        ok = (u.email_tunda and u.surel_kode_untuk == "verifikasi" and (u.surel_kode_sampai or 0) > time.time()
              and A.cek_kode_surel(body.kode, u.surel_kode_hash))
        if not ok:
            _catat_gagal(k)
            raise HTTPException(401, "Kode belum cocok atau sudah kedaluwarsa.")
        if _email_dipakai(s, u.email_tunda, kecuali=u.id):
            raise HTTPException(409, "Email ini sudah terdaftar di akun lain. Kalau itu akun Anda, silakan masuk atau pakai Lupa kata sandi.")
        u.email, u.email_tunda = u.email_tunda, None
        u.surel_kode_hash = u.surel_kode_sampai = u.surel_kode_untuk = None
        s.add(u)
        s.commit()
        pantau.catat("email_dipasang")
        return _profil(u)


@router.post("/api/akun/email/batal")
def batal_email(request: Request):
    """Batalkan penggantian email yang belum diverifikasi."""
    _json_saja(request)
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        u.email_tunda = None
        if u.surel_kode_untuk == "verifikasi":
            u.surel_kode_hash = u.surel_kode_sampai = u.surel_kode_untuk = None
        s.add(u)
        s.commit()
        return _profil(u)


@router.get("/api/akun/ekspor")
def ekspor(request: Request):
    """Semua data akun sebagai JSON (unduh salinan data sendiri)."""
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        rows = s.exec(select(DataPembaca).where(DataPembaca.user_id == u.id, DataPembaca.isi.is_not(None))).all()
        out = {"akun": {"username": u.username, "nama": u.nama, "avatar": u.avatar, "warna": u.warna,
                        "bahasa": u.bahasa, "dibuat": u.created_at.isoformat()},
               **{j: {} for j in JENIS_DATA}}
        for r in rows:
            out[r.jenis][r.kunci] = {**json.loads(r.isi), "t": r.t}
        return JSONResponse(out, headers={"Content-Disposition": f'attachment; filename="bookshelf-{u.username}.json"'})


@router.post("/api/akun/hapus")
def hapus_akun(body: Konfirmasi, request: Request, response: Response):
    """Hapus akun beserta semua datanya. Butuh kata sandi."""
    _json_saja(request)
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        if not A.cek_sandi(body.sandi, u.sandi_hash):
            raise HTTPException(401, "Kata sandi belum cocok.")
        s.exec(delete(DataPembaca).where(DataPembaca.user_id == u.id))
        A.hapus_semua_sesi(s, u.id)
        A.lupakan_basic(u.id)
        s.delete(u)
        s.commit()
    response.delete_cookie(A.COOKIE, path="/")
    return {"masuk": False}


# ------------------------------------------------------------------ sinkronisasi

class Item(BaseModel):
    jenis: str
    kunci: str = Field(max_length=120)
    isi: dict | None = None        # None = dihapus
    t: int = Field(ge=0)


class Sinkron(BaseModel):
    sejak: int = 0                 # nilai "sekarang" dari sinkron sebelumnya (0 = semuanya)
    data: list[Item] = Field(default_factory=list, max_length=MAKS_ITEM)


@router.post("/api/sinkron")
def sinkron(body: Sinkron, request: Request):
    """Gabungkan perubahan dari browser dengan data di server; yang lebih baru (t) menang.

    Balasan berisi semua data yang berubah di server sejak `sejak`, termasuk penghapusan,
    plus `sekarang` untuk dipakai sebagai `sejak` pada sinkron berikutnya.
    """
    _json_saja(request)
    sekarang = int(time.time() * 1000)
    with Session(engine) as s:
        u = wajib_masuk(request, s)
        batas_t = sekarang + 5 * 60 * 1000       # jam perangkat yang terlalu maju tidak boleh "menang selamanya"
        for it in body.data:
            if it.jenis not in JENIS_DATA:
                raise HTTPException(422, f"Jenis data tidak dikenal: {it.jenis}")
            isi = None if it.isi is None else json.dumps(it.isi, ensure_ascii=False, separators=(",", ":"))
            if isi is not None and len(isi.encode()) > MAKS_ISI:
                raise HTTPException(413, "Datanya terlalu besar untuk disimpan, misalnya catatan sorotan yang sangat panjang.")
            t = min(it.t, batas_t)
            row = s.get(DataPembaca, (u.id, it.jenis, it.kunci))
            if row is None:
                if isi is None:
                    continue                         # menghapus yang memang belum ada
                jumlah = len(s.exec(select(DataPembaca.kunci).where(
                    DataPembaca.user_id == u.id, DataPembaca.jenis == it.jenis)).all())
                if jumlah >= MAKS_PER_JENIS:
                    raise HTTPException(413, "Data di akun ini sudah mencapai batas maksimum.")
                s.add(DataPembaca(user_id=u.id, jenis=it.jenis, kunci=it.kunci, isi=isi, t=t, diterima=sekarang))
            elif t > row.t:
                row.isi, row.t, row.diterima = isi, t, sekarang
                s.add(row)
        s.commit()
        rows = s.exec(select(DataPembaca).where(DataPembaca.user_id == u.id,
                                                DataPembaca.diterima >= body.sejak)).all()
        return {
            "sekarang": sekarang,
            "data": [{"jenis": r.jenis, "kunci": r.kunci, "isi": json.loads(r.isi) if r.isi else None, "t": r.t}
                     for r in rows],
        }
