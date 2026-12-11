// Change the release name whenever a file in the offline shell changes.
const CACHE = 'handover-shell-v2';
const ASSETS = [
  '/', '/app.js', '/store.js', '/style.css', '/manifest.webmanifest',
  '/icons/mark.svg', '/icons/ui.svg', '/icons/flight.svg', '/icons/break.svg',
  '/icons/180.png', '/icons/192.png', '/icons/512.png',
  '/fonts/dm-sans-latin.woff2', '/fonts/dm-sans-latin-ext.woff2',
  '/fonts/newsreader-latin.woff2',
];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith('handover-shell-') && name !== CACHE) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  // Only serve the known app shell. Sync always goes directly to the server.
  if (request.method !== 'GET' || url.origin !== self.location.origin ||
      !ASSETS.includes(url.pathname)) return;
  event.respondWith(caches.open(CACHE).then(async cache =>
    (await cache.match(url.pathname)) ?? fetch(request)));
});
