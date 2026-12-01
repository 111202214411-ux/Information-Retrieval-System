/* =========================================================
   Bookshelf — transisi halus untuk seluruh aplikasi.
   - Halus.ganti(fn): pergantian tampilan (mis. tema) dibuat pudar-silang. Seluruh layar,
     termasuk isi buku di dalam iframe, ikut berganti bersamaan, bukan satu per satu.
   - Halus.halaman(fn, arah): ganti halaman di pembaca, halaman lama bergeser keluar sambil memudar
     dan halaman baru masuk dari arah yang sama dengan arah bacanya.
   - Gambar sampul muncul perlahan begitu selesai dimuat, bukan tiba-tiba.
   Peramban tanpa View Transitions tetap berjalan seperti biasa, tanpa animasi.
   ========================================================= */
(function () {
  const root = document.documentElement;
  root.classList.add("halus");
  const gerakDikurangi = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const bisa = () => typeof document.startViewTransition === "function" && document.visibilityState === "visible";
  let aktif = null;

  function jalankan(ubah, jenis) {
    if (!bisa()) { const h = ubah(); return Promise.resolve(h); }
    if (jenis) root.dataset.vt = jenis; else delete root.dataset.vt;
    // transisi warna per elemen dimatikan selama pergantian: tangkapan layar baru harus sudah final
    const t = document.startViewTransition(() => { root.classList.add("vt-diam"); return ubah(); });
    aktif = t;
    const bersih = () => { if (aktif === t) { aktif = null; delete root.dataset.vt; root.classList.remove("vt-diam"); } };
    t.finished.then(bersih, bersih);
    t.ready.catch(() => {});            // dilewati karena transisi lain mulai: bukan galat
    return t.updateCallbackDone.catch(() => {});
  }

  const Halus = {
    /** Pudar-silang seluruh layar, untuk tema dan pengaturan tampilan lain. */
    ganti(ubah) { return jalankan(ubah, "tema"); },
    /** Ganti halaman: halaman lama bergeser keluar dan memudar, halaman baru masuk dari arah yang sama.
        arah "kanan" = halaman baru datang dari kanan, "kiri" = dari kiri, "pudar" = lompat (tanpa geser).
        Tidak memakai View Transitions: epub.js menata halaman lewat requestAnimationFrame, yang berhenti
        selama View Transition menunggu, sehingga layar bisa membeku. Di sini animasinya dua tahap. */
    halaman(ubah, arah) { return gantiHalaman(ubah, arah); },
  };

  const tunggu = (ms) => new Promise((r) => setTimeout(r, ms));
  const bingkai = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  let sibuk = false;
  async function gantiHalaman(ubah, arah) {
    const stage = document.querySelector(".stage");
    // selagi animasi berjalan, tekanan berikutnya langsung membalik halaman (tetap responsif saat ditahan)
    if (sibuk || !stage?.animate || document.visibilityState !== "visible") return ubah();
    sibuk = true;
    const geser = gerakDikurangi() || arah === "pudar" ? 0 : (arah === "kiri" ? 1 : -1) * 26;
    let keluar = null;
    try {
      keluar = stage.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: `translateX(${geser}px)` }],
        { duration: 120, easing: "cubic-bezier(.4, 0, 1, 1)", fill: "forwards" });
      await keluar.finished;
      const hasil = ubah();
      await Promise.race([Promise.resolve(hasil).catch(() => {}), tunggu(450)]);   // tunggu halaman tertata
      await bingkai();
      stage.animate([{ opacity: 0, transform: `translateX(${-geser}px)` }, { opacity: 1, transform: "none" }],
        { duration: 220, easing: "cubic-bezier(.2, .8, .2, 1)" });
      return hasil;
    } finally {
      keluar?.cancel();
      sibuk = false;
    }
  }
  window.Halus = Halus;

  /* ---- gambar muncul perlahan setelah dimuat ---- */
  const SELEKTOR = ".cover img, .genre-card img, .related img, .scroll img";
  const tandai = (img) => img.classList.add("dimuat");
  document.addEventListener("load", (e) => { if (e.target.matches?.(SELEKTOR)) tandai(e.target); }, true);
  document.addEventListener("error", (e) => { if (e.target.matches?.(SELEKTOR)) tandai(e.target); }, true);
  // jaring pengaman: gambar yang sudah lengkap sebelum sempat didengar (mis. dari cache) langsung tampil
  const periksa = (n) => {
    if (n.nodeType !== 1) return;
    const imgs = n.matches(SELEKTOR) ? [n] : n.querySelectorAll(SELEKTOR);
    for (const img of imgs) if (img.complete && img.naturalWidth) tandai(img);
  };
  new MutationObserver((ms) => { for (const m of ms) m.addedNodes.forEach(periksa); })
    .observe(root, { childList: true, subtree: true });
})();
