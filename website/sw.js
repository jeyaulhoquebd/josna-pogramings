// জোছনার ওয়েবসাইটের সার্ভিস ওয়ার্কার: একবার খোলার পর "এখনই চেষ্টা করুন" ইন্টারনেট ছাড়াও চলে।
//   * পাতা আর assets: আগে নেটওয়ার্ক, না পেলে জমানো কপি (তাই নতুন সংস্করণ সাথে সাথে আসে)
//   * ব্রাউজারের পাইথন (Pyodide, CDN থেকে) আর ফন্ট: আগে জমানো কপি — এগুলো বদলায় না, তাই একবার নামালেই হয়
//   * বই (book/) আর ইনস্টলার (downloads/) জমানো হয় না
const VERSION = "josna-v4";
const SHELL = `${VERSION}-shell`;
const RUNTIME = `${VERSION}-runtime`;
const PRECACHE = [
  "./", "index.html", "download.html", "playground.html", "learn.html", "share.html", "manifest.webmanifest",
  "assets/styles.css", "assets/extra.css", "assets/script.js", "assets/i18n.js", "assets/editor.js", "assets/josna-words.js", "assets/josna-files.js",
  "assets/blocks.js", "assets/blocks.css", "assets/share.js", "assets/video.js", "packages/index.json", "projects/index.json",
  "assets/logo.svg", "assets/logo.png", "assets/favicon.ico",
];
const IMMUTABLE = [/^https:\/\/cdn\.jsdelivr\.net\/npm\/pyodide@/, /^https:\/\/fonts\.(googleapis|gstatic)\.com\//];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (IMMUTABLE.some((re) => re.test(req.url))) {
    e.respondWith(caches.open(RUNTIME).then(async (c) => {
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) c.put(req, res.clone());
      return res;
    }));
    return;
  }
  if (url.origin !== location.origin) return;
  if (url.pathname.includes("/book/") || url.pathname.includes("/downloads/") || url.pathname.endsWith("book.html")) return;
  e.respondWith(fetch(req).then((res) => {
    if (res.ok && res.type === "basic") caches.open(SHELL).then((c) => c.put(req, res.clone()));
    return res;
  }).catch(async () => (await caches.match(req, { ignoreSearch: true })) ||
    (req.mode === "navigate" ? caches.match("index.html") : Response.error())));
});
