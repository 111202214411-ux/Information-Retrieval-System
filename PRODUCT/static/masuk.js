/* Halaman masuk / daftar / lupa kata sandi. Setelah berhasil, kembali ke ?lanjut= (alamat di situs ini).
   Kode pemulihan tidak dibuat saat daftar: pemiliknya memintanya ("Dapatkan kode pemulihan" di jendela akun,
   dari perangkat yang masih masuk) ketika lupa kata sandi, lalu memakainya di sini. */
(function () {
  const $ = (id) => document.getElementById(id);
  const form = $("form"), pesan = $("pesan"), kirim = $("kirim");
  const params = new URLSearchParams(location.search);
  const lanjut = params.get("lanjut") || "";
  // kalimat ajakan sesuai tujuan (kalimat utuh supaya mudah diterjemahkan)
  const tujuanKe = lanjut.startsWith("/baca/") ? "baca" : /[?&]rak=/.test(lanjut) ? "rak" : /[?&]buku=/.test(lanjut) ? "simpan" : "umum";
  const LEAD = {
    masuk: { baca: T("Masuk untuk membaca buku ini."), rak: T("Masuk untuk membuka Rak Saya."), simpan: T("Masuk untuk menyimpan buku ke Rak Saya."),
             umum: T("Masuk untuk membaca, menyimpan ke Rak Saya, dan melanjutkan bacaan Anda.") },
    daftar: { baca: T("Buat akun gratis untuk membaca buku ini."), rak: T("Buat akun gratis untuk membuka Rak Saya."), simpan: T("Buat akun gratis untuk menyimpan buku ke Rak Saya."),
              umum: T("Buat akun gratis untuk membaca, menyimpan ke Rak Saya, dan melanjutkan bacaan Anda.") },
  };
  // tombol kembali: ke halaman katalog yang tadi dibuka (bukan ke halaman pembaca yang butuh akun)
  // alamat tujuan hanya di situs ini. Browser membuang tab/baris baru dari alamat ("/\t/situs-lain" -> "//situs-lain"),
  // jadi karakter kendali dan garis miring terbalik ditolak.
  const aman = (l) => l.startsWith("/") && !l.startsWith("//") && !/[\u0000-\u001f\u007f\\]/.test(l);
  if (lanjut && !lanjut.startsWith("/baca/") && aman(lanjut)) $("kembali").href = lanjut;
  let mode = "masuk";

  const TEKS = {
    masuk: { judul: T("Masuk"), lead: LEAD.masuk[tujuanKe], tombol: T("Masuk"), sandi: T("Kata sandi") },
    daftar: { judul: T("Buat akun"), lead: LEAD.daftar[tujuanKe], tombol: T("Buat akun"), sandi: T("Kata sandi") },
    pulihkan: { judul: T("Lupa kata sandi"), lead: T("Buat kata sandi baru dengan kode pemulihan."), tombol: T("Simpan kata sandi baru"), sandi: T("Kata sandi baru") },
  };

  let setMode = function (m) {
    mode = m;
    const t = TEKS[m];
    document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.mode === m)));
    $("tabs").hidden = m === "pulihkan";
    document.querySelectorAll("[data-daftar]").forEach((el) => { el.hidden = m !== "daftar"; });
    document.querySelectorAll("[data-pulih]").forEach((el) => { el.hidden = m !== "pulihkan"; });
    document.querySelectorAll("[data-masuk]").forEach((el) => { el.hidden = m !== "masuk"; });
    document.querySelectorAll("[data-baru]").forEach((el) => { el.hidden = m === "masuk"; });
    $("judulMasuk").textContent = t.judul;
    $("lead").textContent = t.lead;
    $("labelSandi").textContent = t.sandi;
    kirim.textContent = t.tombol;
    form.sandi.autocomplete = m === "masuk" ? "current-password" : "new-password";
    pesan.textContent = "";
  };
  document.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => { setMode(b.dataset.mode); form.username.focus(); }));
  $("lupa").addEventListener("click", () => { setMode("pulihkan"); (form.username.value ? form.kode : form.username).focus(); });
  $("batalPulih").addEventListener("click", () => { setMode("masuk"); form.username.focus(); });
  // laman Daftar dibuat setinggi laman Masuk: ukur tinggi kartu dalam mode Masuk, lalu kunci untuk mode Daftar
  const kartu = document.querySelector(".gerbang__kartu");
  let tinggiMasuk = 0;
  function ukurMasuk() {
    if (form.hidden) return;
    const asal = mode, nilai = { u: form.username.value, n: form.nama.value, p: pesan.textContent };
    kartu.style.minHeight = "";
    setMode("masuk");
    tinggiMasuk = kartu.offsetHeight;
    setMode(asal);
    form.username.value = nilai.u; form.nama.value = nilai.n; pesan.textContent = nilai.p;
  }
  const _setMode = setMode;
  setMode = function (m) {
    _setMode(m);
    kartu.style.minHeight = m === "daftar" && tinggiMasuk ? `${tinggiMasuk}px` : "";
  };
  _setMode(params.get("daftar") !== null ? "daftar" : params.get("lupa") !== null ? "pulihkan" : "masuk");
  ukurMasuk();
  let tunda;
  addEventListener("resize", () => { clearTimeout(tunda); tunda = setTimeout(ukurMasuk, 150); });
  if (document.fonts) document.fonts.ready.then(ukurMasuk);

  $("lihat").addEventListener("click", (e) => {
    const on = form.sandi.type === "password";
    form.sandi.type = on ? "text" : "password";
    e.currentTarget.setAttribute("aria-pressed", String(on));
    e.currentTarget.textContent = on ? T("Sembunyikan") : T("Lihat");
  });

  function cek() {
    const u = form.username.value.trim(), s = form.sandi.value;
    if (!u) return ["username", T("Nama pengguna belum diisi.")];
    if (mode === "daftar" && !/^[a-zA-Z0-9_.]{3,32}$/.test(u)) return ["username", T("Nama pengguna 3–32 karakter: huruf, angka, titik, atau garis bawah.")];
    if (mode === "pulihkan" && form.kode.value.replace(/[^A-Za-z0-9]/g, "").length < 16) return ["kode", T("Kode pemulihan terdiri dari 16 huruf/angka, misalnya ABCD-EFGH-JKLM-NPQR.")];
    if (!s) return ["sandi", mode === "pulihkan" ? T("Kata sandi baru belum diisi.") : T("Kata sandi belum diisi.")];
    if (mode !== "masuk" && s.length < 8) return ["sandi", T("Kata sandi minimal {n} karakter.", { n: 8 })];
    return null;
  }

  function tujuan() {
    const l = lanjut || "/";
    return aman(l) ? l : "/";
  }
  function selesai() { location.replace(tujuan()); }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = cek();
    if (bad) { pesan.textContent = bad[1]; form[bad[0]].focus(); return; }
    kirim.disabled = true;
    pesan.textContent = "";
    try {
      const username = form.username.value.trim();
      const body = mode === "pulihkan"
        ? { username, kode: form.kode.value, baru: form.sandi.value }
        : { username, sandi: form.sandi.value, ...(mode === "daftar" ? { nama: form.nama.value.trim() } : {}) };
      const r = await fetch(`/api/akun/${mode}`, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      let j = {};
      try { j = await r.json(); } catch (_) { /* abaikan */ }
      if (!r.ok) throw new Error(typeof j.detail === "string" ? I18n.tPesan(j.detail) : T("Terjadi kesalahan. Coba lagi."));
      selesai();
    } catch (err) {
      pesan.textContent = err.message === "Failed to fetch" ? T("Tidak bisa terhubung ke server.") : err.message;
      (mode === "pulihkan" ? form.kode : form.sandi).focus();
      kirim.disabled = false;
    }
  });
  form.username.focus();
})();
