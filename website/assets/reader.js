// জোছনার বই — অনলাইনে শুধু পড়ার পাতা
// পাতাগুলো সাংকেতিক অবস্থায় আসে (book/<ছাপ>/pNNN.js), এখানে খুলে canvas এ আঁকা হয়।
// যে পাতাগুলো চোখের সামনে আর তার আশেপাশে, শুধু সেগুলোই আঁকা থাকে; দূরেরগুলো মুছে মেমরি বাঁচানো হয়।
(function () {
  "use strict";
  const B = window.JOSNA_BOOK;
  const $ = (id) => document.getElementById(id);
  const BN = (n) => String(n).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  const EN = (s) => String(s).replace(/[০-৯]/g, (d) => "০১২৩৪৫৬৭৮৯".indexOf(d));
  const pagesEl = $("pages");
  const stage = $("stage");
  if (!B) { pagesEl.innerHTML = '<p class="rd-end">বইটি এখনও যোগ করা হয়নি।</p>'; return; }

  // ── ছোট বার্তা ──
  let toastTimer;
  function toast(text) {
    const t = $("toast");
    t.textContent = text;
    t.style.opacity = "1";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.style.opacity = "0"; }, 2000);
  }

  // ── শুধু পড়া: ডান-ক্লিক, কপি, সেভ, ছাপা, টেনে নেওয়া বন্ধ ──
  const READ_ONLY = "এই বইটি শুধু অনলাইনে পড়ার জন্য";
  const block = (e) => { e.preventDefault(); toast(READ_ONLY); };
  document.addEventListener("contextmenu", block);
  document.addEventListener("dragstart", (e) => e.preventDefault());
  document.addEventListener("copy", block);
  document.addEventListener("cut", block);
  document.addEventListener("selectstart", (e) => { if (e.target !== $("page-in")) e.preventDefault(); });
  document.addEventListener("keydown", (e) => {
    const k = (e.key || "").toLowerCase();
    const mod = e.ctrlKey || e.metaKey;
    if ((mod && ["s", "p", "c", "x", "a", "u"].includes(k) && e.target !== $("page-in")) ||
        (mod && e.shiftKey && ["i", "j", "c", "s"].includes(k)) || k === "f12" || k === "printscreen") {
      block(e);
    }
  }, true);
  window.addEventListener("beforeprint", () => { pagesEl.style.visibility = "hidden"; });
  window.addEventListener("afterprint", () => { pagesEl.style.visibility = ""; });

  // ── পাতার ডেটা আনা ──
  const key = Uint8Array.from(atob(B.k), (c) => c.charCodeAt(0));
  const waiting = new Map();   // পাতা → resolve
  const raw = new Map();       // পাতা → সাংকেতিক লেখা (একবার আনলে আবার আনতে হয় না)
  window.JB = function (n, data) {
    raw.set(n, data);
    const w = waiting.get(n);
    if (w) { waiting.delete(n); w.resolve(data); }
  };
  function fetchPage(n, fresh) {
    if (fresh) raw.delete(n);
    if (raw.has(n)) return Promise.resolve(raw.get(n));
    if (waiting.has(n)) return waiting.get(n).promise;
    let resolve, reject;
    const promise = new Promise((a, b) => { resolve = a; reject = b; });
    waiting.set(n, { promise, resolve });
    const s = document.createElement("script");
    s.src = `${B.dir}/p${String(n).padStart(3, "0")}.js` + (fresh ? `?r=${Date.now()}` : "");
    s.async = true;
    s.onload = () => s.remove();
    s.onerror = () => { s.remove(); waiting.delete(n); reject(new Error("load")); };
    document.head.appendChild(s);
    return promise;
  }
  async function decode(data) {
    const bin = atob(data);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i) ^ key[i & 31];
    const blob = new Blob([bytes], { type: "image/jpeg" });
    if (window.createImageBitmap) return createImageBitmap(blob);
    const url = URL.createObjectURL(blob);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally { URL.revokeObjectURL(url); }
  }

  // ── পাতাগুলোর কাঠামো ──
  const N = B.pages;
  const ratio = B.h / B.w;
  const slots = [];
  for (let n = 1; n <= N; n++) {
    const el = document.createElement("div");
    el.className = "rd-pg";
    el.dataset.n = n;
    el.innerHTML = `<div class="rd-ph">পৃষ্ঠা ${BN(n)}</div>`;
    pagesEl.appendChild(el);
    slots.push({ n, el, canvas: null, state: "empty", width: 0 });
  }

  let zoom = 1;
  let pageW = 0;
  const GAP = () => parseFloat(getComputedStyle(pagesEl).rowGap) || 18;
  function fitWidth() {
    const avail = stage.clientWidth - (innerWidth < 520 ? 16 : 24);
    return Math.max(240, Math.min(avail, 820));
  }
  function layout() {
    pageW = Math.round(fitWidth() * zoom);
    const h = Math.round(pageW * ratio);
    for (const s of slots) { s.el.style.width = pageW + "px"; s.el.style.height = h + "px"; }
    $("zoom-fit").textContent = BN(Math.round(zoom * 100)) + "%";
    $("zoom-out").disabled = zoom <= 0.6;
    $("zoom-in").disabled = zoom >= 2.4;
    for (const s of slots) if (s.state === "drawn" && s.width !== pageW) s.state = "stale";
    update();
  }

  async function draw(s) {
    if (s.state === "loading" || s.state === "drawn") return;
    s.state = "loading";
    let img;
    try {
      img = await decode(await fetchPage(s.n));
    } catch (e) {
      // ব্রাউজারে জমা পুরনো বা ভাঙা ফাইল হতে পারে: একবার ক্যাশ এড়িয়ে নতুন করে আনা
      try {
        img = await decode(await fetchPage(s.n, true));
      } catch (e2) {
        s.state = "failed";
        s.el.querySelector(".rd-ph").textContent = "পাতাটি আনা যায়নি — ইন্টারনেট দেখে আবার চেষ্টা করুন";
        setTimeout(() => { if (s.state === "failed") { s.state = "empty"; update(); } }, 4000);
        return;
      }
    }
    if (s.state !== "loading") { if (img.close) img.close(); return; }   // এর মধ্যে দূরে চলে গেছে
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    const c = s.canvas || document.createElement("canvas");
    c.width = Math.min(Math.round(pageW * dpr), B.w * 2);
    c.height = Math.round(c.width * ratio);
    const ctx = c.getContext("2d");
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, c.width, c.height);
    if (img.close) img.close();
    if (!s.canvas) { s.canvas = c; s.el.appendChild(c); }
    s.width = pageW;
    s.state = "drawn";
    s.el.classList.add("done");
  }
  function clear(s) {
    if (s.canvas) { s.canvas.width = 0; s.canvas.height = 0; s.canvas.remove(); s.canvas = null; }
    s.state = "empty";
    s.el.classList.remove("done");
  }

  // ── এখন কোন পাতা ──
  let current = 1;
  let saveTimer = 0;
  let resizing = false;
  function pageTop(n) { return slots[n - 1].el.offsetTop; }
  function visiblePage() {
    const mid = window.scrollY + innerHeight * 0.35;
    const step = pageW * ratio + GAP();
    const top0 = pageTop(1);
    return Math.min(N, Math.max(1, Math.floor((mid - top0 + GAP()) / step) + 1));
  }
  let raf = 0;
  let fallback = 0;
  function update() {
    cancelAnimationFrame(raf);
    clearTimeout(fallback);
    const run = () => { cancelAnimationFrame(raf); clearTimeout(fallback); refresh(); };
    raf = requestAnimationFrame(run);
    fallback = setTimeout(run, 120);
  }
  function refresh() {
    {
      const p = visiblePage();
      const near = innerHeight > pageW * ratio * 1.5 ? 3 : 2;
      for (const s of slots) if (Math.abs(s.n - p) > 7 && s.state !== "empty") clear(s);
      // চোখের সামনের পাতা আগে, তারপর পরেরটা, তারপর আগেরটা…
      const order = [0, 1, -1, 2, 3, -2, 4, -3].filter((d) => d <= near + 1 && d >= -near);
      for (const d of order) {
        const s = slots[p + d - 1];
        if (s && s.state !== "drawn" && s.state !== "loading" && s.state !== "failed") { if (s.state === "stale") clear(s); draw(s); }
      }
      if (p !== current && !resizing) setCurrent(p);
    }
  }
  function setCurrent(p) {
    current = p;
    const input = $("page-in");
    if (document.activeElement !== input) input.value = BN(p);
    $("prev").disabled = p <= 1;
    $("next").disabled = p >= N;
    $("progress").style.width = (N > 1 ? ((p - 1) / (N - 1)) * 100 : 100) + "%";
    markToc();
    // একটু থিতু হলে তবেই মনে রাখা, যাতে স্ক্রল বা মাপ বদলের মাঝের পাতা জমা না হয়
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { if (current > 1 && !resizing) { try { localStorage.setItem("josna-book-page", String(current)); } catch (e) { /* ব্যক্তিগত মোড */ } } }, 1200);
    if (history.replaceState) history.replaceState(null, "", "#p" + p);
  }
  function goTo(n, smooth) {
    n = Math.min(N, Math.max(1, n | 0));
    const y = pageTop(n) - $("bar").offsetHeight - 10;
    window.scrollTo({ top: Math.max(0, y), behavior: smooth ? "smooth" : "instant" });
    setCurrent(n);
    update();
  }

  // ── সূচিপত্র ──
  const tocList = $("toc-list");
  const tocItems = [];
  for (const t of B.toc) {
    if (t.kind === "part") {
      const li = document.createElement("li");
      li.className = "part";
      li.textContent = t.title;
      tocList.appendChild(li);
    }
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.innerHTML = `<span class="n">${t.kind === "chapter" && t.num ? BN(t.num) : ""}</span><span class="t"></span><span class="p">${BN(t.page || "")}</span>`;
    btn.querySelector(".t").textContent = t.kind === "part" ? "খণ্ডের শুরু" : t.title;
    btn.addEventListener("click", () => { closeToc(); goTo(t.page || 1); });
    li.appendChild(btn);
    tocList.appendChild(li);
    tocItems.push({ page: t.page || 1, btn });
  }
  function markToc() {
    let best = null;
    for (const it of tocItems) if (it.page <= current && (!best || it.page >= best.page)) best = it;
    for (const it of tocItems) it.btn.setAttribute("aria-current", String(it === best));
  }
  const toc = $("toc");
  function openToc() {
    toc.hidden = false; $("shade").hidden = false;
    $("toc-btn").setAttribute("aria-expanded", "true");
    const cur = tocList.querySelector('[aria-current="true"]');
    (cur || tocList.querySelector("button")).focus({ preventScroll: true });
    if (cur) cur.scrollIntoView({ block: "center" });
  }
  function closeToc() {
    toc.hidden = true; $("shade").hidden = true;
    $("toc-btn").setAttribute("aria-expanded", "false");
  }
  $("toc-btn").addEventListener("click", () => (toc.hidden ? openToc() : closeToc()));
  $("toc-close").addEventListener("click", closeToc);
  $("shade").addEventListener("click", closeToc);

  // ── সরঞ্জাম ──
  $("prev").addEventListener("click", () => goTo(current - 1, true));
  $("next").addEventListener("click", () => goTo(current + 1, true));
  const pageIn = $("page-in");
  pageIn.addEventListener("focus", () => pageIn.select());
  pageIn.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const n = parseInt(EN(pageIn.value), 10);
      if (n >= 1 && n <= N) { goTo(n); pageIn.blur(); } else { toast(`১ থেকে ${BN(N)} এর মধ্যে একটি পৃষ্ঠা নম্বর লিখুন`); }
    } else if (e.key === "Escape") { pageIn.value = BN(current); pageIn.blur(); }
  });
  pageIn.addEventListener("blur", () => { pageIn.value = BN(current); });
  function setZoom(z) {
    const keep = current;
    zoom = Math.round(Math.min(2.4, Math.max(0.6, z)) * 10) / 10;
    layout();
    goTo(keep);
  }
  $("zoom-in").addEventListener("click", () => setZoom(zoom + 0.2));
  $("zoom-out").addEventListener("click", () => setZoom(zoom - 0.2));
  $("zoom-fit").addEventListener("click", () => setZoom(1));
  $("full").addEventListener("click", () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => toast("এই ব্রাউজারে পুরো পর্দা চালু করা যায়নি"));
    else toast("এই ব্রাউজারে পুরো পর্দা চালু করা যায় না");
  });
  $("theme").addEventListener("click", () => {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("josna-theme", root.dataset.theme); } catch (e) { /* ব্যক্তিগত মোড */ }
  });
  document.addEventListener("keydown", (e) => {
    if (e.target === pageIn || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "Escape" && !toc.hidden) { closeToc(); return; }
    if (e.key === "ArrowRight" || e.key === "PageDown") { e.preventDefault(); goTo(current + 1, true); }
    else if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); goTo(current - 1, true); }
    else if (e.key === "Home") { e.preventDefault(); goTo(1); }
    else if (e.key === "End") { e.preventDefault(); goTo(N); }
    else if (e.key === "+" || e.key === "=") setZoom(zoom + 0.2);
    else if (e.key === "-") setZoom(zoom - 0.2);
    else if (e.key.toLowerCase() === "t") toc.hidden ? openToc() : closeToc();
    else if (e.key.toLowerCase() === "f") $("full").click();
  });
  // Ctrl + চাকা দিয়ে ব্রাউজারের জুম না, বইয়ের জুম
  stage.addEventListener("wheel", (e) => { if (e.ctrlKey) { e.preventDefault(); setZoom(zoom + (e.deltaY < 0 ? 0.1 : -0.1)); } }, { passive: false });

  window.addEventListener("scroll", update, { passive: true });
  let resizeTimer;
  let keepPage = 0;
  window.addEventListener("resize", () => {
    if (!resizing) { resizing = true; keepPage = current; }
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { layout(); goTo(keepPage); resizing = false; }, 120);
  });

  // ── শুরু ──
  layout();
  const fromHash = /^#p(\d+)$/.exec(location.hash || "");
  let saved = 0;
  try { saved = parseInt(localStorage.getItem("josna-book-page") || "0", 10); } catch (e) { /* ব্যক্তিগত মোড */ }
  if (location.hash === "#toc") { setCurrent(1); openToc(); }
  else if (fromHash) goTo(parseInt(fromHash[1], 10));
  else {
    setCurrent(1);
    if (saved > 1 && saved <= N) {
      $("resume-text").textContent = `আপনি পৃষ্ঠা ${BN(saved)} পর্যন্ত পড়েছিলেন।`;
      $("resume").hidden = false;
      $("resume-go").addEventListener("click", () => { $("resume").hidden = true; goTo(saved); });
      $("resume-no").addEventListener("click", () => { $("resume").hidden = true; });
      setTimeout(() => { $("resume").hidden = true; }, 12000);
    }
  }
  // একই পাতায় ঠিকানা বদলালে (যেমন #p25 বা #toc লিংকে ক্লিক)
  window.addEventListener("hashchange", () => {
    const m = /^#p(\d+)$/.exec(location.hash || "");
    if (m) goTo(parseInt(m[1], 10));
    else if (location.hash === "#toc") openToc();
  });
  update();
})();
