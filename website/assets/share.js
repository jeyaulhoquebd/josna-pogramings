// "প্যাকেজ ও প্রজেক্ট" পাতা: packages/index.json আর projects/index.json থেকে তালিকা।
// তালিকার প্রতিটি লেখা অন্য মানুষের: তাই শুধু textContent, আর লিংক কেবল https।
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  if (!$("sh-search")) return;
  const T = (key, bn) => (window.josnaT ? window.josnaT(key, bn) : bn);
  const MAX_ITEMS = 500, MAX_TEXT = 300;
  const NAME_RE = /^[\p{L}\p{M}\p{N}_-]+$/u;   // কমান্ডে কপি করার মতো নাম

  const text = (v) => (typeof v === "string" || typeof v === "number" ? String(v).trim().slice(0, MAX_TEXT) : "");
  const first = (entry, ...keys) => keys.map((k) => text(entry[k])).find(Boolean) || "";
  function safeLink(value) {
    if (typeof value !== "string") return "";
    try {
      const u = new URL(value.trim());
      return u.protocol === "https:" ? u.href : "";
    } catch (e) { return ""; }
  }
  function el(tag, cls, content) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (content) e.textContent = content;
    return e;
  }
  // অন্যের লেখা যন্ত্র-অনুবাদ বা অঙ্ক-বদল যেন না হয়
  function theirs(tag, cls, content) {
    const e = el(tag, cls, content);
    e.setAttribute("translate", "no");
    e.setAttribute("data-keep-digits", "");
    e.classList.add("notranslate");
    return e;
  }

  const lists = {
    projects: {
      url: "projects/index.json",
      empty: ["sh.empty.projects", "এখনো কোনো প্রজেক্ট যোগ হয়নি। নিচের ফর্মে আপনারটি জমা দিতে পারেন।"],
      read: (data) => (Array.isArray(data.projects) ? data.projects : []).map((p) => ({
        name: first(p || {}, "শিরোনাম", "title"), about: first(p || {}, "বিবরণ", "description"),
        author: first(p || {}, "লেখক", "author"), tag: first(p || {}, "ধরন", "kind"), link: safeLink(p && (p["লিংক"] || p.link)),
      })),
    },
    packages: {
      url: "packages/index.json",
      empty: ["sh.empty.packages", "এখনো কোনো প্যাকেজ যোগ হয়নি। নিচের নিয়মে আপনারটি জমা দিতে পারেন।"],
      read: (data) => {
        const raw = data.packages || {};
        const pairs = Array.isArray(raw) ? raw.map((p) => [(p && (p["নাম"] || p.name)) || "", p]) : Object.entries(raw);
        return pairs.map(([name, p]) => ({
          name: text(name), about: first(p || {}, "বিবরণ", "description"), author: first(p || {}, "লেখক", "author"),
          tag: first(p || {}, "সংস্করণ", "version"), command: NAME_RE.test(String(name)) ? "josna install " + name : "", link: "",
        }));
      },
    },
  };

  function card(item) {
    const li = el("li", "sh-card");
    const head = el("div", "sh-head");
    head.append(theirs("h3", "", item.name));
    if (item.tag) head.append(theirs("span", "sh-tag", item.tag));
    li.append(head);
    if (item.about) li.append(theirs("p", "sh-about", item.about));
    if (item.author) {
      const by = el("p", "sh-by", T("sh.by", "লেখক:") + " ");
      by.append(theirs("span", "", item.author));
      li.append(by);
    }
    if (item.command) {
      const row = el("div", "cmd");
      const copy = el("button", "copy-btn", T("ui.copy", "কপি"));
      copy.type = "button";
      copy.setAttribute("data-copy", item.command);
      row.append(theirs("code", "", item.command), copy);
      li.append(row);
    }
    if (item.link) {
      const a = el("a", "btn sh-open", T("sh.open", "খুলুন") + " ↗");
      a.href = item.link;
      a.target = "_blank";
      a.rel = "noopener noreferrer nofollow";
      a.title = item.link;
      li.append(a);
    }
    return li;
  }

  function render() {
    const q = $("sh-search").value.trim().toLowerCase().normalize("NFC");
    for (const [id, list] of Object.entries(lists)) {
      const state = $(id + "-state");
      let message = null;
      let shown = [];
      if (list.failed) message = ["sh.fail", "তালিকা আনা যায়নি। ইন্টারনেট সংযোগ দেখে পাতাটি আবার খুলুন।"];
      else if (!list.items) message = ["sh.loading", "তালিকা আনা হচ্ছে…"];
      else if (!list.items.length) message = list.empty;
      else {
        shown = list.items.filter((i) => !q || [i.name, i.about, i.author, i.tag].join(" ").toLowerCase().normalize("NFC").includes(q));
        if (!shown.length) message = ["sh.none", "এই খোঁজে কিছু মেলেনি।"];
      }
      state.hidden = !message;
      if (message) state.textContent = T(message[0], message[1]);
      $(id + "-list").replaceChildren(...shown.map(card));
    }
  }

  for (const list of Object.values(lists)) {
    fetch(list.url, { cache: "no-cache" })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((data) => { list.items = list.read(data || {}).filter((i) => i.name).slice(0, MAX_ITEMS); })
      .catch(() => { list.failed = true; })
      .finally(render);
  }
  $("sh-search").addEventListener("input", render);
  document.addEventListener("josna:lang", render);
})();
