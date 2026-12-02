"""
textutil.py: small text helpers shared by the advanced RAG patterns (no Streamlit, no models).
"""

from __future__ import annotations

import re

STOP_ID = set("""ada adalah agar akan aku anda antara apa apakah atas atau bagaimana bagi bahwa banyak beberapa begitu
belum berapa bisa buat bukan dalam dan dari dengan di dia ia ini itu jadi jika juga kalau kami kamu karena ke kepada
kita lagi lain lalu maka mana masih mereka mengapa merupakan nya oleh pada para pun saat saja sama sampai sangat
satu saya se sebagai sebuah secara sedang sehingga sejak selain semua sendiri seorang seperti siapa sudah supaya
tahun tak tanpa telah tentang tetapi tidak untuk utama yaitu yang apa saja ya dll buku novel karya koleksi kisah cerita
dikali hasil""".split())
STOP_EN = set("""a an and are as at be been but by can could did do does for from had has have he her his how i if in
into is it its me my no not of on or our she so that the their them then there these they this to was we were what
when where which who whom why will with would you your about after again all also any because before being both did
each few more most other over same some such than through under until up very""".split())
STOP = STOP_ID | STOP_EN

_WORD = re.compile(r"[0-9A-Za-zÀ-ÿ]+(?:[-'’][0-9A-Za-zÀ-ÿ]+)*")


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]


def _norm(w: str) -> str:
    w = w.replace("’", "'")
    for suf in ("'s", "nya", "lah", "kah"):
        if w.endswith(suf) and len(w) > len(suf) + 3:
            return w[: -len(suf)]
    return w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w


def content_words(text: str) -> set[str]:
    return {_norm(w) for w in words(text) if w not in STOP and len(w) > 1}


def coverage(query: str, text: str) -> float:
    """Share of the query's content words that occur in the text."""
    q = content_words(query)
    return len(q & content_words(text)) / len(q) if q else 0.0


_SENT = re.compile(r"(?<=[.!?…])(?<!\s[A-Z]\.)(?<!^[A-Z]\.)(?<!Dr\.)(?<!Mr\.)(?<!Ms\.)(?<!St\.)(?<!Mrs\.)(?<!Jr\.)(?<!Sr\.)(?<!No\.)[”\"’']?\s+|\n+")


def sentences(text: str, min_len: int = 3) -> list[str]:
    out = []
    for s in _SENT.split(text):
        s = (s or "").strip()
        if len(s) >= min_len and not re.match(r"^(Judul:|Ringkasan alur )", s):
            out.append(s.removeprefix("Sinopsis: "))
    return out
