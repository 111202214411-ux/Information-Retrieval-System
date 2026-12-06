"""Bahasa tampilan: kamus lengkap untuk 12 bahasa, bahasa tersimpan di akun, alasan rekomendasi bisa
diterjemahkan, dan halaman benar-benar tampil dalam bahasa yang dipilih (termasuk kanan-ke-kiri)."""
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import BAHASA
from app.main import app
from bantu import Peramban, lewati_kode_pemulihan, server_https

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("bangun_bahasa", ROOT / "scripts" / "bangun_bahasa.py")
bb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bb)


def test_kamus_lengkap_dan_sesuai_teks_sumber():
    kunci = bb.kumpulkan()
    assert len(kunci) > 800
    for kode in BAHASA:
        if kode == "id":
            continue
        tr = bb.baca(kode)
        assert bb.periksa(kode, kunci, tr) == [], f"kamus {kode} belum lengkap/rusak"
        # berkas static/lang/<kode>.js sudah dibangun ulang dari i18n/<kode>.txt
        js = (ROOT / "static" / "lang" / f"{kode}.js").read_text(encoding="utf-8")
        assert js.count('":') >= len(kunci), f"static/lang/{kode}.js usang: jalankan scripts/bangun_bahasa.py"
    # i18n/kunci.txt mengikuti kode terbaru
    tersimpan = [l.split("\t", 1)[1] for l in (ROOT / "i18n" / "kunci.txt").read_text(encoding="utf-8").splitlines()]
    assert tersimpan == kunci


def test_teks_antarmuka_lewat_T():
    """Teks yang tampil di beranda dan pembaca dibungkus T() / data-i18n, termasuk nama genre & subgenre."""
    kunci = set(bb.kumpulkan())
    for x in ("Simpan ke Rak Saya", "Cari dari cerita", "Daftar isi", "Bahasa tampilan", "Fantasi", "Irisan kehidupan",
              "Kata sandi salah.", "Genre yang sama: {genre}", "{n} buku"):
        assert x in kunci, x


def test_bahasa_tersimpan_di_akun():
    with TestClient(app) as c:
        u = "uji_" + uuid.uuid4().hex[:8]
        assert c.post("/api/akun/daftar", json={"username": u, "sandi": "rahasia12345"}).status_code == 201
        assert c.get("/api/akun/saya").json()["bahasa"] is None
        r = c.post("/api/akun/profil", json={"bahasa": "ja"})
        assert r.status_code == 200 and r.json()["bahasa"] == "ja"
        assert c.get("/api/akun/saya").json()["bahasa"] == "ja"
        # bagian profil lain tidak berubah; kode bahasa asing ditolak
        assert c.post("/api/akun/profil", json={"warna": "biru"}).json()["bahasa"] == "ja"
        assert c.post("/api/akun/profil", json={"bahasa": "xx"}).status_code == 422
        assert c.post("/api/akun/profil", json={"bahasa": "<b>"}).status_code == 422
        assert c.get("/api/akun/ekspor").json()["akun"]["bahasa"] == "ja"


def test_alasan_rekomendasi_punya_templat():
    with TestClient(app) as c:
        hasil = c.get("/api/books/1/mirip?limit=6").json()["results"]
        assert hasil
        kunci = set(bb.kumpulkan())
        for b in hasil:
            t = b["alasan_t"]
            assert t["k"] in kunci
            # templat Indonesia yang diisi nilainya = alasan versi Indonesia (kecuali "Sama-sama {genre}")
            if not t["k"].startswith("Genre yang sama"):
                isi = t["k"]
                for k, v in t["v"].items():
                    isi = isi.replace("{" + k + "}", str(v[0] if isinstance(v, list) else v).lower() if k in ("genre", "suasana") else str(v[0] if isinstance(v, list) else v))
                assert isi == b["alasan"]


# ------------------------------------------------------------------ di browser

