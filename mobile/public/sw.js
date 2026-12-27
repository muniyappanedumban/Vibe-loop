// LoopVib web: the shell opens without a network (27 Dec). Only this page and its own build files are kept; nothing a person reads
// (answers of the server, pictures, sockets) is ever kept here. Build files carry a hash in their name, so what is kept is never stale;
// the page itself is asked from the network first and the kept copy is shown only when the network fails.
const KEEP = 'lv-shell-v1';
const ours = (u) => u.origin === self.location.origin && (u.pathname === '/' || u.pathname === '/index.html' || u.pathname.startsWith('/_expo/static/') || /\.(ico|png|svg|woff2?)$/.test(u.pathname));
const never = (u) => u.pathname.startsWith('/api') || u.pathname.startsWith('/ws') || u.pathname.startsWith('/media') || u.pathname.startsWith('/hls');
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== KEEP).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('message', (e) => { if (e.data === 'lv-shell-off') e.waitUntil(caches.delete(KEEP).then(() => self.registration.unregister())); });
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || never(u) || !ours(u)) return;
  const page = u.pathname === '/' || u.pathname === '/index.html' || e.request.mode === 'navigate';
  e.respondWith((async () => {
    const c = await caches.open(KEEP);
    if (!page) { const hit = await c.match(e.request); if (hit) return hit; const r = await fetch(e.request); if (r.ok) c.put(e.request, r.clone()); return r; }
    try { const r = await fetch(e.request); if (r.ok) c.put('/index.html', r.clone()); return r; }
    catch (err) { const hit = await c.match('/index.html'); if (hit) return hit; throw err; }
  })());
});
