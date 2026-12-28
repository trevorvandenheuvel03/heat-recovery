/* Heat Recovery offline cache. The app is one page, so the whole app works without a connection once installed. */
const CACHE = "heat-recovery-2.0.1-8860931e64";
const FILES = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith("heat-recovery-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("message", e => { if (e.data === "skip") self.skipWaiting(); });
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  if (req.mode === "navigate") {
    // The newest page when the site answers. An error page or a Wi-Fi login page must not replace the stored app.
    e.respondWith(fetch(req).then(r => {
      if (!r.ok || r.redirected || !/text\/html/.test(r.headers.get("content-type") || "")) return caches.match("index.html", { ignoreSearch: true }).then(hit => hit || r);
      const copy = r.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put("index.html", copy))); return r;
    }).catch(() => caches.match("index.html", { ignoreSearch: true })));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req)));
});
