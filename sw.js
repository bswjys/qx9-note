/* QX 노트 · 오프라인 캐시 (qx-v1)
 * - 화면(index.html)은 앱 전체가 한 파일이라 이것만 있으면 문제 풀이·암송·기록이 다 열린다.
 * - 열 때는 네트워크 우선 → 새 판이 있으면 받아 두고, 비행기 모드·오프라인이면 캐시로 연다.
 * - 아이콘·manifest·robots 는 캐시 우선.
 */
const CACHE = 'qx-v3';
const ASSETS = [
  './',
  './index.html',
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

function networkFirst(req, cacheKey) {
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
      .then((hit) => hit || caches.match('./index.html')));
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

  if (isDoc) {
    event.respondWith(networkFirst(req, './index.html'));
  } else {
    event.respondWith(cacheFirst(req));
  }
});
