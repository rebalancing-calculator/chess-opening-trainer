self.addEventListener('install', e => e.waitUntil(self.skipWaiting()));
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k.startsWith('opening-trainer-')) await caches.delete(k);
  await self.clients.claim();
})()));
// No fetch interception: temporary online-only repair.
