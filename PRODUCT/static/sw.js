/* Service worker Bookshelf: aplikasi tetap terbuka saat offline, dan buku yang pernah dibuka
   tetap bisa dibaca.

   Strategi:
   - kode & halaman (HTML/JS/CSS) : jaringan dulu, cadangan dari cache (selalu versi terbaru saat online)
   - data API                      : jaringan dulu, cadangan dari cache
   - sampul, halaman komik, berkas : cache dulu (alamatnya berversi ?v=, jadi aman disimpan lama)
   - /api/admin, /api/akun, /opds  : tidak pernah disimpan (data pribadi / katalog untuk aplikasi lain) */
const VERSI = "v28";
const SHELL = `bookshelf-shell-${VERSI}`;
const DATA = `bookshelf-data-${VERSI}`;
const MEDIA = `bookshelf-media-${VERSI}`;
const SHELL_FILES = [
  "/", "/static/style.css", "/static/script.js", "/static/store.js", "/static/akun.js", "/static/avatar.js", "/static/i18n.js", "/static/halus.js",
  "/static/reader.html", "/static/reader.css", "/static/reader.js", "/static/terjemah.js",
  "/static/vendor/epub.min.js", "/static/vendor/jszip.min.js",
  "/static/vendor/pdfjs/pdf.min.mjs", "/static/vendor/pdfjs/pdf.worker.min.mjs",
  "/static/fonts/fonts.css", "/static/fonts/figtree-latin-wght-normal.woff2",
  "/static/fonts/newsreader-latin-opsz-normal.woff2", "/static/fonts/literata-latin-opsz-normal.woff2",
  "/static/icons/icon-192.png", "/manifest.webmanifest",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const key of await caches.keys()) if (![SHELL, DATA, MEDIA].includes(key)) await caches.delete(key);
    await self.clients.claim();
  })());
});

const isMedia = (p) => /^\/api\/books\/\d+\/(cover|file|pages\/\d+)$/.test(p);

async function networkFirst(req, cacheName, fallbackUrl) {
  const cache = await caches.open(cacheName);
  try {
    const res = await fetch(req);
    if (res.ok && res.status === 200) cache.put(req, res.clone());
    return res;
  } catch (err) {
    const hit = (await cache.match(req)) || (await caches.match(req, { ignoreSearch: false }));
    if (hit) return hit;
    if (fallbackUrl) {
      const fb = await caches.match(fallbackUrl);
      if (fb) return fb;
    }
    throw err;
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(MEDIA);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok && res.status === 200) cache.put(req, res.clone());
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin || url.pathname.startsWith("/api/admin") || url.pathname === "/admin") return;
  // data akun (pribadi) dan katalog OPDS tidak disimpan di cache
  if (url.pathname.startsWith("/api/akun") || url.pathname.startsWith("/api/sinkron") || url.pathname.startsWith("/opds")) return;
  if (req.headers.has("range")) return; // permintaan sebagian (video/PDF besar) langsung ke jaringan

  if (req.mode === "navigate") {
    const fallback = url.pathname.startsWith("/baca/") ? "/static/reader.html" : "/";
    e.respondWith(networkFirst(req, DATA, fallback));
  } else if (isMedia(url.pathname)) {
    e.respondWith(cacheFirst(req));
  } else if (url.pathname.startsWith("/api/")) {
    e.respondWith(networkFirst(req, DATA));
  } else {
    e.respondWith(networkFirst(req, SHELL));
  }
});
