// Rhymer service worker. __VERSION__ is replaced by build_static.py with a content hash, so any change
// to the app shell or data produces a new cache and old caches are deleted on activate.
const VERSION = "__VERSION__";
const CACHE = "rhymer-" + VERSION, FONTS = "rhymer-fonts";
const WORD_INTEGRITY = __WORD_INTEGRITY__;
const ASSETS = __ASSETS__;  // relative to the SW scope (/rhyme-app/)
// Cache Storage is shared across the origin, including separately installed previews.
const manifestURL = new URL("offline-files.json", self.registration.scope).href;
async function previousCaches() {
  const names = [];
  for (const name of await caches.keys()) {
    if (name === CACHE || name === FONTS || !name.startsWith("rhymer-")) continue;
    if (await caches.match(manifestURL, {cacheName: name})) names.push(name);
  }
  return names;
}

async function reuseOfflineData(cache, previous) {
  if (!previous.length) return;
  const files = await (await cache.match(manifestURL)).json();
  // Process one file at a time. A URL alone cannot establish that a shard is current.
  for (const [path, bytes, hash] of files) {
    const url = new URL(path, self.registration.scope);
    for (const name of previous) {
      const response = await caches.match(url, {cacheName: name});
      if (!response?.ok) continue;
      const data = await response.clone().arrayBuffer();
      if (data.byteLength !== bytes) continue;
      const digest = await crypto.subtle.digest("SHA-256", data);
      const actual = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
      if (actual !== hash) continue;
      await cache.put(url, response);
      break;
    }
  }
}

// A previous cache belongs to this scope and is never trusted by URL alone.
async function reuseVerifiedCore(cache, asset, previous) {
  const expected = WORD_INTEGRITY[asset];
  if (!expected) return false;
  const url = new URL(asset, self.registration.scope);
  for (const name of previous) {
    const response = await caches.match(url, {cacheName: name});
    if (!response?.ok) continue;
    const digest = await crypto.subtle.digest("SHA-256", await response.clone().arrayBuffer());
    const actual = "sha256-" + btoa(String.fromCharCode(...new Uint8Array(digest)));
    if (actual !== expected) continue;
    await cache.put(url, response);
    return true;
  }
  return false;
}

async function fillCore(cache, previous) {
  const remaining = [];
  // Verify cached data serially so upgraded mobile clients don't allocate all
  // decompressed dictionary shards simultaneously.
  for (const asset of ASSETS) {
    if (!await reuseVerifiedCore(cache, asset, previous)) remaining.push(asset);
  }
  // Integrity-bound responses may use the browser HTTP cache: the page may
  // already have downloaded the exact shard during its first visit. If a
  // stale or invalid cache is returned, revalidate once with reload + SRI.
  // Shell files without a pinned digest always use reload.
  const results = await Promise.allSettled(remaining.map(async asset => {
    const integrity = WORD_INTEGRITY[asset] || "";
    const request = mode => new Request(asset, {cache:mode,integrity});
    if (!integrity) return cache.add(request("reload"));
    try { await cache.add(request("default")); }
    catch (error) { await cache.add(request("reload")); }
  }));
  const failed = results.find(r => r.status === "rejected");
  if (failed) throw failed.reason;
}

async function install() {
  const cache = await caches.open(CACHE);
  try {
    const previous = await previousCaches();
    await fillCore(cache, previous);
    await reuseOfflineData(cache, previous);
  } catch (error) {
    // A failed upgrade (e.g. insufficient storage) must leave the active pack intact.
    await caches.delete(CACHE);
    throw error;
  }
  await self.skipWaiting();
}
self.addEventListener("install", e => e.waitUntil(install()));
self.addEventListener("activate", e => {
  e.waitUntil(previousCaches().then(names => Promise.all(names.map(name => caches.delete(name))))
    .then(() => self.clients.claim()));
});
self.addEventListener("message", e => { if (e.data === "version") e.source.postMessage({version: VERSION}); });
self.addEventListener("fetch", e => {
  const req = e.request; if (req.method !== "GET" || req.cache === "no-store") return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    // Cache first so the shell opens offline. If that entry is missing and the network fails,
    // fall back to any cached copy instead of rejecting the fetch (which blanks the app).
    const scopePath = new URL(self.registration.scope).pathname;
    if (url.pathname === scopePath + "update.html" || url.pathname.startsWith(scopePath + "phone/")) return;
    const shell = req.mode === "navigate" &&
      (url.pathname === scopePath || url.pathname === scopePath + "index.html");
    const key = shell ? self.registration.scope : req;
    e.respondWith((async () => {
      const c = await caches.open(CACHE);
      const hit = await c.match(key);
      if (hit && req.cache !== "reload") return hit;
      try {
        const r = await fetch(req);
        if (r.ok && url.pathname.startsWith(scopePath)) {
          c.put(key, r.clone()).catch(() => {});
        }
        if (r.ok || !hit) return r;
        return hit;
      } catch (err) {
        if (hit) return hit;
        return new Response("offline", {status: 503, headers: {"Content-Type": "text/plain; charset=utf-8"}});
      }
    })());
  } else if (/fonts\.(googleapis|gstatic)\.com$/.test(url.hostname)) {
    e.respondWith(caches.open(FONTS).then(c => c.match(req).then(hit => {
      const net = fetch(req).then(r => { if (r.ok || r.type === "opaque") c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    })));
  }
});
