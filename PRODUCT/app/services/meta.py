"""Pratinjau tautan (Open Graph): saat tautan /?buku=12, /?seri=..., atau /baca/12 dibagikan
ke WhatsApp, Telegram, X, dan sebagainya, yang muncul adalah judul, sinopsis singkat, dan
sampul buku. Aplikasi pengirim pratinjau tidak menjalankan JavaScript, jadi tag-nya ditulis
server langsung ke dalam HTML (menggantikan penanda <!--META--> di index.html/reader.html).
"""
from __future__ import annotations

from html import escape

SITE = "Bookshelf"
# <title> beranda: teks sumber berbahasa Indonesia, diterjemahkan browser ke bahasa tampilan (bawaan: Inggris)
DEFAULT_TITLE = "Bookshelf — temukan novel atau komik yang ingin Anda baca"
# pratinjau tautan (tanpa JavaScript) memakai bahasa bawaan tampilan, yaitu bahasa Inggris
OG_TITLE = "Bookshelf — find a novel or comic you’d like to read"
DEFAULT_DESC = ("A digital bookshelf for fiction readers: browse novels and comics by genre, "
                "search even if you only remember the story, and read the free books.")


def _short(text: str | None, n: int = 180) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def tags(base: str, url: str, title: str, desc: str, image: str | None, kind: str = "website",
         judul: str | None = None) -> str:
    img = image or f"{base}/static/og.png"
    card = "summary_large_image" if not image else "summary"
    rows = [
        f"<title>{escape(judul or title)}</title>",
        f'<meta name="description" content="{escape(desc)}">',
        f'<link rel="canonical" href="{escape(url)}">',
        f'<meta property="og:site_name" content="{SITE}">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(desc)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:image" content="{escape(img)}">',
        '<meta property="og:locale" content="en_US">',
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
        jenis = "Comic" if b["jenis"] == "komik" else "Novel"
        title = f"{'Reading ' if membaca else ''}{b['judul']} — {b['pengarang']} | {SITE}"
        # pratinjau tautan memakai bahasa awal tampilan (Inggris): sinopsis terjemahan bila ada
        sinopsis = (svc.terjemahan("en")["buku"].get(b["id"]) or {}).get("sinopsis") or b["sinopsis"]
        desc = _short(sinopsis) or f"{jenis} by {b['pengarang']}."
        if b["bisa_dibaca"] and not membaca:
            desc = _short(f"Read free on Bookshelf. {desc}")
        image = f"{base}{b['sampul']}" if b["sampul"] else None
        url = f"{base}/baca/{b['id']}" if membaca else f"{base}/?buku={b['id']}"
        return tags(base, url, title, desc, image, "book")
    s = svc.series(seri) if seri else None
    if s:
        first = s["buku"][0]
        title = f"{s['nama']} series ({s['jumlah']} volumes) | {SITE}"
        sinopsis = (svc.terjemahan("en")["buku"].get(first["id"]) or {}).get("sinopsis") or first["sinopsis"]
        desc = _short(sinopsis) or f"All volumes of the {s['nama']} series."
        image = f"{base}{first['sampul']}" if first["sampul"] else None
        return tags(base, f"{base}/?seri={seri}", title, desc, image, "book")
    return tags(base, f"{base}{path}", OG_TITLE, DEFAULT_DESC, None, judul=DEFAULT_TITLE)
