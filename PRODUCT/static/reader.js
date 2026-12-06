/* Bookshelf — pembaca
   Satu halaman untuk tiga format:
   - EPUB  -> epub.js (paginated, tema, ukuran huruf, kamus KBBI)
   - PDF   -> PDF.js (satu halaman pas layar)
   - CBZ   -> gambar per halaman dari server (kiri→kanan, kanan→kiri, gulir)
   Setiap mesin baca punya antarmuka sama: left(), right(), next(), prev(),
   seek(p), hash(), toc(), apply(), sehingga tombol, keyboard, dan slider
   cukup ditulis sekali. */

const R = window.Rak;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const bookId = Number(location.pathname.split("/").filter(Boolean).pop());
const DEFAULTS = { tema: "terang", ukuran: 100, huruf: "serif", spasi: "1.7", spread: "auto",
  tata: "halaman", lebar: "sedang", rata: "penuh", isi: "asli" };
let settings = R.settings(DEFAULTS);
let man = null;          // manifest buku
let engine = null;       // mesin baca aktif
let askedFinish = false; // tawaran "tandai selesai" cukup sekali per sesi
let barsTimer = null;

/* ---------------------------------------------------------------- utilitas */
function loadScript(src) {
  return new Promise((ok, fail) => {
    const s = document.createElement("script");
    s.src = src; s.onload = ok; s.onerror = () => fail(new Error(`Gagal memuat ${src}`));
    document.head.appendChild(s);
  });
}

function toast(msg, action = null, ms = 4500) {
  const t = $("toast");
  t.innerHTML = `<span>${esc(msg)}</span>` + (action ? `<button type="button">${esc(action.label)}</button>` : "");
  t.hidden = false;
  if (action) t.querySelector("button").onclick = () => { t.hidden = true; action.onClick(); };
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.hidden = true; }, ms);
}

function showBars(show = true) {
  clearTimeout(barsTimer);
  document.body.classList.toggle("bars-hidden", !show);
}
function toggleBars() {
  showBars(document.body.classList.contains("bars-hidden"));
}

function fail(msg) {
  $("stage").innerHTML = `<div class="error"><p>${esc(msg)}</p><p><a href="/?buku=${bookId}">${T("Kembali ke detail buku")}</a></p></div>`;
  $("bookTitle").textContent = T("Buku belum bisa dibuka");
}

/* ---------------------------------------------------------------- progres */
function updateProgress(persen, where, pos) {
  persen = Math.max(0, Math.min(1, persen || 0));
  $("slider").value = Math.round(persen * 1000);
  $("pct").textContent = `${Math.round(persen * 100)}%`;
  $("where").textContent = where || "";
  // pembaca layar: umumkan posisi baru (ditunda sedikit supaya tidak berisik saat menggulir)
  clearTimeout(updateProgress._sr);
  updateProgress._sr = setTimeout(() => { $("srLive").textContent = `${where || ""}, ${T("{n} persen", { n: Math.round(persen * 100) })}`; }, 600);
  R.saveProgress(bookId, pos, persen);
  paintMark();
  // mode gulir komik sudah punya kotak "akhir jilid" sendiri
  if (persen >= 0.9 && !askedFinish && R.status(bookId) !== "selesai" && engine?.mode !== "gulir") {
    askedFinish = true;
    toast(T("Hampir selesai. Tandai buku ini selesai?"), {
      label: T("Tandai selesai"),
      onClick: () => { R.setStatus(bookId, "selesai"); toast(T("Ditandai selesai ✓")); },
    }, 7000);
  }
}

/* ---------------------------------------------------------------- akhir buku */
function endActionsHTML() {
  const nx = man.berikutnya;
  const done = R.status(bookId) === "selesai";
  let html = "";
  if (nx && nx.bisa_dibaca) {
    html += `<a class="btn btn--primary" href="/baca/${nx.id}">${nx.nomor_seri != null ? T("Lanjut ke jilid {n}", { n: esc(nx.nomor_seri) }) : T("Lanjut ke jilid berikutnya")}</a>`;
  } else if (nx) {
    html += `<a class="btn btn--primary" href="/?buku=${nx.id}">${nx.nomor_seri != null ? T("Lihat jilid {n}", { n: esc(nx.nomor_seri) }) : T("Lihat jilid berikutnya")}</a>`;
  }
  html += done
    ? `<button class="btn" type="button" disabled>${T("Sudah ditandai selesai ✓")}</button>`
    : `<button class="btn${nx ? "" : " btn--primary"}" type="button" data-act="selesai">${T("Tandai selesai")}</button>`;
  html += man.seri_slug ? `<a class="btn" href="/?seri=${esc(man.seri_slug)}">${T("Lihat semua jilid")}</a>` : "";
  html += `<a class="btn" href="/">${T("Kembali ke rak")}</a>`;
  return html;
}
function wireEndActions(root) {
  root.querySelector('[data-act="selesai"]')?.addEventListener("click", (e) => {
    R.setStatus(bookId, "selesai");
    e.currentTarget.outerHTML = `<button class="btn" type="button" disabled>${T("Sudah ditandai selesai ✓")}</button>`;
  });
}
function showEnd() {
  askedFinish = true;
  $("toast").hidden = true;
  document.querySelector(".endcard__kicker").textContent = man.nomor_seri ? T("Akhir jilid") : T("Akhir buku");
  $("endTitle").textContent = T("Anda sudah sampai akhir {judul}.", { judul: man.judul });
  $("endActions").innerHTML = endActionsHTML() + `<button class="btn" type="button" data-act="tutup">${T("Tetap di sini")}</button>`;
  wireEndActions($("endActions"));
  $("endActions").querySelector('[data-act="tutup"]').onclick = hideEnd;
  $("endCard").hidden = false;
  $("endActions").querySelector(".btn")?.focus();
}
function hideEnd() { $("endCard").hidden = true; }

/* ---------------------------------------------------------------- kamus (KBBI) */
// ejaan lama (sebelum 1972) → EYD, supaya karya klasik tetap ketemu di KBBI
function ejaanBaru(w) {
  return w.toLowerCase()
    .replace(/oe/g, "u").replace(/dj/g, "j").replace(/tj/g, "c")
    .replace(/nj/g, "ny").replace(/sj/g, "sy").replace(/ch/g, "kh");
}
/* Popup teks terpilih / sorotan yang diketuk:
   - satu kata: tautan arti di KBBI Daring
   - EPUB: empat warna sorotan, catatan, salin; untuk sorotan yang sudah ada: ganti warna, ubah catatan, hapus */
let selCtx = null;     // { mode: "baru", cfi, text, contents } | { mode: "ubah", id, text }
let hlClickAt = 0;     // ketukan pada sorotan tidak dianggap ketukan balik halaman
function showSel(ctx, x, y) {
  if (engine?.terjemahan) return hideKbbi();       // teks terjemahan: tak ada KBBI, sorotan hanya untuk teks asli
  selCtx = ctx;
  const text = (ctx.text || "").trim();
  const word = text.replace(/^[^\p{L}]+|[^\p{L}-]+$/gu, "");
  const single = word && word.length <= 30 && !/\s/.test(word);
  const canHl = !!engine?.highlight && (ctx.mode === "ubah" || !!ctx.cfi);
  if (!single && !canHl) return hideKbbi();
  const head = $("kbbiHead");
  const indo = bahasaBuku() === "id";
  if (single && !indo) {
    // buku berbahasa lain: arti kata dari Wiktionary bahasa buku itu (KBBI hanya untuk bahasa Indonesia)
    $("kbbiWord").textContent = word;
    $("kbbiNote").textContent = T("Buka artinya di Wiktionary");
    $("kbbiLink").href = `https://${bahasaBuku()}.wiktionary.org/wiki/${encodeURIComponent(word.toLowerCase())}`;
  } else if (single) {
    const baru = ejaanBaru(word);
    $("kbbiWord").textContent = word;
    $("kbbiNote").textContent = baru !== word.toLowerCase() ? T("Ejaan lama · dicari sebagai “{kata}”", { kata: baru }) : T("Buka artinya di KBBI Daring");
    $("kbbiLink").href = `https://kbbi.kemdikbud.go.id/entri/${encodeURIComponent(baru)}`;
  } else {
    $("kbbiWord").textContent = ctx.mode === "ubah" ? T("Sorotan") : T("Sorot teks ini");
    $("kbbiNote").textContent = `“${text.length > 70 ? text.slice(0, 70).trim() + "…" : text}”`;
  }
  head.hidden = false;
  $("kbbiLink").hidden = !single;
  $("kbbiLink").textContent = indo ? T("Arti di KBBI ↗") : T("Arti di Wiktionary ↗");
  // pembaca berbahasa lain: terjemahkan kata/kalimat terpilih dari bahasa Indonesia ke bahasa tampilan
  const tl = $("terjemahLink");
  if (tl) {
    tl.hidden = I18n.kode === bahasaBuku();
    tl.href = `https://translate.google.com/?sl=${bahasaBuku()}&tl=${I18n.kode === "zh" ? "zh-CN" : I18n.kode}&op=translate&text=${encodeURIComponent((single && indo ? ejaanBaru(word) : text).slice(0, 500))}`;
  }
  const cur = ctx.mode === "ubah" ? (R.highlights(bookId).find((h) => h.id === ctx.id) || {}) : {};
  $("selWarna").hidden = !canHl;
  $("selWarna").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.warna === cur.warna)));
  $("selNote").hidden = !canHl;
  $("selNote").textContent = ctx.mode === "ubah" ? (cur.catatan ? T("Ubah catatan") : T("Catatan")) : T("Catatan");
  $("selDel").hidden = ctx.mode !== "ubah";
  $("selCard").hidden = !canHl;
  $("kbbiCopy").textContent = T("Salin");
  $("kbbiCopy").onclick = async () => {
    try { await navigator.clipboard.writeText(single ? word : text); $("kbbiCopy").textContent = T("Tersalin"); } catch (e) { /* abaikan */ }
  };
  const box = $("kbbi");
  box.hidden = false;
  const w = box.offsetWidth, h = box.offsetHeight;
  const left = Math.min(Math.max(8, x - w / 2), innerWidth - w - 8);
  let top = y + 10;
  if (top + h > innerHeight - 8) top = Math.max(8, y - h - 40);
  box.style.left = `${left}px`;
  box.style.top = `${top}px`;
}
function clearSelection() {
  try { selCtx?.contents?.window.getSelection().removeAllRanges(); } catch (e) { /* abaikan */ }
}
function newHighlight(warna) {
  const id = engine.highlight.add(selCtx.cfi, selCtx.text, warna);
  clearSelection();
  hideKbbi();
  return id;
}
$("selWarna").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-warna]");
  if (!b || !selCtx) return;
  if (selCtx.mode === "baru") {
    const id = newHighlight(b.dataset.warna);
    toast(T("Disorot"), { label: T("Urungkan"), onClick: () => { R.removeHighlight(id); engine.highlight.paint(); } }, 4000);
  } else {
    R.updateHighlight(selCtx.id, { warna: b.dataset.warna });
    engine.highlight.paint();
    hideKbbi();
  }
});
$("selNote").addEventListener("click", () => {
  if (!selCtx) return;
  const id = selCtx.mode === "baru" ? newHighlight("kuning") : selCtx.id;
  hideKbbi();
  openNote(id);
});
$("selDel").addEventListener("click", () => {
  if (selCtx?.mode !== "ubah") return;
  removeHighlightUndo(selCtx.id);
  hideKbbi();
});
function removeHighlightUndo(id) {
  const old = R.highlights(bookId).find((h) => h.id === id);
  R.removeHighlight(id);
  engine.highlight?.paint();
  if (old) toast(T("Sorotan dihapus"), { label: T("Urungkan"), onClick: () => { R.restoreHighlight(old); engine.highlight?.paint(); } }, 4500);
}

