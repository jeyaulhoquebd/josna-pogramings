// জোছনার ওয়েবসাইটের সাধারণ স্ক্রিপ্ট (সব পাতায়): কপি, থিম, মোবাইল মেনু, ট্যাব, সিস্টেম চেনা, খোঁজ
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const T = (key, bn) => (window.josnaT ? window.josnaT(key, bn) : bn);

  // ছোট বার্তা
  let toastTimer = null;
  function toast(text) {
    const t = $("toast");
    if (!t) return;
    t.textContent = text;
    t.style.opacity = "1";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.style.opacity = "0"; }, 1800);
  }

  // কপি বোতাম
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-copy]");
    if (!btn) return;
    const text = btn.getAttribute("data-copy");
    try {
      await navigator.clipboard.writeText(text);
      toast(T("ui.copied", "কপি হয়েছে"));
    } catch (err) {
      // পুরনো ব্রাউজার: লুকানো বাক্স দিয়ে কপি
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { document.execCommand("copy"); toast(T("ui.copied", "কপি হয়েছে")); } catch (e2) { toast(T("ui.copyfail", "কপি করা যায়নি — হাতে সিলেক্ট করে কপি করুন")); }
      area.remove();
    }
  });

  // লাইট/ডার্ক থিম
  $("theme")?.addEventListener("click", () => {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("josna-theme", root.dataset.theme); } catch (e) { /* ব্যক্তিগত মোড */ }
  });

  // মোবাইল মেনু
  const menuBtn = $("menu-btn");
  const mobile = $("mobile-menu");
  if (menuBtn && mobile) {
    menuBtn.addEventListener("click", () => {
      const open = mobile.classList.toggle("hidden") === false;
      menuBtn.setAttribute("aria-expanded", String(open));
    });
    mobile.addEventListener("click", (e) => {
      if (e.target.closest("a")) { mobile.classList.add("hidden"); menuBtn.setAttribute("aria-expanded", "false"); }
    });
  }

  // ট্যাব: [data-tabs] এর ভিতরে role="tab" বোতাম আর তাদের role="tabpanel"
  document.querySelectorAll("[data-tabs]").forEach((box) => {
    const tabs = [...box.querySelectorAll('[role="tab"]')];
    function select(tab, focus) {
      tabs.forEach((t) => {
        const on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
        const panel = document.getElementById(t.getAttribute("aria-controls"));
        if (panel) panel.hidden = !on;
      });
      if (focus) tab.focus();
    }
    tabs.forEach((t, i) => {
      t.addEventListener("click", () => select(t));
      t.addEventListener("keydown", (e) => {
        const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        select(tabs[(i + step + tabs.length) % tabs.length], true);
      });
    });
  });

  // কোন সিস্টেম: ডাউনলোড পাতায় সেই কার্ড চিহ্নিত, বড় বোতামও সেই অনুযায়ী
  const ua = ((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "") + " " + navigator.userAgent;
  // নতুন আইপ্যাড নিজেকে Mac বলে, তাই স্পর্শ-পর্দা দেখে আলাদা করা
  const os = /android/i.test(ua) ? "android"
    : /iphone|ipad|ipod/i.test(ua) || (/mac/i.test(ua) && navigator.maxTouchPoints > 1) ? "ios"
    : /win/i.test(ua) ? "windows" : /mac/i.test(ua) ? "mac" : /linux|x11|cros/i.test(ua) ? "linux" : "";
  const card = os && document.querySelector(`.dl-card[data-os="${os}"]`);
  if (card) card.classList.add("is-you");
  const big = $("download-btn");
  const label = $("download-label");
  function fitButton() {
    if (!big || !label || !big.hasAttribute("data-os-href") || !os || os === "windows") return;
    big.removeAttribute("download");
    big.setAttribute("href", "#dl-" + os);
    label.textContent = os === "mac" ? T("dl.mac.btn", "macOS এ ইনস্টল") : os === "linux" ? T("dl.linux.btn", "Linux এ ইনস্টল") : T("dl.mob.btn", "মোবাইলে জোছনা");
  }
  fitButton();
  document.addEventListener("josna:lang", fitButton);
  if (os && os !== "windows") $("os-note")?.classList.remove("hidden");

  // ডাউনলোড শুরু হলে পরের ধাপ মনে করিয়ে দেওয়া
  document.addEventListener("click", (e) => {
    if (e.target.closest('a[download][href*="JosnaSetup"]')) toast(T("ui.dlstart", "ডাউনলোড শুরু হয়েছে — শেষ হলে ফাইলটি চালান"));
  });

  // শেখার পাতা: কিওয়ার্ড, কাজ আর লাইব্রেরিতে খোঁজ
  const search = $("ref-search");
  if (search) {
    search.addEventListener("input", () => {
      const q = search.value.trim().toLowerCase();
      document.querySelectorAll("[data-searchable] tbody tr, [data-searchable] .lib").forEach((row) => {
        const hay = (row.textContent + " " + [...row.querySelectorAll("[data-en]")].map((x) => x.dataset.en).join(" ")).toLowerCase();
        row.toggleAttribute("data-hide-search", !!q && !hay.includes(q));
      });
      document.querySelectorAll("[data-searchable] .libs").forEach((grid) => {
        const any = grid.querySelector(".lib:not([data-hide-search])");
        grid.toggleAttribute("data-hide-search", !any);
        grid.previousElementSibling?.toggleAttribute("data-hide-search", !any);
      });
      // কিছুই না মিললে পুরো অংশটাই লুকানো
      ["keywords", "builtins", "libraries"].forEach((id) => {
        const sec = $(id);
        if (sec) sec.toggleAttribute("data-hide-search", !!q && !sec.querySelector("tbody tr:not([data-hide-search]), .lib:not([data-hide-search])"));
      });
    });
  }

  // অ্যাপ হিসেবে ইনস্টল আর অফলাইনে চালানো (sw.js)
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
  }
})();
