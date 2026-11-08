// জোছনা ডাউনলোড ওয়েবসাইটের ছোট্ট স্ক্রিপ্ট: কপি বোতাম, থিম, মোবাইল মেনু, অপারেটিং সিস্টেম চেনা
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);

  // ছোট বার্তা
  let toastTimer = null;
  function toast(text) {
    const t = $("toast");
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
      toast("কপি হয়েছে");
    } catch (err) {
      // পুরনো ব্রাউজার: লুকানো বাক্স দিয়ে কপি
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { document.execCommand("copy"); toast("কপি হয়েছে"); } catch (e2) { toast("কপি করা যায়নি — হাতে সিলেক্ট করে কপি করুন"); }
      area.remove();
    }
  });

  // লাইট/ডার্ক থিম
  $("theme").addEventListener("click", () => {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("josna-theme", root.dataset.theme); } catch (e) { /* ব্যক্তিগত মোড */ }
  });

  // মোবাইল মেনু
  const menuBtn = $("menu-btn");
  const mobile = $("mobile-menu");
  menuBtn.addEventListener("click", () => {
    const open = mobile.classList.toggle("hidden") === false;
    menuBtn.setAttribute("aria-expanded", String(open));
  });
  mobile.addEventListener("click", (e) => {
    if (e.target.closest("a")) { mobile.classList.add("hidden"); menuBtn.setAttribute("aria-expanded", "false"); }
  });

  // Windows না হলে জানিয়ে দেওয়া
  const platform = ((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent || "").toLowerCase();
  if (platform && !platform.includes("win")) $("os-note").classList.remove("hidden");

  // ডাউনলোড শুরু হলে পরের ধাপ মনে করিয়ে দেওয়া
  $("download-btn").addEventListener("click", () => {
    toast("ডাউনলোড শুরু হয়েছে — শেষ হলে ফাইলটি চালান");
  });
})();
