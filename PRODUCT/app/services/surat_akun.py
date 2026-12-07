"""Isi email akun (atur ulang kata sandi, verifikasi email): teks biasa + HTML sederhana.

Bahasanya mengikuti bahasa tampilan pembaca: Indonesia untuk "id", selain itu bahasa Inggris.
HTML memakai gaya inline dan tabel sederhana supaya tampil rapi di Gmail, Outlook, dan aplikasi email di HP;
teks biasa tetap ikut untuk aplikasi yang tidak menampilkan HTML.
"""
from __future__ import annotations

from html import escape

AKSEN = "#2F5D50"
TINTA = "#17231D"
LEMBUT = "#56625A"
LATAR = "#ECEFE6"
KERTAS = "#FFFFFF"
GARIS = "#D3D9CB"

TEKS = {
    "id": {
        "reset_subjek": "Atur ulang kata sandi akun Bookshelf Anda",
        "reset_judul": "Atur ulang kata sandi",
        "sapa": "Halo {nama},",
        "reset_terima": "Kami menerima permintaan untuk mengatur ulang kata sandi akun Bookshelf Anda (@{username}).",
        "reset_ajak": "Silakan klik tombol di bawah ini untuk membuat kata sandi baru.",
        "reset_tombol": "Buat kata sandi baru",
        "reset_tautan_teks": "Untuk membuat kata sandi baru, buka tautan berikut:",
        "reset_cadangan": "Jika tombol di atas tidak berfungsi, salin dan tempel tautan ini ke browser Anda:",
        "reset_batas": "Demi keamanan akun Anda, tautan ini hanya berlaku selama {menit} menit dan hanya dapat digunakan satu kali.",
        "reset_abaikan": "Jika Anda tidak merasa meminta pengaturan ulang kata sandi, Anda dapat mengabaikan email ini. "
                         "Kata sandi Anda tidak akan berubah dan akun Anda tetap aman.",
        "verif_subjek": "{kode} adalah kode verifikasi email Bookshelf Anda",
        "verif_judul": "Konfirmasi alamat email Anda",
        "verif_buka": "Terima kasih telah menambahkan alamat email ini ke akun Bookshelf Anda (@{username}). "
                      "Masukkan kode berikut di jendela akun untuk menyelesaikan konfirmasi:",
        "verif_batas": "Kode ini berlaku selama {menit} menit. Demi keamanan, jangan bagikan kode ini kepada siapa pun.",
        "verif_abaikan": "Jika Anda tidak merasa menambahkan email ini, abaikan saja pesan ini. Tidak ada perubahan pada akun mana pun.",
        "salam": "Salam hangat,",
        "tim": "Tim Bookshelf",
        "otomatis": "Email ini dikirim secara otomatis. Mohon tidak membalas email ini.",
    },
    "en": {
        "reset_subjek": "Reset your Bookshelf password",
        "reset_judul": "Reset your password",
        "sapa": "Hi {nama},",
        "reset_terima": "We received a request to reset the password for your Bookshelf account (@{username}).",
        "reset_ajak": "Click the button below to choose a new password.",
        "reset_tombol": "Choose a new password",
        "reset_tautan_teks": "To choose a new password, open this link:",
        "reset_cadangan": "If the button above doesn't work, copy and paste this link into your browser:",
        "reset_batas": "To keep your account safe, this link expires in {menit} minutes and can only be used once.",
        "reset_abaikan": "If you didn't ask to reset your password, you can safely ignore this email. "
                         "Your password won't change and your account remains secure.",
        "verif_subjek": "{kode} is your Bookshelf email verification code",
        "verif_judul": "Confirm your email address",
        "verif_buka": "Thank you for adding this email address to your Bookshelf account (@{username}). "
                      "Enter the code below in the account window to finish confirming it:",
        "verif_batas": "This code expires in {menit} minutes. For your security, please don't share it with anyone.",
        "verif_abaikan": "If you didn't add this email address, you can ignore this message. No account has been changed.",
        "salam": "Warm regards,",
        "tim": "The Bookshelf Team",
        "otomatis": "This is an automated message. Please do not reply to this email.",
    },
}


