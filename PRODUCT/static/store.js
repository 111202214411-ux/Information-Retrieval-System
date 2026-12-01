/* Penyimpanan lokal bersama untuk rak (script.js) dan pembaca (reader.js), plus
   sinkronisasi ke akun (tahap 4).

   Data disimpan di localStorage per jenis:
     rak      { idBuku: { status, t } }
     progres  { idBuku: { pos, persen, t } }
     sorotan  { id: { buku, cfi, teks, warna, catatan, t } }      (sorotan teks EPUB)
     penanda  { id: { buku, pos, label, persen, t } }               (penanda halaman, semua format)
   t = waktu perubahan (ms). Data yang dihapus disimpan sebagai { _hapus: true, t } supaya
   penghapusannya ikut tersinkron ke perangkat lain.

   Menjelajah katalog boleh tanpa akun; membaca, Rak Saya, sorotan, dan penanda wajib masuk
   (lihat app/gerbang.py). Perubahan disimpan di browser dulu (supaya tetap jalan saat offline),
   lalu dikirim ke /api/sinkron (yang lebih baru menang), dan perubahan dari perangkat lain ikut diterima.
   Setiap akses localStorage dibungkus try/catch karena bisa diblokir (mode privat). */
(function () {
  const KEYS = {
    rak: "bookshelf-rakku",
    progres: "bookshelf-progres",
    sorotan: "bookshelf-sorotan",
    penanda: "bookshelf-penanda",
    koleksi: "bookshelf-koleksi",          // { id: { nama, buku: [idBuku] } }        rak buatan sendiri
    harian: "bookshelf-harian",            // { "2026-11-26:perangkat": { halaman } } untuk statistik
    pengaturan: "bookshelf-pengaturan-akun",  // { target: { buku, tahun } }
  };
  const KEY_SET = "bookshelf-pembaca";      // pengaturan tampilan pembaca (tidak disinkronkan)
  const KEY_SYNC = "bookshelf-sinkron";     // { user, sejak, dorong }

  function read(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch (e) { return fallback; }
  }
  function write(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* abaikan */ }
  }
  const coll = (jenis) => read(KEYS[jenis], {});
  const live = (obj) => Object.fromEntries(Object.entries(obj).filter(([, v]) => v && !v._hapus));
  const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`);
  function perangkat() {
    try {
      let id = localStorage.getItem("bookshelf-perangkat");
      if (!id) { id = uid().slice(0, 8); localStorage.setItem("bookshelf-perangkat", id); }
      return id;
    } catch (e) { return "x"; }
  }
  let lastT = 0;
  const now = () => (lastT = Math.max(Date.now(), lastT + 1));   // selalu naik, walau dalam milidetik yang sama

  function put(jenis, kunci, isi) {
    const all = coll(jenis);
    all[kunci] = isi ? { ...isi, t: now() } : { _hapus: true, t: now() };
    write(KEYS[jenis], all);
    changed(jenis, kunci);
  }
  function changed(jenis, kunci) {
    window.dispatchEvent(new CustomEvent("data:berubah", { detail: { jenis, kunci } }));
    if (jenis === "rak") window.dispatchEvent(new CustomEvent("rak:berubah", { detail: { id: kunci } }));
    Sinkron.nanti();
  }

  const T = window.T || ((s) => s);              // terjemahan (static/i18n.js)
  const STATUS = {
    ingin: T("Ingin dibaca"),
    sedang: T("Sedang dibaca"),
    selesai: T("Selesai"),
  };
  const WARNA = {
    kuning: T("Kuning"),
    hijau: T("Hijau"),
    biru: T("Biru"),
    merah: T("Merah muda"),
  };

  window.Rak = {
    STATUS,
    WARNA,
    all() { return Object.fromEntries(Object.entries(live(coll("rak"))).filter(([, v]) => v.status)); },
    status(id) { return (this.all()[id] || {}).status || ""; },
    setStatus(id, status) { put("rak", String(id), status ? { status } : null); },
    /* membuka pembaca: buku menjadi "sedang dibaca", kecuali sudah ditandai selesai */
    markOpened(id) {
      const cur = this.status(id);
      if (cur !== "selesai" && cur !== "sedang") this.setStatus(id, "sedang");
    },
    count() {
      const c = { ingin: 0, sedang: 0, selesai: 0 };
      for (const v of Object.values(this.all())) if (c[v.status] !== undefined) c[v.status]++;
      return c;
    },

    progress(id) { return live(coll("progres"))[id] || null; },
    allProgress() { return live(coll("progres")); },
    saveProgress(id, pos, persen) {
      put("progres", String(id), { pos, persen: Math.max(0, Math.min(1, persen || 0)) });
    },
    clearProgress(id) { put("progres", String(id), null); },

    /* ---- sorotan (EPUB) ---- */
    highlights(bookId) {
      const all = Object.entries(live(coll("sorotan"))).map(([id, v]) => ({ id, ...v }));
      return (bookId == null ? all : all.filter((h) => String(h.buku) === String(bookId)))
        .sort((a, b) => (a.urut ?? 0) - (b.urut ?? 0) || a.t - b.t);
    },
    addHighlight(h) { const id = uid(); put("sorotan", id, { ...h, dibuat: Date.now() }); return id; },
    updateHighlight(id, patch) {
      const cur = live(coll("sorotan"))[id];
      if (cur) { const { t, ...rest } = cur; put("sorotan", id, { ...rest, ...patch }); }
    },
    removeHighlight(id) { put("sorotan", id, null); },
    restoreHighlight(h) { const { id, t, ...rest } = h; put("sorotan", id, rest); },

    /* ---- penanda halaman (semua format) ---- */
    bookmarks(bookId) {
      const all = Object.entries(live(coll("penanda"))).map(([id, v]) => ({ id, ...v }));
      return (bookId == null ? all : all.filter((b) => String(b.buku) === String(bookId)))
        .sort((a, b) => (a.persen ?? 0) - (b.persen ?? 0));
    },
    addBookmark(b) { const id = uid(); put("penanda", id, { ...b, dibuat: Date.now() }); return id; },
    removeBookmark(id) { put("penanda", id, null); },
    restoreBookmark(b) { const { id, t, ...rest } = b; put("penanda", id, rest); },

    /* ---- koleksi (rak buatan sendiri) ---- */
    collections() {
      return Object.entries(live(coll("koleksi"))).map(([id, v]) => ({ id, ...v, buku: v.buku || [] }))
        .sort((a, b) => a.nama.localeCompare(b.nama, "id"));
    },
    addCollection(nama) { const id = uid(); put("koleksi", id, { nama: nama.trim().slice(0, 60), buku: [] }); return id; },
    renameCollection(id, nama) { const c = live(coll("koleksi"))[id]; if (c) put("koleksi", id, { nama: nama.trim().slice(0, 60), buku: c.buku || [] }); },
    removeCollection(id) { put("koleksi", id, null); },
    toggleInCollection(id, bookId) {
      const c = live(coll("koleksi"))[id];
      if (!c) return;
      const set = new Set((c.buku || []).map(Number));
      if (set.has(Number(bookId))) set.delete(Number(bookId)); else set.add(Number(bookId));
      put("koleksi", id, { nama: c.nama, buku: [...set] });
    },

    /* ---- statistik baca: halaman per hari (per perangkat, supaya dua perangkat tidak saling menimpa) ---- */
    addPagesRead(n) {
      if (!n || n < 0) return;
      const d = new Date();
      const tgl = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      const key = `${tgl}:${perangkat()}`;
      const cur = live(coll("harian"))[key];
      put("harian", key, { halaman: (cur?.halaman || 0) + n });
    },
    pagesPerDay() {
      const out = {};
      for (const [k, v] of Object.entries(live(coll("harian")))) {
        const tgl = k.split(":")[0];
        out[tgl] = (out[tgl] || 0) + (v.halaman || 0);
      }
      return out;
    },
    goal() { return live(coll("pengaturan")).target || null; },
    setGoal(buku) { put("pengaturan", "target", buku ? { buku: Math.max(1, Math.min(500, Number(buku))), tahun: new Date().getFullYear() } : null); },
    finishedIn(year) {
      return Object.entries(this.all()).filter(([, v]) => v.status === "selesai" && new Date(v.t).getFullYear() === year)
        .map(([id, v]) => ({ id: Number(id), t: v.t })).sort((a, b) => b.t - a.t);
    },

    /* sorotan, catatan, dan penanda satu buku sebagai Markdown (untuk resensi / catatan kuliah) */
    exportMarkdown(book, hls, bms) {
      const hal = (x) => (x.halaman ? T("hal. {n}", { n: x.halaman }) : "");
      const items = [
        ...hls.map((h) => ({ urut: h.urut ?? 0, md: `> ${h.teks.replace(/\s+/g, " ").trim()}\n>\n> — ${[h.bab, hal(h)].filter(Boolean).join(", ")}${h.catatan ? `\n\n**${T("Catatan")}:** ${h.catatan.trim()}` : ""}` })),
        ...bms.map((m) => ({ urut: m.persen ?? 0, md: `- 🔖 ${T("Penanda")}: ${[m.label, hal(m)].filter(Boolean).join(", ")}` })),
      ].sort((a, b) => a.urut - b.urut);
      const tgl = new Date().toLocaleDateString(window.I18n?.lokal || "id-ID", { dateStyle: "long" });
      return `# ${book.judul}\n\n${book.pengarang ? `*${book.pengarang}*  \n` : ""}${T("Sorotan dan catatan dari Bookshelf · diekspor {tgl}", { tgl })}\n\n${items.map((x) => x.md).join("\n\n")}\n`;
    },
    download(nama, isi, type = "text/markdown") {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([isi], { type: `${type};charset=utf-8` }));
      a.download = nama;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    },

    settings(defaults) { return { ...defaults, ...read(KEY_SET, {}) }; },
    saveSettings(s) { write(KEY_SET, s); },

    direction(id, fallback) {
      try { return localStorage.getItem(`bookshelf-arah-${id}`) || fallback; } catch (e) { return fallback; }
    },
    saveDirection(id, dir) {
      try { localStorage.setItem(`bookshelf-arah-${id}`, dir); } catch (e) { /* abaikan */ }
    },
  };

  /* ================================================================ sinkronisasi */
  const Sinkron = {
    user: null,            // { username, nama } bila masuk
    status: "lokal",       // lokal | menyinkron | tersinkron | gagal
    terakhir: 0,
    _timer: null,
    _jalan: null,
    _antre: false,

    emit() { window.dispatchEvent(new CustomEvent("sinkron:status", { detail: { user: this.user, status: this.status, terakhir: this.terakhir } })); },

    async mulai() {
      try {
        const r = await fetch("/api/akun/saya", { credentials: "same-origin", cache: "no-store" });
        const me = await r.json();
        this.user = me.masuk ? { username: me.username, nama: me.nama, punya_kode: me.punya_kode, avatar: me.avatar, warna: me.warna, bahasa: me.bahasa } : null;
      } catch (e) { this.user = null; }            // offline / server mati: anggap tamu
      // bahasa tampilan ikut akun: pilihan dari perangkat lain dipakai di sini; akun yang belum punya pilihan
      // menyimpan bahasa yang dipilih pembaca di browser ini (bahasa bawaan yang tidak pernah dipilih tidak
      // disimpan, supaya tidak menimpa pilihan pembaca di perangkat lain)
      if (this.user && window.I18n) {
        if (this.user.bahasa) I18n.dariAkun(this.user.bahasa);
        else if (I18n.dipilih) this.ubahBahasa(I18n.kode).catch(() => {});
      }
      this.diketahui = true;
      this._akunSiap?.();
      if (!this.user) { this.status = "lokal"; this.emit(); return; }
      const st = read(KEY_SYNC, {});
      if (st.user !== this.user.username) {
        // akun ini baru masuk di browser ini: data baca yang tertinggal di browser (milik akun lain, atau sisa
        // dari sebelum ada akun) dibuang, tidak digabung. Akun baru mulai kosong; akun lama mengambil datanya dari server.
        this.lupakanLokal();
        write(KEY_SYNC, { user: this.user.username, sejak: 0, dorong: 0 });
      }
      this.emit();
      await this.sekarang();
    },

    /* kumpulkan perubahan beberapa detik dulu supaya tidak mengirim tiap balik halaman */
    nanti(ms = 2500) {
      if (!this.user) return;
      clearTimeout(this._timer);
      this._timer = setTimeout(() => this.sekarang(), ms);
    },

    async sekarang({ keepalive = false } = {}) {
      if (!this.user) return;
      if (this._jalan) { this._antre = true; return this._jalan; }
      this._jalan = this._sinkron(keepalive).finally(() => {
        this._jalan = null;
        if (this._antre) { this._antre = false; this.nanti(300); }
      });
      return this._jalan;
    },

    async _sinkron(keepalive) {
      const st = read(KEY_SYNC, {});
      const tanda = Date.now();
      const data = [];
      for (const jenis of Object.keys(KEYS)) {
        for (const [kunci, v] of Object.entries(coll(jenis))) {
          if (!v || !(v.t > (st.dorong || 0))) continue;
          const { t, _hapus, ...isi } = v;
          data.push({ jenis, kunci, isi: _hapus ? null : isi, t });
        }
      }
      this.status = "menyinkron"; this.emit();
      let res;
      try {
        const r = await fetch("/api/sinkron", {
          method: "POST", credentials: "same-origin", keepalive,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sejak: st.sejak || 0, data: data.slice(0, 5000) }),
        });
        // sesi habis: data di browser dibiarkan (ikut terkirim setelah masuk lagi dengan akun yang sama)
        if (r.status === 401) {
          this.user = null; this.status = "lokal"; this.emit();
          if (location.pathname.startsWith("/baca/")) this.keHalamanMasuk();
          return;
        }
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        res = await r.json();
      } catch (e) {
        this.status = "gagal"; this.emit();
        return;
      }
      // terapkan perubahan dari server (yang lebih baru menang)
      const ubah = new Set();
      for (const it of res.data) {
        if (!KEYS[it.jenis]) continue;
        const all = coll(it.jenis);
        const cur = all[it.kunci];
        if (cur && cur.t >= it.t) continue;
        all[it.kunci] = it.isi ? { ...it.isi, t: it.t } : { _hapus: true, t: it.t };
        write(KEYS[it.jenis], all);
        ubah.add(it.jenis);
      }
      write(KEY_SYNC, { user: this.user.username, sejak: res.sekarang, dorong: data.length > 5000 ? st.dorong || 0 : tanda });
      this.status = "tersinkron";
      this.terakhir = Date.now();
      this.emit();
      if (ubah.size) {
        window.dispatchEvent(new CustomEvent("sinkron:data", { detail: { jenis: [...ubah] } }));
        if (ubah.has("rak")) window.dispatchEvent(new CustomEvent("rak:berubah", { detail: {} }));
      }
      if (data.length > 5000) this.nanti(300);
    },

    /* sesi habis atau keluar: ke halaman masuk, lalu kembali ke halaman ini */
    keHalamanMasuk() {
      if (location.pathname === "/masuk") return;
      location.replace(`/masuk?lanjut=${encodeURIComponent(location.pathname + location.search)}`);
    },

    /* data baca di browser ini dihapus (setelah keluar), supaya orang lain di perangkat yang sama tidak melihatnya */
    lupakanLokal() {
      for (const k of Object.values(KEYS)) { try { localStorage.removeItem(k); } catch (e) { /* abaikan */ } }
      try { localStorage.removeItem(KEY_SYNC); } catch (e) { /* abaikan */ }
      window.dispatchEvent(new CustomEvent("rak:berubah", { detail: {} }));
      window.dispatchEvent(new CustomEvent("sinkron:data", { detail: { jenis: Object.keys(KEYS) } }));
    },

    async akun(path, body) {
      const r = await fetch(`/api/akun/${path}`, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}),
      });
      let j = {};
      try { j = await r.json(); } catch (e) { /* abaikan */ }
      const tp = window.I18n ? I18n.tPesan : (s) => s;
      if (!r.ok) throw new Error(typeof j.detail === "string" ? tp(j.detail) : T("Terjadi kesalahan. Coba lagi."));
      return j;
    },
    async daftar(username, sandi, nama) { await this.akun("daftar", { username, sandi, nama }); await this.mulai(); },
    async masuk(username, sandi) { await this.akun("masuk", { username, sandi }); await this.mulai(); },
    async keluar() {
      await this.sekarang();                       // kirim perubahan terakhir dulu
      try { await this.akun("keluar"); } catch (e) { /* tetap keluar di browser ini */ }
      this.user = null;
      this.lupakanLokal();
      if (location.pathname.startsWith("/baca/")) location.replace("/"); else location.reload();
    },
    async gantiSandi(lama, baru) { await this.akun("ganti-sandi", { lama, baru }); },
    async ubahProfil(data) {                      // { nama?, avatar?, warna? }
      const p = await this.akun("profil", data);
      this.user = { ...this.user, nama: p.nama, avatar: p.avatar, warna: p.warna, bahasa: p.bahasa };
      this.emit();
    },
    async ubahBahasa(bahasa) {
      const p = await this.akun("profil", { bahasa });
      if (this.user) this.user.bahasa = p.bahasa;
    },
    async hapusAkun(sandi) {
      await this.akun("hapus", { sandi });
      this.user = null;
      this.lupakanLokal();
      location.replace("/");
    },
  };
  window.Sinkron = Sinkron;

  /* janji yang selesai setelah sinkron pertama (atau paling lama 2 detik), dipakai pembaca
     supaya posisi baca dari perangkat lain sudah ada sebelum buku dibuka */
  window.Rak.siap = () => Sinkron.siap;
  /* selesai begitu status masuk/tamu diketahui (tanpa menunggu sinkron), dipakai beranda */
  Sinkron.akunSiap = new Promise((r) => { Sinkron._akunSiap = r; });
  Sinkron.siap = Promise.race([Sinkron.mulai(), new Promise((r) => setTimeout(r, 2000))]);

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") Sinkron.sekarang({ keepalive: true });
    else Sinkron.nanti(500);
  });
  setInterval(() => { if (document.visibilityState === "visible") Sinkron.sekarang(); }, 60_000);
  window.addEventListener("storage", (e) => {          // tab lain di browser yang sama mengubah data
    if (Object.values(KEYS).includes(e.key)) {
      window.dispatchEvent(new CustomEvent("sinkron:data", { detail: { jenis: Object.keys(KEYS) } }));
      if (e.key === KEYS.rak) window.dispatchEvent(new CustomEvent("rak:berubah", { detail: {} }));
    }
  });
})();
