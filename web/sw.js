// Minimal service worker: makes Leon installable and keeps the app shell available offline.
const CACHE='leon-shell-v1';
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['/','/icon.svg','/manifest.json'])));self.skipWaiting();});
self.addEventListener('activate',e=>e.waitUntil(clients.claim()));
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(u.pathname.startsWith('/api/')||e.request.method!=='GET')return; // never cache data
  e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)));
});
