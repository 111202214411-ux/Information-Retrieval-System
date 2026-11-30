"""Rapikan EPUB hasil ekspor Wikisumber (ws-export) supaya tampil seperti buku.

- Halaman judul Wikisumber diganti halaman judul yang rapi (judul, pengarang, terbitan, sumber teks).
- Setiap bab diberi judul bab yang seragam ("BAB 1" + judul bab) dan dimulai di halaman baru.
  Judul bab diambil dari daftar isi di dalam buku (mis. "Bab 1: Waktu Senja") atau dari judul
  bergaya "I. Judul" yang sudah ada.
- Daftar isi di dalam buku tanpa butir, dengan garis titik-titik; label daftar isi pembaca ikut lengkap.
- Kotak lisensi "domain publik" dipindah ke awal halaman pertama dan warnanya ikut tema.
- Catatan kaki diberi garis pemisah dan huruf lebih kecil.
- Sisa pemenggalan kata dari pindaian dibetulkan ("berkumpul- kumpul" -> "berkumpul-kumpul").
- Pesan untuk penyunting wiki ("Halaman ini perlu dirapikan ...") dihapus.
- Halaman "Tentang edisi digital ini" dibuat ringkas (nama kontributor berderet, bukan satu per baris).

    python scripts/rapikan_wikisumber.py buku.epub [keluar.epub] \\
        --pengarang "Merari Siregar" --terbit "Balai Pustaka, 1920" --anak-judul "..."

Aman dijalankan berulang kali pada berkas yang sama.
"""
import argparse
import html
import re
import zipfile
from pathlib import PurePosixPath

from lxml import etree

NS_X = "http://www.w3.org/1999/xhtml"
X = "{%s}" % NS_X
NS = {"x": NS_X}
CSS_NAME = "bookshelf.css"

CSS = """/* Tata letak Bookshelf untuk buku domain publik dari Wikisumber */
p { margin: 0 0 .85em; text-align: justify; -webkit-hyphens: auto; hyphens: auto; }
.bs-bab { break-before: column; page-break-before: always; text-align: center; margin: 0 0 1.3em; padding-top: .8em; line-height: 1.25; font-weight: 400; }
.bs-bab--awal { break-before: auto; page-break-before: auto; }
.bs-bab__no { display: block; font-size: .7em; letter-spacing: .22em; text-transform: uppercase; opacity: .65; margin-bottom: .45em; }
.bs-bab__judul { display: block; font-size: 1.25em; font-weight: 700; }
.bs-bab::after { content: "\\25C6"; display: block; font-size: .55em; opacity: .45; margin-top: .7em; }
sup.reference, sup.mw-ref { font-size: .7em; line-height: 0; }
sup.reference a, sup.mw-ref a { text-decoration: none; }
.bs-catatan-kaki { break-inside: avoid; margin-top: 2.2em; padding-top: .8em; border-top: 1px solid rgba(128,128,128,.45); font-size: .85em; }
.bs-catatan-kaki h2 { font-size: .85em; text-align: left; letter-spacing: .12em; text-transform: uppercase; margin: 0 0 .6em; opacity: .75; }
.bs-catatan-kaki ol { margin: 0; padding-left: 1.4em; }
.bs-catatan-kaki .mw-cite-backlink { display: none; }
.bs-daftar-judul { text-align: center; font-size: 1.15em; letter-spacing: .18em; text-transform: uppercase; margin: 1.5em 0 1.2em; }
.bs-daftar { list-style: none; margin: 0 auto; padding: 0; max-width: 32em; }
.bs-daftar li { padding: .3em 0; border-bottom: 1px dotted rgba(128,128,128,.5); }
.bs-daftar a { text-decoration: none; }
.licenseContainer { font-size: .8em; line-height: 1.45; }
.bs-halaman-judul { text-align: center; }
.bs-judul { padding-top: 18%; }
.bs-judul h1 { font-size: 2em; line-height: 1.2; margin: 0 0 .3em; }
.bs-judul__anak { font-style: italic; margin: 0 0 1.6em; opacity: .85; }
.bs-judul__hias { opacity: .45; margin: 1.2em 0; letter-spacing: .6em; }
.bs-judul__pengarang { font-size: 1.15em; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 .4em; }
.bs-judul__terbit { margin: 0 0 3em; opacity: .8; }
.bs-judul__sumber { font-size: .78em; opacity: .65; margin: 0; }
.bs-judul p { text-align: center; }
.bs-tentang { font-size: .85em; }
.bs-tentang h1 { font-size: 1.2em; text-align: center; margin: 0 0 1.2em; }
.bs-tentang ul { display: inline; margin: 0; padding: 0; }
.bs-tentang li { display: inline; }
.bs-tentang li::after { content: ", "; }
.bs-tentang li:last-child::after { content: "."; }
"""

