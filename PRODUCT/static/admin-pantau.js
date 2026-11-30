/* Laman pantau admin: ringkasan, grafik harian, buku populer, kueri, keamanan, sistem.
   Memakai api(), esc(), $() dari admin.js. Data dari GET /api/admin/pantau. */
(function () {
  const nf = new Intl.NumberFormat(I18n.lokal);
  const angka = (n) => nf.format(n || 0);
  const ukuran = (b) => (b > 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.round((b || 0) / 1e3)} KB`);
  const tglPendek = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString(I18n.lokal, { day: "numeric", month: "short" });
  const tglPanjang = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString(I18n.lokal, { weekday: "long", day: "numeric", month: "long" });
  const kapan = (iso) => {
    if (!iso) return "—";
    const d = (Date.now() - new Date(iso)) / 1000;
    if (d < 120) return T("baru saja");
    if (d < 3600) return T("{n} menit lalu", { n: Math.round(d / 60) });
    if (d < 86400) return T("{n} jam lalu", { n: Math.round(d / 3600) });
    if (d < 86400 * 30) return T("{n} hari lalu", { n: Math.round(d / 86400) });
    return new Date(iso).toLocaleDateString(I18n.lokal, { dateStyle: "medium" });
  };
  let data = null;

  /* ---------------- tab ---------------- */
  document.querySelector(".atabs").addEventListener("click", (e) => {
    const b = e.target.closest("[data-tab]");
    if (!b) return;
    document.querySelectorAll(".atabs [data-tab]").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    $("tabPantau").hidden = b.dataset.tab !== "pantau";
    $("tabBuku").hidden = b.dataset.tab !== "buku";
    $("tabAkun").hidden = b.dataset.tab !== "akun";
    if (b.dataset.tab === "akun" && data) gambarAkun();
  });

  /* ---------------- ringkasan (stat tile) ---------------- */
  function tile(label, nilai, ket = "") {
    return `<div class="tile"><span class="tile__label">${esc(label)}</span><b class="tile__nilai">${nilai}</b>${ket ? `<span class="tile__ket">${ket}</span>` : ""}</div>`;
  }
  function gambarTiles() {
    const r = data.ringkasan, h = data.hari;
    $("pTiles").innerHTML = [
      tile(T("Pengguna"), angka(r.pengguna), T("+{baru} dalam {n} hari", { baru: angka(r.pengguna_baru), n: h })),
      tile(T("Aktif 7 hari"), angka(r.aktif_7_hari), T("{n} sesi masuk aktif", { n: r.sesi_aktif })),
      tile(T("Halaman dibaca"), angka(r.halaman_dibaca), T("{n} hari terakhir", { n: h })),
      tile(T("Buku dibuka"), angka(r.buku_dibuka), T("{bisa} dari {n} buku bisa dibaca", { bisa: angka(r.bisa_dibaca), n: r.buku })),
      tile(T("Pencarian"), angka(r.pencarian), T("{n} tanpa hasil", { n: r.pencarian_tanpa_hasil })),
      tile(T("Sorotan"), angka(r.sorotan), `${T("{n} penanda", { n: r.penanda })} · ${T("{n} koleksi", { n: r.koleksi })}`),
      tile(T("Unduhan OPDS"), angka(r.unduh_opds), T("{n} hari terakhir", { n: h })),
      tile(T("Pasang target baca"), angka(r.punya_target), T("pengguna")),
    ].join("");
  }

  /* ---------------- grafik batang harian (satu seri per grafik, sumbu sama) ---------------- */
  const SERI = [
    { k: "halaman", judul: T("Halaman dibaca per hari"), nama: T("Halaman dibaca") },
    { k: "pencarian", judul: T("Pencarian per hari"), nama: T("Pencarian") },
    { k: "dibuka", judul: T("Buku dibuka per hari"), nama: T("Buku dibuka") },
    { k: "daftar", judul: T("Pendaftar baru per hari"), nama: T("Pendaftar baru") },
  ];
  function grafik(s) {
    const rows = data.harian, n = rows.length;
    const maks = Math.max(1, ...rows.map((x) => x[s.k]));
    const total = rows.reduce((a, x) => a + x[s.k], 0);
    const W = 600, H = 150, PAD_B = 22, PAD_T = 8;
    const step = W / n, bw = Math.max(2, step - 2);       // celah 2px antarbatang
    const bars = rows.map((x, i) => {
      const h = x[s.k] ? Math.max(3, ((H - PAD_B - PAD_T) * x[s.k]) / maks) : 0;
      const y = H - PAD_B - h, xx = i * step + 1;
      const r = Math.min(4, bw / 2, h);
      const path = h ? `M${xx},${H - PAD_B} V${y + r} Q${xx},${y} ${xx + r},${y} H${xx + bw - r} Q${xx + bw},${y} ${xx + bw},${y + r} V${H - PAD_B} Z` : "";
      return `<g class="bar" data-i="${i}"><rect class="hit" x="${i * step}" y="0" width="${step}" height="${H - PAD_B}"/>${path ? `<path d="${path}"/>` : ""}</g>`;
    }).join("");
    const lbl = [0, Math.floor((n - 1) / 2), n - 1].map((i) => `<span>${tglPendek(rows[i].tgl)}</span>`).join("");
    return `<figure class="chart" data-k="${s.k}">
      <figcaption><span>${esc(s.judul)}</span><b>${angka(total)}</b></figcaption>
      <div class="chart__plot"><span class="chart__ymax">${angka(maks)}</span>
      <svg viewBox="0 0 ${W} ${H - PAD_B}" preserveAspectRatio="none" role="img" aria-label="${esc(s.judul)}: ${T("total {total}, tertinggi {maks}", { total: angka(total), maks: angka(maks) })}">
        <line class="base" x1="0" x2="${W}" y1="${H - PAD_B}" y2="${H - PAD_B}"/>
        ${bars}
      </svg></div>
      <div class="chart__x" aria-hidden="true">${lbl}</div>
      <details class="chart__tabel"><summary>${T("Lihat sebagai tabel")}</summary>
        <table><thead><tr><th>${T("Tanggal")}</th><th>${esc(s.nama)}</th></tr></thead>
        <tbody>${rows.slice().reverse().map((x) => `<tr><td>${tglPanjang(x.tgl)}</td><td>${angka(x[s.k])}</td></tr>`).join("")}</tbody></table>
      </details>
    </figure>`;
  }
  function gambarGrafik() {
    $("pCharts").innerHTML = SERI.map(grafik).join("");
  }
  // tooltip satu untuk semua grafik
  const tip = document.createElement("div");
  tip.className = "ctip";
  tip.hidden = true;
  document.body.appendChild(tip);
  $("pCharts").addEventListener("pointermove", (e) => {
    const g = e.target.closest(".bar");
    const fig = e.target.closest(".chart");
    document.querySelectorAll(".bar.on").forEach((x) => x !== g && x.classList.remove("on"));
    if (!g || !fig) { tip.hidden = true; return; }
    g.classList.add("on");
    const x = data.harian[Number(g.dataset.i)];
    const s = SERI.find((z) => z.k === fig.dataset.k);
    tip.innerHTML = `<span>${tglPanjang(x.tgl)}</span><b>${angka(x[s.k])}</b> ${esc(s.nama.toLowerCase())}`;
    tip.hidden = false;
    const w = tip.offsetWidth;
    tip.style.left = `${Math.min(innerWidth - w - 8, Math.max(8, e.clientX - w / 2))}px`;
    tip.style.top = `${e.clientY - tip.offsetHeight - 14}px`;
  });
  $("pCharts").addEventListener("pointerleave", () => {
    tip.hidden = true;
    document.querySelectorAll(".bar.on").forEach((x) => x.classList.remove("on"));
  });

  /* ---------------- tabel ---------------- */
  const tabel = (kepala, baris, kosong) => baris.length
    ? `<div class="table-wrap"><table><thead><tr>${kepala.map((k) => `<th${k.num ? ' class="num"' : ""}>${esc(k.t)}</th>`).join("")}</tr></thead><tbody>${baris.join("")}</tbody></table></div>`
    : `<p class="muted kosong">${esc(kosong)}</p>`;

  function gambarTabel() {
    $("pPopuler").innerHTML = tabel(
      [{ t: T("Buku") }, { t: T("Dibuka"), num: 1 }, { t: T("Membaca"), num: 1 }, { t: T("Ingin dibaca"), num: 1 }, { t: T("Sedang dibaca"), num: 1 }, { t: T("Selesai"), num: 1 }, { t: T("Sorotan"), num: 1 }, { t: "OPDS", num: 1 }],
      data.buku_populer.map((b) => `<tr><td><a href="/?buku=${b.id}" target="_blank" rel="noopener" class="t">${esc(b.judul)}</a><small>${esc(b.pengarang)} · ${esc(b.jenis === "komik" ? T("Komik") : T("Novel"))}</small></td>
        <td class="num">${angka(b.dibuka)}</td><td class="num">${angka(b.pembaca)}</td><td class="num">${angka(b.ingin)}</td><td class="num">${angka(b.sedang)}</td>
        <td class="num">${angka(b.selesai)}</td><td class="num">${angka(b.sorotan)}</td><td class="num">${angka(b.unduh_opds)}</td></tr>`),
      T("Belum ada aktivitas membaca."));
    const kueri = (rows, jenis) => tabel([{ t: T("Kueri") }, { t: T("Dicari"), num: 1 }, { t: T("Rata-rata hasil"), num: 1 }],
      rows.map((r) => `<tr><td><a href="/?${jenis}=${encodeURIComponent(r.kueri)}" target="_blank" rel="noopener">${esc(r.kueri)}</a></td><td class="num">${angka(r.jumlah)}</td><td class="num">${r.hasil}</td></tr>`),
      T("Belum ada pencarian."));
    $("pKueriJudul").innerHTML = kueri(data.kueri_judul, "q");
    $("pKueriCerita").innerHTML = kueri(data.kueri_cerita, "cerita");
    $("pKueriNol").innerHTML = tabel([{ t: T("Kueri") }, { t: T("Jenis") }, { t: T("Dicari"), num: 1 }],
      data.kueri_nol.map((r) => `<tr><td>${esc(r.kueri)}</td><td>${r.jenis === "cari_cerita" ? T("Cari dari cerita") : T("Judul/penulis")}</td><td class="num">${angka(r.jumlah)}</td></tr>`),
      T("Semua pencarian menemukan hasil. 👍"));
    $("pSorotan").innerHTML = data.sorotan_populer.length
      ? `<ol class="kutipan">${data.sorotan_populer.map((x) => `<li><q>${esc(x.teks)}</q><small>${esc(x.buku)} · ${T("disorot {n} pembaca", { n: x.pengguna })}</small></li>`).join("")}</ol>`
      : `<p class="muted kosong">${T("Belum ada kutipan yang disorot oleh 2 pembaca atau lebih.")}</p>`;
    const a = data.keamanan;
    const status = (ok, teks) => `<span class="st st--${ok ? "ok" : "warn"}"><i aria-hidden="true">${ok ? "✓" : "!"}</i>${teks}</span>`;
    $("pAman").innerHTML = `<dl class="dl">
      <dt>${T("Berhasil masuk")}</dt><dd>${angka(a.masuk)}</dd>
      <dt>${T("Gagal masuk")}</dt><dd>${angka(a.masuk_gagal)}</dd>
      <dt>${T("Pemulihan akun")}</dt><dd>${angka(a.pulihkan)}</dd>
      <dt>${T("Akun terkunci sementara")}</dt><dd>${status(!a.akun_terkunci_sekarang, angka(a.akun_terkunci_sekarang))}</dd>
      <dt>${T("Tanpa kode pemulihan")}</dt><dd>${status(!a.tanpa_kode_pemulihan, T("{n} akun", { n: a.tanpa_kode_pemulihan }))}</dd></dl>
      <p class="muted kecil">${T("Dalam {n} hari terakhir. Akun terkunci = 10 kali gagal masuk dalam 10 menit.", { n: data.hari })}</p>`;
    const s = data.sistem;
    $("pSistem").innerHTML = `<dl class="dl">
      <dt>${T("Versi")}</dt><dd>${esc(s.versi)} · Python ${esc(s.python)}</dd>
      <dt>${T("Menyala sejak")}</dt><dd>${kapan(s.nyala_sejak)}</dd>
      <dt>${T("Database")}</dt><dd>${ukuran(s.database)}</dd>
      <dt>${T("Berkas buku")}</dt><dd>${ukuran(s.berkas_buku)}</dd>
      <dt>${T("Sampul unggahan")}</dt><dd>${ukuran(s.sampul)}</dd>
      <dt>${T("Pembagian halaman tersimpan")}</dt><dd>${T("{n} buku", { n: s.lokasi_tersimpan })}</dd>
      <dt>${T("Catatan aktivitas")}</dt><dd>${angka(s.peristiwa)} ${T("(disimpan 180 hari)")}</dd></dl>`;
  }

  /* ---------------- akun ---------------- */
  function gambarAkun() {
    const q = ($("akunCari").value || "").trim().toLowerCase();
    const rows = data.akun.filter((a) => !q || a.username.includes(q) || a.nama.toLowerCase().includes(q));
    $("pAkun").innerHTML = tabel(
      [{ t: T("Akun") }, { t: T("Terakhir aktif") }, { t: T("Dibuat") }, { t: T("Rakku"), num: 1 }, { t: T("Sorotan"), num: 1 }, { t: T("Penanda"), num: 1 }, { t: T("Koleksi"), num: 1 }, { t: T("Kode pemulihan") }, { t: "" }],
      rows.map((a) => `<tr><td><div class="akun-sel">${window.Avatar ? Avatar.svg(a.avatar, a.warna, a.nama, "avatar") : ""}<div><span class="t">${esc(a.nama)}</span><small>@${esc(a.username)}</small></div></div></td><td>${kapan(a.aktif)}</td><td>${kapan(a.dibuat)}</td>
        <td class="num">${angka(a.rak)}</td><td class="num">${angka(a.sorotan)}</td><td class="num">${angka(a.penanda)}</td><td class="num">${angka(a.koleksi)}</td>
        <td>${a.punya_kode ? `<span class="pill pill--ok">${T("Ada")}</span>` : `<span class="pill">${T("Belum")}</span>`}</td>
        <td><button class="btn btn--small" type="button" data-reset="${esc(a.username)}">${T("Sandi sementara")}</button></td></tr>`),
      q ? T("Tidak ada akun yang cocok.") : T("Belum ada akun."));
  }
  $("akunCari").addEventListener("input", () => data && gambarAkun());
  $("pAkun").addEventListener("click", (e) => {
    const b = e.target.closest("[data-reset]");
    if (!b) return;
    $("resetUser").value = b.dataset.reset;
    $("resetForm").requestSubmit();
  });

  /* ---------------- muat ---------------- */
  async function muat() {
    $("pDibuat").textContent = T("Memuat…");
    try {
      data = await api(`/api/admin/pantau?hari=${$("pHari").value}`);
    } catch (e) {
      $("pDibuat").textContent = e.message || T("Gagal memuat.");
      return;
    }
    $("pDibuat").textContent = `${T("{n} hari terakhir", { n: data.hari })} · ${T("diperbarui {jam}", { jam: new Date(data.dibuat).toLocaleTimeString(I18n.lokal, { hour: "2-digit", minute: "2-digit" }) })}`;
    gambarTiles();
    gambarGrafik();
    gambarTabel();
    gambarAkun();
  }
  $("pHari").addEventListener("change", muat);
  $("pMuat").addEventListener("click", muat);
  window.muatPantau = muat;
})();
