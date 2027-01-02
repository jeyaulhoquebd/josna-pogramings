"use strict";
/* "ঠিক করে দাও": ভুল চালানোর পরে টার্মিনালের বোতাম আর লাল দাগের বাতি (lightbulb)।
   আগে-পরে দেখিয়ে জিজ্ঞেস করা হয়; বদলটা একবার Ctrl+Z দিলেই ফিরে আসে। */
(function () {
  let C = null;
  const lastError = new Map();   // ফাইলের পথ → { text, code } (শেষ ব্যর্থ চালানো)
  const cache = new Map();       // lightbulb: মডেল → { version, fixes }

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
  const isJosna = (path) => /\.jn$/i.test(path || "");

  function suggest(path, model) {
    const last = lastError.get(path);
    // কোড বদলে গেলে পুরনো ত্রুটির বার্তার লাইন নম্বর আর মেলে না
    const error = last && last.code === model.getValue() ? last.text : "";
    return C.api("easy/fix", { source: model.getValue(), path: path || "", error });
  }

  // ───────────── আগে-পরে দেখা ─────────────
  /* দুই দল লাইনের মিল (LCS): মাঝের অপরিবর্তিত লাইন আলাদা করে দেখাতে */
  function diff(a, b) {
    const n = a.length, m = b.length;
    if (n * m > 250000) return a.map((t) => ["-", t]).concat(b.map((t) => ["+", t]));
    const d = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) d[i][j] = a[i] === b[j] ? d[i + 1][j + 1] + 1 : Math.max(d[i + 1][j], d[i][j + 1]);
    const out = [];
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && a[i] === b[j]) { out.push([" ", a[i]]); i++; j++; }
      else if (i < n && (j === m || d[i + 1][j] >= d[i][j + 1])) out.push(["-", a[i++]]);
      else out.push(["+", b[j++]]);
    }
    return out;
  }
  const lines = (text) => (text ? text.split("\n") : []);

  function preview(fix, model) {
    const before = lines(fix.before), after = lines(fix.after);
    const rows = [];
    if (fix.line > 1) rows.push([" ", model.getLineContent(fix.line - 1)]);
    rows.push(...diff(before, after));
    const next = fix.line + before.length;
    if (next <= model.getLineCount()) rows.push([" ", model.getLineContent(next)]);

    const table = el("div", "fix-diff");
    table.tabIndex = 0;
    table.setAttribute("aria-label", "আগের আর নতুন কোড");
    let old = fix.line > 1 ? fix.line - 1 : fix.line, now = old;
    let skipped = false;
    rows.forEach(([mark, text], k) => {
      // লম্বা অপরিবর্তিত অংশের মাঝখানটা গুটিয়ে রাখা
      const quiet = mark === " " && [-2, -1, 1, 2].every((s) => !rows[k + s] || rows[k + s][0] === " ") && k > 0 && k < rows.length - 1;
      if (quiet) { if (!skipped) table.appendChild(el("div", "fix-gap", "⋯")); skipped = true; old++; now++; return; }
      skipped = false;
      const row = el("div", "fix-line " + (mark === "-" ? "del" : mark === "+" ? "add" : "same"));
      const number = mark === "+" ? now++ : old++;
      if (mark === " ") now++;
      const sign = el("span", "fix-sign", mark.trim());
      if (mark !== " ") sign.setAttribute("aria-label", mark === "-" ? "আগে" : "পরে");
      row.append(el("span", "fix-no", C.BN(number)), sign, el("code", "", text));
      table.appendChild(row);
    });
    return table;
  }

  function apply(path, model, fix) {
    const editor = C.editor(), Range = C.monaco().Range;
    const count = lines(fix.before).length, total = model.getLineCount();
    const end = fix.line + count - 1;   // বদলানো অংশের শেষ লাইন
    let range, text = fix.after;
    if (!count) {                                   // শুধু নতুন লাইন যোগ
      if (fix.line > total) { range = new Range(total, model.getLineMaxColumn(total), total, model.getLineMaxColumn(total)); text = "\n" + text; }
      else { range = new Range(fix.line, 1, fix.line, 1); text += "\n"; }
    } else if (!lines(fix.after).length) {          // শুধু লাইন মোছা
      if (end < total) range = new Range(fix.line, 1, end + 1, 1);
      else range = new Range(Math.max(1, fix.line - 1), fix.line > 1 ? model.getLineMaxColumn(fix.line - 1) : 1, end, model.getLineMaxColumn(end));
    } else range = new Range(fix.line, 1, end, model.getLineMaxColumn(end));
    editor.pushUndoStop();
    editor.executeEdits("josna-fix", [{ range, text, forceMoveMarkers: true }]);
    editor.pushUndoStop();
    editor.revealLineInCenterIfOutsideViewport(Math.min(fix.line, model.getLineCount()));
    editor.setPosition({ lineNumber: Math.min(fix.line, model.getLineCount()), column: 1 });
    editor.focus();
    C.toast("বদলে দেওয়া হলো। Ctrl+Z চাপলে আগের কোড ফিরবে।");
    document.dispatchEvent(new CustomEvent("josna-fixed", { detail: { path } }));
  }

  function nothing() {
    const view = window.JosnaOverlay("ঠিক করে দাও");
    view.box.append(el("h3", "", "নিজে থেকে ঠিক করা গেল না"),
      el("p", "easy-sub", "নিশ্চিত হওয়ার মতো কোনো সমাধান পাওয়া যায়নি। ভুলের বার্তাটি পড়ুন, অথবা এআই সহকারীকে জিজ্ঞেস করুন।"));
    const row = el("div", "easy-row");
    const ai = button("এআই সহকারী খুলুন", "", () => { view.close(); C.showPanel("ai"); });
    row.append(button("থাক", "secondary", view.close), ai);
    view.box.appendChild(row);
    ai.focus();
  }

  function choose(path, model, fixes, index) {
    const fix = fixes[index];
    const view = window.JosnaOverlay("ঠিক করে দাও");
    view.box.classList.add("fix-box");
    view.box.append(el("h3", "", fix.title), preview(fix, model));
    if (!fix.sure) view.box.appendChild(el("p", "fix-guess", "এটি একটি অনুমান। বদলানোর আগে ভালো করে দেখে নিন।"));
    const row = el("div", "easy-row");
    if (fixes.length > 1) {
      row.appendChild(button(`অন্য উপায় (${C.BN(index + 1)}/${C.BN(fixes.length)})`, "secondary fix-next",
        () => choose(path, model, fixes, (index + 1) % fixes.length)));
    }
    const version = model.getVersionId();
    const ok = button("বদলে দাও", "fix-apply", () => {
      view.close();
      if (model.getVersionId() !== version) { open({ path }); return; }   // মাঝে কোড বদলেছে
      apply(path, model, fix);
    });
    row.append(button("থাক", "secondary", view.close), ok);
    view.box.appendChild(row);
    ok.focus();
  }

  /* path না দিলে খোলা ফাইল */
  async function open(options) {
    const path = (options && options.path) || (C.active() && C.active().path);
    if (!C.active() || C.active().path !== path) { if (path) await C.openFile(path); }
    const tab = C.active();
    if (!tab || !(isJosna(tab.name)) || tab.readOnly) { C.toast("আগে একটি .jn ফাইল খুলুন।", true); return; }
    const model = tab.model, version = model.getVersionId();
    let found;
    try { found = (await suggest(tab.path, model)).fixes; } catch (e) { C.toast(e.message, true); return; }
    if (C.active() !== tab) return;
    if (model.getVersionId() !== version) return open(options);
    if (!found.length) nothing();
    else choose(tab.path, model, found, 0);
  }

  // ───────────── চালানোর পরে টার্মিনালের বোতাম ─────────────
  /* ত্রুটি যে ফাইলে, তার পথ: বার্তার শেষ `ফাইল "…"` — চালানো ফাইলের ফোল্ডার থেকে */
  function errorFile(run) {
    const found = [...(run.errText || "").matchAll(/ফাইল "([^"]+)", লাইন/g)].pop();
    if (!found) return run.fixPath;
    const name = found[1].replace(/\\/g, "/").split("/").pop();
    if (!isJosna(name)) return run.fixPath;
    const dir = C.dirName(run.fixPath || "");
    return dir ? `${dir}/${name}` : name;
  }

  function offer(run) {
    const path = errorFile(run);
    if (!isJosna(path)) return;
    lastError.set(path, { text: run.errText, code: path === run.fixPath ? run.fixCode : null });
    const term = C.termNode();
    let row = term.lastElementChild;
    if (!row || !row.classList.contains("term-actions")) {   // "বুঝিয়ে বলো" এর পাশেই বসে
      row = el("div", "term-actions");
      term.appendChild(row);
    }
    const b = button("ঠিক করে দাও", "fix-term", async () => {
      const last = lastError.get(path);
      if (last && last.code === null) {   // অন্য ফাইলের ভুল: খুলে সেই কোডের সাথে বার্তাটা বাঁধা
        await C.openFile(path);
        if (C.active() && C.active().path === path) last.code = C.active().model.getValue();
      }
      open({ path });
    });
    row.appendChild(b);
    term.parentElement.scrollTop = term.parentElement.scrollHeight;
  }

  // ───────────── লাল দাগের বাতি ─────────────
  function lightbulb(monaco) {
    monaco.editor.registerCommand("josna.fix.preview", (_, path) => open({ path }));
    monaco.languages.registerCodeActionProvider("josna", {
      async provideCodeActions(model, range, context) {
        const none = { actions: [], dispose() {} };
        const tab = C.active();
        if (!context.markers.length || !tab || tab.model !== model || tab.readOnly) return none;
        let known = cache.get(model);
        if (!known || known.version !== model.getVersionId()) {
          known = { version: model.getVersionId(), fixes: suggest(tab.path, model).then((r) => r.fixes, () => []) };
          cache.set(model, known);
        }
        const fixes = await known.fixes;
        if (!fixes.length) return none;
        return {
          actions: [{ title: `ঠিক করে দাও: ${fixes[0].title}`, kind: "quickfix", diagnostics: context.markers,
            command: { id: "josna.fix.preview", title: "ঠিক করে দাও", arguments: [tab.path] } }],
          dispose() {},
        };
      },
    });
  }

  window.JosnaFix = { open };
  window.JosnaExt.push({
    id: "fix",
    init(ctx) {
      C = ctx;
      lightbulb(ctx.monaco());
    },
    onRunStart(run) {
      // "josna …" কমান্ডে কোনো নির্দিষ্ট ফাইল থাকে না
      const tab = run.label.startsWith("josna ") ? null : C.active();
      run.fixPath = tab && tab.path;
      run.fixCode = tab ? tab.model.getValue() : "";
    },
    onRunEnd(run) {
      if (run.failed && !run.stopped && (run.errText || "").trim() && run.fixPath) offer(run);
    },
    run() { return [{ label: "ভুল ঠিক করে দাও…", action: () => open() }]; },
    actions() { return [["josna.fix", "জোছনা: ভুল ঠিক করে দাও", () => open()]]; },
  });
})();
