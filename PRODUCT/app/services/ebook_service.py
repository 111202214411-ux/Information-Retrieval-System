"""EbookService: memeriksa, menyimpan, dan membaca isi berkas buku.

Format yang didukung:
- EPUB  (novel)  -> dibaca dengan epub.js di browser
- PDF   (novel)  -> dibaca dengan PDF.js
- CBZ   (komik)  -> zip berisi gambar; halaman dikirim satu per satu

Jenis berkas ditentukan dari isinya (magic bytes), bukan dari nama berkas,
supaya berkas yang salah nama tidak lolos.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from functools import lru_cache
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

from PIL import Image

from ..config import COVER_DIR, EBOOK_DIR, MAX_UPLOAD_MB, STORAGE_DIR

FORMATS = ("epub", "pdf", "cbz")
MEDIA_TYPES = {"epub": "application/epub+zip", "pdf": "application/pdf", "cbz": "application/vnd.comicbook+zip"}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif")
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
               ".webp": "image/webp", ".gif": "image/gif"}
COVER_WIDTH = 480


class EbookError(ValueError):
    """Berkas tidak bisa dipakai (rusak, format salah, terlalu besar)."""


# ------------------------------------------------------------------ deteksi format
def detect_format(path: Path) -> str:
    path = Path(path)
    if not path.is_file():
        raise EbookError(f"Berkas tidak ditemukan: {path}")
    if path.stat().st_size > MAX_UPLOAD_MB * 1024 * 1024:
        raise EbookError(f"Berkas lebih dari {MAX_UPLOAD_MB} MB")
    with path.open("rb") as f:
        head = f.read(8)
    if head.startswith(b"%PDF-"):
        return "pdf"
    if not head.startswith(b"PK\x03\x04"):
        raise EbookError("Format tidak dikenali (hanya EPUB, PDF, atau CBZ)")
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "mimetype" in names and z.read("mimetype").strip() == b"application/epub+zip":
                if "META-INF/container.xml" not in names:
                    raise EbookError("EPUB rusak: META-INF/container.xml tidak ada")
                return "epub"
            if _image_names(names):
                return "cbz"
    except zipfile.BadZipFile as e:
        raise EbookError("Berkas zip rusak") from e
    raise EbookError("Zip ini bukan EPUB dan tidak berisi gambar komik")


def _natural_key(name: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _image_names(names: list[str]) -> list[str]:
    imgs = [n for n in names
            if n.lower().endswith(IMAGE_EXT) and not n.endswith("/")
            and not PurePosixPath(n).name.startswith(".") and "__MACOSX" not in n]
    return sorted(imgs, key=_natural_key)


# ------------------------------------------------------------------ halaman komik
# CBZ biasa: semua gambar di dalam zip, urut nama secara alami.
# CBZ dua arah (buatan Bookshelf): folder ltr/ dan rtl/ berisi tata letak panel untuk tiap arah baca,
# sehingga pilihan "kiri → kanan" / "kanan → kiri" di pembaca juga membalik susunan panel.
LAYOUTS = ("ltr", "rtl")


@lru_cache(maxsize=64)
def _cbz_index(path: str, mtime: float) -> dict[str, tuple[str, ...]]:
    with zipfile.ZipFile(path) as z:
        names = _image_names(z.namelist())
    split = {a: tuple(n for n in names if n.startswith(f"{a}/")) for a in LAYOUTS}
    if all(split.values()):
        return split
    return {"asli": tuple(names)}


def cbz_layouts(path: Path) -> dict[str, tuple[str, ...]]:
    """{"ltr": (...), "rtl": (...)} untuk CBZ dua arah, atau {"asli": (...)} untuk CBZ biasa."""
    path = Path(path)
    return _cbz_index(str(path), path.stat().st_mtime)


def cbz_pages(path: Path, arah: str | None = None) -> tuple[str, ...]:
    lay = cbz_layouts(path)
    if arah in lay:
        return lay[arah]
    return lay.get("asli") or lay["ltr"]


def cbz_page(path: Path, n: int, arah: str | None = None) -> tuple[bytes, str]:
    """Halaman ke-n (mulai 1) beserta media type-nya, dari tata letak `arah` bila ada."""
    pages = cbz_pages(path, arah)
    if not 1 <= n <= len(pages):
        raise IndexError(n)
    name = pages[n - 1]
    with zipfile.ZipFile(path) as z:
        data = z.read(name)
    return data, IMAGE_TYPES.get(PurePosixPath(name).suffix.lower(), "application/octet-stream")


# ------------------------------------------------------------------ sampul
_NS = {"c": "urn:oasis:names:tc:opendocument:xmlns:container", "opf": "http://www.idpf.org/2007/opf"}


def _epub_cover(path: Path) -> bytes | None:
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("META-INF/container.xml"))
        rf = root.find(".//c:rootfile", _NS)
        if rf is None:
            return None
        opf_path = rf.get("full-path", "")
        opf = ET.fromstring(z.read(opf_path))
        items = opf.findall(".//opf:manifest/opf:item", _NS)
        href = None
        # EPUB 3: properties="cover-image"
        for it in items:
            if "cover-image" in (it.get("properties") or "").split():
                href = it.get("href")
        # EPUB 2: <meta name="cover" content="id">
        if not href:
            meta = opf.find(".//opf:metadata/opf:meta[@name='cover']", _NS)
            if meta is None:
                meta = opf.find(".//{*}meta[@name='cover']")
            if meta is not None:
                href = next((it.get("href") for it in items if it.get("id") == meta.get("content")), None)
        # cadangan: gambar pertama yang namanya mengandung "cover"
        if not href:
            href = next((it.get("href") for it in items
                         if (it.get("media-type") or "").startswith("image/") and "cover" in it.get("href", "").lower()), None)
        if not href:
            return None
        import posixpath
        from urllib.parse import unquote
        full = posixpath.normpath(posixpath.join(posixpath.dirname(opf_path), unquote(href)))
        try:
            return z.read(full)
        except KeyError:
            return None


def _pdf_cover(path: Path) -> bytes | None:
    import pypdfium2 as pdfium  # Apache-2.0 / BSD; dipakai sebagai ganti PyMuPDF (AGPL)
    pdf = pdfium.PdfDocument(str(path))
    try:
        page = pdf[0]
        scale = COVER_WIDTH / page.get_width()
        img = page.render(scale=scale).to_pil()
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=88)
        return buf.getvalue()
    finally:
        pdf.close()


def extract_cover(path: Path, fmt: str) -> bytes | None:
    try:
        if fmt == "epub":
            return _epub_cover(path)
        if fmt == "pdf":
            return _pdf_cover(path)
        if fmt == "cbz":
            return cbz_page(path, 1)[0]
    except Exception:  # sampul hanya pelengkap; jangan gagalkan unggahan
        return None
    return None


def save_cover(data: bytes, book_id: int) -> str:
    """Perkecil sampul ke lebar 480 px dan simpan sebagai JPEG. Mengembalikan nama berkas."""
    COVER_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if img.width > COVER_WIDTH:
        img = img.resize((COVER_WIDTH, round(img.height * COVER_WIDTH / img.width)), Image.LANCZOS)
    name = f"{book_id}.jpg"
    img.save(COVER_DIR / name, "JPEG", quality=86, optimize=True)
    return name


# ------------------------------------------------------------------ memasang berkas ke buku
def attach(book, src: Path, hak_akses: str | None = None, replace_cover: bool = False):
    """Salin berkas ke storage/ebooks dan isi kolom format/file_path/file_size/cover_path.

    `book` adalah objek models.Book yang sudah punya id. Pemanggil yang commit.
    """
    src = Path(src)
    fmt = detect_format(src)
    EBOOK_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{book.id}-{book.slug}.{fmt}"
    dest = EBOOK_DIR / name
    if src.resolve() != dest.resolve():
        shutil.copyfile(src, dest)
    book.format = fmt
    book.file_path = name
    book.file_size = dest.stat().st_size
    if hak_akses:
        book.hak_akses = hak_akses
    if replace_cover or not book.cover_path or not (COVER_DIR / book.cover_path).exists():
        data = extract_cover(dest, fmt)
        if data:
            book.cover_path = save_cover(data, book.id)
    return book


def file_of(book) -> Path | None:
    """Path berkas buku di storage, atau None kalau tidak ada / mencurigakan."""
    if not book.file_path:
        return None
    path = (EBOOK_DIR / book.file_path).resolve()
    if EBOOK_DIR.resolve() not in path.parents or not path.is_file():
        return None
    return path


# ------------------------------------------------------------------ lampiran buku dari books.json
# Buku dari books.json dibuat ulang setiap katalog dimuat ulang. Berkas/sampul yang dipasang
# belakangan (lewat /admin atau scripts/attach_file.py) dicatat di sini supaya dipasang lagi.
LAMPIRAN = STORAGE_DIR / "lampiran.json"


def read_lampiran() -> dict:
    try:
        return json.loads(LAMPIRAN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def record_lampiran(book, **info) -> None:
    """Catat berkas/sampul buku JSON (dikunci dengan slug). Buku admin tidak perlu dicatat."""
    if getattr(book, "sumber", "json") == "admin":
        return
    data = read_lampiran()
    data.setdefault(book.slug, {}).update({k: v for k, v in info.items() if v is not None})
    LAMPIRAN.parent.mkdir(parents=True, exist_ok=True)
    LAMPIRAN.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
