"""Isi ulang database dari data/books.json.

Pemakaian:  python scripts/seed_from_json.py [path/ke/books.json]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session  # noqa: E402

from app.config import BOOKS_JSON  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.services.seed import FINGERPRINT_FILE, fingerprint, seed  # noqa: E402

if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else BOOKS_JSON
    init_db()
    with Session(engine) as session:
        n = seed(session, path)
    if path == BOOKS_JSON:
        FINGERPRINT_FILE.parent.mkdir(parents=True, exist_ok=True)
        FINGERPRINT_FILE.write_text(fingerprint(path))
    print(f"{n} buku dimasukkan dari {path}")
