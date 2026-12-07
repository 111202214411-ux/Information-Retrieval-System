/* =========================================================
   Bookshelf — logika tampilan beranda
   Data diambil dari API FastAPI; pencarian dihitung di server (ir.py).
   ========================================================= */
"use strict";

// Warna sampul pengganti (sama dengan warna punggung buku versi lama)
const BINDINGS = [
  { bg: "#7A2E2E", fg: "#F4E9D8" }, { bg: "#2F4F6F", fg: "#EEF0E6" },
  { bg: "#3E6B48", fg: "#F1EEDC" }, { bg: "#C99A3B", fg: "#2A2014" },
  { bg: "#5B3F6B", fg: "#F2EADF" }, { bg: "#2E6E6E", fg: "#EDF2E9" },
  { bg: "#A0522D", fg: "#F7EDDF" }, { bg: "#3F444D", fg: "#E9E4D6" },
];
const GENRE_COLORS = {
  "Fantasi": BINDINGS[4], "Romansa": BINDINGS[0], "Misteri": BINDINGS[1], "Horor": BINDINGS[7],
  "Aksi & petualangan": BINDINGS[6], "Fiksi ilmiah": BINDINGS[5], "Komedi": BINDINGS[3],
  "Drama & keseharian": BINDINGS[2], "Sejarah": { bg: "#84573A", fg: "#F6E7D2" },
  "Thriller": { bg: "#3A2328", fg: "#F3E6E2" }, "Bela diri": { bg: "#3F5E57", fg: "#EEF2EA" },
  "Superhero": { bg: "#2E4C8F", fg: "#F6F1DE" }, "Remaja": { bg: "#B25E4A", fg: "#FFF1E6" },
  "Anak-anak": { bg: "#3F8FB0", fg: "#FFFBEA" }, "Religi & spiritual": { bg: "#2F4E5E", fg: "#F6EFD9" },
  "Sastra": { bg: "#5A4632", fg: "#F3E9D6" },
};

// Ilustrasi latar kartu genre (static/genres/*.webp)
const GENRE_IMAGES = {
  "Fantasi": "fantasi", "Romansa": "romansa", "Misteri": "misteri", "Horor": "horor",
  "Aksi & petualangan": "aksi-petualangan", "Fiksi ilmiah": "fiksi-ilmiah", "Komedi": "komedi",
  "Drama & keseharian": "drama-keseharian", "Sejarah": "sejarah", "Thriller": "thriller",
  "Bela diri": "silat-wuxia", "Superhero": "superhero", "Remaja": "remaja", "Anak-anak": "anak-anak",
  "Religi & spiritual": "religi-spiritual", "Sastra": "sastra",
};

// Warna bagian bawah tiap ilustrasi, supaya gradasi di belakang teks menyatu dengan gambar
const GENRE_FADE = {
  "Fantasi": "#2B1E37", "Romansa": "#792E2E", "Misteri": "#304F70", "Horor": "#2A2D35",
  "Aksi & petualangan": "#753E29", "Fiksi ilmiah": "#2D6D6C", "Komedi": "#C3973A",
  "Drama & keseharian": "#325B3C", "Sejarah": "#61412B", "Thriller": "#1E1418",
  "Bela diri": "#2F4A44", "Superhero": "#1F2F5C", "Remaja": "#6E3B3F", "Anak-anak": "#3E7A3A",
  "Religi & spiritual": "#1F3442", "Sastra": "#3F3022",
};

const $ = (id) => document.getElementById(id);
const el = {
  q: $("q"), search: $("search"), suggest: $("suggest"), hero: $("hero"), explore: $("explore"),
  genreGrid: $("genreGrid"), genreChips: $("genreChips"), jenisGroup: $("jenisGroup"),
  authors: $("authors"), shelf: $("shelf"), shelfTitle: $("shelfTitle"), shelfNote: $("shelfNote"),
  empty: $("empty"), sort: $("sort"), detail: $("detail"), detailInner: $("detailInner"),
  toast: $("toast"), themeBtn: $("themeBtn"), themeLabel: $("themeLabel"),
  reading: $("reading"), readingRow: $("readingRow"), viewBar: $("viewBar"), rakCount: $("rakCount"),
  storyBox: $("storyBox"), storyForm: $("storyForm"), storyQ: $("storyQ"), moodsBox: $("moods"), moodRow: $("moodRow"),
  recs: $("recs"), recsRow: $("recsRow"), shelfAlt: $("shelfAlt"), offline: $("offline"),
};
const Rak = window.Rak;

const state = { q: "", cerita: "", jenis: "", tersedia: "", genre: "", sub: "", suasana: "", penulis: "", urut: "", rak: "", koleksi: "", seri: "", buku: null };
const RAK_LAIN = ["catatan", "koleksi", "statistik"];
const MOOD_DOTS = {
  Hangat: "#C9973A", Lucu: "#E07A3F", Romantis: "#C0546B", Menegangkan: "#3F5F8F",
  Seram: "#3F444D", Sedih: "#6C7FA6", "Penuh petualangan": "#2F7D5B", "Bikin mikir": "#7A5A9E",
};
let moods = [];
const RAK_TABS = ["sedang", "ingin", "selesai"];
const cache = new Map();          // id -> buku
let genres = [];
let currentList = [];
let loadSeq = 0;

// ---------- utilitas ----------
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fold = (s) => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();

function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

async function api(path) {
  const res = await fetch(path, { headers: { Accept: "application/json" } });
  if (!res.ok) throw Object.assign(new Error(`${res.status} ${path}`), { status: res.status });
  return res.json();
}

let allBooks = null;
async function getAll(force = false) {
  if (!allBooks || force) {
    allBooks = (await api("/api/books?urut=judul")).results;
    for (const b of allBooks) cache.set(b.id, b);
  }
  return allBooks;
}

/** Pesan singkat di bawah layar. `aksi` (opsional) menambah tombol, mis. { label: "Urungkan", jalan: fn }. */
function toast(msg, aksi) {
  (el.detail.open ? el.detail : document.body).appendChild(el.toast); // tetap terlihat di atas modal
  el.toast.textContent = msg;
  el.toast.classList.toggle("toast--aksi", Boolean(aksi));
  if (aksi) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "toast__aksi";
    b.textContent = aksi.label;
    b.onclick = () => { clearTimeout(toast.t); el.toast.hidden = true; aksi.jalan(); };
    el.toast.append(" ", b);
  }
  el.toast.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => { el.toast.hidden = true; }, aksi ? 6000 : 2400);
}

