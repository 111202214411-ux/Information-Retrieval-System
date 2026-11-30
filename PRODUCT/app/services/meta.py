"""Pratinjau tautan (Open Graph): saat tautan /?buku=12, /?seri=..., atau /baca/12 dibagikan
ke WhatsApp, Telegram, X, dan sebagainya, yang muncul adalah judul, sinopsis singkat, dan
sampul buku. Aplikasi pengirim pratinjau tidak menjalankan JavaScript, jadi tag-nya ditulis
server langsung ke dalam HTML (menggantikan penanda <!--META--> di index.html/reader.html).
"""
from __future__ import annotations

from html import escape

SITE = "Bookshelf"
DEFAULT_TITLE = "Bookshelf — novel dan komik, temukan cerita berikutnya"
DEFAULT_DESC = ("Rak buku digital untuk pembaca fiksi: jelajahi novel dan komik per genre, "
                "cari walau hanya ingat ceritanya, dan baca buku yang tersedia gratis.")


def _short(text: str | None, n: int = 180) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def tags(base: str, url: str, title: str, desc: str, image: str | None, kind: str = "website") -> str:
    img = image or f"{base}/static/og.png"
    card = "summary_large_image" if not image else "summary"
    rows = [
        f"<title>{escape(title)}</title>",
        f'<meta name="description" content="{escape(desc)}">',
        f'<link rel="canonical" href="{escape(url)}">',
        f'<meta property="og:site_name" content="{SITE}">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(desc)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:image" content="{escape(img)}">',
        '<meta property="og:locale" content="id_ID">',
        f'<meta name="twitter:card" content="{card}">',
        f'<meta name="twitter:title" content="{escape(title)}">',
        f'<meta name="twitter:description" content="{escape(desc)}">',
        f'<meta name="twitter:image" content="{escape(img)}">',
    ]
    return "\n  ".join(rows)


def for_page(svc, base: str, path: str, buku: int | None = None, seri: str | None = None,
             membaca: bool = False) -> str:
    base = base.rstrip("/")
    b = svc.by_id.get(buku) if buku else None
    if b:
        jenis = "Komik" if b["jenis"] == "komik" else "Novel"
        title = f"{'Membaca ' if membaca else ''}{b['judul']} — {b['pengarang']} | {SITE}"
        desc = _short(b["sinopsis"]) or f"{jenis} {b['genre'].lower()} oleh {b['pengarang']}."
        if b["bisa_dibaca"] and not membaca:
            desc = _short(f"Baca gratis di Bookshelf. {desc}")
        image = f"{base}{b['sampul']}" if b["sampul"] else None
        url = f"{base}/baca/{b['id']}" if membaca else f"{base}/?buku={b['id']}"
        return tags(base, url, title, desc, image, "book")
    s = svc.series(seri) if seri else None
    if s:
        first = s["buku"][0]
        title = f"Seri {s['nama']} ({s['jumlah']} jilid) | {SITE}"
        desc = _short(first["sinopsis"]) or f"Semua jilid seri {s['nama']}."
        image = f"{base}{first['sampul']}" if first["sampul"] else None
        return tags(base, f"{base}/?seri={seri}", title, desc, image, "book")
    return tags(base, f"{base}{path}", DEFAULT_TITLE, DEFAULT_DESC, None)
