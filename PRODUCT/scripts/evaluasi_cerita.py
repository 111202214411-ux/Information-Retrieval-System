"""Evaluasi 'cari dari cerita' dengan kueri uji di data/uji_cerita.json.

Ukuran:
  P@1  bagian kueri yang judul benarnya ada di peringkat 1
  P@3  bagian kueri yang judul benarnya ada di 3 besar
  MRR  rata-rata 1/peringkat judul benar (0 kalau tidak ketemu di 10 besar)

Pemakaian:  python scripts/evaluasi_cerita.py [--tanpa-sinonim]
Cocok untuk laporan STKI: bandingkan hasil dengan dan tanpa ekspansi sinonim.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ir.cerita import StoryIndex, load_synonyms  # noqa: E402


def evaluate(books: list[dict], queries: list[list[str]], synonyms) -> dict:
    idx = StoryIndex(books, synonyms)
    rows, p1, p3, rr = [], 0, 0, 0.0
    for q, want in queries:
        titles = [books[h.doc]["judul"] for h in idx.search(q, 10)]
        rank = titles.index(want) + 1 if want in titles else None
        p1 += rank == 1
        p3 += bool(rank and rank <= 3)
        rr += 1 / rank if rank else 0
        rows.append((q, want, rank, titles[:3]))
    n = len(queries)
    return {"P@1": p1 / n, "P@3": p3 / n, "MRR": rr / n, "rows": rows}


def main() -> None:
    books = json.loads((ROOT / "data" / "books.json").read_text(encoding="utf-8"))
    queries = json.loads((ROOT / "data" / "uji_cerita.json").read_text(encoding="utf-8"))["kueri"]
    synonyms = [] if "--tanpa-sinonim" in sys.argv else load_synonyms(ROOT / "data" / "sinonim.json")
    res = evaluate(books, queries, synonyms)
    for q, want, rank, top in res["rows"]:
        mark = "ok" if rank == 1 else (f"#{rank}" if rank else "--")
        print(f"{mark:>3}  {q[:48]:48}  benar: {want:28}  3 besar: {', '.join(top)}")
    print(f"\n{len(queries)} kueri | P@1 = {res['P@1']:.2f} | P@3 = {res['P@3']:.2f} | MRR = {res['MRR']:.3f}"
          + ("  (tanpa sinonim)" if not synonyms else ""))


if __name__ == "__main__":
    main()
