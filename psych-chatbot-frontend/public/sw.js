
// This is a basic Service Worker to allow PWA installation
self.addEventListener('install', (event) => {
  console.log('SoulSync Service Worker: Installed');
});

self.addEventListener('fetch', (event) => {
  // This allows the app to load faster by intercepting requests
  event.respondWith(fetch(event.request));
});