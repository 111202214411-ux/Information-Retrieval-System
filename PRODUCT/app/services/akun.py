"""Akun pembaca: kata sandi (scrypt) dan sesi berbasis cookie."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from ..models import Sesi, User

COOKIE = "bookshelf_sesi"
UMUR_SESI = timedelta(days=60)
USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,32}$")
SANDI_MIN = 8
_N, _R, _P = 2 ** 14, 8, 1


def hash_sandi(sandi: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(sandi.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${h.hex()}"


def cek_sandi(sandi: str, tersimpan: str) -> bool:
    try:
        _, n, r, p, salt, h = tersimpan.split("$")
        got = hashlib.scrypt(sandi.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, TypeError):
        return False


def _th(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normal_username(u: str) -> str:
    return (u or "").strip().lower()


def buat_sesi(s: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    s.add(Sesi(token_hash=_th(token), user_id=user.id, created_at=now, expires_at=now + UMUR_SESI))
    s.commit()
    return token


def user_dari_token(s: Session, token: str | None) -> User | None:
    if not token:
        return None
    sesi = s.get(Sesi, _th(token))
    if not sesi:
        return None
    exp = sesi.expires_at if sesi.expires_at.tzinfo else sesi.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        s.delete(sesi)
        s.commit()
        return None
    return s.get(User, sesi.user_id)


def hapus_sesi(s: Session, token: str | None) -> None:
    if token and (sesi := s.get(Sesi, _th(token))):
        s.delete(sesi)
        s.commit()


def hapus_semua_sesi(s: Session, user_id: int) -> None:
    for sesi in s.exec(select(Sesi).where(Sesi.user_id == user_id)).all():
        s.delete(sesi)
    s.commit()


# ------------------------------------------------------------------ HTTP Basic (untuk aplikasi OPDS)
# Aplikasi pembaca ebook (KOReader, Thorium, ...) tidak memakai cookie; mereka mengirim nama pengguna
# dan kata sandi lewat header Authorization: Basic. Supaya tidak menghitung scrypt di setiap permintaan,
# pasangan yang benar diingat sebentar (hanya hash-nya, di memori).
import base64
import time as _time

_BASIC_OK: dict[str, tuple[int, float]] = {}
BASIC_TTL = 10 * 60


def user_dari_basic(s: Session, header: str | None) -> User | None:
    if not header or not header.lower().startswith("basic "):
        return None
    try:
        username, sandi = base64.b64decode(header[6:].strip()).decode("utf-8").split(":", 1)
    except (ValueError, UnicodeDecodeError):
        return None
    username = normal_username(username)
    kunci = hashlib.sha256(f"{username}\0{sandi}".encode()).hexdigest()
    hit = _BASIC_OK.get(kunci)
    if hit and hit[1] > _time.time():
        return s.get(User, hit[0])
    u = s.exec(select(User).where(User.username == username)).first()
    if not u or not cek_sandi(sandi, u.sandi_hash):
        return None
    _BASIC_OK[kunci] = (u.id, _time.time() + BASIC_TTL)
    return u


def lupakan_basic(user_id: int) -> None:
    """Dipanggil saat kata sandi diganti atau akun dihapus."""
    for k, (uid, _) in list(_BASIC_OK.items()):
        if uid == user_id:
            del _BASIC_OK[k]


# ------------------------------------------------------------------ kode pemulihan (lupa kata sandi)
# Akun dipulihkan dengan kode acak 16 huruf/angka yang diberikan SAAT DAFTAR (pemiliknya menyimpannya), atau
# dibuat ulang dari jendela akun. Kode ini tidak kedaluwarsa, tetapi sekali pakai: setelah dipakai untuk
# membuat kata sandi baru, kode baru langsung diberikan. Server hanya menyimpan hash-nya.
# Kalau server punya pengaturan email (app/services/surel.py) dan pembaca sudah memasang email, kode 6 angka
# juga bisa dikirim ke email itu (berlaku SUREL_BERLAKU detik).
KODE_BERLAKU = 24 * 3600          # hanya untuk kode lama (sebelum Desember 2026) yang masih punya batas waktu
SUREL_BERLAKU = 15 * 60
_ABJAD = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # tanpa 0/O dan 1/I/L supaya tidak salah baca


def buat_kode_pemulihan() -> str:
    raw = "".join(secrets.choice(_ABJAD) for _ in range(16))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))


def normal_kode(kode: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", kode or "").upper()


def hash_kode(kode: str) -> str:
    return hash_sandi(normal_kode(kode))


def cek_kode(kode: str, tersimpan: str | None) -> bool:
    return bool(tersimpan) and cek_sandi(normal_kode(kode), tersimpan)


def sandi_sementara() -> str:
    return "-".join("".join(secrets.choice(_ABJAD.lower()) for _ in range(4)) for _ in range(3))


def buat_kode_surel() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def cek_kode_surel(kode: str, tersimpan: str | None) -> bool:
    angka = re.sub(r"\D", "", kode or "")
    return len(angka) == 6 and bool(tersimpan) and cek_sandi(angka, tersimpan)