pw = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def server():
    tmp = Path(tempfile.mkdtemp())
    with server_https({"BOOKSHELF_DB": str(tmp / "t.db"), "BOOKSHELF_STORAGE": str(tmp / "st")}) as base:
        if not base:
            pytest.skip("server uji tidak menyala")
        yield base


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium tidak tersedia: {e}")
        yield Peramban(b)
        b.close()


def _halaman(browser, kode=None, locale="id-ID"):
    # dengan kode: bahasa itu yang dipilih (bukan bahasa Indonesia yang dipilihkan untuk locale id-ID)
    ctx = browser._b.new_context(locale=locale, ignore_https_errors=True) if kode else browser.new_context(locale=locale)
    if kode:
        ctx.add_init_script(f"try {{ if (!localStorage.getItem('bookshelf-bahasa')) localStorage.setItem('bookshelf-bahasa', '{kode}') }} catch (e) {{}}")
    page = ctx.new_page()
    galat = []
    page.on("pageerror", lambda e: galat.append(str(e)))
    return page, galat


def test_bahasa_awal_inggris_lalu_bisa_dipilih(server, browser):
    # kunjungan pertama: bahasa Inggris, apa pun bahasa perangkatnya
    for locale in ("id-ID", "fr-FR", "ja-JP"):
        ctx = browser._b.new_context(locale=locale, ignore_https_errors=True)
        p = ctx.new_page()
        p.goto(server + "/")
        p.wait_for_selector(".genre-card")
        assert p.evaluate("document.documentElement.lang") == "en", locale
        assert p.inner_text("#rakBtn").strip().startswith("My Shelf")
        assert p.title() == "Bookshelf: find a novel or comic you’d like to read"
        ctx.close()
    # pilihan pembaca tetap dipakai
    page, galat = _halaman(browser, "fr", locale="fr-FR")
    page.goto(server + "/")
    page.wait_for_selector(".genre-card")
    assert page.evaluate("document.documentElement.lang") == "fr"
    assert page.inner_text("#rakBtn").strip().startswith("Mon étagère")
    assert "Explorer les genres" in page.inner_text("#exploreTitle")
    assert "Fantasy" in page.inner_text("#genreGrid")
    assert not galat
    page.context.close()


def test_pilih_bahasa_lalu_tersimpan_di_akun(server, browser):
    page, galat = _halaman(browser, "en")
    page.goto(server + "/masuk?daftar")
    assert page.inner_text("#judulMasuk") == "Create account"
    page.fill("input[name=username]", "lang_" + uuid.uuid4().hex[:6])
    page.fill("input[name=sandi]", "rahasia12345")
    page.click("#kirim")
    lewati_kode_pemulihan(page)
    page.wait_for_url(server + "/")
    page.wait_for_selector(".book")
    teks = page.inner_text("body")
    for id_ in ("Jelajah genre", "Semua buku", "Lanjutkan membaca", "Cari dari cerita"):
        assert id_ not in teks
    # akun baru menyimpan bahasa yang sedang dipakai
    page.wait_for_function("fetch('/api/akun/saya').then(r => r.json()).then(j => j.bahasa === 'en')")
    # ganti ke bahasa Arab lewat pemilih di bilah atas: halaman dimuat ulang kanan-ke-kiri
    with page.expect_navigation():
        page.select_option(".topbar .bahasa select", "ar")
    page.wait_for_selector(".genre-card")
    assert page.evaluate("document.documentElement.dir") == "rtl"
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    assert page.evaluate("fetch('/api/akun/saya').then(r => r.json()).then(j => j.bahasa)") == "ar"
    # detail buku: label & tombol berbahasa Arab, isi buku tetap aslinya
    page.goto(server + "/?buku=17")
    page.wait_for_selector("#detailTitle")
    assert "اقرأ الآن" in page.inner_text("#detail") or "سجّل الدخول للقراءة" in page.inner_text("#detail")
    assert page.inner_text("#detailTitle") == "Azab dan Sengsara"
    assert not galat
    page.context.close()


