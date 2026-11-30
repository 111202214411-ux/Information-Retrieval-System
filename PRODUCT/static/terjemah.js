/* Terjemahan isi buku di perangkat pembaca (Translator API bawaan browser).

   - Hanya untuk EPUB, dari bahasa buku (atur(kode), bawaan "id") ke bahasa tampilan (I18n.kode).
   - Model terjemahan berjalan di perangkat pembaca sendiri: isi buku tidak dikirim ke server mana pun.
   - Saat ini API ini hanya ada di Chrome 138+ dan Edge versi desktop. Di browser lain status() = "tidak"
     dan pembaca tetap memakai teks asli.
   - Struktur dokumen dipertahankan: tiap blok (paragraf, judul, butir daftar, …) diterjemahkan sendiri.
     Blok yang berisi tautan, catatan kaki, atau baris baru (<br>, misalnya pantun) diterjemahkan per potongan
     teks supaya tautan dan barisnya tidak hilang. */
(function () {
  const ADA = typeof self !== "undefined" && "Translator" in self;
  const BLOK = "p, h1, h2, h3, h4, h5, h6, li, dt, dd, blockquote, figcaption, caption, td, th, div";
  let asal = "id";
  const opsi = () => ({ sourceLanguage: asal, targetLanguage: I18n.kode });
  const cache = new Map();          // teks asli -> Promise<terjemahan>
  let penerjemah = null;
  let siap = null;

  // Di sebagian browser API-nya ada tetapi layanan modelnya tidak menjawab (mis. Chromium tanpa komponen
  // terjemahan). Jangan sampai pembaca ikut menunggu: anggap tidak tersedia setelah batas waktu.
  const batas = (p, ms, cadangan) => Promise.race([p, new Promise((ok) => setTimeout(() => ok(cadangan), ms))]);
  let statusTerakhir = null;

  /** "tidak" (API tidak ada / tidak menjawab) | "unavailable" | "downloadable" | "downloading" | "available" */
  async function status() {
    if (!ADA || I18n.kode === asal) return "tidak";
    if (statusTerakhir === "tidak") return "tidak";
    try { statusTerakhir = await batas(self.Translator.availability(opsi()), 2500, "tidak"); } catch (e) { statusTerakhir = "tidak"; }
    return statusTerakhir;
  }

  /** Siapkan penerjemah. Bila modelnya belum ada, ini harus dipanggil dari ketukan/klik pembaca. */
  function buat(onProgress) {
    if (!siap) {
      const tunggu = statusTerakhir === "available" ? 8000 : 0;     // model sudah ada: mestinya cepat
      const p = self.Translator.create({
        ...opsi(),
        monitor(m) { m.addEventListener("downloadprogress", (e) => onProgress?.(e.loaded)); },
      });
      siap = (tunggu ? batas(p, tunggu, null) : p)
        .then((t) => { if (!t) throw new Error("penerjemah tidak menjawab"); return (penerjemah = t); })
        .catch((e) => { siap = null; throw e; });
    }
    return siap;
  }

  /** Terjemahkan satu potongan teks; spasi di awal & akhir dipertahankan. */
  function teks(s) {
    const raw = String(s ?? "");
    const inti = raw.trim();
    if (!penerjemah || !/\p{L}/u.test(inti)) return Promise.resolve(raw);
    if (!cache.has(inti)) cache.set(inti, penerjemah.translate(inti).catch(() => inti));
    const awal = raw.match(/^\s*/)[0], akhir = raw.match(/\s*$/)[0];
    return cache.get(inti).then((t) => awal + t + akhir);
  }

  const punyaBlok = (el) => el.querySelector(BLOK) !== null;

  async function blok(el) {
    const rumit = el.querySelector("a, sup, sub, br, img, ruby, svg, math, code");
    if (!rumit) {
      const asli = el.textContent.replace(/\s+/g, " ");
      el.textContent = await teks(asli);
    } else {
      const doc = el.ownerDocument;
      const walker = doc.createTreeWalker(el, 4 /* NodeFilter.SHOW_TEXT */);
      const simpul = [];
      for (let n = walker.nextNode(); n; n = walker.nextNode()) if (/\p{L}/u.test(n.nodeValue)) simpul.push(n);
      await Promise.all(simpul.map(async (n) => { n.nodeValue = await teks(n.nodeValue); }));
    }
    if (I18n.rtl) el.setAttribute("dir", "rtl");
    el.setAttribute("lang", I18n.kode);
  }

  /** Terjemahkan seluruh isi satu dokumen bab (dipanggil dari hook epub.js sebelum bab ditampilkan). */
  async function dokumen(doc) {
    const body = doc.body || doc.getElementsByTagName("body")[0];
    if (!body || !penerjemah) return;
    const daftar = [...body.querySelectorAll(BLOK)].filter((el) => !punyaBlok(el) && /\p{L}/u.test(el.textContent));
    await Promise.all(daftar.map(blok));
  }

  window.TerjemahIsi = {
    ada: ADA, status, buat, teks, dokumen,
    atur(kode) { if ((kode || "id") !== asal) { asal = kode || "id"; statusTerakhir = null; } },
    get asal() { return asal; },
    get aktif() { return !!penerjemah; },
  };
})();
