"""
kb.py: the knowledge base, built from the Bookshelf book collection.

Three kinds of source documents:

  catalog    one card per book in data/books.json (58 books): title, author, genre, year, publisher,
             series, synopsis, keywords, mood. Short, so each card is kept whole as one chunk.
  plot       scene-by-scene plot summaries in Indonesian for 15 foreign books (data/alur.json).
  fulltext   the complete text of 9 public-domain books (data/texts/), 4 in English and 5 in Indonesian.

This module does not depend on Streamlit.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).parent / "data"

KIND_LABEL = {"catalog": "catalog card", "plot": "plot summary", "fulltext": "full text"}


@dataclass
class Doc:
    doc_id: str
    title: str                 # the book title exactly as in books.json
    kind: str                  # catalog | plot | fulltext
    lang: str                  # id | en
    text: str
    meta: dict = field(default_factory=dict)


def _books() -> list[dict]:
    return json.loads((DATA / "books.json").read_text(encoding="utf-8"))


def card_text(b: dict) -> str:
    """One catalog card as plain text. Field names are Indonesian, like the collection itself."""
    genres = ", ".join([b["genre"], *(b.get("genre_tambahan") or [])])
    lines = [f"Judul: {b['judul']}", f"Pengarang: {b['pengarang']}",
             f"Jenis: {b['jenis']} · Genre: {genres}"]
    if b.get("subgenre"):
        lines.append("Subgenre: " + ", ".join(b["subgenre"]))
    pub = []
    if b.get("tahun"):
        pub.append(f"Tahun terbit: {b['tahun']}")
    if b.get("penerbit"):
        pub.append(f"Penerbit: {b['penerbit']}")
    if b.get("seri"):
        pub.append(f"Seri: {b['seri']}" + (f" (buku {b['nomor_seri']})" if b.get("nomor_seri") else ""))
    if pub:
        lines.append(" · ".join(pub))
    lines.append(f"Sinopsis: {b['sinopsis']}")
    if b.get("kata_kunci"):
        lines.append("Kata kunci: " + ", ".join(b["kata_kunci"]))
    if b.get("suasana"):
        lines.append("Suasana: " + ", ".join(b["suasana"]))
    return "\n".join(lines)


def load_catalog() -> list[Doc]:
    out = []
    for i, b in enumerate(_books()):
        out.append(Doc(f"catalog-{i:02d}", b["judul"], "catalog", b.get("bahasa") or "id", card_text(b),
                       {"author": b["pengarang"], "genre": b["genre"], "year": b.get("tahun"),
                        "publisher": b.get("penerbit"), "series": b.get("seri"), "type": b["jenis"]}))
    return out


def load_plots() -> list[Doc]:
    raw = json.loads((DATA / "alur.json").read_text(encoding="utf-8"))
    out = []
    for i, (title, scenes) in enumerate((k, v) for k, v in raw.items() if not k.startswith("_")):
        text = f"Ringkasan alur {title}\n\n" + "\n\n".join(scenes)
        out.append(Doc(f"plot-{i:02d}", title, "plot", "id", text, {"scenes": len(scenes)}))
    return out


def fulltext_index() -> list[dict]:
    return json.loads((DATA / "texts" / "index.json").read_text(encoding="utf-8"))


def load_fulltexts(slugs: list[str] | None = None) -> list[Doc]:
    out = []
    for item in fulltext_index():
        if slugs is not None and item["slug"] not in slugs:
            continue
        text = (DATA / "texts" / f"{item['slug']}.txt").read_text(encoding="utf-8").strip()
        out.append(Doc(f"fulltext-{item['slug']}", item["title"], "fulltext", item["lang"], text,
                       {"slug": item["slug"]}))
    return out


def load(catalog: bool = True, plots: bool = True, fulltexts: list[str] | None = None) -> list[Doc]:
    docs: list[Doc] = []
    if catalog:
        docs += load_catalog()
    if plots:
        docs += load_plots()
    if fulltexts:
        docs += load_fulltexts(fulltexts)
    return docs


def load_qa() -> list[dict]:
    return json.loads((DATA / "qa.json").read_text(encoding="utf-8"))["questions"]


def load_retrieval_queries() -> dict[str, list[dict]]:
    raw = json.loads((DATA / "retrieval_queries.json").read_text(encoding="utf-8"))
    return {"story": raw["story"], "scene": raw["scene"]}


def book_meta() -> dict[str, dict]:
    return {b["judul"]: b for b in _books()}