def test_pembaca_dan_admin_ikut_bahasa(server, browser):
    page, galat = _halaman(browser, "de")
    page.goto(server + "/masuk?daftar")
    page.fill("input[name=username]", "lang_" + uuid.uuid4().hex[:6])
    page.fill("input[name=sandi]", "rahasia12345")
    page.click("#kirim")
    lewati_kode_pemulihan(page)
    page.wait_for_url(server + "/")
    page.goto(server + "/baca/17")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%') && document.querySelector('#bookTitle').textContent !== 'Wird geladen…'")
    assert page.inner_text("#tocLabel") == "Inhalt"
    page.click("#setBtn")
    assert "anzeigesprache" in page.inner_text("#setPanel").lower()
    page.goto(server + "/admin")
    assert page.inner_text("#login h1") == "Als Admin anmelden"
    assert not galat
    page.context.close()


# ------------------------------------------------------------------ isi buku & cari dari cerita per bahasa

def test_terjemahan_sinopsis_semua_bahasa():
    """Setiap bahasa punya sinopsis terjemahan tim untuk semua buku, plus contoh kueri cari dari cerita."""
    with TestClient(app) as c:
        semua = c.get("/api/books?limit=200").json()["results"]
        for kode in BAHASA:
            if kode == "id":
                continue
            r = c.get(f"/api/terjemahan/{kode}").json()
            assert r["bahasa"] == kode
            for b in semua:
                t = r["buku"].get(str(b["id"]))
                assert t and t["sinopsis"], f"{kode}: sinopsis {b['judul']} belum diterjemahkan"
                # keterangan isi/sampul ikut diterjemahkan bila bukunya punya
                full = c.get(f"/api/books/{b['id']}").json()
                if full.get("keterangan_sampul"):
                    assert t["keterangan_sampul"], f"{kode}: keterangan sampul {b['judul']}"
                if full.get("keterangan_isi"):
                    assert t["keterangan_isi"], f"{kode}: keterangan isi {b['judul']}"
            assert len(r["contoh"]) >= 5
        assert c.get("/api/terjemahan/xx").status_code == 404
        assert c.get("/api/cari-cerita", params={"q": "titan", "bahasa": "english"}).status_code == 422


@pytest.mark.parametrize("kode", [k for k in BAHASA if k != "id"])
def test_cari_dari_cerita_dalam_bahasa_tampilan(kode):
    """Kueri uji (terjemahan dari data/uji_cerita.json) menemukan buku yang benar di peringkat pertama."""
    from app.ir.multibahasa import baca_terjemahan
    t = baca_terjemahan(kode)
    assert len(t.uji) >= 40
    with TestClient(app) as c:
        benar = 0
        for q, judul in t.uji:
            hasil = c.get("/api/cari-cerita", params={"q": q, "bahasa": kode}).json()["results"]
            benar += bool(hasil) and hasil[0]["judul"] == judul
        assert benar / len(t.uji) >= 0.95, f"{kode}: P@1 {benar}/{len(t.uji)}"
        # contoh di kotak pencarian juga harus menemukan sesuatu
        for q in t.contoh:
            assert c.get("/api/cari-cerita", params={"q": q, "bahasa": kode}).json()["results"], q
        # tiga contoh di bawah kotak pencarian menggambarkan satu buku: hasilnya harus tepat satu buku,
        # tanpa buku lain yang hanya kebetulan memuat satu kata ("humanity", "fighting", …)
        for q in t.contoh[:3]:
            hasil = c.get("/api/cari-cerita", params={"q": q, "bahasa": kode}).json()["results"]
            assert len(hasil) == 1, (q, [b["judul"] for b in hasil])
        # kueri bahasa Indonesia tetap jalan walau bahasa tampilannya lain
        hasil = c.get("/api/cari-cerita", params={"q": "umat manusia melawan raksasa", "bahasa": kode}).json()["results"]
        assert hasil[0]["judul"] == "Attack on Titan"