/* kartu kutipan: gambar 1080×1350 (kutipan, judul, penulis, sampul) untuk dibagikan ke media sosial */
async function buatKartu(teks, warna = "kuning") {
  const W = 1080, H = 1350, P = 96;
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  const AKSEN = { kuning: "#C9962B", hijau: "#3E8E5E", biru: "#2F6FB0", merah: "#C0507A" }[warna] || "#C9962B";
  g.fillStyle = "#F6EFE2"; g.fillRect(0, 0, W, H);
  g.fillStyle = AKSEN; g.fillRect(0, 0, W, 14);
  try { await document.fonts.load('400 40px "Newsreader"'); await document.fonts.load('600 34px "Newsreader"'); } catch (e) { /* abaikan */ }
  const serif = '"Newsreader", Georgia, serif';
  g.fillStyle = AKSEN; g.font = `700 200px ${serif}`; g.fillText("“", P - 10, 250);
  // ukuran huruf menyesuaikan panjang kutipan
  const bersih = teks.replace(/\s+/g, " ").trim().slice(0, 600);
  let size = bersih.length < 120 ? 56 : bersih.length < 260 ? 46 : bersih.length < 420 ? 38 : 32;
  const bungkus = (fs) => {
    g.font = `400 ${fs}px ${serif}`;
    const lines = []; let line = "";
    for (const w of bersih.split(" ")) {
      const t = line ? `${line} ${w}` : w;
      if (g.measureText(t).width > W - P * 2 && line) { lines.push(line); line = w; } else line = t;
    }
    if (line) lines.push(line);
    return lines;
  };
  let lines = bungkus(size);
  while (lines.length * size * 1.45 > H - 640 && size > 24) { size -= 2; lines = bungkus(size); }
  g.fillStyle = "#2B2620"; g.font = `400 ${size}px ${serif}`;
  let y = 330;
  for (const l of lines) { g.fillText(l, P, y); y += size * 1.45; }
  // bagian bawah: sampul + judul + penulis
  const yb = H - 300;
  g.fillStyle = "rgba(43,38,32,.15)"; g.fillRect(P, yb - 40, W - P * 2, 2);
  let xTeks = P;
  try {
    if (man.sampul) {
      const img = new Image();
      img.src = man.sampul;
      await img.decode();
      const h = 200, w = Math.round((img.width / img.height) * h);
      g.drawImage(img, P, yb, w, h);
      xTeks = P + w + 36;
    }
  } catch (e) { /* tanpa sampul */ }
  g.fillStyle = "#2B2620"; g.font = `700 44px ${serif}`;
  g.fillText(man.judul.length > 34 ? man.judul.slice(0, 33) + "…" : man.judul, xTeks, yb + 70);
  g.fillStyle = "#6B6358"; g.font = '500 32px "Figtree", system-ui, sans-serif';
  g.fillText(man.pengarang || "", xTeks, yb + 124);
  g.fillStyle = AKSEN; g.font = '700 28px "Figtree", system-ui, sans-serif';
  g.fillText("Bookshelf", xTeks, yb + 186);
  const blob = await new Promise((r) => c.toBlob(r, "image/png"));
  const nama = `kutipan-${(man.slug || bookId)}.png`;
  const file = new File([blob], nama, { type: "image/png" });
  if (navigator.canShare?.({ files: [file] }) && matchMedia("(hover: none)").matches) {
    try { await navigator.share({ files: [file], title: man.judul }); return; } catch (e) { /* dibatalkan */ }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = nama; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  toast(T("Kartu kutipan diunduh"));
}
$("selCard").addEventListener("click", () => {
  if (!selCtx) return;
  const h = selCtx.mode === "ubah" ? R.highlights(bookId).find((x) => x.id === selCtx.id) : null;
  const teks = h ? h.teks : selCtx.text;
  hideKbbi();
  buatKartu(teks, h?.warna || "kuning");
});
$("hlExport").addEventListener("click", () => {
  const md = R.exportMarkdown(man, R.highlights(bookId), R.bookmarks(bookId));
  R.download(`sorotan-${man.slug || bookId}.md`, md);
});

/* catatan sorotan */
let noteId = null;
function openNote(id) {
  const h = R.highlights(bookId).find((x) => x.id === id);
  if (!h) return;
  noteId = id;
  $("noteQuote").textContent = h.teks;
  $("noteQuote").dataset.warna = h.warna || "kuning";
  $("noteText").value = h.catatan || "";
  $("noteDlg").showModal();
  $("noteText").focus();
}
$("noteForm").addEventListener("submit", () => {
  if (!noteId) return;
  R.updateHighlight(noteId, { catatan: $("noteText").value.trim() });
  toast(T("Catatan disimpan"));
  if ($("tocPanel").open) fillHl();
});
$("noteDel").addEventListener("click", () => {
  if (!noteId) return;
  $("noteDlg").close();
  removeHighlightUndo(noteId);
  if ($("tocPanel").open) fillHl();
});

function hideKbbi() { $("kbbi").hidden = true; }

/* ---------------------------------------------------------------- tap & klik di panggung */
let lastSwipe = 0;
function handleTap(x) {
  hideKbbi();
  hideFootnote();
  if (Date.now() - lastSwipe < 500) return;            // geser sudah membalik halaman
  if (engine?.mode === "gulir") return toggleBars();
  const w = innerWidth;
  if (x < w * 0.28) engine.left();
  else if (x > w * 0.72) engine.right();
  else toggleBars();
}

/* Geser (swipe) untuk ganti halaman di layar sentuh. Geser ke kiri = halaman di kanan (berikutnya pada
   buku kiri→kanan), geser ke kanan = halaman di kiri; untuk komik kanan→kiri ini otomatis terbalik. */
let swipe0 = null;
function swipeStart(e) {
  const t = e.touches?.[0];
  swipe0 = t && e.touches.length === 1 ? { x: t.clientX, y: t.clientY, t: Date.now() } : null;
}
function swipeEnd(e, sel) {
  const t = e.changedTouches?.[0];
  if (!swipe0 || !t || !engine || engine.mode === "gulir") return;
  const dx = t.clientX - swipe0.x, dy = t.clientY - swipe0.y, dt = Date.now() - swipe0.t;
  swipe0 = null;
  if (dt > 700 || Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
  if (sel && sel.toString().trim()) return;            // sedang memilih teks
  lastSwipe = Date.now();
  hideKbbi();
  if (dx < 0) engine.right(); else engine.left();
}

/* Perkiraan waktu baca: detik per halaman dipelajari dari cara membaca sendiri (rata-rata bergerak). */
const KEC = "bookshelf-kecepatan";
const kecepatan = (() => { try { return JSON.parse(localStorage.getItem(KEC)) || {}; } catch (e) { return {}; } })();
let jejak = null;   // { hal, t }
function catatKecepatan(fmt, hal) {
  const now = Date.now();
  if (jejak && hal > jejak.hal && hal - jejak.hal <= 3) {
    if (now - jejak.t >= 2000) R.addPagesRead(hal - jejak.hal);      // statistik: halaman dibaca hari ini
    const per = (now - jejak.t) / 1000 / (hal - jejak.hal);
    if (per >= 5 && per <= 600) {
      kecepatan[fmt] = kecepatan[fmt] ? kecepatan[fmt] * 0.8 + per * 0.2 : per;
      try { localStorage.setItem(KEC, JSON.stringify(kecepatan)); } catch (e) { /* abaikan */ }
    }
  }
  jejak = { hal, t: now };
}
function lamaBaca(fmt, halaman) {
  const per = kecepatan[fmt] || (fmt === "epub" ? 75 : 60);   // ±1.200 huruf/menit
  const mnt = Math.round((halaman * per) / 60);
  if (halaman <= 0) return "";
  if (mnt < 1) return T("< 1 mnt");
  if (mnt < 60) return T("±{n} mnt", { n: mnt });
  const j = Math.floor(mnt / 60), m = mnt % 60;
  return m ? T("±{j} j {m} mnt", { j, m }) : T("±{n} j", { n: j });
}
function tulisEta(teks, judul = "") {
  $("eta").textContent = teks;
  $("eta").title = judul;
}

/* Catatan kaki: muncul di tempat, tidak melompat ke akhir bab. */
function showFootnote(html, x, y) {
  $("fnText").innerHTML = html;
  const box = $("fnPop");
  box.hidden = false;
  const w = box.offsetWidth, h = box.offsetHeight;
  box.style.left = `${Math.min(Math.max(8, x - w / 2), innerWidth - w - 8)}px`;
  let top = y + 12;
  if (top + h > innerHeight - 8) top = Math.max(8, y - h - 24);
  box.style.top = `${top}px`;
  $("fnClose").focus({ preventScroll: true });
}
function hideFootnote() { $("fnPop").hidden = true; }
$("fnClose").onclick = hideFootnote;

/* Lipat teks untuk pencarian: huruf kecil, tanpa diakritik, panjangnya tetap sama (per karakter). */
const lipat = (t) => Array.from(t, (ch) => ch.normalize("NFD")[0].toLowerCase()).join("");
// ejaan lama (sebelum 1972) <-> EYD, supaya "uang" juga menemukan "oewang"
const KE_LAMA = { ny: "nj", sy: "sj", kh: "ch", c: "tj", j: "dj", y: "j", u: "oe" };
const KE_BARU = { oe: "u", dj: "j", tj: "c", nj: "ny", sj: "sy", ch: "kh", j: "y" };
function variasiEjaan(q) {
  const lama = q.replace(/ny|sy|kh|c|j|y|u/g, (m) => KE_LAMA[m]);
  const baru = q.replace(/oe|dj|tj|nj|sj|ch|j/g, (m) => KE_BARU[m]);
  return [...new Set([q, lama, baru])];
}

/* ================================================================= EPUB */
async function epubEngine(start) {
  await loadScript("/static/vendor/jszip.min.js");
  await loadScript("/static/vendor/epub.min.js");
  const buf = await (await fetch(man.berkas)).arrayBuffer();
  const terjemah = await siapkanTerjemahan();
  const book = window.ePub(buf);
  // Mode terjemahan: setiap bab diterjemahkan tepat sebelum ditampilkan. Salinan kedua tanpa terjemahan
  // dipakai untuk menghitung halaman & nomor halaman daftar isi, supaya hitungannya tetap dari teks asli
  // (sama untuk semua pembaca) dan tidak seluruh buku ikut diterjemahkan hanya untuk dihitung.
  const asli = terjemah ? window.ePub(buf.slice(0)) : book;
  if (terjemah) {
    book.spine.hooks.content.register(async (doc) => {
      const st = statusTerjemah();
      try { await TerjemahIsi.dokumen(doc); } finally { st(); }
    });
  }
  const stage = $("stage");
  stage.innerHTML = `<div id="epubView"></div>`;
  const rendition = book.renderTo("epubView", {
    width: "100%", height: "100%", flow: settings.tata === "gulir" ? "scrolled-doc" : "paginated",
    spread: "none",   // novel: satu halaman di tengah
    allowScriptedContent: false,
  });
  const HL = { kuning: "#F2C94C", hijau: "#6FCF97", biru: "#56A8F5", merah: "#F28BB0" };
  const painted = new Map();               // id sorotan -> cfi yang sedang tergambar
  let hlStarted = false;

  // Latar halaman ditulis eksplisit (bukan transparan): kalau color-scheme iframe berbeda
  // dengan halaman induk, Chrome mengecat iframe dengan latar putih buram, sehingga
  // tema gelap menjadi teks terang di atas kertas putih.
  const COLORS = {
    terang: { bg: "#FBF8F1", color: "#2B2620", link: "#2F5D50", sel: "#F1D27A", scheme: "light" },
    sepia: { bg: "#F2E6CF", color: "#4A3B2A", link: "#7A4E2D", sel: "#E5C58A", scheme: "light" },
    gelap: { bg: "#151816", color: "#DCDFD8", link: "#7FB8A4", sel: "#5E5228", scheme: "dark" },
  };
  for (const [name, c] of Object.entries(COLORS)) {
    rendition.themes.register(name, {
      html: { background: `${c.bg} !important`, "color-scheme": c.scheme },
      body: { background: `${c.bg} !important`, color: `${c.color} !important` },
      "a, a:visited": { color: `${c.link} !important` },
      "::selection": { background: c.sel },
      // novel: paragraf rata kiri-kanan (judul bab dan teks yang memang diatur ke tengah tetap ke tengah)
      "p, li, dd, blockquote": { "text-align": "justify", "-webkit-hyphens": "auto", hyphens: "auto" },
      "p[style*='center'], .bs-judul p, .bs-bab, h1, h2, h3": { "text-align": "center" },
      // kotak dengan warna latar bawaan buku (mis. kotak lisensi Wikisumber) ikut tema
      "[style*='background']": { "background-color": "transparent !important", color: "inherit !important" },
      // gambar tinta hitam di atas latar transparan (judul, logo penerbit) dibalik jadi terang di tema gelap
      ".bs-tinta": { filter: name === "gelap" ? "invert(.86)" : "none" },
    });
  }
  // perataan & catatan kaki di setiap bab yang dimuat
  rendition.hooks.content.register((contents) => {
    pasangRata(contents);
    const doc = contents.document;
    for (const img of doc.querySelectorAll("img, svg image")) {
      const jenis = img.getAttribute("epub:type") || img.getAttributeNS("http://www.idpf.org/2007/ops", "type") || "";
      if (/black-on-transparent/.test(jenis)) img.classList.add("bs-tinta");
    }
    doc.addEventListener("click", (e) => {
      const a = e.target.closest?.("a[href]");
      if (!a) return;
      const href = a.getAttribute("href") || "";
      const id = href.startsWith("#") ? decodeURIComponent(href.slice(1)) : null;
      const noteref = a.closest("sup") || /noteref/.test(a.getAttribute("epub:type") || a.getAttribute("role") || "") || /cite_note|fn|footnote/i.test(href);
      const target = id && doc.getElementById(id);
      if (!noteref || !target) return;
      e.preventDefault();
      e.stopPropagation();
      hlClickAt = Date.now();                           // jangan dianggap ketukan balik halaman
      const isi = target.cloneNode(true);
      isi.querySelectorAll(".mw-cite-backlink, a[href^='#cite_ref']").forEach((x) => x.remove());
      const teks = isi.textContent.replace(/^[\s↑^]+/, "").trim();
      const r = a.getBoundingClientRect(), fr = contents.window.frameElement.getBoundingClientRect();
      showFootnote(esc(teks || "(catatan kosong)"), fr.left + r.left + r.width / 2, fr.top + r.bottom);
    }, true);
  });
  // huruf web juga dimuat di dalam iframe buku
  rendition.hooks.content.register((contents) => {
    contents.addStylesheet(`${location.origin}/static/fonts/fonts.css`);
  });

  const apply = () => {
    // epub.js menambah lembar gaya per tema dan tidak membuang yang lama. Kalau tema yang pernah dipakai
    // dipilih lagi, lembarnya yang lama (posisinya lebih awal) kalah oleh tema sesudahnya, jadi tema
    // sebelumnya "terbawa" (mis. Gelap -> Sepia -> Gelap tetap sepia). Buang dulu lembar tema lain.
    for (const c of rendition.getContents()) {
      for (const nama of Object.keys(COLORS)) {
        if (nama !== settings.tema) c.document?.getElementById(`epubjs-inserted-css-${nama}`)?.remove();
      }
    }
    rendition.themes.select(settings.tema);
    rendition.themes.fontSize(`${settings.ukuran}%`);
    rendition.themes.override("font-family", settings.huruf === "sans"
      ? '"Figtree", system-ui, sans-serif' : '"Literata", Georgia, serif', true);
    rendition.themes.override("line-height", settings.spasi, true);
    if (hlStarted) paintHighlights();      // warna sorotan menyesuaikan tema
    rendition.getContents().forEach(pasangRata);
    const lebarLama = document.body.dataset.lebar;
    document.body.dataset.lebar = settings.lebar;
    const flow = settings.tata === "gulir" ? "scrolled-doc" : "paginated";
    if (rendition.settings.flow !== flow) {
      rendition.flow(flow);
      if (cur) rendition.display(cur.start.cfi);
    } else if (lebarLama && lebarLama !== settings.lebar && cur) {
      requestAnimationFrame(() => { rendition.resize(); rendition.display(cur.start.cfi); });
    }
  };
  /* perataan teks: gaya kecil di setiap dokumen bab (judul & teks yang memang di tengah tetap di tengah) */
  function pasangRata(contents) {
    const doc = contents.document;
    if (!doc?.head) return;
    let st = doc.getElementById("bs-rata");
    if (!st) { st = doc.createElement("style"); st.id = "bs-rata"; doc.head.appendChild(st); }
    const rata = settings.rata === "kiri" ? "left" : "justify";
    st.textContent = `p, li, dd, blockquote { text-align: ${rata} !important; }
      p[style*="center"], .bs-judul p, .bs-bab, .bs-catatan-kaki h2 { text-align: center !important; }
      .bs-catatan-kaki h2 { text-align: left !important; }`;
  }
  apply();

  const nav = await book.loaded.navigation;
  const tocFlat = [];
  (function walk(items, depth) {
    for (const it of items) { tocFlat.push({ label: it.label.trim(), href: it.href, depth }); walk(it.subitems || [], depth + 1); }
  })(nav.toc, 0);
  if (terjemah) {         // judul bab di daftar isi ikut diterjemahkan (di belakang layar)
    Promise.all(tocFlat.map(async (t) => { t.label = (await TerjemahIsi.teks(t.label)).trim(); }))
      .then(() => { if ($("tocPanel").open) fillToc(); });
  }
  const baseHref = (h) => (h || "").split("#")[0].split("/").pop();
  const chapterOf = (href) => tocFlat.find((t) => baseHref(t.href) === baseHref(href));

  let cur = null;
  let locReady = false;

  /* Halaman EPUB: buku EPUB tidak punya nomor halaman tetap (teksnya mengalir mengikuti layar
     dan ukuran huruf), jadi buku dibagi menjadi "halaman" sepanjang ±HURUF_PER_HALAMAN huruf,
     kira-kira satu halaman buku cetak. Nomornya sama di layar mana pun. */
  const HURUF_PER_HALAMAN = 1500;
  const lokKey = `bookshelf-lokasi-${bookId}-${man.berkas}-${HURUF_PER_HALAMAN}`;
  let pages = 0;
  const pageOfCfi = (cfi) => Math.min(pages, Math.max(1, book.locations.locationFromCfi(cfi) + 1));
  const hrefPage = new Map();
  const sectionOf = (base) => asli.spine.get(base) || asli.spine.spineItems.find((s) => baseHref(s.href) === baseHref(base));
  async function pageOfHref(href, from) {
    let [base, frag] = String(href).split("#");
    if (!base && from) base = from;                       // tautan "#anchor" di dokumen yang sama
    const key = `${baseHref(base)}#${frag || ""}`;
    if (hrefPage.has(key)) return hrefPage.get(key);
    const sec = sectionOf(base);
    if (!sec) return null;
    let page = null;
    try {
      const root = await sec.load(asli.load.bind(asli));     // elemen <html> bagian itu
      const doc = sec.document || root.ownerDocument;
      const el = (frag && doc.getElementById(frag)) || doc.body?.firstElementChild || doc.body;
      page = el ? pageOfCfi(sec.cfiFromElement(el)) : null;
    } catch (e) { page = null; }
    hrefPage.set(key, page);
    return page;
  }
  const isTocTarget = (href, from) => {
    const [base, frag] = String(href).split("#");
    const b = baseHref(base || from);
    return tocFlat.some((t) => { const [tb, tf] = t.href.split("#"); return baseHref(tb) === b && (tf || "") === (frag || ""); });
  };
  // daftar isi di dalam buku (mis. halaman "Daftar Isi" Wikisumber) diberi nomor halaman
  async function markToc(contents) {
    if (!locReady) return;
    const doc = contents.document;
    if (!doc || doc.querySelector(".bs-hal")) return;
    const from = contents.section?.href || "";
    const links = [...doc.querySelectorAll("a[href]")].filter((a) => {
      const h = a.getAttribute("href");
      return h && !/^[a-z][a-z0-9+.-]*:/i.test(h) && isTocTarget(h, from);
    });
    if (links.length < 2) return;                         // bukan halaman daftar isi
    for (const a of links) {
      const page = await pageOfHref(a.getAttribute("href"), from);
      if (!page) continue;
      const host = a.closest("li, p, td, dd, div") || a.parentElement;
      if (host.querySelector(":scope > .bs-hal")) continue;
      const span = doc.createElement("span");
      span.className = "bs-hal";
      span.textContent = page;
      span.setAttribute("style", "float:right; margin-left:1em; opacity:.7; font-variant-numeric:tabular-nums;");
      host.insertBefore(span, host.firstChild);
    }
  }
  rendition.hooks.content.register((contents) => markToc(contents));
  // bab yang sedang dibaca: entri daftar isi terakhir yang halamannya sudah dilewati
  // (penting untuk buku yang beberapa babnya ada dalam satu berkas)
  const currentEntry = (loc) => {
    const base = chapterOf(loc.start.href);
    if (!locReady || !pages) return base;
    const p = pageOfCfi(loc.start.cfi);
    let best = null;
    for (const t of tocFlat) if (t.page && t.page <= p && baseHref(t.href) === baseHref(loc.start.href)) best = t;
    return best || base;
  };
  const whereText = (loc) => {
    const ch = currentEntry(loc);
    const label = ch ? ch.label : T("Bagian {n}", { n: loc.start.index + 1 });
    return locReady && pages ? `${T("hal. {hal} dari {n}", { hal: pageOfCfi(loc.start.cfi), n: pages })} · ${label}` : label;
  };

  rendition.on("relocated", (loc) => {
    cur = loc;
    const spineN = book.spine.length || 1;
    const p = locReady ? book.locations.percentageFromCfi(loc.start.cfi) : loc.start.index / spineN;
    updateProgress(loc.atEnd ? 1 : p, whereText(loc), loc.start.cfi);
    if (location.hash) history.replaceState(null, "", location.pathname);
    perbaruiEta(loc);
    if (tts.aktif && !tts.bicara) bacakanHalaman();
  });
  function perbaruiEta(loc) {
    if (!locReady || !pages) return tulisEta("");
    const hal = pageOfCfi(loc.start.cfi);
    catatKecepatan("epub", hal);
    const nextCh = tocFlat.map((t) => t.page).filter((pg) => pg && pg > hal).sort((a, b) => a - b)[0] || pages + 1;
    const sisaBab = nextCh - hal, sisaBuku = pages - hal + 1;
    tulisEta(T("{waktu} lagi di bab ini", { waktu: lamaBaca("epub", sisaBab) }), T("Sisa buku: {waktu}", { waktu: lamaBaca("epub", sisaBuku) }));
  }

  // ketuk sekali = pindah halaman / tampilkan bilah; ketuk dua kali = pilih kata.
  // Tindakan ketuk ditunda sebentar supaya ketuk-dua-kali tidak ikut membalik halaman.
  let tapTimer = null;
  rendition.on("click", (e) => {
    clearTimeout(tapTimer);
    if (e.detail > 1) return;
    const x = e.view.frameElement.getBoundingClientRect().left + e.clientX;
    tapTimer = setTimeout(() => {
      const sel = e.view.getSelection();
      if (sel && sel.toString().trim()) return;
      if (Date.now() - hlClickAt < 600) return;          // ketukan pada sorotan membuka menunya
      handleTap(x);
    }, 260);
  });
  rendition.on("keyup", onKey);
  rendition.on("touchstart", swipeStart);
  rendition.on("touchend", (e) => swipeEnd(e, e.view?.getSelection?.()));
  rendition.on("selected", (cfiRange, contents) => {
    const sel = contents.window.getSelection();
    const text = sel.toString().trim();
    if (!text) return;
    const r = sel.getRangeAt(0).getBoundingClientRect();
    const fr = contents.window.frameElement.getBoundingClientRect();
    showSel({ mode: "baru", cfi: cfiRange, text, contents }, fr.left + r.left + r.width / 2, fr.top + r.bottom);
  });

  /* ---- sorotan ---- */
  function paintHighlights() {
    if (terjemah) return;                  // posisi sorotan mengacu ke teks asli
    hlStarted = true;
    for (const cfi of painted.values()) { try { rendition.annotations.remove(cfi, "highlight"); } catch (e) { /* abaikan */ } }
    painted.clear();
    const dark = settings.tema === "gelap";
    for (const h of R.highlights(bookId)) {
      try {
        rendition.annotations.highlight(h.cfi, { id: h.id }, (e) => onHighlightClick(h.id, e), `bs-hl-${h.warna}`, {
          fill: HL[h.warna] || HL.kuning, "fill-opacity": dark ? "0.35" : "0.45", "mix-blend-mode": dark ? "normal" : "multiply",
        });
        painted.set(h.id, h.cfi);
      } catch (e) { console.warn("sorotan", e); /* cfi tidak cocok dengan berkas ini (mis. berkas diganti) */ }
    }
  }
  function onHighlightClick(id, e) {
    hlClickAt = Date.now();
    clearTimeout(tapTimer);
    const h = R.highlights(bookId).find((x) => x.id === id);
    if (!h) return;
    let x = e?.clientX ?? innerWidth / 2, y = e?.clientY ?? innerHeight / 2;
    const fe = e?.view?.frameElement;
    if (fe) { const fr = fe.getBoundingClientRect(); x += fr.left; y += fr.top; }
    showSel({ mode: "ubah", id, text: h.teks }, x, y);
  }
  const persenOf = (cfi) => (locReady ? book.locations.percentageFromCfi(cfi) : (cur?.start.percentage || 0));

  // posisi awal: #bab-n dari tautan bagikan > posisi tersimpan > awal buku
  let target = start;
  const m = location.hash.match(/^#bab-(\d+)$/);
  await book.ready;
  if (m) target = book.spine.get(Number(m[1]) - 1)?.href;
  try {
    await rendition.display(target || undefined);
  } catch (e) {
    // posisi tersimpan tidak cocok lagi dengan berkasnya (mis. berkas buku diganti edisi lain): mulai dari awal
    if (!target) throw e;
    await rendition.display();
  }
  paintHighlights();

  // lokasi untuk persentase dihitung di belakang layar
  (async () => {
    let saved = null;
    try { saved = localStorage.getItem(lokKey); } catch (e) { /* abaikan */ }
    if (!saved) {             // pembaca lain mungkin sudah menghitungnya
      try {
        const r = await fetch(`/api/books/${bookId}/lokasi?n=${HURUF_PER_HALAMAN}`);
        if (r.status === 200) saved = await r.text();
      } catch (e) { /* offline */ }
    }
    if (saved) { try { book.locations.load(saved); } catch (e) { saved = null; } }
    if (!saved || !book.locations.length()) {
      await asli.ready;
      await asli.locations.generate(HURUF_PER_HALAMAN);
      const data = asli.locations.save();
      if (asli !== book) book.locations.load(data);
      fetch(`/api/books/${bookId}/lokasi?n=${HURUF_PER_HALAMAN}`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: data,
      }).catch(() => {});
      saved = data;
    }
    try { localStorage.setItem(lokKey, saved); } catch (e) { /* abaikan */ }
    pages = book.locations.length();
    locReady = true;
    if (cur) updateProgress(cur.atEnd ? 1 : book.locations.percentageFromCfi(cur.start.cfi), whereText(cur), cur.start.cfi);
    for (const t of tocFlat) t.page = await pageOfHref(t.href);
    if (cur) perbaruiEta(cur);
    rendition.getContents().forEach((c) => markToc(c));
    if ($("tocPanel").open) fillToc();
  })();

  window.addEventListener("resize", () => { if (cur) rendition.display(cur.start.cfi); });

  const next = () => (cur && cur.atEnd ? showEnd() : rendition.next());
  const prev = () => rendition.prev();

  /* ---- cari di dalam buku: tiap bab dimuat, teksnya dilipat (huruf kecil, tanpa diakritik), lalu
     setiap kemunculan kueri (dan variasi ejaan lamanya) dijadikan CFI supaya bisa dibuka & disorot ---- */
  let cariTanda = null;
  async function cari(q, onProgress) {
    const varian = variasiEjaan(lipat(q.trim()));
    const hasil = [];
    const items = book.spine.spineItems;
    for (let i = 0; i < items.length && hasil.length < 300; i++) {
      const item = items[i];
      try {
        await item.load(book.load.bind(book));
        const doc = item.document;
        const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT);
        const bab = (chapterOf(item.href) || {}).label || "";
        for (let node = walker.nextNode(); node && hasil.length < 300; node = walker.nextNode()) {
          const raw = node.textContent;
          if (raw.length < 2) continue;
          const low = lipat(raw);
          for (const v of varian) {
            if (!v) continue;
            for (let at = low.indexOf(v); at !== -1 && hasil.length < 300; at = low.indexOf(v, at + v.length)) {
              const range = doc.createRange();
              range.setStart(node, at);
              range.setEnd(node, at + v.length);
              const a = Math.max(0, at - 50), b = Math.min(raw.length, at + v.length + 60);
              hasil.push({
                cfi: item.cfiFromRange(range), bab, spine: i, at,
                sebelum: (a > 0 ? "…" : "") + raw.slice(a, at), cocok: raw.slice(at, at + v.length),
                sesudah: raw.slice(at + v.length, b) + (b < raw.length ? "…" : ""), ejaanLama: v !== varian[0],
              });
            }
          }
        }
      } catch (e) { /* bab rusak: lewati */ }
      onProgress?.(i + 1, items.length, hasil.length);
    }
    hasil.sort((x, y) => x.spine - y.spine);
    for (const h of hasil) h.halaman = locReady ? pageOfCfi(h.cfi) : null;
    return hasil;
  }
  function bukaHasil(h) {
    if (cariTanda) { try { rendition.annotations.remove(cariTanda, "underline"); } catch (e) { /* abaikan */ } }
    cariTanda = h.cfi;
    return rendition.display(h.cfi).then(() => {
      try {
        rendition.annotations.underline(h.cfi, {}, null, "bs-cari", { stroke: "#D9822B", "stroke-width": "3", "stroke-opacity": "0.9" });
      } catch (e) { /* abaikan */ }
    });
  }

  /* ---- teks yang sedang tampil, untuk dibacakan ---- */
  function teksLayar() {
    if (!cur) return "";
    try {
      const c = rendition.getContents().find((x) => x.sectionIndex === cur.start.index) || rendition.getContents()[0];
      const a = c.range(cur.start.cfi), b = c.range(cur.end.cfi);
      const r = c.document.createRange();
      r.setStart(a.startContainer, a.startOffset);
      r.setEnd(b.endContainer, b.endOffset);
      return r.toString();
    } catch (e) { return ""; }
  }

  return {
    left: prev, right: next, next, prev, apply,
    get mode() { return settings.tata === "gulir" ? "gulir" : undefined; },
    cari: terjemah ? undefined : cari, bukaHasil, teksLayar,
    terjemahan: terjemah,
    get diAkhir() { return !!cur?.atEnd; },
    seek(p) {
      if (locReady) rendition.display(book.locations.cfiFromPercentage(p));
      else rendition.display(book.spine.get(Math.min(book.spine.length - 1, Math.floor(p * book.spine.length)))?.href);
    },
    restart() { return rendition.display(book.spine.get(0).href); },
    hash() { return cur ? `#bab-${cur.start.index + 1}` : ""; },
    here() {
      if (!cur) return null;
      const ch = currentEntry(cur);
      return { pos: cur.start.cfi, persen: persenOf(cur.start.cfi), halaman: locReady ? pageOfCfi(cur.start.cfi) : null,
               label: ch ? ch.label : T("Bagian {n}", { n: cur.start.index + 1 }) };
    },
    isHere(pos) {
      if (!cur || !pos) return false;
      try {
        const C = new window.ePub.CFI();
        return C.compare(pos, cur.start.cfi) >= 0 && C.compare(pos, cur.end.cfi) <= 0;
      } catch (e) { return pos === cur.start.cfi; }
    },
    goto(pos) { return rendition.display(pos); },
    pageOf(pos) { try { return locReady ? pageOfCfi(pos) : null; } catch (e) { return null; } },
    highlight: terjemah ? undefined : {
      add(cfi, teks, warna) {
        const id = R.addHighlight({ buku: bookId, cfi, teks: teks.slice(0, 2000), warna, catatan: "",
                                    urut: persenOf(cfi), halaman: locReady && cur ? pageOfCfi(cur.start.cfi) : null, bab: (currentEntry(cur) || {}).label || "" });
        paintHighlights();
        return id;
      },
      paint: paintHighlights,
    },
    shareLabel: T("Tautan bab disalin"),
    toc() {
      const here = cur && currentEntry(cur);
      return tocFlat.map((t) => ({ label: t.label, sub: t.depth > 0, page: t.page, current: t === here, go: () => rendition.display(t.href) }));
    },
  };
}

/* ================================================================= PDF */
async function pdfEngine(start) {
  const pdfjs = await import("/static/vendor/pdfjs/pdf.min.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = "/static/vendor/pdfjs/pdf.worker.min.mjs";
  // satu permintaan utuh (tanpa range) supaya berkasnya bisa disimpan untuk dibaca offline
  const doc = await pdfjs.getDocument({ url: man.berkas, disableRange: true, disableStream: true }).promise;
  const n = doc.numPages;
  const stage = $("stage");
  stage.innerHTML = `<div class="pdfwrap" id="pdfwrap"><canvas id="pdfCanvas"></canvas></div>`;
  const canvas = $("pdfCanvas");
  const m = location.hash.match(/^#hal-(\d+)$/);
  let page = Math.min(n, Math.max(1, Number(m ? m[1] : start) || 1));
  let task = null;

  async function render() {
    const p = await doc.getPage(page);
    const base = p.getViewport({ scale: 1 });
    const W = stage.clientWidth - 24, H = stage.clientHeight - 24;
    const fit = Math.min(W / base.width, H / base.height);
    const scale = W < 600 ? W / base.width : fit;   // ponsel: pas lebar
    const dpr = window.devicePixelRatio || 1;
    const vp = p.getViewport({ scale: scale * dpr });
    canvas.width = Math.floor(vp.width); canvas.height = Math.floor(vp.height);
    canvas.style.width = `${Math.floor(vp.width / dpr)}px`;
    canvas.style.height = `${Math.floor(vp.height / dpr)}px`;
    if (task) task.cancel();
    task = p.render({ canvasContext: canvas.getContext("2d"), viewport: vp });
    try { await task.promise; } catch (e) { /* dibatalkan karena pindah halaman */ }
    $("pdfwrap").scrollTop = 0;
    updateProgress(n > 1 ? (page - 1) / (n - 1) : 1, T("Halaman {hal} dari {n}", { hal: page, n }), page);
    catatKecepatan("pdf", page);
    const nextCh = outline.map((o) => o.page).filter((pg) => pg > page).sort((a, b) => a - b)[0];
    tulisEta(nextCh ? T("{waktu} lagi di bab ini", { waktu: lamaBaca("pdf", nextCh - page) }) : T("{waktu} lagi", { waktu: lamaBaca("pdf", n - page + 1) }),
      T("Sisa buku: {waktu}", { waktu: lamaBaca("pdf", n - page + 1) }));
  }

  // daftar isi dari outline PDF bila ada; kalau tidak, daftar halaman
  let outline = [];
  try {
    for (const it of (await doc.getOutline()) || []) {
      let dest = typeof it.dest === "string" ? await doc.getDestination(it.dest) : it.dest;
      if (dest) outline.push({ label: it.title, page: (await doc.getPageIndex(dest[0])) + 1 });
    }
  } catch (e) { outline = []; }

  stage.addEventListener("click", (e) => handleTap(e.clientX));
  stage.addEventListener("touchstart", swipeStart, { passive: true });
  stage.addEventListener("touchend", (e) => swipeEnd(e), { passive: true });
  window.addEventListener("resize", () => render());

  // cari teks di PDF (lapisan teks dari PDF.js); hasilnya membuka halamannya
  async function cari(q, onProgress) {
    const varian = variasiEjaan(lipat(q.trim()));
    const hasil = [];
    for (let i = 1; i <= n && hasil.length < 300; i++) {
      try {
        const tc = await (await doc.getPage(i)).getTextContent();
        const raw = tc.items.map((it) => it.str).join(" ").replace(/\s+/g, " ");
        const low = lipat(raw);
        for (const v of varian) {
          for (let at = low.indexOf(v); v && at !== -1 && hasil.length < 300; at = low.indexOf(v, at + v.length)) {
            const a = Math.max(0, at - 50), b = Math.min(raw.length, at + v.length + 60);
            hasil.push({ halaman: i, bab: "", sebelum: (a > 0 ? "…" : "") + raw.slice(a, at), cocok: raw.slice(at, at + v.length),
                         sesudah: raw.slice(at + v.length, b) + (b < raw.length ? "…" : ""), ejaanLama: v !== varian[0], at });
          }
        }
      } catch (e) { /* halaman tanpa teks */ }
      onProgress?.(i, n, hasil.length);
    }
    let ch = null;
    for (const h of hasil) { ch = null; for (const o of outline) if (o.page <= h.halaman) ch = o; h.bab = ch ? ch.label : ""; }
    return hasil.sort((x, y) => x.halaman - y.halaman || x.at - y.at);
  }
  await render();

  const go = (p) => { page = Math.min(n, Math.max(1, p)); render(); };
  const next = () => (page < n ? go(page + 1) : showEnd());
  const prev = () => go(page - 1);
  return {
    left: prev, right: next, next, prev, apply() {},
    cari, bukaHasil(h) { go(h.halaman); },
    seek(p) { go(1 + Math.round(p * (n - 1))); },
    restart() { go(1); },
    hash() { return `#hal-${page}`; },
    here() {
      let ch = null;
      for (const o of outline) if (o.page <= page) ch = o;
      return { pos: page, persen: n > 1 ? (page - 1) / (n - 1) : 1, halaman: page, label: ch ? ch.label : `Halaman ${page}` };
    },
    isHere(pos) { return Number(pos) === page; },
    goto(pos) { go(Number(pos)); },
    pageOf(pos) { return Number(pos); },
    shareLabel: T("Tautan halaman disalin"),
    toc() {
      if (outline.length) {
        let here = null;
        for (const o of outline) if (o.page <= page) here = o;
        return outline.map((o) => ({ label: o.title || o.label, page: o.page, current: o === here, go: () => go(o.page) }));
      }
      return Array.from({ length: n }, (_, i) => ({ label: i === 0 ? T("Sampul") : T("Halaman"), page: i + 1, current: i + 1 === page, go: () => go(i + 1) }));
    },
  };
}

/* ================================================================= KOMIK (CBZ) */
async function comicEngine(start) {
  const N = man.halaman;
  const stage = $("stage");
  let mode = R.direction(bookId, man.arah_baca || "ltr");
  // Komik dua arah punya susunan panel untuk kiri→kanan dan kanan→kiri.
  // Mode gulir memakai susunan aslinya (webtoon/gulir dianggap kiri→kanan).
  const layoutOf = (mo) => (mo === "gulir" ? (man.arah_baca === "rtl" ? "rtl" : "ltr") : mo);
  const pagesFor = (mo) => (man.tata_letak ? man.tata_letak[layoutOf(mo)] : man.gambar);
  const src = (p) => pagesFor(mode)[p - 1];
  const m = location.hash.match(/^#hal-(\d+)$/);
  let page = Math.min(N, Math.max(1, Number(m ? m[1] : start) || 1));
  let views = [];
  let v = 0;
  let observer = null;

  const isDouble = () => settings.spread !== "satu" && stage.clientWidth > stage.clientHeight && stage.clientWidth >= 900;

  function buildViews() {
    views = [];
    if (isDouble()) {
      views.push([1]);                          // sampul berdiri sendiri
      for (let p = 2; p <= N; p += 2) views.push(p + 1 <= N ? [p, p + 1] : [p]);
    } else {
      for (let p = 1; p <= N; p++) views.push([p]);
    }
    v = Math.max(0, views.findIndex((pages) => pages.includes(page)));
  }

  function preload(i) {
    for (const p of views[i] || []) { const im = new Image(); im.src = src(p); }
  }

  function paint() {
    const pages = views[v];
    page = pages[0];
    const shown = mode === "rtl" ? [...pages].reverse() : pages;   // kanan→kiri: halaman kecil di kanan
    const div = document.createElement("div");
    div.className = "comic" + (pages.length > 1 ? " spread" : "");
    div.innerHTML = shown.map((p) => `<img src="${src(p)}" alt="${T("Halaman {n}", { n: p })}" draggable="false">`).join("");
    stage.replaceChildren(div);
    preload(v + 1); preload(v - 1);
    const label = pages.length > 1 ? T("Halaman {a}–{b} dari {n}", { a: pages[0], b: pages[1], n: N }) : T("Halaman {hal} dari {n}", { hal: pages[0], n: N });
    updateProgress(views.length > 1 ? v / (views.length - 1) : 1, label, page);
    catatKecepatan("cbz", pages[pages.length - 1]);
  }

  function paintScroll() {
    observer?.disconnect();
    const div = document.createElement("div");
    div.className = "scroll";
    div.innerHTML = pagesFor(mode).map((u, i) =>
      `<img src="${u}" alt="${T("Halaman {n}", { n: i + 1 })}" data-p="${i + 1}" loading="lazy" decoding="async">`).join("")
      + `<div class="endcard__box" style="margin:32px auto 80px;width:min(420px,calc(100% - 24px))"><p class="endcard__kicker">${T("Akhir jilid")}</p>
         <h2>${esc(man.judul)}</h2><div class="endcard__actions">${endActionsHTML()}</div></div>`;
    stage.replaceChildren(div);
    wireEndActions(div);
    const imgs = [...div.querySelectorAll("img")];
    requestAnimationFrame(() => imgs[page - 1]?.scrollIntoView({ block: "start" }));
    observer = new IntersectionObserver((entries) => {
      for (const en of entries) if (en.isIntersecting) page = Number(en.target.dataset.p);
    }, { root: div, threshold: 0.5 });
    imgs.forEach((im) => observer.observe(im));
    div.addEventListener("scroll", () => {
      const p = div.scrollTop / Math.max(1, div.scrollHeight - div.clientHeight);
      updateProgress(p, T("Halaman {hal} dari {n}", { hal: page, n: N }), page);
    }, { passive: true });
    div.addEventListener("click", () => { hideKbbi(); toggleBars(); });
    updateProgress((page - 1) / Math.max(1, N - 1), T("Halaman {hal} dari {n}", { hal: page, n: N }), page);
  }

  function render() {
    document.body.classList.toggle("mode-gulir", mode === "gulir");
    $("slider").classList.toggle("rtl", mode === "rtl");
    const asli = man.arah_baca === "rtl" ? T("Aslinya dibaca dari kanan ke kiri.") : man.arah_baca === "gulir" ? T("Aslinya dibaca dengan digulir ke bawah.") : T("Aslinya dibaca dari kiri ke kanan.");
    $("arahHint").textContent = `${asli} ${man.tata_letak
      ? T("Susunan panel ikut berubah sesuai arah yang dipilih.")
      : T("Komik ini hanya punya satu susunan panel, jadi pilihan arah hanya mengubah urutan halaman.")}`;
    if (mode === "gulir") return paintScroll();
    observer?.disconnect();
    buildViews();
    paint();
  }

  stage.addEventListener("click", (e) => {
    if (mode === "gulir" || stage.querySelector(".comic.zoomed")) return;
    handleTap(e.clientX);
  });
  stage.addEventListener("touchstart", (e) => { if (!stage.querySelector(".comic.zoomed")) swipeStart(e); }, { passive: true });
  stage.addEventListener("touchend", (e) => { if (!stage.querySelector(".comic.zoomed")) swipeEnd(e); }, { passive: true });
  stage.addEventListener("dblclick", (e) => {
    if (mode === "gulir") return;
    const c = stage.querySelector(".comic");
    if (!c) return;
    const zoom = !c.classList.contains("zoomed");
    c.classList.toggle("zoomed", zoom);
    if (zoom) {
      const r = c.getBoundingClientRect();
      c.scrollTo({ left: (e.clientX / r.width) * (c.scrollWidth - r.width), top: (e.clientY / r.height) * (c.scrollHeight - r.height) });
    }
  });
  let resizeT;
  window.addEventListener("resize", () => {
    clearTimeout(resizeT);
    resizeT = setTimeout(() => { if (mode !== "gulir") render(); }, 150);
  });

  render();

  const go = (i) => { v = Math.max(0, Math.min(views.length - 1, i)); paint(); };
  const next = () => {
    if (mode === "gulir") return;
    if (v < views.length - 1) go(v + 1); else showEnd();
  };
  const prev = () => { if (mode !== "gulir") go(v - 1); };
  return {
    next, prev,
    left: () => (mode === "rtl" ? next() : prev()),
    right: () => (mode === "rtl" ? prev() : next()),
    apply() { render(); },
    setMode(mo) { mode = mo; R.saveDirection(bookId, mo); render(); },
    get mode() { return mode; },
    seek(p) {
      if (mode === "gulir") {
        const s = stage.querySelector(".scroll");
        s.scrollTop = p * (s.scrollHeight - s.clientHeight);
      } else go(Math.round(p * (views.length - 1)));
    },
    restart() { page = 1; render(); },
    hash() { return `#hal-${page}`; },
    here() { return { pos: page, persen: N > 1 ? (page - 1) / (N - 1) : 1, halaman: page, label: page === 1 ? T("Sampul") : T("Halaman {n}", { n: page }) }; },
    isHere(pos) { return mode === "gulir" ? Number(pos) === page : (views[v] || []).includes(Number(pos)); },
    goto(pos) {
      page = Number(pos);
      if (mode === "gulir") stage.querySelectorAll(".scroll img")[page - 1]?.scrollIntoView({ block: "start" });
      else { v = Math.max(0, views.findIndex((ps) => ps.includes(page))); paint(); }
    },
    pageOf(pos) { return Number(pos); },
    shareLabel: T("Tautan halaman disalin"),
    toc() {
      return Array.from({ length: N }, (_, i) => ({
        label: i === 0 ? T("Sampul") : T("Halaman"), page: i + 1,
        current: i + 1 === page,
        go: () => {
          page = i + 1;
          if (mode === "gulir") stage.querySelectorAll(".scroll img")[i]?.scrollIntoView({ block: "start" });
          else { v = views.findIndex((ps) => ps.includes(page)); paint(); }
        },
      }));
    },
  };
}

/* ---------------------------------------------------------------- isi: asli / terjemahan */
// Dipakai sebelum mesin EPUB dibuat: terjemahan hanya aktif bila dipilih, bahasa tampilan bukan
// bahasa Indonesia, dan model terjemahannya sudah ada di perangkat (tanpa perlu ketukan).
const bahasaBuku = () => man?.bahasa || "id";
async function siapkanTerjemahan() {
  if (I18n.kode === bahasaBuku() || settings.isi !== "terjemahan" || man.format !== "epub" || !window.TerjemahIsi) return false;
  TerjemahIsi.atur(bahasaBuku());
  if (await TerjemahIsi.status() !== "available") return false;
  try { await TerjemahIsi.buat(); return true; } catch (e) { return false; }
}
// penanda kecil "Menerjemahkan…" selama bab sedang diterjemahkan (muncul bila lebih dari ±0,3 detik)
let terjemahJalan = 0;
function statusTerjemah() {
  terjemahJalan++;
  const t = setTimeout(() => { if (terjemahJalan) $("terjemahStatus").hidden = false; }, 300);
  return () => { clearTimeout(t); if (--terjemahJalan <= 0) { terjemahJalan = 0; $("terjemahStatus").hidden = true; } };
}
async function pilihIsi(v) {
  const sekarang = engine?.terjemahan ? "terjemahan" : "asli";
  if (v === sekarang && settings.isi === v) return;
  if (v === "terjemahan") {
    const st = await TerjemahIsi.status();
    if (st === "downloadable" || st === "downloading") {
      const hint = $("isiHint");
      $("optIsi").querySelectorAll("button").forEach((b) => { b.disabled = true; });
      hint.textContent = T("Mengunduh model terjemahan… {persen}%", { persen: 0 });
      try {
        await TerjemahIsi.buat((p) => { hint.textContent = T("Mengunduh model terjemahan… {persen}%", { persen: Math.round(p * 100) }); });
      } catch (e) {
        hint.textContent = T("Model terjemahan belum berhasil diunduh. Periksa koneksi internet Anda, lalu coba lagi.");
        $("optIsi").querySelectorAll("button").forEach((b) => { b.disabled = false; });
        return;
      }
    } else if (st !== "available") return;
  }
  settings.isi = v;
  R.saveSettings(settings);
  location.reload();        // bab yang sudah dimuat perlu dimuat ulang dalam bahasa yang dipilih
}
async function syncIsi() {
  const box = $("optIsiBox");
  box.hidden = I18n.kode === bahasaBuku();
  if (window.TerjemahIsi) TerjemahIsi.atur(bahasaBuku());
  if (box.hidden) return;
  const seg = $("optIsi"), hint = $("isiHint");
  if (man.format !== "epub") {
    seg.hidden = true;
    hint.textContent = man.format === "cbz"
      ? T("Komik berupa gambar, jadi teks di dalamnya tidak bisa diterjemahkan otomatis.")
      : T("Isi PDF tidak bisa diterjemahkan otomatis. Pilih teks lalu ketuk “Terjemahkan” untuk melihat artinya.");
    return;
  }
  seg.hidden = false;
  pressed("optIsi", engine?.terjemahan ? "terjemahan" : "asli");
  const st = await TerjemahIsi.status();
  const btn = seg.querySelector('[data-v="terjemahan"]');
  btn.disabled = st === "tidak" || st === "unavailable";
  seg.querySelector('[data-v="asli"]').disabled = false;
  hint.textContent = st === "tidak"
    ? T("Browser ini belum bisa menerjemahkan isi buku. Saat ini terjemahan isi hanya ada di Chrome dan Edge versi desktop terbaru. Anda tetap bisa memilih teks lalu ketuk “Terjemahkan”.")
    : st === "unavailable"
      ? T("Browser ini belum punya terjemahan {asal} → {bahasa}.", { asal: I18n.namaBahasa(bahasaBuku()), bahasa: I18n.namaBahasa(I18n.kode) })
      : st === "available"
        ? `${T("Diterjemahkan otomatis oleh browser di perangkat Anda; isi buku tidak dikirim ke server mana pun. Bisa ada yang kurang tepat.")}${engine?.terjemahan ? " " + T("Sorotan dan cari di buku hanya untuk teks asli.") : ""}`
        : T("Pilih “Terjemahan” untuk mengunduh model terjemahan sekali saja. Terjemahan berjalan di perangkat Anda; isi buku tidak dikirim ke server mana pun.");
}
$("optIsi").onclick = (e) => { const b = e.target.closest("button"); if (b && !b.disabled) pilihIsi(b.dataset.v); };

/* ---------------------------------------------------------------- panel */
function openPanel(id, tab = "toc") {
  hideKbbi();
  const d = $(id);
  if (id === "tocPanel") { showTab(tab); fillToc(); fillHl(); fillBm(); }
  if (id === "setPanel") { syncSettings(); syncIsi(); }
  d.showModal();
}
document.querySelectorAll(".panel").forEach((d) => {
  d.addEventListener("click", (e) => { if (e.target === d || e.target.closest("[data-close]")) d.close(); });
});

function fillToc() {
  const items = engine ? engine.toc() : [];
  $("tocList").innerHTML = items.map((t, i) =>
    `<li><button type="button" data-i="${i}" class="${t.sub ? "sub" : ""}" aria-current="${t.current}"><span class="toc__label">${esc(t.label)}</span>${
      t.page ? `<span class="toc__page" aria-label="${T("halaman {n}", { n: t.page })}">${t.page}</span>` : ""}</button></li>`).join("");
  $("tocList").onclick = (e) => {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    Halus.halaman(() => items[Number(b.dataset.i)].go(), "pudar");
    $("tocPanel").close();
  };
  $("tocList").querySelector('[aria-current="true"]')?.scrollIntoView({ block: "center" });
  fillSeries();
}

/* ---- tab di panel kiri: Daftar isi | Sorotan | Penanda ---- */
function showTab(tab) {
  $("panelTabs").querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  $("tabToc").hidden = tab !== "toc";
  $("tabHl").hidden = tab !== "hl";
  $("tabBm").hidden = tab !== "bm";
  $("tabCari").hidden = tab !== "cari";
  if (tab === "cari") setTimeout(() => $("cariQ").focus(), 30);
  const toc = man?.format === "cbz" ? T("Halaman") : T("Daftar isi");
  $("tocTitle").textContent = { toc, hl: T("Sorotan"), bm: T("Penanda"), cari: T("Cari di buku") }[tab];
}
$("panelTabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-tab]");
  if (b) showTab(b.dataset.tab);
});

const tanggal = (ms) => (ms ? new Date(ms).toLocaleDateString(I18n.lokal, { day: "numeric", month: "short", year: "numeric" }) : "");

function fillHl() {
  const list = R.highlights(bookId);
  $("hlCount").textContent = list.length || "";
  if (!engine?.highlight) {
    $("hlList").innerHTML = `<li class="notes__empty">${T("Sorotan teks tersedia untuk novel (EPUB). Di buku ini, pakai <b>Penanda</b> untuk menandai halaman.")}</li>`;
    return;
  }
  if (!list.length) {
    $("hlList").innerHTML = `<li class="notes__empty">${T("Belum ada sorotan. Pilih teks di buku (tekan lama di layar sentuh), lalu pilih warna.")}</li>`;
    return;
  }
  $("hlList").innerHTML = list.map((h) => {
    const hal = h.halaman || engine.pageOf?.(h.cfi);
    return `<li class="note" data-id="${esc(h.id)}">
      <button type="button" class="note__go" data-go="${esc(h.id)}">
        <span class="note__meta"><i class="note__swatch" data-warna="${esc(h.warna)}"></i>${esc(h.bab || "")}${hal ? ` · ${T("hal. {n}", { n: hal })}` : ""}</span>
        <q class="note__quote">${esc(h.teks)}</q>
        ${h.catatan ? `<span class="note__text">${esc(h.catatan)}</span>` : ""}
      </button>
      <span class="note__actions">
        <button type="button" data-edit="${esc(h.id)}">${h.catatan ? T("Ubah catatan") : T("Tambah catatan")}</button>
        <button type="button" data-del="${esc(h.id)}">${T("Hapus")}</button>
      </span>
    </li>`;
  }).join("");
}
$("hlList").addEventListener("click", (e) => {
  const go = e.target.closest("[data-go]"), ed = e.target.closest("[data-edit]"), del = e.target.closest("[data-del]");
  if (go) {
    const h = R.highlights(bookId).find((x) => x.id === go.dataset.go);
    if (h) { engine.goto(h.cfi); $("tocPanel").close(); }
  } else if (ed) openNote(ed.dataset.edit);
  else if (del) { removeHighlightUndo(del.dataset.del); fillHl(); }
});

function fillBm() {
  const list = R.bookmarks(bookId);
  $("bmCount").textContent = list.length || "";
  if (!list.length) {
    $("bmList").innerHTML = `<li class="notes__empty">${T("Belum ada penanda. Ketuk ikon penanda di bilah atas (atau tekan <kbd>B</kbd>) untuk menandai halaman yang sedang dibaca.")}</li>`;
    return;
  }
  $("bmList").innerHTML = list.map((b) => {
    const hal = b.halaman || engine?.pageOf?.(b.pos);
    return `<li class="note">
      <button type="button" class="note__go" data-go="${esc(b.id)}">
        <span class="note__meta">${hal ? T("Halaman {n}", { n: hal }) : ""}${b.persen != null ? ` · ${Math.round(b.persen * 100)}%` : ""} · ${tanggal(b.dibuat)}</span>
        <span class="note__label">${esc(b.label || T("Penanda"))}</span>
      </button>
      <span class="note__actions"><button type="button" data-del="${esc(b.id)}">${T("Hapus")}</button></span>
    </li>`;
  }).join("");
}
$("bmList").addEventListener("click", (e) => {
  const go = e.target.closest("[data-go]"), del = e.target.closest("[data-del]");
  if (go) {
    const b = R.bookmarks(bookId).find((x) => x.id === go.dataset.go);
    if (b) { engine.goto(b.pos); $("tocPanel").close(); }
  } else if (del) { R.removeBookmark(del.dataset.del); fillBm(); paintMark(); }
});

/* ---- cari di dalam buku ---- */
let cariSeq = 0, cariHasil = [];
$("cariForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = $("cariQ").value.trim();
  if (!engine?.cari) return;
  if (q.length < 2) { $("cariInfo").textContent = T("Ketik setidaknya 2 huruf."); return; }
  const seq = ++cariSeq;
  $("cariList").innerHTML = "";
  $("cariInfo").textContent = T("Mencari…");
  const hasil = await engine.cari(q, (i, n, k) => {
    if (seq === cariSeq) $("cariInfo").textContent = T("Mencari… {persen}% · {n} ditemukan", { persen: Math.round((i / n) * 100), n: k });
  });
  if (seq !== cariSeq) return;
  cariHasil = hasil;
  const lama = hasil.filter((h) => h.ejaanLama).length;
  $("cariInfo").textContent = hasil.length
    ? `${T("{jumlah} hasil untuk “{q}”", { jumlah: hasil.length >= 300 ? "300+" : hasil.length, n: hasil.length, q })}${lama ? ` · ${T("{n} dalam ejaan lama", { n: lama })}` : ""}`
    : T("Kata “{q}” tidak ditemukan di buku ini.", { q });
  $("cariList").innerHTML = hasil.map((h, i) => `<li class="note"><button type="button" class="note__go" data-hasil="${i}">
      <span class="note__meta">${esc([h.bab, h.halaman ? T("hal. {n}", { n: h.halaman }) : ""].filter(Boolean).join(" · "))}${h.ejaanLama ? ` <i class="cari__tag">${T("ejaan lama")}</i>` : ""}</span>
      <span class="cari__kutip">${esc(h.sebelum)}<mark>${esc(h.cocok)}</mark>${esc(h.sesudah)}</span>
    </button></li>`).join("");
});
$("cariList").addEventListener("click", (e) => {
  const b = e.target.closest("[data-hasil]");
  if (!b) return;
  engine.bukaHasil(cariHasil[Number(b.dataset.hasil)]);
  $("tocPanel").close();
});

/* ---- dibacakan (Web Speech API, suara bahasa Indonesia bawaan perangkat) ---- */
const tts = { aktif: false, bicara: false, jeda: false, antrean: [], suara: null };
const bahasaIsi = () => (engine?.terjemahan ? I18n.kode : bahasaBuku());
function pilihSuara() {
  const vs = window.speechSynthesis?.getVoices() || [];
  const kode = bahasaIsi();
  tts.suara = vs.find((v) => new RegExp(`^${kode}(-|_|$)`, "i").test(v.lang))
    || (kode === "id" ? vs.find((v) => /indonesia/i.test(v.name)) : null) || null;
}
if ("speechSynthesis" in window) { pilihSuara(); speechSynthesis.onvoiceschanged = pilihSuara; }
function kalimat(teks) {
  const out = [];
  for (const k of teks.replace(/\s+/g, " ").match(/[^.!?…]+[.!?…]+["”’)]*|[^.!?…]+$/g) || []) {
    let t = k.trim();
    while (t.length > 220) { const cut = t.lastIndexOf(" ", 220) || 220; out.push(t.slice(0, cut)); t = t.slice(cut).trim(); }
    if (t) out.push(t);
  }
  return out;
}
function bacakanHalaman() {
  if (!tts.aktif || !engine?.teksLayar) return;
  speechSynthesis.cancel();
  tts.antrean = kalimat(engine.teksLayar());
  tts.bicara = true;
  $("ttsLabel").textContent = tts.suara ? T("Membacakan…") : T("Membacakan (suara bawaan)…");
  ucapBerikut();
}
function ucapBerikut() {
  if (!tts.aktif) return;
  const k = tts.antrean.shift();
  if (!k) {                                            // halaman habis: lanjut ke halaman berikutnya
    tts.bicara = false;
    if (engine.diAkhir) { hentikanTts(); toast(T("Selesai dibacakan sampai akhir buku.")); return; }
    engine.next();                                     // relocated -> bacakanHalaman()
    return;
  }
  const u = new SpeechSynthesisUtterance(k);
  u.lang = engine?.terjemahan ? I18n.lokal : bahasaIsi() === "id" ? "id-ID" : bahasaIsi();
  if (tts.suara) u.voice = tts.suara;
  u.rate = Number($("ttsRate").value) || 1;
  u.onend = () => ucapBerikut();
  u.onerror = (e) => { if (e.error !== "interrupted" && e.error !== "canceled") hentikanTts(); };
  speechSynthesis.speak(u);
}
function mulaiTts() {
  if (!("speechSynthesis" in window)) { toast(T("Maaf, browser ini belum bisa membacakan buku.")); return; }
  pilihSuara();
  $("setPanel").close();
  tts.aktif = true; tts.jeda = false;
  $("ttsBar").hidden = false;
  $("ttsPause").setAttribute("aria-label", T("Jeda"));
  $("ttsPause").innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14M16 5v14"/></svg>';
  if (!tts.suara) toast(T("Suara bahasa Indonesia belum tersedia di perangkat ini, jadi kami memakai suara bawaan."));
  bacakanHalaman();
}
function hentikanTts() {
  tts.aktif = false; tts.bicara = false; tts.antrean = [];
  window.speechSynthesis?.cancel();
  $("ttsBar").hidden = true;
}
$("ttsStart").onclick = mulaiTts;
$("ttsStop").onclick = hentikanTts;
$("ttsPause").onclick = () => {
  tts.jeda = !tts.jeda;
  if (tts.jeda) speechSynthesis.pause(); else speechSynthesis.resume();
  $("ttsPause").setAttribute("aria-label", tts.jeda ? "Lanjutkan" : "Jeda");
  $("ttsPause").innerHTML = tts.jeda ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5l12 7-12 7z"/></svg>'
    : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14M16 5v14"/></svg>';
  $("ttsLabel").textContent = tts.jeda ? "Dijeda" : "Membacakan…";
};
window.addEventListener("pagehide", () => window.speechSynthesis?.cancel());

/* ---- pintasan keyboard ---- */
$("helpBtn").onclick = () => { $("setPanel").close(); $("helpDlg").showModal(); };

/* ---- penanda halaman ---- */
function markHere() {
  if (!engine?.here) return null;
  return R.bookmarks(bookId).find((b) => engine.isHere(b.pos)) || null;
}
function paintMark() {
  const btn = $("markBtn");
  if (!btn) return;
  const on = !!markHere();
  btn.setAttribute("aria-pressed", String(on));
  btn.setAttribute("aria-label", on ? T("Hapus penanda halaman ini") : T("Tandai halaman ini"));
  btn.title = on ? T("Hapus penanda (B)") : T("Tandai halaman ini (B)");
}
function toggleMark() {
  if (!engine?.here) return;
  const ada = markHere();
  if (ada) {
    R.removeBookmark(ada.id);
    toast(T("Penanda dihapus"), { label: T("Urungkan"), onClick: () => { R.restoreBookmark(ada); paintMark(); } }, 4000);
  } else {
    const h = engine.here();
    if (!h) return;
    R.addBookmark({ buku: bookId, pos: h.pos, persen: h.persen, halaman: h.halaman, label: h.label });
    toast(T("Halaman ditandai"), { label: T("Lihat penanda"), onClick: () => openPanel("tocPanel", "bm") }, 4000);
  }
  paintMark();
}
$("markBtn").onclick = toggleMark;

// perubahan dari perangkat lain (sinkron akun) atau tab lain
window.addEventListener("sinkron:data", (e) => {
  const j = e.detail?.jenis || [];
  if (j.includes("sorotan")) engine?.highlight?.paint();
  paintMark();
  if ($("tocPanel").open) { fillHl(); fillBm(); }
});

async function fillSeries() {
  const box = $("seriesBox");
  if (!man.seri_slug) { box.hidden = true; return; }
  try {
    const s = await (await fetch(`/api/series/${encodeURIComponent(man.seri_slug)}`)).json();
    box.innerHTML = `<h3>${esc(s.nama)} · ${T("{n} jilid", { n: s.jumlah })}</h3>` + s.buku.map((b) => {
      const st = R.status(b.id);
      const prog = R.progress(b.id);
      const note = st === "selesai" ? T("Selesai") : prog ? `${Math.round(prog.persen * 100)}%` : b.bisa_dibaca ? "" : T("Katalog");
      const href = b.bisa_dibaca ? `/baca/${b.id}` : `/?buku=${b.id}`;
      return `<a href="${href}" aria-current="${b.id === bookId}"><span>${T("Jilid {n}", { n: esc(b.nomor_seri ?? "–") })}: ${esc(b.judul)}</span><small>${note}</small></a>`;
    }).join("");
    box.hidden = false;
  } catch (e) { box.hidden = true; }
}

/** Ganti halaman dengan geser-pudar: halaman baru datang dari arah tombol/usapan (kanan atau kiri). */
function halusHalaman(e) {
  const lompat = new Set(["goto", "bukaHasil", "restart"]);
  const maju = () => (e.mode === "rtl" ? "kiri" : "kanan");
  const mundur = () => (maju() === "kanan" ? "kiri" : "kanan");
  const bungkus = (nama, arah) => {
    const asli = e[nama];
    // mode gulir: halaman bergeser sendiri karena digulir, jadi tidak perlu dipudarkan
    if (typeof asli === "function") e[nama] = (...a) => (e.mode === "gulir" && !lompat.has(nama) ? asli(...a) : Halus.halaman(() => asli(...a), arah()));
  };
  bungkus("next", maju); bungkus("prev", mundur);
  bungkus("left", () => "kiri"); bungkus("right", () => "kanan");
  // lompat dari daftar isi, sorotan, penanda, atau hasil pencarian: pudar tanpa geser
  bungkus("goto", () => "pudar"); bungkus("bukaHasil", () => "pudar"); bungkus("restart", () => "pudar");
  return e;
}

function pressed(groupId, value) {
  $(groupId).querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === String(value))));
}
function syncSettings() {
  const fmt = man.format;
  document.querySelectorAll(".opt[data-for]").forEach((o) => { o.hidden = o.dataset.for !== fmt; });
  pressed("optTema", settings.tema);
  pressed("optHuruf", settings.huruf);
  pressed("optSpasi", settings.spasi);
  pressed("optSpread", settings.spread);
  pressed("optTata", settings.tata);
  pressed("optLebar", settings.lebar);
  pressed("optRata", settings.rata);
  $("optDengar").hidden = fmt !== "epub" || !("speechSynthesis" in window);
  if (fmt === "cbz") pressed("optArah", engine.mode);
  $("fontVal").textContent = `${settings.ukuran}%`;
}
function setSetting(key, value) {
  settings[key] = value;
  R.saveSettings(settings);
  // seluruh layar (bilah, panel, dan isi buku di iframe) berganti bersamaan dengan pudar-silang
  Halus.ganti(() => {
    if (key === "tema") document.documentElement.dataset.rtheme = value;
    engine?.apply();
    syncSettings();
  });
}
$("optTema").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("tema", b.dataset.v); };
$("optHuruf").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("huruf", b.dataset.v); };
$("optSpasi").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("spasi", b.dataset.v); };
$("optSpread").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("spread", b.dataset.v); };
$("optTata").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("tata", b.dataset.v); };
$("optLebar").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("lebar", b.dataset.v); };
$("optRata").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting("rata", b.dataset.v); };
$("optArah").onclick = (e) => { const b = e.target.closest("button"); if (b && engine?.setMode) { engine.setMode(b.dataset.v); syncSettings(); } };
$("fontDown").onclick = () => setSetting("ukuran", Math.max(80, settings.ukuran - 10));
$("fontUp").onclick = () => setSetting("ukuran", Math.min(180, settings.ukuran + 10));

