// জোছনার টিউটোরিয়াল ভিডিও: চাপলে তবেই নামে, মোবাইলে অ্যাডাপটিভ (HLS), কম্পিউটারে পুরো HD,
// অধ্যায়ে চাপলে সেই জায়গায় যায়, আর আগে যেখানে থেমেছিলেন সেখান থেকে চালানো যায়।
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const video = $("vvideo");
  const facade = $("vfacade");
  if (!video || !facade) return;

  const CLD = "https://res.cloudinary.com/dvdkddufg/video/upload/";
  const ID = "v1794205871/Svsprx_HCl5x0HxkqfKftw_bjytv1";
  const SRC = {
    hls: CLD + "sp_auto/" + ID + ".m3u8",          // অ্যাডাপটিভ: ২৭০p থেকে ১০৮০p, ইন্টারনেট অনুযায়ী নিজে বদলায়
    hd: CLD + ID + ".mp4",                          // মূল ১০৮০p
    sd: CLD + "q_auto,w_1280/" + ID + ".mp4",       // হালকা ৭২০p (শেষ ভরসা)
  };
  const HLS_JS = "https://cdnjs.cloudflare.com/ajax/libs/hls.js/1.5.13/hls.min.js";
  const KEY = "josna-video-pos";
  const BN = (s) => String(s).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  const mmss = (t) => BN(Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0"));

  let started = false;
  let hls = null;
  let tried = [];

  function saveData() {
    const c = navigator.connection;
    return !!(c && (c.saveData || /(^|-)2g$/.test(c.effectiveType || "")));
  }
  function bigScreen() {
    return window.matchMedia("(min-width: 1024px) and (pointer: fine)").matches && !saveData();
  }
  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src; s.async = true;
      s.onload = resolve; s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  // কোন উৎস থেকে চালাব
  async function attach(kind) {
    tried.push(kind);
    if (hls) { hls.destroy(); hls = null; }
    if (kind === "hls") {
      // আগে hls.js (প্রায় সব ব্রাউজার, নতুন iPhone ও), না চললে ব্রাউজারের নিজের HLS (পুরনো iPhone)
      try { await loadScript(HLS_JS); } catch (e) { /* CDN না এলে নিচে নিজের HLS দেখি */ }
      if (!window.Hls || !window.Hls.isSupported()) {
        if (video.canPlayType("application/vnd.apple.mpegurl")) { video.src = SRC.hls; return; }
        throw new Error("hls");
      }
      // কম্পিউটারে পুরো ১০৮০p পর্যন্ত; মোবাইলে পর্দার মাপের চেয়ে বড় মান নয় (ডেটা বাঁচে)
      hls = new window.Hls({ capLevelToPlayerSize: !bigScreen(), startLevel: -1, maxBufferLength: 30 });
      hls.on(window.Hls.Events.ERROR, (_, data) => { if (data.fatal) fallback(); });
      hls.loadSource(SRC.hls);
      hls.attachMedia(video);
      return;
    }
    video.src = SRC[kind];
  }
  async function fallback() {
    const order = ["hls", "hd", "sd"].filter((k) => !tried.includes(k));
    const next = order[0];
    if (!next) return;
    const t = video.currentTime || 0;
    try { await attach(next); } catch (e) { return fallback(); }
    video.addEventListener("loadedmetadata", () => { if (t) video.currentTime = t; video.play().catch(() => {}); }, { once: true });
  }

  async function start(at) {
    if (started) {
      if (at !== undefined) { video.currentTime = at; video.play().catch(() => {}); }
      return;
    }
    started = true;
    facade.classList.add("loading");
    video.preload = "auto";   // চাপার পরেই নামা শুরু (আগে কিছুই নামে না)
    try { await attach("hls"); } catch (e) { await attach(bigScreen() ? "hd" : "sd"); }
    video.hidden = false;
    facade.hidden = true;
    $("vresume").hidden = true;
    const seekTo = at || 0;
    if (seekTo) {
      const seek = () => { video.currentTime = seekTo; };
      if (video.readyState >= 1) seek(); else video.addEventListener("loadedmetadata", seek, { once: true });
    }
    video.play().catch(() => { /* কিছু ব্রাউজার নিজে চালাতে দেয় না — তখন প্লে বোতাম চাপলেই হবে */ });
  }
  video.addEventListener("error", () => { if (started) fallback(); });

  facade.addEventListener("click", () => start());

  // অধ্যায়
  const chapters = [...document.querySelectorAll("#vchapters button")];
  const times = chapters.map((b) => parseFloat(b.dataset.t));
  chapters.forEach((b, i) => b.addEventListener("click", () => {
    start(times[i]);
    if (window.matchMedia("(max-width: 1023px)").matches) $("vplayer").scrollIntoView({ behavior: "smooth", block: "center" });
  }));
  let lastSave = 0;
  video.addEventListener("timeupdate", () => {
    const t = video.currentTime;
    let cur = 0;
    for (let i = 0; i < times.length; i++) if (t >= times[i] - 0.3) cur = i;
    chapters.forEach((b, i) => b.setAttribute("aria-current", String(i === cur)));
    if (Date.now() - lastSave > 3000) {
      lastSave = Date.now();
      try { localStorage.setItem(KEY, String(t > 10 && t < (video.duration || 1e9) - 15 ? Math.floor(t) : 0)); } catch (e) { /* ব্যক্তিগত মোড */ }
    }
  });
  video.addEventListener("ended", () => { try { localStorage.setItem(KEY, "0"); } catch (e) { /* ব্যক্তিগত মোড */ } });

  // আগে যেখানে থেমেছিলেন
  let saved = 0;
  try { saved = parseInt(localStorage.getItem(KEY) || "0", 10); } catch (e) { /* ব্যক্তিগত মোড */ }
  if (saved > 10) {
    $("vresume-text").textContent = "আপনি " + mmss(saved) + " পর্যন্ত দেখেছিলেন।";
    $("vresume").hidden = false;
    $("vresume-go").addEventListener("click", () => start(saved));
  }

  // অন্য কোথাও স্ক্রল করে গেলে মোবাইলে ভিডিও থামানো (ডেটা বাঁচাতে)
  if ("IntersectionObserver" in window) {
    new IntersectionObserver((entries) => {
      for (const en of entries) if (!en.isIntersecting && !video.paused && !document.fullscreenElement && !bigScreen()) video.pause();
    }, { threshold: 0.15 }).observe(video);
  }
})();
