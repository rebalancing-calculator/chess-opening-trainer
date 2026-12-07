const CACHE="opening-trainer-v09-e6d650e63c1708adfe3d", FILES=["assets/index-C7Rjv81R.js","assets/index-Cx1kKI62.css","icon-192.png","icon-512.png","index.html","manifest.webmanifest","refresh-app.html"];
const scope = new URL(self.registration.scope);
const urlFor = p => new URL(p, scope).href;
const urls = new Set(FILES.map(urlFor));
const home = urlFor('index.html');
self.addEventListener('install', e => e.waitUntil((async()=>{
  const c = await caches.open(CACHE);
  // Cache a coherent build before activating. Do not replace working caches on failure.
  await c.addAll([...urls].map(u=>new Request(u,{cache:'reload'})));
  await self.skipWaiting();
})()));
self.addEventListener('activate', e=>e.waitUntil((async()=>{
  // Old hashed files remain on the server; retain prior v09 cache for open tabs.
  const keys=(await caches.keys()).filter(k=>k.startsWith('opening-trainer-v09-') && k!==CACHE);
  for(const k of keys.slice(0,Math.max(0,keys.length-1))) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch', e=>{
  const r=e.request,u=new URL(r.url);
  if(r.method!=='GET'||u.origin!==scope.origin||!u.pathname.startsWith(scope.pathname))return;
  if(r.mode==='navigate'&&(u.pathname===scope.pathname||u.pathname===new URL(home).pathname)){
    e.respondWith((async()=>{
      try{const response=await fetch(r,{cache:'no-store'});if(response.ok)return response;}catch{}
      const cached=await (await caches.open(CACHE)).match(home);
      return cached||new Response('Offline copy unavailable. Connect to the internet.',{status:503});
    })());return;
  }
  if(urls.has(u.href)){
    e.respondWith((async()=>{
      const c=await caches.open(CACHE);
      return (await c.match(r))||fetch(r);
    })());return;
  }
  // A previous page may request an older content-hashed asset.
  if(u.pathname.startsWith(scope.pathname+'assets/')){
    e.respondWith((async()=>{
      try{const res=await fetch(r);if(res.ok)return res;}catch{}
      for(const k of (await caches.keys()).filter(k=>k.startsWith('opening-trainer-v09-'))){const res=await (await caches.open(k)).match(r);if(res)return res;}
      return new Response('Asset unavailable',{status:503});
    })());
  }
});
