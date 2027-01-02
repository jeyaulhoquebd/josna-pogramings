"use strict";
/* প্রথমবারের "৩ ধাপে শুরু" আর "তৈরি নমুনা থেকে শুরু"।
   নির্দেশিকাটি এডিটরের উপরে নিজের জায়গা নিয়ে বসে, তাই কোড কখনো ঢাকা পড়ে না। */
(function () {
  const SEEN = "josna-ide-intro";
  const FIRST_NAME = "প্রথম";
  const FIRST_CODE = 'দেখাও("আমি জোছনা শিখছি")\nদেখাও(২ + ৩)\n';
  let C = null;
  let card = null;     // নির্দেশিকার খোলা কার্ড
  let step = 0;        // ১, ২, ৩; শেষ হলে ৪
  let file = "";       // ১ম ধাপে বানানো ফাইল

  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const button = (text, cls, action) => {
    const b = el("button", "btn" + (cls ? " " + cls : ""), text);
    b.type = "button";
    b.addEventListener("click", action);
    return b;
  };

  // ───────────── ছোট ভাসমান জানালা (নমুনা আর ভুল ঠিক করা, দুই জায়গাতেই) ─────────────
  let overlay = null;
  window.JosnaOverlay = function (title) {
    if (overlay) overlay.close();
    const before = document.activeElement;
    const back = el("div", "easy-back");
    const box = el("div", "easy-box");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", title);
    back.appendChild(box);
    function close() {
      if (!back.isConnected) return;
      back.remove();
      document.removeEventListener("keydown", onKey, true);
      overlay = null;
      if (before && before.isConnected) before.focus();
    }
    function onKey(e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); return; }
      if (e.key !== "Tab") { if (!box.contains(e.target)) e.stopPropagation(); return; }
      // Tab জানালার ভিতরেই ঘোরে
      const list = [...box.querySelectorAll("button:not(:disabled), input")].filter((x) => x.offsetParent);
      if (!list.length) return;
      const i = list.indexOf(document.activeElement);
      const next = e.shiftKey ? (i <= 0 ? list.length - 1 : i - 1) : (i < 0 || i === list.length - 1 ? 0 : i + 1);
      e.preventDefault();
      list[next].focus();
    }
    back.addEventListener("mousedown", (e) => { if (e.target === back) close(); });
    document.addEventListener("keydown", onKey, true);
    document.body.appendChild(back);
    overlay = { box, close };
    return overlay;
  };

  // ───────────── তৈরি নমুনা থেকে শুরু ─────────────
  async function templateDialog() {
    let items;
    try { items = (await C.api("easy/templates")).templates; } catch (e) { C.toast(e.message, true); return; }
    const view = window.JosnaOverlay("তৈরি নমুনা থেকে শুরু");
    view.box.classList.add("tpl-box");

    function list(focusId) {
      view.box.textContent = "";
      view.box.appendChild(el("h3", "", "তৈরি নমুনা থেকে শুরু"));
      view.box.appendChild(el("p", "easy-sub", "একটি বেছে নিন। খোলা ফোল্ডারের ভিতরে নতুন ফোল্ডারে সব ফাইল তৈরি হবে।"));
      const grid = el("div", "tpl-grid");
      for (const t of items) {
        const c = el("button", "tpl-card");
        c.type = "button";
        c.dataset.id = t.id;
        c.append(el("b", "", t.title), el("span", "", t.about), el("small", "", "দরকার: " + t.needs));
        c.addEventListener("click", () => name(t));
        grid.appendChild(c);
      }
      const row = el("div", "easy-row");
      row.appendChild(button("থাক", "secondary", view.close));
      view.box.append(grid, row);
      (grid.querySelector(`[data-id="${CSS.escape(focusId || items[0].id)}"]`) || grid.firstChild).focus();
    }

    function name(t) {
      view.box.textContent = "";
      const form = el("form");
      const label = el("label", "", "নতুন ফোল্ডারের নাম");
      const input = el("input");
      input.value = t.id;
      input.maxLength = 80;
      input.spellcheck = false;
      label.appendChild(input);
      const error = el("p", "easy-err");
      error.setAttribute("role", "alert");
      const row = el("div", "easy-row");
      const ok = button("বানান", "", () => {});
      ok.type = "submit";
      row.append(button("ফিরে যান", "secondary", () => list(t.id)), ok);
      form.append(label, error, row);
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        ok.disabled = true;
        error.textContent = "";
        try {
          const made = await C.api("easy/new", { template: t.id, name: input.value });
          view.close();
          await C.refreshTree();
          await C.openFile(made.main);
          C.toast(`তৈরি হলো: ${made.folder}। পড়ে দেখুন README.md ফাইল।`);
        } catch (err) {
          error.textContent = err.message;
          ok.disabled = false;
          input.focus();
        }
      });
      view.box.append(el("h3", "", t.title), el("p", "easy-sub", t.about + " দরকার: " + t.needs), form);
      input.focus();
      input.select();
    }
    list();
  }

  // ───────────── ৩ ধাপে শুরু ─────────────
  const runButton = () => document.getElementById("t-run");
  const hasView = (id) => !!document.querySelector(`#activity button[data-view="${id}"]`);

  function finish() {
    C.store(SEEN, true);
    close();
  }
  function close() {
    step = 0;
    runButton().classList.remove("intro-pulse");
    if (card) { card.remove(); card = null; C.editor().layout(); }
  }

  function show(title, text, buttons) {
    if (!card) {
      card = el("section", "intro-card");
      card.setAttribute("aria-label", "৩ ধাপে শুরু");
      card.setAttribute("aria-live", "polite");
      const center = document.getElementById("center");
      center.insertBefore(card, document.getElementById("groups"));
    }
    card.textContent = "";
    card.dataset.step = String(step);
    const dots = el("div", "intro-steps");
    ["লিখুন", "চালান", "ভুল ঠিক করুন"].forEach((name, i) => {
      const s = el("span", i + 1 < step ? "done" : i + 1 === step ? "now" : "", `${C.BN(i + 1)}. ${name}`);
      if (i + 1 === step) s.setAttribute("aria-current", "step");
      dots.appendChild(s);
    });
    const body = el("div", "intro-text");
    body.append(el("b", "", title), el("span", "", text));
    const row = el("div", "intro-acts");
    row.append(...buttons);
    if (step < 4) row.appendChild(button("বাদ দিন", "secondary intro-skip", finish));
    card.append(dots, body, row);
    C.editor().layout();
  }

  function start() {
    close();
    step = 1;
    show("প্রথমে একটি ফাইল", "দুই লাইনের একটি প্রোগ্রাম বানিয়ে খুলে দিই।", [button("ফাইল বানান", "", writeFirst)]);
  }

  /* আগের কোনো ফাইলের উপর লেখা হয় না: নাম খালি না থাকলে প্রথম_২.jn, প্রথম_৩.jn … */
  async function writeFirst() {
    try {
      const taken = new Set((await C.api("fs/list", { path: "" })).items.map((x) => x.name.toLowerCase()));
      let name = `${FIRST_NAME}.jn`;
      for (let n = 2; taken.has(name); n++) name = `${FIRST_NAME}_${C.BN(n)}.jn`;
      // fs/create নিজেও আগের ফাইল থাকলে লেখে না
      await C.api("fs/create", { path: name, text: FIRST_CODE });
      file = name;
    } catch (e) { C.toast(e.message, true); return; }
    await C.refreshTree();
    await C.openFile(file);
    stepRun();
  }

  function stepRun(note) {
    step = 2;
    runButton().classList.add("intro-pulse");
    show("এবার চালান", note || "দেখাও দিয়ে পর্দায় কিছু দেখানো যায়। উপরে ডানদিকের ▶ চালাও বোতামটি চাপুন (বা F5)।", []);
  }

  /* চালু ফাইলের দ্বিতীয় লাইন থেকে শেষের বন্ধনী সরানো — Ctrl+Z দিলে ফিরে আসে। */
  async function breakCode() {
    if (!C.active() || C.active().path !== file) await C.openFile(file);
    const editor = C.editor(), model = editor.getModel();
    if (!model || !C.active() || C.active().path !== file) return 0;
    let line = 0;
    for (let i = model.getLineCount(); i >= 1; i--) if (/^\s*দেখাও\(.*\)$/.test(model.getLineContent(i))) { line = i; break; }
    const Range = C.monaco().Range;
    let edit;
    if (line) {
      const end = model.getLineMaxColumn(line);
      edit = { range: new Range(line, end - 1, line, end), text: "" };
    } else {
      line = model.getLineCount();
      edit = { range: new Range(line, model.getLineMaxColumn(line), line, model.getLineMaxColumn(line)), text: '\nদেখাও("শেষ"' };
      line += 1;
    }
    editor.pushUndoStop();
    editor.executeEdits("josna-intro", [edit]);
    editor.pushUndoStop();
    editor.setPosition({ lineNumber: line, column: model.getLineMaxColumn(line) });
    editor.revealLineInCenterIfOutsideViewport(line);
    return line;
  }

  async function stepFix() {
    step = 3;
    runButton().classList.remove("intro-pulse");
    const line = await breakCode();
    if (!card) return;
    if (!line) { done(); return; }
    show("একটি ভুল ঠিক করুন",
      `ইচ্ছা করে ${C.BN(line)} নম্বর লাইনের শেষের বন্ধনী সরিয়ে দিলাম। লাল দাগটি দেখুন, বা আবার চালান। তারপর "ঠিক করে দাও" চাপুন।`,
      [button("ঠিক করে দাও", "", () => window.JosnaFix.open({ path: file }))]);
    runButton().classList.add("intro-pulse");
  }

  function done() {
    step = 4;
    C.store(SEEN, true);
    runButton().classList.remove("intro-pulse");
    const go = (action) => () => { close(); action(); };
    const next = [];
    if (hasView("course")) next.push(button("কোর্স দেখুন", "", go(() => C.showView("course", true))));
    else next.push(button("পাঠশালা দেখুন", "", go(() => C.showView("lessons", true))));
    next.push(button("তৈরি নমুনা", "", go(templateDialog)));
    if (hasView("blocks")) next.push(button("ব্লক দিয়ে কোড", "", go(() => C.showView("blocks", true))));
    next.push(button("বন্ধ করুন", "secondary", close));
    show("হয়ে গেছে", "আপনি কোড লিখলেন, চালালেন আর ভুল ঠিক করলেন। এবার কী করবেন?", next);
  }

  /* Esc দিয়ে বন্ধ — তবে Esc যখন অন্য কিছু (সাজেশন, খোঁজার বাক্স, মেনু, জানালা) বন্ধ করছে, তখন নয় */
  function onEscape(e) {
    if (e.key !== "Escape" || !card || overlay) return;
    const busy = document.querySelector(".menu, .suggest-widget.visible, .find-widget.visible, .parameter-hints-widget.visible, .rename-box");
    const shown = (id) => { const x = document.getElementById(id); return x && !x.hidden; };
    if (busy || shown("modal-back") || shown("quick")) return;
    if (step === 4) close(); else finish();
  }

  /* ফোল্ডার আর স্বাগতম পাতা তৈরি হওয়ার পরে নির্দেশিকা দেখানো */
  function firstVisit(tries) {
    if (C.load(SEEN, false)) return;
    if (C.info() && C.info().root && (C.active() || document.querySelector("#welcome .wl-link"))) { if (!step) start(); return; }
    if (tries > 0) setTimeout(() => firstVisit(tries - 1), 200);
  }

  window.JosnaExt.push({
    id: "intro",
    init(ctx) {
      C = ctx;
      document.addEventListener("keydown", onEscape, true);
      // ভুলটা "ঠিক করে দাও" দিয়ে বা নিজে ঠিক করে চালালেই শেষ
      document.addEventListener("josna-fixed", (e) => { if (step === 3 && e.detail.path === file) done(); });
      setTimeout(() => firstVisit(50), 300);
    },
    onRunEnd(run) {
      if (!card || run.stopped || run.introPath !== file) return;
      if (step === 2) {
        if (run.failed) stepRun("লাল লেখাটি পড়ে ভুলটা ঠিক করুন, তারপর আবার চালান।");
        else stepFix();
      } else if (step === 3 && !run.failed) done();
    },
    onRunStart(run) { run.introPath = C.active() ? C.active().path : ""; },
    help() {
      return [
        { label: "৩ ধাপে শুরু", action: start },
        { label: "তৈরি নমুনা থেকে শুরু…", action: templateDialog },
      ];
    },
    actions() { return [["josna.templates", "জোছনা: তৈরি নমুনা থেকে শুরু", templateDialog]]; },
    welcome() {
      return [{
        label: "তৈরি নমুনা থেকে শুরু…", action: templateDialog,
        icon: '<path fill="none" stroke="currentColor" stroke-width="1.6" d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM16.500 13v7M13 16.500h7"/>',
      }];
    },
  });
})();
