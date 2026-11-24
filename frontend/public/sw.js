// Cache only the application shell. Never cache API requests, messages or keys.
const CACHE = 'qingliao-shell-v1'
self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const name of await caches.keys()) if (name.startsWith('qingliao-shell-') && name !== CACHE) await caches.delete(name)
  await self.clients.claim()
})()))
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request).then(response => {
      if (response.ok) { const copy = response.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put('/', copy))) }
      return response
    }).catch(async () => (await caches.match('/')) || new Response('暂时离线，请连接网络后再打开青聊。', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } })))
  } else if (url.pathname.startsWith('/assets/') || /\/icon.*\.(png|svg)$/.test(url.pathname)) {
    e.respondWith(caches.match(e.request).then(saved => saved || fetch(e.request).then(response => {
      if (response.ok) { const copy = response.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put(e.request, copy))) }
      return response
    })))
  }
})
