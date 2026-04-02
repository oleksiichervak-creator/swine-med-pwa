const CACHE_NAME = 'swine-med-v2';

// Всё что кэшируем для офлайн работы
const STATIC_ASSETS = [
  '/',
  '/menu',
  '/page/add-injection',
  '/page/add-plan',
  '/page/today',
  '/page/add-observation',
  '/page/observations',
  '/page/check-sl',
  '/static/css/main.css',
  '/static/js/db.js',
  '/static/js/sync.js',
  '/static/js/app.js',
  '/static/manifest.json',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
];

// ── INSTALL — кэшируем все страницы ──────────────────────────────
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

// ── ACTIVATE — удаляем старый кэш ────────────────────────────────
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

// ── FETCH — главная логика ────────────────────────────────────────
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  // Админ страница — только онлайн, офлайн показываем заглушку
  if (url.pathname.startsWith('/page/administration')) {
    event.respondWith(
      fetch(event.request).catch(() => offlinePage('Administration is not available offline'))
    );
    return;
  }

  // API запросы — сеть первая, при офлайне возвращаем 503
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response(JSON.stringify({ error: 'offline', offline: true }), {
          headers: { 'Content-Type': 'application/json' },
          status: 503,
        })
      )
    );
    return;
  }

  // Страницы и статика — кэш первый, потом сеть
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response.ok) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(c => c.put(event.request, clone));
        }
        return response;
      }).catch(() => caches.match('/') || offlinePage('Page not available offline'));
    })
  );
});

function offlinePage(msg) {
  return new Response(`
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="UTF-8"/>
      <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
      <style>
        body { background:#0f1a0f; color:#e8f5e9; font-family:system-ui;
               display:flex; align-items:center; justify-content:center;
               min-height:100vh; margin:0; flex-direction:column; gap:16px; }
        .icon { font-size:64px; }
        h2 { margin:0; color:#81c784; }
        p  { margin:0; color:#6a9e6a; font-size:.9rem; }
        a  { color:#4caf50; text-decoration:none; border:1px solid #4caf50;
             padding:10px 24px; border-radius:10px; margin-top:8px; }
      </style>
    </head>
    <body>
      <div class="icon">📡</div>
      <h2>You are offline</h2>
      <p>${msg}</p>
      <a href="/menu">← Back to menu</a>
    </body>
    </html>
  `, { headers: { 'Content-Type': 'text/html' } });
}
