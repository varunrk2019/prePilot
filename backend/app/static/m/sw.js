// Caches the app shell so it opens instantly and works offline (saved answers). API calls and the
// audio connection are never cached.
const CACHE = "preppilot-m-v3";
const SHELL = [
  "./", "index.html", "styles.css", "app.js", "h.js", "store.js", "api.js", "pcm.js", "metrics.js", "speech.js", "vad.js",
  "mic.js", "pcm-worklet.js", "screens/settings.js", "screens/study.js", "screens/practice.js",
  "screens/resume.js", "screens/history.js", "manifest.webmanifest", "icon-192.png", "icon-512.png",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin || !url.pathname.startsWith("/m/")) return;
  // Stale-while-revalidate: show the cached copy now, refresh it in the background.
  e.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const cached = await cache.match(req);
      const fresh = fetch(req).then((res) => {
        if (res && res.ok) cache.put(req, res.clone());
        return res;
      }).catch(() => cached);
      return cached || fresh;
    }),
  );
});
