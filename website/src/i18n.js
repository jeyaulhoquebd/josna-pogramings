// জোছনার ওয়েবসাইটের ভাষা বদল: বাংলা (পাতার আসল লেখা), English, हिन्दी, Español
// build.py এই ফাইলে src/i18n/*.json এর অনুবাদ বসিয়ে assets/i18n.js বানায়।
//   data-i18n="চাবি"            → লেখা বদলায় (textContent)
//   data-i18n-html="চাবি"       → ভিতরের HTML বদলায়
//   data-i18n-attr="attr:চাবি;…" → অ্যাট্রিবিউট বদলায় (aria-label, placeholder, content…)
//   data-en="…"                  → তৈরি করা টেবিলের ইংরেজি লেখা (হিন্দি/স্প্যানিশেও এটাই)
(function () {
  "use strict";
  const DICT = __I18N__;
  const LANGS = ["bn", "en", "hi", "es"];
  const original = new Map();   // উপাদান → আসল বাংলা লেখা
  let current = "bn";

  function remember(el, slot, value) {
    let o = original.get(el);
    if (!o) { o = {}; original.set(el, o); }
    if (!(slot in o)) o[slot] = value;
    return o[slot];
  }
  function word(lang, key) {
    if (lang === "bn") return null;
    const d = DICT[lang] || {};
    return key in d ? d[key] : (DICT.en || {})[key];
  }

  // অন্য ভাষায় বাংলা অঙ্ক (১.১.০, ৪০) ইংরেজি অঙ্কে; কোড (pre, code, খেলার মাঠ) যেমন আছে তেমনই
  const textOrig = new WeakMap();
  const SKIP = "pre, code, textarea, script, style, .jn, .ro, .vsc, .jb, [data-keep-digits]";
  function digits(lang) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (n.parentElement && !n.parentElement.closest(SKIP) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
    });
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const v = n.nodeValue;
      if (lang === "bn") { if (textOrig.has(n)) n.nodeValue = textOrig.get(n); continue; }
      if (!/[০-৯]/.test(v)) continue;
      if (!textOrig.has(n)) textOrig.set(n, v);
      n.nodeValue = v.replace(/[০-৯]/g, (d) => String(d.charCodeAt(0) - 0x09e6));
    }
  }

  function apply(lang) {
    if (!LANGS.includes(lang)) lang = "bn";
    current = lang;
    const root = document.documentElement;
    root.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const bn = remember(el, "text", el.textContent);
      const t = word(lang, el.dataset.i18n);
      el.textContent = t == null ? bn : t;
    });
    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      const bn = remember(el, "html", el.innerHTML);
      const t = word(lang, el.dataset.i18nHtml);
      el.innerHTML = t == null ? bn : t;
    });
    document.querySelectorAll("[data-i18n-attr]").forEach((el) => {
      el.dataset.i18nAttr.split(";").forEach((pair) => {
        const [attr, key] = pair.split(":").map((s) => s.trim());
        if (!attr || !key) return;
        const bn = remember(el, "attr:" + attr, el.getAttribute(attr) || "");
        const t = word(lang, key);
        el.setAttribute(attr, t == null ? bn : t);
      });
    });
    document.querySelectorAll("[data-en]").forEach((el) => {
      const bn = remember(el, "text", el.textContent);
      el.textContent = lang === "bn" ? bn : el.dataset.en;
    });
    digits(lang);
    const sel = document.getElementById("lang");
    if (sel) sel.value = lang;
    document.querySelectorAll("[data-setlang]").forEach((a) => {
      if (a.dataset.setlang === lang) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
    document.dispatchEvent(new CustomEvent("josna:lang", { detail: lang }));
  }

  const DICT_LANGS = ["bn", "en", "hi", "es"];
  const mt = document.documentElement.dataset.mt || "";          // যন্ত্র-অনুবাদের ভাষা (যেমন ja), নাহলে ""
  const autoLang = window.JOSNA_AUTO_LANG || "bn";
  const nameOf = (code) => {
    try { const n = new Intl.DisplayNames([code === "iw" ? "he" : code], { type: "language" }).of(code === "iw" ? "he" : code); return n.charAt(0).toUpperCase() + n.slice(1); }
    catch (e) { return code; }
  };

  // ভাষা বদল: বাংলা/ইংরেজি/হিন্দি/স্প্যানিশ সাথে সাথে; যন্ত্র-অনুবাদে ঢোকা বা বের হওয়ায় পাতা আবার খোলে
  function clearMtCookie() {
    const host = location.hostname;
    for (const dom of ["", "; domain=" + host, "; domain=." + host]) document.cookie = "googtrans=; path=/; max-age=0" + dom;
  }
  function choose(lang) {
    try { localStorage.setItem("josna-lang", lang); } catch (e) { /* ব্যক্তিগত মোড */ }
    const u = new URL(location.href);
    if (u.searchParams.has("lang")) u.searchParams.set("lang", lang);
    if (mt || !DICT_LANGS.includes(lang)) {
      if (!DICT_LANGS.includes(lang)) document.cookie = "googtrans=/en/" + lang + "; path=/; SameSite=Lax"; else clearMtCookie();
      location.replace(u);
      return;
    }
    history.replaceState(null, "", u);
    apply(lang);
  }

  // বাইরে থেকে ব্যবহারের জন্য: josnaT("ui.copied", "কপি হয়েছে")
  window.josnaT = (key, bn) => { const t = word(current, key); return t == null ? bn : t; };
  window.josnaLang = () => mt || current;

  // ভাষার তালিকা: বাংলা, English, আর দেশ/ব্রাউজার থেকে পাওয়া ভাষাটা (থাকলে)
  const sel = document.getElementById("lang");
  if (sel) {
    const extra = mt || (!["bn", "en"].includes(window.JOSNA_LANG) ? window.JOSNA_LANG : "") || (!["bn", "en"].includes(autoLang) ? autoLang : "");
    if (extra && !sel.querySelector(`option[value="${extra}"]`)) {
      const o = document.createElement("option");
      o.value = extra;
      o.textContent = nameOf(extra) + (DICT_LANGS.includes(extra) ? "" : " ⟳");
      o.title = "স্বয়ংক্রিয় অনুবাদ / Automatic translation";
      sel.appendChild(o);
    }
    sel.addEventListener("change", () => choose(sel.value));
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-setlang]");
    if (!a) return;
    e.preventDefault();
    choose(a.dataset.setlang);
  });

  apply(document.documentElement.lang);
  if (sel && mt) sel.value = mt;

  if (mt) startMachineTranslation();

  function startMachineTranslation() {
    const root = document.documentElement;
    // কোড, কিওয়ার্ড আর নাম অনুবাদ হবে না
    document.querySelectorAll("pre, code, textarea, .vsc, .jb, .jn, .ro, .py, .brand, .lib b, .cmd, .try-steps, #ex-title, #ex-desc, #knobs, #explain, #lang, [data-setlang], .vchapters .vt")
      .forEach((el) => { el.setAttribute("translate", "no"); el.classList.add("notranslate"); });
    // সাবধান: classList.remove নিজেও "class বদলেছে" ঘটনা তোলে — তাই একবারই, আর তারপর নজর বন্ধ
    // Google অনূদিত লেখা <font> এ মুড়ে বসায় — প্রথমটা বসলেই পাতা দেখানো (সর্বোচ্চ ১.৫ সেকেন্ড, _head.html)
    const watch = new MutationObserver((list) => {
      for (const m of list) for (const n of m.addedNodes) if (n.nodeName === "FONT") return done();
    });
    const done = () => { watch.disconnect(); window.JOSNA_MT_SHOWN = window.JOSNA_MT_SHOWN || Math.round(performance.now()); if (root.classList.contains("mt-wait")) root.classList.remove("mt-wait"); };
    watch.observe(document.body, { childList: true, subtree: true });
    const box = document.createElement("div");
    box.id = "gt-box";
    box.hidden = true;
    document.body.appendChild(box);
    // অনুবাদকের স্ক্রিপ্ট মাথার অংশেই (_head.html) নামতে শুরু করেছে; এসে গেলে এখনই চালু, নাহলে আসামাত্র
    const init = () => {
      try { new google.translate.TranslateElement({ pageLanguage: "en", includedLanguages: mt, autoDisplay: false }, "gt-box"); }
      catch (e) { done(); }
    };
    if (window.JOSNA_GT_FAILED) done();          // অনুবাদ না পেলে ইংরেজিতেই থাকে
    else if (window.JOSNA_GT_READY) init();
    else window.josnaGoogleInit = init;

    // নিচে ছোট্ট পট্টি: স্বয়ংক্রিয় অনুবাদ চলছে — চাইলে বাংলা বা English
    const bar = document.createElement("div");
    bar.className = "mt-bar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Translation");
    bar.innerHTML = '<span class="mt-msg">🌐 <span>This page was translated automatically.</span></span>' +
      '<button type="button" data-setlang="bn" lang="bn" translate="no" class="notranslate">বাংলা</button>' +
      '<button type="button" data-setlang="en" lang="en" translate="no" class="notranslate">English</button>' +
      '<button type="button" class="mt-x notranslate" translate="no" aria-label="Close">✕</button>';
    bar.querySelector(".mt-x").addEventListener("click", () => bar.remove());
    document.body.appendChild(bar);
  }
})();
