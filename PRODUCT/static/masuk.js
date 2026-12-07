/* Halaman masuk / daftar / lupa kata sandi / atur ulang kata sandi. Setelah berhasil, kembali ke ?lanjut=
   (alamat di situs ini). Seperti situs pada umumnya: email diisi saat daftar, "Lupa kata sandi?" mengirim
   tautan ke email itu, dan tautannya (/masuk?reset=<token>) membuka mode "reset" untuk membuat kata sandi baru.
   Masuk bisa dengan nama pengguna atau email. */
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

  // token tautan reset dibaca sekali lalu dihapus dari alamat (tidak tersimpan di riwayat atau terlihat di layar)
  const token = params.get("reset") || "";
  if (token) history.replaceState(null, "", "/masuk");

  let mode = "masuk";
  let emailAktif = true;          // server bisa mengirim email? (GET /api/akun/lupa)
  let akunReset = "";             // nama pengguna pemilik tautan reset

  const TEKS = {
    masuk: { judul: T("Masuk"), lead: LEAD.masuk[tujuanKe], tombol: T("Masuk"), sandi: T("Kata sandi") },
    daftar: { judul: T("Buat akun"), lead: LEAD.daftar[tujuanKe], tombol: T("Buat akun"), sandi: T("Kata sandi") },
    lupa: { judul: T("Lupa kata sandi"), lead: T("Masukkan email akun Anda. Kami akan mengirim tautan untuk membuat kata sandi baru."),
            tombol: T("Kirim tautan reset"), sandi: T("Kata sandi") },
    reset: { judul: T("Buat kata sandi baru"), lead: T("Memeriksa tautan…"), tombol: T("Simpan kata sandi baru"), sandi: T("Kata sandi baru") },
  };

  let setMode = function (m) {
    mode = m;
    const t = TEKS[m];
    form.hidden = false;
    $("terkirim").hidden = true;
    $("mintaBaru").hidden = true;
    document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.mode === m)));
    $("tabs").hidden = m === "lupa" || m === "reset";
    document.querySelectorAll("[data-di]").forEach((el) => { el.hidden = !el.dataset.di.split(" ").includes(m); });
    $("labelUser").textContent = m === "daftar" ? T("Nama pengguna") : T("Nama pengguna atau email");
    form.username.maxLength = m === "daftar" ? 32 : 254;
    $("judulMasuk").textContent = t.judul;
    $("lead").textContent = t.lead;
    $("labelSandi").textContent = t.sandi;
    kirim.textContent = t.tombol;
    kirim.hidden = false;
    form.sandi.autocomplete = m === "masuk" ? "current-password" : "new-password";
    pesan.textContent = "";
    if (m === "lupa" && !emailAktif) {
      // tanpa pengaturan email, tautan tidak bisa dikirim: arahkan ke pengelola
      $("lead").textContent = T("Maaf, Bookshelf belum bisa mengirim email saat ini, jadi tautan untuk membuat kata sandi baru belum bisa dikirim.");
      form.email.closest("label").hidden = true;
      kirim.hidden = true;
    }
    if (m === "reset" && akunReset) $("lead").textContent = T("Buat kata sandi baru untuk @{username}.", { username: akunReset });
  };

  fetch("/api/akun/lupa", { credentials: "same-origin" }).then((r) => r.ok ? r.json() : {}).then((j) => {
    emailAktif = !!j.email_aktif;
    if (mode === "lupa" && !emailAktif) setMode("lupa");
  }).catch(() => {});

  document.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => { setMode(b.dataset.mode); form.username.focus(); }));
  $("lupa").addEventListener("click", () => {
    const isian = form.username.value.trim();
    setMode("lupa");
    if (isian.includes("@") && !form.email.value) form.email.value = isian;
    if (!form.email.closest("label").hidden) form.email.focus();
  });
  document.querySelectorAll("[data-ke]").forEach((b) => b.addEventListener("click", () => { setMode(b.dataset.ke); form.username.focus(); }));
  $("mintaBaru").addEventListener("click", () => { setMode("lupa"); form.email.focus(); });
  $("kirimUlang").addEventListener("click", async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    try { await mintaTautan(); b.textContent = T("Terkirim lagi ✓"); } catch (err) { $("terkirimInfo").textContent = err.message; }
    setTimeout(() => { b.disabled = false; b.textContent = T("Kirim ulang tautan"); }, 4000);
  });

  // laman Daftar dibuat setinggi laman Masuk: ukur tinggi kartu dalam mode Masuk, lalu kunci untuk mode Daftar
  const kartu = document.querySelector(".gerbang__kartu");
  let tinggiMasuk = 0;
  function ukurMasuk() {
    if (mode === "reset" || !$("terkirim").hidden) return;
    const asal = mode, nilai = { u: form.username.value, n: form.nama.value, e: form.email.value, p: pesan.textContent };
    kartu.style.minHeight = "";
    setMode("masuk");
    tinggiMasuk = kartu.offsetHeight;
    setMode(asal);
    form.username.value = nilai.u; form.nama.value = nilai.n; form.email.value = nilai.e; pesan.textContent = nilai.p;
  }
  const _setMode = setMode;
  setMode = function (m) {
    _setMode(m);
    kartu.style.minHeight = m === "daftar" && tinggiMasuk ? `${tinggiMasuk}px` : "";
  };
  _setMode(token ? "reset" : params.get("daftar") !== null ? "daftar" : params.get("lupa") !== null ? "lupa" : "masuk");
  if (mode !== "reset") ukurMasuk();
  let tunda;
  addEventListener("resize", () => { clearTimeout(tunda); tunda = setTimeout(ukurMasuk, 150); });
  if (document.fonts) document.fonts.ready.then(ukurMasuk);

  async function api(jalur, body) {
    let r;
    try {
      r = await fetch(jalur, { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch (_) { throw new Error(T("Bookshelf belum bisa dihubungi. Periksa koneksi internet Anda, lalu coba lagi.")); }
    let j = {};
    try { j = await r.json(); } catch (_) { /* abaikan */ }
    if (!r.ok) {
      const e = new Error(typeof j.detail === "string" ? I18n.tPesan(j.detail) : T("Maaf, ada yang tidak beres. Silakan coba lagi."));
      e.status = r.status;
      throw e;
    }
    return j;
  }

  // tautan reset: periksa dulu masih berlaku atau tidak
  function tautanMati(teks) {
    $("lead").textContent = T("Tautan ini sudah tidak bisa dipakai");
    pesan.textContent = teks;
    form.sandi.closest("label").hidden = true;
    kirim.hidden = true;
    $("mintaBaru").hidden = false;
  }
  if (mode === "reset") {
    form.sandi.closest("label").hidden = true;
    kirim.hidden = true;
    api("/api/akun/reset/cek", { token }).then((j) => {
      akunReset = j.username;
      setMode("reset");
      form.sandi.focus();
    }).catch((err) => tautanMati(err.message));
  }

  $("lihat").addEventListener("click", (e) => {
    const on = form.sandi.type === "password";
    form.sandi.type = on ? "text" : "password";
    e.currentTarget.setAttribute("aria-pressed", String(on));
    e.currentTarget.textContent = on ? T("Sembunyikan") : T("Lihat");
  });

  const EMAIL_RE = /^[^@\s<>"']{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;
  function cek() {
    const u = form.username.value.trim(), s = form.sandi.value, em = form.email.value.trim();
    if (mode === "masuk" && !u) return ["username", T("Silakan isi nama pengguna atau email Anda.")];
    if (mode === "daftar" && !u) return ["username", T("Silakan isi nama pengguna Anda.")];
    if (mode === "daftar" && !/^[a-zA-Z0-9_.]{3,32}$/.test(u)) return ["username", T("Nama pengguna 3–32 karakter: huruf, angka, titik, atau garis bawah.")];
    if ((mode === "daftar" || mode === "lupa") && !em) return ["email", T("Silakan isi email Anda.")];
    if ((mode === "daftar" || mode === "lupa") && !EMAIL_RE.test(em)) return ["email", T("Alamat email sepertinya belum benar. Coba periksa lagi.")];
    if (mode === "lupa") return null;
    if (!s) return ["sandi", mode === "reset" ? T("Silakan isi kata sandi baru Anda.") : T("Silakan isi kata sandi Anda.")];
    if (mode !== "masuk" && s.length < 8) return ["sandi", T("Kata sandi perlu minimal {n} karakter.", { n: 8 })];
    return null;
  }

  function tujuan() {
    const l = lanjut || "/";
    return aman(l) ? l : "/";
  }
  function selesai() { location.replace(tujuan()); }

  async function mintaTautan() {
    const email = form.email.value.trim();
    await api("/api/akun/lupa/kirim", { email, bahasa: I18n.kode });
    return email;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = cek();
    if (bad) { pesan.textContent = bad[1]; form[bad[0]].focus(); return; }
    kirim.disabled = true;
    pesan.textContent = "";
    try {
      if (mode === "lupa") {
        const email = await mintaTautan();
        form.hidden = true;
        $("terkirim").hidden = false;
        $("judulMasuk").textContent = T("Periksa email Anda");
        $("lead").textContent = "";
        $("terkirimInfo").textContent = T("Kalau {email} terdaftar di Bookshelf, kami sudah mengirim tautan untuk membuat kata sandi baru. Periksa kotak masuk dan folder spam; tautannya berlaku 60 menit.", { email });
        $("kirimUlang").focus();
      } else if (mode === "reset") {
        await api("/api/akun/reset", { token, baru: form.sandi.value });
        selesai();
      } else {
        const body = { username: form.username.value.trim(), sandi: form.sandi.value };
        if (mode === "daftar") Object.assign(body, { email: form.email.value.trim(), nama: form.nama.value.trim() });
        await api(`/api/akun/${mode}`, body);
        selesai();
      }
    } catch (err) {
      if (mode === "reset" && err.status === 410) tautanMati(err.message);
      else {
        pesan.textContent = err.message;
        (mode === "lupa" ? form.email : /email/i.test(err.message) && mode === "daftar" ? form.email : form.sandi).focus();
      }
    } finally {
      kirim.disabled = false;
    }
  });

  if (mode !== "reset") (mode === "lupa" ? form.email : form.username).focus();
})();
