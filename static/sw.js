// Service worker de Shifa AI : rend l'application installable et affiche les notifications.
// Il ne met aucune donnée de santé en cache.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (e) => {
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request).catch(() => new Response(
      '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
      '<body style="font-family:system-ui;padding:24px;font-size:20px">Pas de connexion. Réessayez dans un instant.</body>',
      { headers: { 'Content-Type': 'text/html; charset=utf-8' } })));
  }
});

self.addEventListener('push', (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { corps: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.titre || 'Shifa AI', {
    body: d.corps || '', icon: '/static/icone-192.png', badge: '/static/icone-192.png', lang: 'fr',
    tag: d.cle || undefined, renotify: false, data: { url: d.url || '/' },
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then((fenetres) => {
    for (const f of fenetres) { if (f.url.includes(url) && 'focus' in f) return f.focus(); }
    return clients.openWindow(url);
  }));
});