def test_detail_dan_cari_cerita_dalam_bahasa_jepang(server, browser):
    page, galat = _halaman(browser, "ja")
    page.goto(server + "/")
    # contoh bahasa Indonesia tampil dulu, lalu diganti setelah terjemahan buku dimuat
    page.wait_for_function("document.querySelector('.story__examples [data-contoh]')?.textContent === '人類が巨人と戦う'")
    contoh = page.locator(".story__examples [data-contoh]").all_inner_texts()
    assert contoh[0] == "人類が巨人と戦う" and len(contoh) == 3
    assert "人類が巨人と戦う" in page.get_attribute("#storyQ", "placeholder")
    page.click(".story__examples [data-contoh]")
    page.wait_for_function("new URLSearchParams(location.search).get('cerita') && document.querySelector('.book .book__title')?.textContent === 'Attack on Titan'")
    # sinopsis tampil dalam bahasa Jepang, aslinya bisa dibuka
    page.goto(server + "/?buku=1")
    page.wait_for_selector("#detailTitle")
    sin = page.locator(".modal__synopsis").first
    assert sin.get_attribute("lang") == "ja" and "ブリトゥン" in sin.inner_text()
    assert page.locator("details.asli .modal__synopsis[lang=id]").count() == 1
    assert not galat
    page.context.close()


# Translator API tiruan: Chromium uji tidak punya model terjemahan, jadi "terjemahannya" diberi tanda 〔EN〕.
TRANSLATOR_TIRUAN = """
window.Translator = {
  async availability(o) { return o.sourceLanguage === 'id' && o.targetLanguage === 'en' ? 'available' : 'unavailable'; },
  async create(o) { return { async translate(t) { return '〔EN〕' + t; } }; },
};
"""


def _masuk(page, server):
    page.goto(server + "/masuk?daftar")
    page.fill("input[name=username]", "isi_" + uuid.uuid4().hex[:6])
    page.fill("input[name=sandi]", "rahasia12345")
    page.click("#kirim")
    lewati_kode_pemulihan(page)
    page.wait_for_url(server + "/")


def test_isi_buku_diterjemahkan_di_pembaca(server, browser):
    page, galat = _halaman(browser, "en")
    page.context.add_init_script(TRANSLATOR_TIRUAN)
    _masuk(page, server)
    page.goto(server + "/baca/17")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%')")
    # mula-mula teks asli; pilih "Translation" di panel Aa → halaman dimuat ulang dalam terjemahan
    page.click("#setBtn")
    page.wait_for_selector("#optIsiBox:not([hidden])")
    assert page.get_attribute("#optIsi [data-v=asli]", "aria-pressed") == "true"
    with page.expect_navigation():
        page.click("#optIsi [data-v=terjemahan]")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%')")
    frame = page.frame_locator("#epubView iframe")
    frame.locator("body").wait_for()
    page.wait_for_function("[...document.querySelectorAll('#epubView iframe')].some(f => (f.contentDocument?.body?.textContent || '').includes('〔EN〕'))")
    assert page.locator("#tabHlBtn").is_hidden() and page.locator("#tabCariBtn").is_hidden()
    assert page.evaluate("JSON.parse(localStorage.getItem('bookshelf-pembaca')).isi") == "terjemahan"
    page.click("#setBtn")
    assert page.get_attribute("#optIsi [data-v=terjemahan]", "aria-pressed") == "true"
    # kembali ke asli
    with page.expect_navigation():
        page.click("#optIsi [data-v=asli]")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%')")
    page.wait_for_function("[...document.querySelectorAll('#epubView iframe')].some(f => (f.contentDocument?.body?.textContent || '').trim().length > 20)")
    assert not page.evaluate("[...document.querySelectorAll('#epubView iframe')].some(f => (f.contentDocument?.body?.textContent || '').includes('〔EN〕'))")
    assert not galat
    page.context.close()


