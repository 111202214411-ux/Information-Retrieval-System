"""Transisi halus: tema, jendela, halaman buku, dan gambar (browser tanpa "kurangi gerakan")."""
import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_e2e import browser, daftar, server  # noqa: E402,F401  (fixture dipakai ulang)

PANTAU_VT = """
window.__vt = [];
const asli = document.startViewTransition?.bind(document);
if (asli) document.startViewTransition = (cb) => {
  const t = asli(cb);
  t.ready.then(() => __vt.push('jalan'), (e) => __vt.push('gagal ' + e.name));
  t.finished.then(() => __vt.push('selesai'));
  return t;
};
"""

OPASITAS = """() => new Promise((r) => {
  const s = document.querySelector('.stage'), v = [], t0 = performance.now();
  const f = () => { v.push(parseFloat(getComputedStyle(s).opacity)); if (performance.now() - t0 < 700) requestAnimationFrame(f); else r(v); };
  f();
})"""


def _halaman(browser, server):
    ctx = browser.new_context(locale="en-US", reduced_motion="no-preference", viewport={"width": 1100, "height": 700})
    ctx.add_init_script(PANTAU_VT)
    page = ctx.new_page()
    page.on("close", lambda _: ctx.close())
    daftar(page, server)
    return page


def test_tema_rak_berganti_dengan_pudar_silang(server, browser):
    page = _halaman(browser, server)
    page.wait_for_selector("#shelf .book")
    awal = page.evaluate("getComputedStyle(document.body).backgroundColor")
    page.click("#themeBtn")
    page.wait_for_function("__vt.includes('selesai')")
    assert "jalan" in page.evaluate("__vt")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != awal
    assert not page.evaluate("document.documentElement.classList.contains('vt-diam')")
    # sampul muncul perlahan, dan semua sampul yang dimuat akhirnya tampil
    # (gambar lazy di luar layar belum dimuat; yang sudah selesai dimuat harus sudah tampil)
    page.wait_for_function("[...document.querySelectorAll('.cover img')].filter(i => i.complete && i.naturalWidth)"
                           ".every(i => i.classList.contains('dimuat'))")
    assert page.evaluate("document.querySelectorAll('.cover img.dimuat').length") > 10
    assert page.evaluate("document.querySelectorAll('#shelf .book.muncul').length") > 0
    page.close()


def test_jendela_detail_menutup_dengan_animasi(server, browser):
    page = _halaman(browser, server)
    page.click("#shelf .book .book__btn")
    page.wait_for_selector("#detail[open]")
    page.wait_for_timeout(400)
    page.keyboard.press("Escape")
    assert page.evaluate("getComputedStyle(document.querySelector('#detail')).display") == "block"   # masih memudar
    page.wait_for_function("getComputedStyle(document.querySelector('#detail')).display === 'none'", timeout=2000)
    page.close()


def test_pembaca_tema_dan_ganti_halaman_halus(server, browser):
    page = _halaman(browser, server)
    page.goto(server + "/baca/53")
    page.wait_for_function("document.querySelector('#stage iframe')?.contentDocument?.body?.textContent.length > 50", timeout=20000)
    page.wait_for_timeout(800)
    # tema: seluruh layar termasuk isi buku dipudar-silang bersamaan
    page.evaluate("__vt.length = 0; document.querySelector('#optTema [data-v=gelap]').click()")
    page.wait_for_function("__vt.includes('selesai')")
    assert "jalan" in page.evaluate("__vt")
    assert page.evaluate("getComputedStyle(document.querySelector('#stage iframe').contentDocument.body).backgroundColor") == "rgb(21, 24, 22)"
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(600)
    # ganti halaman: area buku memudar lalu kembali, maju tepat satu halaman, tanpa membekukan layar
    for tombol in ("ArrowRight", "ArrowLeft"):
        sebelum = page.inner_text("#where")
        page.keyboard.press(tombol)
        nilai = page.evaluate(OPASITAS)
        assert min(nilai) < 0.5 and nilai[-1] == 1, nilai
        assert page.inner_text("#where") != sebelum
    page.wait_for_timeout(400)
    # gambar judul hitam di atas latar transparan dibalik jadi terang di tema gelap supaya terbaca
    tinta = page.evaluate("[...document.querySelectorAll('#stage iframe')].flatMap(f => [...f.contentDocument.querySelectorAll('img.bs-tinta')])"
                          ".map(i => getComputedStyle(i).filter)")
    assert tinta and all(f.startswith("invert") for f in tinta), tinta
    page.close()
