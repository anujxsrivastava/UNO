/* Service worker: shell ko cache karo, API calls hamesha network se. */

var CACHE = "uno-v2";
var SHELL = [
    "/",
    "/index.html",
    "/styles.css",
    "/script.js",
    "/manifest.json",
    "/icons/icon.svg"
];

self.addEventListener("install", function (event) {
    event.waitUntil(
        caches.open(CACHE).then(function (cache) {
            return cache.addAll(SHELL);
        }).then(function () {
            return self.skipWaiting();
        })
    );
});

self.addEventListener("activate", function (event) {
    event.waitUntil(
        caches.keys().then(function (keys) {
            return Promise.all(keys.map(function (key) {
                if (key !== CACHE) return caches.delete(key);
            }));
        }).then(function () {
            return self.clients.claim();
        })
    );
});

self.addEventListener("fetch", function (event) {
    var request = event.request;
    if (request.method !== "GET") return;                 // POST kabhi cache mat karo

    var url = new URL(request.url);
    if (url.origin !== self.location.origin) return;

    // game API hamesha live honi chahiye
    var apiPaths = ["/state", "/play", "/draw", "/pass", "/uno", "/ai-step", "/new", "/next-round", "/reset"];
    if (apiPaths.indexOf(url.pathname) !== -1) {
        event.respondWith(fetch(request));
        return;
    }

    event.respondWith(
        caches.match(request).then(function (cached) {
            var network = fetch(request).then(function (response) {
                if (response && response.status === 200) {
                    var copy = response.clone();
                    caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
                }
                return response;
            }).catch(function () {
                return cached || caches.match("/index.html");
            });
            return cached || network;
        })
    );
});
