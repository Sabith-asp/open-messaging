/* App-shell cache for the WhatsApp-style UI only. Deliberately never caches
   /send, /messages, or /genesys/outbound — message data must always be live. */
const CACHE_NAME = "wa-shell-v2";
const SHELL_URLS = [
  "/whatsapp",
  "/manifest.json",
  "/static/css/tokens.css",
  "/static/css/whatsapp/layout.css",
  "/static/css/whatsapp/bubbles.css",
  "/static/css/whatsapp/composer.css",
  "/static/css/whatsapp/animations.css",
  "/static/js/whatsapp/api.js",
  "/static/js/whatsapp/theme.js",
  "/static/js/whatsapp/emoji-picker.js",
  "/static/js/whatsapp/message-bubble.js",
  "/static/js/whatsapp/message-list.js",
  "/static/js/whatsapp/composer.js",
  "/static/js/whatsapp/chat-header.js",
  "/static/js/whatsapp/store.js",
  "/static/js/whatsapp/app.js",
  "/static/icons/icon-192.svg",
  "/static/icons/icon-512.svg",
  "/static/icons/feebak-mark.svg"
];

const API_PATHS = ["/send", "/messages", "/genesys/outbound"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);

  if (req.method !== "GET" || API_PATHS.some((p) => url.pathname.startsWith(p))) {
    return; // let the network handle it — never intercept live message traffic
  }

  event.respondWith(
    caches.match(req).then((cached) => {
      const network = fetch(req)
        .then((res) => {
          if (res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
          }
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
