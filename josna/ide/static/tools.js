// জোছনা এডিটরের শেখার সরঞ্জাম:
//   * ডিবাগার — ব্রেকপয়েন্ট (F9), ধাপে ধাপে চালানো (F10/F11), চলকের মান
//   * কোড চলার ছবি — পুরো প্রোগ্রাম চালিয়ে প্রতিটি ধাপ সামনে-পিছনে দেখা
//   * এআই সহকারী — ভুল বুঝিয়ে বলা, ইঙ্গিত দেওয়া (পুরো সমাধান নয়)
//   * অনুশীলন — ৩৫টি সমস্যা (DSA সহ), এক ক্লিকে যাচাই
// app.js শুরু হওয়ার পর JosnaTools.init(ctx) ডাকে; ctx এ এডিটরের দরকারি কাজগুলো থাকে।
window.JosnaTools = (function () {
  "use strict";
  let C = null;
  const T = {};
  const $ = (id) => document.getElementById(id);
  const BN = (n) => String(n).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  T.init = function (ctx) {
    C = ctx;
    setupPaste();
    setupBreakpoints();
    setupDebugBar();
    setupViz();
    setupAssistant();
  };

  // ───────────────────── সাহায্যকারী ─────────────────────
  function relPath(abs) {
    const root = C.info().root;
    if (!abs || !root) return null;
    const norm = (p) => p.replace(/\\/g, "/");
    const a = norm(abs), r = norm(root).replace(/\/$/, "");
    if (a.toLowerCase().startsWith(r.toLowerCase() + "/")) return a.slice(r.length + 1);
    return null;
  }
  function activeJn(what) {
    const tab = C.active();
    if (!tab || !tab.path || !/\.jn$/i.test(tab.path)) { C.toast(`${what} — আগে একটা জোছনা (.jn) ফাইল খুলে সংরক্ষণ করুন`, true); return null; }
    return tab;
  }
  async function saved(tab) {
    if (C.isDirty(tab)) return await C.save(tab);
    return true;
  }

  // ───────────────────── মান আঁকা (ডিবাগার আর ছবি দুটোতেই) ─────────────────────
  const KIND = { "পূর্ণসংখ্যা": "num", "দশমিক": "num", "জটিল সংখ্যা": "num", "লেখা": "str", "বুলিয়ান": "bool", "কিছুনা": "none" };
  function renderValue(v, aliases) {
    if (!v) return el("span", "v-prim", "?");
    if (v.items) {
      const box = el("div", "v-list");
      const head = el("div", "v-head", `${v.t} · ${BN(v.n)}টি`);
      if (aliases && v.id && aliases.get(v.id) && aliases.get(v.id).length > 1) head.appendChild(el("span", "v-alias", "একই: " + aliases.get(v.id).join(", ")));
      box.appendChild(head);
      const row = el("div", "v-cells");
      v.items.forEach((it, i) => {
        const cell = el("div", "v-cell");
        cell.appendChild(renderValue(it, aliases));
        if (v.t === "তালিকা" || v.t === "টাপল") cell.appendChild(el("span", "v-idx", BN(i)));
        row.appendChild(cell);
      });
      if (!v.items.length) row.appendChild(el("span", "v-empty", "খালি"));
      if (v.n > v.items.length) row.appendChild(el("span", "v-more", `… আরও ${BN(v.n - v.items.length)}টি`));
      box.appendChild(row);
      return box;
    }
    if (v.pairs) {
      const box = el("div", "v-dict");
      const head = el("div", "v-head", `অভিধান · ${BN(v.n)}টি`);
      if (aliases && v.id && aliases.get(v.id) && aliases.get(v.id).length > 1) head.appendChild(el("span", "v-alias", "একই: " + aliases.get(v.id).join(", ")));
      box.appendChild(head);
      const t = el("table");
      v.pairs.forEach(([k, x]) => {
        const tr = el("tr");
        const a = el("td", "k"); a.appendChild(renderValue(k, aliases));
        const b = el("td"); b.appendChild(renderValue(x, aliases));
        tr.append(a, b); t.appendChild(tr);
      });
      if (!v.pairs.length) { const tr = el("tr"); tr.appendChild(el("td", "v-empty", "খালি")); t.appendChild(tr); }
      box.appendChild(t);
      return box;
    }
    if (v.attrs) {
      const box = el("div", "v-obj");
      box.appendChild(el("div", "v-head", `${v.cls} (বস্তু)`));
      const t = el("table");
      v.attrs.forEach(([k, x]) => {
        const tr = el("tr");
        tr.append(el("td", "k", k));
        const b = el("td"); b.appendChild(renderValue(x, aliases)); tr.appendChild(b);
        t.appendChild(tr);
      });
      box.appendChild(t);
      return box;
    }
    const s = el("span", "v-prim " + (KIND[v.t] || "other"), v.v);
    s.title = v.t;
    return s;
  }
  // একই তালিকা/অভিধান কোন কোন চলকে আছে (দুটো নাম, একটাই জিনিস — নতুনদের খুব কাজে লাগে)
  function aliasMap(frames) {
    const m = new Map();
    for (const f of frames) for (const [name, v] of f.vars) {
      if (v && v.id) { if (!m.has(v.id)) m.set(v.id, []); m.get(v.id).push(name); }
    }
    return m;
  }
  function renderFrames(box, frames, prev) {
    box.innerHTML = "";
    const aliases = aliasMap(frames);
    const prevVars = new Map();
    (prev || []).forEach((f, i) => f.vars.forEach(([n, v]) => prevVars.set(i + "|" + f.name + "|" + n, JSON.stringify(v))));
    frames.slice().reverse().forEach((f, ri) => {
      const i = frames.length - 1 - ri;
      const card = el("div", "frame" + (ri === 0 ? " top" : ""));
      card.appendChild(el("div", "frame-name", (f.name === "মূল অংশ" ? "মূল অংশ" : `কাজ ${f.name}()`) + ` · লাইন ${BN(f.line)}`));
      if (!f.vars.length) card.appendChild(el("div", "v-empty", "এখনও কোনো চলক নেই"));
      const t = el("table", "vars");
      for (const [name, v] of f.vars) {
        if (v && (v.t === "কাজ" || v.t === "শ্রেণী") && f.name === "মূল অংশ" && !T.showFuncs) continue;
        const tr = el("tr");
        const key = i + "|" + f.name + "|" + name;
        if (prev && prevVars.get(key) !== JSON.stringify(v)) tr.className = prevVars.has(key) ? "changed" : "new";
        tr.appendChild(el("td", "name", name));
        const td = el("td"); td.appendChild(renderValue(v, aliases)); tr.appendChild(td);
        t.appendChild(tr);
      }
      card.appendChild(t);
      box.appendChild(card);
    });
  }

  // ───────────────────── পেস্ট: পাইথন কোড → জোছনা, আর বাঁকা উদ্ধৃতিচিহ্ন সোজা ─────────────────────
  const CURLY = {};   // বাঁকা উদ্ধৃতিচিহ্ন (বিজয়, অভ্র, মোবাইল) → সোজা; josna/typing_fix.py এর সাথে একই তালিকা
  for (const c of "“”„‟〝〞＂") CURLY[c] = '"';
  for (const c of "‘’‚‛＇") CURLY[c] = "'";
  // লাইনের এই অংশ পর্যন্ত কোথায় আছি: "code", "#" (মন্তব্য), অথবা খোলা লেখার (স্ট্রিং) উদ্ধৃতিচিহ্ন
  function quoteState(text) {
    let q = null;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === "\\") { i++; continue; } if (c === q) q = null; }
      else if (c === '"' || c === "'") q = c;
      else if (c === "#") return "#";
    }
    return q || "code";
  }
  // সোজা করা উচিত? কোডে হলে হ্যাঁ (লেখা খোলে); লেখার ভিতরে একই ধরনের হলে হ্যাঁ (লেখা বন্ধ করে —
  // বিজয় খোলা আর বন্ধ দুটোতেই ” দেয়)। অন্য ধরনেরটা লেখার ভিতরে থাকলে সেটা লেখারই অংশ, তাই থাকে।
  function straighten(before, ch) { const s = quoteState(before); return s === "code" || s === CURLY[ch]; }
  function setupPaste() {
    const editor = C.editor(), monaco = C.monaco();
    // বিজয়/অভ্র চালু রেখেই উদ্ধৃতিচিহ্ন: কিবোর্ড ” বা ’ দিলে সেটাকে সোজা " বা ' হিসেবে "টাইপ" করা হয়,
    // তাই VS Code এর মতোই জোড়া বন্ধ হয় ("" ) আর বন্ধের চিহ্ন দিলে তার উপর দিয়ে চলে যায়।
    // কিবোর্ড যেটাই হোক: Ctrl+' দিলে ', Ctrl+Shift+' দিলে " (বিজয় Ctrl এর সাথের চাপ বদলায় না)।
    editor.onKeyDown((ev) => {
      const tab = C.active(), be = ev.browserEvent;
      if (!tab || tab.lang !== "josna") return;
      let text = null;
      if ((be.ctrlKey || be.metaKey) && !be.altKey && be.code === "Quote") text = be.shiftKey ? '"' : "'";
      else if (!be.ctrlKey && !be.altKey && !be.metaKey && be.key in CURLY) {
        const pos = editor.getPosition();
        if (straighten(editor.getModel().getLineContent(pos.lineNumber).slice(0, pos.column - 1), be.key)) text = CURLY[be.key];
      }
      if (text === null) return;
      ev.preventDefault();
      ev.stopPropagation();
      editor.trigger("keyboard", "type", { text });
    });
    // যে কিবোর্ড keydown এ অক্ষরটা জানায় না (সরাসরি অক্ষর পাঠায়), তার জন্য: বসে যাওয়ার পর সোজা করা
    editor.onDidChangeModelContent((e) => {
      const tab = C.active();
      if (!tab || tab.lang !== "josna" || e.isUndoing || e.isRedoing || e.isFlush) return;
      const model = editor.getModel();
      const edits = [];
      for (const ch of e.changes) {
        if (ch.text.length !== 1 || !(ch.text in CURLY)) continue;
        const pos = model.getPositionAt(ch.rangeOffset);
        if (!straighten(model.getLineContent(pos.lineNumber).slice(0, pos.column - 1), ch.text)) continue;
        edits.push({ range: new monaco.Range(pos.lineNumber, pos.column, pos.lineNumber, pos.column + 1), text: CURLY[ch.text] });
      }
      if (edits.length) setTimeout(() => model.pushEditOperations([], edits, () => null), 0);
    });
    editor.onDidPaste(async (e) => {
      const tab = C.active();
      if (!tab || tab.lang !== "josna" || C.load("josna-paste-convert", "ask") === "never") return;
      const model = editor.getModel();
      const text = model.getValueInRange(e.range);
      if (text.length < 6 || !/\b(def|print|import|for|while|if|return|class)\b/.test(text)) return;
      let r;
      try { r = await C.api("convert/paste", { text, bangla_digits: true }); } catch (err) { return; }
      if (!r.python || r.text === text) return;
      const apply = () => {
        if (model.getValueInRange(e.range) !== text) return;  // এর মধ্যে বদলে গেছে
        editor.executeEdits("josna-paste", [{ range: e.range, text: r.text }]);
        editor.pushUndoStop();
        C.toast("পাইথন কোড জোছনায় রূপান্তর হলো — আগের মতো চাইলে Ctrl+Z");
      };
      if (C.load("josna-paste-convert", "ask") === "always") return apply();
      const choice = await C.dialog({
        title: "পাইথন কোড মনে হচ্ছে",
        text: "পেস্ট করা কোডটা জোছনায় (বাংলা কিওয়ার্ডে) রূপান্তর করব?\n\n" + r.text.split("\n").slice(0, 6).join("\n") +
          (r.text.split("\n").length > 6 ? "\n…" : ""),
        buttons: [{ id: "yes", label: "রূপান্তর করো", primary: true }, { id: "always", label: "সবসময় করো" },
          { id: "no", label: "যেমন আছে রাখো" }, { id: "never", label: "আর জিজ্ঞেস কোরো না" }],
      });
      if (choice.button === "always" || choice.button === "never") C.store("josna-paste-convert", choice.button);
      if (choice.button === "yes" || choice.button === "always") apply();
    });
  }

  // ───────────────────── ব্রেকপয়েন্ট ─────────────────────
  const bpDeco = new Map(); // path -> decoration ids
  const bpKey = () => "josna-ide-bps:" + C.info().root;
  function bpLines(path) {
    const m = C.monaco().editor.getModel(C.uriFor(path));
    const ids = bpDeco.get(path) || [];
    if (!m) return (C.load(bpKey(), {})[path] || []);
    const lines = new Set();
    for (const id of ids) { const r = m.getDecorationRange(id); if (r) lines.add(r.startLineNumber); }
    return [...lines].sort((a, b) => a - b);
  }
  function setBp(path, lines) {
    const monaco = C.monaco();
    const m = monaco.editor.getModel(C.uriFor(path));
    if (!m) return;
    const decos = lines.filter((n) => n <= m.getLineCount()).map((n) => ({
      range: new monaco.Range(n, 1, n, 1),
      options: { glyphMarginClassName: "bp-glyph", glyphMarginHoverMessage: { value: "ব্রেকপয়েন্ট — ডিবাগে এখানে থামবে (F9 দিয়ে সরান)" }, stickiness: 1 },
    }));
    bpDeco.set(path, m.deltaDecorations(bpDeco.get(path) || [], decos));
    persistBps();
  }
  function persistBps() {
    const all = C.load(bpKey(), {});
    for (const p of bpDeco.keys()) { const l = bpLines(p); if (l.length) all[p] = l; else delete all[p]; }
    C.store(bpKey(), all);
  }
  function allBreakpoints() {
    const all = C.load(bpKey(), {});
    for (const p of bpDeco.keys()) all[p] = bpLines(p);
    return all;
  }
  T.toggleBreakpoint = function (line) {
    const tab = C.active();
    if (!tab || !tab.path || !/\.jn$/i.test(tab.path)) { C.toast("ব্রেকপয়েন্ট শুধু সংরক্ষিত .jn ফাইলে দেওয়া যায়"); return; }
    line = line || C.editor().getPosition().lineNumber;
    const lines = new Set(bpLines(tab.path));
    if (lines.has(line)) lines.delete(line); else lines.add(line);
    setBp(tab.path, [...lines]);
    if (dbg.run) C.api("debug/cmd", { id: dbg.run.id, cmd: "breakpoints", breakpoints: allBreakpoints() }).catch(() => {});
  };
  function setupBreakpoints() {
    const editor = C.editor(), monaco = C.monaco();
    editor.updateOptions({ glyphMargin: true });
    editor.onMouseDown((e) => {
      const t = e.target.type;
      if (t === monaco.editor.MouseTargetType.GUTTER_GLYPH_MARGIN) T.toggleBreakpoint(e.target.position.lineNumber);
    });
    editor.onDidChangeModel(() => {
      const tab = C.active();
      if (!tab || !tab.path || bpDeco.has(tab.path)) return;
      const saved = C.load(bpKey(), {})[tab.path];
      if (saved && saved.length) setBp(tab.path, saved);
      applyExecDeco();
      applyVizDeco();
    });
    let t = 0;
    editor.onDidChangeModelContent(() => { clearTimeout(t); t = setTimeout(persistBps, 600); markVizStale(); });
  }

  // ───────────────────── ডিবাগার ─────────────────────
  const dbg = { run: null, paused: null, exec: { path: null, ids: [] } };
  T.debugging = () => !!dbg.run;
  T.startDebug = async function (stopAtStart) {
    const tab = activeJn("ডিবাগ করতে");
    if (!tab || !(await saved(tab))) return;
    const bps = allBreakpoints();
    const any = Object.values(bps).some((l) => l.length);
    C.startRun({ path: tab.path, breakpoints: bps, stopAtStart: stopAtStart || !any },
      `${tab.name} ডিবাগ হচ্ছে`, C.dirName(tab.path), { route: "debug/start", debug: true });
    if (!any && !stopAtStart) C.toast("কোনো ব্রেকপয়েন্ট নেই, তাই প্রথম লাইনেই থামছে। লাইন নম্বরের বাঁয়ে ক্লিক করে ব্রেকপয়েন্ট দিন।");
  };
  T.onRunStart = function (run) {
    if (!run.debug) return;
    dbg.run = run;
    dbg.paused = null;
    showDebugBar(true, false);
    $("vars-box").innerHTML = '<p class="empty-note">প্রোগ্রাম চলছে… ব্রেকপয়েন্টে বা পরের ধাপে থামলে এখানে চলকের মান দেখাবে।</p>';
  };
  T.onDebug = async function (ev, run) {
    if (run !== dbg.run) return;
    if (ev.ev === "paused") {
      dbg.paused = ev;
      showDebugBar(true, true);
      const rel = relPath(ev.file);
      if (rel) await C.openFile(rel, { line: ev.line });
      setExec(rel, ev.line, ev.reason === "exception");
      const reason = { breakpoint: "ব্রেকপয়েন্টে থেমেছে", step: "এক ধাপ এগোল", pause: "থামানো হয়েছে", exception: "ভুলের জায়গায় থেমেছে" }[ev.reason] || "থেমেছে";
      $("dbg-status").textContent = `⏸ ${reason} · লাইন ${BN(ev.line)}`;
      C.status(`⏸ থেমে আছে: লাইন ${BN(ev.line)}`);
      const box = $("vars-box");
      renderFrames(box, ev.frames, dbg.lastFrames);
      if (ev.error) box.prepend(el("div", "dbg-error", ev.error));
      box.prepend(el("p", "vars-tip", ev.reason === "exception"
        ? "হলুদ নয়, লাল লাইনে ভুল হয়েছে। চলকের মানগুলো দেখে বুঝুন কেন। ▶ চাপলে প্রোগ্রাম শেষ হবে।"
        : "হলুদ লাইনটা এখনও চলেনি — এরপর চলবে। F10: পরের লাইন, F11: কাজের ভিতরে, F8: পরের ব্রেকপয়েন্ট পর্যন্ত।"));
      dbg.lastFrames = ev.frames;
      C.showPanel("vars");
    } else if (ev.ev === "end") {
      endDebug();
    }
  };
  T.onRunEnd = function (run) {
    if (run && run === dbg.run) endDebug();
    if (run && run.failed) offerExplain(run);
  };
  function endDebug() {
    dbg.run = null; dbg.paused = null; dbg.lastFrames = null;
    setExec(null);
    showDebugBar(false);
    C.status("");
  }
  T.debugCmd = async function (cmd) {
    if (!dbg.run) {
      if (cmd === "next" || cmd === "step") return T.startDebug(true);
      return;
    }
    if (cmd !== "pause" && !dbg.paused) return;
    dbg.paused = null;
    setExec(null);
    showDebugBar(true, false);
    $("dbg-status").textContent = "▶ চলছে…";
    try { await C.api("debug/cmd", { id: dbg.run.id, cmd }); } catch (e) { C.toast(e.message, true); }
  };
  function setExec(path, line, isError) {
    const monaco = C.monaco();
    dbg.exec.want = path ? { path, line, isError } : null;
    applyExecDeco();
  }
  function applyExecDeco() {
    const monaco = C.monaco();
    for (const m of monaco.editor.getModels()) {
      const old = m.__josnaExec || [];
      let decos = [];
      const w = dbg.exec.want;
      if (w && C.uriFor(w.path).toString() === m.uri.toString()) {
        decos = [{ range: new monaco.Range(w.line, 1, w.line, 1), options: { isWholeLine: true, className: w.isError ? "exec-error" : "exec-line", glyphMarginClassName: w.isError ? "exec-glyph err" : "exec-glyph" } }];
      }
      m.__josnaExec = m.deltaDecorations(old, decos);
    }
  }
  function setupDebugBar() {
    const bar = $("dbg-bar");
    bar.querySelectorAll("[data-dbg]").forEach((b) => b.addEventListener("click", () => {
      const c = b.dataset.dbg;
      if (c === "stop") C.stopRun(); else T.debugCmd(c);
    }));
  }
  function showDebugBar(on, paused) {
    $("dbg-bar").hidden = !on;
    if (!on) return;
    $("dbg-bar").querySelectorAll("[data-dbg]").forEach((b) => {
      const c = b.dataset.dbg;
      b.disabled = c === "pause" ? !!paused : c === "stop" ? false : !paused;
    });
  }

  // ───────────────────── কোড চলার ছবি ─────────────────────
  const viz = { data: null, i: 0, path: null, stale: false, ids: [] };
  function setupViz() {
    $("viz-close").addEventListener("click", T.closeViz);
    $("viz-first").addEventListener("click", () => vizGo(0));
    $("viz-prev").addEventListener("click", () => vizGo(viz.i - 1));
    $("viz-next").addEventListener("click", () => vizGo(viz.i + 1));
    $("viz-last").addEventListener("click", () => viz.data && vizGo(viz.data.steps.length - 1));
    $("viz-range").addEventListener("input", (e) => vizGo(+e.target.value));
    $("viz-again").addEventListener("click", () => T.openViz());
    $("viz-funcs").addEventListener("change", (e) => { T.showFuncs = e.target.checked; vizGo(viz.i); });
    $("viz-group").addEventListener("keydown", (e) => {
      if (e.target.tagName === "TEXTAREA" || e.target.tagName === "INPUT" && e.target.type !== "range") return;
      if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); vizGo(viz.i + 1); }
      else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); vizGo(viz.i - 1); }
      else if (e.key === "Home") { e.preventDefault(); vizGo(0); }
      else if (e.key === "End" && viz.data) { e.preventDefault(); vizGo(viz.data.steps.length - 1); }
    });
  }
  T.vizOpen = () => !$("viz-group").hidden;
  T.closeViz = function () {
    $("viz-group").hidden = true;
    $("sash-viz").hidden = true;
    viz.data = null;
    applyVizDeco();
  };
  T.openViz = async function () {
    const tab = activeJn("কোড চলার ছবি দেখতে");
    if (!tab || !(await saved(tab))) return;
    C.closeBook();
    $("viz-group").hidden = false;
    $("sash-viz").hidden = false;
    viz.path = tab.path;
    const src = tab.model.getValue();
    const needs = (src.match(/ইনপুট\s*\(/g) || []).length;
    const body = $("viz-body");
    if (needs) {
      body.innerHTML = "";
      const form = el("div", "viz-input");
      form.appendChild(el("b", null, "এই প্রোগ্রাম ইনপুট চায়"));
      form.appendChild(el("p", null, "ছবি বানানোর সময় প্রোগ্রাম যা জিজ্ঞেস করবে, তার উত্তরগুলো আগেই লিখে দিন — প্রতিটি উত্তর আলাদা লাইনে।"));
      const ta = el("textarea");
      ta.rows = Math.min(8, Math.max(3, needs + 1));
      ta.value = C.load("josna-viz-inputs:" + tab.path, "");
      ta.placeholder = "যেমন:\nরহিম\n২৫";
      const go = el("button", "btn", "ছবি বানাও");
      go.type = "button";
      go.addEventListener("click", () => {
        C.store("josna-viz-inputs:" + tab.path, ta.value);
        buildViz(tab, ta.value.split("\n").filter((x, i, a) => x !== "" || i < a.length - 1));
      });
      ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.ctrlKey) go.click(); });
      form.append(ta, go);
      body.appendChild(form);
      setTimeout(() => ta.focus(), 50);
      $("viz-controls").hidden = true;
      return;
    }
    buildViz(tab, []);
  };
  async function buildViz(tab, inputs) {
    const body = $("viz-body");
    body.innerHTML = '<p class="empty-note">প্রোগ্রামটা ধাপে ধাপে চালিয়ে ছবি বানানো হচ্ছে…</p>';
    $("viz-controls").hidden = true;
    let data;
    try { data = await C.api("viz/trace", { path: tab.path, inputs }); }
    catch (e) { body.innerHTML = ""; body.appendChild(el("div", "dbg-error", e.message)); return; }
    viz.data = data; viz.stale = false;
    $("viz-stale").hidden = true;
    if (!data.steps.length) { body.innerHTML = ""; body.appendChild(el("p", "empty-note", "কোনো ধাপ পাওয়া যায়নি — ফাইলে কি কোনো কোড আছে?")); return; }
    $("viz-controls").hidden = false;
    $("viz-range").max = data.steps.length - 1;
    vizGo(0);
    $("viz-group").focus();
  }
  function vizGo(i) {
    const d = viz.data;
    if (!d) return;
    i = Math.max(0, Math.min(d.steps.length - 1, i));
    viz.i = i;
    const s = d.steps[i], prev = i > 0 ? d.steps[i - 1] : null;
    $("viz-range").value = i;
    $("viz-count").textContent = `ধাপ ${BN(i + 1)} / ${BN(d.steps.length)}`;
    const body = $("viz-body");
    body.innerHTML = "";
    const what = el("div", "viz-what" + (s.event === "exception" ? " err" : ""));
    if (s.event === "exception") what.textContent = `✗ লাইন ${BN(s.line)} এ ভুল: ${s.error || ""}`;
    else if (s.event === "return") {
      what.textContent = `↩ কাজ ${s.frames[s.frames.length - 1].name}() শেষ — ফেরত দিল `;
      what.appendChild(renderValue(s.ret));
    } else what.textContent = `➜ এবার লাইন ${BN(s.line)} চলবে` + (prev && prev.event === "line" ? ` (এইমাত্র চলেছে লাইন ${BN(prev.line)})` : "");
    body.appendChild(what);
    const frames = el("div", "viz-frames");
    renderFrames(frames, s.frames, prev ? prev.frames : null);
    body.appendChild(frames);
    const out = d.output.slice(0, s.out);
    const ob = el("div", "viz-out");
    ob.appendChild(el("div", "v-head", "আউটপুট (এই পর্যন্ত)"));
    ob.appendChild(el("pre", null, out || "— এখনও কিছু দেখানো হয়নি —"));
    body.appendChild(ob);
    if (i === d.steps.length - 1) {
      if (d.truncated) body.appendChild(el("div", "viz-note", `${BN(d.max_steps)} ধাপের পরে ছবি থামানো হয়েছে (অসীম লুপ আছে কি?)।`));
      else if (!d.error) body.appendChild(el("div", "viz-note ok", "✓ প্রোগ্রাম শেষ।"));
    }
    applyVizDeco();
    const tab = C.active();
    if (tab && tab.path === viz.path) {
      const rel = relPath(s.file) || viz.path;
      if (rel === viz.path) C.editor().revealLineInCenterIfOutsideViewport(s.line);
    }
  }
  function applyVizDeco() {
    const monaco = C.monaco();
    for (const m of monaco.editor.getModels()) {
      const old = m.__josnaViz || [];
      let decos = [];
      const d = viz.data;
      if (d && !$("viz-group").hidden && viz.path && C.uriFor(viz.path).toString() === m.uri.toString()) {
        const s = d.steps[viz.i], p = viz.i > 0 ? d.steps[viz.i - 1] : null;
        if (p && p.event === "line" && p.line !== s.line && relPath(p.file) === viz.path)
          decos.push({ range: new monaco.Range(p.line, 1, p.line, 1), options: { isWholeLine: true, className: "viz-prev" } });
        if (relPath(s.file) === viz.path)
          decos.push({ range: new monaco.Range(s.line, 1, s.line, 1), options: { isWholeLine: true, className: s.event === "exception" ? "exec-error" : "viz-next", glyphMarginClassName: s.event === "exception" ? "exec-glyph err" : "viz-glyph" } });
      }
      m.__josnaViz = m.deltaDecorations(old, decos);
    }
  }
  function markVizStale() {
    if (!viz.data || viz.stale) return;
    const tab = C.active();
    if (tab && tab.path === viz.path) { viz.stale = true; $("viz-stale").hidden = false; }
  }

  // ───────────────────── এআই সহকারী ─────────────────────
  // history: এই কথোপকথনের আগের প্রশ্ন-উত্তর (শুধু সাদা লেখা); job: যে উত্তরটা এখন আসছে; image: পরের প্রশ্নের সাথে যাবে
  const AI = { history: [], job: null, image: null };
  const HISTORY_TURNS = 12, HISTORY_CHARS = 40000, IMAGE_LIMIT = 5 * 1024 * 1024;
  const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"];
  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
  function button(cls, text, label, onClick) {
    const b = el("button", cls, text);
    b.type = "button";
    if (label) { b.title = label; b.setAttribute("aria-label", label); }
    b.addEventListener("click", onClick);
    return b;
  }

  function setupAssistant() {
    $("ai-send").addEventListener("click", () => T.askAI("ask"));
    $("ai-q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); T.askAI("ask"); } });
    $("ai-hint").addEventListener("click", () => T.askAI("hint"));
    $("ai-explain").addEventListener("click", () => T.askAI("explain"));
    $("ai-clear").addEventListener("click", newConversation);
    $("ai-set").addEventListener("click", T.aiSettings);
    setupPicture();
    setupMic();
    C.api("ai/status").then(showProvider).catch(() => { /* পরে সেটিংস খুললে আবার দেখা হবে */ });
  }
  // প্যানেলের বোতামে এখনকার সেবার নাম
  function showProvider(s) {
    const p = (s.providers || []).find((x) => x.id === s.provider);
    $("ai-set").textContent = "⚙ " + (p && s.ready ? p.name.replace(/ \(.*/, "") : "এআই বাছো");
  }
  T.aiSettings = function () {
    C.showSettings();
    const box = document.querySelector(".ai-settings");
    if (box) { box.scrollIntoView({ block: "start" }); box.querySelector("select").focus(); }
  };
  function newConversation() {
    stopAnswer();
    AI.job = null;
    AI.history = [];
    stopSpeaking();
    $("ai-log").textContent = "";
    $("ai-q").focus();
  }
  function remember(question, answer) {
    AI.history.push({ role: "user", text: question }, { role: "assistant", text: answer });
    const size = () => AI.history.reduce((n, m) => n + m.text.length, 0);
    while (AI.history.length > HISTORY_TURNS || size() > HISTORY_CHARS) AI.history.shift();
  }

  // ── উত্তর আঁকা ──
  // লেখা আর ```কোড``` অংশ আলাদা করা। শেষের ব্লক বন্ধ না হলেও (উত্তর আসছে) সেটা কোডই থাকে
  function splitAnswer(text) {
    const parts = [{ code: false, lines: [] }];
    for (const line of String(text).split("\n")) {
      if (/^\s*```/.test(line)) parts.push({ code: !parts[parts.length - 1].code, lines: [] });
      else parts[parts.length - 1].lines.push(line);
    }
    return parts.map((p) => ({ code: p.code, text: p.lines.join("\n") }));
  }
  function codeBox(code) {
    const wrap = el("div", "ai-codewrap");
    const bar = el("div", "ai-codebar");
    bar.append(button("ai-act", "কপি", "", () => C.copyText(code)),
      button("ai-act", "ফাইলে বসাও", "", () => insertCode(code)));
    wrap.append(el("pre", "ai-code", code), bar);
    return wrap;
  }
  // সব লেখা textContent হয়ে বসে (HTML হিসেবে নয়), তাই নিরাপদ
  function renderAnswer(box, text, streaming) {
    box.textContent = "";
    if (streaming) text = text.replace(/(^|\n)[ \t]*`{1,2}$/, "$1");  // অর্ধেক আসা ``` যেন লেখা হয়ে না দেখায়
    for (const part of splitAnswer(text)) {
      if (part.code) {
        const code = part.text.replace(/\n$/, "");
        if (code) box.appendChild(codeBox(code));
      } else {
        part.text.replace(/\*\*/g, "").split(/\n{2,}/).forEach((para) => { if (para.trim()) box.appendChild(el("p", null, para.trim())); });
      }
    }
  }
  function insertCode(code) {
    const tab = C.active(), editor = C.editor();
    if (!tab || !editor || editor.getModel() !== tab.model) { C.toast("আগে যে ফাইলে বসাবেন সেটা খুলুন", true); return; }
    if (tab.readOnly) { C.toast("এই ফাইলটি শুধু পড়ার জন্য", true); return; }
    const range = editor.getSelection();
    const before = tab.model.getLineContent(range.startLineNumber).slice(0, range.startColumn - 1);
    const after = tab.model.getLineContent(range.endLineNumber).slice(range.endColumn - 1);
    const indent = /^[ \t]*/.exec(before)[0];
    // ফাঁকা ঘরের পরে বসালে পরের লাইনগুলোও একই ইনডেন্ট পায়
    let text = before.trim() ? code : code.replace(/\n(?=.)/g, "\n" + indent);
    if (range.isEmpty()) {  // আগের লেখার সাথে একই লাইনে জুড়ে গিয়ে কোড যেন না ভাঙে
      if (before.trim() && !after.trim()) text = "\n" + indent + code.replace(/\n(?=.)/g, "\n" + indent);
      else if (!before.trim() && after.trim()) text += "\n" + indent;
    }
    editor.pushUndoStop();
    editor.executeEdits("josna-ai", [{ range, text, forceMoveMarkers: true }]);
    editor.pushUndoStop();
    editor.focus();
    C.toast("ফাইলে বসানো হলো (ফেরাতে Ctrl+Z)");
  }
  const atBottom = () => { const p = $("pane-ai"); return p.scrollHeight - p.scrollTop - p.clientHeight < 40; };
  const toBottom = () => { const p = $("pane-ai"); p.scrollTop = p.scrollHeight; };
  function bubble(cls, text) {
    const b = el("div", "ai-msg " + cls);
    if (text) renderAnswer(b, text);
    $("ai-log").appendChild(b);
    toBottom();
    return b;
  }

  // ── প্রশ্ন পাঠানো, উত্তর আসতে থাকা ──
  function stopAnswer() {
    const job = AI.job;
    if (!job || job.stopped) return;
    job.stopped = true;
    if (job.id) C.api("ai/stop", { id: job.id }).catch(() => { /* সার্ভার বন্ধ থাকলে থামানোর কিছু নেই */ });
  }
  T.askAI = async function (mode, extra) {
    extra = extra || {};
    C.showPanel("ai");
    if (AI.job) { C.toast("আগের উত্তরটা এখনও আসছে। অপেক্ষা করুন, অথবা \"থামাও\" চাপুন।", true); return; }
    const tab = C.active();
    const code = extra.code != null ? extra.code : (tab ? tab.model.getValue() : "");
    const picture = extra.label ? null : AI.image;  // অন্য জায়গার বোতাম থেকে এলে জোড়া ছবি থেকে যায়
    let question = extra.question || "";
    if (mode === "ask") {
      question = $("ai-q").value.trim() || (picture ? "ছবিটা দেখে বুঝিয়ে বলো।" : "");
      if (!question) { $("ai-q").focus(); return; }
    }
    const label = extra.label || { hint: "একটা ইঙ্গিত দাও", explain: "কোডটা বুঝিয়ে বলো", error: "ভুলটা বুঝিয়ে বলো" }[mode] || question;
    const body = { mode, code, error: extra.error || "", question, name: extra.name || "", messages: AI.history.slice() };
    if (picture) body.image = picture.data;
    const job = AI.job = { id: "", stopped: false };
    const mine = bubble("me", label);
    if (picture) {
      const img = el("img", "ai-shot"); img.src = picture.url; img.alt = "প্রশ্নের সাথে দেওয়া ছবি";
      mine.appendChild(img);
    }
    const box = bubble("bot");
    const head = el("div", "ai-badge"), out = el("div", "ai-body wait", "ভাবছে…"), foot = el("div", "ai-foot");
    const stop = button("btn secondary ai-stop", "■ থামাও", "", () => { stopAnswer(); stop.disabled = true; });
    head.hidden = true;
    foot.appendChild(stop);
    box.append(head, out, foot);
    box.setAttribute("aria-busy", "true");
    toBottom();
    let text = "", r = null;
    try {
      job.id = (await C.api("ai/start", body)).id;
      if (AI.job !== job) { C.api("ai/stop", { id: job.id }).catch(() => {}); return; }
      // প্রশ্ন পৌঁছে গেছে, এখন ঘর আর ছবি খালি করা যায়
      if (mode === "ask") $("ai-q").value = "";
      if (picture && AI.image === picture) setPicture(null);
      if (job.stopped) await C.api("ai/stop", { id: job.id });
      let pos = 0;
      do {
        r = await C.api("ai/poll", { id: job.id, pos });
        if (AI.job !== job) return;  // "মোছো" চাপা হয়েছে
        pos = r.pos;
        if (r.text) {
          const follow = atBottom();  // উপরে কিছু পড়তে থাকলে টেনে নিচে নামানো হয় না
          text += r.text;
          out.className = "ai-body";
          renderAnswer(out, text, !r.done);
          if (follow) toBottom();
        }
        if (!r.done) await sleep(80);
      } while (!r.done);
    } catch (e) {
      r = { ai: true, by: "", note: "", error: e.message };
    }
    if (AI.job !== job) return;
    AI.job = null;
    const follow = atBottom();
    box.removeAttribute("aria-busy");
    foot.textContent = "";
    out.className = "ai-body";
    renderAnswer(out, text);
    if (r.error) {
      box.classList.add("err");
      out.appendChild(el("p", null, (text ? "উত্তর মাঝপথে থেমে গেছে। " : "") + r.error));
    } else if (job.stopped) {
      foot.appendChild(el("div", "ai-badge", "আপনি থামিয়েছেন।"));
    }
    head.textContent = r.ai ? r.by : "জোছনার নিজের ব্যাখ্যা (এআই ছাড়া)";
    head.hidden = !head.textContent;
    if (!r.ai) box.classList.add("local");
    if (r.note) {
      foot.appendChild(el("div", "ai-note", r.note));
      if (!r.ai) foot.appendChild(button("btn secondary", "⚙ এআই ঠিক করো", "", T.aiSettings));
    }
    if (text && window.speechSynthesis) foot.appendChild(speakButton(text));
    if (text && r.ai) {
      let asked = picture ? `${label}\n(সাথে একটি ছবি ছিল)` : label;
      if (extra.error) asked += "\n" + extra.error.slice(0, 1500);
      remember(asked, text);
    }
    if (follow) toBottom();
  };

  // ── ছবি জোড়া ──
  function setPicture(picture) {
    AI.image = picture;
    const chip = $("ai-pic");
    chip.hidden = !picture;
    if (picture) chip.querySelector("img").src = picture.url;
    else { chip.querySelector("img").removeAttribute("src"); $("ai-file").value = ""; }
  }
  function takePicture(file) {
    if (!file) return;
    if (!IMAGE_TYPES.includes(file.type)) { C.toast("png, jpg, webp বা gif ছবি দিন", true); return; }
    if (file.size > IMAGE_LIMIT) { C.toast("ছবিটি ৫ মেগাবাইটের চেয়ে বড়। ছোট ছবি দিন।", true); return; }
    const reader = new FileReader();
    reader.onload = () => {
      const url = String(reader.result);
      setPicture({ url, data: url.slice(url.indexOf(",") + 1) });
      $("ai-q").focus();
    };
    reader.onerror = () => C.toast("ছবিটি পড়া যায়নি", true);
    reader.readAsDataURL(file);
  }
  function setupPicture() {
    $("ai-attach").addEventListener("click", () => $("ai-file").click());
    $("ai-file").addEventListener("change", () => takePicture($("ai-file").files[0]));
    $("ai-pic-x").addEventListener("click", () => { setPicture(null); $("ai-q").focus(); });
    $("ai-q").addEventListener("paste", (e) => {
      const item = Array.from((e.clipboardData && e.clipboardData.items) || []).find((i) => i.kind === "file" && i.type.startsWith("image/"));
      if (!item) return;
      e.preventDefault();
      takePicture(item.getAsFile());
    });
  }

  // ── মুখে বলা আর পড়ে শোনানো (ব্রাউজারের নিজের ব্যবস্থায়) ──
  function setupMic() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const mic = $("ai-mic");
    if (!Recognition) return;  // এই ব্রাউজারে নেই: বোতাম লুকানোই থাকে
    mic.hidden = false;
    let listening = null;
    const errors = {
      "not-allowed": "মাইক্রোফোন ব্যবহারের অনুমতি দেওয়া হয়নি। ব্রাউজারের ঠিকানার পাশ থেকে অনুমতি দিন।",
      "audio-capture": "কোনো মাইক্রোফোন পাওয়া যায়নি।",
      network: "ব্রাউজারের কথা চেনার সেবায় পৌঁছানো যায়নি। ইন্টারনেট সংযোগ দেখুন।",
      "no-speech": "কোনো কথা শোনা যায়নি। আবার চেষ্টা করুন।",
    };
    mic.addEventListener("click", () => {
      if (listening) { listening.stop(); return; }
      const rec = new Recognition();
      const before = $("ai-q").value.trim();
      rec.lang = "bn-BD";
      rec.interimResults = true;
      rec.onresult = (e) => {
        const heard = Array.from(e.results, (r) => r[0].transcript).join("");
        $("ai-q").value = (before ? before + " " : "") + heard;
      };
      rec.onerror = (e) => { if (e.error !== "aborted") C.toast(errors[e.error] || "কথা চেনা যায়নি। লিখে প্রশ্ন করুন।", true); };
      rec.onend = () => { listening = null; mic.setAttribute("aria-pressed", "false"); $("ai-q").focus(); };
      try {
        rec.start();
        listening = rec;
        mic.setAttribute("aria-pressed", "true");
      } catch (e) { C.toast("মাইক্রোফোন চালু করা যায়নি", true); }
    });
  }
  let speaking = null;  // যে বোতামের উত্তর পড়া হচ্ছে
  function stopSpeaking() {
    if (speaking) { speaking.setAttribute("aria-pressed", "false"); speaking = null; }
    if (window.speechSynthesis) window.speechSynthesis.cancel();
  }
  // কণ্ঠের তালিকা ব্রাউজার একটু দেরিতে আনে
  function bengaliVoice() {
    const synth = window.speechSynthesis;
    // কম্পিউটারের নিজের কণ্ঠ আগে: অনলাইন কণ্ঠে লেখাটি বাইরে পাঠাতে হয়
    const find = () => {
      const bn = synth.getVoices().filter((v) => /^bn([-_]|$)/i.test(v.lang));
      return bn.find((v) => v.localService) || bn[0];
    };
    if (synth.getVoices().length) return Promise.resolve(find());
    return new Promise((done) => {
      const ready = () => { synth.removeEventListener("voiceschanged", ready); done(find()); };
      synth.addEventListener("voiceschanged", ready);
      setTimeout(ready, 1500);
    });
  }
  // লম্বা লেখা একবারে দিলে কিছু ব্রাউজার মাঝপথে থেমে যায়, তাই বাক্য ধরে ছোট টুকরো
  function sentences(answer) {
    const plain = splitAnswer(answer).map((p) => (p.code ? "কোডটি পর্দায় দেখুন।" : p.text)).join("\n").replace(/[*`#_>]/g, "");
    return (plain.match(/[^।!?\n]{1,180}[।!?]?/g) || []).map((s) => s.trim()).filter(Boolean);
  }
  function speakButton(answer) {
    const b = button("ai-act ai-say", "🔊", "উত্তরটি পড়ে শোনাও (আবার চাপলে থামে)", async () => {
      const same = speaking === b;
      stopSpeaking();
      if (same) return;
      const voice = await bengaliVoice();
      if (!voice) { C.toast("এই কম্পিউটারে বা ব্রাউজারে বাংলা কণ্ঠ নেই। কম্পিউটারের ভাষার সেটিংসে বাংলা কণ্ঠ যোগ করুন, অথবা অন্য ব্রাউজারে চেষ্টা করুন।", true); return; }
      speaking = b;
      b.setAttribute("aria-pressed", "true");
      const list = sentences(answer);
      list.forEach((sentence, i) => {
        const u = new SpeechSynthesisUtterance(sentence);
        u.voice = voice;
        u.lang = voice.lang;
        if (i === list.length - 1) u.onend = () => { if (speaking === b) stopSpeaking(); };
        window.speechSynthesis.speak(u);
      });
    });
    b.setAttribute("aria-pressed", "false");
    return b;
  }

  function offerExplain(run) {
    const err = (run.errText || "").trim();
    if (!err) return;
    const m = /\(([A-Za-z]+(?:Error|Exception))\)/.exec(err);
    const row = el("div", "term-actions");
    const b = el("button", "btn", "🤖 ভুলটা বুঝিয়ে বলো");
    b.type = "button";
    b.addEventListener("click", () => T.askAI("error", { error: err, name: m ? m[1] : "", code: run.code }));
    row.appendChild(b);
    C.termNode().appendChild(row);
  }
  T.renderSettingsExtra = async function (box) {
    const sec = el("div", "ai-settings");
    const labelled = (text, node) => { const l = el("label", null, text); l.appendChild(node); return l; };
    const button = (text, cls) => { const b = el("button", "btn" + (cls ? " " + cls : ""), text); b.type = "button"; return b; };
    const field = (type, ph) => { const i = el("input"); i.type = type; i.placeholder = ph; i.autocomplete = "off"; i.spellcheck = false; return i; };
    const pick = el("select"), about = el("div", "muted"), link = el("a", null, "এখান থেকে চাবি নিন ↗");
    link.target = "_blank"; link.rel = "noopener noreferrer";
    const base = field("url", "https://…/v1"), key = field("password", "এখানে চাবি পেস্ট করুন");
    const model = field("text", ""), list = el("datalist");
    list.id = "ai-models"; model.setAttribute("list", "ai-models");
    const save = button("রাখো ও যাচাই করো"), del = button("চাবি মোছো", "secondary"), st = el("div", "ai-state");
    st.setAttribute("role", "status");
    const row = el("div", "row"); row.append(save, del);
    const baseL = labelled("ঠিকানা", base), keyL = labelled("API চাবি", key), modelL = labelled("মডেল (না বুঝলে যেমন আছে রাখুন)", model);
    sec.append(el("b", null, "এআই সহকারী"), labelled("কোন এআই", pick), about, link, baseL, keyL, modelL, list, row, st,
      el("div", "muted", "চাবি শুধু এই কম্পিউটারে থাকে। প্রশ্ন করলে আপনার কোড শুধু বাছা সেবাটির কাছে যায়। সহকারী পুরো সমাধান লিখে দেয় না, ইঙ্গিত দেয়।"));
    box.appendChild(sec);

    let status;
    const current = () => status.providers.find((p) => p.id === pick.value);
    const say = (text, cls) => { st.textContent = text; st.className = "ai-state" + (cls ? " " + cls : ""); };
    function fill() {
      const p = current();
      about.textContent = p.about;
      link.hidden = !p.key_url; if (p.key_url) link.href = p.key_url;
      link.textContent = p.needs_key ? "এখান থেকে চাবি নিন ↗" : "এখান থেকে নামান ↗";
      baseL.hidden = p.id !== "custom"; base.value = p.base || "";
      keyL.hidden = p.id === "ollama"; key.value = "";
      key.placeholder = p.key === "saved" ? "চাবি রাখা আছে (বদলাতে নতুনটা দিন)" : p.key === "env" ? `${p.env} থেকে নেওয়া হচ্ছে` : "এখানে চাবি পেস্ট করুন";
      model.value = p.model === p.default_model ? "" : p.model;
      model.placeholder = p.default_model || (p.id === "ollama" ? "নামানো প্রথম মডেলটি" : "তালিকার প্রথম মডেলটি");
      list.innerHTML = "";
      del.hidden = p.key !== "saved";
      const on = status.provider === p.id;
      if (on && p.id === "anthropic" && !status.sdk) say("একবার চালান:  pip install anthropic", "bad");
      else if (on && status.ready) say("✓ এখন এটাই চলছে", "ok");
      else say(p.key ? "চাবি আছে। এটা চালু করতে \"রাখো ও যাচাই করো\" চাপুন।" : "");
    }
    function setStatus(s, id) {
      status = s;
      pick.innerHTML = "";
      const groups = [["ফ্রিতে শুরু করা যায়", true], ["টাকা লাগতে পারে", false]];
      for (const [name, free] of groups) {
        const g = el("optgroup"); g.label = name;
        for (const p of s.providers) if (p.free === free) { const o = el("option", null, p.name + (p.key ? " ✓" : "")); o.value = p.id; g.appendChild(o); }
        pick.appendChild(g);
      }
      pick.value = id || s.provider || "gemini";
      fill();
      showProvider(s);
    }
    try { setStatus(await C.api("ai/status")); } catch (e) { say(e.message, "bad"); save.disabled = true; return; }
    pick.addEventListener("change", fill);
    save.addEventListener("click", async () => {
      const p = current();
      if (p.needs_key && !p.key && !key.value.trim() && p.id !== "anthropic") { say("আগে চাবিটা দিন", "bad"); key.focus(); return; }
      const body = { provider: p.id, model: model.value };
      if (key.value.trim()) body.key = key.value;
      if (p.id === "custom") body.base = base.value;
      save.disabled = pick.disabled = true;
      try {
        setStatus(await C.api("ai/config", body), p.id);
        say("চাবি যাচাই হচ্ছে…");
        const r = await C.api("ai/models", { provider: p.id });
        for (const m of r.models) { const o = el("option"); o.value = m; list.appendChild(o); }
        const now = current(), used = now.model;
        if (used && r.models.length && !r.models.includes(used) && p.id !== "openrouter") say(`চাবি ঠিক আছে, কিন্তু "${used}" মডেলটা তালিকায় নেই। উপরে অন্য মডেল নিন।`, "bad");
        else if (p.id === "ollama" && !r.models.length) say("Ollama চলছে, কিন্তু কোনো মডেল নেই। চালান:  ollama pull qwen3:8b", "bad");
        else say("✓ চালু হয়েছে। এখন সহকারীকে প্রশ্ন করুন।", "ok");
      } catch (e) { say(e.message, "bad"); }
      save.disabled = pick.disabled = false;
    });
    key.addEventListener("keydown", (e) => { if (e.key === "Enter") save.click(); });
    del.addEventListener("click", async () => {
      try { setStatus(await C.api("ai/config", { provider: pick.value, key: "" }), pick.value); C.toast("চাবি মুছে ফেলা হলো"); } catch (e) { say(e.message, "bad"); }
    });
  };

  // ───────────────────── অনুশীলন ─────────────────────
  T.renderPractice = async function () {
    const box = $("practice");
    let r;
    try { r = await C.api("practice/list"); } catch (e) { box.innerHTML = ""; box.appendChild(el("p", "empty-note", e.message)); return; }
    box.innerHTML = "";
    const done = r.items.filter((x) => x.solved).length;
    const head = el("div", "pr-head");
    head.appendChild(el("div", null, `${BN(r.items.length)}টির মধ্যে ${BN(done)}টি সমাধান করেছেন`));
    const bar = el("div", "pr-bar"); const fill = el("span"); fill.style.width = (100 * done / Math.max(1, r.items.length)) + "%"; bar.appendChild(fill);
    head.appendChild(bar);
    const g = el("button", "btn", "✓ এই ফাইলটি যাচাই করো");
    g.type = "button";
    g.title = "খোলা অনুশীলন ফাইলের সমাধান পরীক্ষা করো (Ctrl+Shift+Enter)";
    g.addEventListener("click", T.gradeCurrent);
    head.appendChild(g);
    box.appendChild(head);
    for (const it of r.items) {
      const b = el("button", "lesson pr-item" + (it.solved ? " solved" : ""));
      b.type = "button";
      const t = el("b", null, `${it.solved ? "✓ " : ""}অনুশীলন ${BN(it.id)}`);
      b.append(t, el("span", null, it.title));
      b.title = it.prompt;
      b.addEventListener("click", async () => {
        try {
          const o = await C.api("practice/open", { id: it.id });
          C.expand("অনুশীলন");
          await C.refreshTree();
          await C.openFile(o.path);
        } catch (e) { C.toast(e.message, true); }
      });
      b.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        C.showMenu([
          { label: "ইঙ্গিত দেখাও", action: () => C.dialog({ title: `অনুশীলন ${BN(it.id)}: ইঙ্গিত`, text: it.hint || "ইঙ্গিত নেই", buttons: [{ id: "ok", label: "ঠিক আছে", primary: true }] }) },
          { label: "এআই এর কাছে ইঙ্গিত চাও", action: () => T.askAI("hint", { question: "অনুশীলনটি হলো: " + it.prompt, label: `অনুশীলন ${BN(it.id)} এর ইঙ্গিত` }) },
        ], e.clientX, e.clientY);
      });
      box.appendChild(b);
    }
    box.appendChild(el("p", "empty-note", "ডান-ক্লিক করলে ইঙ্গিত পাবেন। টার্মিনালেও চলে:  josna অনুশীলন"));
  };
  T.isPracticeFile = (tab) => !!tab && /^#\s*অনুশীলন\s*[০-৯0-9]+/.test(tab.model.getLineContent(1));
  T.gradeCurrent = async function () {
    const tab = C.active();
    if (!T.isPracticeFile(tab)) { C.toast("আগে একটা অনুশীলন ফাইল খুলুন (পাশের তালিকার অনুশীলন থেকে)", true); return; }
    if (!(await saved(tab))) return;
    C.showPanel("term");
    C.termAppend(`\n✓? ${tab.name} যাচাই হচ্ছে…\n`, "sys");
    let r;
    try { r = await C.api("practice/grade", { path: tab.path }); } catch (e) { C.termAppend(e.message + "\n", "err"); return; }
    r.results.forEach((x, i) => {
      C.termAppend(`  ${x.ok ? "✓" : "✗"} পরীক্ষা ${BN(i + 1)}: ${x.label}\n`, x.ok ? "sys ok" : "err");
      if (!x.ok) {
        if (x.why) C.termAppend(x.why.split("\n").map((l) => "      " + l).join("\n") + "\n", "err");
        if (x.want != null) C.termAppend(`      চাওয়া হয়েছিল: ${x.want}\n`);
        if (x.got != null) C.termAppend(`      পাওয়া গেছে:   ${x.got}\n`);
      }
    });
    if (r.passed === r.total) {
      C.termAppend(`\n🎉 অভিনন্দন! ${BN(r.total)}টি পরীক্ষার সবগুলোতেই পাস।\n`, "sys ok");
      C.toast(`অনুশীলন ${BN(r.id)} সমাধান হলো! 🎉`);
    } else {
      C.termAppend(`\n${BN(r.total)}টির মধ্যে ${BN(r.passed)}টি পাস। আবার চেষ্টা করুন!\n`, "err");
      const row = el("div", "term-actions");
      const b = el("button", "btn secondary", "🤖 একটা ইঙ্গিত দাও");
      b.type = "button";
      const failed = r.results.filter((x) => !x.ok).map((x) => `${x.label}: ${x.why || ""} ${x.want != null ? "চাওয়া " + x.want + ", পাওয়া " + x.got : ""}`).join("\n");
      b.addEventListener("click", () => T.askAI("hint", { error: failed, question: "অনুশীলন " + r.title + " এর কিছু পরীক্ষা ব্যর্থ হয়েছে।", label: "ব্যর্থ পরীক্ষার ইঙ্গিত" }));
      row.appendChild(b);
      C.termNode().appendChild(row);
    }
    if (C.currentView() === "practice") T.renderPractice();
  };

  // ───────────────────── মেনু আর শর্টকাট ─────────────────────
  T.runMenu = () => [
    { label: "ধাপে ধাপে চালাও (ডিবাগ)", key: "F6", action: () => T.startDebug(false) },
    { label: "ব্রেকপয়েন্ট দাও/সরাও", key: "F9", action: () => T.toggleBreakpoint() },
    { label: "ডিবাগ: পরের লাইন", key: "F10", disabled: !(dbg.paused || !dbg.run), action: () => T.debugCmd("next") },
    { label: "ডিবাগ: কাজের ভিতরে ঢোকো", key: "F11", disabled: !dbg.paused, action: () => T.debugCmd("step") },
    { label: "ডিবাগ: কাজ থেকে বেরোও", key: "Shift+F11", disabled: !dbg.paused, action: () => T.debugCmd("out") },
    { label: "ডিবাগ: চালিয়ে যাও", key: "F8", disabled: !dbg.paused, action: () => T.debugCmd("continue") },
    "-",
    { label: "কোড চলার ছবি দেখাও", key: "Ctrl+Shift+V", action: () => T.openViz() },
    { label: "অনুশীলন যাচাই করো", key: "Ctrl+Shift+Enter", action: () => T.gradeCurrent() },
  ];
  T.helpMenu = () => [
    { label: "এআই: একটা ইঙ্গিত দাও", action: () => T.askAI("hint") },
    { label: "এআই: কোডটা বুঝিয়ে বলো", action: () => T.askAI("explain") },
    { label: "এআই সহকারীকে প্রশ্ন করো…", action: () => { C.showPanel("ai"); setTimeout(() => $("ai-q").focus(), 30); } },
  ];
  T.key = function (e) {
    const k = e.key;
    if (k === "F6") { T.startDebug(false); return true; }
    if (k === "F9") { T.toggleBreakpoint(); return true; }
    if (k === "F10") { T.debugCmd("next"); return true; }
    if (k === "F11" && e.shiftKey) { T.debugCmd("out"); return true; }
    if (k === "F11") { T.debugCmd("step"); return true; }
    if (k === "F8") { T.debugCmd("continue"); return true; }
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && e.shiftKey && k.toLowerCase() === "v") { T.openViz(); return true; }
    if (ctrl && e.shiftKey && k === "Enter") { T.gradeCurrent(); return true; }
    return false;
  };
  T.actions = () => [
    ["josna.debug", "ডিবাগ: ধাপে ধাপে চালাও (F6)", () => T.startDebug(false)],
    ["josna.bp", "ডিবাগ: ব্রেকপয়েন্ট দাও/সরাও (F9)", () => T.toggleBreakpoint()],
    ["josna.viz", "জোছনা: কোড চলার ছবি দেখাও (Ctrl+Shift+V)", () => T.openViz()],
    ["josna.grade", "অনুশীলন: এই ফাইলটি যাচাই করো (Ctrl+Shift+Enter)", () => T.gradeCurrent()],
    ["josna.aihint", "এআই: একটা ইঙ্গিত দাও", () => T.askAI("hint")],
    ["josna.aiexplain", "এআই: কোডটা বুঝিয়ে বলো", () => T.askAI("explain")],
  ];
  return T;
})();
