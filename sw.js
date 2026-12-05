// Temporary recovery worker. Keeps FSRS and IndexedDB data intact.
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const name of await caches.keys()) {
    if (name.startsWith('opening-trainer-')) await caches.delete(name);
  }
  await self.clients.claim();
})()));
// No fetch handler: all requests go directly to the network.
