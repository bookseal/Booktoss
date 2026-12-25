const CACHE = "booktoss-shell-1";
const shell = ["./", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(shell))));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(names =>
  Promise.all(names.filter(n => n.startsWith("booktoss-shell-") && n !== CACHE).map(n => caches.delete(n))))));
self.addEventListener("fetch", e => {
  if (e.request.mode !== "navigate" || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith(fetch(e.request).catch(() => caches.match("./")));
});
