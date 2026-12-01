/* Bahasa tampilan Bookshelf.
   - Teks sumber ditulis dalam bahasa Indonesia dan dipakai langsung sebagai kunci terjemahan:
     T("Simpan ke Rak Saya") -> "Save to My Shelf" bila bahasanya English.
   - Kamus tiap bahasa ada di /static/lang/<kode>.js (dibuat oleh scripts/bangun_bahasa.py dari i18n/<kode>.txt)
     dan dimuat sinkron di <head>, jadi T() sudah siap sebelum skrip lain berjalan.
   - Variabel ditulis {nama}; bentuk jamak ditulis sebagai larik sesuai urutan JAMAK di bawah.
   - Elemen HTML diberi data-i18n (teks), data-i18n-html (isi HTML), atau data-i18n-attr="placeholder aria-label title".
   - Isi buku, judul, dan sinopsis tidak diterjemahkan: tetap dalam bahasa aslinya. */
(function () {
  "use strict";
  const DAFTAR = [
    { kode: "id", nama: "Bahasa Indonesia", lokal: "id-ID" },
    { kode: "en", nama: "English", lokal: "en" },
    { kode: "es", nama: "Español", lokal: "es" },
    { kode: "fr", nama: "Français", lokal: "fr" },
    { kode: "de", nama: "Deutsch", lokal: "de" },
    { kode: "pt", nama: "Português", lokal: "pt-BR" },
    { kode: "ru", nama: "Русский", lokal: "ru" },
    { kode: "ar", nama: "العربية", lokal: "ar", rtl: true },
    { kode: "hi", nama: "हिन्दी", lokal: "hi" },
    { kode: "zh", nama: "中文（简体）", lokal: "zh-CN" },
    { kode: "ja", nama: "日本語", lokal: "ja" },
    { kode: "ko", nama: "한국어", lokal: "ko" },
  ];
  // urutan bentuk jamak di berkas terjemahan (kategori Intl.PluralRules)
  const JAMAK = { ru: ["one", "few", "many", "other"], ar: ["zero", "one", "two", "few", "many", "other"] };
  const KUNCI_SIMPAN = "bookshelf-bahasa";
  const VERSI = "1";

  function simpanan() { try { return localStorage.getItem(KUNCI_SIMPAN) || ""; } catch (e) { return ""; } }
  function dariBrowser() {
    for (const l of navigator.languages || [navigator.language || ""]) {
      const k = String(l).toLowerCase().split(/[-_]/)[0];
      if (k === "ms") return "id";                 // bahasa Melayu paling dekat dengan bahasa Indonesia
      if (DAFTAR.some((b) => b.kode === k)) return k;
    }
    return "id";
  }
  const awal = simpanan();
  const kode = DAFTAR.some((b) => b.kode === awal) ? awal : dariBrowser();
  const info = DAFTAR.find((b) => b.kode === kode);
  let kamus = {};

  const html = document.documentElement;
  html.lang = kode;
  html.dir = info.rtl ? "rtl" : "ltr";

  const aturJamak = (() => { try { return new Intl.PluralRules(info.lokal); } catch (e) { return null; } })();
  function pilihJamak(bentuk, n) {
    if (!Array.isArray(bentuk)) return bentuk;
    const urutan = JAMAK[kode] || (bentuk.length > 1 ? ["one", "other"] : ["other"]);
    const kat = aturJamak && typeof n === "number" ? aturJamak.select(n) : "other";
    const i = urutan.indexOf(kat);
    return bentuk[i >= 0 && i < bentuk.length ? i : bentuk.length - 1];
  }

  /** Terjemahkan teks sumber (bahasa Indonesia). Variabel {x} diisi dari `v`; v.n memilih bentuk jamak. */
  function T(kunci, v) {
    let s = Object.prototype.hasOwnProperty.call(kamus, kunci) ? kamus[kunci] : kunci;
    s = pilihJamak(s, v && Number(v.n));
    if (v) s = String(s).replace(/\{(\w+)\}/g, (m, k) => (k in v ? v[k] : m));
    return s;
  }

  /** Pesan dari server (galat API): cocokkan utuh, lalu dengan angka diganti {n}, lalu bagian sebelum ": ". */
  function tPesan(msg) {
    msg = String(msg ?? "");
    if (!msg || kode === "id") return msg;
    if (kamus[msg]) return T(msg);
    const angka = msg.match(/\d+/);
    if (angka) {
      const k = msg.replace(/\d+/, "{n}");
      if (kamus[k]) return T(k, { n: Number(angka[0]) });
    }
    const i = msg.indexOf(": ");
    if (i > 0 && kamus[msg.slice(0, i)]) return `${T(msg.slice(0, i))}: ${msg.slice(i + 2)}`;
    return msg;
  }

  /** Terjemahkan elemen bertanda data-i18n* di dalam root (dipanggil sekali saat halaman dibuka). */
  function terapkan(root = document) {
    if (kode !== "id") {
      for (const el of root.querySelectorAll("[data-i18n]")) {
        const k = el.dataset.i18n || el.textContent.trim().replace(/\s+/g, " ");
        el.dataset.i18n = k;
        el.textContent = T(k);
      }
      for (const el of root.querySelectorAll("[data-i18n-html]")) {
        const k = el.dataset.i18nHtml || el.innerHTML.trim().replace(/\s+/g, " ");
        el.dataset.i18nHtml = k;
        el.innerHTML = T(k);
      }
      for (const el of root.querySelectorAll("[data-i18n-attr]")) {
        for (const a of el.dataset.i18nAttr.split(/\s+/)) {
          const asli = el.getAttribute(`data-i18n-${a}`) || el.getAttribute(a);
          if (!asli) continue;
          el.setAttribute(`data-i18n-${a}`, asli);
          el.setAttribute(a, T(asli));
        }
      }
      if (document.title && root === document) document.title = T(document.title);
    }
    pasangPemilih(root);
  }

  const GLOBE = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>';

  /** Pemilih bahasa: <span data-bahasa></span> diisi tombol bola dunia + <select> asli (nyaman di ponsel). */
  function pasangPemilih(root = document) {
    for (const slot of root.querySelectorAll("[data-bahasa]:not(.bahasa)")) {
      slot.classList.add("bahasa");
      const dgnNama = slot.dataset.bahasa === "nama";
      slot.innerHTML = `${GLOBE}<span class="bahasa__teks">${dgnNama ? info.nama : kode.toUpperCase()}</span>
        <select aria-label="${T("Bahasa")}">${DAFTAR.map((b) =>
          `<option value="${b.kode}" lang="${b.kode}" ${b.kode === kode ? "selected" : ""}>${b.nama}</option>`).join("")}</select>`;
      slot.title = T("Bahasa");
      slot.querySelector("select").addEventListener("change", (e) => ganti(e.target.value));
    }
  }

  /** Ganti bahasa: simpan di browser dan (kalau sudah masuk) di akun, lalu muat ulang halaman. */
  async function ganti(baru, { simpanAkun = true } = {}) {
    if (!DAFTAR.some((b) => b.kode === baru)) return;
    try { localStorage.setItem(KUNCI_SIMPAN, baru); } catch (e) { /* mode privat */ }
    if (simpanAkun && window.Sinkron?.user && window.Sinkron.ubahBahasa) {
      try { await window.Sinkron.ubahBahasa(baru); } catch (e) { /* tetap ganti di perangkat ini */ }
    }
    if (baru === kode) return;
    // muat ulang hanya bila pilihan benar-benar tersimpan (mode privat tanpa localStorage: jangan berputar-putar)
    if (simpanan() !== baru) return;
    try {
      const t = Number(sessionStorage.getItem("bookshelf-bahasa-muat") || 0);
      if (!simpanAkun && Date.now() - t < 10000) return;       // bahasa akun sudah dicoba barusan
      sessionStorage.setItem("bookshelf-bahasa-muat", String(Date.now()));
    } catch (e) { /* abaikan */ }
    location.reload();
  }

  /** Bahasa yang tersimpan di akun (dari perangkat lain) dipakai juga di perangkat ini. */
  function dariAkun(bahasaAkun) {
    if (!bahasaAkun || bahasaAkun === kode || !DAFTAR.some((b) => b.kode === bahasaAkun)) return;
    ganti(bahasaAkun, { simpanAkun: false });
  }

  // nama bahasa (mis. bahasa isi buku) dalam bahasa tampilan: "en" → "Inggris" / "English" / "英語"
  function namaBahasa(k) {
    try {
      const n = new Intl.DisplayNames([info.lokal], { type: "language" }).of(k);
      return n && n !== k ? n.charAt(0).toLocaleUpperCase(info.lokal) + n.slice(1) : k;
    } catch (e) { return (DAFTAR.find((d) => d.kode === k) || {}).nama || k; }
  }

  window.I18n = {
    kode, lokal: info.lokal, rtl: Boolean(info.rtl), daftar: DAFTAR, nama: info.nama, namaBahasa,
    T, tPesan, terapkan, ganti, dariAkun, pasangPemilih,
    kamus(data) { kamus = data || {}; },
    adaKamus: () => kode === "id" || Object.keys(kamus).length > 0,
  };
  window.T = T;

  // kamus dimuat sinkron (skrip berikutnya di halaman menunggu berkas ini selesai)
  if (kode !== "id") document.write(`<script src="/static/lang/${kode}.js?v=${VERSI}"><\/script>`);
})();
