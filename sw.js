/* QX 노트 · 오프라인 캐시 (qx-v4)
 * - index.html 은 잠금 화면이다. 문제·암송은 app.enc.json(암호문)에만 있고,
 *   비밀번호로 풀어야 화면에 붙는다.
 * - 화면(index.html)과 암호문(app.enc.json)은 네트워크 우선 → 새 판이 있으면 받아 두고,
 *   비행기 모드·오프라인이면 캐시로 연다.
 * - 아이콘·manifest·robots 는 캐시 우선.
 */
const CACHE = 'qx-v11';
const ASSETS = [
  './',
  './index.html',
  './app.enc.json',
  './manifest.webmanifest',
  './icon-180.png',
  './icon-192.png',
  './icon-512.png',
  './icon-1024.png',
  './apple-touch-icon.png',
  './robots.txt'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => Promise.all(ASSETS.map((url) => cache.add(url).catch(() => null))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k.startsWith('qx-') && k !== CACHE).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

/* 네트워크 우선 — 실패하면 그 요청의 캐시로, 그것도 없으면 fallback(있을 때만) */
function networkFirst(req, cacheKey, fallbackKey) {
  return fetch(req, { cache: 'no-cache' })
    .then((res) => {
      if (res && res.ok) {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(cacheKey, copy)).catch(() => {});
      }
      return res;
    })
    .catch(() => caches.match(cacheKey, { ignoreSearch: true })
      .then((hit) => hit || caches.match(req))
      .then((hit) => hit || (fallbackKey ? caches.match(fallbackKey) : null))
      .then((hit) => hit || Response.error()));
}

function cacheFirst(req) {
  return caches.match(req, { ignoreSearch: true })
    .then((hit) => hit || fetch(req).then((res) => {
      if (res && res.ok) {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
      }
      return res;
    }));
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const path = url.pathname;
  const isDoc = req.mode === 'navigate' || /\/$/.test(path) || /\/index\.html$/.test(path);
  const isPayload = /\/app\.enc\.json$/.test(path);

  if (isDoc) {
    /* 새 잠금 화면이 올라오면 예전 화면 대신 바로 이것을 연다 */
    event.respondWith(networkFirst(req, './index.html', './index.html'));
  } else if (isPayload) {
    /* 암호문도 늘 새로 받는다 — 오프라인일 때만 캐시 */
    event.respondWith(networkFirst(req, './app.enc.json', null));
  } else {
    event.respondWith(cacheFirst(req));
  }
});
