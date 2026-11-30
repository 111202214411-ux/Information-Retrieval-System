"""Sisipkan halaman "Catatan Bookshelf" ke dalam EPUB (setelah halaman judul).

Dipakai untuk memberi tahu pembaca bahwa isi berkas belum lengkap, beserta alasannya.

    python scripts/catatan_epub.py masuk.epub keluar.epub "Judul catatan" "Isi catatan ..."
"""
import html
import re
import sys
import zipfile
from pathlib import PurePosixPath

PAGE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="id" xml:lang="id">
<head><meta charset="UTF-8"/><title>{judul}</title>
<style>
body {{ font-family: serif; margin: 0; line-height: 1.5; font-size: .9em; }}
.catatan {{ border: 1px solid #d9a13a; border-left: 5px solid #d9a13a; padding: .7em 1em; border-radius: 4px; }}
h1 {{ font-size: 1.1em; margin: 0 0 .4em; }}
p {{ margin: 0 0 .55em; }}
small {{ color: #777; }}
</style></head>
<body><section class="catatan" epub:type="preface">
<h1>{judul}</h1>
{paragraf}
<p style="margin:0"><small>Catatan ini ditambahkan oleh Bookshelf dan bukan bagian dari karya aslinya.</small></p>
</section></body></html>
"""


def main(src, dst, judul, teks):
    zin = zipfile.ZipFile(src)
    container = zin.read("META-INF/container.xml").decode()
    opf_path = re.search(r'full-path="([^"]+)"', container).group(1)
    opf = zin.read(opf_path).decode()
    base = PurePosixPath(opf_path).parent
    name = "catatan-bookshelf.xhtml"
    paragraf = "\n".join(f"<p>{html.escape(p.strip())}</p>" for p in teks.split("\n\n") if p.strip())
    page = PAGE.format(judul=html.escape(judul), paragraf=paragraf)

    if 'id="catatan-bookshelf"' not in opf:
        opf = opf.replace("</manifest>",
                          f'<item id="catatan-bookshelf" href="{name}" media-type="application/xhtml+xml"/>\n</manifest>', 1)
        # setelah itemref pertama (halaman judul); kalau tidak ada, di awal spine
        m = re.search(r"<itemref\b[^>]*/>", opf)
        ref = '<itemref idref="catatan-bookshelf" linear="yes"/>'
        if not m:
            m = re.search(r"<spine\b[^>]*>", opf)
        opf = opf[:m.end()] + "\n" + ref + opf[m.end():]

    # masuk daftar isi juga (EPUB 3: nav.xhtml, EPUB 2: toc.ncx)
    extra = {}
    nav = re.search(r'<item\b[^>]*properties="[^"]*\bnav\b[^"]*"[^>]*>', opf) or None
    ncx = re.search(r'<item\b[^>]*media-type="application/x-dtbncx\+xml"[^>]*>', opf) or None
    for m, kind in ((nav, "nav"), (ncx, "ncx")):
        if not m:
            continue
        href = re.search(r'href="([^"]+)"', m.group(0)).group(1)
        path = str(base / href) if str(base) != "." else href
        text = zin.read(path).decode()
        if name in text:
            continue
        if kind == "nav":
            li = f'<li id="toc-catatan-bookshelf"><a href="{name}">Catatan Bookshelf</a></li>'
            text = re.sub(r"(<nav\b[^>]*epub:type=\"toc\"[^>]*>.*?<ol[^>]*>\s*(?:<li\b.*?</li>)?)", lambda x: x.group(1) + li, text, count=1, flags=re.S)
        else:
            pt = f'<navPoint id="catatan-bookshelf" playOrder="1"><navLabel><text>Catatan Bookshelf</text></navLabel><content src="{name}"/></navPoint>'
            text = re.sub(r"(<navMap>\s*(?:<navPoint\b.*?</navPoint>)?)", lambda x: x.group(1) + pt, text, count=1, flags=re.S)
        extra[path] = text.encode()

    with zipfile.ZipFile(dst, "w") as zout:
        # mimetype harus pertama dan tidak dikompres
        zout.writestr(zipfile.ZipInfo("mimetype"), zin.read("mimetype"), compress_type=zipfile.ZIP_STORED)
        for info in zin.infolist():
            if info.filename == "mimetype" or info.filename.endswith(name):
                continue
            data = opf.encode() if info.filename == opf_path else extra.get(info.filename) or zin.read(info.filename)
            zout.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
        zout.writestr(str(base / name) if str(base) != "." else name, page.encode(), compress_type=zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