def _t(bahasa: str | None) -> dict:
    return TEKS["id" if bahasa == "id" else "en"]


def _bingkai(t: dict, judul: str, isi: str) -> str:
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(judul)}</title></head>
<body style="margin:0;padding:0;background:{LATAR};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{LATAR};padding:32px 12px;">
<tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;">
<tr><td style="padding:0 8px 16px;font:700 22px Georgia,'Times New Roman',serif;color:{AKSEN};">Bookshelf</td></tr>
<tr><td style="background:{KERTAS};border:1px solid {GARIS};border-radius:14px;padding:32px 28px;
  font:15px/1.6 -apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:{TINTA};">
<h1 style="margin:0 0 18px;font:700 24px/1.25 Georgia,'Times New Roman',serif;color:{TINTA};">{escape(judul)}</h1>
{isi}
<p style="margin:24px 0 0;">{escape(t["salam"])}<br><strong>{escape(t["tim"])}</strong></p>
</td></tr>
<tr><td style="padding:16px 8px 0;font:12px/1.5 -apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:{LEMBUT};">
{escape(t["otomatis"])}</td></tr>
</table></td></tr></table></body></html>"""


def _p(teks: str, warna: str = TINTA) -> str:
    return f'<p style="margin:0 0 16px;color:{warna};">{teks}</p>'


def reset(nama: str, username: str, tautan: str, menit: int, bahasa: str | None) -> tuple[str, str, str]:
    """(subjek, teks biasa, html) untuk email atur ulang kata sandi."""
    t = _t(bahasa)
    sapa = t["sapa"].format(nama=nama or username)
    terima = t["reset_terima"].format(username=username)
    batas = t["reset_batas"].format(menit=menit)
    teks = (f"{sapa}\n\n{terima}\n\n{t['reset_tautan_teks']}\n{tautan}\n\n{batas}\n\n{t['reset_abaikan']}\n\n"
            f"{t['salam']}\n{t['tim']}\n\n--\n{t['otomatis']}\n")
    tombol = (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 24px;"><tr>'
              f'<td style="border-radius:999px;background:{AKSEN};">'
              f'<a href="{escape(tautan)}" style="display:inline-block;padding:13px 26px;border-radius:999px;'
              f'font:600 15px -apple-system,\'Segoe UI\',Roboto,Helvetica,Arial,sans-serif;color:#F8F9F4;text-decoration:none;">'
              f'{escape(t["reset_tombol"])}</a></td></tr></table>')
    isi = (_p(escape(sapa)) + _p(escape(f"{terima} {t['reset_ajak']}")) + tombol + _p(escape(batas)) + _p(escape(t["reset_abaikan"]))
           + f'<p style="margin:20px 0 0;padding-top:16px;border-top:1px solid {GARIS};font-size:13px;color:{LEMBUT};">'
           f'{escape(t["reset_cadangan"])}<br><a href="{escape(tautan)}" style="color:{AKSEN};word-break:break-all;">{escape(tautan)}</a></p>')
    return t["reset_subjek"], teks, _bingkai(t, t["reset_judul"], isi)


def verifikasi(nama: str, username: str, kode: str, menit: int, bahasa: str | None) -> tuple[str, str, str]:
    """(subjek, teks biasa, html) untuk email kode verifikasi alamat email."""
    t = _t(bahasa)
    sapa = t["sapa"].format(nama=nama or username)
    buka = t["verif_buka"].format(username=username)
    batas = t["verif_batas"].format(menit=menit)
    teks = (f"{sapa}\n\n{buka}\n\n    {kode}\n\n{batas}\n\n{t['verif_abaikan']}\n\n"
            f"{t['salam']}\n{t['tim']}\n\n--\n{t['otomatis']}\n")
    kotak = (f'<p style="margin:8px 0 24px;padding:16px;border-radius:12px;background:{LATAR};text-align:center;'
             f'font:700 30px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:8px;color:{TINTA};">{escape(kode)}</p>')
    isi = _p(escape(sapa)) + _p(escape(buka)) + kotak + _p(escape(batas)) + _p(escape(t["verif_abaikan"]), LEMBUT)
    return t["verif_subjek"].format(kode=kode), teks, _bingkai(t, t["verif_judul"], isi)