def test_pembaca_tanpa_translator_tetap_asli(server, browser):
    page, galat = _halaman(browser, "en")
    page.context.add_init_script("try { localStorage.setItem('bookshelf-pembaca', JSON.stringify({isi: 'terjemahan'})) } catch (e) {}")
    _masuk(page, server)
    page.goto(server + "/baca/17")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%')")
    page.wait_for_function("document.querySelector('#toast').textContent.includes('be translated in this browser')", timeout=15000)
    page.click("#setBtn")
    page.wait_for_selector("#optIsiBox:not([hidden])")
    assert page.is_disabled("#optIsi [data-v=terjemahan]")
    assert "Chrome" in page.inner_text("#isiHint")
    assert not galat
    page.context.close()


# ------------------------------------------------------------------ literatur dunia (buku berbahasa asing)

def test_literatur_dunia_domain_publik_lengkap():
    import datetime
    import zipfile
    from scripts.siapkan_literatur_dunia import DAFTAR
    batas = datetime.date.today().year - 70
    with TestClient(app) as c:
        semua = c.get("/api/books?limit=500").json()["results"]
        asing = [b for b in semua if b["bahasa"] != "id"]
        assert len(asing) == len(DAFTAR) == 32
        for b in asing:
            assert b["bahasa"] == "en" and b["bisa_dibaca"] and b["format"] == "epub" and b["sampul"], b["judul"]
            full = c.get(f"/api/books/{b['id']}").json()
            # sampul edisi Standard Ebooks, kecuali yang lukisannya belum domain publik (diganti sampul Tim Bookshelf)
            assert ("Standard Ebooks" in full["keterangan_sampul"]) != ("Tim Bookshelf" in full["keterangan_sampul"])
            assert "Sastra dunia" in full["subgenre"]
            assert c.get(b["sampul"]).headers["content-type"].startswith("image/")
        # semua pencipta (pengarang, penerjemah, ilustrator, pelukis sampul) wafat lebih dari 70 tahun lalu
        for slug, (_, pencipta) in DAFTAR.items():
            assert all(t < batas for t in pencipta.values()), slug
            with zipfile.ZipFile(ROOT / "data" / "domain-publik" / f"{slug}.epub") as z:
                assert z.read("mimetype") == b"application/epub+zip" and z.testzip() is None
            assert (ROOT / "data" / "domain-publik" / "sampul" / f"{slug}.jpg").stat().st_size > 20_000
        # sampul pengganti: lukisan lama dan nama pelukisnya tidak ada lagi di EPUB
        from scripts.siapkan_literatur_dunia import SAMPUL_SENDIRI
        for slug, pelukis in zip(sorted(SAMPUL_SENDIRI), ("Mead Schaeffer", "Francis Cugat")):
            with zipfile.ZipFile(ROOT / "data" / "domain-publik" / f"{slug}.epub") as z:
                semua_teks = b"".join(z.read(n) for n in z.namelist() if n.endswith((".opf", "colophon.xhtml")))
                assert pelukis.encode() not in semua_teks.replace(b"Francis Cugat, who completed", b""), slug
        # isi lengkap semua EPUB domain publik diindeks: bahasa Indonesia (stemmer) dan bahasa Inggris (literatur dunia)
        r = c.get("/api/cari-cerita", params={"q": "raksasa"}).json()
        assert r["isi_diindeks"] == sum(1 for b in semua if b["bisa_dibaca"] and b["format"] == "epub" and b["hak_akses"] == "domain_publik")
        # cari dari cerita (bahasa Indonesia) menemukan buku berbahasa Inggris dari sinopsisnya
        hasil = c.get("/api/cari-cerita", params={"q": "anak dibesarkan serigala di hutan"}).json()["results"]
        assert hasil[0]["judul"] == "The Jungle Book"


