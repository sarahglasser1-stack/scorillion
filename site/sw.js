// scorillion's offline helper for the web and home-screen app.
// Always tries the network first, so today's game and the weekly data refresh show up right away;
// the saved copy is only used when there's no signal.
const CACHE = "scorillion-v2";
const SHELL = ["./", "index.html", "manifest.webmanifest", "fonts/VT323.woff2", "fonts/PressStart2P.woff2", "icon-192.png", "data/index.json"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
// A new helper also refreshes any scorillion window sitting in the background (a tab or home-screen app left open
// for days keeps running the old game code, and with it an old question list). Windows in use are left alone.
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim())
    .then(() => self.clients.matchAll({ type: "window" }))
    .then(ws => Promise.all(ws.filter(w => w.visibilityState === "hidden" && "navigate" in w).map(w => w.navigate(w.url).catch(() => {})))));
});
self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin) return; // scores (Supabase) always go straight to the network
  // pages always revalidate (an old copy from the browser cache is how old question lists linger)
  const net = req.mode === "navigate" ? fetch(req.url, { cache: "no-cache", credentials: "same-origin" }) : fetch(req);
  e.respondWith(
    net.then(res => {
      if (res.redirected && req.mode === "navigate") return Response.redirect(res.url, 302); // a page can't be answered with a followed redirect
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true }).then(hit => hit || (req.mode === "navigate" ? caches.match("index.html") : Response.error())))
  );
});

// Browser pings (push/send.mjs sends them at 10 AM local, only if you haven't played yet).
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.title || "scorillion", {
    body: d.body || "today's 7 prompts are up. how well do you know ball?",
    icon: "icon-192.png", badge: "icon-192.png", tag: "scorillion-daily", data: { url: d.url || "./" }
  }));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || "./", self.registration.scope).href;
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then(list => {
    for (const c of list) if (c.url.startsWith(self.registration.scope) && "focus" in c) return c.focus();
    return clients.openWindow(url);
  }));
});
