/* Halaman admin Bookshelf: tambah buku, pasang berkas/sampul, hapus buku tambahan.
   Token disimpan di sessionStorage (hilang saat tab ditutup). */
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let token = "";
let meta = null;
let books = [];
try { token = sessionStorage.getItem("bookshelf-admin") || ""; } catch (e) { /* abaikan */ }

const HAK = { domain_publik: T("Domain publik"), izin: T("Izin"), katalog: T("Katalog") };

function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.hidden = true; }, 4000);
}

async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { ...(opts.headers || {}), "X-Admin-Token": token } });
  if (res.status === 401) { logout(); throw new Error(T("Token tidak cocok atau sudah tidak berlaku. Silakan periksa lagi.")); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${x.loc?.slice(-1)[0]}: ${x.msg}`).join("; ") : d ? I18n.tPesan(d) : T("Belum berhasil ({kode})", { kode: res.status }));
  }
  return data;
}

function checks(id, name, values) {
  $(id).innerHTML = values.map((v) => `<label><input type="checkbox" name="${name}" value="${esc(v)}">${esc(T(v))}</label>`).join("");
}

async function enter() {
  try {
    meta = await api("/api/admin/cek");
  } catch (e) {
    $("loginErr").textContent = e.message;
    $("loginErr").hidden = false;
    return;
  }
  try { sessionStorage.setItem("bookshelf-admin", token); } catch (e) { /* abaikan */ }
  $("login").hidden = true;
  $("app").hidden = false;
  $("logout").hidden = false;
  $("genreSel").innerHTML = meta.genre.map((g) => `<option value="${esc(g)}">${esc(T(g))}</option>`).join("");
  checks("genreExtra", "genre_tambahan", meta.genre);
  checks("moodChecks", "suasana", meta.suasana);
  isiSubgenre();
  $("genreSel").addEventListener("change", isiSubgenre);
  $("genreExtra").addEventListener("change", isiSubgenre);
  checks("warnChecks", "peringatan", meta.peringatan);
  await loadBooks();
  window.muatPantau?.();
}

/* subgenre yang bisa dipilih = subgenre milik genre utama + genre tambahan yang dicentang */
function isiSubgenre() {
  const dipilih = new Set([...document.querySelectorAll('#subChecks input:checked')].map((x) => x.value));
  const genres = [$("genreSel").value, ...[...document.querySelectorAll('#genreExtra input:checked')].map((x) => x.value)];
  const subs = [...new Set(genres.flatMap((g) => meta.subgenre?.[g] || []))];
  checks("subChecks", "subgenre", subs);
  for (const x of document.querySelectorAll('#subChecks input')) x.checked = dipilih.has(x.value);
}

function logout() {
  token = "";
  try { sessionStorage.removeItem("bookshelf-admin"); } catch (e) { /* abaikan */ }
  $("app").hidden = true;
  $("login").hidden = false;
  $("logout").hidden = true;
}

async function loadBooks() {
  books = (await api("/api/admin/books")).results;
  paint();
}

function paint() {
  const f = $("filter").value.trim().toLowerCase();
  const rows = books.filter((b) => !f || b.judul.toLowerCase().includes(f) || b.pengarang.toLowerCase().includes(f));
  $("rows").innerHTML = rows.map((b) => `<tr>
    <td><span class="t">${esc(b.judul)}</span><small>${esc(b.pengarang)} · #${b.id}</small></td>
    <td>${b.jenis === "komik" ? T("Komik") : T("Novel")}</td>
    <td>${b.format ? `<span class="pill ${b.bisa_dibaca ? "pill--ok" : ""}">${b.format.toUpperCase()}</span>` : "—"}</td>
    <td>${HAK[b.hak_akses] || b.hak_akses}</td>
    <td>${b.sumber === "admin" ? '<span class="pill pill--admin">${T("Admin")}</span>' : "books.json"}</td>
    <td class="act">
      <button class="btn" type="button" data-act="berkas" data-id="${b.id}">${b.format ? T("Ganti berkas") : T("Pasang berkas")}</button>
      <button class="btn" type="button" data-act="sampul" data-id="${b.id}">${T("Sampul")}</button>
      ${b.sumber === "admin" ? `<button class="btn btn--danger" type="button" data-act="hapus" data-id="${b.id}">${T("Hapus")}</button>` : ""}
    </td></tr>`).join("") || `<tr><td colspan="6" class="muted">${T("Tidak ada buku yang cocok.")}</td></tr>`;
}

let pickFor = null;
$("rows").addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  const id = Number(btn.dataset.id);
  const book = books.find((b) => b.id === id);
  if (btn.dataset.act === "hapus") {
    if (!confirm(T("Hapus “{judul}” beserta berkas dan sampulnya? Ini tidak bisa dibatalkan.", { judul: book.judul }))) return;
    try { await api(`/api/admin/books/${id}`, { method: "DELETE" }); toast(T("“{judul}” dihapus", { judul: book.judul })); await loadBooks(); } catch (err) { toast(err.message); }
    return;
  }
  pickFor = { id, act: btn.dataset.act, judul: book.judul };
  (btn.dataset.act === "berkas" ? $("filePick") : $("coverPick")).click();
});

async function uploadPicked(input, field, path) {
  const f = input.files[0];
  input.value = "";
  if (!f || !pickFor) return;
  const fd = new FormData();
  fd.append(field, f);
  if (field === "berkas") {
    const cur = books.find((b) => b.id === pickFor.id);
    if (cur.hak_akses === "katalog" && confirm(T("Buku ini masih berstatus katalog. Tandai sebagai domain publik supaya bisa dibaca?") + "\n\n" + T("Pilih Batal kalau karya ini belum bebas hak cipta."))) {
      fd.append("hak_akses", "domain_publik");
    }
  }
  toast(T("Mengunggah untuk “{judul}”…", { judul: pickFor.judul }));
  try { await api(path(pickFor.id), { method: "POST", body: fd }); toast(T("Tersimpan")); await loadBooks(); } catch (err) { toast(err.message); }
}
$("filePick").addEventListener("change", (e) => uploadPicked(e.target, "berkas", (id) => `/api/admin/books/${id}/berkas`));
$("coverPick").addEventListener("change", (e) => uploadPicked(e.target, "sampul", (id) => `/api/admin/books/${id}/sampul`));

$("addForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  if (!form.judul.value.trim() || !form.pengarang.value.trim()) { $("addStatus").textContent = T("Judul dan penulis perlu diisi."); return; }
  const fd = new FormData();
  for (const el of form.elements) {
    if (!el.name || el.type === "checkbox" || el.type === "file") continue;
    if (el.value.trim() !== "") fd.append(el.name, el.value.trim());
  }
  for (const name of ["genre_tambahan", "subgenre", "suasana", "peringatan"]) {
    const vals = [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((x) => x.value);
    fd.append(name, (name === "genre_tambahan" ? vals.slice(0, meta.maks_genre_tambahan || 3) : vals).join(","));
  }
  if (form.berkas.files[0]) fd.append("berkas", form.berkas.files[0]);
  if (form.sampul.files[0]) fd.append("sampul", form.sampul.files[0]);
  $("addBtn").disabled = true;
  $("addStatus").textContent = T("Menyimpan…");
  try {
    const b = await api("/api/admin/books", { method: "POST", body: fd });
    form.reset();
    $("addStatus").innerHTML = `${T("Tersimpan:")} <a href="/?buku=${b.id}" target="_blank" rel="noopener">${esc(b.judul)}</a>${b.format && !b.bisa_dibaca ? ` ${T("(berkas ada, tapi hak aksesnya katalog)")}` : ""}`;
    await loadBooks();
  } catch (err) {
    $("addStatus").textContent = err.message;
  } finally {
    $("addBtn").disabled = false;
  }
});

$("filter").addEventListener("input", paint);
$("logout").addEventListener("click", logout);
$("loginForm").addEventListener("submit", (e) => { e.preventDefault(); token = $("token").value.trim(); $("loginErr").hidden = true; enter(); });
if (token) enter();


/* ---------- akun pembaca: kata sandi sementara ---------- */
document.getElementById("resetForm")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const u = document.getElementById("resetUser").value.trim();
  const out = document.getElementById("resetHasil");
  if (!u) return;
  if (!confirm(T("Buat kata sandi sementara untuk @{username}? Kata sandi lamanya tidak berlaku lagi dan semua perangkatnya keluar.", { username: u }))) return;
  try {
    const r = await api(`/api/admin/akun/${encodeURIComponent(u)}/reset-sandi`, { method: "POST" });
    out.innerHTML = T("Kata sandi sementara untuk <b>@{username}</b>: {sandi} (ditampilkan sekali ini saja).", { username: esc(r.username), sandi: `<code>${esc(r.sandi_sementara)}</code>` });
  } catch (err) {
    out.textContent = err.message || T("Belum berhasil. Silakan coba lagi.");
  }
});