/* ---------------------------------------------------------------- kontrol umum */
function onKey(e) {
  if (document.querySelector("dialog[open]")) return;
  if (!$("endCard").hidden) { if (e.key === "Escape") hideEnd(); return; }
  if (!engine) return;
  const polos = !e.ctrlKey && !e.metaKey && !e.altKey;
  if ((e.key === "b" || e.key === "B") && polos) { toggleMark(); return; }
  if ((e.key === "/" && polos) || ((e.ctrlKey || e.metaKey) && (e.key === "f" || e.key === "F"))) {
    if (engine.cari) { e.preventDefault?.(); openPanel("tocPanel", "cari"); }
    return;
  }
  if ((e.key === "t" || e.key === "T") && polos) { openPanel("tocPanel"); return; }
  if (e.key === "?") { $("helpDlg").showModal(); return; }
  if (engine.mode === "gulir") return;
  if (e.key === "ArrowLeft") engine.left();
  else if (e.key === "ArrowRight") engine.right();
  else if (e.key === "PageDown" || (e.key === " " && !e.shiftKey)) { e.preventDefault?.(); engine.next(); }
  else if (e.key === "PageUp" || (e.key === " " && e.shiftKey)) { e.preventDefault?.(); engine.prev(); }
  else if (e.key === "Escape") { hideKbbi(); hideFootnote(); }
}
document.addEventListener("keydown", onKey);
$("leftBtn").onclick = () => engine?.left();
$("rightBtn").onclick = () => engine?.right();
$("tocBtn").onclick = () => openPanel("tocPanel");
$("setBtn").onclick = () => openPanel("setPanel");
$("slider").addEventListener("change", (e) => engine?.seek(Number(e.target.value) / 1000));
$("endCard").addEventListener("click", (e) => { if (e.target === $("endCard")) hideEnd(); });
document.addEventListener("mousedown", (e) => {
  if (!e.target.closest("#kbbi")) hideKbbi();
  if (!e.target.closest("#fnPop")) hideFootnote();
});
$("shareBtn").onclick = async () => {
  const url = `${location.origin}/baca/${bookId}${engine ? engine.hash() : ""}`;
  const data = { title: man?.judul || "Bookshelf", text: T("Baca {judul} di Bookshelf", { judul: man?.judul }), url };
  try {
    if (navigator.share && matchMedia("(hover: none)").matches) await navigator.share(data);
    else { await navigator.clipboard.writeText(url); toast(engine?.shareLabel || T("Tautan disalin")); }
  } catch (e) { /* dibatalkan */ }
};
$("backBtn").href = `/?buku=${bookId}`;