/** Tandai kata judul yang cocok: kata utuh (VSM) atau potongan (awal/di dalam kata). */
function highlight(title, cocok = [], kind = "", query = "") {
  if (!cocok.length) return esc(title);
  const words = new Set(cocok.map(fold));
  const lastTok = fold(query).match(/[a-z0-9]+/g)?.pop() || "";
  return title.split(/([A-Za-zÀ-ÿ0-9'’]+)/).map((part, i) => {
    if (i % 2 === 0) return esc(part);
    const f = fold(part).replace(/['’]/g, "");
    if (!words.has(f)) return esc(part);
    if (kind === "potongan" && lastTok && f.includes(lastTok) && f !== lastTok) {
      const at = f.indexOf(lastTok);
      return esc(part.slice(0, at)) + "<mark>" + esc(part.slice(at, at + lastTok.length)) + "</mark>" + esc(part.slice(at + lastTok.length));
    }
    return `<mark>${esc(part)}</mark>`;
  }).join("");
}

/** Tanda kecil di sampul: progres baca, selesai, nomor jilid (di halaman seri). */
function marksHTML(b, opts = {}) {
  let html = opts.vol && b.nomor_seri ? `<span class="cover__vol">${T("Jilid {n}", { n: esc(b.nomor_seri) })}</span>` : "";
  if (!opts.marks || !masuk()) return html;
  const st = Rak.status(b.id);
  const prog = Rak.progress(b.id);
  if (st === "selesai") html += `<span class="cover__done">${T("Selesai ✓")}</span>`;
  else if (prog && prog.persen > 0) html += `<span class="cover__prog"><i style="width:${Math.max(4, Math.round(prog.persen * 100))}%"></i></span>`;
  return html;
}

function coverHTML(b, opts = {}) {
  const tag = (b.jenis === "komik" ? `<span class="cover__tag">${T("Komik")}</span>` : "")
    // buku yang bahasanya bukan bahasa Indonesia diberi label kode bahasanya (EN, FR, …)
    + (b.bahasa && b.bahasa !== "id" ? `<span class="cover__lang" title="${esc(T("Bahasa buku") + ": " + I18n.namaBahasa(b.bahasa))}">${esc(b.bahasa.toUpperCase())}</span>` : "");
  const marks = marksHTML(b, opts) + (b.tim_bookshelf && !opts.vol ? `<span class="cover__tim">${T("Tim Bookshelf")}</span>` : "");
  const tim = b.tim_bookshelf && !opts.vol ? " cover--tim" : "";
  if (b.sampul) {
    return `<div class="cover${tim}"><img src="${esc(b.sampul)}" alt="" loading="lazy">${tag}${marks}</div>`;
  }
  const c = BINDINGS[b.warna % BINDINGS.length];
  return `<div class="cover cover--made${tim}" style="--bg:${c.bg};--fg:${c.fg}" aria-hidden="true">
    <span class="cover__title">${esc(b.judul)}</span>
    <span class="cover__author">${esc(b.pengarang)}</span>${tag}${marks}</div>`;
}

function bookHTML(b, opts = {}) {
  const active = state.buku === b.id ? " is-active" : "";
  const badge = b.bisa_dibaca ? `<span class="book__badge">${T("Baca gratis")}</span>` : "";
  const label = T("{judul}, {jenis}, oleh {pengarang}", { judul: b.judul, jenis: namaJenis(b.jenis), pengarang: b.pengarang });
  return `<div class="book${active}" data-id="${b.id}">
    <button class="book__btn" type="button" aria-label="${esc(label)}">${coverHTML(b, { marks: true, vol: opts.vol })}</button>
    <div class="book__title">${opts.story ? esc(b.judul) : highlight(b.judul, b.cocok, b.jenis_cocok, opts.query)}</div>
    <div class="book__author">${esc(b.pengarang)}</div>${opts.why ? `<div class="book__why">${opts.why}</div>` : ""}${badge}</div>`;
}

/** Alasan sebuah buku muncul di hasil "cari dari cerita": kata kunci utuh dulu, lalu kata yang cocok. */
function storyWhy(b) {
  const tandai = (ws) => ws.map((w) => `<b>${esc(w)}</b>`).join(", ");
  const words = b.frasa?.length ? b.frasa : (b.cocok || []).slice(0, 4);
  let out = words.length ? `${T("cocok")}: ${tandai(words)}` : "";
  if (b.isi) {
    // ditemukan di isi lengkap buku domain publik: sebut babnya dan tunjukkan kutipan singkat
    const bab = (b.isi.bab || "").split(":")[0];
    const tambah = b.isi.cocok.filter((w) => !words.some((x) => fold(x) === fold(w))).slice(0, 4);
    const tempat = b.isi.jenis === "alur" ? T("di ringkasan alur") : bab ? T("di isi {bab}", { bab: esc(bab) }) : T("di isi buku");
    out += `${out ? "<br>" : ""}${tempat}${tambah.length ? `: ${tandai(tambah)}` : ""}`;
    if (!words.length) out += `<q class="book__kutipan" title="${esc(b.isi.bab)}">${esc(b.isi.kutipan)}</q>`;
  }
  return out;
}

// ---------- URL <-> state ----------
function readURL() {
  const p = new URLSearchParams(location.search);
  state.q = (p.get("q") || "").slice(0, 200);          // batas panjang kueri di server
  state.cerita = (p.get("cerita") || "").slice(0, 300);
  state.suasana = p.get("suasana") || "";
  state.jenis = ["novel", "komik"].includes(p.get("jenis")) ? p.get("jenis") : "";
  state.tersedia = ["ya", "tidak"].includes(p.get("tersedia")) ? p.get("tersedia") : "";
  state.genre = p.get("genre") || "";
  if (state.genre === "Silat & wuxia") state.genre = "Bela diri";   // nama lama, dari tautan yang sudah dibagikan
  state.sub = state.genre ? p.get("sub") || "" : "";
  state.penulis = p.get("penulis") || "";
  state.urut = p.get("urut") || "";
  state.rak = RAK_TABS.includes(p.get("rak")) || RAK_LAIN.includes(p.get("rak")) ? p.get("rak") : "";
  state.koleksi = state.rak === "koleksi" ? p.get("koleksi") || "" : "";
  state.seri = p.get("seri") || "";
  state.buku = Number(p.get("buku")) || null;
}

function writeURL(push = false) {
  const p = new URLSearchParams();
  for (const k of ["rak", "koleksi", "seri", "cerita", "q", "jenis", "tersedia", "genre", "sub", "suasana", "penulis", "urut", "buku"]) if (state[k]) p.set(k, state[k]);
  const url = p.toString() ? `/?${p}` : "/";
  if (url === location.pathname + location.search) return;
  history[push ? "pushState" : "replaceState"](null, "", url);
}

// ---------- genre ----------
function renderGenres() {
  el.genreChips.innerHTML = genres.map((g) =>
    `<button class="chip" type="button" data-genre="${esc(g.nama)}" aria-pressed="${state.genre === g.nama}">${esc(T(g.nama))}</button>`
  ).join("");
  el.genreGrid.innerHTML = genres.map((g) => {
    const c = GENRE_COLORS[g.nama] || BINDINGS[0];
    const parts = [g.novel && T("{n} novel", { n: g.novel }), g.komik && T("{n} komik", { n: g.komik })].filter(Boolean).join(" · ") || T("Belum ada buku");
    return `<button class="genre-card" type="button" data-genre="${esc(g.nama)}" style="--bg:${c.bg};--fg:${c.fg};--fade:${GENRE_FADE[g.nama] || c.bg}">
      <img src="/static/genres/${GENRE_IMAGES[g.nama] || "fantasi"}.webp?v=3" alt="" loading="lazy" width="900" height="563">
      <span class="genre-card__text">
        <span class="genre-card__name">${esc(T(g.nama))}</span>
        <span class="genre-card__desc">${esc(T(g.deskripsi))}</span>
        <span class="genre-card__count">${parts}</span>
      </span></button>`;
  }).join("");
}

function renderSubgenres() {
  const g = genres.find((x) => x.nama === state.genre);
  const line = $("subLine");
  line.hidden = !g || !g.subgenre?.length;
  if (line.hidden) { $("subChips").innerHTML = ""; return; }
  // subgenre yang belum punya buku tetap ditampilkan (redup) supaya daftar genrenya lengkap
  $("subChips").innerHTML = g.subgenre.map((x) => x.jumlah
    ? `<button class="chip chip--sub" type="button" data-sub="${esc(x.nama)}" aria-pressed="${state.sub === x.nama}">${esc(T(x.nama))} <span>${x.jumlah}</span></button>`
    : `<span class="chip chip--sub chip--kosong" title="${T("Belum ada buku")}">${esc(T(x.nama))}</span>`).join("");
}

function syncControls() {
  for (const b of el.jenisGroup.querySelectorAll("button")) b.setAttribute("aria-checked", String(b.dataset.jenis === state.jenis));
  for (const b of $("tersediaGroup").querySelectorAll("button")) b.setAttribute("aria-checked", String(b.dataset.tersedia === state.tersedia));
  $("jenisNilai").textContent = state.jenis === "komik" ? T("Komik") : state.jenis === "novel" ? T("Novel") : T("Semua");
  $("tersediaNilai").textContent = state.tersedia === "ya" ? T("Tersedia") : state.tersedia === "tidak" ? T("Tidak tersedia") : T("Semua");
  for (const c of el.genreChips.querySelectorAll(".chip")) c.setAttribute("aria-pressed", String(c.dataset.genre === state.genre));
  renderSubgenres();
  if (document.activeElement !== el.q) el.q.value = state.q;
  const searching = Boolean(state.q);
  el.sort.querySelector('option[value="relevan"]').hidden = !searching;
  el.sort.value = state.urut || (searching ? "relevan" : state.genre ? "baru" : "judul");
  const home = !state.q && !state.cerita && !state.genre && !state.suasana && !state.penulis && !state.rak && !state.seri;
  el.hero.hidden = !home;
  el.explore.hidden = !home;
  el.storyBox.hidden = !(home || state.cerita);
  el.moodsBox.hidden = Boolean(state.rak || state.seri);
  if (!home) el.recs.hidden = true;
  if (document.activeElement !== el.storyQ) el.storyQ.value = state.cerita;
  for (const m of el.moodRow.querySelectorAll(".chip--mood")) m.setAttribute("aria-pressed", String(m.dataset.suasana === state.suasana));
  el.sort.querySelector('option[value="relevan"]').hidden = !(searching || state.cerita);
  if (state.cerita && !state.urut) el.sort.value = "relevan";
  if (!home) el.reading.hidden = true;
  el.viewBar.hidden = !state.rak && !state.seri;
  $("genreLine").hidden = Boolean(state.rak || state.seri);
  $("rakBtn").setAttribute("aria-current", state.rak ? "page" : "false");
  if (state.rak || state.seri) {
    el.sort.querySelector('option[value="baru"]').textContent = state.rak ? T("Terakhir diubah") : T("Baru ditambahkan");
    if (state.seri && !state.urut) el.sort.value = "seri";
  } else {
    el.sort.querySelector('option[value="baru"]').textContent = T("Baru ditambahkan");
  }
  el.sort.querySelector('option[value="seri"]').hidden = !state.seri;
  if (state.rak && !state.urut) el.sort.value = "baru";
}

// ---------- Rak Saya: jumlah di bilah atas & "Lanjutkan membaca" ----------
function paintRakCount() {
  const c = Rak.count();
  const n = masuk() ? c.ingin + c.sedang + c.selesai : 0;     // tamu: Rak Saya belum bisa dipakai
  el.rakCount.textContent = n;
  el.rakCount.hidden = !n;
}

function isHome() {
  return !state.q && !state.cerita && !state.genre && !state.suasana && !state.penulis && !state.rak && !state.seri;
}

async function renderRecs() {
  const rak = Rak.all();
  const by = { selesai: [], sedang: [], ingin: [] };
  for (const [id, v] of Object.entries(rak)) if (by[v.status]) by[v.status].push(id);
  if (!isHome() || !Object.values(by).some((l) => l.length)) { el.recs.hidden = true; return; }
  try {
    const qs = new URLSearchParams({ limit: "12" });
    for (const [k, ids] of Object.entries(by)) if (ids.length) qs.set(k, ids.join(","));
    const r = await api(`/api/rekomendasi?${qs}`);
    if (!isHome() || !r.results.length) { el.recs.hidden = true; return; }
    for (const b of r.results) cache.set(b.id, b);
    el.recsRow.innerHTML = r.results.map((b) =>
      `<button type="button" data-id="${b.id}" title="${esc(alasanTeks(b))}">${coverHTML(b, { marks: true })}<span class="related__title">${esc(b.judul)}</span><small>${T("Seperti <i>{judul}</i>", { judul: esc(b.karena.judul) })}</small></button>`).join("");
    el.recs.hidden = false;
  } catch { el.recs.hidden = true; }
}

function renderMoods() {
  el.moodRow.innerHTML = moods.filter((m) => m.jumlah).map((m) =>
    `<button class="chip chip--mood" type="button" data-suasana="${esc(m.nama)}" aria-pressed="${state.suasana === m.nama}" style="--dot:${MOOD_DOTS[m.nama] || "var(--accent)"}" title="${T("{n} buku", { n: m.jumlah })}">${esc(T(m.nama))}</button>`).join("");
}

async function renderReading() {
  paintTamu();
  if (!masuk()) { el.recs.hidden = true; el.reading.hidden = true; return; }
  renderRecs();
  const home = isHome();
  const rak = Rak.all();
  const prog = Rak.allProgress();
  const ids = Object.keys(rak).filter((id) => rak[id].status === "sedang").map(Number);
  if (!home || !ids.length) { el.reading.hidden = true; return; }
  const all = await getAll();
  const t = (id) => (prog[id]?.t || rak[id]?.t || 0);
  const list = all.filter((b) => ids.includes(b.id)).sort((a, b) => t(b.id) - t(a.id)).slice(0, 8);
  if (!list.length) { el.reading.hidden = true; return; }
  el.readingRow.innerHTML = list.map((b) => {
    const p = prog[b.id]?.persen || 0;
    const href = b.bisa_dibaca ? `/baca/${b.id}` : `/?buku=${b.id}`;
    const go = b.bisa_dibaca ? (p > 0 ? T("Lanjutkan · {persen}%", { persen: Math.round(p * 100) }) : T("Mulai baca")) : T("Lihat detail");
    return `<div class="reading__item" data-baca="${b.id}"><a class="reading__card" href="${href}" ${b.bisa_dibaca ? "" : `data-open="${b.id}"`}>
      ${coverHTML(b)}
      <span class="reading__info"><b>${esc(b.judul)}</b><small>${esc(b.pengarang)}${b.nomor_seri ? ` · ${T("Jilid {n}", { n: b.nomor_seri })}` : ""}</small>
        <span class="bar" aria-hidden="true"><i style="width:${Math.round(p * 100)}%"></i></span>
        <span class="reading__go">${go}</span></span></a>
      <button type="button" class="reading__hapus" data-hapus-baca="${b.id}" aria-label="${T("Hapus “{judul}” dari Lanjutkan membaca", { judul: esc(b.judul) })}" title="${T("Hapus dari Lanjutkan membaca")}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>`;
  }).join("");
  el.reading.hidden = false;
}

/** Hapus buku dari "Lanjutkan membaca": keluar dari Rak Saya dan posisi bacanya dilupakan
    (juga di perangkat lain lewat sinkron). Sorotan, catatan, dan penanda tetap disimpan. Bisa diurungkan. */
async function hapusBacaan(id, kartu) {
  const b = cache.get(id);
  const status = Rak.status(id), prog = Rak.progress(id);
  // fokus pindah ke kartu sebelah (atau tautan Rak Saya) supaya pengguna papan ketik tidak kehilangan posisi
  const sebelah = (kartu?.nextElementSibling || kartu?.previousElementSibling)?.dataset.baca;
  const fokusLagi = document.activeElement?.closest?.(".reading__item") === kartu;
  if (kartu?.animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    await kartu.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(.96)" }],
      { duration: 180, easing: "ease-in", fill: "forwards" }).finished.catch(() => {});
  }
  Rak.setStatus(id, null);
  Rak.clearProgress(id);
  await renderReading();
  if (fokusLagi) {
    const tujuan = !el.reading.hidden && (el.readingRow.querySelector(`[data-baca="${sebelah}"] .reading__card`) || el.reading.querySelector(".link-more"));
    (tujuan || el.q).focus();
  }
  toast(b ? T("“{judul}” dihapus dari Lanjutkan membaca", { judul: b.judul }) : T("Dihapus dari Lanjutkan membaca"), {
    label: T("Urungkan"),
    jalan: () => {
      if (status) Rak.setStatus(id, status);
      if (prog) Rak.saveProgress(id, prog.pos, prog.persen);
    },
  });
}

function rakViewBar() {
  const c = Rak.count();
  el.viewBar.innerHTML = `<div class="viewbar__head"><h1>${T("Rak Saya")}</h1>
      <p></p></div>
    <div class="tabs" role="tablist" aria-label="${T("Status baca")}">${RAK_TABS.map((k) =>
      `<button type="button" role="tab" data-rak="${k}" aria-selected="${state.rak === k}">${Rak.STATUS[k]}<small>${c[k]}</small></button>`).join("")}
      <button type="button" role="tab" data-rak="catatan" aria-selected="${state.rak === "catatan"}">${T("Sorotan & penanda")}<small>${Rak.highlights().length + Rak.bookmarks().length}</small></button>
      <button type="button" role="tab" data-rak="koleksi" aria-selected="${state.rak === "koleksi"}">${T("Koleksi")}<small>${Rak.collections().length}</small></button>
      <button type="button" role="tab" data-rak="statistik" aria-selected="${state.rak === "statistik"}">${T("Statistik")}</button></div>`;
  // tab yang aktif (mis. Statistik) digeser ke tengah deretan, supaya terlihat di layar sempit
  const aktif = el.viewBar.querySelector('.tabs [aria-selected="true"]'), tabs = el.viewBar.querySelector(".tabs");
  if (aktif && tabs.scrollWidth > tabs.clientWidth) {
    requestAnimationFrame(() => {
      const kiri = aktif.offsetLeft - (tabs.clientWidth - aktif.offsetWidth) / 2;
      tabs.scrollLeft = getComputedStyle(tabs).direction === "rtl" ? kiri - (tabs.scrollWidth - tabs.clientWidth) : kiri;
    });
  }
  const p = el.viewBar.querySelector(".viewbar__head p");
  p.textContent = Sinkron.user
    ? T("Tersimpan di akun @{username} dan ikut ke perangkat Anda yang lain.", { username: Sinkron.user.username })
    : T("Tersimpan di akun Anda dan ikut ke perangkat Anda yang lain.");
}

/* ---------- Rak Saya: koleksi buatan sendiri ---------- */
async function renderCollectionsView(seq) {
  const all = await getAll();
  if (seq !== loadSeq) return;
  const byId = new Map(all.map((b) => [b.id, b]));
  const ks = Rak.collections();
  rakViewBar();
  el.shelfTitle.textContent = T("Koleksi");
  el.shelfNote.textContent = ks.length ? T("{n} koleksi buatan Anda", { n: ks.length }) : T("Kelompokkan buku sesuka Anda, misalnya “Bacaan liburan” atau “Bahan tugas”.");
  el.shelfAlt.hidden = true;
  renderAuthors([]);
  el.empty.hidden = true;
  el.shelf.hidden = false;
  el.shelf.innerHTML = `<div class="koleksi-grid">
    ${ks.map((k) => {
      const covers = k.buku.map((id) => byId.get(Number(id))).filter(Boolean).slice(0, 4);
      return `<button type="button" class="koleksi-kartu" data-koleksi="${esc(k.id)}">
        <span class="koleksi-kartu__sampul">${covers.map((b) => coverHTML(b)).join("") || `<span class="koleksi-kartu__kosong">${T("Kosong")}</span>`}</span>
        <b>${esc(k.nama)}</b><small>${T("{n} buku", { n: k.buku.length })}</small></button>`;
    }).join("")}
    <form class="koleksi-kartu koleksi-baru" id="koleksiBaru">
      <b>${T("Koleksi baru")}</b>
      <input name="nama" maxlength="60" placeholder="${T("mis. Bacaan liburan")}" aria-label="${T("Nama koleksi baru")}" required>
      <button class="btn btn--primary" type="submit">${T("Buat")}</button>
    </form></div>`;
  pudarMasuk(el.shelf);
  el.shelf.setAttribute("aria-busy", "false");
  renderReading();
}

/* ---------- Rak Saya: target & statistik baca ---------- */
async function renderStatsView(seq) {
  const all = await getAll();
  if (seq !== loadSeq) return;
  const byId = new Map(all.map((b) => [b.id, b]));
  const tahun = new Date().getFullYear();
  const selesai = Rak.finishedIn(tahun);
  const target = Rak.goal();
  const per = Rak.pagesPerDay();
  const tgl = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const hari = [...Array(7)].map((_, i) => { const d = new Date(); d.setDate(d.getDate() - (6 - i)); return { d, n: per[tgl(d)] || 0 }; });
  const maks = Math.max(10, ...hari.map((h) => h.n));
  // hari berturut-turut membaca (boleh belum membaca hari ini)
  let runtun = 0;
  const d = new Date();
  if (!per[tgl(d)]) d.setDate(d.getDate() - 1);
  while (per[tgl(d)]) { runtun++; d.setDate(d.getDate() - 1); }
  const minggu = hari.reduce((a, h) => a + h.n, 0);
  const total = Object.values(per).reduce((a, n) => a + n, 0);
  const persen = target ? Math.min(100, Math.round((selesai.length / target.buku) * 100)) : 0;
  rakViewBar();
  el.shelfTitle.textContent = T("Statistik {tahun}", { tahun });
  el.shelfNote.textContent = T("Dihitung dari halaman yang Anda baca di Bookshelf (semua perangkat).");
  el.shelfAlt.hidden = true;
  renderAuthors([]);
  el.empty.hidden = true;
  el.shelf.hidden = false;
  el.shelf.innerHTML = `<div class="stat">
    <section class="stat__kartu stat__target">
      <h3>${T("Target {tahun}", { tahun })}</h3>
      ${target ? `<p class="stat__besar">${selesai.length}<small> / ${T("{n} buku", { n: target.buku })}</small></p>
        <div class="stat__bar" role="progressbar" aria-valuenow="${persen}" aria-valuemin="0" aria-valuemax="100"><i style="width:${persen}%"></i></div>
        <p class="stat__ket">${persen >= 100 ? T("Target tercapai! 🎉") : T("{n} buku lagi", { n: target.buku - selesai.length })}</p>`
      : `<p class="stat__ket">${T("Mau baca berapa buku tahun ini?")}</p>`}
      <form class="stat__form" id="targetForm">
        <input type="number" name="buku" min="1" max="500" value="${target?.buku || ""}" placeholder="${T("mis. 12")}" aria-label="${T("Target jumlah buku")}">
        <button class="btn" type="submit">${target ? T("Ubah") : T("Pasang target")}</button>
      </form>
    </section>
    <section class="stat__kartu"><h3>${T("Hari berturut-turut")}</h3><p class="stat__besar">${runtun}<small> ${T("hari", { n: runtun })}</small></p>
      <p class="stat__ket">${runtun ? T("Pertahankan, baca sedikit setiap hari.") : T("Mulai hari ini: cukup beberapa halaman.")}</p></section>
    <section class="stat__kartu"><h3>${T("7 hari terakhir")}</h3><p class="stat__besar">${minggu}<small> ${T("halaman", { n: minggu })}</small></p>
      <div class="stat__grafik" aria-label="${T("Halaman per hari")}">${hari.map((h) => `<span title="${h.d.toLocaleDateString(I18n.lokal, { weekday: "long", day: "numeric", month: "short" })}: ${T("{n} halaman", { n: h.n })}">
        <i style="height:${Math.max(3, Math.round((h.n / maks) * 100))}%" class="${h.n ? "" : "nol"}"></i><small>${h.d.toLocaleDateString(I18n.lokal, { weekday: "narrow" })}</small></span>`).join("")}</div></section>
    <section class="stat__kartu"><h3>${T("Total")}</h3><p class="stat__besar">${total}<small> ${T("halaman", { n: total })}</small></p>
      <p class="stat__ket">${T("{n} hari membaca", { n: Object.keys(per).length })} · ${T("{n} buku selesai sepanjang waktu", { n: Rak.all() ? Object.values(Rak.all()).filter((v) => v.status === "selesai").length : 0 })}</p></section>
    <section class="stat__kartu stat__lebar"><h3>${T("Selesai dibaca tahun ini")} · ${selesai.length}</h3>
      ${selesai.length ? `<div class="stat__buku">${selesai.map((x) => byId.get(x.id)).filter(Boolean).map((b) =>
        `<button type="button" class="notes-book__cover" data-id="${b.id}" title="${esc(b.judul)}">${coverHTML(b)}</button>`).join("")}</div>`
      : `<p class="stat__ket">${T("Tandai buku “Selesai” di detail buku atau saat hampir tamat membaca.")}</p>`}</section>
  </div>`;
  pudarMasuk(el.shelf);
  el.shelf.setAttribute("aria-busy", "false");
  renderReading();
}

/* ---------- tamu: ajakan masuk ---------- */
function renderRakTamu() {
  el.viewBar.innerHTML = `<div class="viewbar__head"><h1>${T("Rak Saya")}</h1><p>${T("Simpan buku yang ingin, sedang, dan sudah Anda baca.")}</p></div>`;
  el.shelf.classList.remove("is-notes");
  el.sort.closest("label").hidden = true;
  el.shelfTitle.textContent = "";
  el.shelfNote.textContent = "";
  el.shelfAlt.hidden = true;
  renderAuthors([]);
  el.shelf.hidden = true;
  el.shelf.setAttribute("aria-busy", "false");
  el.empty.hidden = false;
  el.empty.innerHTML = `<h3>${T("Masuk untuk memakai Rak Saya")}</h3>
    <p>${T("Dengan akun gratis Anda bisa membaca novel dan komik yang tersedia, menyimpan buku ke Rak Saya, melanjutkan bacaan di perangkat lain, serta menyorot dan memberi catatan.")}</p>
    <p class="empty__aksi"><a class="btn btn--primary" href="${urlMasuk()}">${T("Masuk")}</a> <a class="btn" href="/masuk?daftar&lanjut=${encodeURIComponent(location.pathname + location.search)}">${T("Buat akun")}</a></p>`;
  el.reading.hidden = true;
  el.recs.hidden = true;
  paintTamu();
}

/* pita kecil di beranda untuk tamu */
function paintTamu() {
  const box = $("tamu");
  if (!box) return;
  box.hidden = masuk() || !Sinkron.diketahui || !isHome();
  const lanjut = encodeURIComponent(location.pathname + location.search);
  $("tamuMasuk").href = `/masuk?lanjut=${lanjut}`;
  $("tamuDaftar").href = `/masuk?daftar&lanjut=${lanjut}`;
}

/* ---------- Rak Saya: sorotan, catatan, dan penanda dari semua buku ---------- */
function notesHTML(b, hls, bms, { compact = false } = {}) {
  const hal = (x) => (x.halaman ? T("hal. {n}", { n: x.halaman }) : "");
  const items = [
    ...hls.map((h) => ({ urut: h.urut ?? 0, html: `<li class="hl" data-warna="${esc(h.warna)}">
        <a href="/baca/${b.id}#sorotan-${encodeURIComponent(h.id)}">
          <span class="hl__meta"><i class="hl__swatch"></i>${esc([h.bab, hal(h)].filter(Boolean).join(" · "))}</span>
          <q class="hl__quote">${esc(h.teks)}</q>
          ${h.catatan ? `<span class="hl__note" data-label="${T("Catatan")}">${esc(h.catatan)}</span>` : ""}
        </a></li>` })),
    ...bms.map((m) => ({ urut: m.persen ?? 0, html: `<li class="hl hl--penanda">
        <a href="/baca/${b.id}#penanda-${encodeURIComponent(m.id)}">
          <span class="hl__meta"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z"/></svg>${T("Penanda")} · ${esc([m.label, hal(m)].filter(Boolean).join(" · "))}</span>
        </a></li>` })),
  ].sort((x, y) => x.urut - y.urut);
  return `<ol class="hl-list${compact ? " hl-list--compact" : ""}">${items.map((x) => x.html).join("")}</ol>`;
}

async function renderNotesView(seq) {
  const all = await getAll();
  if (seq !== loadSeq) return;
  const hls = Rak.highlights(), bms = Rak.bookmarks();
  const byBook = new Map();
  for (const h of hls) (byBook.get(String(h.buku)) || byBook.set(String(h.buku), { h: [], m: [] }).get(String(h.buku))).h.push(h);
  for (const m of bms) (byBook.get(String(m.buku)) || byBook.set(String(m.buku), { h: [], m: [] }).get(String(m.buku))).m.push(m);
  const books = all.filter((b) => byBook.has(String(b.id)) && (!state.jenis || b.jenis === state.jenis));
  const last = (id) => Math.max(0, ...[...byBook.get(String(id)).h, ...byBook.get(String(id)).m].map((x) => x.t || 0));
  books.sort((a, b) => last(b.id) - last(a.id));
  rakViewBar();
  el.shelfTitle.textContent = T("Sorotan & penanda");
  el.shelfNote.textContent = books.length ? `${T("{n} sorotan", { n: hls.length })} · ${T("{n} penanda", { n: bms.length })} · ${T("dari {jumlah}", { jumlah: jumlahJenis(books.length) })}` : "";
  el.shelfAlt.hidden = true;
  renderAuthors([]);
  if (!books.length) {
    el.shelf.hidden = true;
    el.empty.hidden = false;
    pudarMasuk(el.empty);
    el.empty.innerHTML = `<h3>${T("Belum ada sorotan atau penanda")}</h3><p>${T("Saat membaca novel, pilih teks lalu pilih warna untuk menyorot, atau ketuk ikon penanda di bilah atas untuk menandai halaman.")}</p>`;
  } else {
    el.empty.hidden = true;
    el.shelf.hidden = false;
    el.shelf.innerHTML = `<div class="notes-view">${books.map((b) => {
      const g = byBook.get(String(b.id));
      return `<section class="notes-book">
        <header class="notes-book__head">
          <button type="button" class="notes-book__cover" data-id="${b.id}" aria-label="${T("Detail {judul}", { judul: esc(b.judul) })}">${coverHTML(b)}</button>
          <div><h3>${esc(b.judul)}</h3><p>${esc(b.pengarang)} · ${T("{n} sorotan", { n: g.h.length })} · ${T("{n} penanda", { n: g.m.length })}</p></div>
          <button type="button" class="notes-book__ekspor" data-ekspor="${b.id}" title="${T("Unduh sorotan & catatan sebagai Markdown")}">${T("Ekspor .md")}</button>
        </header>
        ${notesHTML(b, g.h, g.m)}
      </section>`;
    }).join("")}</div>`;
  }
  pudarMasuk(el.shelf);
  el.shelf.setAttribute("aria-busy", "false");
  renderReading();
}

function seriesViewBar(s) {
  const prog = Rak.allProgress();
  const readable = s.buku.filter((b) => b.bisa_dibaca);
  // jilid untuk dilanjutkan: yang terakhir dibuka dan belum selesai; kalau tidak ada, jilid pertama yang belum selesai
  const open = readable.filter((b) => prog[b.id] && Rak.status(b.id) !== "selesai").sort((a, b) => prog[b.id].t - prog[a.id].t)[0];
  const target = open || readable.find((b) => Rak.status(b.id) !== "selesai");
  const done = s.buku.filter((b) => Rak.status(b.id) === "selesai").length;
  const action = target
    ? `<a class="btn btn--primary btn--lg" href="/baca/${target.id}">${open ? T("Lanjutkan jilid {n}", { n: esc(target.nomor_seri ?? "") }) : T("Mulai baca jilid {n}", { n: esc(target.nomor_seri ?? "") })}</a>`
    : "";
  const penulis = s.penulis.map((p) => `<button type="button" class="linklike" data-penulis="${esc(p.slug)}">${esc(p.nama)}</button>`).join(", ");
  el.viewBar.innerHTML = `<div class="viewbar__head"><h1>${esc(s.nama)}</h1>
      <p>${namaJenis(s.jenis)} · ${esc(T(s.genre))} · ${T("{n} jilid", { n: s.jumlah })} · ${T("oleh {penulis}", { penulis })}</p></div>
    <div class="series-actions">${action}<span>${done ? T("{selesai} dari {n} jilid selesai", { selesai: done, n: s.jumlah }) : readable.length ? T("{n} jilid bisa dibaca gratis", { n: readable.length }) : T("Seri ini hanya katalog")}</span></div>`;
}

// ---------- memuat rak ----------
/** Ganti isi rak. Buku yang baru masuk muncul bergiliran; buku yang sudah tampil sebelumnya tetap diam. */
function isiRak(html) {
  const lama = new Set([...el.shelf.querySelectorAll(".book[data-id]")].map((b) => b.dataset.id));
  el.shelf.innerHTML = html;
  let i = 0;
  for (const b of el.shelf.querySelectorAll(".book[data-id]")) {
    if (lama.has(b.dataset.id)) continue;
    b.classList.add("muncul");
    b.style.setProperty("--i", Math.min(i++, 14));
  }
}
/** Mainkan ulang animasi masuk pada sebuah wadah (pergantian tampilan Rak Saya, keadaan kosong). */
function pudarMasuk(node) {
  if (!node) return;
  node.classList.remove("pudar-masuk");
  void node.offsetWidth;
  node.classList.add("pudar-masuk");
}
function skeleton(n = 6) {
  el.shelf.innerHTML = Array.from({ length: n }, () =>
    '<div class="book skeleton"><div class="book__btn"><div class="cover"></div></div><div class="book__title"></div><div class="book__author"></div></div>').join("");
}

/** "12 buku" / "3 komik" / "5 novel" sesuai jenis yang sedang dipilih. */
function jumlahJenis(n) {
  return state.jenis === "komik" ? T("{n} komik", { n }) : state.jenis === "novel" ? T("{n} novel", { n }) : T("{n} buku", { n });
}
const namaJenis = (j) => (j === "komik" ? T("Komik") : T("Novel"));
/** Alasan rekomendasi dari server; untuk bahasa lain disusun dari templat + nilai (genre/suasana ikut diterjemahkan). */
function alasanTeks(b) {
  if (I18n.kode === "id" || !b.alasan_t) return b.alasan || "";
  const v = {};
  // string = nama genre/suasana (diterjemahkan); [teks] = nama diri (judul seri, penulis), apa adanya
  for (const [k, x] of Object.entries(b.alasan_t.v || {})) v[k] = Array.isArray(x) ? x[0] : typeof x === "string" ? T(x) : x;
  return T(b.alasan_t.k, v);
}

// Ketersediaan: "ya" = bisa dibaca di Bookshelf, "tidak" = hanya katalog. Buku yang tersaring
// dihitung, supaya tombolnya bisa menunjukkan berapa buku di pilihan yang lain.
let tersaring = 0;
function cocokTersedia(b) {
  const ok = !state.tersedia || (state.tersedia === "ya") === Boolean(b.bisa_dibaca);
  if (!ok) tersaring++;
  return ok;
}

// nilai di alamat yang tidak dikenal (tautan lama/salah ketik) dibuang, jangan sampai rak gagal dimuat
function rapikanState() {
  const awal = JSON.stringify(state);
  if (state.genre && genres.length && !genres.some((g) => g.nama === state.genre)) { state.genre = ""; state.sub = ""; }
  const g = genres.find((x) => x.nama === state.genre);
  if (state.sub && g && !(g.subgenre || []).some((x) => x.nama === state.sub)) state.sub = "";
  if (state.suasana && moods.length && !moods.some((m) => m.nama === state.suasana)) state.suasana = "";
  if (state.urut && ![...el.sort.options].some((o) => o.value === state.urut)) state.urut = "";
  if (JSON.stringify(state) !== awal) writeURL(false);
}

async function load() {
  const seq = ++loadSeq;
  rapikanState();
  tersaring = 0;
  syncControls();
  el.shelf.setAttribute("aria-busy", "true");
  if (!el.shelf.children.length) skeleton();
  const jenis = state.jenis ? `&jenis=${state.jenis}` : "";
  const urut = el.sort.value;
  let title, note, list, authors = [];
  if (state.rak && !masuk()) return renderRakTamu();
  const khusus = state.rak === "catatan" || state.rak === "statistik" || (state.rak === "koleksi" && !state.koleksi);
  el.shelf.classList.toggle("is-notes", khusus);
  el.sort.closest("label").hidden = khusus;
  $("shelfControls").hidden = khusus;
  if (state.rak === "catatan") return renderNotesView(seq);
  if (state.rak === "statistik") return renderStatsView(seq);
  if (state.rak === "koleksi" && !state.koleksi) return renderCollectionsView(seq);
  try {
    if (state.rak === "koleksi") {
      const k = Rak.collections().find((x) => x.id === state.koleksi);
      const all = await getAll();
      rakViewBar();
      if (!k) { goTo({ rak: "koleksi", koleksi: "" }, { push: false }); return; }
      list = all.filter((b) => k.buku.includes(b.id) && (!state.jenis || b.jenis === state.jenis) && cocokTersedia(b));
      if (urut !== "relevan") list = sortLocal(list, urut);
      title = k.nama;
      note = `${jumlahJenis(list.length)} · <button type="button" class="linklike" data-koleksi-aksi="ganti">${T("Ganti nama")}</button> · <button type="button" class="linklike" data-koleksi-aksi="hapus">${T("Hapus koleksi")}</button> · <button type="button" class="linklike" data-rak="koleksi">${T("← Semua koleksi")}</button>`;
    } else if (state.rak) {
      const all = await getAll();
      const rak = Rak.all();
      list = all.filter((b) => rak[b.id]?.status === state.rak && (!state.jenis || b.jenis === state.jenis) && cocokTersedia(b));
      list = urut === "baru" || urut === "relevan" ? list.sort((a, b) => rak[b.id].t - rak[a.id].t) : sortLocal(list, urut);
      rakViewBar();
      title = Rak.STATUS[state.rak];
      note = jumlahJenis(list.length);
    } else if (state.seri) {
      const s = await api(`/api/series/${encodeURIComponent(state.seri)}`);
      list = s.buku.filter((b) => (!state.jenis || b.jenis === state.jenis) && cocokTersedia(b));
      if (urut !== "seri") list = sortLocal(list, urut);
      seriesViewBar(s);
      title = T("Semua jilid");
      note = T("Urut dari jilid pertama");
      if (urut !== "seri") note = T("{n} jilid", { n: list.length });
    } else if (state.cerita) {
      const r = await api(`/api/cari-cerita?q=${encodeURIComponent(state.cerita)}${jenis}&limit=12&bahasa=${I18n.kode}`);
      const hasil = r.results.filter(cocokTersedia);
      list = urut === "relevan" ? hasil : sortLocal(hasil, urut);
      title = T("Dari cerita Anda: “{q}”", { q: state.cerita });
      note = list.length ? T("{jumlah} yang ceritanya paling cocok · kata yang cocok ditandai", { jumlah: jumlahJenis(list.length) }) : "";
      // kata dari ingatan pembaca yang tidak dikenali di cerita mana pun: beri tahu, jangan diam-diam diabaikan
      if (list.length && r.tak_cocok?.length) note += ` · ${T("tidak ditemukan di cerita mana pun: {kata}", { kata: r.tak_cocok.map((w) => `“${w}”`).join(", ") })}`;
      if (list.some((b) => b.isi)) note += ` · ${T("“di isi” = ditemukan di teks lengkap buku domain publik")}`;
    } else if (state.q) {
      const r = await api(`/api/search?q=${encodeURIComponent(state.q)}${jenis}&urut=${urut}`);
      list = r.results.filter(cocokTersedia); authors = r.penulis;
      title = T("Hasil untuk “{q}”", { q: state.q });
      note = r.dari_penulis
        ? T("Tidak ada judul yang cocok · menampilkan buku karya {nama}", { nama: r.penulis[0].nama })
        : list.length ? T("{jumlah} ditemukan", { jumlah: jumlahJenis(list.length) }) : "";
    } else if (state.penulis) {
      const r = await api(`/api/authors/${encodeURIComponent(state.penulis)}`);
      list = r.buku.filter((b) => (!state.jenis || b.jenis === state.jenis) && cocokTersedia(b));
      if (state.urut) list = sortLocal(list, urut);
      title = T("Buku karya {nama}", { nama: r.nama });
      note = `${jumlahJenis(list.length)} · ${T("diurutkan dari terbit paling lama")}`;
    } else if (state.genre || state.suasana) {
      const g = genres.find((x) => x.nama === state.genre);
      const qs = new URLSearchParams({ urut });
      if (state.genre) qs.set("genre", state.genre);
      if (state.sub) qs.set("subgenre", state.sub);
      if (state.suasana) qs.set("suasana", state.suasana);
      if (state.jenis) qs.set("jenis", state.jenis);
      const r = await api(`/api/books?${qs}`);
      list = r.results.filter(cocokTersedia);
      const parts = [state.sub ? `${T(state.genre)}: ${T(state.sub)}` : state.genre && T(state.genre),
        state.suasana && T("Suasana {suasana}", { suasana: T(state.suasana).toLowerCase() }),
        state.jenis && namaJenis(state.jenis)].filter(Boolean);
      title = parts.join(" · ");
      note = `${g && !state.suasana && !state.sub ? T(g.deskripsi) + " · " : ""}${jumlahJenis(list.length)}`;
    } else {
      const r = await api(`/api/books?urut=${urut}${jenis}`);
      list = r.results.filter(cocokTersedia);
      title = state.jenis === "komik" ? T("Semua komik") : state.jenis === "novel" ? T("Semua novel") : T("Semua buku");
      note = jumlahJenis(list.length);
    }
  } catch (err) {
    if (seq !== loadSeq) return;
    el.shelf.hidden = true;
    el.empty.hidden = false;
    pudarMasuk(el.empty);
    if (err.status === 404) {
      // seri atau penulis dari tautan yang tidak ada (lagi) di katalog
      el.shelfTitle.textContent = T("Maaf, halaman ini tidak ada");
      el.shelfNote.textContent = "";
      el.empty.innerHTML = `<h3>${state.seri ? T("Seri ini tidak ada di katalog") : state.penulis ? T("Penulis ini tidak ada di katalog") : T("Maaf, halaman ini tidak ada")}</h3><p>${T("Tautannya mungkin salah ketik atau sudah tidak berlaku.")}</p><button class="btn" type="button" data-semua>${T("Lihat semua buku")}</button>`;
      el.empty.querySelector("[data-semua]").onclick = () => goTo({ seri: "", penulis: "", q: "", cerita: "", genre: "", sub: "", suasana: "" });
    } else {
      el.empty.innerHTML = `<h3>${T("Halaman belum bisa dimuat")}</h3><p>${T("Periksa koneksi internet Anda, lalu coba sekali lagi.")}</p><button class="btn" type="button" id="retry">${T("Coba lagi")}</button>`;
      $("retry").onclick = load;
    }
    el.shelf.setAttribute("aria-busy", "false");
    return;
  }
  if (seq !== loadSeq) return; // ada permintaan yang lebih baru
  currentList = list;
  for (const b of list) cache.set(b.id, b);
  // jumlah di tombol ketersediaan (untuk daftar yang sedang dilihat)
  const nYa = state.tersedia === "ya" ? list.length : state.tersedia === "tidak" ? tersaring : list.filter((b) => b.bisa_dibaca).length;
  const nTidak = state.tersedia === "tidak" ? list.length : state.tersedia === "ya" ? tersaring : list.length - nYa;
  $("nTersedia").textContent = nYa;
  $("nTidak").textContent = nTidak;
  el.shelfTitle.textContent = title;
  if (state.rak === "koleksi") el.shelfNote.innerHTML = note; else el.shelfNote.textContent = note;
  // kalimat panjang di kolom judul kemungkinan besar gambaran cerita: tawarkan cari dari cerita
  const wordsQ = state.q.trim().split(/\s+/).filter(Boolean).length;
  el.shelfAlt.hidden = !(state.q && wordsQ >= 3 && list.length);
  if (!el.shelfAlt.hidden) el.shelfAlt.innerHTML = `${T("Bukan judul?")} <button type="button" data-cerita="${esc(state.q)}">${T("Cari “{q}” dari ceritanya", { q: esc(state.q) })}</button>`;
  renderAuthors(authors);
  if (!list.length) {
    el.shelf.hidden = true;
    el.empty.hidden = false;
    pudarMasuk(el.empty);
    el.empty.innerHTML = tersaring
      // ada bukunya, hanya saja tersaring oleh pilihan ketersediaan
      ? `<h3>${state.tersedia === "ya" ? T("Belum ada buku yang bisa dibaca di sini") : T("Semua buku di sini bisa dibaca")}</h3><p>${state.tersedia === "ya" ? T("{n} buku di daftar ini hanya ada di katalog (info dan sinopsis).", { n: tersaring }) : T("{n} buku di daftar ini bisa dibaca gratis.", { n: tersaring })}</p><button class="btn" type="button" data-tersedia-set="">${T("Tampilkan semua")}</button>`
      : state.rak === "koleksi"
      ? `<h3>${T("Koleksi ini masih kosong")}</h3><p>${T("Buka detail buku, lalu pilih <b>Koleksi</b> untuk menambahkannya ke sini.")}</p>`
      : state.rak
      ? `<h3>${T("Belum ada buku di “{rak}”", { rak: Rak.STATUS[state.rak] })}</h3><p>${T("Buka detail buku, lalu pilih statusnya. Buku yang Anda baca otomatis masuk “Sedang dibaca”.")}</p>`
      : state.cerita
      ? `<h3>${T("Kami belum menemukan buku dari cerita itu")}</h3><p>${T("Coba kata lain: nama tokoh, tempat, benda, atau kejadian yang Anda ingat. Misalnya “{a}” atau “{b}”.", { a: terj?.contoh?.[3] || "bajak laut tubuh karet", b: terj?.contoh?.[4] || "sekolah di Belitong" })}</p>`
      : state.q
      ? `<h3>${T("Belum ada judul atau penulis yang cocok")}</h3><p>${T("Kalau yang Anda ketik adalah gambaran ceritanya, coba {tombol}. Atau coba potongan kata lain, atau jelajahi per genre.", { tombol: `<button class="linklike" type="button" data-cerita="${esc(state.q)}">${T("cari dari cerita")}</button>` })}</p>${genreButtons()}`
      : `<h3>${state.jenis === "komik" ? T("Belum ada komik di sini") : state.jenis === "novel" ? T("Belum ada novel di sini") : T("Belum ada buku di sini")}</h3><p>${T("Coba genre atau jenis lain.")}</p>${genreButtons()}`;
  } else {
    el.empty.hidden = true;
    el.shelf.hidden = false;
    isiRak(list.map((b) => bookHTML(b, {
      query: state.q, vol: Boolean(state.seri), story: Boolean(state.cerita), why: state.cerita ? storyWhy(b) : "",
    })).join(""));
  }
  el.shelf.setAttribute("aria-busy", "false");
  renderReading();
}

function sortLocal(list, urut) {
  const l = [...list];
  if (urut === "judul") l.sort((a, b) => a.judul.localeCompare(b.judul, "id"));
  if (urut === "tahun") l.sort((a, b) => (b.tahun || 0) - (a.tahun || 0));
  if (urut === "baru") l.sort((a, b) => b.id - a.id);
  return l;
}

function genreButtons() {
  return `<div class="chips">${genres.slice(0, 5).map((g) =>
    `<button class="chip" type="button" data-genre="${esc(g.nama)}">${esc(T(g.nama))}</button>`).join("")}</div>`;
}

function renderAuthors(list) {
  el.authors.hidden = !list.length;
  el.authors.innerHTML = list.length
    ? `<span class="authors__label">${T("Penulis")}</span>` + list.map((a) =>
      `<button class="author-card" type="button" data-penulis="${esc(a.slug)}">
        <span class="author-card__avatar" aria-hidden="true">${esc(a.nama[0])}</span>
        <span>${esc(a.nama)}<small>${T("{n} buku", { n: a.jumlah_buku })}</small></span></button>`).join("")
    : "";
}

// ---------- tamu (belum masuk) ----------
function masuk() { return Boolean(window.Sinkron?.user); }
const urlMasuk = (lanjut) => `/masuk?lanjut=${encodeURIComponent(lanjut || location.pathname + location.search)}`;
const KUNCI = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>';

// ---------- jendela detail (modal di tengah) ----------
let closingByCode = false;

function neighbours(id) {
  const i = currentList.findIndex((x) => x.id === id);
  if (i < 0) return { prev: null, next: null, pos: 0 };
  return { prev: currentList[i - 1] || null, next: currentList[i + 1] || null, pos: i + 1 };
}

// ---------- terjemahan sinopsis & keterangan (dari tim, bukan mesin) ----------
// Bahasa tampilan selain Indonesia: sinopsis, keterangan isi, dan keterangan sampul diambil dari
// /api/terjemahan/<kode> sekali saja. Teks asli bahasa Indonesia tetap bisa dibuka.
let terj = null;
const terjSiap = I18n.kode === "id" ? Promise.resolve(null)
  : api(`/api/terjemahan/${I18n.kode}`).then((r) => (terj = r)).catch(() => null);
const terjBuku = (b) => terj?.buku?.[b.id] || null;

function teksBuku(b, kolom) {
  const t = terjBuku(b)?.[kolom];
  return t ? `<span lang="${I18n.kode}">${esc(t)}</span>` : `<span lang="id">${esc(b[kolom])}</span>`;
}

function sinopsisHTML(b) {
  const t = terjBuku(b)?.sinopsis;
  if (I18n.kode === "id") return `<section><h3 class="modal__label">${T("Sinopsis")}</h3><p class="modal__synopsis">${esc(b.sinopsis)}</p></section>`;
  if (t) return `<section><h3 class="modal__label">${T("Sinopsis")}</h3>
    <p class="modal__synopsis" lang="${I18n.kode}">${esc(t)}</p>
    <details class="asli"><summary>${T("Diterjemahkan dari bahasa Indonesia · lihat aslinya")}</summary>
      <p class="modal__synopsis" lang="id">${esc(b.sinopsis)}</p></details></section>`;
  // buku baru yang belum diterjemahkan: tampilkan aslinya dan tautan terjemahan mesin
  return `<section><h3 class="modal__label">${T("Sinopsis")} <a class="modal__terjemah" target="_blank" rel="noopener"
    href="https://translate.google.com/?sl=id&tl=${I18n.kode === "zh" ? "zh-CN" : I18n.kode}&op=translate&text=${encodeURIComponent(b.sinopsis)}">${T("Terjemahkan ↗")}</a></h3>
    <p class="modal__synopsis" lang="id">${esc(b.sinopsis)}</p></section>`;
}

// contoh pencarian cerita dalam bahasa tampilan
function pasangContoh() {
  const c = terj?.contoh;
  if (!c?.length) return;
  const box = document.querySelector(".story__examples");
  box.querySelectorAll("[data-contoh]").forEach((x) => x.remove());
  for (const q of c.slice(0, 3)) {
    const btn = document.createElement("button");
    btn.type = "button"; btn.dataset.contoh = q; btn.textContent = q; btn.lang = I18n.kode;
    box.append(btn);
  }
  el.storyQ.placeholder = T("Tulis yang Anda ingat, misalnya: {contoh}", { contoh: c[0] });
}

async function openBook(id, { push = true } = {}) {
  const switching = el.detail.open && state.buku !== id;
  state.buku = id;
  writeURL(push && !switching);
  for (const n of el.shelf.querySelectorAll(".book")) n.classList.toggle("is-active", Number(n.dataset.id) === id);
  let b = cache.get(id);
  try { if (!b) { b = await api(`/api/books/${id}`); cache.set(id, b); } } catch { closeBook(); return; }
  await terjSiap;
  if (state.buku !== id) return;
  renderDetail(b);
  if (!el.detail.open) el.detail.showModal();
  el.detail.classList.toggle("is-switching", switching);
  el.detailInner.scrollTop = 0;
  $("detailTitle")?.focus({ preventScroll: true });
  loadRelated(b);
}

function closeBook({ push = true } = {}) {
  const id = state.buku;
  state.buku = null;
  if (el.detail.open) { closingByCode = true; el.detail.close(); closingByCode = false; }
  for (const n of el.shelf.querySelectorAll(".book.is-active")) n.classList.remove("is-active");
  writeURL(push);
  const btn = el.shelf.querySelector(`.book[data-id="${id}"] .book__btn`);
  if (btn) btn.focus({ preventScroll: true });
}

function renderDetail(b) {
  const c = b.sampul ? { bg: "var(--accent)", fg: "var(--on-accent)" } : BINDINGS[b.warna % BINDINGS.length];
  const jenis = namaJenis(b.jenis);
  const facts = [
    [T("Genre"), [b.genre, ...b.genre_tambahan].map((g) => T(g)).join(", ")],
    [T("Subgenre"), b.subgenre?.length ? { html: b.subgenre.map((x) => `<button type="button" data-genre-sub="${esc(x)}">${esc(T(x))}</button>`).join(", ") } : null],
    [T("Terbit"), b.tahun],
    [T("Penerbit"), b.penerbit],
    [T("Seri"), b.seri ? { html: `<button type="button" data-seri="${esc(b.seri_slug)}">${esc(b.seri)}</button> · ${T("jilid {n}", { n: esc(b.nomor_seri) })}` } : null],
    [T("Arah baca"), b.jenis === "komik" ? (b.arah_baca === "rtl" ? T("Kanan ke kiri") : b.arah_baca === "gulir" ? T("Gulir ke bawah") : T("Kiri ke kanan")) : null],
    [T("Bahasa buku"), (b.bahasa || "id") === "id" && I18n.kode === "id" ? null : I18n.namaBahasa(b.bahasa || "id")],
  ].filter(([, v]) => v);
  const tim = b.tim_bookshelf ? `<span class="badge badge--tim">${T("Karya Tim Bookshelf · contoh")}</span>` : "";
  const badge = tim + (b.bisa_dibaca ? `<span class="badge badge--on">${T("Baca gratis")}</span>`
    : b.hak_akses === "katalog" ? `<span class="badge">${T("Hanya katalog")}</span>`
      : `<span class="badge">${T("Domain publik · berkasnya belum tersedia")}</span>`);
  const partial = b.tidak_lengkap ? `<span class="badge badge--warn">${T("Tidak lengkap")}</span>` : "";
  const prog = Rak.progress(b.id);
  const st = Rak.status(b.id);
  const read = !b.bisa_dibaca ? ""
    : !masuk()
      ? `<a class="btn btn--primary btn--lg" href="${urlMasuk(`/baca/${b.id}`)}">${KUNCI}${T("Masuk untuk membaca")}</a>`
    : prog && prog.persen > 0 && st !== "selesai"
      ? `<a class="btn btn--primary btn--lg" href="/baca/${b.id}">${T("Lanjutkan · {persen}%", { persen: Math.round(prog.persen * 100) })}</a>`
      : `<a class="btn btn--primary btn--lg" href="/baca/${b.id}">${st === "selesai" ? T("Baca lagi") : T("Baca sekarang")}</a>`;
  const status = !masuk()
    ? `<a class="btn" href="${urlMasuk(`/?buku=${b.id}`)}">${KUNCI}${T("Simpan ke Rak Saya")}</a>`
    : `<label class="status"><span class="sr-only">${T("Status di Rak Saya")}</span>
    <select id="statusSel" class="${st ? "is-set" : ""}">
      <option value="" ${st ? "" : "selected"}>${st ? T("Hapus dari Rak Saya") : T("+ Simpan ke Rak Saya")}</option>
      ${RAK_TABS.map((k) => `<option value="${k}" ${st === k ? "selected" : ""}>${Rak.STATUS[k]}</option>`).join("")}
    </select></label>`;
  const ks = masuk() ? Rak.collections() : [];
  const diKoleksi = ks.filter((k) => k.buku.map(Number).includes(b.id)).length;
  const koleksi = !masuk() ? "" : `<div class="koleksi-pilih">
      <button class="btn" type="button" id="koleksiBtn" aria-expanded="false" aria-controls="koleksiMenu">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h9M18 15v6M15 18h6"/></svg>${T("Koleksi")}${diKoleksi ? ` · ${diKoleksi}` : ""}</button>
      <div class="koleksi-menu" id="koleksiMenu" hidden>
        ${ks.map((k) => `<label><input type="checkbox" data-koleksi-buku="${esc(k.id)}" ${k.buku.map(Number).includes(b.id) ? "checked" : ""}>${esc(k.nama)}</label>`).join("")
          || `<p class="koleksi-menu__kosong">${T("Belum ada koleksi.")}</p>`}
        <form id="koleksiCepat"><input name="nama" maxlength="60" placeholder="${T("Koleksi baru…")}" aria-label="${T("Nama koleksi baru")}"><button type="submit">${T("Buat")}</button></form>
      </div></div>`;
  const { prev, next, pos } = neighbours(b.id);
  el.detailInner.style.setProperty("--book-bg", c.bg);
  el.detailInner.innerHTML = `
    <button class="modal__close" type="button" id="closeDetail" aria-label="${T("Tutup")}"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
    <header class="modal__hero">
      <div class="modal__cover">${coverHTML(b)}${b.keterangan_sampul ? `<p class="cover-note" title="${esc(b.keterangan_sampul)}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.5"/></svg>${T("Bukan sampul asli")}</p>` : ""}</div>
      <div class="modal__info">
        <span class="modal__kicker">${jenis} · ${esc(T(b.genre))}</span>
        <h2 class="modal__title" id="detailTitle" tabindex="-1">${esc(b.judul)}</h2>
        <div class="modal__authors">${T("oleh {penulis}", { penulis: b.penulis.map((p) => `<button type="button" data-penulis="${esc(p.slug)}">${esc(p.nama)}</button>`).join(", ") })}</div>
        <div class="badges" id="badges">${badge}${partial}</div>
        ${b.suasana?.length ? `<div class="moods-inline" aria-label="${T("Suasana cerita")}">${b.suasana.map((m) => `<button type="button" data-suasana="${esc(m)}">${esc(T(m))}</button>`).join("")}</div>` : ""}
      </div>
      <div class="modal__actions">
        ${read}
        ${status}
        ${koleksi}
        <span class="offline-slot" id="offlineSlot"></span>
        <button class="btn btn--ikon" type="button" id="shareBtn" aria-label="${T("Bagikan")}" title="${T("Bagikan")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M16 6l-4-4-4 4M12 2v13"/></svg></button>
      </div>
    </header>
    <div class="modal__body">
      ${b.keterangan_isi || b.keterangan_sampul ? `<div class="modal__ket">${b.keterangan_isi ? `<p class="modal__covernote${b.tidak_lengkap ? " modal__covernote--warn" : ""}"><b>${b.tidak_lengkap ? T("Cerita belum lengkap") : T("Tentang isi")}:</b> ${teksBuku(b, "keterangan_isi")}</p>` : ""}${b.keterangan_sampul ? `<p class="modal__covernote"><b>${T("Tentang sampul")}:</b> ${teksBuku(b, "keterangan_sampul")}</p>` : ""}</div>` : ""}
      ${b.sinopsis ? sinopsisHTML(b) : ""}
      ${(() => {
        const hls = Rak.highlights(b.id), bms = Rak.bookmarks(b.id);
        if (!hls.length && !bms.length) return "";
        return `<section class="modal__notes"><h3 class="modal__label">${T("Sorotan & penanda Anda")} · ${hls.length + bms.length}</h3>${notesHTML(b, hls, bms, { compact: true })}</section>`;
      })()}
      ${b.peringatan?.length ? `<details class="cw"><summary data-buka="${T("Tampilkan")}" data-tutup="${T("Sembunyikan")}">${T("Peringatan konten")} · ${b.peringatan.length}</summary>
        <p>${b.peringatan.map((x) => esc(T(x))).join(" · ")}</p>
        <p class="muted">${T("Disembunyikan supaya tidak membocorkan cerita. Dibuka hanya kalau Anda perlu tahu.")}</p></details>` : ""}
      <dl class="facts">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v.html ?? esc(v)}</dd></div>`).join("")}</dl>
      <section id="relatedBox" hidden><h3 class="modal__label">${T("Buku yang berkaitan")}</h3><div class="related" id="related"></div></section>
    </div>
    ${pos ? `<footer class="modal__nav">
      <button class="navbtn" type="button" data-nav="${prev ? prev.id : ""}" ${prev ? "" : "disabled"} aria-label="${T("Buku sebelumnya")}${prev ? ": " + esc(prev.judul) : ""}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg><span>${prev ? esc(prev.judul) : T("Awal rak")}</span></button>
      <span class="modal__pos">${T("{pos} dari {n}", { pos, n: currentList.length })}</span>
      <button class="navbtn navbtn--next" type="button" data-nav="${next ? next.id : ""}" ${next ? "" : "disabled"} aria-label="${T("Buku berikutnya")}${next ? ": " + esc(next.judul) : ""}">
        <span>${next ? esc(next.judul) : T("Akhir rak")}</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>
    </footer>` : ""}`;
}

async function loadRelated(b) {
  markOffline(b);
  try {
    // seri, penulis, genre, suasana, dan kemiripan sinopsis dihitung di server
    const picks = (await api(`/api/books/${b.id}/mirip?limit=5`)).results;
    if (state.buku !== b.id) return;
    for (const x of picks) cache.set(x.id, x);
    $("related").innerHTML = picks.map((x) =>
      `<button type="button" data-id="${x.id}">${coverHTML(x)}<span class="related__title">${esc(x.judul)}</span><small>${esc(alasanTeks(x))}</small></button>`).join("");
    $("relatedBox").hidden = !picks.length;
  } catch { /* bagian ini opsional */ }
}

/** Simpan untuk dibaca offline: berkas buku (dan semua halaman komik) disimpan oleh service worker. */
async function adaOffline(id) {
  try { return Boolean(await caches.match(`/api/books/${id}/manifest`)); } catch { return false; }
}
async function markOffline(b) {
  if (!b.bisa_dibaca || !masuk() || !("caches" in window) || !("serviceWorker" in navigator)) return;
  const slot = $("offlineSlot");
  if (!slot || state.buku !== b.id) return;
  const ada = await adaOffline(b.id);
  if (state.buku !== b.id) return;
  slot.innerHTML = ada
    ? `<span class="offline-ok"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>${T("Tersedia offline")}</span>
       <button type="button" class="linklike" id="offlineHapus">${T("Hapus")}</button>`
    : `<button type="button" class="btn btn--kecil" id="offlineSimpan"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>${T("Simpan offline")}</button>`;
}
async function simpanOffline(b) {
  const btn = $("offlineSimpan");
  try {
    const man = await (await fetch(`/api/books/${b.id}/manifest`)).json();
    const urls = [...new Set([`/baca/${b.id}`, man.berkas, man.sampul, ...(man.gambar || []), ...Object.values(man.tata_letak || {}).flat()].filter(Boolean))];
    let n = 0;
    for (const u of urls) {
      const r = await fetch(u, { credentials: "same-origin" });
      if (!r.ok) throw new Error(String(r.status));
      await r.arrayBuffer();
      n++;
      if (btn) btn.lastChild.textContent = T("Menyimpan… {persen}%", { persen: Math.round((n / urls.length) * 100) });
    }
    toast(T("Buku tersimpan untuk dibaca offline"));
  } catch (e) {
    toast(T("Buku belum berhasil disimpan. Periksa koneksi internet Anda, lalu coba lagi."));
  }
  markOffline(b);
}
async function hapusOffline(b) {
  for (const key of await caches.keys()) {
    if (!/^bookshelf-(media|data|shell)-/.test(key)) continue;
    const c = await caches.open(key);
    for (const req of await c.keys()) {
      const p = new URL(req.url).pathname;
      if (p.startsWith(`/api/books/${b.id}/`) && !p.endsWith("/cover") || p === `/baca/${b.id}`) await c.delete(req);
    }
  }
  toast(T("Dihapus dari penyimpanan offline"));
  markOffline(b);
}
document.addEventListener("click", (e) => {
  const b = state.buku && cache.get(state.buku);
  if (!b) return;
  if (e.target.closest("#offlineSimpan")) simpanOffline(b);
  else if (e.target.closest("#offlineHapus")) hapusOffline(b);
});

async function share(b) {
  const url = `${location.origin}/?buku=${b.id}`;
  const data = { title: b.judul, text: T("{judul} oleh {pengarang}", { judul: b.judul, pengarang: b.pengarang }), url };
  try {
    if (navigator.share) { await navigator.share(data); return; }
    await navigator.clipboard.writeText(url);
    toast(T("Tautan disalin"));
  } catch { /* dibatalkan */ }
}

// ---------- saran saat mengetik ----------
let suggestItems = [];
let activeIdx = -1;

function closeSuggest() {
  el.suggest.hidden = true;
  el.q.setAttribute("aria-expanded", "false");
  el.q.removeAttribute("aria-activedescendant");
  activeIdx = -1;
}

const fetchSuggest = debounce(async (q) => {
  if (!q.trim()) { closeSuggest(); return; }
  let r;
  try { r = await api(`/api/suggest?q=${encodeURIComponent(q.slice(0, 100))}`); } catch { return; }
  if (el.q.value !== q || document.activeElement !== el.q) return;
  suggestItems = [
    ...r.judul.map((b) => ({ type: "buku", id: b.id, b })),
    ...r.penulis.map((a) => ({ type: "penulis", slug: a.slug, a })),
  ];
  if (!suggestItems.length) { closeSuggest(); return; }
  let html = "", i = 0;
  const lastTok = fold(q).match(/[a-z0-9]+/g)?.pop() || "";
  const mark = (text) => {
    const at = fold(text).indexOf(lastTok);
    return at < 0 || !lastTok ? esc(text)
      : esc(text.slice(0, at)) + "<mark>" + esc(text.slice(at, at + lastTok.length)) + "</mark>" + esc(text.slice(at + lastTok.length));
  };
  if (r.judul.length) {
    html += `<div class="suggest__group">${T("Judul")}</div>`;
    for (const b of r.judul) {
      const c = BINDINGS[b.warna % BINDINGS.length];
      html += `<div class="suggest__item" role="option" id="opt-${i}" data-i="${i++}" aria-selected="false">
        <span class="suggest__thumb" style="background:${c.bg}"></span>
        <span><span>${mark(b.judul)}</span><div class="suggest__meta">${esc(b.pengarang)} · ${namaJenis(b.jenis)}</div></span></div>`;
    }
  }
  if (r.penulis.length) {
    html += `<div class="suggest__group">${T("Penulis")}</div>`;
    for (const a of r.penulis) {
      html += `<div class="suggest__item" role="option" id="opt-${i}" data-i="${i++}" aria-selected="false">
        <span class="author-card__avatar" aria-hidden="true">${esc(a.nama[0])}</span>
        <span><span>${mark(a.nama)}</span><div class="suggest__meta">${T("{n} buku", { n: a.jumlah_buku })}</div></span></div>`;
    }
  }
  html += `<div class="suggest__hint" aria-hidden="true">${T("↑ ↓ memilih · Enter membuka · Esc menutup")}</div>`;
  el.suggest.innerHTML = html;
  el.suggest.hidden = false;
  el.q.setAttribute("aria-expanded", "true");
  activeIdx = -1;
}, 150);

function moveActive(delta) {
  if (el.suggest.hidden || !suggestItems.length) return;
  activeIdx = (activeIdx + delta + suggestItems.length) % suggestItems.length;
  for (const n of el.suggest.querySelectorAll(".suggest__item")) n.setAttribute("aria-selected", String(Number(n.dataset.i) === activeIdx));
  el.q.setAttribute("aria-activedescendant", `opt-${activeIdx}`);
  $(`opt-${activeIdx}`)?.scrollIntoView({ block: "nearest" });
}

function pickSuggestion(i) {
  const item = suggestItems[i];
  if (!item) return;
  closeSuggest();
  if (item.type === "buku") {
    openBook(item.id);
  } else {
    goTo({ penulis: item.slug, q: "", genre: "" });
  }
}

// ---------- navigasi ----------
function goTo(patch, { push = true } = {}) {
  // pindah ke tampilan lain (cari, genre, penulis) meninggalkan Rak Saya / halaman seri
  const keepView = Object.keys(patch).every((k) => ["jenis", "tersedia", "buku", "urut"].includes(k));
  if (!keepView) {
    if (!("rak" in patch)) patch.rak = "";
    if (!("koleksi" in patch)) patch.koleksi = "";
    if (!("seri" in patch)) patch.seri = "";
  }
  Object.assign(state, { urut: "" }, patch);
  if (!state.genre) state.sub = "";
  if (!("buku" in patch) && state.buku) closeBook({ push: false });
  writeURL(push);
  load();
}

const liveSearch = debounce(() => {
  const q = el.q.value.trim();
  if (q === state.q) return;
  goTo({ q, cerita: "", suasana: q ? "" : state.suasana, genre: q ? "" : state.genre, penulis: "" }, { push: false });
}, 300);

// ---------- event ----------
el.q.addEventListener("input", () => { fetchSuggest(el.q.value); liveSearch(); });
el.q.addEventListener("keydown", async (e) => {
  if (e.key === "ArrowDown") { e.preventDefault(); moveActive(1); }
  else if (e.key === "ArrowUp") { e.preventDefault(); moveActive(-1); }
  else if (e.key === "Escape") { if (!el.suggest.hidden) closeSuggest(); else el.q.blur(); }
  else if (e.key === "Enter") {
    e.preventDefault();
    if (activeIdx >= 0) { pickSuggestion(activeIdx); return; }
    closeSuggest();
    const q = el.q.value.trim();
    if (q !== state.q) { goTo({ q, cerita: "", suasana: "", genre: "", penulis: "" }); await new Promise((r) => setTimeout(r, 0)); await waitLoad(); }
    if (currentList[0]) openBook(currentList[0].id);
  }
});
el.q.addEventListener("blur", () => setTimeout(closeSuggest, 150));
el.suggest.addEventListener("mousedown", (e) => {
  const item = e.target.closest(".suggest__item");
  if (item) { e.preventDefault(); pickSuggestion(Number(item.dataset.i)); }
});

function waitLoad() {
  return new Promise((resolve) => {
    const check = () => (el.shelf.getAttribute("aria-busy") === "false" ? resolve() : setTimeout(check, 30));
    check();
  });
}

// ---------- tombol pilihan Type / Availability (menu seperti Sort by) ----------
function pasangPilih(btn, menu) {
  const items = () => [...menu.querySelectorAll('[role="menuitemradio"]')];
  const buka = (fokus) => {
    tutupSemuaPilih(menu);
    menu.hidden = false;
    btn.setAttribute("aria-expanded", "true");
    const pilih = items().find((b) => b.getAttribute("aria-checked") === "true") || items()[0];
    if (fokus) (fokus === "akhir" ? items().at(-1) : pilih).focus();
  };
  const tutup = (kembali) => {
    if (menu.hidden) return;
    menu.hidden = true;
    btn.setAttribute("aria-expanded", "false");
    if (kembali) btn.focus();
  };
  menu._tutup = tutup;
  btn.addEventListener("click", () => (menu.hidden ? buka(true) : tutup()));
  btn.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); buka(e.key === "ArrowUp" ? "akhir" : true); }
  });
  menu.addEventListener("keydown", (e) => {
    const l = items(), i = l.indexOf(document.activeElement);
    if (e.key === "Escape") { e.preventDefault(); tutup(true); }
    else if (e.key === "ArrowDown") { e.preventDefault(); l[(i + 1) % l.length].focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); l[(i - 1 + l.length) % l.length].focus(); }
    else if (e.key === "Home") { e.preventDefault(); l[0].focus(); }
    else if (e.key === "End") { e.preventDefault(); l.at(-1).focus(); }
    else if (e.key === "Tab") tutup();
  });
  menu.addEventListener("click", (e) => { if (e.target.closest("button")) tutup(true); });
}
function tutupSemuaPilih(kecuali) {
  for (const m of document.querySelectorAll(".pilih__menu")) if (m !== kecuali) m._tutup?.();
}
pasangPilih($("jenisBtn"), el.jenisGroup);
pasangPilih($("tersediaBtn"), $("tersediaGroup"));
document.addEventListener("click", (e) => { if (!e.target.closest(".pilih")) tutupSemuaPilih(); });

$("tersediaGroup").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (b && b.dataset.tersedia !== state.tersedia) goTo({ tersedia: b.dataset.tersedia, buku: state.buku });
});
el.empty.addEventListener("click", (e) => {
  const b = e.target.closest("[data-tersedia-set]");
  if (b) goTo({ tersedia: b.dataset.tersediaSet, buku: state.buku });
});
el.jenisGroup.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.jenis !== state.jenis) goTo({ jenis: b.dataset.jenis, buku: state.buku });
});
document.addEventListener("click", (e) => {
  const subDetail = e.target.closest("[data-genre-sub]");
  if (subDetail) {
    const x = subDetail.dataset.genreSub;
    const induk = genres.find((g) => g.subgenre?.some((sg) => sg.nama === x));
    if (induk) {
      goTo({ genre: induk.nama, sub: x, q: "", cerita: "", suasana: "", penulis: "" });
      el.shelfTitle.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    return;
  }
  const sub = e.target.closest("[data-sub]");
  if (sub) {
    goTo({ sub: state.sub === sub.dataset.sub ? "" : sub.dataset.sub, q: "", cerita: "", penulis: "" });
    return;
  }
  const genre = e.target.closest("[data-genre]");
  if (genre) {
    const g = genre.dataset.genre;
    goTo({ genre: state.genre === g && genre.classList.contains("chip") ? "" : g, sub: "", q: "", cerita: "", penulis: "" });
    if (genre.classList.contains("genre-card")) el.shelfTitle.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  const mood = e.target.closest("[data-suasana]");
  if (mood) {
    const m = mood.dataset.suasana;
    el.q.value = "";
    goTo({ suasana: state.suasana === m && mood.classList.contains("chip--mood") ? "" : m, q: "", cerita: "", penulis: "" });
    el.shelfTitle.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  const contoh = e.target.closest("[data-contoh]");
  if (contoh) { el.storyQ.value = contoh.dataset.contoh; searchStory(); return; }
  const cerita = e.target.closest("[data-cerita]");
  if (cerita) { el.q.value = ""; el.storyQ.value = cerita.dataset.cerita; searchStory(); return; }
  const rakLink = e.target.closest("[data-rak]");
  if (rakLink) { e.preventDefault(); el.q.value = ""; goTo({ rak: rakLink.dataset.rak, q: "", genre: "", penulis: "" }); window.scrollTo({ top: 0 }); return; }
  const seri = e.target.closest("[data-seri]");
  if (seri) { el.q.value = ""; goTo({ seri: seri.dataset.seri, q: "", genre: "", penulis: "" }); window.scrollTo({ top: 0 }); return; }
  const hapusBaca = e.target.closest("[data-hapus-baca]");
  if (hapusBaca) { hapusBacaan(Number(hapusBaca.dataset.hapusBaca), hapusBaca.closest(".reading__item")); return; }
  const openLink = e.target.closest("[data-open]");
  if (openLink) { e.preventDefault(); openBook(Number(openLink.dataset.open)); return; }
  const penulis = e.target.closest("[data-penulis]");
  if (penulis) { goTo({ penulis: penulis.dataset.penulis, q: "", genre: "" }); window.scrollTo({ top: 0, behavior: "smooth" }); return; }
  const book = e.target.closest(".book__btn, .related button, .notes-book__cover");
  if (book) { const id = Number(book.closest("[data-id]").dataset.id); if (id === state.buku && book.classList.contains("book__btn")) closeBook(); else openBook(id); return; }
  if (e.target.closest("#closeDetail")) { closeBook(); return; }
  if (e.target.closest("#shareBtn")) { share(cache.get(state.buku)); return; }
  const nav = e.target.closest("[data-nav]");
  if (nav && nav.dataset.nav) { openBook(Number(nav.dataset.nav)); return; }
});
el.detail.addEventListener("click", (e) => { if (e.target === el.detail) closeBook(); });
el.detail.addEventListener("close", () => { if (!closingByCode && state.buku) closeBook(); });
el.detail.addEventListener("keydown", (e) => {
  if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  const { prev, next } = neighbours(state.buku);
  if (e.key === "ArrowLeft" && prev) { e.preventDefault(); openBook(prev.id); }
  if (e.key === "ArrowRight" && next) { e.preventDefault(); openBook(next.id); }
});
function searchStory() {
  const text = el.storyQ.value.trim();
  if (!text) { el.storyQ.focus(); return; }
  el.q.value = "";
  goTo({ cerita: text, q: "", genre: "", suasana: "", penulis: "" });
  el.shelfTitle.scrollIntoView({ behavior: "smooth", block: "start" });
}
el.storyForm.addEventListener("submit", (e) => { e.preventDefault(); searchStory(); });
el.storyQ.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); searchStory(); }   // Shift+Enter = baris baru
});

// ---------- offline ----------
function paintOnline() { el.offline.hidden = navigator.onLine !== false; }
window.addEventListener("online", () => { paintOnline(); load(); });
window.addEventListener("offline", paintOnline);
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
}

el.sort.addEventListener("change", () => { state.urut = el.sort.value; writeURL(); load(); });
$("logo").addEventListener("click", (e) => { e.preventDefault(); el.q.value = ""; goTo({ q: "", cerita: "", genre: "", suasana: "", penulis: "", jenis: "", rak: "", seri: "" }); });
$("rakBtn").addEventListener("click", (e) => {
  e.preventDefault(); el.q.value = "";
  goTo({ rak: state.rak || "sedang", q: "", genre: "", penulis: "" }); window.scrollTo({ top: 0 });
});

// ekspor sorotan satu buku (Rak Saya > Sorotan & penanda)
document.addEventListener("click", async (e) => {
  const x = e.target.closest("[data-ekspor]");
  if (!x) return;
  const id = Number(x.dataset.ekspor);
  const b = (await getAll()).find((y) => y.id === id);
  if (b) Rak.download(`sorotan-${b.slug}.md`, Rak.exportMarkdown(b, Rak.highlights(id), Rak.bookmarks(id)));
});

// koleksi: kartu, buat baru, ganti nama/hapus, pilih dari detail buku
document.addEventListener("click", (e) => {
  const kartu = e.target.closest("[data-koleksi]");
  if (kartu) { goTo({ rak: "koleksi", koleksi: kartu.dataset.koleksi }); window.scrollTo({ top: 0 }); return; }
  const aksi = e.target.closest("[data-koleksi-aksi]");
  if (aksi) {
    const k = Rak.collections().find((x) => x.id === state.koleksi);
    if (!k) return;
    if (aksi.dataset.koleksiAksi === "ganti") {
      const nama = prompt(T("Nama koleksi:"), k.nama);
      if (nama && nama.trim()) { Rak.renameCollection(k.id, nama); load(); }
    } else if (confirm(T("Hapus koleksi “{nama}”? Bukunya tidak ikut terhapus.", { nama: k.nama }))) {
      Rak.removeCollection(k.id);
      toast(T("Koleksi dihapus"));
      goTo({ rak: "koleksi", koleksi: "" });
    }
    return;
  }
  const btn = e.target.closest("#koleksiBtn");
  if (btn) {
    const m = $("koleksiMenu");
    m.hidden = !m.hidden;
    btn.setAttribute("aria-expanded", String(!m.hidden));
    if (!m.hidden) m.querySelector("input")?.focus();
    return;
  }
  if (!e.target.closest(".koleksi-pilih") && $("koleksiMenu") && !$("koleksiMenu").hidden) {
    $("koleksiMenu").hidden = true;
    $("koleksiBtn")?.setAttribute("aria-expanded", "false");
  }
});
document.addEventListener("submit", (e) => {
  if (e.target.id === "koleksiBaru") {
    e.preventDefault();
    const nama = new FormData(e.target).get("nama")?.trim();
    if (!nama) return;
    Rak.addCollection(nama);
    toast(T("Koleksi “{nama}” dibuat", { nama }));
    load();
  } else if (e.target.id === "koleksiCepat") {
    e.preventDefault();
    const nama = new FormData(e.target).get("nama")?.trim();
    if (!nama || !state.buku) return;
    const id = Rak.addCollection(nama);
    Rak.toggleInCollection(id, state.buku);
    toast(T("Ditambahkan ke “{nama}”", { nama }));
    renderDetail(cache.get(state.buku));
    $("koleksiMenu").hidden = false;
  } else if (e.target.id === "targetForm") {
    e.preventDefault();
    const n = Number(new FormData(e.target).get("buku"));
    Rak.setGoal(n > 0 ? n : null);
    toast(n > 0 ? T("Target {n} buku dipasang", { n }) : T("Target dihapus"));
    load();
  }
});
el.detail.addEventListener("change", (e) => {
  const cb = e.target.closest("[data-koleksi-buku]");
  if (!cb || !state.buku) return;
  Rak.toggleInCollection(cb.dataset.koleksiBuku, state.buku);
  const k = Rak.collections().find((x) => x.id === cb.dataset.koleksiBuku);
  toast(cb.checked ? T("Ditambahkan ke “{nama}”", { nama: k?.nama }) : T("Dikeluarkan dari “{nama}”", { nama: k?.nama }));
  const n = Rak.collections().filter((x) => x.buku.map(Number).includes(state.buku)).length;
  $("koleksiBtn").lastChild.textContent = `${T("Koleksi")}${n ? ` · ${n}` : ""}`;
});

// ganti status di detail buku
el.detail.addEventListener("change", (e) => {
  if (e.target.id !== "statusSel") return;
  const b = cache.get(state.buku);
  Rak.setStatus(b.id, e.target.value);
  toast(e.target.value ? T("Disimpan ke “{rak}”", { rak: Rak.STATUS[e.target.value] }) : T("Dihapus dari Rak Saya"));
  renderDetail(b);
  loadRelated(b);
  $("statusSel")?.focus();
});
// perubahan Rak Saya (di tab ini atau tab pembaca) memperbarui tampilan
window.addEventListener("rak:berubah", () => {
  paintRakCount();
  if (state.rak || state.seri) load(); else renderReading();
});
window.addEventListener("storage", (e) => {
  if (!e.key || !e.key.startsWith("bookshelf-")) return;
  paintRakCount();
  if (!el.detail.open) load();
});
// data dari perangkat lain (sinkron akun) atau keluar dari akun: segarkan rak & progres
window.addEventListener("sinkron:data", () => {
  paintRakCount();
  if (!el.detail.open) { if (state.rak || state.seri) load(); else renderReading(); }
});
// kembali dari pembaca lewat tombol Back: halaman bisa dipulihkan dari cache, jadi segarkan progres
window.addEventListener("pageshow", (e) => { if (e.persisted) { paintRakCount(); load(); } });

document.addEventListener("keydown", (e) => {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName);
  if (e.key === "/" && !typing) { e.preventDefault(); el.q.focus(); el.q.select(); }
  });
// ---------- deretan genre: satu baris, digeser dengan tombol panah, sentuhan, atau trackpad ----------
(() => {
  const grid = el.genreGrid, kiri = $("genreKiri"), kanan = $("genreKanan");
  if (!grid || !kiri) return;
  const rtl = () => getComputedStyle(grid).direction === "rtl";
  const perbarui = () => {
    const maks = grid.scrollWidth - grid.clientWidth;
    const pos = Math.abs(grid.scrollLeft);                 // di RTL scrollLeft bernilai negatif
    kiri.disabled = pos <= 2;
    kanan.disabled = pos >= maks - 2;
  };
  const geser = (arah) => {
    const kartu = grid.querySelector(".genre-card");
    const langkah = kartu ? (kartu.getBoundingClientRect().width + parseFloat(getComputedStyle(grid).columnGap || 16)) : grid.clientWidth;
    const jumlah = Math.max(1, Math.round(grid.clientWidth / langkah));
    grid.scrollBy({ left: arah * (rtl() ? -1 : 1) * langkah * jumlah,
                    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  kiri.addEventListener("click", () => geser(-1));
  kanan.addEventListener("click", () => geser(1));
  grid.addEventListener("scroll", perbarui, { passive: true });
  addEventListener("resize", perbarui);
  new MutationObserver(perbarui).observe(grid, { childList: true });
  perbarui();
})();

// ---------- kolom cari cerita: tinggi mengikuti isinya, jarak atas = jarak bawah, jadi tulisan selalu di tengah ----------
(() => {
  const ta = el.storyQ;
  if (!ta) return;
  const asli = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value");
  const atur = () => {
    const kosong = !asli.get.call(ta);
    if (kosong) asli.set.call(ta, ta.placeholder);          // ukur tinggi contoh tulisannya (bisa 1–3 baris)
    ta.style.height = "auto";
    const tinggi = Math.ceil(ta.scrollHeight + ta.offsetHeight - ta.clientHeight) + 1;   // + garis tepi, dibulatkan ke atas
    if (kosong) asli.set.call(ta, "");
    ta.style.height = Math.min(180, Math.max(matchMedia("(max-width: 640px)").matches ? 0 : 72, tinggi)) + "px";
    // batang gulir hanya muncul kalau tulisannya memang lebih panjang dari tinggi maksimal
    ta.style.overflowY = tinggi > 180 ? "auto" : "hidden";
  };
  ta.addEventListener("input", atur);
  addEventListener("resize", atur);
  new MutationObserver(atur).observe(ta, { attributes: true, attributeFilter: ["placeholder"] });
  // isi yang diganti dari kode (contoh yang diklik, tombol kembali) juga ikut diatur
  Object.defineProperty(ta, "value", { get() { return asli.get.call(this); }, set(v) { asli.set.call(this, v); requestAnimationFrame(atur); } });
  atur();
})();

// ---------- kaki halaman ----------
(() => {
  const kaki = $("kaki");
  if (!kaki) return;
  $("kakiTahun").textContent = new Date().getFullYear();
  $("keAtas").addEventListener("click", (e) => {
    e.preventDefault();
    scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    el.q.focus({ preventScroll: true });
  });
  // sudah masuk: tautan Masuk/Buat akun/Lupa kata sandi diganti tautan ke jendela akun
  const aturAkun = () => {
    const ya = masuk();
    kaki.querySelectorAll("[data-tamu]").forEach((x) => { x.hidden = ya; });
    kaki.querySelectorAll("[data-anggota]").forEach((x) => { x.hidden = !ya; });
  };
  aturAkun();
  addEventListener("sinkron:status", aturAkun);
  kaki.querySelector("[data-buka-akun]")?.addEventListener("click", () => $("akunBtn").click());
  // tautan ke tampilan rak di halaman ini: pindah tanpa memuat ulang halaman
  kaki.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-kaki], a[data-kaki-cerita]");
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    e.preventDefault();
    const url = new URL(a.href);
    history.pushState(null, "", url.pathname + url.search);
    readURL();
    el.q.value = state.q;
    if (state.buku) closeBook({ push: false });
    scrollTo({ top: 0 });
    load().then(() => {
      if (a.hasAttribute("data-kaki-cerita")) { $("storyQ")?.focus(); $("storyBox")?.scrollIntoView({ block: "center" }); }
    });
  });
})();
window.addEventListener("popstate", () => {
  readURL();
  el.q.value = state.q;
  load().then(() => (state.buku ? openBook(state.buku, { push: false }) : closeBook({ push: false })));
});
// kepala halaman: garis bawah saat menempel; di HP menyingkir saat bergulir ke bawah dan muncul lagi saat ke atas
(() => {
  const bar = document.querySelector(".topbar");
  const hp = matchMedia("(max-width: 640px)");
  let akhir = scrollY;
  addEventListener("scroll", () => {
    const y = scrollY;
    bar.classList.toggle("is-stuck", y > 4);
    const turun = y > akhir + 4, naik = y < akhir - 4;
    if (!hp.matches || y < 120 || bar.contains(document.activeElement) || !$("suggest")?.hidden) bar.classList.remove("topbar--sembunyi");
    else if (turun) bar.classList.add("topbar--sembunyi");
    else if (naik) bar.classList.remove("topbar--sembunyi");
    if (turun || naik) akhir = y;
  }, { passive: true });
  bar.addEventListener("focusin", () => bar.classList.remove("topbar--sembunyi"));
})();

// ---------- tema ----------
function currentTheme() {
  return document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
}
function paintThemeBtn() { el.themeLabel.textContent = currentTheme() === "dark" ? T("Terang") : T("Gelap"); }
el.themeBtn.addEventListener("click", () => {
  const next = currentTheme() === "dark" ? "light" : "dark";
  Halus.ganti(() => {
    document.documentElement.dataset.theme = next;
    paintThemeBtn();
  });
  try { localStorage.setItem("bookshelf-tema", next); } catch { /* mode privat */ }
});

// ---------- mulai ----------
(async function init() {
  readURL();
  paintThemeBtn();
  paintRakCount();
  el.q.value = state.q;
  skeleton();
  paintOnline();
  try { [genres, moods] = await Promise.all([api("/api/genres"), api("/api/suasana"), terjSiap]); } catch { genres = genres || []; moods = moods || []; }
  pasangContoh();
  renderGenres();
  renderMoods();
  // label "Genre / Subgenre / Suasana" selebar label terpanjang dalam bahasa yang dipakai (chip tetap sejajar)
  const subLine = $("subLine"), subTersembunyi = subLine.hidden;
  subLine.hidden = false;
  const labels = [...document.querySelectorAll(".filter-line__label")];
  document.querySelector(".filters").style.setProperty("--label-w", `${Math.max(70, ...labels.map((l) => l.scrollWidth + 2))}px`);
  subLine.hidden = subTersembunyi;
  await Promise.race([Sinkron.akunSiap, new Promise((r) => setTimeout(r, 1500))]);
  await load();
  if (state.buku) openBook(state.buku, { push: false });
})();

// masuk/keluar di tab ini atau tab lain: tampilan menyesuaikan
let terakhirMasuk = null;
window.addEventListener("sinkron:status", () => {
  const now = masuk();
  if (terakhirMasuk === null) { terakhirMasuk = now; paintTamu(); paintRakCount(); return; }
  if (now === terakhirMasuk) return;
  terakhirMasuk = now;
  paintRakCount();
  load();
  if (el.detail.open && state.buku && cache.get(state.buku)) renderDetail(cache.get(state.buku));
});