WARNA = re.compile(r"(?<![\w-])(background(-color)?|color)\s*:\s*[^;\"]+;?", re.I)
BORDER = re.compile(r"(border[a-z-]*\s*:\s*[^;]*?)#[0-9a-f]{3,6}", re.I)
PENGGAL = re.compile(r"(\w+)- (\w+)")
ROMAWI = re.compile(r"^\s*([IVXLC]+)\.\s+(.+?)\s*$")


def _netral(style: str) -> str:
    style = WARNA.sub("", style)
    return BORDER.sub(r"\1rgba(128,128,128,.45)", style).strip()


def _sambung(m):
    a, b = m.group(1), m.group(2)
    # kata ulang (berkumpul-kumpul, bintang-bintang), -Nya, nama (Batu-Bara)
    if b == "Nya" or b.lower() in a.lower() or a.lower() in b.lower() or (a[0].isupper() and b[0].isupper()):
        return f"{a}-{b}"
    return m.group(0)


def _base(h):
    return PurePosixPath((h or "").split("#")[0]).name


def _parse(data: bytes):
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, recover=True))


def _dump(root, original: bytes) -> bytes:
    head = original[: original.find(b"<html")] if b"<html" in original else b'<?xml version="1.0" encoding="UTF-8"?>\n'
    return head + etree.tostring(root, encoding="utf-8")


def _el(tag, cls=None, text=None):
    e = etree.Element(X + tag)
    if cls:
        e.set("class", cls)
    if text is not None:
        e.text = text
    return e


def _add_class(el, cls):
    have = (el.get("class") or "").split()
    if cls not in have:
        el.set("class", " ".join(have + [cls]))


def _link_css(root):
    head = root.find(X + "head")
    if head is not None and not root.xpath(f'//x:link[@href="{CSS_NAME}"]', namespaces=NS):
        link = etree.SubElement(head, X + "link")
        link.set("rel", "stylesheet")
        link.set("type", "text/css")
        link.set("href", CSS_NAME)


def judul_bab(label):
    """'Bab 1: Waktu Senja' -> ('Bab 1', 'Waktu Senja'); 'I. Judul' -> ('Bab I', 'Judul')."""
    label = re.sub(r"\s+", " ", label).strip()
    m = re.match(r"^(bab\s+[\w]+)\s*[:.\-–—]\s*(.+)$", label, re.I)
    if m:
        return m.group(1), m.group(2)
    m = ROMAWI.match(label)
    if m:
        return f"Bab {m.group(1)}", m.group(2)
    return None, label


def heading(no, judul, id_=None, extra_children=(), awal=False):
    h = _el("h2", "bs-bab" + (" bs-bab--awal" if awal else ""))
    if id_:
        h.set("id", id_)
    for c in extra_children:            # anchor lama (span id=...) tetap dipertahankan
        c.tail = None
        h.append(c)
    if no:
        h.append(_el("span", "bs-bab__no", no))
    h.append(_el("span", "bs-bab__judul", judul))
    return h


