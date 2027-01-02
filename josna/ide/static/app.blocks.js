"use strict";
// এডিটরে ‘ব্লক দিয়ে কোড’: পাশের তালিকা, ব্লকের পাতা, ফাইলে রাখা আর চালানো।
// ব্লক বানানো আর কোড তৈরির আসল কাজ blocks.js এ (ওয়েবসাইটেও সেটাই চলে)।
(function () {
  if (!window.JosnaExt || !window.JosnaBlocks) return;
  const B = window.JosnaBlocks;
  const ICON = '<path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" d="M4 4h4v2h4V4h8v6h-8v2H8v-2H4zM4 12h4v2h4v-2h8v6h-8v2H8v-2H4z"/>';
  const TITLE = "ব্লক দিয়ে কোড";

  if (!document.querySelector('link[href="app.blocks.css"]')) {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "app.blocks.css";
    document.head.appendChild(link);
  }

  let C = null;           // app.js এর দেওয়া সাহায্যকারী
  let page = null;        // ব্লকের পাতা (একবারই বানানো হয়)
  let blocks = null;      // JosnaBlocks.mount এর ফল
  let target = null;      // কোথায় রাখা আছে: { path, written, foreign }
  let clean = "";         // শেষবার রাখা বা খোলা কোড; এর থেকে আলাদা হলে ‘রাখা হয়নি’
  let lastActive = null;  // পাতা খোলার সময় যে ট্যাব সামনে ছিল
  let saving = false, waiting = null, running = null, draftTimer = 0;

  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const button = (cls, text, fn, label) => {
    const b = el("button", cls, text);
    b.type = "button";
    if (label) { b.setAttribute("aria-label", label); b.title = label; }
    b.addEventListener("click", fn);
    return b;
  };
  const lf = (text) => String(text).replace(/\r\n/g, "\n");
  const draftKey = () => "josna-blocks:" + C.info().root;
  const isOpen = () => !!page && !page.box.hidden;
  const unsaved = () => blocks.getState().blocks.length > 0 && blocks.getCode() !== clean;

  // ───────────── খসড়া: জানালা বন্ধ করলেও ব্লক থাকে ─────────────
  function keepDraft() {
    clearTimeout(draftTimer);
    draftTimer = 0;
    if (blocks) C.store(draftKey(), { state: blocks.getState(), target, clean });
  }
  function onChange() {
    showCode();
    clearTimeout(draftTimer);
    draftTimer = setTimeout(keepDraft, 300);
  }

  // ───────────── পাতা ─────────────
  function build() {
    const group = document.getElementById("editor-group");
    if (!group) return false;
    const box = el("div");
    box.id = "jb-app";
    box.hidden = true;
    box.setAttribute("role", "region");
    box.setAttribute("aria-label", TITLE);

    const bar = el("div", "jbx-bar"), body = el("div", "jbx-body"), host = el("div", "jbx-host");
    const codeBox = el("div", "jbx-code");
    codeBox.hidden = true;
    const head = el("div", "jbx-code-head");
    head.append(el("b", "", "জোছনা কোড"), button("jbx-btn", "কপি", () => C.copyText(blocks.getCode())),
      button("jbx-btn", "✕", () => toggleCode(false), "কোড বন্ধ করুন"));
    const pre = el("pre");
    pre.tabIndex = 0;
    pre.setAttribute("aria-label", "ব্লক থেকে তৈরি কোড, শুধু দেখার জন্য");
    codeBox.append(head, pre);

    const codeButton = button("jbx-btn", "কোড দেখাও", () => toggleCode());
    codeButton.setAttribute("aria-pressed", "false");
    const file = el("span", "jbx-file");
    bar.append(button("jbx-btn jbx-run", "▶ চালান", runBlocks, "চালান (F5)"), codeButton,
      button("jbx-btn", "কোড ফাইলে রাখুন", () => saveByButton(), "কোড ফাইলে রাখুন (Ctrl+S)"), file,
      button("jbx-btn", "ফিরে যান", close, "ব্লকের পাতা বন্ধ করে এডিটরে ফিরুন"));
    body.append(host, codeBox);
    box.append(bar, body);
    group.appendChild(box);
    page = { box, host, codeBox, pre, codeButton, file };

    const draft = C.load(draftKey(), null);
    blocks = B.mount(host, { onChange, digits: "bn" });
    if (draft && draft.state) {
      blocks.setState(draft.state, { fresh: true });
      target = draft.target && typeof draft.target.path === "string" ? draft.target : null;
      clean = typeof draft.clean === "string" ? draft.clean : "";
    }
    const size = () => box.classList.toggle("jbx-narrow", box.clientWidth > 0 && box.clientWidth < 760);
    if (window.ResizeObserver) new ResizeObserver(size).observe(box);
    // অন্য কোনো ফাইল সামনে এলে (তালিকা, খোঁজা, পাঠ থেকে) পাতা সরে গিয়ে ফাইলটা দেখায়
    new MutationObserver(() => { if (isOpen() && !saving && C.active() !== lastActive) close(true); })
      .observe(document.getElementById("tabs"), { childList: true });
    showCode();
    return true;
  }

  function open() {
    if (!page && !build()) return false;
    lastActive = C.active();
    page.box.hidden = false;
    showFile();
    // ছোট জানালায় পাশের তালিকা পাতার উপরে ভাসে, তাই সরিয়ে দেওয়া
    if (window.innerWidth <= 860) { C.showView("blocks", true); C.showView("blocks"); }
    if (document.activeElement && !page.box.contains(document.activeElement)) document.activeElement.blur();
    const tab = page.host.querySelector('.jb-cat[aria-selected="true"]');
    if (tab) tab.focus({ preventScroll: true });
    return true;
  }
  function close(quiet) {
    if (!isOpen()) return;
    page.box.hidden = true;
    keepDraft();
    const editor = C.editor();
    if (quiet !== true && editor && C.active()) editor.focus();
  }

  // ───────────── কোড দেখা ─────────────
  function toggleCode(force) {
    const show = force !== undefined ? force : page.codeBox.hidden;
    page.codeBox.hidden = !show;
    page.codeButton.setAttribute("aria-pressed", String(show));
    page.codeButton.textContent = show ? "কোড লুকাও" : "কোড দেখাও";
    showCode();
    if (!show) page.codeButton.focus();
  }
  function showCode() {
    if (!page || page.codeBox.hidden || !blocks) return;
    page.pre.textContent = "";
    const lines = blocks.getCode().replace(/\n$/, "").split("\n");
    lines.forEach((text, i) => {
      const line = el("span", "jbx-line", text || " ");
      // লাইনে চাপলে যে ব্লক থেকে এসেছে সেটা দেখায়
      line.addEventListener("click", () => { blocks.highlight(i + 1, true); if (page.box.classList.contains("jbx-narrow")) toggleCode(false); });
      page.pre.appendChild(line);
    });
  }
  function showFile() {
    if (page) page.file.textContent = target ? target.path : "";
  }

  // ───────────── ফাইলে রাখা ─────────────
  async function read(path) {
    try { return (await C.api("fs/read", { path })).text; } catch (e) { return null; }
  }
  const jsonPath = (path) => path.replace(/\.jn$/i, "") + ".blocks.json";

  async function freeName() {
    let files = [];
    try { files = (await C.api("fs/walk")).files || []; } catch (e) { /* না পেলে ১ নম্বর থেকেই */ }
    const used = new Set(files);
    let n = 1;
    while (used.has(`ব্লক_${C.BN(String(n))}.jn`) || used.has(`ব্লক_${C.BN(String(n))}.blocks.json`)) n++;
    return `ব্লক_${C.BN(String(n))}.jn`;
  }

  /** নতুন ফাইলের নাম জিজ্ঞেস করা। আগে থেকে থাকা ফাইল না জানিয়ে বদলানো হয় না। */
  async function chooseTarget() {
    let suggest = await freeName();
    for (;;) {
      const r = await C.dialog({ title: "কোন নামে রাখবেন?", input: suggest,
        text: "কোডটি আপনার খোলা ফোল্ডারে রাখা হবে। ব্লকগুলো পাশে আলাদা ফাইলে থাকবে।",
        buttons: [{ id: "ok", label: "রাখুন", primary: true }, { id: "cancel", label: "বাতিল" }] });
      let name = r.button === "ok" ? r.value.replace(/\\/g, "/").replace(/^\/+/, "") : "";
      if (!name || name.endsWith("/")) return null;
      if (!/\.jn$/i.test(name)) name += ".jn";
      const old = await read(name), beside = await read(jsonPath(name));
      if (old === null && beside === null) return { path: name, written: null, foreign: false };
      const found = old !== null ? name : jsonPath(name);
      const choice = await C.dialog({ title: "এই নামে ফাইল আগে থেকেই আছে",
        text: `"${found}" বদলে দিলে তার আগের লেখা হারিয়ে যাবে।`,
        buttons: [{ id: "other", label: "অন্য নাম দিন", primary: true }, { id: "replace", label: "বদলে দিন" }, { id: "cancel", label: "বাতিল" }] });
      if (choice.button === "replace") return { path: name, written: old === null ? null : lf(old), foreign: false };
      if (choice.button !== "other") return null;
      suggest = name;
    }
  }

  /** কোড .jn ফাইলে আর ব্লক পাশের .blocks.json ফাইলে। সফল হলে খোলা ট্যাব ফেরত দেয়। */
  async function save() {
    if (saving) return null;
    saving = true;
    try {
      for (;;) {
        const goal = target || await chooseTarget();
        if (!goal) return null;
        const code = blocks.getCode();
        if ((await read(goal.path)) === null) {
          await C.api("fs/create", { path: goal.path, text: code });
          goal.written = code;
          goal.foreign = false;
        }
        const tab = await C.openFile(goal.path);
        if (!tab) return null;
        const now = lf(tab.model.getValue());
        if (now !== code) {
          // হাতে লেখা বা পরে বদলানো ফাইল: জিজ্ঞেস না করে লেখা হয় না
          if (goal.foreign || now !== goal.written) {
            const r = await C.dialog({ title: `"${goal.path}" নতুন করে লিখবেন?`,
              text: goal.foreign ? "ব্লক থেকে কোডটি আবার লেখা হবে। আপনার লেখার ধরন একটু বদলাতে পারে।"
                : "ফাইলটি হাতে বদলানো হয়েছে। ব্লকের কোড লিখলে সেই বদলগুলো হারিয়ে যাবে।",
              buttons: [{ id: "other", label: "নতুন নামে রাখুন", primary: true }, { id: "replace", label: "বদলে দিন" }, { id: "cancel", label: "বাতিল" }] });
            if (r.button === "other") { target = null; continue; }
            if (r.button !== "replace") return null;
          }
          tab.model.setValue(code);
        }
        if (C.isDirty(tab) && !(await C.save(tab))) return null;
        await C.api("fs/write", { path: jsonPath(goal.path), text: JSON.stringify(blocks.getState(), null, 1) + "\n", force: true });
        target = { path: goal.path, written: code, foreign: false };
        clean = code;
        lastActive = tab;
        showFile();
        keepDraft();
        C.refreshTree();
        return tab;
      }
    } catch (e) {
      C.toast("রাখা যায়নি: " + e.message, true);
      return null;
    } finally {
      lastActive = C.active();
      saving = false;
    }
  }

  async function saveByButton() {
    if (!blocks.getCode()) { C.toast("আগে তাক থেকে একটা ব্লক দিন"); return; }
    const tab = await save();
    if (!tab) return;
    C.toast("রাখা হলো: " + target.path);
    setTimeout(() => { if (isOpen() && document.activeElement && !page.box.contains(document.activeElement)) document.activeElement.blur(); }, 30);
  }

  // ───────────── চালানো আর ভুলের ব্লক ─────────────
  async function runBlocks() {
    if (!blocks.getCode()) { C.toast("আগে তাক থেকে একটা ব্লক দিন"); return; }
    const tab = await save();
    if (!tab) return;
    waiting = tab.name;
    C.showPanel("term");
    await C.runCurrent();
  }
  function onRunStart(run) {
    running = waiting && String(run.label).startsWith(waiting) ? { id: run.id, name: waiting } : null;
    waiting = null;
  }
  function onRunEnd(run) {
    if (!running || run.id !== running.id) return;
    const { name } = running;
    running = null;
    if (!run.failed || run.stopped || !isOpen()) return;
    let line = 0;  // শেষের দিকের ‘ফাইল … লাইন N’ হলো ভুল হওয়ার জায়গা
    for (const m of String(run.errText).matchAll(/ফাইল "([^"]+)", লাইন ([০-৯0-9]+)/g)) {
      if (m[1].replace(/\\/g, "/").split("/").pop() === name) line = Number(m[2].replace(/[০-৯]/g, (d) => "০১২৩৪৫৬৭৮৯".indexOf(d)));
    }
    if (line && blocks.highlight(line)) C.toast("লাল দাগ দেওয়া ব্লকে সমস্যা। নিচের বার্তাটা পড়ে ঠিক করুন।", true);
  }

  // ───────────── অন্য প্রোগ্রাম আনা ─────────────
  /** এখনকার ব্লক রাখা না থাকলে সরানোর আগে জিজ্ঞেস করা। */
  async function mayReplace() {
    if (!unsaved()) return true;
    const r = await C.dialog({ title: "এখনকার ব্লকগুলো সরাবেন?",
      text: "এগুলো ফাইলে রাখা হয়নি। রাখতে চাইলে বাতিল চেপে ‘কোড ফাইলে রাখুন’ চাপুন।",
      buttons: [{ id: "cancel", label: "বাতিল", primary: true }, { id: "drop", label: "সরিয়ে নতুনটা আনুন" }] });
    return r.button === "drop";
  }
  function put(state, from) {
    blocks.setState(state, { fresh: true });
    target = from;
    clean = blocks.getCode();
    showFile();
    keepDraft();
  }
  async function loadExample(example) {
    if (open() && await mayReplace()) put(B.fromCode(example.code), null);
  }
  async function openCurrent() {
    const tab = C.active();
    if (!tab || !/\.jn$/i.test(tab.name)) { C.toast("আগে একটা জোছনা (.jn) ফাইল খুলুন"); return; }
    const text = lf(tab.model.getValue());
    let state = null, own = false;
    if (tab.path) {
      const beside = await read(jsonPath(tab.path));
      // পাশের ব্লক-ফাইল তখনই খাটে যখন সেটা থেকে এই কোডই তৈরি হয়
      if (beside !== null) {
        const checked = B.clean(beside);
        if (!checked.bad && B.toCode(checked.state).trim() === text.trim()) { state = checked.state; own = true; }
      }
    }
    if (open() && await mayReplace()) put(state || B.fromCode(text), tab.path ? { path: tab.path, written: text, foreign: !own } : null);
  }

  // ───────────── পাশের তালিকা ─────────────
  function render(box) {
    box.textContent = "";
    const wrap = el("div", "jbx-side");
    wrap.append(el("p", "", "রঙিন ব্লক টেনে প্রোগ্রাম বানান। পাশেই আসল জোছনা কোড দেখতে পাবেন।"),
      button("btn", "ব্লকের পাতা খুলুন", open),
      button("btn secondary", "খোলা ফাইলটি ব্লকে দেখুন", openCurrent),
      el("h4", "", "তৈরি উদাহরণ"));
    for (const example of B.examples) {
      const item = button("lesson", undefined, () => loadExample(example));
      item.append(el("b", "", example.title), el("span", "", example.sub));
      wrap.appendChild(item);
    }
    box.appendChild(wrap);
  }

  window.addEventListener("keydown", (e) => {
    const modal = document.getElementById("modal-back");
    if (!isOpen() || (modal && !modal.hidden)) return;
    const keep = (e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "s";
    const go = e.key === "F5" && !e.shiftKey;
    if (!keep && !go) return;
    e.preventDefault();
    e.stopPropagation();
    if (go) runBlocks(); else saveByButton();
  }, true);
  window.addEventListener("beforeunload", () => { if (draftTimer) keepDraft(); });
  document.addEventListener("click", (e) => {
    if (!isOpen() || !e.target.closest) return;
    // উপরের বড় ‘চালাও’ বোতাম পাতার আড়ালের ফাইল নয়, সামনের ব্লকই চালায়
    if (e.target.closest("#t-run")) { e.stopPropagation(); runBlocks(); }
    // আগে থেকে সামনে থাকা ফাইলে তালিকা থেকে আবার চাপলেও পাতা সরে যায়
    else if (e.target.closest("#tree .row")) close(true);
  }, true);

  window.JosnaExt.push({
    id: "blocks",
    init(ctx) { C = ctx; },
    view: { title: TITLE, icon: ICON, render },
    welcome: () => [{ label: TITLE, sub: "টাইপ না করে প্রোগ্রাম", icon: ICON, action: () => { if (C) { C.showView("blocks", true); open(); } } }],
    actions: () => [["josna.blocks", "ব্লক দিয়ে কোড: পাতা খুলুন", () => { open(); }]],
    onRunStart,
    onRunEnd,
  });
})();
