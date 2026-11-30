/* Karakter profil pembaca: 42 tokoh orisinal Bookshelf (SVG buatan sendiri) dalam 4 kelompok,
   masing-masing bisa dipasang di atas 12 warna latar. Daftar id harus sama dengan KARAKTER & WARNA di app/routers/akun.py. */
(function () {
  const D = "#2B2A33";            // garis/mata gelap
  const K = {
    kesatria: {
      nama: "Kesatria", grup: "tokoh",
      g: `<path d="M32 17c-1-7 4-12 12-12-4 2-6 6-6 11z" fill="#E04A3F"/>
        <path d="M14 64V36a18 18 0 0 1 36 0v28z" fill="#D3D8DF"/>
        <path d="M32 18a18 18 0 0 1 18 18v28H32z" fill="#B7BEC8"/>
        <path d="M32 18v46" stroke="#9AA2AE" stroke-width="2"/>
        <rect x="18" y="34" width="28" height="6" rx="3" fill="${D}"/>
        <g fill="#8C94A0"><circle cx="25" cy="48" r="1.4"/><circle cx="25" cy="53" r="1.4"/><circle cx="39" cy="48" r="1.4"/><circle cx="39" cy="53" r="1.4"/></g>`,
    },
    penyihir: {
      nama: "Penyihir", grup: "tokoh",
      g: `<path d="M12 64c2-12 10-18 20-18s18 6 20 18z" fill="#3B2F5C"/>
        <circle cx="32" cy="38" r="11" fill="#1E1830"/>
        <circle cx="28" cy="38" r="2.2" fill="#FFD66B"/><circle cx="36.5" cy="38" r="2.2" fill="#FFD66B"/>
        <ellipse cx="32" cy="29" rx="21" ry="4.6" fill="#55448A"/>
        <path d="M20 28c3-8 7-16 10-21 2-3 6-3 8-1-3 1-4 4-3 8l7 14z" fill="#55448A"/>
        <path d="M21.6 24h20.2l1.2 4H20.2z" fill="#F2C14E"/>
        <path d="M31 15l1 2.2 2.4.3-1.8 1.6.5 2.4-2.1-1.2-2.1 1.2.5-2.4-1.8-1.6 2.4-.3z" fill="#FFE59A"/>`,
    },
    naga: {
      nama: "Naga Kecil", grup: "fantasi",
      g: `<path d="M13 28l11 7-3 10zM51 28l-11 7 3 10z" fill="#4FA36B"/>
        <path d="M16 64c1-8 7-12 16-12s15 4 16 12z" fill="#6CC08A"/>
        <path d="M26 64c0-5 3-8 6-8s6 3 6 8z" fill="#F4E7B8"/>
        <path d="M23 27l-4-10 8 6zM41 27l4-10-8 6z" fill="#F4E7B8"/>
        <path d="M28 25l4-6 4 6z" fill="#4FA36B"/>
        <ellipse cx="32" cy="38" rx="15" ry="13" fill="#7ACB8F"/>
        <ellipse cx="32" cy="45" rx="9" ry="6" fill="#A8DDB5"/>
        <circle cx="29" cy="44.5" r="1.1" fill="#3E7D55"/><circle cx="35" cy="44.5" r="1.1" fill="#3E7D55"/>
        <circle cx="25.5" cy="35" r="3.6" fill="#fff"/><circle cx="38.5" cy="35" r="3.6" fill="#fff"/>
        <circle cx="26.2" cy="35.6" r="1.9" fill="${D}"/><circle cx="37.8" cy="35.6" r="1.9" fill="${D}"/>`,
    },
    astronot: {
      nama: "Astronot", grup: "tokoh",
      g: `<path d="M13 64c1-10 9-15 19-15s18 5 19 15z" fill="#E9EDF2"/>
        <rect x="27" y="54" width="10" height="6" rx="1.5" fill="#E2614F"/>
        <path d="M32 11v5" stroke="#C4CBD4" stroke-width="2"/><circle cx="32" cy="10" r="2" fill="#E2614F"/>
        <circle cx="32" cy="33" r="17" fill="#F4F6F9"/>
        <rect x="20" y="24" width="24" height="18" rx="9" fill="#24324A"/>
        <path d="M24 30c1-2.5 3-4 6-4.5" stroke="#8FB3E0" stroke-width="2.2" stroke-linecap="round" fill="none"/>
        <circle cx="38" cy="36" r="1.4" fill="#8FB3E0"/>`,
    },
    robot: {
      nama: "Robot", grup: "fantasi",
      g: `<path d="M32 12v6" stroke="#9AA6B0" stroke-width="2"/><circle cx="32" cy="11" r="2.6" fill="#E2614F"/>
        <path d="M14 64c1-8 7-11 18-11s17 3 18 11z" fill="#9AA6B0"/>
        <rect x="28" y="47" width="8" height="7" fill="#7D8892"/>
        <rect x="13" y="30" width="5" height="10" rx="2" fill="#7D8892"/><rect x="46" y="30" width="5" height="10" rx="2" fill="#7D8892"/>
        <rect x="17" y="18" width="30" height="30" rx="7" fill="#C5CFD7"/>
        <rect x="21" y="25" width="22" height="11" rx="5.5" fill="${D}"/>
        <circle cx="27" cy="30.5" r="2.6" fill="#5FE0E8"/><circle cx="37" cy="30.5" r="2.6" fill="#5FE0E8"/>
        <g fill="#7D8892"><rect x="24" y="40" width="3" height="3" rx="1"/><rect x="28.5" y="40" width="3" height="3" rx="1"/><rect x="33" y="40" width="3" height="3" rx="1"/><rect x="37.5" y="40" width="3" height="3" rx="1"/></g>`,
    },
    detektif: {
      nama: "Detektif", grup: "tokoh",
      g: `<path d="M12 64c2-11 9-16 20-16s18 5 20 16z" fill="#1F2430"/>
        <path d="M24 50l8 8 8-8 4 3-12 11-12-11z" fill="#3A4152"/>
        <circle cx="32" cy="36" r="10" fill="#1F2430"/>
        <ellipse cx="32" cy="27" rx="18" ry="3.6" fill="#2C3242"/>
        <path d="M21 27c0-8 4-13 11-13s11 5 11 13z" fill="#2C3242"/>
        <path d="M21.4 23.5h21.2v3H21.4z" fill="#8B6A4E"/>
        <circle cx="43.5" cy="47" r="6.2" fill="#DCE9F5" stroke="#C9A25A" stroke-width="2.4"/>
        <path d="M47.8 51.3l4.6 4.6" stroke="#C9A25A" stroke-width="3" stroke-linecap="round"/>`,
    },
    hantu: {
      nama: "Hantu", grup: "seram",
      g: `<path d="M16 60V34a16 16 0 0 1 32 0v26l-4-3-4 3-4-3-4 3-4-3-4 3-4-3z" fill="#F7F7FB"/>
        <ellipse cx="26.5" cy="34" rx="2.6" ry="3.6" fill="${D}"/><ellipse cx="37.5" cy="34" rx="2.6" ry="3.6" fill="${D}"/>
        <ellipse cx="32" cy="42" rx="2.4" ry="3" fill="${D}"/>
        <circle cx="22" cy="40" r="2.2" fill="#F4B8C8"/><circle cx="42" cy="40" r="2.2" fill="#F4B8C8"/>`,
    },
    kucing: {
      nama: "Kucing Kutu Buku", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#E09A50"/>
        <path d="M17 30l1-14 11 8zM47 30l-1-14-11 8z" fill="#E8A65E"/>
        <path d="M20 27l1-7 5 4zM44 27l-1-7-5 4z" fill="#F6C9A4"/>
        <ellipse cx="32" cy="37" rx="16" ry="14" fill="#EFB06C"/>
        <path d="M28 25l1 5M32 24v6M36 25l-1 5" stroke="#D28A45" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="25.5" cy="37" r="5.2" fill="#FFF8E8" stroke="${D}" stroke-width="1.8"/>
        <circle cx="38.5" cy="37" r="5.2" fill="#FFF8E8" stroke="${D}" stroke-width="1.8"/>
        <path d="M30.7 37h2.6" stroke="${D}" stroke-width="1.8"/>
        <circle cx="25.5" cy="37.5" r="1.8" fill="${D}"/><circle cx="38.5" cy="37.5" r="1.8" fill="${D}"/>
        <path d="M30.5 44h3l-1.5 1.8z" fill="#C2566B"/>
        <path d="M32 45.8v1.5m0 0c-1 1.4-3 1.4-3.6.2m3.6-.2c1 1.4 3 1.4 3.6.2" stroke="${D}" stroke-width="1.2" fill="none" stroke-linecap="round"/>
        <path d="M14 43l8 1M14 47l8-1M50 43l-8 1M50 47l-8-1" stroke="#FFF3E2" stroke-width="1.1" stroke-linecap="round"/>`,
    },
    burunghantu: {
      nama: "Burung Hantu", grup: "hewan",
      g: `<path d="M18 22l3 9 6-5zM46 22l-3 9-6-5z" fill="#7A5B43"/>
        <path d="M16 64V38a16 16 0 0 1 32 0v26z" fill="#9A7556"/>
        <path d="M22 64c0-9 4-15 10-15s10 6 10 15z" fill="#E9D3B4"/>
        <path d="M26 54l2 2 2-2M34 54l2 2 2-2M30 59l2 2 2-2" stroke="#C7A985" stroke-width="1.3" fill="none"/>
        <circle cx="25" cy="38" r="7" fill="#F5EEDF"/><circle cx="39" cy="38" r="7" fill="#F5EEDF"/>
        <circle cx="25" cy="38.5" r="3.4" fill="${D}"/><circle cx="39" cy="38.5" r="3.4" fill="${D}"/>
        <circle cx="26.2" cy="37.2" r="1" fill="#fff"/><circle cx="40.2" cy="37.2" r="1" fill="#fff"/>
        <path d="M29.5 43h5L32 47.5z" fill="#F0A93B"/>`,
    },
    rubah: {
      nama: "Rubah", grup: "hewan",
      g: `<path d="M16 64c1-8 7-11 16-11s15 3 16 11z" fill="#D9692C"/>
        <path d="M24 64c0-6 3-10 8-10s8 4 8 10z" fill="#FBF1E4"/>
        <path d="M14 18l5 18 9-9zM50 18l-5 18-9-9z" fill="#E2793A"/>
        <path d="M17 23l3 9 4-4zM47 23l-3 9-4-4z" fill="#3A2A26"/>
        <path d="M14 32c4-6 10-8 18-8s14 2 18 8c-2 9-9 16-18 18-9-2-16-9-18-18z" fill="#EC8645"/>
        <path d="M14 32c6 3 12 5 14 12l4 6-4 .5C21 47 16 41 14 32zM50 32c-6 3-12 5-14 12l-4 6 4 .5c7-3.5 12-9.5 14-18.5z" fill="#FBF1E4"/>
        <ellipse cx="25" cy="36" rx="2" ry="2.6" fill="${D}"/><ellipse cx="39" cy="36" rx="2" ry="2.6" fill="${D}"/>
        <ellipse cx="32" cy="47.6" rx="2.4" ry="1.8" fill="${D}"/>
        <path d="M45 50c0-2 2.4-3 3.8-1.4C50.2 47 52.6 48 52.6 50c0 2.6-3.8 4.6-3.8 4.6S45 52.6 45 50z" fill="#F06A8C"/>`,
    },
    beruang: {
      nama: "Beruang Penjelajah", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#3F7A5A"/>
        <path d="M27 53l5 7 5-7z" fill="#E0B34A"/>
        <circle cx="19" cy="29" r="5.5" fill="#8A5A3B"/><circle cx="45" cy="29" r="5.5" fill="#8A5A3B"/>
        <circle cx="19" cy="29" r="2.6" fill="#C48E68"/><circle cx="45" cy="29" r="2.6" fill="#C48E68"/>
        <circle cx="32" cy="38" r="14" fill="#9C6A47"/>
        <ellipse cx="32" cy="44" rx="7.5" ry="5.6" fill="#E4C3A0"/>
        <ellipse cx="32" cy="41.6" rx="2.6" ry="1.9" fill="${D}"/>
        <path d="M32 43.4v2.2m0 0c-1 1.2-2.6 1.2-3.2.2m3.2-.2c1 1.2 2.6 1.2 3.2.2" stroke="${D}" stroke-width="1.2" fill="none" stroke-linecap="round"/>
        <circle cx="26.5" cy="36" r="1.9" fill="${D}"/><circle cx="37.5" cy="36" r="1.9" fill="${D}"/>
        <ellipse cx="32" cy="27.5" rx="19" ry="3.4" fill="#C9AE7A"/>
        <path d="M20 27c0-8 5-12 12-12s12 4 12 12z" fill="#D8BE88"/>
        <path d="M20.3 23.2h23.4v3.2H20.3z" fill="#8B5E3C"/>`,
    },
    tawa: {
      nama: "Si Tawa", grup: "seram",
      g: `<circle cx="32" cy="35" r="19" fill="#FFD24D"/>
        <path d="M32 16a19 19 0 0 1 0 38" fill="#F5C232"/>
        <path d="M21.5 31l5-3 -5-3M42.5 31l-5-3 5-3" stroke="${D}" stroke-width="2.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M21 37h22c0 8-5 12-11 12s-11-4-11-12z" fill="${D}"/>
        <path d="M23 37h18v2.5H23z" fill="#fff"/>
        <path d="M27 46c2-2.4 8-2.4 10 0-1.6 1.6-3.4 2.4-5 2.4s-3.4-.8-5-2.4z" fill="#E85D6A"/>
        <circle cx="19.5" cy="39" r="2.6" fill="#F59A6B" opacity=".8"/><circle cx="44.5" cy="39" r="2.6" fill="#F59A6B" opacity=".8"/>`,
    },
    ninja: {
      nama: "Ninja", grup: "tokoh",
      g: `<path d="M14 64c1-9 8-14 18-14s17 5 18 14z" fill="#2B3350"/>
        <path d="M45 27l11-5-3 6 4 4-12-3z" fill="#D9473C"/>
        <circle cx="32" cy="35" r="15" fill="#2B3350"/>
        <path d="M17.4 28.5h29.2v4H17.4z" fill="#D9473C"/>
        <rect x="20" y="34" width="24" height="7.5" rx="3.75" fill="#F3D7BE"/>
        <path d="M23 35.2l5.4 1.4M41 35.2l-5.4 1.4" stroke="${D}" stroke-width="1.7" stroke-linecap="round"/>
        <circle cx="26.5" cy="38.4" r="1.9" fill="${D}"/><circle cx="37.5" cy="38.4" r="1.9" fill="${D}"/>`,
    },
    beo: {
      nama: "Beo Bajak Laut", grup: "tokoh",
      g: `<path d="M16 64c1-9 7-13 16-13s15 4 16 13z" fill="#2FA36B"/>
        <path d="M22 64c0-5 4-8 10-8s10 3 10 8z" fill="#F2C14E"/>
        <ellipse cx="32" cy="37" rx="14" ry="15" fill="#E5483C"/>
        <path d="M18 32c1-9 7-14 14-14s13 5 14 14z" fill="#2B2A33"/>
        <path d="M44 25l9-2-4 5 3 4-9-3z" fill="#2B2A33"/>
        <g fill="#fff"><circle cx="25" cy="24" r="1.3"/><circle cx="32" cy="21.5" r="1.3"/><circle cx="39" cy="24" r="1.3"/></g>
        <circle cx="25.5" cy="37" r="3.6" fill="#fff"/><circle cx="26" cy="37.4" r="1.9" fill="${D}"/>
        <path d="M17 31l30 11" stroke="${D}" stroke-width="1.4"/>
        <ellipse cx="38.5" cy="37" rx="4.4" ry="3.8" fill="${D}"/>
        <path d="M26.5 42h11c0 5-2.8 9.5-5.5 10.5-2.7-1-5.5-5.5-5.5-10.5z" fill="#F2C14E"/>
        <path d="M28.5 47h7c-.8 2.6-2 4.5-3.5 5.2-1.5-.7-2.7-2.6-3.5-5.2z" fill="#D9A12E"/>`,
    },
    unicorn: {
      nama: "Unicorn", grup: "fantasi",
      g: `<path d="M16 64c1-8 7-12 16-12s15 4 16 12z" fill="#F4EEF8"/>
        <circle cx="20" cy="30" r="6" fill="#F49AC1"/><circle cx="44" cy="30" r="6" fill="#8FD3F4"/>
        <circle cx="24" cy="23" r="6" fill="#B79CF0"/><circle cx="40" cy="23" r="6" fill="#F7D774"/>
        <path d="M21 29l-3-9 8 5zM43 29l3-9-8 5z" fill="#fff"/>
        <ellipse cx="32" cy="39" rx="13" ry="15" fill="#fff"/>
        <path d="M29 25l3-15 3 15z" fill="#F2C14E"/>
        <path d="M30 21.5l4-1.6M30.8 17.5l2.6-1.2" stroke="#D9A12E" stroke-width="1.2"/>
        <path d="M24 27c2-4 6-5 9-3-3 1-5 3-5 6z" fill="#F49AC1"/>
        <ellipse cx="32" cy="47.5" rx="8" ry="5.5" fill="#F7D3E3"/>
        <circle cx="29.5" cy="47.5" r="1" fill="#C27B9A"/><circle cx="34.5" cy="47.5" r="1" fill="#C27B9A"/>
        <path d="M24 38.5q2.5 2.6 5 0M35 38.5q2.5 2.6 5 0" stroke="${D}" stroke-width="1.6" fill="none" stroke-linecap="round"/>
        <circle cx="22.5" cy="43" r="2" fill="#F7B8D2"/><circle cx="41.5" cy="43" r="2" fill="#F7B8D2"/>`,
    },
    alien: {
      nama: "Alien", grup: "fantasi",
      g: `<path d="M25 22l-5-9M39 22l5-9" stroke="#7BD389" stroke-width="2.2" stroke-linecap="round"/>
        <circle cx="20" cy="12" r="2.8" fill="#F2E96B"/><circle cx="44" cy="12" r="2.8" fill="#F2E96B"/>
        <path d="M17 64c1-7 6-10 15-10s14 3 15 10z" fill="#6A7BD9"/>
        <path d="M32 18c11 0 17 8 17 17 0 10-8 18-17 18s-17-8-17-18c0-9 6-17 17-17z" fill="#7BD389"/>
        <ellipse cx="25" cy="36" rx="4.6" ry="6.6" transform="rotate(-25 25 36)" fill="${D}"/>
        <ellipse cx="39" cy="36" rx="4.6" ry="6.6" transform="rotate(25 39 36)" fill="${D}"/>
        <circle cx="23.6" cy="33.6" r="1.3" fill="#fff"/><circle cx="37.6" cy="33.6" r="1.3" fill="#fff"/>
        <path d="M29 46q3 2.4 6 0" stroke="#3E7D55" stroke-width="1.6" fill="none" stroke-linecap="round"/>`,
    },
    vampir: {
      nama: "Vampir Kecil", grup: "seram",
      g: `<path d="M8 64l7-17 17 8 17-8 7 17z" fill="#B3263A"/>
        <path d="M20 64c1-6 5-9 12-9s11 3 12 9z" fill="#2B2A33"/>
        <path d="M28 55l4 5 4-5z" fill="#fff"/>
        <ellipse cx="32" cy="38" rx="13" ry="14" fill="#E6E1F0"/>
        <path d="M19 36c-1-10 5-17 13-17s14 7 13 17c-3-4-6-6-9-6l-4 5-4-5c-3 0-6 2-9 6z" fill="#2B2A33"/>
        <ellipse cx="26.5" cy="39" rx="2.1" ry="2.7" fill="#B3263A"/><ellipse cx="37.5" cy="39" rx="2.1" ry="2.7" fill="#B3263A"/>
        <path d="M28 45.5q4 3 8 0" stroke="${D}" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <path d="M29.3 46.4l1.1 2.8 1-2.2zM34.7 46.4l-1.1 2.8-1-2.2z" fill="#fff"/>`,
    },
    labu: {
      nama: "Labu Seram", grup: "seram",
      g: `<path d="M30 22c0-5 2-8 6-9-2 3-2 6-2 9z" fill="#4E7D3A"/>
        <ellipse cx="21" cy="40" rx="11" ry="15" fill="#D46F12"/><ellipse cx="43" cy="40" rx="11" ry="15" fill="#D46F12"/>
        <ellipse cx="32" cy="40" rx="12" ry="16.5" fill="#F08A24"/>
        <path d="M21.5 36l4.5-6.5 4.5 6.5zM33.5 36l4.5-6.5 4.5 6.5z" fill="#3A1F0B"/>
        <path d="M19 43h26c-2 7-7 10-13 10s-11-3-13-10z" fill="#3A1F0B"/>
        <path d="M25 43h4v3.4h-4zM35 43h4v3.4h-4zM30 49.6h4V53h-4z" fill="#F08A24"/>`,
    },
    panda: {
      nama: "Panda", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#2B2A33"/>
        <circle cx="19" cy="25" r="6.5" fill="#2B2A33"/><circle cx="45" cy="25" r="6.5" fill="#2B2A33"/>
        <circle cx="32" cy="37" r="16" fill="#fff"/>
        <ellipse cx="25" cy="36" rx="4.6" ry="5.8" transform="rotate(30 25 36)" fill="#2B2A33"/>
        <ellipse cx="39" cy="36" rx="4.6" ry="5.8" transform="rotate(-30 39 36)" fill="#2B2A33"/>
        <circle cx="25.6" cy="35.6" r="1.6" fill="#fff"/><circle cx="38.4" cy="35.6" r="1.6" fill="#fff"/>
        <ellipse cx="32" cy="43" rx="3" ry="2.2" fill="#2B2A33"/>
        <path d="M32 45v1.6m0 0c-1 1.3-2.8 1.3-3.4.2m3.4-.2c1 1.3 2.8 1.3 3.4.2" stroke="#2B2A33" stroke-width="1.2" fill="none" stroke-linecap="round"/>`,
    },
    penguin: {
      nama: "Penguin", grup: "hewan",
      g: `<path d="M14 64c1-11 8-17 18-17s17 6 18 17z" fill="#26303F"/>
        <path d="M23 64c0-7 4-11 9-11s9 4 9 11z" fill="#fff"/>
        <ellipse cx="32" cy="36" rx="15" ry="16" fill="#26303F"/>
        <path d="M32 26c-7 0-11 5-11 11 0 7 5 12 11 12s11-5 11-12c0-6-4-11-11-11z" fill="#fff"/>
        <path d="M32 26c-3-2-7-2-9 0 2 0 5 1 9 4 4-3 7-4 9-4-2-2-6-2-9 0z" fill="#26303F"/>
        <circle cx="27" cy="36" r="2" fill="${D}"/><circle cx="37" cy="36" r="2" fill="${D}"/>
        <path d="M28.5 40.5h7L32 45z" fill="#F29C38"/>
        <circle cx="24.5" cy="41" r="1.8" fill="#F7B8C8"/><circle cx="39.5" cy="41" r="1.8" fill="#F7B8C8"/>`,
    },
    kelinci: {
      nama: "Kelinci", grup: "hewan",
      g: `<path d="M16 64c1-8 7-11 16-11s15 3 16 11z" fill="#D8D4E6"/>
        <ellipse cx="24" cy="18" rx="5" ry="14" transform="rotate(-12 24 18)" fill="#EEECF5"/>
        <ellipse cx="40" cy="18" rx="5" ry="14" transform="rotate(12 40 18)" fill="#EEECF5"/>
        <ellipse cx="24" cy="18" rx="2.4" ry="10" transform="rotate(-12 24 18)" fill="#F4B8CC"/>
        <ellipse cx="40" cy="18" rx="2.4" ry="10" transform="rotate(12 40 18)" fill="#F4B8CC"/>
        <circle cx="32" cy="40" r="14" fill="#F4F2F9"/>
        <circle cx="26.5" cy="38" r="2" fill="${D}"/><circle cx="37.5" cy="38" r="2" fill="${D}"/>
        <path d="M30 43h4l-2 2z" fill="#E7849F"/>
        <path d="M32 45v1.4m0 0c-1 1.2-2.6 1.2-3.2.2m3.2-.2c1 1.2 2.6 1.2 3.2.2" stroke="${D}" stroke-width="1.1" fill="none" stroke-linecap="round"/>
        <rect x="30.4" y="47.4" width="3.2" height="3" rx=".6" fill="#fff" stroke="#C9C4D8" stroke-width=".6"/>
        <circle cx="23" cy="43.5" r="2.1" fill="#F7C6D6"/><circle cx="41" cy="43.5" r="2.1" fill="#F7C6D6"/>`,
    },
    orangutan: {
      nama: "Orangutan", grup: "hewan",
      g: `<path d="M14 64c1-9 8-13 18-13s17 4 18 13z" fill="#B65A23"/>
        <path d="M16 38c-2-12 6-22 16-22s18 10 16 22c-3 8-9 12-16 12s-13-4-16-12z" fill="#C8682C"/>
        <path d="M24 22c3-4 6-5 8-3 2-2 5-1 8 3-4-1-6 0-8 2-2-2-4-3-8-2z" fill="#B65A23"/>
        <ellipse cx="32" cy="38" rx="11" ry="12" fill="#E8B98A"/>
        <ellipse cx="32" cy="44.5" rx="8.5" ry="5.5" fill="#F1CFA8"/>
        <circle cx="27.5" cy="34.5" r="2" fill="${D}"/><circle cx="36.5" cy="34.5" r="2" fill="${D}"/>
        <circle cx="30.6" cy="41" r=".9" fill="#7A4A2A"/><circle cx="33.4" cy="41" r=".9" fill="#7A4A2A"/>
        <path d="M27 45.5q5 3.4 10 0" stroke="#7A4A2A" stroke-width="1.5" fill="none" stroke-linecap="round"/>`,
    },
    komodo: {
      nama: "Komodo", grup: "hewan",
      g: `<path d="M14 64c1-8 8-12 18-12s17 4 18 12z" fill="#6F7656"/>
        <path d="M26 64l2-6 2 6 2-6 2 6 2-6 2 6z" fill="#8C9470" opacity=".7"/>
        <path d="M14 38c0-10 8-16 18-16s18 6 18 16c0 7-8 12-18 12s-18-5-18-12z" fill="#8A9168"/>
        <path d="M18 32c3-3 7-4 10-2M46 32c-3-3-7-4-10-2" stroke="#6F7656" stroke-width="1.6" fill="none" stroke-linecap="round"/>
        <circle cx="23" cy="32" r="3.6" fill="#F4E07A"/><circle cx="41" cy="32" r="3.6" fill="#F4E07A"/>
        <ellipse cx="23" cy="32" rx="1" ry="2.6" fill="${D}"/><ellipse cx="41" cy="32" rx="1" ry="2.6" fill="${D}"/>
        <circle cx="29" cy="39" r=".9" fill="#4C523A"/><circle cx="35" cy="39" r=".9" fill="#4C523A"/>
        <path d="M20 44q12 4 24 0" stroke="#4C523A" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <path d="M32 45.6v5l-2 3M32 50.6l2 3" stroke="#E9637A" stroke-width="1.8" fill="none" stroke-linecap="round"/>`,
    },
    katak: {
      nama: "Katak", grup: "hewan",
      g: `<path d="M14 64c1-8 8-12 18-12s17 4 18 12z" fill="#4F9E4A"/>
        <circle cx="22" cy="28" r="7.5" fill="#6BBF5F"/><circle cx="42" cy="28" r="7.5" fill="#6BBF5F"/>
        <ellipse cx="32" cy="41" rx="18" ry="12.5" fill="#6BBF5F"/>
        <circle cx="22" cy="27.5" r="4.6" fill="#fff"/><circle cx="42" cy="27.5" r="4.6" fill="#fff"/>
        <circle cx="22.6" cy="28.2" r="2.4" fill="${D}"/><circle cx="41.4" cy="28.2" r="2.4" fill="${D}"/>
        <path d="M20 41q12 9 24 0" stroke="#2F6B2B" stroke-width="2" fill="none" stroke-linecap="round"/>
        <circle cx="19" cy="45" r="2.4" fill="#F49AAE" opacity=".8"/><circle cx="45" cy="45" r="2.4" fill="#F49AAE" opacity=".8"/>
        <circle cx="29.5" cy="37" r=".9" fill="#2F6B2B"/><circle cx="34.5" cy="37" r=".9" fill="#2F6B2B"/>`,
    },
    penyelam: {
      nama: "Penyelam", grup: "tokoh",
      g: `<circle cx="50" cy="15" r="2.4" fill="none" stroke="#fff" stroke-width="1.2" opacity=".8"/><circle cx="54" cy="9" r="1.6" fill="none" stroke="#fff" stroke-width="1.1" opacity=".7"/>
        <path d="M12 64c2-10 10-14 20-14s18 4 20 14z" fill="#3C5A7A"/>
        <path d="M18 46h28l-2 6H20z" fill="#A86E28"/>
        <circle cx="32" cy="33" r="17" fill="#C98A3A" stroke="#A86E28" stroke-width="2"/>
        <circle cx="17.5" cy="34" r="3" fill="#1E3A52" stroke="#E3B35E" stroke-width="1.5"/><circle cx="46.5" cy="34" r="3" fill="#1E3A52" stroke="#E3B35E" stroke-width="1.5"/>
        <circle cx="32" cy="32" r="10" fill="#E3B35E"/><circle cx="32" cy="32" r="7.8" fill="#1E3A52"/>
        <circle cx="29" cy="32" r="1.7" fill="#fff"/><circle cx="35" cy="32" r="1.7" fill="#fff"/>
        <path d="M27.5 28.5c1-1.2 2.4-1.8 4-1.8" stroke="#7FB0D6" stroke-width="1.2" fill="none" stroke-linecap="round"/>
        <g fill="#7A4E1C"><circle cx="32" cy="19.5" r="1.2"/><circle cx="24" cy="42" r="1.2"/><circle cx="40" cy="42" r="1.2"/></g>`,
    },
    pesulap: {
      nama: "Pesulap", grup: "tokoh",
      g: `<path d="M12 64c2-12 10-18 20-18s18 6 20 18z" fill="#2B2A33"/>
        <path d="M27 51l5 3-5 3zM37 51l-5 3 5 3z" fill="#D9473C"/><circle cx="32" cy="54" r="1.6" fill="#B3263A"/>
        <circle cx="32" cy="38" r="11" fill="#17161E"/>
        <circle cx="28" cy="38" r="2" fill="#fff"/><circle cx="36" cy="38" r="2" fill="#fff"/>
        <ellipse cx="32" cy="28.5" rx="17" ry="3.6" fill="#2B2A33"/>
        <rect x="22" y="9" width="20" height="19" rx="1.5" fill="#2B2A33"/>
        <rect x="22" y="22" width="20" height="4" fill="#D9473C"/>
        <path d="M44 52l10-10" stroke="#2B2A33" stroke-width="3" stroke-linecap="round"/><path d="M52 44l2-2" stroke="#fff" stroke-width="3" stroke-linecap="round"/>
        <path d="M57 35l.9 2 2.1.4-1.6 1.4.4 2.1-1.8-1-1.8 1 .4-2.1-1.6-1.4 2.1-.4z" fill="#FFE59A"/>`,
    },
    anjingpilot: {
      nama: "Anjing Pilot", grup: "tokoh",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#6B4A2E"/>
        <path d="M22 52h20l-2 5H24z" fill="#F2F0EA"/><path d="M39 54l9 6-2 2.4-9-5.4z" fill="#F2F0EA"/>
        <ellipse cx="17" cy="40" rx="5" ry="10" fill="#8A5A3B"/><ellipse cx="47" cy="40" rx="5" ry="10" fill="#8A5A3B"/>
        <circle cx="32" cy="38" r="14" fill="#D9A46C"/>
        <ellipse cx="32" cy="45" rx="7.5" ry="5.5" fill="#F1D3AE"/>
        <ellipse cx="32" cy="42.5" rx="2.6" ry="1.9" fill="${D}"/>
        <path d="M32 44.4v1.8m0 0c-1 1.2-2.6 1.2-3.2.2m3.2-.2c1 1.2 2.6 1.2 3.2.2" stroke="${D}" stroke-width="1.2" fill="none" stroke-linecap="round"/>
        <circle cx="26.5" cy="37.5" r="1.9" fill="${D}"/><circle cx="37.5" cy="37.5" r="1.9" fill="${D}"/>
        <path d="M18 34c0-9 6-15 14-15s14 6 14 15c-4-3-9-4-14-4s-10 1-14 4z" fill="#6B4A2E"/>
        <path d="M20 27h24" stroke="#3A3A3A" stroke-width="2"/>
        <circle cx="26" cy="27" r="4" fill="#9ED3E8" stroke="#3A3A3A" stroke-width="2"/><circle cx="38" cy="27" r="4" fill="#9ED3E8" stroke="#3A3A3A" stroke-width="2"/>`,
    },
    ratulebah: {
      nama: "Ratu Lebah", grup: "tokoh",
      g: `<ellipse cx="17" cy="32" rx="7" ry="11" transform="rotate(-25 17 32)" fill="#E6F3FA" opacity=".9"/>
        <ellipse cx="47" cy="32" rx="7" ry="11" transform="rotate(25 47 32)" fill="#E6F3FA" opacity=".9"/>
        <path d="M16 64c1-8 7-12 16-12s15 4 16 12z" fill="#F5C33B"/><path d="M17.5 58.5h29v3.5h-29z" fill="${D}"/>
        <path d="M27 27c-2-5-5-7-8-7M37 27c2-5 5-7 8-7" stroke="${D}" stroke-width="1.8" fill="none" stroke-linecap="round"/>
        <circle cx="19" cy="20" r="2.2" fill="${D}"/><circle cx="45" cy="20" r="2.2" fill="${D}"/>
        <circle cx="32" cy="39" r="13" fill="#F5C33B"/>
        <path d="M24 29l2-8 4 4 2-6 2 6 4-4 2 8z" fill="#FFF1A8" stroke="#D9A12E" stroke-width="1.2" stroke-linejoin="round"/>
        <ellipse cx="27" cy="39" rx="2.2" ry="2.8" fill="${D}"/><ellipse cx="37" cy="39" rx="2.2" ry="2.8" fill="${D}"/>
        <path d="M29 45q3 2.4 6 0" stroke="${D}" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <circle cx="23" cy="43.5" r="2" fill="#F59A6B" opacity=".8"/><circle cx="41" cy="43.5" r="2" fill="#F59A6B" opacity=".8"/>`,
    },
    gajah: {
      nama: "Gajah", grup: "hewan",
      g: `<path d="M14 64c1-7 8-10 18-10s17 3 18 10z" fill="#8F98AB"/>
        <ellipse cx="15" cy="36" rx="10" ry="13" fill="#9AA3B5"/><ellipse cx="49" cy="36" rx="10" ry="13" fill="#9AA3B5"/>
        <ellipse cx="15.5" cy="36" rx="6" ry="9" fill="#C9A9B8"/><ellipse cx="48.5" cy="36" rx="6" ry="9" fill="#C9A9B8"/>
        <ellipse cx="32" cy="34" rx="14" ry="13" fill="#AEB6C6"/>
        <path d="M27.5 40c0 8 .5 14 4.5 18 3 3 7.5 1 7.5-2-3 0-5.5-2-5.5-6V40z" fill="#AEB6C6"/>
        <path d="M30 46h4M30.5 50h4" stroke="#8F98AB" stroke-width="1.2" stroke-linecap="round"/>
        <circle cx="25.5" cy="33" r="2" fill="${D}"/><circle cx="38.5" cy="33" r="2" fill="${D}"/>
        <circle cx="22" cy="38.5" r="2" fill="#E7A9BE" opacity=".8"/><circle cx="42" cy="38.5" r="2" fill="#E7A9BE" opacity=".8"/>`,
    },
    harimau: {
      nama: "Harimau", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#E07A2E"/>
        <circle cx="19" cy="25" r="5.5" fill="#E07A2E"/><circle cx="45" cy="25" r="5.5" fill="#E07A2E"/>
        <circle cx="19" cy="25" r="2.6" fill="#F6D9B8"/><circle cx="45" cy="25" r="2.6" fill="#F6D9B8"/>
        <ellipse cx="32" cy="37" rx="16" ry="14.5" fill="#EE8A38"/>
        <path d="M17 41c4 0 8 2 10 6-4 2-8 1-11-2zM47 41c-4 0-8 2-10 6 4 2 8 1 11-2z" fill="#FBF1E4"/>
        <ellipse cx="32" cy="45" rx="6.5" ry="5" fill="#FBF1E4"/>
        <path d="M32 23v6M27 24l1 4.5M37 24l-1 4.5" stroke="${D}" stroke-width="2" stroke-linecap="round"/>
        <path d="M16.5 34h5M17 38h4M47.5 34h-5M47 38h-4" stroke="${D}" stroke-width="1.8" stroke-linecap="round"/>
        <ellipse cx="26" cy="35.5" rx="2" ry="2.5" fill="${D}"/><ellipse cx="38" cy="35.5" rx="2" ry="2.5" fill="${D}"/>
        <path d="M30 41.5h4l-2 2.2z" fill="#E7849F"/>
        <path d="M32 43.7v1.4m0 0c-1 1.2-2.6 1.2-3.2.2m3.2-.2c1 1.2 2.6 1.2 3.2.2" stroke="${D}" stroke-width="1.2" fill="none" stroke-linecap="round"/>`,
    },
    koala: {
      nama: "Koala", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#8E96A3"/>
        <circle cx="16" cy="30" r="8.5" fill="#A4ACB8"/><circle cx="48" cy="30" r="8.5" fill="#A4ACB8"/>
        <circle cx="16" cy="30" r="5" fill="#E6E2E8"/><circle cx="48" cy="30" r="5" fill="#E6E2E8"/>
        <ellipse cx="32" cy="38" rx="14" ry="13" fill="#A4ACB8"/>
        <ellipse cx="32" cy="41" rx="4.2" ry="5.6" fill="#3A3A44"/>
        <circle cx="25.5" cy="35.5" r="1.9" fill="${D}"/><circle cx="38.5" cy="35.5" r="1.9" fill="${D}"/>
        <path d="M29.5 48.5q2.5 1.6 5 0" stroke="${D}" stroke-width="1.2" fill="none" stroke-linecap="round"/>
        <circle cx="22.5" cy="42" r="2" fill="#F2B8C8" opacity=".8"/><circle cx="41.5" cy="42" r="2" fill="#F2B8C8" opacity=".8"/>`,
    },
    rusa: {
      nama: "Rusa", grup: "hewan",
      g: `<path d="M23 25c-3-5-4-10-2-15M22 17l-5-3M22.5 21h-6.5M41 25c3-5 4-10 2-15M42 17l5-3M41.5 21h6.5" stroke="#7A5233" stroke-width="2.4" fill="none" stroke-linecap="round"/>
        <path d="M16 64c1-8 7-11 16-11s15 3 16 11z" fill="#A8682F"/>
        <ellipse cx="17" cy="32" rx="7" ry="3.6" transform="rotate(-25 17 32)" fill="#B9783F"/>
        <ellipse cx="47" cy="32" rx="7" ry="3.6" transform="rotate(25 47 32)" fill="#B9783F"/>
        <path d="M20 34c0-7 5-11 12-11s12 4 12 11c0 8-5 16-12 16s-12-8-12-16z" fill="#C2803F"/>
        <ellipse cx="32" cy="45.5" rx="6" ry="4.5" fill="#F0DDC2"/>
        <ellipse cx="32" cy="43.6" rx="2.4" ry="1.7" fill="${D}"/>
        <g fill="#F0DDC2"><circle cx="26" cy="28" r="1.1"/><circle cx="38" cy="28" r="1.1"/><circle cx="32" cy="26.5" r="1.1"/></g>
        <circle cx="26.5" cy="35" r="2" fill="${D}"/><circle cx="37.5" cy="35" r="2" fill="${D}"/>`,
    },
    bebek: {
      nama: "Bebek", grup: "hewan",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#F2C93A"/>
        <path d="M29.5 22c0-4 2.5-7 6-7-1.5 2-1.5 4.5 0 7z" fill="#FBE065"/>
        <circle cx="32" cy="36" r="15" fill="#FBE065"/>
        <ellipse cx="32" cy="43" rx="8.5" ry="4.2" fill="#F29C38"/><path d="M24 43h16" stroke="#D97F1E" stroke-width="1.2"/>
        <circle cx="26" cy="34.5" r="2.3" fill="${D}"/><circle cx="38" cy="34.5" r="2.3" fill="${D}"/>
        <circle cx="26.8" cy="33.7" r=".8" fill="#fff"/><circle cx="38.8" cy="33.7" r=".8" fill="#fff"/>
        <circle cx="21.5" cy="40" r="2.2" fill="#F59A6B" opacity=".7"/><circle cx="42.5" cy="40" r="2.2" fill="#F59A6B" opacity=".7"/>`,
    },
    kurakura: {
      nama: "Kura-kura", grup: "hewan",
      g: `<path d="M8 64c2-11 11-16 24-16s22 5 24 16z" fill="#5E8C4A"/>
        <path d="M18 60l7-6 7 3 7-3 7 6M25 54l1-5M39 54l-1-5" stroke="#3F6A32" stroke-width="1.6" fill="none" stroke-linejoin="round"/>
        <ellipse cx="32" cy="37" rx="12" ry="13" fill="#9CCB7C"/>
        <circle cx="27" cy="35.5" r="2.3" fill="${D}"/><circle cx="37" cy="35.5" r="2.3" fill="${D}"/>
        <circle cx="27.8" cy="34.7" r=".8" fill="#fff"/><circle cx="37.8" cy="34.7" r=".8" fill="#fff"/>
        <path d="M28 42q4 3.4 8 0" stroke="#3F6A32" stroke-width="1.6" fill="none" stroke-linecap="round"/>
        <circle cx="23.5" cy="40" r="1.9" fill="#F2B8A0" opacity=".8"/><circle cx="40.5" cy="40" r="1.9" fill="#F2B8A0" opacity=".8"/>`,
    },
    burungapi: {
      nama: "Burung Api", grup: "fantasi",
      g: `<path d="M32 7c3 6 1 9-1 12 4-2 8-1 9 3-3-1-5 0-6 2 3 0 5 2 5 5H25c0-3 2-5 5-5-1-2-3-3-6-2 1-4 5-5 9-3-2-3-3-7-1-12z" fill="#F7B733"/>
        <path d="M6 52c4-11 11-16 18-16l-2 13c-5 0-10 1-16 3z" fill="#E8553A"/>
        <path d="M58 52c-4-11-11-16-18-16l2 13c5 0 10 1 16 3z" fill="#E8553A"/>
        <path d="M16 64c1-8 7-12 16-12s15 4 16 12z" fill="#F07A33"/>
        <path d="M26 64c0-5 3-8 6-8s6 3 6 8z" fill="#F7B733"/>
        <circle cx="32" cy="38" r="12" fill="#F28C38"/>
        <path d="M29 41h6l-3 5z" fill="#F7D35A"/>
        <circle cx="27" cy="36.5" r="2" fill="${D}"/><circle cx="37" cy="36.5" r="2" fill="${D}"/>
        <circle cx="27.7" cy="35.8" r=".7" fill="#fff"/><circle cx="37.7" cy="35.8" r=".7" fill="#fff"/>`,
    },
    jamur: {
      nama: "Jamur Ajaib", grup: "fantasi",
      g: `<path d="M21 64c0-10 4-17 11-17s11 7 11 17z" fill="#F4E9D8"/>
        <path d="M9 36c0-12 10-20 23-20s23 8 23 20c0 3-3 4.5-6 4.5H15c-3 0-6-1.5-6-4.5z" fill="#D9473C"/>
        <g fill="#fff"><circle cx="21" cy="27" r="3.4"/><circle cx="36" cy="23" r="4"/><circle cx="46" cy="32" r="2.8"/><circle cx="29" cy="34" r="2.3"/><circle cx="15" cy="35" r="1.8"/></g>
        <circle cx="28.5" cy="49" r="1.7" fill="${D}"/><circle cx="35.5" cy="49" r="1.7" fill="${D}"/>
        <path d="M30 53q2 1.8 4 0" stroke="${D}" stroke-width="1.3" fill="none" stroke-linecap="round"/>
        <circle cx="25.5" cy="52" r="1.6" fill="#F2A7B5"/><circle cx="38.5" cy="52" r="1.6" fill="#F2A7B5"/>
        <g fill="#FFF3A6"><circle cx="11" cy="48" r="1.3"/><circle cx="53" cy="46" r="1.5"/><circle cx="50" cy="54" r="1"/></g>`,
    },
    bintang: {
      nama: "Bintang Kecil", grup: "fantasi",
      g: `<path d="M32.0 14.0 L38.5 28.1 L53.9 29.9 L42.5 40.4 L45.5 55.6 L32.0 48.0 L18.5 55.6 L21.5 40.4 L10.1 29.9 L25.5 28.1z" fill="#FFD24D" stroke="#F2B630" stroke-width="2" stroke-linejoin="round"/>
        <circle cx="28" cy="38" r="1.9" fill="${D}"/><circle cx="36" cy="38" r="1.9" fill="${D}"/>
        <path d="M29 42.5q3 2.6 6 0" stroke="${D}" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <circle cx="24.5" cy="41.5" r="1.8" fill="#F59A6B" opacity=".8"/><circle cx="39.5" cy="41.5" r="1.8" fill="#F59A6B" opacity=".8"/>
        <g fill="#FFF3A6"><circle cx="10" cy="14" r="1.4"/><circle cx="54" cy="12" r="1.2"/><circle cx="52" cy="56" r="1.4"/></g>`,
    },
    ufo: {
      nama: "Piring Terbang", grup: "fantasi",
      g: `<path d="M24 44h16l9 20H15z" fill="#FFF4B0" opacity=".45"/>
        <path d="M21 35c0-8 5-13 11-13s11 5 11 13z" fill="#A9E4F2" opacity=".9"/>
        <circle cx="32" cy="31" r="5.5" fill="#7BD389"/>
        <circle cx="30" cy="30.5" r="1.3" fill="${D}"/><circle cx="34" cy="30.5" r="1.3" fill="${D}"/>
        <path d="M30 24l-1.5-3.5M34 24l1.5-3.5" stroke="#7BD389" stroke-width="1.3" stroke-linecap="round"/>
        <ellipse cx="32" cy="39" rx="23" ry="7.5" fill="#9AA3B5"/>
        <ellipse cx="32" cy="36.5" rx="22" ry="4.2" fill="#C9D0DC"/>
        <g fill="#F7D35A"><circle cx="17" cy="40.5" r="1.9"/><circle cx="25" cy="42.5" r="1.9"/><circle cx="39" cy="42.5" r="1.9"/><circle cx="47" cy="40.5" r="1.9"/></g>`,
    },
    mumi: {
      nama: "Mumi", grup: "seram",
      g: `<path d="M15 64c1-8 7-11 17-11s16 3 17 11z" fill="#E2D9BF"/>
        <path d="M18 58l28-3M17 62l30-2" stroke="#CFC4A6" stroke-width="2"/>
        <path d="M45 28c4 1 7 4 7 9" stroke="#EFE8D4" stroke-width="3" fill="none" stroke-linecap="round"/>
        <circle cx="32" cy="37" r="15" fill="#EFE8D4"/>
        <path d="M18 29l28-4M17 46l28-3M21 51l22 1" stroke="#CFC4A6" stroke-width="2" fill="none"/>
        <rect x="19.5" y="33" width="25" height="7.5" rx="3.75" fill="#3A3340"/>
        <circle cx="27" cy="36.8" r="1.9" fill="#F7E36B"/><circle cx="37" cy="36.8" r="1.9" fill="#F7E36B"/>`,
    },
    kelelawar: {
      nama: "Kelelawar", grup: "seram",
      g: `<path d="M32 40C26 30 16 28 6 32c3 2 4 5 4 8 3-2 6-2 8 0 1-3 4-4 7-3 0-2 2-3 3-3z" fill="#3E3651"/>
        <g transform="translate(64 0) scale(-1 1)"><path d="M32 40C26 30 16 28 6 32c3 2 4 5 4 8 3-2 6-2 8 0 1-3 4-4 7-3 0-2 2-3 3-3z" fill="#3E3651"/></g>
        <path d="M24.5 34l-1.5-9 6 5.5zM39.5 34l1.5-9-6 5.5z" fill="#4A4060"/>
        <ellipse cx="32" cy="41" rx="9.5" ry="10.5" fill="#4A4060"/>
        <ellipse cx="32" cy="47.5" rx="5" ry="3.6" fill="#6A5F82"/>
        <circle cx="28.5" cy="39.5" r="2.4" fill="#fff"/><circle cx="35.5" cy="39.5" r="2.4" fill="#fff"/>
        <circle cx="28.8" cy="39.9" r="1.3" fill="${D}"/><circle cx="35.2" cy="39.9" r="1.3" fill="${D}"/>
        <path d="M30 44.5l1 1.8 1-1.4 1 1.4 1-1.8" stroke="#fff" stroke-width="1" fill="none" stroke-linejoin="round"/>`,
    },
    roti: {
      nama: "Roti Bakar", grup: "seram",
      g: `<path d="M13 31c0-8 6-13 13-13 3 0 4.5 1 6 2 1.5-1 3-2 6-2 7 0 13 5 13 13 0 3-2 5-4 6v24H17V37c-2-1-4-3-4-6z" fill="#B9773A"/>
        <path d="M17.5 32c0-6 4.5-9.5 9.5-9.5 2.5 0 3.5 1 5 2 1.5-1 2.5-2 5-2 5 0 9.5 3.5 9.5 9.5 0 2-1 3.5-3 4.5V58H20.5V36.5c-2-1-3-2.5-3-4.5z" fill="#F3D9A4"/>
        <rect x="27.5" y="25.5" width="9" height="6" rx="1.5" transform="rotate(-8 32 28.5)" fill="#FFE680"/>
        <circle cx="27" cy="40" r="1.9" fill="${D}"/><circle cx="37" cy="40" r="1.9" fill="${D}"/>
        <path d="M28.5 45h7q-.5 4-3.5 4t-3.5-4z" fill="${D}"/>
        <circle cx="23.5" cy="44" r="2" fill="#F59A6B" opacity=".7"/><circle cx="40.5" cy="44" r="2" fill="#F59A6B" opacity=".7"/>`,
    },
    donat: {
      nama: "Donat", grup: "seram",
      g: `<circle cx="32" cy="36" r="19" fill="#D99A55"/>
        <path d="M32 18.5c9.6 0 17.5 7.6 17.5 17 0 2.4-1.6 3-2.6 1.6-.9-1.3-2.6-1.3-3.2.4-.8 2.1-3 2-3.6-.2-.6-2-2.8-2-3.6 0-1 2.4-3.4 2.4-4.5.2-1-2-3.4-2-4.4 0-1 2.2-3.2 2.4-4 .2-.8-2-2.8-2.4-3.7-.4-.9 1.8-2.8 1.6-3.2-.6-.3-1.4-1.3-2.4-2.4-1-.6.8-1.8.6-1.8-1.2 0-9.4 7.9-16 17.5-16z" fill="#F08DB0"/>
        <ellipse cx="32" cy="31" rx="5.5" ry="4.5" fill="%BG%"/>
        <g stroke-width="1.6" stroke-linecap="round"><path d="M20 27l2-1.5" stroke="#FFF3A6"/><path d="M41 23l2 1" stroke="#8FD3F4"/><path d="M25 21l1.5 1.5" stroke="#B79CF0"/><path d="M44 31l1.5-1.5" stroke="#FFF3A6"/><path d="M37 21.5l-1.8.8" stroke="#7BD389"/></g>
        <circle cx="25" cy="43" r="1.9" fill="${D}"/><circle cx="39" cy="43" r="1.9" fill="${D}"/>
        <path d="M29 46.5q3 2.6 6 0" stroke="${D}" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <circle cx="21.5" cy="47" r="1.9" fill="#F59A6B" opacity=".7"/><circle cx="42.5" cy="47" r="1.9" fill="#F59A6B" opacity=".7"/>`,
    },
  };

  const WARNA = {
    hijau: { nama: "Hijau", hex: "#3F8F6B" },
    biru: { nama: "Biru", hex: "#3E6FA8" },
    ungu: { nama: "Ungu", hex: "#7B5BA6" },
    merah: { nama: "Merah", hex: "#B9534A" },
    jingga: { nama: "Jingga", hex: "#D27C34" },
    kuning: { nama: "Kuning", hex: "#C9A233" },
    merahmuda: { nama: "Merah muda", hex: "#C2628A" },
    abu: { nama: "Abu-abu", hex: "#6B7280" },
    toska: { nama: "Toska", hex: "#2E8B88" },
    birutua: { nama: "Biru tua", hex: "#2F4C80" },
    coklat: { nama: "Cokelat", hex: "#8B5E3C" },
    zaitun: { nama: "Zaitun", hex: "#7C8B3A" },
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let n = 0;

  /** SVG avatar. Tanpa karakter: huruf pertama nama di atas warna latar. */
  function svg(karakter, warna, nama = "", kelas = "avatar") {
    const bg = (WARNA[warna] || WARNA.hijau).hex;
    const id = `av${++n}`;
    const k = K[karakter];
    const isi = k ? k.g.replaceAll("%BG%", bg)
      : `<text x="32" y="33" text-anchor="middle" dominant-baseline="central" font-family="Georgia, serif" font-size="30" font-weight="700" fill="#fff">${esc((nama || "?").trim().charAt(0).toUpperCase() || "?")}</text>`;
    return `<svg class="${kelas}" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><defs><clipPath id="${id}"><circle cx="32" cy="32" r="32"/></clipPath></defs><g clip-path="url(#${id})"><rect width="64" height="64" fill="${bg}"/>${isi}</g></svg>`;
  }

  const GRUP = [["tokoh", "Tokoh"], ["hewan", "Hewan"], ["fantasi", "Fantasi"], ["seram", "Seram & lucu"]];
  window.Avatar = {
    svg,
    karakter: Object.entries(K).map(([id, v]) => ({ id, nama: v.nama, grup: v.grup })),
    grup: GRUP.map(([id, nama]) => ({ id, nama })),
    warna: Object.entries(WARNA).map(([id, v]) => ({ id, ...v })),
  };
})();
