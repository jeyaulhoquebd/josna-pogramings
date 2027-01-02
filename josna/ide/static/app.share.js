// শেয়ার-লিংক, ইন্টারনেটে তোলা, প্যাকেজ আর প্রদর্শনীতে জমা দেওয়ার জানালা
"use strict";
(() => {
  let ctx = null;
  let box = null;          // খোলা জানালা: { back, body, row, returnTo }
  let turn = 0;            // জানালা বন্ধ বা বদলানোর পরে পুরনো অনুরোধের উত্তর যেন না বসে

  // ───────────── ছোট ছোট অংশ (সব লেখা textContent দিয়ে, তাই নিরাপদ) ─────────────
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "onclick") el.addEventListener("click", v);
      else if (v === true) el.setAttribute(k, "");
      else if (v !== false && v !== null && v !== undefined) el.setAttribute(k, v);
    }
    el.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
    return el;
  }
  const button = (label, onclick, secondary) =>
    h("button", { type: "button", class: "btn" + (secondary ? " secondary" : ""), onclick }, label);
  const field = (label, control) => h("label", { class: "sh-field" }, h("span", null, label), control);
  const link = (url, label) => h("a", { href: url, target: "_blank", rel: "noopener", class: "sh-link" }, label || url);
  const note = (text, kind) => h("p", { class: "sh-note" + (kind ? " " + kind : "") }, text);
  const copyRow = (value, label, rows) => {
    const area = h("textarea", { readonly: true, rows: rows || 3, "aria-label": label, spellcheck: "false" });
    area.value = value;
    area.addEventListener("focus", () => area.select());
    return h("div", { class: "sh-copy" }, area, button("কপি করুন", () => ctx.copyText(value)));
  };

  // ───────────── জানালা ─────────────
  function close() {
    if (!box) return;
    turn++;
    window.removeEventListener("keydown", onKey, true);
    box.back.remove();
    const to = box.returnTo;
    box = null;
    if (to && to.isConnected) to.focus();
    else if (ctx.editor()) ctx.editor().focus();
  }
  const focusable = () => [...box.back.querySelectorAll("button, input, textarea, select, a[href]")]
    .filter((el) => !el.disabled && el.offsetParent !== null);
  // জানালা খোলা থাকলে এডিটরের শর্টকাট যেন পিছনে কাজ না করে
  function onKey(e) {
    e.stopPropagation();
    const ctrl = e.ctrlKey || e.metaKey;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "F5" || e.key === "F1" || (ctrl && ["s", "p", "b", "j", "o"].includes(e.key.toLowerCase()))) e.preventDefault();
    const at = document.activeElement;
    if (e.key === "Enter" && !e.isComposing && at && at.tagName === "INPUT" && (at.type === "text" || at.type === "password")) {
      e.preventDefault();
      box.row.querySelector(".btn:not(.secondary)")?.click();
      return;
    }
    if (e.key !== "Tab") return;
    const list = focusable();
    if (!list.length) return;
    const i = list.indexOf(document.activeElement);
    e.preventDefault();
    list[(i + (e.shiftKey ? (i <= 0 ? list.length : 0) - 1 : 1)) % list.length].focus();
  }
  function open(title) {
    const returnTo = box ? box.returnTo : document.activeElement;
    if (box) { window.removeEventListener("keydown", onKey, true); box.back.remove(); }
    turn++;
    const body = h("div", { class: "sh-body" });
    const row = h("div", { class: "sh-row" });
    const back = h("div", { class: "sh-back" },
      h("div", { class: "sh-box", role: "dialog", "aria-modal": "true", "aria-labelledby": "sh-title" },
        h("h3", { id: "sh-title" }, title), body, row));
    back.addEventListener("mousedown", (e) => { if (e.target === back) close(); });
    document.body.appendChild(back);
    box = { back, body, row, returnTo };
    window.addEventListener("keydown", onKey, true);
  }
  function show(content, buttons, focus) {
    box.body.replaceChildren(...content.flat().filter(Boolean));
    box.row.replaceChildren(...buttons.filter(Boolean));
    const target = focus || box.row.querySelector(".btn:not(.secondary)") || box.row.querySelector(".btn");
    if (target) target.focus();
  }
  const closeButton = (label) => button(label || "বন্ধ করুন", close, true);
  const wait = (text) => show([h("p", { class: "sh-wait", role: "status" }, text)], [closeButton("বাতিল")]);
  // সার্ভারের কাজ; এর মধ্যে জানালা বন্ধ বা বদলে গেলে ফল ফেলে দেওয়া হয়
  async function ask(name, body, waiting, onError) {
    wait(waiting);
    const mine = ++turn;
    try {
      const data = await ctx.api(name, body);
      return mine === turn ? data : null;
    } catch (e) {
      if (mine === turn) show([note(e.message, "err")], [onError && button("আবার চেষ্টা করুন", onError), closeButton()]);
      return null;
    }
  }

  function currentCode() {
    const tab = ctx.active();
    if (!tab || tab.lang !== "josna") { ctx.toast("আগে একটি জোছনা (.jn) ফাইল খুলুন", true); return null; }
    return tab;
  }

  // ───────────── শেয়ার-লিংক ─────────────
  async function shareLink() {
    const tab = currentCode();
    if (!tab) return;
    open("প্রোগ্রামের লিংক");
    const data = await ask("share/link", { source: tab.model.getValue() }, "লিংক বানানো হচ্ছে…");
    if (!data) return;
    show([
      h("p", { class: "sh-sub" }, `${tab.name} এর লিংক। এটি খুললে কোডটি ওয়েবসাইটের খেলার মাঠে আসবে।`),
      copyRow(data.link, "শেয়ার-লিংক", 4),
      note(data.warning),
    ], [button("লিংক কপি করুন", () => ctx.copyText(data.link)), button("প্রদর্শনীতে পাঠান", project, true), closeButton()]);
  }

  // ───────────── প্রদর্শনী ─────────────
  function project() {
    const tab = currentCode();
    if (!tab) return;
    const source = tab.model.getValue();
    open("প্রদর্শনীতে প্রজেক্ট পাঠান");
        const title = h("input", { type: "text", maxlength: 100 });
    const summary = h("textarea", { rows: 3, maxlength: 1000 });
    const author = h("input", { type: "text", maxlength: 80 });
    author.value = ctx.load("josna-share-author", "");
    const kind = h("select", null, ["প্রোগ্রাম", "খেলা", "শিক্ষা", "টুল", "ওয়েবসাইট", "আঁকা"].map((k) => h("option", null, k)));
    const error = note("", "err");
    const send = async () => {
      const values = { title: title.value.trim(), summary: summary.value.trim(), author: author.value.trim(), kind: kind.value };
      if (!values.title || !values.summary || !values.author) { error.textContent = "শিরোনাম, বিবরণ আর নাম লিখুন।"; return; }
      ctx.store("josna-share-author", values.author);
      const data = await ask("share/project", { source, ...values }, "ফর্ম তৈরি হচ্ছে…", project);
      if (!data) return;
      const long = data.omitted.includes("link");
      show([
        note("GitHub এর ফর্মটি খুলে সব দেখে নিন, তারপর নিজে জমা দিন। GitHub এ সাইন-ইন করা থাকতে হবে। জোছনা নিজে কিছু পাঠায় না।"),
        h("p", null, link(data.url, "ফর্মটি খুলুন")),
        long && note("লিংকটি লম্বা বলে ফর্মে আগে থেকে বসানো গেল না। কপি করে \"লিংক\" ঘরে বসান।"),
        long && copyRow(data.link, "শেয়ার-লিংক", 3),
        note(data.warning),
      ], [closeButton()], box.body.querySelector("a"));
    };
    show([
      h("p", { class: "sh-sub" }, `${tab.name} প্রদর্শনীতে যাবে। নাম আর কোড সবাই দেখতে পাবে।`),
      field("শিরোনাম", title), field("বিবরণ", summary), field("যে নাম দেখানো হবে", author), field("ধরন", kind), error,
    ], [button("ফর্ম তৈরি করুন", send), closeButton("বাতিল")], title);
  }

  // ───────────── প্যাকেজ জমা ─────────────
  function submitPackage() {
    const tab = ctx.active();
    const folder = h("input", { type: "text", placeholder: "খোলা ফোল্ডার" });
    folder.value = tab && tab.path ? ctx.dirName(tab.path) : "";
    const check = async () => {
      const data = await ask("share/package", { folder: folder.value.trim() }, "প্যাকেজ যাচাই হচ্ছে…", submitPackage);
      if (!data) return;
      show([
        h("p", null, `${data.name} ${data.version} যাচাই হলো। zip ফাইল: ${data.zip}`),
        h("p", { class: "sh-sub" }, "SHA-256"), copyRow(data.sha256, "SHA-256", 2),
        data.warnings.map((w) => note(w, "warn")),
        note("GitHub এর ফর্মটি খুলুন। zip ফাইলটি \"zip ফাইল\" ঘরে টেনে ছাড়ুন, সব দেখে নিজে জমা দিন।"),
        h("p", null, link(data.url, "ফর্মটি খুলুন")),
      ], [closeButton()], box.body.querySelector("a"));
    };
    open("প্যাকেজ জমা দিন");
    show([
      note("প্যাকেজের ফোল্ডারে josna.json ফাইলে নাম, সংস্করণ আর বিবরণ থাকতে হবে। যাচাই করে dist ফোল্ডারে zip বানানো হবে।"),
      field("প্যাকেজের ফোল্ডার", folder),
    ], [button("যাচাই করুন", check), closeButton("বাতিল")], folder);
  }

  // ───────────── ইন্টারনেটে তোলা ─────────────
  function usesWebsite(tab) {
    if (!tab || tab.lang !== "josna" || !tab.path) return false;
    const name = "ওয়েবসাইট".normalize("NFKC");
    return tab.model.getValue().normalize("NFKC").split("\n")
      .some((l) => /^\s*(আমদানি|import|থেকে|from)\s/.test(l.normalize("NFKC")) && l.includes(name));
  }

  function publishStart() {
    const tab = ctx.active();
    const path = h("input", { type: "text", placeholder: "খোলা ফোল্ডার" });
    path.value = usesWebsite(tab) ? tab.path : "";
    const next = async () => {
      const value = path.value.trim();
      // তালিকা বানানো হয় ডিস্কের ফাইল থেকে, তাই আগে সেভ করা
      if (tab && tab.path && ctx.isDirty(tab) && !(await ctx.save(tab))) return;
      const data = await ask("publish/plan", { path: value }, "সাইট তৈরি হচ্ছে…", publishStart);
      if (data) publishChoose(data);
    };
    open("ইন্টারনেটে তুলুন");
    show([
      note("প্রথমে সাইটটি তৈরি করে ফাইলের তালিকা দেখানো হবে। আপনি রাজি হওয়ার আগে কিছু তোলা হবে না।"),
      note("`ওয়েবসাইট` লাইব্রেরির প্রোগ্রাম থাকলে পাতা বানানোর জন্য সেটি একবার চালানো হবে।"),
      field("ফোল্ডার বা ওয়েবসাইট প্রোগ্রাম (ফাঁকা রাখলে খোলা ফোল্ডার)", path),
    ], [button("তালিকা দেখুন", next), closeButton("বাতিল")], path);
  }

  function fileList(plan) {
    const items = plan.files.map(([name, size]) => h("li", null, h("span", null, name), h("small", null, size)));
    if (plan.count > plan.files.length) items.push(h("li", null, `… আরও ${ctx.BN(plan.count - plan.files.length)}টি`));
    return h("ul", { class: "sh-files", tabindex: 0, "aria-label": "যে ফাইলগুলো তোলা হবে" }, items);
  }

  function choice(value, title, hint, disabled) {
    const radio = h("input", { type: "radio", name: "sh-target", value, disabled: !!disabled });
    return h("label", { class: "sh-choice" + (disabled ? " off" : "") }, radio, h("span", null, h("b", null, title), h("small", null, hint)));
  }

  function publishChoose(plan) {
    const gh = plan.github;
    const targets = h("fieldset", { class: "sh-targets" }, h("legend", null, "কোথায় তুলবেন?"),
      choice("zip", "zip বানিয়ে Netlify Drop", "টোকেন লাগে না। zip ফাইলটি ব্রাউজারে টেনে ছাড়বেন।"),
      choice("netlify", "Netlify (টোকেন দিয়ে)",
        plan.netlify.site ? `আগের সাইট হালনাগাদ হবে: ${plan.netlify.site}` : "নতুন সাইট হবে; পরেরবার একই সাইট হালনাগাদ হবে।"),
      choice("github", "GitHub Pages",
        gh.error ? gh.error : `${gh.url} এর gh-pages ব্রাঞ্চে যাবে।${gh.pages ? "" : " রিমোটটি GitHub এর নয়।"}`, gh.error));
    const token = h("input", { type: "password", autocomplete: "off", spellcheck: "false" });
    const remember = h("input", { type: "checkbox" });
    const tokenBox = h("div", { class: "sh-token", hidden: true });
    if (plan.netlify.hasToken) {
      const forget = button("টোকেন ভুলে যান", async () => {
        try { await ctx.api("publish/forget", {}); } catch (e) { ctx.toast(e.message, true); return; }
        plan.netlify.hasToken = false;
        publishChoose(plan);
      }, true);
      tokenBox.append(note("জমা রাখা টোকেন ব্যবহার হবে।"), forget);
    } else {
      tokenBox.append(
        h("p", { class: "sh-sub" }, "টোকেন বানান: ", link(plan.netlify.tokenPage, "Netlify এর টোকেনের পাতা")),
        field("Netlify টোকেন", token),
        h("label", { class: "sh-check" }, remember, "এই কম্পিউটারে মনে রাখুন"));
    }
    const chosen = () => targets.querySelector("input:checked")?.value || "";
    const go = button("তুলুন", () => publishRun(plan, chosen(), { token: token.value.trim(), remember: remember.checked }));
    go.disabled = true;
    targets.addEventListener("change", () => {
      go.disabled = false;
      go.textContent = chosen() === "zip" ? "zip বানান" : "তুলুন";
      tokenBox.hidden = chosen() !== "netlify";
    });
    show([
      plan.program && h("p", { class: "sh-sub" }, `${plan.program} চালিয়ে পাতা বানানো হয়েছে।`),
      h("p", null, h("b", null, `${ctx.BN(plan.count)}টি ফাইল, মোট ${plan.total}`), "। তোলা সাইট যে কেউ দেখতে পারবে।"),
      fileList(plan),
      plan.skipped.length > 0 && h("details", { class: "sh-skipped" },
        h("summary", null, `${ctx.BN(plan.skipped.length)}টি জিনিস বাদ দেওয়া হলো`),
        h("ul", null, plan.skipped.map(([name, why]) => h("li", null, `${name} — ${why}`)))),
      plan.warnings.map((w) => note(w, "warn")),
      targets, tokenBox,
    ], [go, closeButton("বাতিল")], targets.querySelector("input:not(:disabled)"));
  }

  async function publishRun(plan, target, extra) {
    if (!target) return;
    if (target === "netlify" && !plan.netlify.hasToken && !extra.token) {
      ctx.toast("Netlify টোকেনটি দিন", true);
      return;
    }
    const back = () => publishChoose(plan);
    const waiting = { zip: "zip বানানো হচ্ছে…", netlify: "Netlify তে তোলা হচ্ছে… কিছুক্ষণ লাগতে পারে।", github: "GitHub এ পাঠানো হচ্ছে…" };
    const data = await ask("publish/run", { plan: plan.plan, target, ...extra }, waiting[target], back);
    if (!data) return;
    if (data.needToken) { plan.netlify.hasToken = false; back(); return; }
    if (data.confirm) {
      show([note(data.confirm, "warn")],
        [button("বদলে দিন", () => publishRun(plan, target, { ...extra, replace: true })), button("ফিরে যান", back, true)],
        null);
      box.row.querySelector(".secondary").focus();      // ভুল করে Enter চাপলে যেন কিছু না বদলায়
      return;
    }
    let content;
    if (target === "zip") {
      content = [h("p", null, `তৈরি হলো: ${data.zip}`), h("p", null, link(data.drop, "Netlify Drop খুলুন")), note(data.hint)];
    } else if (target === "netlify") {
      content = [
        h("p", null, data.created ? "নতুন সাইট তৈরি হলো।" : "সাইট হালনাগাদ হলো।"),
        h("p", null, link(data.url)), copyRow(data.url, "সাইটের ঠিকানা", 2),
        !data.ready && note("Netlify এখনও পাতাগুলো সাজাচ্ছে। একটু পরে ঠিকানাটি খুলুন।", "warn"),
        data.admin && h("p", null, link(data.admin, "Netlify তে সাইটের সেটিং")),
      ];
    } else {
      content = [
        h("p", null, data.unchanged ? "কিছু বদলায়নি, সাইট আগের মতোই আছে।" : "gh-pages ব্রাঞ্চে পাঠানো হলো।"),
        data.pages && h("p", null, link(data.pages)),
        data.pages && note("চালু হতে কয়েক মিনিট লাগতে পারে।"),
        note(data.setting),
      ];
    }
    show(content, [closeButton()], box.body.querySelector("a"));
  }

  // ───────────── মেনু ─────────────
  const COMMANDS = [
    ["josna.shareLink", "এই প্রোগ্রামের লিংক বানাও", shareLink],
    ["josna.publish", "ইন্টারনেটে তুলুন", publishStart],
    ["josna.showcase", "প্রদর্শনীতে পাঠাও", project],
    ["josna.submitPackage", "প্যাকেজ জমা দাও", submitPackage],
  ];
  window.JosnaExt.push({
    id: "share",
    init(c) { ctx = c; },
    run: () => ["-", ...COMMANDS.map(([, label, action]) => ({ label, action }))],
    actions: () => COMMANDS,
  });
})();
