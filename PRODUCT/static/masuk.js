/* Halaman masuk / daftar / lupa kata sandi. Setelah berhasil, kembali ke ?lanjut= (alamat di situs ini).
   Saat daftar, pembaca mendapat kode pemulihan untuk disimpan (ditunjukkan sekali). Lupa kata sandi:
   nama pengguna + kode itu, atau (kalau server bisa mengirim email dan akunnya memasang email) kode 6 angka
   yang dikirim ke email. Setelah kata sandi baru dibuat, kode pemulihan baru ditunjukkan. */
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
  let emailAktif = false;   // server bisa mengirim email (GET /api/akun/lupa)

  const TEKS = {
    masuk: { judul: T("Masuk"), lead: LEAD.masuk[tujuanKe], tombol: T("Masuk"), sandi: T("Kata sandi") },
    daftar: { judul: T("Buat akun"), lead: LEAD.daftar[tujuanKe], tombol: T("Buat akun"), sandi: T("Kata sandi") },
    pulihkan: { judul: T("Lupa kata sandi"), lead: T("Buat kata sandi baru dengan kode pemulihan yang Anda simpan saat daftar."), tombol: T("Simpan kata sandi baru"), sandi: T("Kata sandi baru") },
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
    $("caraPulih").hidden = m !== "pulihkan" || !emailAktif;
    $("judulMasuk").textContent = t.judul;
    $("lead").textContent = t.lead;
    $("labelSandi").textContent = t.sandi;
    kirim.textContent = t.tombol;
    form.sandi.autocomplete = m === "masuk" ? "current-password" : "new-password";
    pesan.textContent = "";
    aturCara();
  };
  // lupa kata sandi: kode pemulihan (selalu ada) atau kode lewat email (kalau server sudah diatur)
  const cara = () => (emailAktif && document.querySelector('input[name="cara"]:checked')?.value) || "kode";
  function aturCara() {
    const lewatEmail = mode === "pulihkan" && cara() === "email";
    document.querySelectorAll("[data-pulih-email]").forEach((el) => { el.hidden = !lewatEmail; });
    $("labelKode").textContent = lewatEmail ? T("Kode dari email (6 angka)") : T("Kode pemulihan");
    form.kode.placeholder = lewatEmail ? "123456" : "XXXX-XXXX-XXXX-XXXX";
    form.kode.inputMode = lewatEmail ? "numeric" : "text";
    if (mode === "pulihkan") $("lead").textContent = lewatEmail
      ? T("Kami kirim kode 6 angka ke email pemulihan akun Anda. Masukkan kode itu dan kata sandi baru.")
      : TEKS.pulihkan.lead;
  }
  document.querySelectorAll('input[name="cara"]').forEach((r) => r.addEventListener("change", () => { aturCara(); pesan.textContent = ""; }));
  fetch("/api/akun/lupa", { credentials: "same-origin" }).then((r) => r.ok ? r.json() : {}).then((j) => {
    emailAktif = !!j.email_aktif;
    $("caraPulih").hidden = mode !== "pulihkan" || !emailAktif;
    aturCara();
  }).catch(() => {});
  $("kirimEmail").addEventListener("click", async (e) => {
    const b = e.currentTarget, username = form.username.value.trim();
    if (!username) { pesan.textContent = T("Nama pengguna belum diisi."); form.username.focus(); return; }
    b.disabled = true; pesan.textContent = ""; $("infoEmail").textContent = "";
    try {
      const r = await fetch("/api/akun/lupa/kirim", { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username }) });
      let j = {};
      try { j = await r.json(); } catch (_) { /* abaikan */ }
      if (!r.ok) throw new Error(typeof j.detail === "string" ? I18n.tPesan(j.detail) : T("Terjadi kesalahan. Coba lagi."));
      $("infoEmail").textContent = T("Kalau akun ini sudah memasang email pemulihan, kodenya sudah dikirim. Periksa kotak masuk dan folder spam; kode berlaku 15 menit.");
      b.textContent = T("Kirim ulang kode");
      form.kode.focus();
    } catch (err) {
      pesan.textContent = err.message === "Failed to fetch" ? T("Tidak bisa terhubung ke server.") : err.message;
    } finally { setTimeout(() => { b.disabled = false; }, 3000); }
  });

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
    if (mode === "pulihkan" && cara() === "kode" && form.kode.value.replace(/[^A-Za-z0-9]/g, "").length < 16) return ["kode", T("Kode pemulihan terdiri dari 16 huruf/angka, misalnya ABCD-EFGH-JKLM-NPQR.")];
    if (mode === "pulihkan" && cara() === "email" && form.kode.value.replace(/\D/g, "").length !== 6) return ["kode", T("Kode dari email terdiri dari 6 angka.")];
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
      if (j.kode_pemulihan) tunjukkanKode(j.kode_pemulihan, j.username || username, mode);
      else selesai();
    } catch (err) {
      pesan.textContent = err.message === "Failed to fetch" ? T("Tidak bisa terhubung ke server.") : err.message;
      (mode === "pulihkan" ? form.kode : form.sandi).focus();
      kirim.disabled = false;
    }
  });
  /* kode pemulihan: ditunjukkan sekali setelah daftar atau setelah membuat kata sandi baru */
  function tunjukkanKode(kode, username, asal) {
    form.hidden = true;
    $("tabs").hidden = true;
    $("caraPulih").hidden = true;
    document.querySelectorAll("[data-pulih], [data-pulih-email], [data-masuk], [data-daftar]").forEach((el) => { el.hidden = true; });
    kartu.style.minHeight = "";
    $("judulMasuk").textContent = asal === "daftar" ? T("Simpan kode pemulihan Anda") : T("Kata sandi baru tersimpan");
    $("lead").textContent = asal === "daftar"
      ? T("Akun Anda sudah dibuat. Kalau suatu saat lupa kata sandi, kode ini satu-satunya cara membuat kata sandi baru (kecuali Anda memasang email pemulihan nanti). Kode ini hanya ditampilkan sekali.")
      : T("Kode pemulihan lama sudah tidak berlaku. Ini kode pemulihan baru Anda; simpan untuk berjaga-jaga.");
    $("simpanLead").textContent = T("Kode pemulihan untuk @{username}:", { username });
    $("kodeIsi").textContent = kode;
    $("simpanKode").hidden = false;
    $("salinKode").onclick = async (e) => {
      try { await navigator.clipboard.writeText(kode); e.currentTarget.textContent = T("Tersalin ✓"); } catch (_) { /* abaikan */ }
    };
    $("unduhKode").onclick = () => {
      const teks = `${T("Kode pemulihan Bookshelf untuk @{username}", { username })}\n\n${kode}\n\n`
        + `${T("Dibuat: {waktu}", { waktu: new Date().toLocaleString(I18n.lokal) })}\n`
        + `${T("Kalau lupa kata sandi: buka {alamat}/masuk, pilih Lupa kata sandi?, lalu masukkan nama pengguna dan kode ini.", { alamat: location.origin })}\n`;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([teks], { type: "text/plain;charset=utf-8" }));
      a.download = `bookshelf-kode-pemulihan-${username}.txt`;
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    $("sudahSimpan").onchange = (e) => { $("lanjutKode").disabled = !e.target.checked; };
    $("lanjutKode").onclick = selesai;
    $("salinKode").focus();
  }

  form.username.focus();
})();
