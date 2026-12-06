"""Pengiriman email (tautan reset kata sandi, kode verifikasi email) lewat SMTP.

Isi salah satu:

1. berkas ``storage/email.json``::

       {"host": "smtp.gmail.com", "port": 587, "user": "akun@gmail.com",
        "sandi": "sandi aplikasi 16 huruf", "dari": "Bookshelf <akun@gmail.com>",
        "alamat": "https://nama.tailnet.ts.net"}

2. atau variabel lingkungan ``BOOKSHELF_SMTP_HOST``, ``BOOKSHELF_SMTP_PORT``, ``BOOKSHELF_SMTP_USER``,
   ``BOOKSHELF_SMTP_SANDI``, ``BOOKSHELF_SMTP_DARI``, ``BOOKSHELF_SMTP_ALAMAT``.

``alamat`` adalah alamat Bookshelf yang dibuka pembaca; tautan reset di email memakai alamat ini. Sengaja tidak
diambil dari header Host permintaan: header itu bisa dipalsukan, sehingga tautan di email korban bisa
mengarah ke situs penyerang dan tokennya bocor ("password reset poisoning"). Tanpa ``alamat``, email dianggap
belum diatur.

Port 465 memakai SSL langsung; port lain memakai STARTTLS. Untuk Gmail, sandinya adalah "sandi aplikasi"
(Akun Google → Keamanan → Verifikasi 2 Langkah → Sandi aplikasi), bukan sandi akun Google.

Untuk pengujian: ``BOOKSHELF_SMTP_UJI=1`` menyimpan email ke ``KOTAK_UJI`` (dan ``storage/kotak-uji.jsonl``)
alih-alih mengirimnya.
"""
from __future__ import annotations

import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

from ..config import STORAGE_DIR

BERKAS = STORAGE_DIR / "email.json"
KOTAK_UJI: list[dict] = []
EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


def _uji() -> bool:
    return os.environ.get("BOOKSHELF_SMTP_UJI") == "1"


def pengaturan() -> dict | None:
    if _uji():
        return {"host": "uji", "port": 0, "user": "", "sandi": "", "dari": "Bookshelf <uji@bookshelf.test>",
                "alamat": os.environ.get("BOOKSHELF_SMTP_ALAMAT", "https://bookshelf.test").rstrip("/")}
    data: dict = {}
    if BERKAS.exists():
        try:
            data = json.loads(BERKAS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
    env = {k: os.environ.get(f"BOOKSHELF_SMTP_{k.upper()}") for k in ("host", "port", "user", "sandi", "dari", "alamat")}
    data.update({k: v for k, v in env.items() if v})
    if not data.get("host"):
        return None
    data["port"] = int(data.get("port") or 587)
    data.setdefault("user", "")
    data.setdefault("sandi", "")
    data["dari"] = data.get("dari") or data["user"]
    data["alamat"] = str(data.get("alamat") or "").strip().rstrip("/")
    if not re.match(r"^https?://[^/\s]+$", data["alamat"]):
        return None                     # tanpa alamat situs, tautan reset tidak bisa dibuat dengan aman
    return data if data["dari"] else None


def aktif() -> bool:
    return pengaturan() is not None


def email_sah(alamat: str) -> bool:
    return bool(EMAIL_RE.match(alamat or "")) and len(alamat) <= 254


def samarkan(alamat: str | None) -> str | None:
    """rizqi@gmail.com -> r***@gmail.com"""
    if not alamat or "@" not in alamat:
        return None
    nama, domain = alamat.split("@", 1)
    return f"{nama[:1]}***@{domain}"


def kirim(ke: str, subjek: str, teks: str, html: str | None = None) -> None:
    """Kirim email (teks biasa, plus versi HTML kalau ada). Melempar RuntimeError kalau pengiriman gagal atau belum diatur."""
    cfg = pengaturan()
    if not cfg:
        raise RuntimeError("Pengiriman email belum diatur.")
    if _uji():
        surat = {"ke": ke, "subjek": subjek, "teks": teks, "html": html}
        KOTAK_UJI.append(surat)
        try:
            with open(STORAGE_DIR / "kotak-uji.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(surat, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return
    msg = EmailMessage()
    msg["From"] = cfg["dari"]
    msg["To"] = ke
    msg["Subject"] = subjek
    msg.set_content(teks)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        konteks = ssl.create_default_context()
        if cfg["port"] == 465:
            with smtplib.SMTP_SSL(cfg["host"], cfg["port"], context=konteks, timeout=20) as smtp:
                if cfg["user"]:
                    smtp.login(cfg["user"], cfg["sandi"])
                smtp.send_message(msg, from_addr=parseaddr(cfg["dari"])[1] or cfg["user"])
        else:
            with smtplib.SMTP(cfg["host"], cfg["port"], timeout=20) as smtp:
                smtp.starttls(context=konteks)
                if cfg["user"]:
                    smtp.login(cfg["user"], cfg["sandi"])
                smtp.send_message(msg, from_addr=parseaddr(cfg["dari"])[1] or cfg["user"])
    except (OSError, smtplib.SMTPException) as e:
        raise RuntimeError(f"Email gagal dikirim: {e.__class__.__name__}") from e
