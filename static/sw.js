const CACHE_NAME = "hcm1-pwa-v1";
const CORE_ASSETS = [
  "/",
  "/manifest.webmanifest",
  "/static/hcm-ia-logo.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) =>
      Promise.all(names.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  if (event.request.url.includes("/v1/")) return;

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).catch(() =>
        caches.match("/").then((fallback) => fallback || new Response("HCM-1 offline", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        }))
      );
    })
  );
});
