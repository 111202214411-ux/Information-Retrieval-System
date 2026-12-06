/* Tombol & jendela akun di halaman utama (tahap 4). Logika akun/sinkron ada di store.js (window.Sinkron). */
(function () {
  const $ = (id) => document.getElementById(id);
  const btn = $("akunBtn"), label = $("akunLabel"), dot = $("akunDot"), dlg = $("akunDlg"), box = $("akunBox");
  if (!btn || !dlg) return;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let mode = "masuk";          // masuk | daftar (saat belum masuk)
  let panel = "";              // "" | sandi | hapus (saat sudah masuk)
  let pesan = "";
  let isian = {};
  let draf = null;             // pilihan profil yang belum disimpan { nama, avatar, warna }
  let kodeBaru = "";           // kode pemulihan yang baru dibuat (ditampilkan sekali)
  let gantiEmail = false;      // saat email menunggu verifikasi: tampilkan lagi formulir alamat email

  const X = `<button class="akun__tutup" type="button" data-tutup aria-label="${T("Tutup")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>`;

  function waktu(ms) {
    if (!ms) return "";
    const d = Math.round((Date.now() - ms) / 1000);
    if (d < 10) return T("baru saja");
    if (d < 60) return T("{n} detik lalu", { n: d });
    if (d < 3600) return T("{n} menit lalu", { n: Math.round(d / 60) });
    return new Date(ms).toLocaleString(I18n.lokal, { dateStyle: "medium", timeStyle: "short" });
  }

  const IKON = btn.querySelector(".akun__av")?.innerHTML || "";
  const av = (u, kelas) => window.Avatar ? Avatar.svg(u.avatar, u.warna, u.nama, kelas) : "";

  function paintButton() {
    const u = Sinkron.user;
    const tempat = btn.querySelector(".akun__av");
    if (tempat) tempat.innerHTML = u && window.Avatar ? av(u, "avatar avatar--kecil") : IKON;
    label.textContent = u ? u.nama : T("Masuk");
    btn.setAttribute("aria-label", u ? T("Akun {nama}", { nama: u.nama }) : T("Masuk atau daftar akun"));
    dot.hidden = !u;
    dot.dataset.status = Sinkron.status;
    dot.title = { menyinkron: T("Menyinkronkan…"), tersinkron: T("Tersinkron"), gagal: T("Gagal menyinkronkan") }[Sinkron.status] || "";
  }

  function render() {
    const u = Sinkron.user;
    if (!u) {
      const daftar = mode === "daftar";
      box.innerHTML = `${X}
        <h2 id="akunTitle" class="akun__judul">${daftar ? T("Buat akun") : T("Masuk")}</h2>
        <p class="akun__lead">${T("Simpan Rak Saya, posisi baca, sorotan, dan penanda halaman di akun Anda, supaya bisa dilanjutkan di perangkat lain.")}</p>
        <div class="akun__tabs" role="tablist">
          <button type="button" role="tab" data-mode="masuk" aria-selected="${!daftar}">${T("Masuk")}</button>
          <button type="button" role="tab" data-mode="daftar" aria-selected="${daftar}">${T("Daftar")}</button>
        </div>
        <form class="akun__form" id="akunForm" novalidate>
          <label class="akun__field"><span>${T("Nama pengguna")}</span>
            <input name="username" value="${esc(isian.username || "")}" autocomplete="username" autocapitalize="none" spellcheck="false" required minlength="3" maxlength="32"
                   pattern="[a-zA-Z0-9_.]{3,32}" ${daftar ? 'aria-describedby="akunUserHint"' : ""}></label>
          ${daftar ? `<small class="akun__hint" id="akunUserHint">${T("3–32 karakter: huruf, angka, titik, atau garis bawah.")}</small>` : ""}
          ${daftar ? `<label class="akun__field"><span>${T("Nama tampilan")} <i>${T("(boleh dikosongkan)")}</i></span><input name="nama" value="${esc(isian.nama || "")}" autocomplete="nickname" maxlength="60"></label>` : ""}
          <label class="akun__field"><span>${T("Kata sandi")}</span>
            <input name="sandi" type="password" autocomplete="${daftar ? "new-password" : "current-password"}" required minlength="${daftar ? 8 : 1}" maxlength="256"></label>
          ${daftar ? `<small class="akun__hint">${T("Minimal 8 karakter.")}</small>` : ""}
          <p class="akun__pesan" role="alert">${esc(pesan)}</p>
          <button class="btn btn--primary akun__kirim" type="submit">${daftar ? T("Buat akun") : T("Masuk")}</button>
          <p class="akun__catatan">${T("Isi Rak Saya dan sorotan yang sudah ada di browser ini akan digabung ke akun Anda.")}</p>
        </form>`;
      return;
    }
    const st = { menyinkron: T("Menyinkronkan…"), tersinkron: T("Tersinkron {waktu}", { waktu: waktu(Sinkron.terakhir) }),
                 gagal: T("Belum tersinkron. Periksa koneksi lalu coba lagi."), lokal: "" }[Sinkron.status] || "";
    box.innerHTML = `${X}
      <div class="akun__kepala">
        <span class="akun__avbesar" id="avPratinjau">${av(draf ? { ...u, ...draf } : u, "avatar")}</span>
        <div class="akun__kepala-teks">
          <h2 id="akunTitle" class="akun__judul">${esc(u.nama)}</h2>
          <p class="akun__lead">${T("Masuk sebagai <b>@{username}</b>", { username: esc(u.username) })}</p>
          <button class="btn btn--ghost btn--kecil" type="button" data-panel="profil" aria-expanded="${panel === "profil"}">${panel === "profil" ? T("Tutup") : T("Ubah profil")}</button>
        </div>
      </div>
      ${panel === "profil" ? formProfil(u) : ""}
      <div class="akun__sinkron" data-status="${esc(Sinkron.status)}">
        <i class="akun__dot" data-status="${esc(Sinkron.status)}"></i><span>${esc(st)}</span>
        <button class="btn btn--ghost btn--kecil" type="button" data-aksi="sinkron">${T("Sinkronkan sekarang")}</button>
      </div>
      <ul class="akun__menu">
        <li><button class="akun__link" type="button" data-panel="kode" aria-expanded="${panel === "kode"}">${T("Kode pemulihan")}${u.punya_kode ? "" : ` <span class="akun__perlu">${T("Belum ada")}</span>`}</button>
          ${panel === "kode" ? (kodeBaru ? `<div class="akun__form akun__form--sub kode">
              <p class="kode__info">${T("Simpan kode ini di tempat aman. Kalau lupa kata sandi, buka <b>Masuk → Lupa kata sandi?</b>, lalu masukkan nama pengguna dan kode ini. Kode lama sudah tidak berlaku.")}</p>
              <output class="kode__isi">${esc(kodeBaru)}</output>
              <div class="kode__aksi"><button type="button" class="btn" data-aksi="kode-salin">${T("Salin")}</button>
                <button type="button" class="btn" data-aksi="kode-unduh">${T("Unduh (.txt)")}</button></div></div>`
            : `<form class="akun__form akun__form--sub" id="kodeForm" novalidate>
              <p class="akun__catatan" style="margin:0">${u.punya_kode
                ? T("Anda sudah punya kode pemulihan. Buat kode baru kalau kode itu hilang; kode lama langsung tidak berlaku.")
                : T("Anda belum punya kode pemulihan. Buat sekarang dan simpan, supaya tetap bisa masuk kalau lupa kata sandi.")}</p>
              <p class="akun__pesan" role="alert">${esc(pesan)}</p>
              <button class="btn btn--primary" type="submit">${T("Buat kode pemulihan baru")}</button></form>`) : ""}</li>
        ${u.email_aktif ? `<li><button class="akun__link" type="button" data-panel="email" aria-expanded="${panel === "email"}">
            <span>${T("Email pemulihan")}</span><small class="akun__nilai">${u.email ? esc(u.email) : T("Belum dipasang")}</small></button>
          ${panel === "email" ? formEmail(u) : ""}</li>` : ""}
        <li><span class="akun__link akun__bahasa"><span>${T("Bahasa tampilan")}</span><span class="btn btn--ghost btn--kecil" data-bahasa="nama"></span></span></li>
        <li><a class="akun__link" href="/api/akun/ekspor" download>${T("Unduh salinan data saya (JSON)")}</a></li>
        <li><button class="akun__link" type="button" data-panel="sandi" aria-expanded="${panel === "sandi"}">${T("Ganti kata sandi")}</button>
          ${panel === "sandi" ? `<form class="akun__form akun__form--sub" id="sandiForm" novalidate>
            <label class="akun__field"><span>${T("Kata sandi lama")}</span><input name="lama" type="password" autocomplete="current-password" required></label>
            <label class="akun__field"><span>${T("Kata sandi baru")}</span><input name="baru" type="password" autocomplete="new-password" required minlength="8"></label>
            <p class="akun__pesan" role="alert">${esc(pesan)}</p>
            <button class="btn btn--primary" type="submit">${T("Simpan kata sandi")}</button>
            <p class="akun__catatan">${T("Perangkat lain yang memakai akun ini perlu masuk lagi.")}</p></form>` : ""}</li>
        <li><button class="akun__link akun__link--bahaya" type="button" data-panel="hapus" aria-expanded="${panel === "hapus"}">${T("Hapus akun")}</button>
          ${panel === "hapus" ? `<form class="akun__form akun__form--sub" id="hapusForm" novalidate>
            <p class="akun__catatan">${T("Akun dan semua datanya di server (Rak Saya, posisi baca, sorotan, penanda) dihapus permanen dan tidak bisa dikembalikan.")}</p>
            <label class="akun__field"><span>${T("Ketik kata sandi untuk konfirmasi")}</span><input name="sandi" type="password" autocomplete="current-password" required></label>
            <p class="akun__pesan" role="alert">${esc(pesan)}</p>
            <button class="btn akun__hapus" type="submit">${T("Hapus akun permanen")}</button></form>` : ""}</li>
      </ul>
      <button class="btn btn--ghost akun__keluar" type="button" data-aksi="keluar">${T("Keluar")}</button>
      <p class="akun__catatan">${T("Setelah keluar, data baca di browser ini dihapus. Datanya tetap aman di akun Anda.")}</p>
      <p class="akun__catatan">${T("Katalog OPDS (KOReader, Thorium, Moon+ Reader): {alamat}, masuk dengan nama pengguna dan kata sandi yang sama.", { alamat: `<code>${esc(location.origin)}/opds</code>` })}</p>`;
    I18n.pasangPemilih(box);
  }

  /* pilih karakter, warna latar, dan nama tampilan */
  function formProfil(u) {
    const d = draf || (draf = { nama: u.nama, avatar: u.avatar || "", warna: u.warna || "hijau" });
    const pilihan = [{ id: "", nama: T("Huruf awal nama") }, ...Avatar.karakter];
    const aktif = "semua";
    const opsi = (k) => `<label class="profil__opsi" title="${esc(T(k.nama))}">
          <input type="radio" name="avatar" value="${k.id}" ${d.avatar === k.id ? "checked" : ""}>
          ${Avatar.svg(k.id, d.warna, d.nama, "avatar")}<span class="sr-only">${esc(T(k.nama))}</span></label>`;
    return `<form class="akun__form akun__form--sub profil" id="profilForm" novalidate>
      <fieldset class="profil__set"><legend>${T("Karakter")}</legend>
        <div class="profil__tab" role="tablist" aria-label="${T("Kelompok karakter")}">${[{ id: "semua", nama: "Semua" }, ...Avatar.grup].map((g) => `<button type="button" role="tab" data-grup="${g.id}" aria-selected="${g.id === aktif}">${esc(T(g.nama))} <span>${g.id === "semua" ? Avatar.karakter.length : Avatar.karakter.filter((k) => k.grup === g.id).length}</span></button>`).join("")}</div>
        ${Avatar.grup.map((g, i) => `<p class="profil__grup" data-grup="${g.id}" ${aktif === "semua" ? "" : "hidden"}>${esc(T(g.nama))}</p>
          <div class="profil__karakter" role="tabpanel" data-grup="${g.id}" ${aktif === "semua" || g.id === aktif ? "" : "hidden"}>${(i === 0 ? [pilihan[0]] : []).concat(Avatar.karakter.filter((k) => k.grup === g.id)).map(opsi).join("")}</div>`).join("")}
        <p class="profil__nama" aria-live="polite">${T("Terpilih:")} <b>${esc(T(pilihan.find((k) => k.id === d.avatar)?.nama || ""))}</b></p>
      </fieldset>
      <fieldset class="profil__set"><legend>${T("Warna latar")}</legend>
        <div class="profil__warna">${Avatar.warna.map((w) => `<label class="profil__swatch" title="${esc(T(w.nama))}" style="--w:${w.hex}">
          <input type="radio" name="warna" value="${w.id}" ${d.warna === w.id ? "checked" : ""}><span class="sr-only">${esc(T(w.nama))}</span></label>`).join("")}</div>
      </fieldset>
      <label class="akun__field"><span>${T("Nama tampilan")}</span><input name="nama" value="${esc(d.nama)}" maxlength="60" required autocomplete="nickname"></label>
      <p class="akun__pesan" role="alert">${esc(pesan)}</p>
      <div class="profil__aksi"><button class="btn btn--primary" type="submit">${T("Simpan profil")}</button>
        <button class="btn btn--ghost" type="button" data-aksi="profil-batal">${T("Batal")}</button></div>
    </form>`;
  }

  /* email pemulihan: pasang/ganti (perlu kata sandi) -> kode 6 angka ke email itu -> verifikasi */
  function formEmail(u) {
    if (u.email_tunda && !gantiEmail) {
      return `<form class="akun__form akun__form--sub" id="verifForm" novalidate>
        <p class="akun__catatan" style="margin:0">${T("Kode 6 angka sudah dikirim ke <b>{email}</b>. Masukkan di sini (berlaku 15 menit). Periksa juga folder spam.", { email: esc(u.email_tunda) })}</p>
        <label class="akun__field"><span>${T("Kode dari email")}</span>
          <input name="kode" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required placeholder="123456"></label>
        <p class="akun__pesan" role="alert">${esc(pesan)}</p>
        <button class="btn btn--primary" type="submit">${T("Verifikasi email")}</button>
        <button class="linklike" type="button" data-aksi="email-ganti">${T("Kirim ulang atau ganti alamat")}</button></form>`;
    }
    return `<form class="akun__form akun__form--sub" id="emailForm" novalidate>
      <p class="akun__catatan" style="margin:0">${T("Email ini hanya dipakai untuk mengirim kode kalau Anda lupa kata sandi.")}</p>
      <label class="akun__field"><span>${T("Alamat email")}</span>
        <input name="email" type="email" value="${esc(isian.email ?? u.email_tunda ?? u.email ?? "")}" autocomplete="email" required maxlength="254"></label>
      <label class="akun__field"><span>${T("Kata sandi")}</span><input name="sandi" type="password" autocomplete="current-password" required></label>
      <p class="akun__pesan" role="alert">${esc(pesan)}</p>
      <button class="btn btn--primary" type="submit">${T("Kirim kode verifikasi")}</button>
      ${u.email ? `<button class="btn btn--ghost" type="button" data-aksi="email-hapus">${T("Hapus email")}</button>` : ""}</form>`;
  }

  function unduhKode(kode) {
    const u = Sinkron.user;
    const teks = `${T("Kode pemulihan Bookshelf untuk @{username}", { username: u.username })}\n\n${kode}\n\n`
      + `${T("Dibuat: {waktu}", { waktu: new Date().toLocaleString(I18n.lokal) })}\n`
      + `${T("Kalau lupa kata sandi: buka {alamat}/masuk, pilih Lupa kata sandi?, lalu masukkan nama pengguna dan kode ini.", { alamat: location.origin })}\n`;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([teks], { type: "text/plain;charset=utf-8" }));
    a.download = `bookshelf-kode-pemulihan-${u.username}.txt`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function perbarui(p) { if (p && p.masuk) Sinkron.user = { ...Sinkron.user, ...p }; }

  function open() { pesan = ""; panel = ""; kodeBaru = ""; gantiEmail = false; isian = {}; draf = null; render(); dlg.showModal(); setTimeout(() => box.querySelector("input")?.focus(), 30); }

  /* pesan validasi berbahasa Indonesia (bukan gelembung bawaan browser) */
  function cek(form) {
    for (const inp of form.querySelectorAll("input")) {
      const v = inp.value, label = inp.closest("label")?.querySelector("span")?.firstChild?.textContent.trim() || T("Isian");
      if (inp.required && !v.trim()) return [inp, T("{label} belum diisi.", { label })];
      if (inp.minLength > 1 && v.length < inp.minLength) return [inp, T("{label} minimal {n} karakter.", { label, n: inp.minLength })];
      if (inp.pattern && v && !new RegExp(`^(?:${inp.pattern})$`).test(v)) return [inp, T("Nama pengguna hanya boleh berisi huruf, angka, titik, atau garis bawah.")];
    }
    return null;
  }
  function valid(form) {
    const bad = cek(form);
    if (!bad) return true;
    const d = new FormData(form);
    isian = { username: d.get("username") || isian.username || "", nama: d.get("nama") || isian.nama || "", email: d.get("email") ?? isian.email };
    pesan = bad[1];
    const name = bad[0].name;
    render();
    box.querySelector(`input[name="${name}"]`)?.focus();
    return false;
  }

  async function kirim(form, fn) {
    const b = form.querySelector('button[type="submit"]');
    b.disabled = true;
    pesan = "";
    const d = new FormData(form);
    isian = { username: d.get("username") || "", nama: d.get("nama") || "", email: d.get("email") ?? isian.email };
    try { await fn(d); }
    catch (e) {
      pesan = e.message; render();
      box.querySelector('input[type="password"]')?.focus();
      return false;
    }
    finally { b.disabled = false; }
    return true;
  }

  // tamu: ke halaman masuk/daftar, lalu kembali ke halaman ini
  btn.addEventListener("click", () => {
    if (!Sinkron.user) {
      location.href = `/masuk?lanjut=${encodeURIComponent(location.pathname + location.search)}`;
      return;
    }
    open();
  });
  dlg.addEventListener("click", async (e) => {
    if (e.target === dlg || e.target.closest("[data-tutup]")) { dlg.close(); return; }
    const m = e.target.closest("[data-mode]");
    if (m) { mode = m.dataset.mode; pesan = ""; render(); box.querySelector("input")?.focus(); return; }
    const p = e.target.closest("[data-panel]");
    if (p) { panel = panel === p.dataset.panel && !p.classList.contains("linklike") ? "" : p.dataset.panel; pesan = ""; kodeBaru = ""; gantiEmail = false; isian = {}; draf = null; render(); box.querySelector(".akun__form--sub input")?.focus(); return; }
    const a = e.target.closest("[data-aksi]");
    const tab = e.target.closest(".profil__tab [data-grup]");
    if (tab) {                       // ganti kelompok tanpa menggambar ulang formulir (pilihan tetap)
      const f = tab.closest("form");
      f.querySelectorAll(".profil__tab [data-grup]").forEach((b) => b.setAttribute("aria-selected", String(b === tab)));
      const semua = tab.dataset.grup === "semua";
      f.querySelectorAll(".profil__karakter").forEach((el) => { el.hidden = !semua && el.dataset.grup !== tab.dataset.grup; });
      f.querySelectorAll(".profil__grup").forEach((el) => { el.hidden = !semua; });
      return;
    }
    if (a?.dataset.aksi === "profil-batal") { panel = ""; draf = null; pesan = ""; render(); return; }
    if (a?.dataset.aksi === "sinkron") { await Sinkron.sekarang(); render(); }
    if (a?.dataset.aksi === "kode-salin") { try { await navigator.clipboard.writeText(kodeBaru); a.textContent = T("Tersalin ✓"); } catch (err) { /* abaikan */ } }
    if (a?.dataset.aksi === "kode-unduh") unduhKode(kodeBaru);
    if (a?.dataset.aksi === "email-ganti") { gantiEmail = true; pesan = ""; render(); box.querySelector("#emailForm input")?.focus(); }
    if (a?.dataset.aksi === "email-hapus") {
      const f = a.closest("form");
      if (!f.sandi.value) { pesan = T("Ketik kata sandi untuk menghapus email."); render(); box.querySelector('#emailForm input[name="sandi"]')?.focus(); return; }
      if (await kirim(f, async (d) => perbarui(await Sinkron.akun("email/hapus", { sandi: d.get("sandi") })))) { isian = {}; panel = ""; render(); }
    }
    if (a?.dataset.aksi === "keluar") { a.disabled = true; await Sinkron.keluar(); dlg.close(); }
  });
  dlg.addEventListener("change", (e) => {
    const f = e.target.form;
    if (f?.id !== "profilForm" || !draf) return;
    draf = { nama: f.nama.value, avatar: f.avatar.value, warna: f.warna.value };
    const u = Sinkron.user;
    $("avPratinjau").innerHTML = av({ ...u, ...draf, nama: draf.nama || u.nama }, "avatar");
    if (e.target.name === "warna") {        // gambar pilihan karakter ikut berganti warna
      f.querySelectorAll(".profil__opsi").forEach((l) => {
        const i = l.querySelector("input");
        l.querySelector("svg").outerHTML = Avatar.svg(i.value, draf.warna, draf.nama || u.nama, "avatar");
      });
    }
    const k = [{ id: "", nama: "Huruf awal nama" }, ...Avatar.karakter].find((x) => x.id === draf.avatar);
    f.querySelector(".profil__nama b").textContent = k ? T(k.nama) : "";
  });
  dlg.addEventListener("input", (e) => {
    if (e.target.form?.id === "profilForm" && e.target.name === "nama" && draf) {
      draf.nama = e.target.value;
      if (!draf.avatar) $("avPratinjau").innerHTML = av({ ...Sinkron.user, ...draf, nama: draf.nama || Sinkron.user.nama }, "avatar");
    }
  });
  dlg.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    if (f.id === "akunForm") {
      if (!valid(f)) return;
      const ok = await kirim(f, (d) => mode === "daftar"
        ? Sinkron.daftar(d.get("username"), d.get("sandi"), d.get("nama") || "")
        : Sinkron.masuk(d.get("username"), d.get("sandi")));
      if (ok) { panel = ""; isian = {}; render(); }
    } else if (f.id === "profilForm") {
      if (!valid(f)) return;
      if (await kirim(f, (d) => Sinkron.ubahProfil({ nama: d.get("nama"), avatar: d.get("avatar") || "", warna: d.get("warna") }))) {
        panel = ""; draf = null; pesan = ""; render();
        box.querySelector('[data-panel="profil"]')?.focus();
      }
    } else if (f.id === "sandiForm") {
      if (!valid(f)) return;
      if (await kirim(f, (d) => Sinkron.gantiSandi(d.get("lama"), d.get("baru")))) { panel = ""; pesan = ""; render(); }
    } else if (f.id === "kodeForm") {
      await kirim(f, async () => {
        const r = await Sinkron.akun("kode-pemulihan", {});
        kodeBaru = r.kode_pemulihan;
        perbarui({ masuk: true, punya_kode: true });
      });
      if (kodeBaru) render();
    } else if (f.id === "emailForm") {
      if (!valid(f)) return;
      const d0 = new FormData(f);
      isian = { email: d0.get("email") };
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(d0.get("email")).trim())) {
        pesan = T("Alamat email tidak valid."); render(); box.querySelector('#emailForm input[name="email"]')?.focus(); return;
      }
      if (await kirim(f, async (d) => perbarui(await Sinkron.akun("email", { email: String(d.get("email")).trim(), sandi: d.get("sandi") })))) {
        gantiEmail = false; pesan = ""; isian = {}; render(); box.querySelector('#verifForm input')?.focus();
      }
    } else if (f.id === "verifForm") {
      if (!valid(f)) return;
      if (await kirim(f, async (d) => perbarui(await Sinkron.akun("email/verifikasi", { kode: d.get("kode") })))) {
        panel = ""; pesan = ""; render(); box.querySelector('[data-panel="email"]')?.focus();
      }
    } else if (f.id === "hapusForm") {
      if (!valid(f)) return;
      if (await kirim(f, (d) => Sinkron.hapusAkun(d.get("sandi")))) { dlg.close(); }
    }
  });

  window.addEventListener("sinkron:status", () => {
    paintButton();
    if (dlg.open && !box.querySelector("input:focus")) render();
  });
  paintButton();
})();