/* ---------------------------------------------------------------- mulai */
(async function init() {
  try {
    const res = await fetch(`/api/books/${bookId}/manifest`);
    if (res.status === 401) return location.replace(`/masuk?lanjut=${encodeURIComponent(location.pathname)}`);
    if (!res.ok) return fail(res.status === 403 ? T("Buku ini hanya tersedia sebagai katalog.") : T("Maaf, buku ini tidak ditemukan."));
    man = await res.json();
  } catch (e) { return fail(T("Bookshelf belum bisa dihubungi. Periksa koneksi internet Anda, lalu coba lagi.")); }

  document.title = `${man.judul} — Bookshelf`;
  $("bookTitle").textContent = man.judul;
  $("bookSub").textContent = [man.pengarang, man.nomor_seri ? T("Jilid {n}", { n: man.nomor_seri }) : ""].filter(Boolean).join(" · ");
  $("tocLabel").textContent = man.format === "cbz" ? T("Halaman") : T("Daftar isi");
  $("tocTitle").textContent = man.format === "cbz" ? T("Halaman") : T("Daftar isi");
  document.body.classList.add(`fmt-${man.format}`);

  await R.siap?.();       // tunggu sinkron pertama (posisi baca dari perangkat lain), paling lama 2 detik
  const saved = R.progress(bookId);
  const lompat = location.hash.match(/^#(sorotan|penanda)-(.+)$/);
  let jumpPos = null;
  if (lompat) {
    const id = decodeURIComponent(lompat[2]);
    const it = lompat[1] === "sorotan" ? R.highlights(bookId).find((h) => h.id === id) : R.bookmarks(bookId).find((b) => b.id === id);
    jumpPos = it ? (it.cfi || it.pos) : null;
    history.replaceState(null, "", location.pathname);
  }
  const resume = !jumpPos && !location.hash && saved && saved.persen > 0.01 && saved.persen < 0.995;
  R.markOpened(bookId);

  try {
    const make = { epub: epubEngine, pdf: pdfEngine, cbz: comicEngine }[man.format];
    if (!make) return fail(T("Maaf, format buku ini belum bisa dibuka di Bookshelf."));
    engine = halusHalaman(await make(jumpPos ?? (resume ? saved.pos : null)));
    paintMark();
    if (!engine.highlight) $("tabHlBtn").hidden = true;
    if (!engine.cari) $("tabCariBtn").hidden = true;
    document.body.dataset.lebar = settings.lebar;
    // suara yang dipakai mengikuti bahasa isi yang tampil (bahasa buku, atau bahasa terjemahannya)
    $("dengarHint").textContent = T("Memakai suara bawaan perangkat untuk {bahasa}. Halaman ganti sendiri saat selesai dibacakan.",
      { bahasa: I18n.namaBahasa(engine.terjemahan ? I18n.kode : bahasaBuku()) });
    if (engine.terjemahan) {
      toast(T("Isi buku diterjemahkan otomatis oleh browser di perangkat Anda (bahasa aslinya: {asal}). Bisa ada yang kurang tepat.", { asal: I18n.namaBahasa(bahasaBuku()) }),
        { label: T("Lihat asli"), onClick: () => pilihIsi("asli") }, 7000);
    } else if (I18n.kode !== bahasaBuku() && settings.isi === "terjemahan" && man.format === "epub") {
      toast(T("Isi buku belum bisa diterjemahkan di browser ini, jadi ditampilkan dalam bahasa aslinya."), null, 6000);
    }
  } catch (e) {
    console.error(e);
    return fail(T("Buku ini belum bisa dibuka. Coba muat ulang halaman."));
  }

  if (resume) {
    toast(T("Lanjut dari posisi terakhir"), { label: T("Mulai dari awal"), onClick: () => engine.restart() }, 6000);
  } else if (man.format === "cbz" && !saved && engine.mode === "rtl") {
    toast(T("Komik ini dibaca dari kanan ke kiri"), { label: T("Ubah"), onClick: () => openPanel("setPanel") }, 6000);
  }
  if (man.format === "cbz") {
    clearTimeout(barsTimer);
    barsTimer = setTimeout(() => showBars(false), 2500);
    // ambil semua halaman di belakang layar, supaya komik ini bisa dibaca utuh saat offline
    const all = [...new Set([...(man.gambar || []), ...Object.values(man.tata_letak || {}).flat()])];
    const idle = window.requestIdleCallback || ((fn) => setTimeout(fn, 1500));
    idle(async () => { for (const u of all) { try { await fetch(u); } catch { break; } } });
  }
})();

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
window.addEventListener("offline", () => toast(T("Sepertinya Anda sedang offline. Halaman yang sudah dimuat tetap bisa dibaca.")));