TRANSLATOR_KE_ID = """
window.Translator = {
  async availability(o) { return o.sourceLanguage === 'en' && o.targetLanguage === 'id' ? 'available' : 'unavailable'; },
  async create(o) { return { async translate(t) { return '〔ID〕' + t; } }; },
};
"""


def test_buku_inggris_di_tampilan_indonesia(server, browser):
    page, galat = _halaman(browser, "id")
    page.context.add_init_script(TRANSLATOR_KE_ID)
    _masuk(page, server)
    with TestClient(app) as c:
        fr = next(b for b in c.get("/api/books?limit=500").json()["results"] if b["judul"] == "Frankenstein")
    # kartu punya label bahasa, detail menyebut bahasanya
    page.goto(server + f"/?buku={fr['id']}")
    page.wait_for_selector("#detailTitle")
    assert "Inggris" in page.inner_text("#detail")
    page.goto(server + "/?genre=Sastra&sub=Sastra%20dunia")
    page.wait_for_selector(f'.book[data-id="{fr["id"]}"]')
    assert page.locator(f'.book[data-id="{fr["id"]}"] .cover__lang').first.inner_text() == "EN"
    assert page.locator(".book .cover__lang").count() >= 10
    # pembaca: pilihan "Isi buku" muncul walau tampilannya bahasa Indonesia, terjemahan en → id
    page.goto(server + f"/baca/{fr['id']}")
    page.wait_for_function("document.querySelector('#pct').textContent.includes('%')")
    page.click("#setBtn")
    page.wait_for_selector("#optIsiBox:not([hidden])")
    with page.expect_navigation():
        page.click("#optIsi [data-v=terjemahan]")
    page.wait_for_function("[...document.querySelectorAll('#epubView iframe')].some(f => (f.contentDocument?.body?.textContent || '').includes('〔ID〕'))")
    assert not galat
    page.context.close()


def test_adegan_literatur_dunia_ditemukan_dari_isi_dan_ringkasan_alur():
    """Adegan yang tidak disebut di sinopsis: kueri bahasa Inggris dicocokkan ke isi lengkap EPUB,
    kueri bahasa Indonesia ke ringkasan alur per adegan (data/alur.json)."""
    uji = json.loads((ROOT / "data" / "uji_isi_dunia.json").read_text(encoding="utf-8"))["kueri"]
    alur = json.loads((ROOT / "data" / "alur.json").read_text(encoding="utf-8"))
    with TestClient(app) as c:
        semua = c.get("/api/books?limit=500").json()["results"]
        asing = {b["judul"] for b in semua if b["bahasa"] != "id"}
        assert asing <= set(alur), "setiap buku berbahasa asing punya ringkasan alur"
        benar = 0
        for q, kode, judul in uji:
            hasil = c.get("/api/cari-cerita", params={"q": q, "bahasa": kode}).json()["results"]
            if hasil and hasil[0]["judul"] == judul:
                benar += 1
                assert hasil[0]["isi"]["jenis"] in ("teks", "alur")
        assert benar == len(uji), f"{benar}/{len(uji)}"
        # contoh nyata: bab aslinya ikut ditunjukkan
        h = c.get("/api/cari-cerita", params={"q": "croquet with flamingos", "bahasa": "en"}).json()["results"][0]
        assert h["isi"]["bab"].startswith("VIII") and h["isi"]["jenis"] == "teks"
        h = c.get("/api/cari-cerita", params={"q": "kroket dengan flamingo"}).json()["results"][0]
        assert h["isi"]["jenis"] == "alur"
        # kata umum satu kata tidak memunculkan buku hanya karena ada di isinya
        assert [b["judul"] for b in c.get("/api/cari-cerita", params={"q": "pirates", "bahasa": "en"}).json()["results"]] \
            == ["Treasure Island", "One Piece"]
