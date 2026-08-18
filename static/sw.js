/* Service worker.

   HTML/CSS/JS hamesha network se pehle - warna naya version deploy karne par
   log purana cached page dekhte rahte hain. Cache sirf offline ke liye.

   NOTE: koi bhi shell file badlo to CACHE ka naam badalna zaroori hai. */

var CACHE = "uno-v4";
var SHELL = [
    "/",
    "/index.html",
    "/styles.css",
    "/script.js",
    "/manifest.json",
    "/icons/icon.svg"
];

// game API kabhi cache nahi hoti
var API_PATHS = ["/state", "/play", "/draw", "/pass", "/uno", "/ai-step",
                 "/new", "/next-round", "/reset"];

self.addEventListener("install", function (event) {
    event.waitUntil(
        caches.open(CACHE)
            .then(function (cache) { return cache.addAll(SHELL); })
            .then(function () { return self.skipWaiting(); })
    );
});

self.addEventListener("activate", function (event) {
    event.waitUntil(
        caches.keys().then(function (keys) {
            return Promise.all(keys.map(function (key) {
                if (key !== CACHE) return caches.delete(key);   // purana cache hatao
            }));
        }).then(function () { return self.clients.claim(); })
    );
});

self.addEventListener("fetch", function (event) {
    var request = event.request;
    if (request.method !== "GET") return;

    var url = new URL(request.url);
    if (url.origin !== self.location.origin) return;

    // online play aur game state hamesha live
    if (API_PATHS.indexOf(url.pathname) !== -1 || url.pathname.indexOf("/online/") === 0) {
        event.respondWith(fetch(request));
        return;
    }

    // app shell: pehle network, na mile to cache (offline)
    event.respondWith(
        fetch(request).then(function (response) {
            if (response && response.status === 200) {
                var copy = response.clone();
                caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
            }
            return response;
        }).catch(function () {
            return caches.match(request).then(function (cached) {
                return cached || caches.match("/index.html");
            });
        })
    );
});