def rapikan_dok(data: bytes, name: str, judul_dari_daftar: dict, info: dict) -> bytes:
    root = _parse(data)
    body = root.find(X + "body")
    if body is None:
        return data
    _link_css(root)

    # halaman judul: ditulis ulang
    if name == "title.xhtml":
        if body.get("class") != "bs-halaman-judul":
            for c in list(body):
                body.remove(c)
            body.attrib.clear()
            body.set("class", "bs-halaman-judul")
            box = etree.SubElement(body, X + "div")
            box.set("class", "bs-judul")
            box.append(_el("h1", None, info["judul"]))
            if info.get("anak_judul"):
                box.append(_el("p", "bs-judul__anak", info["anak_judul"]))
            box.append(_el("p", "bs-judul__hias", "◆ ◆ ◆"))
            box.append(_el("p", "bs-judul__pengarang", info["pengarang"]))
            if info.get("terbit"):
                box.append(_el("p", "bs-judul__terbit", info["terbit"]))
            box.append(_el("p", "bs-judul__sumber", "Teks: Wikisumber bahasa Indonesia · domain publik"))
        return _dump(root, data)

    # halaman "Tentang edisi digital ini"
    if name == "about.xhtml":
        _add_class(body, "bs-tentang")

    # pesan pemeliharaan wiki
    for tbl in list(root.iter(X + "table")):
        teks = "".join(tbl.itertext())
        if "perlu dirapikan" in teks or "Anda dapat menghapus pesan ini" in teks:
            tbl.getparent().remove(tbl)

    # kotak lisensi ke paling atas, tanpa ganti halaman paksa
    for lic in root.xpath('//x:div[contains(concat(" ", @class, " "), " licenseContainer ")]', namespaces=NS):
        if lic.getparent() is not body or body.index(lic) != 0:
            tail = lic.tail
            lic.getparent().remove(lic)
            lic.tail = tail
            body.insert(0, lic)
        st = re.sub(r"(page-)?break-before:[^;]*;?", "", lic.get("style", ""))
        lic.set("style", st if "margin-bottom:1.5em" in st else st + " margin-bottom:1.5em;")

    # daftar isi di dalam buku
    for h in root.iter(X + "h2"):
        if (h.text or "").strip().lower() == "daftar isi" or "".join(h.itertext()).strip().lower() == "daftar isi":
            _add_class(h, "bs-daftar-judul")
            nxt = h.getnext()
            if nxt is not None and nxt.tag in (X + "ul", X + "ol"):
                _add_class(nxt, "bs-daftar")

    # catatan kaki
    for h in root.iter(X + "h2"):
        if "".join(h.itertext()).strip().lower() in ("catatan kaki", "referensi", "catatan"):
            sec = h.getparent()
            if sec is not None and sec is not body:
                _add_class(sec, "bs-catatan-kaki")

    # judul bab bergaya "I. Judul" yang sudah ada
    if not root.xpath('//*[contains(concat(" ", @class, " "), " bs-bab ")]', namespaces=NS):
        first = True
        for h in list(root.iter(X + "h2")):
            teks = "".join(h.itertext()).strip()
            m = ROMAWI.match(teks)
            if not m:
                continue
            anchors = [c for c in h if c.get("id")]
            new = heading(f"Bab {m.group(1)}", m.group(2), h.get("id"), anchors, awal=first)
            new.tail = h.tail
            h.getparent().replace(h, new)
            first = False

    # bab tanpa judul: ambil dari daftar isi di dalam buku
    if name in judul_dari_daftar and not root.xpath('//*[contains(concat(" ", @class, " "), " bs-bab ")]', namespaces=NS):
        no, judul = judul_bab(judul_dari_daftar[name])
        h = heading(no, judul, awal=True)
        body.insert(0, h)

    # warna bawaan dibuang (border dibuat netral)
    for el in root.iter():
        st = el.get("style") if isinstance(el.tag, str) else None
        if st and ("background" in st or "color" in st or "#" in st):
            new = _netral(st)
            if new != st:
                if new:
                    el.set("style", new)
                else:
                    del el.attrib["style"]

    # sisa pemenggalan kata
    for el in body.iter():
        if not isinstance(el.tag, str) or el.tag in (X + "style", X + "script"):
            continue
        if el.text and "- " in el.text:
            el.text = PENGGAL.sub(_sambung, el.text)
        if el.tail and "- " in el.tail:
            el.tail = PENGGAL.sub(_sambung, el.tail)

    return _dump(root, data)


