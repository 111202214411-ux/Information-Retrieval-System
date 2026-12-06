"""Uji tampilan menyeluruh di browser sungguhan (Playwright + Chromium).

Dilewati otomatis kalau Playwright belum terpasang. Untuk menjalankannya:
    pip install playwright && python -m playwright install chromium
    python -m pytest -q tests/test_e2e.py
Server dijalankan di port acak dengan database & storage sementara (sama seperti tes lain).
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
import json
import re
import uuid
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
from bantu import Peramban, isi_daftar, server_https  # noqa: E402
ROOT = Path(__file__).resolve().parent.parent


def _port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    with server_https() as base:
        if not base:
            pytest.skip("server uji tidak menyala")
        yield base


@pytest.fixture(scope="module")
def browser():
    """Chromium; halaman dibuka dengan locale id-ID supaya tampilannya berbahasa Indonesia (bahasa mengikuti browser)."""
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:                       # chromium belum diunduh
            pytest.skip(f"Chromium tidak tersedia: {e}")
        yield Peramban(b)
        b.close()


def daftar(page, base):
    """Daftar (nama pengguna, email, kata sandi) lalu langsung masuk ke beranda."""
    nama = "e2e_" + uuid.uuid4().hex[:6]
    page.goto(base + "/masuk?daftar")
    isi_daftar(page, nama)
    page.wait_for_url(base + "/")
    return nama


def test_tamu_menjelajah_lalu_diminta_masuk(server, browser):
    page = browser.new_page(locale="id-ID")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(server + "/")
    page.wait_for_selector("#tamu:not([hidden])")
    page.goto(server + "/?buku=17")
    page.wait_for_selector("text=Masuk untuk membaca")
    page.goto(server + "/baca/17")
    assert "/masuk?lanjut=/baca/17" in page.url
    assert "membaca buku ini" in page.inner_text("#lead")
    assert not errors
    page.close()


def test_daftar_baca_sorot_cari_penanda(server, browser):
    page = browser.new_page(locale="id-ID", viewport={"width": 1100, "height": 720})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    nama = daftar(page, server)

    page.goto(server + "/baca/17#bab-3")
    page.wait_for_function("document.getElementById('where').textContent.includes('Bab 1')", timeout=15000)

    # sorot teks lewat pilihan di dalam iframe buku
    frame = page.frames[1]
    frame.evaluate("""() => { const p = [...document.querySelectorAll('p')].find(p => p.textContent.startsWith('Hari yang panas'));
        const r = document.createRange(); r.setStart(p.firstChild, 0); r.setEnd(p.firstChild, 40);
        const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""")
    page.wait_for_selector("#kbbi:not([hidden])")
    page.click('#selWarna [data-warna="biru"]')
    assert page.evaluate("Object.keys(JSON.parse(localStorage.getItem('bookshelf-sorotan'))).length") == 1

    # penanda
    page.keyboard.press("b")
    assert page.get_attribute("#markBtn", "aria-pressed") == "true"

    # cari di dalam buku
    page.keyboard.press("/")
    page.fill("#cariQ", "Mariamin")
    page.keyboard.press("Enter")
    page.wait_for_function("/hasil untuk/.test(document.getElementById('cariInfo').textContent)", timeout=20000)
    page.click('#cariList [data-hasil="2"]')
    page.wait_for_timeout(500)

    # panel sorotan berisi satu sorotan
    page.keyboard.press("t")
    page.click('[data-tab="hl"]')
    assert page.locator("#hlList .note").count() == 1
    assert not errors
    page.close()


def test_rakku_koleksi_dan_statistik(server, browser):
    page = browser.new_page(locale="id-ID")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    daftar(page, server)
    page.goto(server + "/?buku=17")
    page.click("#koleksiBtn")
    page.fill("#koleksiCepat input", "Sastra lama")
    page.keyboard.press("Enter")
    page.goto(server + "/?rak=koleksi")
    page.wait_for_selector("text=Sastra lama")
    page.goto(server + "/?rak=statistik")
    page.fill("#targetForm input", "10")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=/ 10 buku")
    assert not errors
    page.close()


def test_akun_baru_tidak_mewarisi_data_browser(server, browser):
    """Data baca yang tertinggal di browser (tanpa pemilik, atau milik akun lain) tidak boleh
    ikut masuk ke akun yang baru dibuat; akun baru mulai kosong, di browser maupun di server."""
    page = browser.new_page(locale="id-ID")
    page.goto(server + "/masuk")
    t = 1795692230593
    page.evaluate(f"""() => {{
        localStorage.setItem('bookshelf-rakku', JSON.stringify({{"16": {{"status": "selesai", "t": {t}}}, "31": {{"status": "sedang", "t": {t}}}}}));
        localStorage.setItem('bookshelf-progres', JSON.stringify({{"16": {{"persen": 100, "t": {t}}}}}));
        localStorage.removeItem('bookshelf-sinkron');
    }}""")
    daftar(page, server)
    page.wait_for_function("() => window.Sinkron && window.Sinkron.status === 'tersinkron'")
    lokal = page.evaluate("() => [localStorage.getItem('bookshelf-rakku'), localStorage.getItem('bookshelf-progres')]")
    assert all(x in (None, "{}") for x in lokal)
    server_data = page.evaluate("""async () => (await (await fetch('/api/sinkron', {method: 'POST',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({sejak: 0, data: []})})).json()).data""")
    assert server_data == []
    page.close()


def test_jenis_dan_ketersediaan_di_bawah_judul_daftar(server, browser):
    """Type dan Availability: dua tombol pilihan bersebelahan di bawah judul "Semua buku", masing-masing membuka menu."""
    page = browser.new_page(locale="id-ID")
    page.goto(server + "/")
    page.wait_for_function("document.querySelector('#shelf').getAttribute('aria-busy') === 'false' && document.querySelector('#nTersedia').textContent !== ''")
    # bersebelahan (satu baris), di antara judul daftar dan rak buku
    pos = page.evaluate("""() => Object.fromEntries(['shelfTitle', 'jenisBtn', 'tersediaBtn', 'shelf']
        .map((id) => [id, document.getElementById(id).getBoundingClientRect()]).map(([k, r]) => [k, [r.top, r.left, r.right]]))""")
    assert pos["shelfTitle"][0] < pos["jenisBtn"][0] < pos["shelf"][0]
    assert abs(pos["jenisBtn"][0] - pos["tersediaBtn"][0]) < 2 and pos["jenisBtn"][2] < pos["tersediaBtn"][1]
    assert page.locator(".filters #jenisBtn").count() == 0
    assert page.is_hidden("#jenisGroup") and page.is_hidden("#tersediaGroup")
    assert page.inner_text("#jenisNilai") == "Semua" and page.inner_text("#tersediaNilai") == "Semua"
    total = page.locator("#shelf .book").count()
    n_ya, n_tidak = int(page.inner_text("#nTersedia")), int(page.inner_text("#nTidak"))
    assert n_ya + n_tidak == total and n_ya >= 15 and n_tidak > 0
    # buka menu Availability, pilih "Tersedia"
    page.click("#tersediaBtn")
    assert page.get_attribute("#tersediaBtn", "aria-expanded") == "true" and page.is_visible("#tersediaGroup")
    page.click("#tersediaGroup [data-tersedia=ya]")
    page.wait_for_function(f"document.querySelectorAll('#shelf .book').length === {n_ya}")
    assert "tersedia=ya" in page.url and page.is_hidden("#tersediaGroup")
    assert page.inner_text("#tersediaNilai") == "Tersedia"
    assert page.locator("#shelf .book").count() == page.locator("#shelf .book .book__badge").count()
    # dengan keyboard: panah bawah membuka menu, Escape menutupnya, Enter memilih
    page.focus("#tersediaBtn")
    page.keyboard.press("ArrowDown")
    assert page.is_visible("#tersediaGroup")
    page.keyboard.press("Escape")
    assert page.is_hidden("#tersediaGroup")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")          # dari "Tersedia" (terpilih) ke "Tidak tersedia"
    page.keyboard.press("Enter")
    page.wait_for_function(f"document.querySelectorAll('#shelf .book').length === {n_tidak}")
    assert page.locator("#shelf .book .book__badge").count() == 0
    # klik di luar menutup menu
    page.click("#jenisBtn")
    page.mouse.click(5, 5)
    assert page.is_hidden("#jenisGroup")
    # digabung dengan Type: komik yang bisa dibaca
    page.click("#tersediaBtn"); page.click("#tersediaGroup [data-tersedia=ya]")
    page.click("#jenisBtn"); page.click("#jenisGroup [data-jenis=komik]")
    page.wait_for_function("location.search.includes('jenis=komik') && location.search.includes('tersedia=ya') && document.querySelector('#shelf').getAttribute('aria-busy') === 'false'")
    assert page.inner_text("#jenisNilai") == "Komik"
    assert page.locator("#shelf .book").count() == page.locator("#shelf .book .cover__tag").count() > 0
    page.close()


def test_lupa_sandi_tanpa_pengaturan_email_mengarahkan_ke_pengelola(server, browser):
    """Server uji belum bisa mengirim email: halaman lupa kata sandi menjelaskannya, tanpa formulir yang sia-sia.
    Tautan reset yang tidak berlaku menawarkan meminta tautan baru."""
    page = browser.new_page(locale="id-ID")
    page.goto(server + "/masuk?lupa")
    page.wait_for_function("document.querySelector('#kirim').hidden")
    assert "belum bisa mengirim email" in page.inner_text("#lead")
    assert "kata sandi sementara" in page.inner_text(".gerbang__kartu")
    page.goto(server + "/masuk?reset=" + "x" * 43)
    page.wait_for_selector("#mintaBaru:not([hidden])")
    assert "kedaluwarsa" in page.inner_text("#pesan") and page.url.endswith("/masuk")     # token dihapus dari alamat
    page.close()


def test_lupa_sandi_lewat_tautan_di_email(browser, tmp_path):
    """Seperti situs pada umumnya: email saat daftar -> "Lupa kata sandi?" -> tautan di email -> kata sandi baru."""
    st = tmp_path / "st"
    env = {"BOOKSHELF_DB": str(tmp_path / "t.db"), "BOOKSHELF_STORAGE": str(st), "BOOKSHELF_SMTP_UJI": "1"}
    with server_https(env) as base:
        if not base:
            pytest.skip("server uji tidak menyala")
        p = browser.new_page(locale="id-ID")
        nama = daftar(p, base)
        p.close()
        q = browser.new_page(locale="id-ID")
        q.goto(base + "/masuk")
        q.click("#lupa")
        q.fill("input[name=email]", f"{nama.upper()}@contoh.id")
        q.click("#kirim")
        q.wait_for_selector("#terkirim:not([hidden])")
        assert q.inner_text("#judulMasuk") == "Periksa email Anda" and "@contoh.id" in q.inner_text("#terkirimInfo")
        surat = [json.loads(b) for b in (st / "kotak-uji.jsonl").read_text(encoding="utf-8").splitlines()]
        assert surat[-1]["ke"] == f"{nama}@contoh.id"
        tautan = re.search(r"https://bookshelf\.test(/masuk\?reset=[\w-]+)", surat[-1]["teks"]).group(1)
        q.goto(base + tautan)
        q.wait_for_function("document.querySelector('#lead').textContent.includes('@')")
        assert f"@{nama}" in q.inner_text("#lead") and q.url.endswith("/masuk")
        q.fill("input[name=sandi]", "sandibaru123")
        q.click("#kirim")
        q.wait_for_url(base + "/")
        assert q.evaluate("fetch('/api/akun/saya').then(r => r.json()).then(j => j.masuk)")
        # tautan sekali pakai
        q.context.clear_cookies()
        q.goto(base + tautan)
        q.wait_for_selector("#mintaBaru:not([hidden])")
        # masuk dengan email + kata sandi baru
        q.goto(base + "/masuk")
        q.fill("input[name=username]", f"{nama}@contoh.id")
        q.fill("input[name=sandi]", "sandibaru123")
        q.click("#kirim")
        q.wait_for_url(base + "/")
        q.close()


def test_kaki_halaman_berisi_tautan_dan_berpindah_tanpa_muat_ulang(server, browser):
    page = browser.new_page(locale="id-ID")
    page.goto(server + "/")
    page.wait_for_function("document.querySelector('#shelf').getAttribute('aria-busy') === 'false'")
    kaki = page.locator("#kaki")
    for teks in ("Jelajahi", "Rak Saya", "Akun & bantuan", "Tentang buku gratis", "Kembali ke atas"):
        assert teks.lower() in kaki.inner_text().lower()
    assert page.locator("#kakiTahun").inner_text().isdigit()
    assert "tugas Sistem Temu Kembali" not in kaki.inner_text() and "/opds" not in kaki.inner_text()
    page.evaluate("window.__tetap = 1")
    page.click("#kaki a[href='/?tersedia=ya']")
    page.wait_for_function("location.search === '?tersedia=ya' && document.querySelector('#shelf').getAttribute('aria-busy') === 'false'")
    assert page.evaluate("window.__tetap") == 1          # tidak memuat ulang halaman
    assert page.inner_text("#tersediaNilai") == "Tersedia" and page.evaluate("scrollY") == 0
    page.click("#kaki a[data-kaki-cerita]")
    page.wait_for_function("document.activeElement && document.activeElement.id === 'storyQ'")
    page.go_back()
    page.wait_for_function("location.search === '?tersedia=ya'")
    page.close()


def test_jelajah_genre_satu_baris_yang_digeser(server, browser):
    page = browser.new_page(locale="id-ID", viewport={"width": 1280, "height": 900})
    page.goto(server + "/")
    page.wait_for_selector(".genre-card")
    tinggi = page.evaluate("[...document.querySelectorAll('.genre-card')].map(k => Math.round(k.getBoundingClientRect().top))")
    assert len(set(tinggi)) == 1 and len(tinggi) > 4              # semua kartu di satu baris
    assert page.is_disabled("#genreKiri") and not page.is_disabled("#genreKanan")
    page.click("#genreKanan")
    # satu klik menggeser satu layar penuh (4 kartu); tunggu animasi gesernya selesai
    page.wait_for_function("!genreKiri.disabled && Math.abs(genreGrid.scrollLeft / "
                           "(genreGrid.querySelector('.genre-card').offsetWidth + 16) - 4) < 0.05")
    page.click("#genreKiri")
    page.wait_for_function("genreGrid.scrollLeft < 1 && genreKiri.disabled")
    page.close()


def test_tampilan_hp_rapi_tanpa_geser_ke_samping(server, browser):
    """Di layar HP (320 & 360 px): tidak ada yang keluar layar, kepala halaman satu baris,
    dan kepala halaman menyingkir saat bergulir ke bawah lalu muncul lagi saat bergulir ke atas."""
    LUBER = """() => { const W = document.documentElement.clientWidth;
      return [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect();
        if (!r.width || r.right <= W + 1 || getComputedStyle(e).position === 'fixed') return false;
        for (let p = e.parentElement; p && p !== document.body; p = p.parentElement)
          if (getComputedStyle(p).overflowX !== 'visible' && p.getBoundingClientRect().right <= W + 1) return false;
        return true; }).map(e => e.id || e.className || e.tagName).slice(0, 5); }"""
    for lebar in (320, 360):
        ctx = browser.new_context(locale="en-US", viewport={"width": lebar, "height": 740}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        daftar(page, server)
        for jalur in ("/", "/?buku=1", "/?rak=statistik", "/?cerita=" + "humanity fighting giants"):
            page.goto(server + jalur)
            page.wait_for_timeout(1200)
            assert page.evaluate(LUBER) == [], (lebar, jalur)
            assert page.evaluate("document.documentElement.scrollWidth") <= lebar, (lebar, jalur)
        page.goto(server + "/")
        page.wait_for_selector("#shelf .book")
        atas = page.evaluate("[...document.querySelectorAll('.topbar .logo, #rakBtn, #akunBtn, #themeBtn, .topbar [data-bahasa]')]"
                             ".map(e => Math.round(e.getBoundingClientRect().top + e.getBoundingClientRect().height / 2))")
        assert max(atas) - min(atas) <= 2, atas                      # logo dan 4 tombol sebaris
        page.mouse.wheel(0, 900)
        page.wait_for_function("document.querySelector('.topbar').classList.contains('topbar--sembunyi')")
        page.mouse.wheel(0, -200)
        page.wait_for_function("!document.querySelector('.topbar').classList.contains('topbar--sembunyi')")
        ctx.close()


def test_tema_pembaca_tidak_terbawa_tema_sebelumnya(server, browser):
    """Tema yang pernah dipakai lalu dipilih lagi harus benar-benar dipakai (Gelap -> Sepia -> Gelap -> Terang)."""
    page = browser.new_page(locale="en-US")
    daftar(page, server)
    page.goto(server + "/baca/53")
    page.wait_for_function("document.querySelector('#stage iframe')?.contentDocument?.body?.textContent.length > 50", timeout=20000)
    WARNA = {"terang": "rgb(251, 248, 241)", "sepia": "rgb(242, 230, 207)", "gelap": "rgb(21, 24, 22)"}
    for tema in ("gelap", "sepia", "gelap", "terang", "sepia", "terang"):
        page.evaluate(f"document.querySelector('#optTema [data-v={tema}]').click()")
        page.wait_for_function(
            "([w]) => [...document.querySelectorAll('iframe')].every(f => f.contentDocument && "
            "getComputedStyle(f.contentDocument.body).backgroundColor === w)", arg=[WARNA[tema]], timeout=5000)
        assert page.get_attribute(f"#optTema [data-v={tema}]", "aria-pressed") == "true"
        assert page.evaluate("document.querySelectorAll('#optTema [aria-pressed=true]').length") == 1
    page.close()


def test_alamat_tidak_dikenal_tidak_membuat_rak_gagal(server, browser):
    page = browser.new_page(locale="en-US")
    for jalur, judul in (("/?seri=tidak-ada", "Sorry, this page doesn't exist"), ("/?penulis=tidak-ada", "Sorry, this page doesn't exist"),
                         ("/?genre=Ngawur", "All books"), ("/?urut=ngawur", "All books"), ("/?suasana=Ngawur", "All books")):
        page.goto(server + jalur)
        page.wait_for_function("document.querySelector('#shelf').getAttribute('aria-busy') === 'false'")
        assert page.inner_text("#shelfTitle") == judul, jalur
        assert "Check your internet connection" not in page.inner_text("#empty"), jalur
    page.goto(server + "/?seri=tidak-ada")
    page.wait_for_function("document.querySelector('#shelf').getAttribute('aria-busy') === 'false'")
    page.click("#empty [data-semua]")
    page.wait_for_function("location.search === '' && document.querySelectorAll('#shelf .book').length > 10")
    page.close()


def test_bahasa_bawaan_tidak_disimpan_ke_akun(server, browser):
    """Bahasa bawaan (tidak pernah dipilih) tidak menimpa pilihan pembaca di perangkat lain."""
    ctx = browser._b.new_context(ignore_https_errors=True)
    page = ctx.new_page()
    daftar(page, server)
    page.wait_for_timeout(1500)
    assert page.evaluate("fetch('/api/akun/saya').then(r => r.json()).then(j => j.bahasa)") in (None, "")
    ctx.close()


def test_hapus_dari_lanjutkan_membaca_dan_urungkan(server, browser):
    page = browser.new_page(locale="id-ID")
    daftar(page, server)
    page.evaluate("Rak.setStatus(53, 'sedang'); Rak.saveProgress(53, 'epubcfi(/6/8)', 0.4); Rak.setStatus(1, 'sedang')")
    page.goto(server + "/")
    kartu = page.locator('#readingRow [data-baca="53"]')
    kartu.wait_for()
    assert page.locator("#readingRow .reading__item").count() == 2
    kartu.locator(".reading__hapus").click()
    page.wait_for_selector('#readingRow [data-baca="53"]', state="detached")
    assert page.evaluate("Rak.status(53)") == "" and page.evaluate("Rak.progress(53)") is None
    assert page.locator("#readingRow .reading__item").count() == 1
    # notifikasi dengan tombol Urungkan mengembalikan status dan posisi baca
    page.locator("#toast .toast__aksi").click()
    page.wait_for_selector('#readingRow [data-baca="53"]')
    assert page.evaluate("Rak.status(53)") == "sedang"
    assert page.evaluate("Rak.progress(53).persen") == 0.4
    # buku terakhir dihapus: bagian Lanjutkan membaca hilang
    page.locator('#readingRow [data-baca="53"] .reading__hapus').click()
    page.wait_for_selector('#readingRow [data-baca="53"]', state="detached")
    page.locator('#readingRow [data-baca="1"] .reading__hapus').click()
    page.wait_for_selector("#reading", state="hidden")
    page.close()


def test_kepala_halaman_tidak_melebar_di_layar_sedang(server, browser):
    page = browser.new_page(locale="en-US", viewport={"width": 768, "height": 800})
    daftar(page, server)
    page.evaluate("Rak.setStatus(1, 'sedang'); Rak.setStatus(2, 'ingin')")
    for lebar in (700, 768, 900, 1024, 1100):
        page.set_viewport_size({"width": lebar, "height": 800})
        page.goto(server + "/")
        page.wait_for_selector("#shelf .book")
        assert page.evaluate("document.scrollingElement.scrollWidth - innerWidth") <= 1, lebar
    page.close()


def test_posisi_tersimpan_rusak_tidak_mengunci_buku(server, browser):
    page = browser.new_page(locale="en-US")
    daftar(page, server)
    for pos in ("x", "epubcfi(/6/999!/4/2)"):
        page.evaluate(f"Rak.saveProgress(53, {pos!r}, 0.3)")
        page.goto(server + "/baca/53")
        # buku tetap terbuka (dari awal), bukan "berkas buku tidak dapat dibuka"
        page.wait_for_function("document.querySelector('#stage iframe')?.contentDocument?.body?.textContent.length > 50", timeout=20000)
    page.close()
