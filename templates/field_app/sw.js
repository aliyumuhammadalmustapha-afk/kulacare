/* KulaCare Service Worker — Precaches 100% of Field App Shell for Offline Use */
const CACHE_NAME = "kulacare-shell-v10";

const PRECACHE_URLS = [
  "/app/",
  "/app/login/",
  "/manifest.json",
  "/static/css/kulacare.css",
  "/static/icons/icon-192.svg",
  "/static/icons/icon-512.svg",
  "/static/js/vendor/alpine.min.js",
  "/static/js/vendor/dexie.min.js",
  "/static/js/app/db.js",
  "/static/js/app/i18n.js",
  "/static/js/app/triage-engine.js",
  "/static/js/app/sync.js",
  "/static/js/app/app.js",
  "/static/i18n/en.json",
  "/static/i18n/ha.json",
  "/static/i18n/pcm.json",
  "/static/rules/rules_v1.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  // Never intercept non-GET, API calls, Dashboard, or Django Admin
  if (
    event.request.method !== "GET" ||
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/dashboard/") ||
    url.pathname.startsWith("/admin/")
  ) {
    return;
  }

  // Cache-first for precached field app shell & static assets
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((networkRes) => {
        if (networkRes && networkRes.status === 200 && url.origin === self.location.origin) {
          const copy = networkRes.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return networkRes;
      });
    })
  );
});