def daftar_dalam_buku(files: dict) -> dict:
    """{nama-berkas-bab: 'Bab 1: Waktu Senja'} dari daftar isi di dalam buku (butir yang berisi tautan)."""
    out = {}
    for name, data in files.items():
        if not name.endswith(".xhtml") or name.endswith(("nav.xhtml", "title.xhtml", "about.xhtml")):
            continue
        root = _parse(data)
        for li in root.iter(X + "li"):
            a = li.find(X + "a")
            if a is None or not a.get("href") or "#" in a.get("href") or a.get("href").startswith("http"):
                continue
            label = re.sub(r"\s+", " ", "".join(t for t in li.itertext() if not re.fullmatch(r"\s*\d+\s*", t))).strip()
            out.setdefault(_base(a.get("href")), label)
    return out


def perbarui_nav(text: str, labels: dict) -> str:
    """Label daftar isi pembaca ('Bab 1') dilengkapi ('Bab 1: Waktu Senja')."""
    for fname, label in labels.items():
        no, judul = judul_bab(label)
        if not no:
            continue
        full = f"{no}: {judul}"
        text = re.sub(rf'(<a href="{re.escape(fname)}">)\s*{re.escape(no)}\s*(</a>)',
                      lambda m: m.group(1) + html.escape(full) + m.group(2), text)
        text = re.sub(rf'(<text>)\s*{re.escape(no)}\s*(</text>\s*</navLabel>\s*<content src="{re.escape(fname)}")',
                      lambda m: m.group(1) + html.escape(full) + m.group(2), text)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("masuk")
    ap.add_argument("keluar", nargs="?")
    ap.add_argument("--judul")
    ap.add_argument("--pengarang")
    ap.add_argument("--terbit", help='mis. "Balai Pustaka, 1920"')
    ap.add_argument("--anak-judul")
    a = ap.parse_args()

    with zipfile.ZipFile(a.masuk) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
    files = {PurePosixPath(i.filename).name: d for i, d in items}
    opf_info = next((i for i, _ in items if i.filename.endswith(".opf")), None)
    opf = dict((i.filename, d) for i, d in items)[opf_info.filename].decode()
    meta = lambda tag: (re.search(rf"<dc:{tag}[^>]*>([^<]+)</dc:{tag}>", opf) or [None, ""])[1].strip()
    info = {
        "judul": a.judul or meta("title"),
        "pengarang": a.pengarang or meta("creator"),
        "terbit": a.terbit or meta("date"),
        "anak_judul": a.anak_judul,
    }
    labels = daftar_dalam_buku(files)

    # bookshelf.css masuk manifest
    base = PurePosixPath(opf_info.filename).parent
    css_path = str(base / CSS_NAME) if str(base) != "." else CSS_NAME
    if CSS_NAME not in opf:
        opf = opf.replace("</manifest>", f'<item id="bookshelf-css" href="{CSS_NAME}" media-type="text/css"/>\n</manifest>', 1)

    with zipfile.ZipFile(a.keluar or a.masuk, "w") as zout:
        for info_z, data in sorted(items, key=lambda x: x[0].filename != "mimetype"):
            name = PurePosixPath(info_z.filename).name
            if info_z.filename == opf_info.filename:
                data = opf.encode()
            elif name == CSS_NAME:
                continue
            elif name == "nav.xhtml" or name.endswith(".ncx"):
                data = perbarui_nav(data.decode(), labels).encode()
            elif name.endswith(".xhtml"):
                data = rapikan_dok(data, name, labels, info)
            comp = zipfile.ZIP_STORED if info_z.filename == "mimetype" else zipfile.ZIP_DEFLATED
            zout.writestr(info_z, data, compress_type=comp)
        zout.writestr(css_path, CSS.encode(), compress_type=zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    main()
