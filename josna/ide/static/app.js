// জোছনা এডিটর — ব্রাউজারে VS Code এর মতো কোড লেখার জায়গা।
// এডিটর হলো Monaco (VS Code এর নিজের এডিটর)। ফাইল, চালানো আর ভাষার কাজ করে
// নিজের কম্পিউটারের জোছনা সার্ভার (josna/ide/server.py)।
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const BN = (n) => String(n).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  const EN = (s) => String(s).replace(/[০-৯]/g, (d) => "০১২৩৪৫৬৭৮৯".indexOf(d));
  const BOOK_BASE = "https://josna.pages.dev/";
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ───────────── গোপন চাবি আর সার্ভারের সাথে কথা ─────────────
  // ঠিকানায় আসল চাবি থাকে না — থাকে একবার-ব্যবহারের একটা কোড (#b=…)। সেটা সার্ভারকে দিয়ে
  // আসল চাবি নেওয়া হয়, আর কোডটা তখনই বাতিল হয়। তাই ঠিকানা বা ব্রাউজারের কমান্ড লাইন
  // অন্য কেউ দেখে ফেললেও সেটা দিয়ে আর কিছু করা যায় না।
  let TOKEN = "";
  let bootCode = "";
  const bm = /[#&]b=([^&]+)/.exec(location.hash);
  if (bm) {
    bootCode = bm[1];
    history.replaceState(null, "", location.pathname);
  }
  async function exchangeBootCode() {
    if (bootCode) {
      const code = bootCode;
      bootCode = "";
      try {
        const r = await fetch("/api/boot", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code }),
        });
        if (r.ok) TOKEN = String((await r.json()).token || "");
      } catch (e) { /* নিচে চাবি না থাকলে বার্তা দেখানো হয় */ }
      if (TOKEN) {
        try { sessionStorage.setItem("josna-ide-token", TOKEN); } catch (e) { /* ব্যক্তিগত মোড */ }
        return;
      }
    }
    try { TOKEN = sessionStorage.getItem("josna-ide-token") || ""; } catch (e) { /* ব্যক্তিগত মোড */ }
  }
  let offline = false;
  async function api(name, body) {
    let r;
    try {
      r = await fetch("/api/" + name, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Josna-Token": TOKEN },
        body: JSON.stringify(body || {}),
      });
    } catch (e) {
      setOffline(true);
      throw new Error("জোছনা এডিটরের সার্ভার বন্ধ — টার্মিনালে josna ide আবার চালান");
    }
    setOffline(false);
    if (r.status === 403) throw new Error("অনুমতি নেই — এডিটরটি josna ide দিয়ে আবার খুলুন");
    let data;
    try { data = await r.json(); } catch (e) { throw new Error("সার্ভারের উত্তর বোঝা যায়নি"); }
    if (data.error_bn) throw new Error(data.error_bn);
    return data;
  }
  function setOffline(v) {
    if (v === offline) return;
    offline = v;
    $("s-run").textContent = v ? "⚠ সার্ভারের সাথে যোগাযোগ নেই" : "";
  }

  // ───────────── পছন্দ (ব্রাউজারে মনে রাখা) ─────────────
  const PREF_KEY = "josna-ide-prefs";
  const prefs = Object.assign({
    theme: "dark", fontSize: 16, autosave: true, wordWrap: false, minimap: true,
    side: 260, panel: 230, panelOpen: true, book: 46, bookZoom: 1, bookPage: 1, sideOpen: true,
  }, load(PREF_KEY, {}));
  function load(key, fallback) {
    try { const v = JSON.parse(localStorage.getItem(key) || "null"); return v == null ? fallback : v; } catch (e) { return fallback; }
  }
  function store(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* ব্যক্তিগত মোড */ } }
  const savePrefs = () => store(PREF_KEY, prefs);

  // ───────────── ছোট বার্তা আর প্রশ্নের জানালা ─────────────
  let toastTimer;
  function toast(text, isErr) {
    const t = $("toast");
    t.textContent = text;
    t.className = "show" + (isErr ? " err" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.className = ""; }, isErr ? 5000 : 2600);
  }
  function dialog(opts) {
    return new Promise((resolve) => {
      const back = $("modal-back");
      $("m-title").textContent = opts.title || "";
      $("m-text").textContent = opts.text || "";
      $("m-text").hidden = !opts.text;
      const input = $("m-input");
      input.hidden = opts.input === undefined;
      input.value = opts.input || "";
      const btns = $("m-btns");
      btns.innerHTML = "";
      const done = (button) => {
        back.hidden = true;
        document.removeEventListener("keydown", onKey, true);
        resolve({ button, value: input.value.trim() });
        if (editor) setTimeout(() => editor.focus(), 0);
      };
      (opts.buttons || [{ id: "ok", label: "ঠিক আছে", primary: true }, { id: "cancel", label: "বাতিল" }]).forEach((b) => {
        const el = document.createElement("button");
        el.type = "button";
        el.className = "btn" + (b.primary ? "" : " secondary");
        el.textContent = b.label;
        el.addEventListener("click", () => done(b.id));
        btns.appendChild(el);
      });
      const primary = (opts.buttons || []).find((b) => b.primary) || { id: "ok" };
      function onKey(e) {
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done("cancel"); }
        else if (e.key === "Enter" && (document.activeElement === input || input.hidden)) { e.preventDefault(); e.stopPropagation(); done(primary.id); }
      }
      document.addEventListener("keydown", onKey, true);
      back.hidden = false;
      setTimeout(() => {
        if (!input.hidden) {
          input.focus();
          const dot = input.value.lastIndexOf(".");
          input.setSelectionRange(0, dot > 0 ? dot : input.value.length);
        } else btns.querySelector(".btn:not(.secondary)")?.focus();
      }, 0);
    });
  }
  async function ask(title, text, value) {
    const r = await dialog({ title, text, input: value || "", buttons: [{ id: "ok", label: "ঠিক আছে", primary: true }, { id: "cancel", label: "বাতিল" }] });
    return r.button === "ok" ? r.value : "";
  }
  async function confirmBox(title, text, okLabel) {
    const r = await dialog({ title, text, buttons: [{ id: "ok", label: okLabel || "হ্যাঁ", primary: true }, { id: "cancel", label: "বাতিল" }] });
    return r.button === "ok";
  }

  // ───────────── মেনু (মাথার পট্টি আর ডান-ক্লিক) ─────────────
  let openMenu = null;
  function closeMenu() {
    if (!openMenu) return;
    openMenu.el.remove();
    if (openMenu.button) openMenu.button.setAttribute("aria-expanded", "false");
    openMenu = null;
  }
  function showMenu(items, x, y, button) {
    closeMenu();
    const el = document.createElement("div");
    el.className = "menu";
    el.setAttribute("role", "menu");
    for (const it of items) {
      if (it === "-") { el.appendChild(document.createElement("hr")); continue; }
      if (!it) continue;
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("role", "menuitem");
      b.disabled = !!it.disabled;
      b.innerHTML = `${it.check !== undefined ? `<span class="chk">${it.check ? "✓" : ""}</span>` : ""}<span>${esc(it.label)}</span>${it.key ? `<span class="k">${esc(it.key)}</span>` : ""}`;
      b.addEventListener("click", () => { closeMenu(); it.action && it.action(); });
      el.appendChild(b);
    }
    document.body.appendChild(el);
    const r = el.getBoundingClientRect();
    el.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 4)) + "px";
    el.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 4)) + "px";
    el.addEventListener("keydown", (e) => {
      const list = [...el.querySelectorAll("button:not(:disabled)")];
      const i = list.indexOf(document.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); list[(i + 1) % list.length].focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); list[(i - 1 + list.length) % list.length].focus(); }
      else if (e.key === "Escape") { e.preventDefault(); closeMenu(); }
    });
    openMenu = { el, button };
    if (button) button.setAttribute("aria-expanded", "true");
    if (!button) el.querySelector("button:not(:disabled)")?.focus();
  }
  document.addEventListener("mousedown", (e) => {
    if (openMenu && !openMenu.el.contains(e.target) && !(openMenu.button && openMenu.button.contains(e.target))) closeMenu();
  }, true);
  window.addEventListener("blur", closeMenu);

  // ───────────── অবস্থা ─────────────
  let monaco = null;
  let editor = null;
  let info = { root: "", name: "" };
  const tabs = [];
  let active = null;
  let untitledN = 0;
  let selectedDir = "";
  let session = { tabs: [], active: "", expanded: [] };
  const expanded = new Set();
  const dirCache = new Map();
  const sessionKey = () => "josna-ide-session:" + info.root;
  const recentKey = "josna-ide-recent";

  const LANG_OF = { jn: "josna", py: "python", md: "markdown", txt: "plaintext", csv: "plaintext", ini: "ini", yaml: "yaml", yml: "yaml",
    xml: "xml", bat: "bat", cmd: "bat", ps1: "powershell", sh: "shell", sql: "sql", r: "r" };
  const extOf = (name) => (/\.([^.\/]+)$/.exec(name) || ["", ""])[1].toLowerCase();
  const langOf = (name) => LANG_OF[extOf(name)] || "plaintext";
  const LANG_NAME = { josna: "জোছনা", python: "পাইথন", markdown: "Markdown", plaintext: "সাধারণ লেখা" };
  const baseName = (p) => p.split("/").pop();
  const dirName = (p) => (p.includes("/") ? p.slice(0, p.lastIndexOf("/")) : "");
  const join = (a, b) => (a ? a + "/" + b : b).replace(/\/+/g, "/");

  function fileIcon(name) {
    const ext = extOf(name);
    if (ext === "jn") return '<span class="ficon"><img src="logo.svg" alt=""></span>';
    const map = { py: ["#3572A5", "py"], md: ["#519aba", "M"], json: ["#cbcb41", "{}"], csv: ["#89e051", "≡"], txt: ["#9da5b4", "≡"],
      html: ["#e34c26", "<>"], css: ["#563d7c", "#"], js: ["#cbcb41", "JS"], png: ["#a074c4", "◩"], jpg: ["#a074c4", "◩"], svg: ["#ffb13b", "◩"] };
    const [c, t] = map[ext] || ["#9da5b4", "•"];
    return `<span class="ficon" style="color:${c}">${t}</span>`;
  }

  // ───────────── শুরু ─────────────
  async function boot() {
    document.body.dataset.theme = prefs.theme;
    await exchangeBootCode();
    if (!TOKEN) {
      $("boot-msg").innerHTML = "এই পাতাটি সরাসরি খোলা যায় না।<br>টার্মিনালে লিখুন: <b>josna ide</b>";
      return;
    }
    try {
      info = await api("info");
    } catch (e) {
      $("boot-msg").textContent = e.message;
      return;
    }
    require(["vs/editor/editor.main"], () => {
      monaco = window.monaco;
      try {
        setupLanguage();
        setupEditor();
        setupUI();
        startWorkspace(true);
        initTools();
        initExt();
        $("boot").remove();
      } catch (e) {
        $("boot-msg").textContent = "এডিটর চালু করা যায়নি: " + e.message;
        console.error(e);
      }
    }, () => { $("boot-msg").textContent = "এডিটরের ফাইল আনা যায়নি (vs/)। জোছনা আবার ইনস্টল করুন।"; });
  }

  // ───────────── জোছনা ভাষা: রং, সাজেশন, ভুল… ─────────────
  function setupLanguage() {
    const W = window.JOSNA_WORDS || { keywords: [], builtins: [], methods: [], constants: [] };
    const ID = /[a-zA-Z_\u0980-\u09FF\u200c\u200d][\w\u0980-\u09FF\u200c\u200d]*/;
    monaco.languages.register({ id: "josna", extensions: [".jn"], aliases: ["জোছনা", "Josna"] });
    monaco.languages.setMonarchTokensProvider("josna", {
      keywords: W.keywords, constants: W.constants, builtins: W.builtins, methods: W.methods,
      tokenizer: {
        root: [
          [/#.*$/, "comment"],
          [/[fFrRbBuU]{0,2}"""/, { token: "string", next: "@tdq" }],
          [/[fFrRbBuU]{0,2}'''/, { token: "string", next: "@tsq" }],
          [/[fFrRbBuU]{0,2}"/, { token: "string", next: "@dq" }],
          [/[fFrRbBuU]{0,2}'/, { token: "string", next: "@sq" }],
          [/[0-9০-৯][0-9০-৯_]*(\.[0-9০-৯_]*)?([eE][-+]?[0-9০-৯]+)?j?/, "number"],
          [new RegExp("@" + ID.source), "tag"],
          [new RegExp("(\\.)(" + ID.source + ")"), ["delimiter", { cases: { "@methods": "method", "@default": "identifier" } }]],
          [new RegExp(ID.source + "(?=\\s*\\()"), { cases: { "@keywords": "keyword", "@builtins": "builtin", "@default": "function" } }],
          [ID, { cases: { "@keywords": "keyword", "@constants": "constant", "@builtins": "builtin", "@default": "identifier" } }],
          [/[{}()\[\]]/, "@brackets"],
          [/[-+*\/%=<>!&|^~:@]+/, "operator"],
          [/[,;.]/, "delimiter"],
        ],
        dq: [[/[^\\"]+/, "string"], [/\\./, "string.escape"], [/"/, { token: "string", next: "@pop" }]],
        sq: [[/[^\\']+/, "string"], [/\\./, "string.escape"], [/'/, { token: "string", next: "@pop" }]],
        tdq: [[/[^\\"]+/, "string"], [/\\./, "string.escape"], [/"""/, { token: "string", next: "@pop" }], [/"/, "string"]],
        tsq: [[/[^\\']+/, "string"], [/\\./, "string.escape"], [/'''/, { token: "string", next: "@pop" }], [/'/, "string"]],
      },
    });
    const pairs = [{ open: "{", close: "}" }, { open: "[", close: "]" }, { open: "(", close: ")" },
      { open: '"', close: '"', notIn: ["string"] }, { open: "'", close: "'", notIn: ["string", "comment"] }];
    monaco.languages.setLanguageConfiguration("josna", {
      comments: { lineComment: "#" },
      brackets: [["{", "}"], ["[", "]"], ["(", ")"]],
      autoClosingPairs: pairs,
      surroundingPairs: pairs,
      onEnterRules: [{ beforeText: /:\s*(#.*)?$/, action: { indentAction: monaco.languages.IndentAction.Indent } }],
      folding: { offSide: true },
      wordPattern: /(-?\d*\.\d\w*)|([^`~!@#%^&*()\-=+\[{\]}\\|;:'",.<>\/?\s]+)/g,
    });

    const dark = { base: "vs-dark", inherit: true, colors: { "editor.background": "#1e1e1e" }, rules: [
      { token: "keyword", foreground: "C586C0", fontStyle: "bold" }, { token: "constant", foreground: "569CD6" },
      { token: "builtin", foreground: "4EC9B0" }, { token: "function", foreground: "DCDCAA" }, { token: "method", foreground: "DCDCAA" },
      { token: "string", foreground: "CE9178" }, { token: "string.escape", foreground: "D7BA7D" },
      { token: "comment", foreground: "6A9955", fontStyle: "italic" }, { token: "number", foreground: "B5CEA8" },
      { token: "tag", foreground: "DCDCAA" }, { token: "identifier", foreground: "9CDCFE" }] };
    const light = { base: "vs", inherit: true, colors: {}, rules: [
      { token: "keyword", foreground: "AF00DB", fontStyle: "bold" }, { token: "constant", foreground: "0000FF" },
      { token: "builtin", foreground: "267F99" }, { token: "function", foreground: "795E26" }, { token: "method", foreground: "795E26" },
      { token: "string", foreground: "A31515" }, { token: "string.escape", foreground: "EE0000" },
      { token: "comment", foreground: "008000", fontStyle: "italic" }, { token: "number", foreground: "098658" },
      { token: "tag", foreground: "795E26" }, { token: "identifier", foreground: "001080" }] };
    monaco.editor.defineTheme("josna-dark", dark);
    monaco.editor.defineTheme("josna-light", light);

    const L = monaco.languages;
    const KIND = { keyword: L.CompletionItemKind.Keyword, function: L.CompletionItemKind.Function, class: L.CompletionItemKind.Class,
      variable: L.CompletionItemKind.Variable, module: L.CompletionItemKind.Module, method: L.CompletionItemKind.Method,
      property: L.CompletionItemKind.Property, constant: L.CompletionItemKind.Constant, snippet: L.CompletionItemKind.Snippet,
      field: L.CompletionItemKind.Field };
    const base = (model, pos) => ({ path: pathOfModel(model) || "<জোছনা>", source: model.getValue(),
      line: pos ? pos.lineNumber : 1, col: pos ? pos.column - 1 : 0 });
    const q = async (model, pos, extra) => { try { return await api("lang", Object.assign(base(model, pos), extra)); } catch (e) { return null; } };

    L.registerCompletionItemProvider("josna", {
      triggerCharacters: ["."],
      async provideCompletionItems(model, pos, ctx) {
        const r = await q(model, pos, { op: "complete", trigger: ctx.triggerCharacter || "" });
        if (!r) return { suggestions: [] };
        const w = model.getWordUntilPosition(pos);
        const range = new monaco.Range(pos.lineNumber, w.startColumn, pos.lineNumber, w.endColumn);
        return {
          incomplete: !!r.incomplete,
          suggestions: (r.items || []).map((it) => ({
            label: it.label, kind: KIND[it.kind] ?? L.CompletionItemKind.Text, detail: it.detail,
            documentation: it.doc ? { value: it.doc } : undefined,
            insertText: it.insert !== undefined ? it.insert : it.label,
            insertTextRules: it.snippet ? L.CompletionItemInsertTextRule.InsertAsSnippet : undefined,
            filterText: it.filter, sortText: `${it.sort || "5"}_${it.label}`, preselect: it.sort === "0", range,
            command: it.call ? { id: "editor.action.triggerParameterHints", title: "" } : undefined,
            _data: it.data,
          })),
        };
      },
      async resolveCompletionItem(item) {
        if (item._data === undefined || item.documentation) return item;
        try {
          const r = await api("lang", { op: "resolve", data: item._data, source: "" });
          if (r && r.doc) item.documentation = { value: r.doc };
        } catch (e) { /* না পেলেও চলবে */ }
        return item;
      },
    });
    L.registerSignatureHelpProvider("josna", {
      signatureHelpTriggerCharacters: ["(", ","], signatureHelpRetriggerCharacters: [")"],
      async provideSignatureHelp(model, pos) {
        const r = await q(model, pos, { op: "signature" });
        const s = r && r.signature;
        if (!s) return null;
        const params = (s.params || []).map((p) => ({ label: p }));
        let activeP = s.active || 0;
        if (params.length && activeP >= params.length) {
          const star = (s.params || []).findIndex((p) => p.startsWith("*") && !p.startsWith("**"));
          activeP = star >= 0 ? star : params.length - 1;
        }
        return { value: { signatures: [{ label: s.label, documentation: s.doc ? { value: s.doc } : undefined, parameters: params }],
          activeSignature: 0, activeParameter: activeP }, dispose() {} };
      },
    });
    L.registerHoverProvider("josna", {
      async provideHover(model, pos) {
        const r = await q(model, pos, { op: "hover" });
        const h = r && r.hover;
        if (!h || !h.md) return null;
        return { range: new monaco.Range(pos.lineNumber, h.col + 1, pos.lineNumber, h.end_col + 1), contents: [{ value: h.md }] };
      },
    });
    const locRange = (loc) => new monaco.Range(loc.line || 1, (loc.col || 0) + 1, loc.line || 1, (loc.end_col || loc.col || 0) + 1);
    L.registerDefinitionProvider("josna", {
      async provideDefinition(model, pos) {
        const r = await q(model, pos, { op: "definition" });
        const out = [];
        for (const loc of (r && r.locations) || []) {
          if (loc.outside) continue;
          const here = pathOfModel(model);
          if (!loc.path || loc.path.startsWith("<") || loc.path === here) out.push({ uri: model.uri, range: locRange(loc) });
          else {
            const m = await modelFor(loc.path);
            if (m) out.push({ uri: m.uri, range: locRange(loc) });
          }
        }
        return out;
      },
    });
    L.registerReferenceProvider("josna", {
      async provideReferences(model, pos) {
        const r = await q(model, pos, { op: "references" });
        return ((r && r.locations) || []).map((loc) => ({ uri: model.uri, range: locRange(loc) }));
      },
    });
    L.registerRenameProvider("josna", {
      async provideRenameEdits(model, pos, newName) {
        const r = await q(model, pos, { op: "rename", new_name: newName });
        if (!r) return { edits: [] };
        if (r.error_bn) return { edits: [], rejectReason: r.error_bn };
        return { edits: (r.edits || []).map((loc) => ({ resource: model.uri, versionId: undefined, textEdit: { range: locRange(loc), text: r.text } })) };
      },
    });
    const SK = { class: L.SymbolKind.Class, function: L.SymbolKind.Function, method: L.SymbolKind.Method, variable: L.SymbolKind.Variable, constant: L.SymbolKind.Constant };
    const toSym = (s) => ({ name: s.name, detail: "", kind: SK[s.kind] ?? L.SymbolKind.Variable, tags: [],
      range: new monaco.Range(s.line, 1, Math.max(s.line, s.end_line || s.line), 1000),
      selectionRange: new monaco.Range(s.line, (s.col || 0) + 1, s.line, (s.end_col || s.col || 0) + 1),
      children: (s.children || []).map(toSym) });
    L.registerDocumentSymbolProvider("josna", {
      async provideDocumentSymbols(model) {
        const r = await q(model, null, { op: "symbols" });
        return ((r && r.symbols) || []).map(toSym);
      },
    });
    L.registerDocumentFormattingEditProvider("josna", {
      async provideDocumentFormattingEdits(model) {
        const r = await q(model, null, { op: "format" });
        if (!r || typeof r.text !== "string" || r.text === model.getValue()) return [];
        return [{ range: model.getFullModelRange(), text: r.text }];
      },
    });
    L.registerCodeActionProvider("josna", {
      provideCodeActions(model, range, ctx) {
        const actions = [];
        for (const mk of ctx.markers) {
          const m = /আপনি কি '([^']+)' লিখতে চেয়েছেন/.exec(mk.message);
          if (!m) continue;
          actions.push({ title: `'${m[1]}' দিয়ে বদলাও`, kind: "quickfix", diagnostics: [mk], isPreferred: true,
            edit: { edits: [{ resource: model.uri, versionId: model.getVersionId(),
              textEdit: { range: new monaco.Range(mk.startLineNumber, mk.startColumn, mk.endLineNumber, mk.endColumn), text: m[1] } }] } });
        }
        return { actions, dispose() {} };
      },
    });
    monaco.editor.registerEditorOpener({
      openCodeEditor(source, resource, selection) {
        const path = pathOfUri(resource);
        if (!path) return false;
        openFile(path, { reveal: selection });
        return true;
      },
    });
  }

  // ───────────── এডিটর ─────────────
  function setupEditor() {
    editor = monaco.editor.create($("editor"), {
      model: null, theme: prefs.theme === "light" ? "josna-light" : "josna-dark",
      fontFamily: "Consolas, 'Nirmala UI', 'Noto Sans Bengali', 'Courier New', monospace",
      fontSize: prefs.fontSize, lineHeight: Math.round(prefs.fontSize * 1.65), automaticLayout: true,
      minimap: { enabled: prefs.minimap }, wordWrap: prefs.wordWrap ? "on" : "off", tabSize: 4, insertSpaces: true,
      detectIndentation: false, renderWhitespace: "selection", smoothScrolling: true, cursorSmoothCaretAnimation: "on",
      cursorBlinking: "smooth", unicodeHighlight: { ambiguousCharacters: false, invisibleCharacters: false, nonBasicASCII: false },
      fixedOverflowWidgets: true, bracketPairColorization: { enabled: true }, guides: { indentation: true, bracketPairs: true },
      suggest: { showWords: false, preview: true }, quickSuggestions: { other: true, comments: false, strings: false },
      stickyScroll: { enabled: true }, mouseWheelZoom: true, padding: { top: 8 }, scrollBeyondLastLine: false,
      "semanticHighlighting.enabled": false, renderLineHighlight: "all", formatOnPaste: false,
    });
    editor.onDidChangeCursorPosition((e) => {
      $("s-pos").textContent = `লাইন ${BN(e.position.lineNumber)}, কলাম ${BN(e.position.column)}`;
    });
    // F1 এর কমান্ড তালিকায় জোছনার কাজগুলো
    const acts = [
      ["josna.run", "জোছনা: ফাইলটি চালাও (F5)", runCurrent],
      ["josna.stop", "জোছনা: প্রোগ্রাম থামাও (Shift+F5)", () => stopRun()],
      ["josna.save", "ফাইল: সংরক্ষণ (Ctrl+S)", () => save(active)],
      ["josna.newfile", "ফাইল: নতুন ফাইল (Ctrl+Alt+N)", () => newFile()],
      ["josna.open", "ফাইল: ফাইল খুঁজে খোলো (Ctrl+P)", quickOpen],
      ["josna.folder", "ফাইল: অন্য ফোল্ডার খোলো", pickFolder],
      ["josna.book", "বই: পাশে খোলো/বন্ধ করো (Ctrl+Shift+B)", toggleBook],
      ["josna.test", "জোছনা: পরীক্ষা চালাও (josna test)", () => runCommand(["test"], "পরীক্ষা")],
      ["josna.check", "জোছনা: সব ফাইলে ভুল খোঁজো (josna check)", () => runCommand(["check", "."], "ভুল খোঁজা")],
      ["josna.python", "জোছনা: পাইথন কোডটি দেখাও", showPython],
      ["josna.theme", "দেখুন: গাঢ়/হালকা থিম", toggleTheme],
      ["josna.panel", "দেখুন: নিচের প্যানেল (Ctrl+J)", () => togglePanel()],
      ["josna.sidebar", "দেখুন: পাশের তালিকা (Ctrl+B)", toggleSidebar],
    ];
    for (const [id, label, run] of acts) editor.addAction({ id, label, run: () => run() });
  }

  // ───────────── শেখার সরঞ্জাম (tools.js): ডিবাগার, কোড চলার ছবি, এআই, অনুশীলন ─────────────
  const Tools = window.JosnaTools || { onRunStart() {}, onRunEnd() {}, onDebug() {}, renderPractice() {}, renderSettingsExtra() {},
    vizOpen: () => false, closeViz() {}, runMenu: () => [], helpMenu: () => [], key: () => false, debugging: () => false, debugCmd() {} };
  function initTools() {
    if (!window.JosnaTools) return;
    Tools.init({
      api, toast, dialog, load, store, copyText, showMenu, info: () => info, monaco: () => monaco, editor: () => editor,
      active: () => active, isDirty, save, openFile, uriFor, dirName, showPanel, termAppend, termNode: () => term,
      startRun, stopRun: () => stopRun(), refreshTree, expand: (p) => expanded.add(p), currentView: () => currentView, showSettings: () => showView("settings", true),
      closeBook: () => { if (!$("book-group").hidden) closeBook(); },
      status: (t) => { if (!run || !t) $("s-run").textContent = t ? t : (run ? `▶ ${run.label}…` : ""); else $("s-run").textContent = t; },
    });
    for (const [id, label, fn] of Tools.actions()) editor.addAction({ id, label, run: () => fn() });
  }

  // ───────────── বাড়তি অংশ (window.JosnaExt): প্রতিটি নিজের ফাইলে, এখানে শুধু জোড়া ─────────────
  // একটি অংশ: { id, init(ctx), view?: {title, icon, render(box)}, help?(), run?(), actions?(), welcome?(), onWelcome?(box), onRunEnd?(run), onRunStart?(run) }
  const Ext = window.JosnaExt || [];
  function extAll(name, ...args) {
    const out = [];
    for (const x of Ext) {
      if (typeof x[name] !== "function") continue;
      try { const r = x[name](...args); if (Array.isArray(r)) out.push(...r); } catch (e) { console.error(x.id, e); }
    }
    return out;
  }
  function initExt() {
    const ctx = {
      api, toast, dialog, load, store, copyText, showMenu, info: () => info, monaco: () => monaco, editor: () => editor,
      active: () => active, isDirty, save, openFile, uriFor, dirName, baseName, esc, BN, showPanel, showView, termNode: () => term,
      runCommand, runCurrent, refreshTree, openFolder: (path) => openRecentFolder(path), home: () => showHome(),
    };
    const gear = document.querySelector('#activity .spacer');
    for (const x of Ext) {
      try {
        if (x.view) {
          const b = document.createElement("button");
          b.type = "button"; b.dataset.view = x.id; b.title = x.view.title;
          b.innerHTML = `<svg class="ico" viewBox="0 0 24 24">${x.view.icon}</svg>`;
          b.addEventListener("click", () => showView(x.id));
          gear.before(b);
          const s = document.createElement("section");
          s.dataset.pane = x.id; s.className = "pane-v"; s.hidden = true; s.style.cssText = "display:none;flex-direction:column;min-height:0;flex:1";
          s.innerHTML = '<div class="view-head"><b></b></div><div class="view"></div>';
          s.querySelector("b").textContent = x.view.head || x.view.title;
          $("sidebar").appendChild(s);
        }
        if (x.init) x.init(ctx);
      } catch (e) { console.error(x.id, e); }
    }
    for (const [id, label, fn] of extAll("actions")) editor.addAction({ id, label, run: () => fn() });
  }

  // ───────────── ফাইলের পথ ↔ মডেল ─────────────
  const uriFor = (path) => monaco.Uri.from({ scheme: "josna", path: "/" + path });
  function pathOfUri(uri) { return uri && uri.scheme === "josna" ? uri.path.slice(1) : null; }
  function pathOfModel(model) { const t = tabs.find((x) => x.model === model); return t ? t.path : pathOfUri(model.uri); }
  async function modelFor(path) {
    let m = monaco.editor.getModel(uriFor(path));
    if (m) return m;
    try {
      const r = await api("fs/read", { path });
      m = monaco.editor.getModel(uriFor(path)) || monaco.editor.createModel(r.text, langOf(path), uriFor(path));
      return m;
    } catch (e) { return null; }
  }

  // ───────────── ট্যাব ─────────────
  function makeTab(o) {
    const uri = o.path ? uriFor(o.path) : monaco.Uri.from({ scheme: "untitled", path: `/${++untitledN}/${o.name}` });
    let model = monaco.editor.getModel(uri);
    if (model) { if (model.getValue() !== o.text) model.setValue(o.text); }
    else model = monaco.editor.createModel(o.text, o.lang || langOf(o.name), uri);
    const tab = { path: o.path || null, name: o.name, model, lang: model.getLanguageId(), mtime: o.mtime || 0, crlf: !!o.crlf, bom: !!o.bom,
      saved: o.path ? model.getAlternativeVersionId() : -1, view: null, problems: [], readOnly: !!o.readOnly, suggest: o.suggest || o.name };
    tab.sub = model.onDidChangeContent(() => { renderTabs(); scheduleCheck(tab); scheduleAutosave(tab); });
    tabs.push(tab);
    scheduleCheck(tab, 50);
    return tab;
  }
  const isDirty = (t) => !t.readOnly && t.model.getAlternativeVersionId() !== t.saved;
  function activate(tab) {
    if (active && active !== tab && editor.getModel() === active.model) active.view = editor.saveViewState();
    active = tab;
    $("welcome").hidden = !!tab;
    if (!tab) {
      editor.setModel(null);
      renderWelcome();
    } else {
      editor.setModel(tab.model);
      editor.updateOptions({ readOnly: tab.readOnly });
      if (tab.view) editor.restoreViewState(tab.view);
      setTimeout(() => editor.focus(), 0);
      if (tab.path) selectedDir = dirName(tab.path);
    }
    renderTabs();
    renderCrumbs();
    highlightTree();
    $("s-lang").textContent = tab ? LANG_NAME[tab.lang] || tab.lang : "";
    $("s-pos").textContent = tab ? $("s-pos").textContent : "";
    document.title = (tab ? tab.name + " — " : "") + (info.name || "জোছনা") + " — জোছনা এডিটর";
    $("title-text").textContent = (tab ? (isDirty(tab) ? "● " : "") + tab.name + " — " : "") + (info.name || "");
    saveSession();
  }
  function renderTabs() {
    const box = $("tabs");
    box.innerHTML = "";
    for (const t of tabs) {
      const el = document.createElement("div");
      el.className = "tab" + (t === active ? " active" : "") + (isDirty(t) ? " dirty" : "");
      el.setAttribute("role", "tab");
      el.title = t.path || t.name + " (এখনও সংরক্ষণ হয়নি)";
      el.innerHTML = (extOf(t.name) === "jn" ? '<img src="logo.svg" alt="">' : fileIcon(t.name)) +
        `<span class="tname${t.readOnly ? " preview" : ""}">${esc(t.name)}</span>` +
        '<button class="x" type="button" title="বন্ধ করো (Alt+W)"><svg class="ico"><use href="#i-x"/></svg></button>';
      el.addEventListener("mousedown", (e) => { if (e.button === 0 && !e.target.closest(".x")) activate(t); });
      el.addEventListener("auxclick", (e) => { if (e.button === 1) closeTab(t); });
      el.querySelector(".x").addEventListener("click", (e) => { e.stopPropagation(); closeTab(t); });
      el.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        showMenu([
          { label: "বন্ধ করো", key: "Alt+W", action: () => closeTab(t) },
          { label: "অন্যগুলো বন্ধ করো", action: () => closeOthers(t) },
          { label: "সব বন্ধ করো", action: closeAll },
          "-",
          { label: "পথ কপি করো", disabled: !t.path, action: () => copyText(t.path) },
          { label: "এক্সপ্লোরারে দেখাও", disabled: !t.path, action: () => revealInTree(t.path) },
        ], e.clientX, e.clientY);
      });
      box.appendChild(el);
      if (t === active) setTimeout(() => el.scrollIntoView({ block: "nearest", inline: "nearest" }), 0);
    }
    if (active) $("title-text").textContent = (isDirty(active) ? "● " : "") + active.name + " — " + (info.name || "");
  }
  function renderCrumbs() {
    const box = $("crumbs");
    if (!active) { box.innerHTML = ""; return; }
    const parts = active.path ? [info.name, ...active.path.split("/")] : [active.name];
    box.innerHTML = parts.map((p) => `<span>${esc(p)}</span>`).join("");
  }
  async function closeTab(t) {
    if (isDirty(t)) {
      const r = await dialog({ title: `"${t.name}" এ করা বদলগুলো সংরক্ষণ করবেন?`, text: "সংরক্ষণ না করলে বদলগুলো হারিয়ে যাবে।",
        buttons: [{ id: "save", label: "সংরক্ষণ", primary: true }, { id: "drop", label: "সংরক্ষণ করবেন না" }, { id: "cancel", label: "বাতিল" }] });
      if (r.button === "cancel") return false;
      if (r.button === "save" && !(await save(t))) return false;
    }
    const i = tabs.indexOf(t);
    if (i < 0) return true;
    tabs.splice(i, 1);
    t.sub.dispose();
    clearTimeout(t.checkTimer); clearTimeout(t.saveTimer);
    monaco.editor.setModelMarkers(t.model, "josna", []);
    t.model.dispose();
    if (active === t) activate(tabs[Math.min(i, tabs.length - 1)] || null);
    else renderTabs();
    renderProblems();
    saveSession();
    return true;
  }
  async function closeOthers(keep) { for (const t of [...tabs]) if (t !== keep && !(await closeTab(t))) return; activate(keep); }
  async function closeAll() { for (const t of [...tabs]) if (!(await closeTab(t))) return false; return true; }

  async function openFile(path, opts) {
    opts = opts || {};
    let tab = tabs.find((t) => t.path === path);
    if (!tab) {
      let r;
      try { r = await api("fs/read", { path }); } catch (e) { toast(`"${baseName(path)}" খোলা যায়নি: ${e.message}`, true); return null; }
      tab = makeTab({ path, name: baseName(path), text: r.text, mtime: r.mtime, crlf: r.crlf, bom: r.bom });
      addRecent(path);
    }
    activate(tab);
    if (opts.reveal) {
      const s = opts.reveal;
      const range = s.startLineNumber ? s : new monaco.Range(s.lineNumber, s.column, s.lineNumber, s.column);
      editor.setSelection(range);
      editor.revealRangeInCenter(range);
    } else if (opts.line) {
      editor.setPosition({ lineNumber: opts.line, column: (opts.col || 0) + 1 });
      editor.revealLineInCenter(opts.line);
    }
    return tab;
  }

  // ───────────── সংরক্ষণ ─────────────
  async function save(tab, opts) {
    opts = opts || {};
    if (!tab || tab.readOnly) return false;
    if (!tab.path || opts.as) {
      const name = await ask("কোন নামে সংরক্ষণ করবেন?", `ফাইলটি "${info.name}${selectedDir ? "/" + selectedDir : ""}" ফোল্ডারে রাখা হবে। জোছনার ফাইলের শেষে .jn দিন।`, tab.suggest || tab.name);
      if (!name) return false;
      const path = join(selectedDir, /\.[^.]+$/.test(name) ? name : name + ".jn");
      if (tabs.some((t) => t.path === path && t !== tab)) { toast("এই নামের ফাইল আগেই খোলা আছে", true); return false; }
      try {
        const r = await api("fs/write", { path, text: tab.model.getValue(), force: true });
        const view = editor.getModel() === tab.model ? editor.saveViewState() : tab.view;
        const text = tab.model.getValue();
        tab.sub.dispose();
        monaco.editor.setModelMarkers(tab.model, "josna", []);
        tab.model.dispose();
        const m = monaco.editor.getModel(uriFor(path));
        if (m) m.dispose();
        tab.model = monaco.editor.createModel(text, langOf(path), uriFor(path));
        tab.sub = tab.model.onDidChangeContent(() => { renderTabs(); scheduleCheck(tab); scheduleAutosave(tab); });
        Object.assign(tab, { path, name: baseName(path), lang: tab.model.getLanguageId(), mtime: r.mtime, saved: tab.model.getAlternativeVersionId(), view });
        if (active === tab) { editor.setModel(tab.model); if (view) editor.restoreViewState(view); }
        activate(tab);
        scheduleCheck(tab, 10);
        refreshTree();
        addRecent(path);
        toast(`সংরক্ষণ হলো: ${path}`);
        return true;
      } catch (e) { toast(e.message, true); return false; }
    }
    const version = tab.model.getAlternativeVersionId();
    try {
      let r = await api("fs/write", { path: tab.path, text: tab.model.getValue(), mtime: tab.mtime, crlf: tab.crlf, bom: tab.bom });
      if (r.conflict) {
        const ok = await confirmBox("ফাইলটি অন্য কোথাও বদলানো হয়েছে", `"${tab.name}" এডিটরের বাইরে বদলেছে। এডিটরের লেখাটা দিয়ে সেটা বদলে দেবেন?`, "হ্যাঁ, বদলে দাও");
        if (!ok) return false;
        r = await api("fs/write", { path: tab.path, text: tab.model.getValue(), force: true, crlf: tab.crlf, bom: tab.bom });
      }
      tab.mtime = r.mtime;
      tab.saved = version;
      renderTabs();
      return true;
    } catch (e) {
      toast(`সংরক্ষণ করা যায়নি: ${e.message}`, true);
      return false;
    }
  }
  async function saveAll() { for (const t of tabs) if (isDirty(t) && t.path) await save(t); }
  function scheduleAutosave(tab) {
    clearTimeout(tab.saveTimer);
    if (!prefs.autosave || !tab.path || tab.readOnly) return;
    tab.saveTimer = setTimeout(() => { if (isDirty(tab)) save(tab); }, 1200);
  }

  // ───────────── ভুল খোঁজা (লাল/হলুদ দাগ) ─────────────
  function scheduleCheck(tab, delay) {
    clearTimeout(tab.checkTimer);
    if (tab.lang !== "josna") return;
    tab.checkTimer = setTimeout(() => runCheck(tab), delay ?? 450);
  }
  async function runCheck(tab) {
    if (tab.model.isDisposed()) return;
    const ver = tab.model.getVersionId();
    let r;
    try { r = await api("lang", { op: "check", source: tab.model.getValue(), path: tab.path || "<জোছনা>" }); } catch (e) { return; }
    if (tab.model.isDisposed() || tab.model.getVersionId() !== ver) return;
    tab.problems = r.problems || [];
    const model = tab.model;
    // সার্ভারের কলাম ০ থেকে গোনা আর শেষটা বাদ; Monaco তে কলাম ১ থেকে
    const markers = tab.problems.map((p) => {
      const line = Math.max(1, Math.min(p.line || 1, model.getLineCount()));
      const endLine = Math.max(line, Math.min(p.end_line || line, model.getLineCount()));
      const len = model.getLineLength(line);
      let col = Math.min(p.col || 0, len);
      let endCol = endLine === line ? Math.max(p.end_col || 0, col + 1) : (p.end_col || 0);
      if (endLine === line && col >= len) { col = Math.max(0, len - 1); endCol = Math.max(len, 1); }
      return { severity: p.severity === "error" ? monaco.MarkerSeverity.Error : monaco.MarkerSeverity.Warning, message: p.message,
        startLineNumber: line, startColumn: col + 1, endLineNumber: endLine, endColumn: endCol + 1,
        code: p.code || undefined, source: "জোছনা" };
    });
    monaco.editor.setModelMarkers(model, "josna", markers);
    renderProblems();
    highlightTree();
  }
  function renderProblems() {
    const list = $("problems-list");
    list.innerHTML = "";
    let errs = 0, warns = 0;
    for (const t of tabs) {
      if (!t.problems.length) continue;
      const li = document.createElement("li");
      li.className = "file";
      li.innerHTML = `${esc(t.name)} <small>${esc(t.path || "")} · ${BN(t.problems.length)}টি</small>`;
      list.appendChild(li);
      for (const p of t.problems) {
        if (p.severity === "error") errs++; else warns++;
        const row = document.createElement("li");
        row.className = "p";
        row.innerHTML = `<span class="sev ${p.severity === "error" ? "error" : "warning"}">${p.severity === "error" ? "×" : "!"}</span>` +
          `<span>${esc(p.message)}</span><span class="where">লাইন ${BN(p.line)}, কলাম ${BN((p.col || 0) + 1)}</span>`;
        row.addEventListener("click", () => { activate(t); editor.setPosition({ lineNumber: p.line, column: (p.col || 0) + 1 }); editor.revealLineInCenter(p.line); editor.focus(); });
        list.appendChild(row);
      }
    }
    if (!errs && !warns) list.innerHTML = '<li class="empty-note">কোনো সমস্যা পাওয়া যায়নি। চমৎকার! ✨</li>';
    $("s-err").textContent = BN(errs);
    $("s-warn").textContent = BN(warns);
    const c = $("p-count");
    c.hidden = !(errs + warns);
    c.textContent = BN(errs + warns);
  }

  // ───────────── এক্সপ্লোরার (ফাইলের গাছ) ─────────────
  async function loadDir(path) {
    try {
      const r = await api("fs/list", { path });
      dirCache.set(path, r.items);
    } catch (e) {
      dirCache.set(path, []);
      if (path) expanded.delete(path);
    }
    return dirCache.get(path);
  }
  async function refreshTree() {
    const dirs = ["", ...expanded];
    await Promise.all(dirs.map(loadDir));
    renderTree();
  }
  function renderTree() {
    const ul = $("tree");
    ul.innerHTML = "";
    const add = (dir, depth) => {
      for (const it of dirCache.get(dir) || []) {
        const path = join(dir, it.name);
        const li = document.createElement("li");
        li.setAttribute("role", "treeitem");
        const row = document.createElement("div");
        row.className = "row";
        row.dataset.path = path;
        row.dataset.dir = it.dir ? "1" : "";
        row.style.paddingLeft = 8 + depth * 14 + "px";
        const open = it.dir && expanded.has(path);
        row.innerHTML = `<span class="tw">${it.dir ? `<svg class="ico" style="transform:rotate(${open ? 90 : 0}deg)"><use href="#i-chev"/></svg>` : ""}</span>` +
          (it.dir ? '<span class="ficon" style="color:#dcb67a"><svg class="ico"><use href="#i-folder"/></svg></span>' : fileIcon(it.name)) +
          `<span class="name">${esc(it.name)}</span>`;
        row.addEventListener("click", () => onTreeClick(path, it.dir));
        row.addEventListener("contextmenu", (e) => { e.preventDefault(); treeMenu(path, it.dir, e.clientX, e.clientY); });
        li.appendChild(row);
        ul.appendChild(li);
        if (open) add(path, depth + 1);
      }
    };
    add("", 0);
    if (!(dirCache.get("") || []).length) {
      ul.innerHTML = '<li class="empty-note">ফোল্ডারটি খালি।<br><button class="btn" type="button" id="tree-new">নতুন ফাইল বানান</button></li>';
      $("tree-new").addEventListener("click", () => newFile(""));
    }
    highlightTree();
  }
  function highlightTree() {
    const errFiles = new Set(tabs.filter((t) => t.problems.some((p) => p.severity === "error")).map((t) => t.path));
    document.querySelectorAll("#tree .row").forEach((r) => {
      r.classList.toggle("active", !!active && r.dataset.path === active.path);
      const name = r.querySelector(".name");
      name.style.color = errFiles.has(r.dataset.path) ? "var(--err)" : "";
    });
  }
  async function onTreeClick(path, isDir) {
    if (isDir) {
      selectedDir = path;
      if (expanded.has(path)) expanded.delete(path);
      else { expanded.add(path); if (!dirCache.has(path)) await loadDir(path); }
      renderTree();
      saveSession();
    } else {
      selectedDir = dirName(path);
      openFile(path);
    }
  }
  async function revealInTree(path) {
    let d = dirName(path);
    const chain = [];
    while (d) { chain.unshift(d); d = dirName(d); }
    for (const c of chain) { expanded.add(c); if (!dirCache.has(c)) await loadDir(c); }
    showView("explorer");
    renderTree();
    document.querySelector(`#tree .row[data-path="${CSS.escape(path)}"]`)?.scrollIntoView({ block: "center" });
  }
  function treeMenu(path, isDir, x, y) {
    const dir = isDir ? path : dirName(path);
    showMenu([
      { label: "নতুন ফাইল…", action: () => newFile(dir) },
      { label: "নতুন ফোল্ডার…", action: () => newFolder(dir) },
      "-",
      !isDir && extOf(path) === "jn" ? { label: "চালাও", key: "F5", action: async () => { const t = await openFile(path); if (t) runCurrent(); } } : null,
      { label: "নাম বদলাও…", key: "F2", action: () => renameEntry(path, isDir) },
      { label: "মুছে ফেলো…", key: "Delete", action: () => deleteEntry(path, isDir) },
      "-",
      { label: "পথ কপি করো", action: () => copyText(info.root + info.sep + path.split("/").join(info.sep)) },
    ], x, y);
  }
  async function newFile(dir) {
    dir = dir ?? selectedDir;
    const name = await ask("নতুন ফাইল", `"${info.name}${dir ? "/" + dir : ""}" ফোল্ডারে। জোছনার ফাইলের শেষে .jn থাকে।`, "নতুন.jn");
    if (!name) return;
    const path = join(dir, /\.[^.]+$/.test(name) ? name : name + ".jn");
    try {
      await api("fs/create", { path, text: "" });
      if (dir) expanded.add(dir);
      await refreshTree();
      await openFile(path);
    } catch (e) { toast(e.message, true); }
  }
  async function newFolder(dir) {
    dir = dir ?? selectedDir;
    const name = await ask("নতুন ফোল্ডার", `"${info.name}${dir ? "/" + dir : ""}" এর ভিতরে।`, "নতুন_ফোল্ডার");
    if (!name) return;
    const path = join(dir, name);
    try {
      await api("fs/create", { path, dir: true });
      if (dir) expanded.add(dir);
      expanded.add(path);
      selectedDir = path;
      await refreshTree();
    } catch (e) { toast(e.message, true); }
  }
  async function renameEntry(path, isDir) {
    const name = await ask("নাম বদলাও", isDir ? "ফোল্ডারের নতুন নাম" : "ফাইলের নতুন নাম", baseName(path));
    if (!name || name === baseName(path)) return;
    const to = join(dirName(path), name);
    const affected = tabs.filter((t) => t.path && (t.path === path || t.path.startsWith(path + "/")));
    if (affected.some(isDirty)) await Promise.all(affected.filter(isDirty).map((t) => save(t)));
    try {
      await api("fs/rename", { path, to });
    } catch (e) { toast(e.message, true); return; }
    for (const t of affected) {
      const np = to + t.path.slice(path.length);
      const wasActive = t === active;
      const view = wasActive ? editor.saveViewState() : t.view;
      const text = t.model.getValue();
      t.sub.dispose(); monaco.editor.setModelMarkers(t.model, "josna", []); t.model.dispose();
      t.model = monaco.editor.createModel(text, langOf(np), uriFor(np));
      t.sub = t.model.onDidChangeContent(() => { renderTabs(); scheduleCheck(t); scheduleAutosave(t); });
      Object.assign(t, { path: np, name: baseName(np), lang: t.model.getLanguageId(), saved: t.model.getAlternativeVersionId(), view });
      if (wasActive) { editor.setModel(t.model); if (view) editor.restoreViewState(view); }
      scheduleCheck(t, 10);
    }
    if (isDir) {
      for (const e of [...expanded]) if (e === path || e.startsWith(path + "/")) { expanded.delete(e); expanded.add(to + e.slice(path.length)); }
      dirCache.clear();
    }
    await refreshTree();
    activate(active);
  }
  async function deleteEntry(path, isDir) {
    const ok = await confirmBox(`"${baseName(path)}" মুছে ফেলবেন?`,
      (isDir ? "ফোল্ডারের ভিতরের সবকিছুসহ " : "") + "এটা Recycle Bin এ যাবে, দরকার হলে সেখান থেকে ফেরত আনা যাবে।", "মুছে ফেলো");
    if (!ok) return;
    try {
      const r = await api("fs/delete", { path });
      for (const t of tabs.filter((t) => t.path && (t.path === path || t.path.startsWith(path + "/")))) {
        t.saved = t.model.getAlternativeVersionId();
        await closeTab(t);
      }
      expanded.delete(path);
      dirCache.delete(path);
      await refreshTree();
      toast(r.recycled ? "Recycle Bin এ পাঠানো হলো" : "মুছে ফেলা হলো");
    } catch (e) { toast(e.message, true); }
  }
  function copyText(text) {
    navigator.clipboard.writeText(text).then(() => toast("কপি হয়েছে"), () => toast("কপি করা যায়নি", true));
  }

  // ───────────── ওয়ার্কস্পেস (খোলা ফোল্ডার) ─────────────
  async function startWorkspace(first) {
    $("ws-name").querySelector("span").textContent = info.name;
    $("s-ws").querySelector("span").textContent = info.name;
    $("s-ver").textContent = "জোছনা " + BN(info.version);
    session = load(sessionKey(), { tabs: [], active: "", expanded: [] });
    expanded.clear();
    (session.expanded || []).forEach((e) => expanded.add(e));
    dirCache.clear();
    await refreshTree();
    const restore = first ? session.tabs || [] : [];
    for (const p of restore) {
      try {
        const r = await api("fs/read", { path: p });
        makeTab({ path: p, name: baseName(p), text: r.text, mtime: r.mtime, crlf: r.crlf, bom: r.bom });
      } catch (e) { /* ফাইলটি আর নেই */ }
    }
    const want = tabs.find((t) => t.path === session.active) || tabs[tabs.length - 1] || null;
    if (!want && first) {
      const welcome = (dirCache.get("") || []).find((x) => x.name === "স্বাগতম.jn");
      if (welcome && !load("josna-ide-welcomed", false)) { store("josna-ide-welcomed", true); await openFile("স্বাগতম.jn"); renderProblems(); return; }
    }
    activate(want);
    renderProblems();
  }
  function saveSession() {
    if (!info.root) return;
    store(sessionKey(), { tabs: tabs.filter((t) => t.path).map((t) => t.path), active: active && active.path || "", expanded: [...expanded] });
  }
  async function pickFolder() {
    if (tabs.some(isDirty)) {
      const ok = await confirmBox("সংরক্ষণ না করা বদল আছে", "অন্য ফোল্ডার খোলার আগে সব সংরক্ষণ করা হবে।", "সংরক্ষণ করে এগোও");
      if (!ok) return;
      await saveAll();
    }
    let path = "";
    toast("ফোল্ডার বাছাইয়ের জানালা খোলা হচ্ছে…");
    try { path = (await api("fs/pick")).path; } catch (e) {
      path = await ask("কোন ফোল্ডার খুলবেন?", "ফোল্ডারের পুরো পথ লিখুন, যেমন C:\\Users\\নাম\\Documents\\জোছনা", info.root);
      if (!path) return;
      try { await api("workspace", { path }); } catch (e2) { toast(e2.message, true); return; }
    }
    if (!path) return;
    await switchWorkspace();
  }
  async function switchWorkspace() {
    for (const t of [...tabs]) { t.saved = t.model.getAlternativeVersionId(); await closeTab(t); }
    info = await api("info");
    const rec = load("josna-ide-folders", []).filter((f) => f !== info.root);
    rec.unshift(info.root);
    store("josna-ide-folders", rec.slice(0, 8));
    await startWorkspace(true);
    toast(`খোলা হলো: ${info.root}`);
  }
  async function openRecentFolder(path) {
    try { await api("workspace", { path }); await switchWorkspace(); } catch (e) { toast(e.message, true); }
  }
  function addRecent(path) {
    const key = recentKey + ":" + info.root;
    const r = load(key, []).filter((p) => p !== path);
    r.unshift(path);
    store(key, r.slice(0, 8));
  }

  // ───────────── স্বাগতম পাতা ─────────────
  function showHome() {
    if (active) active.view = editor.saveViewState();
    active = null; $("welcome").hidden = false; renderWelcome(); renderTabs();
  }
  function renderWelcome() {
    const recentFiles = load(recentKey + ":" + info.root, []).slice(0, 6);
    const folders = load("josna-ide-folders", []).filter((f) => f !== info.root).slice(0, 4);
    $("welcome").innerHTML = `<div class="wl">
      <h1><img src="logo.svg" alt="">জোছনা এডিটর</h1>
      <p class="sub">বাংলায় কোড লিখুন, চালান, শিখুন — VS Code এর মতো, নিজের কম্পিউটারে।</p>
      <div class="wl-grid"><div>
        <h2>শুরু করুন</h2>
        <button class="wl-link" data-a="new"><svg class="ico"><use href="#i-newfile"/></svg>নতুন ফাইল…<small>Ctrl+Alt+N</small></button>
        <button class="wl-link" data-a="folder"><svg class="ico"><use href="#i-folder"/></svg>অন্য ফোল্ডার খুলুন…</button>
        <button class="wl-link" data-a="quick"><svg class="ico"><use href="#i-search"/></svg>ফাইল খুঁজে খুলুন…<small>Ctrl+P</small></button>
        <button class="wl-link" data-a="lessons"><svg class="ico"><use href="#i-learn"/></svg>পাঠশালা: ১৫টি পাঠ</button>
        ${extAll("welcome").map((w, i) => `<button class="wl-link" data-ext="${i}">${w.icon ? `<svg class="ico" viewBox="0 0 24 24">${w.icon}</svg>` : ""}${esc(w.label)}${w.sub ? `<small>${esc(w.sub)}</small>` : ""}</button>`).join("")}
        <h2 style="margin-top:22px">সাম্প্রতিক ফাইল</h2>
        ${recentFiles.length ? recentFiles.map((p) => `<button class="wl-link" data-file="${esc(p)}">${esc(baseName(p))}<small>${esc(dirName(p))}</small></button>`).join("") : '<p class="sub" style="font-size:13px;margin:0">এখনও কোনো ফাইল খোলা হয়নি।</p>'}
        ${folders.length ? `<h2 style="margin-top:22px">আগের ফোল্ডার</h2>` + folders.map((f) => `<button class="wl-link" data-folder="${esc(f)}">${esc(f.split(/[\\/]/).pop())}<small>${esc(f)}</small></button>`).join("") : ""}
      </div><div>
        <h2>কিছু কাজের শর্টকাট</h2>
        <div class="keys">
          <kbd>F5</kbd><span>ফাইলটি চালাও</span>
          <kbd>F6</kbd><span>ধাপে ধাপে চালাও (ডিবাগ)</span>
          <kbd>F9</kbd><span>ব্রেকপয়েন্ট দাও/সরাও</span>
          <kbd>F10 / F11</kbd><span>ডিবাগে পরের লাইন / কাজের ভিতরে</span>
          <kbd>Ctrl+Shift+V</kbd><span>কোড চলার ছবি</span>
          <kbd>Ctrl+S</kbd><span>সংরক্ষণ (অটো সেভও চালু আছে)</span>
          <kbd>Ctrl+Space</kbd><span>সাজেশন দেখাও</span>
          <kbd>F1</kbd><span>সব কমান্ড</span>
          <kbd>Ctrl+P</kbd><span>ফাইল খোঁজো</span>
          <kbd>F12</kbd><span>সংজ্ঞায় যাও</span>
          <kbd>F2</kbd><span>নাম বদলাও (সব জায়গায়)</span>
          <kbd>Shift+Alt+F</kbd><span>কোড সাজাও</span>
          <kbd>Ctrl+/</kbd><span>মন্তব্য করো/সরাও</span>
          <kbd>Ctrl+J</kbd><span>টার্মিনাল দেখাও/লুকাও</span>
        </div>
        <div class="card"><img src="book-cover.jpg" alt="বইয়ের মলাট"><div>
          <b>এআই এর যুগে জোছনা প্রোগ্রামিং</b>
          <p>বইটি পাশে খুলে পড়ুন, আর বাঁ পাশে কোড লিখে চালিয়ে দেখুন। (ইন্টারনেট লাগে)</p>
          <button class="btn" data-a="book"><svg class="ico"><use href="#i-book"/></svg>বইটি খুলুন</button>
        </div></div>
      </div></div></div>`;
    const W = $("welcome");
    W.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => {
      ({ new: () => newFile(), folder: pickFolder, quick: quickOpen, lessons: () => showView("lessons"), book: () => openBook() })[b.dataset.a]();
    }));
    const ext = extAll("welcome");
    W.querySelectorAll("[data-ext]").forEach((b) => b.addEventListener("click", () => ext[+b.dataset.ext].action()));
    extAll("onWelcome", W);
    W.querySelectorAll("[data-file]").forEach((b) => b.addEventListener("click", () => openFile(b.dataset.file)));
    W.querySelectorAll("[data-folder]").forEach((b) => b.addEventListener("click", () => openRecentFolder(b.dataset.folder)));
  }

  // ───────────── দ্রুত ফাইল খোঁজা (Ctrl+P) ─────────────
  async function quickOpen() {
    const box = $("quick"), input = $("quick-in"), list = $("quick-list");
    box.hidden = false;
    input.value = "";
    input.focus();
    let files = [];
    let sel = 0, shown = [];
    list.innerHTML = '<li><small>ফাইলের তালিকা আসছে…</small></li>';
    try { files = (await api("fs/walk")).files; } catch (e) { list.innerHTML = `<li><small>${esc(e.message)}</small></li>`; return; }
    const score = (name, q) => {
      if (!q) return 1;
      const s = name.toLowerCase(), qq = q.toLowerCase();
      let i = 0, pts = 0, last = -2;
      for (const c of qq) { const j = s.indexOf(c, i); if (j < 0) return 0; pts += j === last + 1 ? 3 : 1; last = j; i = j + 1; }
      return pts + (baseName(s).includes(qq) ? 10 : 0);
    };
    const render = () => {
      const q = input.value.trim();
      shown = files.map((f) => [f, score(f, q)]).filter((x) => x[1] > 0).sort((a, b) => b[1] - a[1] || a[0].length - b[0].length).slice(0, 60).map((x) => x[0]);
      sel = 0;
      list.innerHTML = shown.length ? shown.map((f, i) => `<li role="option" data-i="${i}" aria-selected="${i === 0}">${fileIcon(f)}<span>${esc(baseName(f))}</span><small>${esc(dirName(f))}</small></li>`).join("") : "<li><small>কিছু পাওয়া যায়নি</small></li>";
    };
    const close = () => { box.hidden = true; input.oninput = input.onkeydown = null; editor && editor.focus(); };
    const pick = (i) => { const f = shown[i]; close(); if (f) openFile(f); };
    input.oninput = render;
    input.onkeydown = (e) => {
      if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "Enter") { e.preventDefault(); pick(sel); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        sel = Math.max(0, Math.min(shown.length - 1, sel + (e.key === "ArrowDown" ? 1 : -1)));
        list.querySelectorAll("li").forEach((li, i) => li.setAttribute("aria-selected", String(i === sel)));
        list.children[sel]?.scrollIntoView({ block: "nearest" });
      }
    };
    list.onclick = (e) => { const li = e.target.closest("li[data-i]"); if (li) pick(+li.dataset.i); };
    input.onblur = () => setTimeout(() => { if (!box.contains(document.activeElement)) close(); }, 150);
    render();
  }

  // ───────────── টার্মিনাল আর প্রোগ্রাম চালানো ─────────────
  let run = null;
  const term = $("term");
  function termAppend(text, cls) {
    const pane = $("pane-term");
    const atBottom = pane.scrollTop + pane.clientHeight >= pane.scrollHeight - 8;
    const span = document.createElement("span");
    if (cls) span.className = cls;
    if (cls === "err") linkify(span, text); else span.textContent = text;
    term.appendChild(span);
    if (term.childNodes.length > 4000) term.removeChild(term.firstChild);
    if (atBottom) pane.scrollTop = pane.scrollHeight;
  }
  // ভুলের বার্তায় 'ফাইল "x.jn", লাইন ৫' থাকলে সেটায় ক্লিক করে সেই লাইনে যাওয়া
  function linkify(span, text) {
    const re = /ফাইল "([^"]+)", লাইন ([০-৯0-9]+)/g;
    let last = 0, m;
    while ((m = re.exec(text))) {
      span.appendChild(document.createTextNode(text.slice(last, m.index)));
      const a = document.createElement("a");
      a.className = "loc";
      a.textContent = m[0];
      const file = m[1], line = +EN(m[2]);
      a.addEventListener("click", () => {
        const base = run && run.dir != null ? run.dir : lastRunDir;
        const rel = /^[A-Za-z]:[\\/]|^\//.test(file) ? null : join(base, file.replace(/\\/g, "/"));
        if (rel) openFile(rel, { line });
        else toast("এই ফাইলটি খোলা ফোল্ডারের বাইরে (জোছনার নিজের ফাইল)");
      });
      span.appendChild(a);
      last = re.lastIndex;
    }
    span.appendChild(document.createTextNode(text.slice(last)));
  }
  function showRich(p) {
    const box = document.createElement("div");
    box.className = "rich";
    if (p.kind === "table") {
      const table = document.createElement("table");
      if (p.title) { const cap = document.createElement("caption"); cap.textContent = p.title; table.appendChild(cap); }
      const thead = document.createElement("thead"), hr = document.createElement("tr");
      (p.columns || []).forEach((c) => { const th = document.createElement("th"); th.textContent = c; hr.appendChild(th); });
      thead.appendChild(hr); table.appendChild(thead);
      const tbody = document.createElement("tbody");
      (p.rows || []).forEach((r) => { const tr = document.createElement("tr"); r.forEach((v) => { const td = document.createElement("td"); td.textContent = v; tr.appendChild(td); }); tbody.appendChild(tr); });
      table.appendChild(tbody);
      box.appendChild(table);
    } else if (p.kind === "svg") {
      const img = document.createElement("img");
      img.alt = p.title || "চার্ট";
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(p.svg);
      box.appendChild(img);
    } else return;
    term.appendChild(box);
    const pane = $("pane-term");
    pane.scrollTop = pane.scrollHeight;
  }
  // প্রোগ্রামের আউটপুটে টেবিল/চার্টের বিশেষ চিহ্ন (\x1eJOSNA:{...}\x1f) থাকতে পারে, টুকরো হয়েও আসতে পারে
  function writeOut(r, text) {
    let buf = r.pending + text;
    r.pending = "";
    for (;;) {
      const i = buf.indexOf("\x1eJOSNA:");
      if (i < 0) {
        const partial = buf.lastIndexOf("\x1e");
        if (partial >= 0 && partial > buf.length - 8) { r.pending = buf.slice(partial); buf = buf.slice(0, partial); }
        if (buf) termAppend(buf);
        return;
      }
      if (i > 0) termAppend(buf.slice(0, i));
      const j = buf.indexOf("\x1f", i);
      if (j < 0) { r.pending = buf.slice(i); return; }
      try { showRich(JSON.parse(buf.slice(i + 7, j))); } catch (e) { /* ভাঙা চিহ্ন বাদ */ }
      buf = buf.slice(j + 1).replace(/^\n/, "");
    }
  }
  let lastRunDir = "";
  function setRunning(on, label) {
    $("t-run").hidden = on;
    $("t-stop").hidden = !on;
    $("t-debug").hidden = on;
    $("p-stop").disabled = !on;
    const input = $("stdin");
    input.disabled = !on;
    $("statusbar").classList.toggle("running", on);
    $("s-run").textContent = on ? `▶ ${label || "চলছে"}…` : "";
    if (on) setTimeout(() => input.focus(), 50);
  }
  async function startRun(body, label, dir, opts) {
    opts = opts || {};
    if (run) await stopRun(true);
    showPanel("term");
    termAppend(`\n${opts.debug ? "🐞" : "▶"} ${label}\n`, "sys");
    let r;
    try { r = await api(opts.route || "run/start", body); } catch (e) { termAppend(e.message + "\n", "err"); return; }
    run = { id: r.id, since: 0, pending: "", dir: dir || "", label, debug: !!opts.debug, errText: "",
      code: active ? active.model.getValue() : "" };
    lastRunDir = run.dir;
    setRunning(true, label);
    const me = run;
    Tools.onRunStart(me);
    extAll("onRunStart", me);
    while (run === me) {
      let d;
      try { d = await api("run/poll", { id: me.id, since: me.since, wait: 20 }); } catch (e) { termAppend("\n" + e.message + "\n", "err"); break; }
      me.since = d.next;
      for (const c of d.chunks) {
        if (c.stream === "exit") {
          if (me.pending) { termAppend(me.pending); me.pending = ""; }
          const secs = BN(String(c.seconds));
          if (me.stopped) termAppend(`\n■ থামানো হলো\n`, "sys");
          else if (c.code === 0) termAppend(`\n✓ শেষ হলো (${secs} সেকেন্ড)\n`, "sys ok");
          else { termAppend(`\n✗ ভুলের কারণে থেমে গেছে (কোড ${BN(c.code)}, ${secs} সেকেন্ড)\n`, "err"); me.failed = true; }
        } else if (c.stream === "dbg") Tools.onDebug(c.event, me);
        else if (c.stream === "err") { me.errText += c.text; termAppend(c.text.replace(/\r\n/g, "\n"), "err"); }
        else writeOut(me, c.text.replace(/\r\n/g, "\n"));
      }
      if (d.done) break;
    }
    if (run === me) { run = null; setRunning(false); }
    Tools.onRunEnd(me);
    extAll("onRunEnd", me);
  }
  async function runCurrent() {
    const tab = active;
    if (!tab) { toast("আগে একটা .jn ফাইল খুলুন"); return; }
    if (!["jn", "py"].includes(extOf(tab.name)) && tab.path) { toast("শুধু জোছনা (.jn) বা পাইথন (.py) ফাইল চালানো যায়", true); return; }
    if (!tab.path || isDirty(tab)) { if (!(await save(tab))) return; }
    startRun({ kind: "file", path: tab.path }, `${tab.name} চালানো হচ্ছে`, dirName(tab.path));
  }
  async function runCommand(cmd, label) {
    await saveAll();
    startRun({ kind: "command", command: cmd }, `josna ${cmd.join(" ")} — ${label}`, "");
  }
  async function stopRun(quiet) {
    if (!run) return;
    const r = run;
    r.stopped = true;
    try { await api("run/stop", { id: r.id }); } catch (e) { /* আগেই থেমেছে */ }
    if (quiet) { run = null; setRunning(false); }
  }
  async function sendInput() {
    const input = $("stdin");
    if (!run || input.disabled) return;
    const text = input.value;
    input.value = "";
    termAppend(text + "\n", "in");
    try { await api("run/input", { id: run.id, text: text + "\n" }); } catch (e) { toast(e.message, true); }
  }
  async function showPython() {
    const tab = active;
    if (!tab || tab.lang !== "josna") { toast("আগে একটা জোছনা ফাইল খুলুন"); return; }
    try {
      const r = await api("translate", { source: tab.model.getValue() });
      const name = tab.name.replace(/\.jn$/, "") + " (পাইথন).py";
      const old = tabs.find((t) => t.readOnly && t.name === name);
      if (old) { old.model.setValue(r.text); activate(old); return; }
      activate(makeTab({ name, text: r.text, lang: "python", readOnly: true }));
    } catch (e) { toast(e.message, true); }
  }

  // ───────────── পাঠশালা ─────────────
  let lessonsLoaded = false;
  async function loadLessons() {
    if (lessonsLoaded) return;
    const box = $("lessons");
    try {
      const r = await api("lessons");
      lessonsLoaded = true;
      box.innerHTML = '<p class="empty-note" style="padding-bottom:4px">পাঠ খুললে সেটা আপনার ফোল্ডারের <b>পাঠশালা</b> ভাগে কপি হয়। ইচ্ছামতো বদলে F5 চেপে চালান।</p>';
      r.items.forEach((it, i) => {
        const b = document.createElement("button");
        b.className = "lesson";
        b.type = "button";
        const title = it.title.replace(/^পাঠ\s*[০-৯0-9]+\s*[:：]\s*/, "");
        b.innerHTML = `<b>পাঠ ${BN(i + 1)}</b><span>${esc(title)}</span>`;
        b.addEventListener("click", () => openLesson(it, i + 1));
        box.appendChild(b);
      });
    } catch (e) { box.innerHTML = `<p class="empty-note">${esc(e.message)}</p>`; }
  }
  async function openLesson(it, no) {
    const path = `পাঠশালা/পাঠ_${BN(String(no).padStart(2, "0"))}.jn`;
    try { await api("fs/read", { path }); } catch (e) {
      try { await api("fs/create", { path, text: it.text }); } catch (e2) { toast(e2.message, true); return; }
    }
    expanded.add("পাঠশালা");
    await refreshTree();
    await openFile(path);
  }

  // ───────────── সেটিংস ─────────────
  function renderSettings() {
    const s = $("settings");
    s.innerHTML = `<div style="padding:6px 20px 20px;display:grid;gap:14px">
      <label>থিম<br><select id="st-theme" style="margin-top:4px;width:100%;height:26px"><option value="dark">গাঢ়</option><option value="light">হালকা</option></select></label>
      <label>লেখার মাপ: <b id="st-fs-v">${BN(prefs.fontSize)}</b><br><input id="st-fs" type="range" min="11" max="28" value="${prefs.fontSize}" style="width:100%"></label>
      <label><input id="st-auto" type="checkbox" ${prefs.autosave ? "checked" : ""}> অটো সেভ (লেখা থামালে নিজে সংরক্ষণ)</label>
      <label><input id="st-wrap" type="checkbox" ${prefs.wordWrap ? "checked" : ""}> লম্বা লাইন ভেঙে দেখাও</label>
      <label><input id="st-mini" type="checkbox" ${prefs.minimap ? "checked" : ""}> পাশে ছোট মানচিত্র (minimap)</label>
      <div><b>খোলা ফোল্ডার</b><br><span style="color:var(--muted);word-break:break-all">${esc(info.root)}</span><br><button class="btn" id="st-folder" type="button" style="margin-top:8px">অন্য ফোল্ডার খুলুন…</button></div>
      <div id="st-extra"></div>
      <div style="color:var(--muted);line-height:1.6">জোছনা ${BN(info.version)} · পাইথন ${BN(info.python)}<br>এডিটর: Monaco (VS Code এর এডিটর)<br>ওয়েবসাইট: josna.pages.dev</div>
    </div>`;
    $("st-theme").value = prefs.theme;
    $("st-theme").addEventListener("change", (e) => setTheme(e.target.value));
    $("st-fs").addEventListener("input", (e) => setFontSize(+e.target.value));
    $("st-auto").addEventListener("change", (e) => { prefs.autosave = e.target.checked; savePrefs(); renderAuto(); });
    $("st-wrap").addEventListener("change", (e) => { prefs.wordWrap = e.target.checked; savePrefs(); editor.updateOptions({ wordWrap: prefs.wordWrap ? "on" : "off" }); });
    $("st-mini").addEventListener("change", (e) => { prefs.minimap = e.target.checked; savePrefs(); editor.updateOptions({ minimap: { enabled: prefs.minimap } }); });
    $("st-folder").addEventListener("click", pickFolder);
    Tools.renderSettingsExtra($("st-extra"));
  }
  function setTheme(t) {
    prefs.theme = t;
    savePrefs();
    document.body.dataset.theme = t;
    monaco.editor.setTheme(t === "light" ? "josna-light" : "josna-dark");
  }
  const toggleTheme = () => setTheme(prefs.theme === "light" ? "dark" : "light");
  function setFontSize(n) {
    prefs.fontSize = Math.max(11, Math.min(28, n));
    savePrefs();
    editor.updateOptions({ fontSize: prefs.fontSize, lineHeight: Math.round(prefs.fontSize * 1.65) });
    const v = $("st-fs-v"); if (v) v.textContent = BN(prefs.fontSize);
  }
  function renderAuto() { $("s-auto").textContent = prefs.autosave ? "অটো সেভ: চালু" : "অটো সেভ: বন্ধ"; }

  // ───────────── পাশের তালিকা, প্যানেল, সীমানা টানা ─────────────
  let currentView = "explorer";
  function showView(v, keep) {
    if (v === "search") { quickOpen(); return; }
    if (v === "book") { toggleBook(); return; }
    if (!keep && currentView === v && prefs.sideOpen) { toggleSidebar(); return; }
    currentView = v;
    if (!prefs.sideOpen) toggleSidebar(true);
    document.querySelectorAll("#activity button[data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === v)));
    document.querySelectorAll("#sidebar .pane-v").forEach((p) => { p.hidden = p.dataset.pane !== v; p.style.display = p.hidden ? "none" : "flex"; });
    if (v === "lessons") loadLessons();
    if (v === "practice") Tools.renderPractice();
    if (v === "settings") renderSettings();
    const x = Ext.find((e) => e.id === v && e.view);
    if (x) x.view.render(document.querySelector(`#sidebar [data-pane="${v}"] .view`));
  }
  function toggleSidebar(force) {
    prefs.sideOpen = force !== undefined ? force : !prefs.sideOpen;
    savePrefs();
    $("sidebar").hidden = !prefs.sideOpen;
    $("sash-side").hidden = !prefs.sideOpen;
    document.querySelectorAll("#activity button[data-view]").forEach((b) => b.setAttribute("aria-pressed", String(prefs.sideOpen && b.dataset.view === currentView)));
  }
  function showPanel(which) {
    if (!prefs.panelOpen) togglePanel(true);
    document.querySelectorAll(".ptab").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.ptab === which)));
    document.querySelectorAll("#panel .pbody").forEach((p) => { p.hidden = p.id !== "pane-" + which; });
    $("term-input").hidden = which !== "term" && which !== "vars";  // ডিবাগে থেমে থাকার সময়ও ইনপুট দেওয়া যায়
    $("ai-input").hidden = which !== "ai";
  }
  function togglePanel(force) {
    prefs.panelOpen = force !== undefined ? force : !prefs.panelOpen;
    savePrefs();
    $("panel").hidden = !prefs.panelOpen;
    $("sash-panel").hidden = !prefs.panelOpen;
  }
  function sash(el, onMove) {
    el.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      el.classList.add("drag");
      const cover = document.createElement("div");
      cover.id = "drag-cover";
      cover.style.cursor = getComputedStyle(el).cursor;
      document.body.appendChild(cover);
      const move = (ev) => onMove(ev);
      const up = () => { el.classList.remove("drag"); cover.remove(); removeEventListener("pointermove", move); removeEventListener("pointerup", up); savePrefs(); };
      addEventListener("pointermove", move);
      addEventListener("pointerup", up);
    });
  }

  // ───────────── বই: এআই এর যুগে জোছনা প্রোগ্রামিং ─────────────
  const Book = { B: null, loading: false, slots: [], raw: new Map(), waiting: new Map(), key: null, current: 1, zoom: prefs.bookZoom || 1 };
  // বইয়ের ফাইলগুলো ওয়েবসাইটে .js হিসেবে রাখা (ওয়েবসাইটের নিজের পাতা সেভাবেই নেয়)। কিন্তু এডিটরে
  // সেগুলো স্ক্রিপ্ট হিসেবে *চালানো হয় না*: এই পাতার হাতে এডিটরের চাবি থাকে, তাই বাইরের কোড এখানে
  // চললে সে কম্পিউটারের ফাইল পড়তে-লিখতে আর প্রোগ্রাম চালাতে পারত। তার বদলে ফাইলটা লেখা হিসেবে
  // এনে শুধু ডেটাটুকু বের করে যাচাই করা হয়।
  async function bookText(url) {
    const r = await fetch(url, { credentials: "omit", referrerPolicy: "no-referrer" });
    if (!r.ok) throw new Error("http " + r.status);
    return r.text();
  }
  function parseBookData(text) {
    const m = /^\s*window\.JOSNA_BOOK\s*=\s*(\{[\s\S]*\})\s*;?\s*$/.exec(text);
    if (!m) return null;
    let B;
    try { B = JSON.parse(m[1]); } catch (e) { return null; }
    const pos = (v) => Number.isInteger(v) && v > 0;
    if (!B || typeof B !== "object" || !pos(B.pages) || B.pages > 5000 || !pos(B.w) || !pos(B.h)) return null;
    if (typeof B.dir !== "string" || !/^[A-Za-z0-9_-]+(\/[A-Za-z0-9_-]+)*$/.test(B.dir)) return null;
    if (typeof B.k !== "string" || !/^[A-Za-z0-9+/]+={0,2}$/.test(B.k)) return null;
    try { if (atob(B.k).length !== 32) return null; } catch (e) { return null; }
    const toc = (Array.isArray(B.toc) ? B.toc : []).filter((t) => t && typeof t === "object").map((t) => ({
      kind: t.kind === "part" ? "part" : "chapter",
      num: Number.isInteger(t.num) ? t.num : null,
      title: String(t.title == null ? "" : t.title).slice(0, 300),
      page: pos(t.page) && t.page <= B.pages ? t.page : 0,
    }));
    return { pages: B.pages, w: B.w, h: B.h, dir: B.dir, k: B.k, toc };
  }
  function parseBookPage(text, n) {
    const m = /^\s*JB\(\s*(\d+)\s*,\s*"([A-Za-z0-9+/]+={0,2})"\s*\)\s*;?\s*$/.exec(text);
    return m && Number(m[1]) === n ? m[2] : null;
  }
  function toggleBook() { if ($("book-group").hidden) openBook(); else closeBook(); }
  function closeBook() {
    prefs.bookOpen = false; savePrefs();
    $("book-group").hidden = true;
    $("sash-book").hidden = true;
    document.querySelector('#activity button[data-view="book"]').setAttribute("aria-pressed", "false");
    $("t-book").classList.remove("on");
  }
  function openBook() {
    if (Tools.vizOpen()) Tools.closeViz();
    prefs.bookOpen = true; savePrefs();
    $("book-group").hidden = false;
    $("sash-book").hidden = false;
    $("book-group").style.width = prefs.book + "%";
    document.querySelector('#activity button[data-view="book"]').setAttribute("aria-pressed", "true");
    $("t-book").classList.add("on");
    if (!Book.B && !Book.loading) loadBook();
    else bookLayout();
  }
  function bookMessage(title, text, retry) {
    const box = $("book-pages");
    box.innerHTML = `<div class="book-msg"><b>${esc(title)}</b>${esc(text)}${retry ? '<br><br><button class="btn" id="b-retry" type="button">আবার চেষ্টা করুন</button>' : ""}</div>`;
    if (retry) $("b-retry").addEventListener("click", loadBook);
  }
  async function loadBook() {
    Book.loading = true;
    bookMessage("বই আসছে…", "জোছনার ওয়েবসাইট থেকে বইয়ের পাতাগুলো আনা হচ্ছে।");
    let text;
    try {
      text = await bookText(BOOK_BASE + "assets/book-data.js?d=" + new Date().toISOString().slice(0, 10));
    } catch (e) {
      Book.loading = false;
      bookMessage("বই আনা যায়নি", "বইটি শুধু অনলাইনে পড়া যায়, তাই ইন্টারনেট সংযোগ লাগে। সংযোগ দেখে আবার চেষ্টা করুন।", true);
      return;
    }
    Book.loading = false;
    const B = parseBookData(text);
    if (!B) { bookMessage("বই পাওয়া যায়নি", "ওয়েবসাইটে বইটি এখনও যোগ হয়নি।", true); return; }
    setupBook(B);
  }
  function setupBook(B) {
    Book.B = B;
    Book.key = Uint8Array.from(atob(B.k), (c) => c.charCodeAt(0));
    const box = $("book-pages");
    box.innerHTML = "";
    Book.slots = [];
    for (let n = 1; n <= B.pages; n++) {
      const el = document.createElement("div");
      el.className = "bpage";
      el.innerHTML = `<div class="ph">পৃষ্ঠা ${BN(n)}</div>`;
      box.appendChild(el);
      Book.slots.push({ n, el, canvas: null, state: "empty", width: 0 });
    }
    const sel = $("b-toc");
    sel.innerHTML = '<option value="">সূচিপত্র…</option>' + B.toc.filter((t) => t.page).map((t) =>
      `<option value="${t.page}">${t.kind === "part" ? "— " + esc(t.title) + " —" : (t.num ? BN(t.num) + ". " : "") + esc(t.title)}</option>`).join("");
    $("b-of").textContent = "/ " + BN(B.pages);
    bookLayout();
    bookGo(Math.min(B.pages, Math.max(1, prefs.bookPage || 1)));
  }
  function bookLayout() {
    const B = Book.B;
    if (!B) return;
    const box = $("book-pages");
    const w = Math.round(Math.max(220, Math.min(box.clientWidth - 28, 900)) * Book.zoom);
    const h = Math.round(w * B.h / B.w);
    Book.pageW = w;
    for (const s of Book.slots) { s.el.style.width = w + "px"; s.el.style.height = h + "px"; if (s.state === "drawn" && s.width !== w) s.state = "stale"; }
    bookUpdate();
  }
  function bookFetch(n, fresh) {
    if (fresh) Book.raw.delete(n);
    if (Book.raw.has(n)) return Promise.resolve(Book.raw.get(n));
    if (Book.waiting.has(n)) return Book.waiting.get(n);
    const url = `${BOOK_BASE}${Book.B.dir}/p${String(n).padStart(3, "0")}.js` + (fresh ? `?r=${Date.now()}` : "");
    const promise = bookText(url).then((text) => {
      const data = parseBookPage(text, n);
      if (data == null) throw new Error("format");
      Book.raw.set(n, data);
      return data;
    }).finally(() => { Book.waiting.delete(n); });
    Book.waiting.set(n, promise);
    return promise;
  }
  async function bookDecode(data) {
    const bin = atob(data);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i) ^ Book.key[i & 31];
    return createImageBitmap(new Blob([bytes], { type: "image/jpeg" }));
  }
  async function bookDraw(s) {
    if (s.state === "loading" || s.state === "drawn") return;
    s.state = "loading";
    let img;
    try { img = await bookDecode(await bookFetch(s.n)); }
    catch (e) {
      try { img = await bookDecode(await bookFetch(s.n, true)); }
      catch (e2) { s.state = "empty"; s.el.querySelector(".ph").textContent = "পাতাটি আনা যায়নি — ইন্টারনেট দেখুন"; return; }
    }
    if (s.state !== "loading") { img.close(); return; }
    const c = s.canvas || document.createElement("canvas");
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    c.width = Math.min(Math.round(Book.pageW * dpr), Book.B.w * 2);
    c.height = Math.round(c.width * Book.B.h / Book.B.w);
    const ctx = c.getContext("2d");
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, c.width, c.height);
    img.close();
    if (!s.canvas) { s.canvas = c; s.el.appendChild(c); }
    s.width = Book.pageW;
    s.state = "drawn";
    s.el.classList.add("done");
  }
  function bookClear(s) {
    if (s.canvas) { s.canvas.width = 0; s.canvas.remove(); s.canvas = null; }
    s.state = "empty";
    s.el.classList.remove("done");
  }
  let bookRaf = 0, bookTimer = 0;
  function bookUpdate() {
    cancelAnimationFrame(bookRaf); clearTimeout(bookTimer);
    const go = () => { cancelAnimationFrame(bookRaf); clearTimeout(bookTimer); bookRefresh(); };
    bookRaf = requestAnimationFrame(go);
    bookTimer = setTimeout(go, 120);
  }
  function bookVisible() {
    const box = $("book-pages");
    if (!Book.slots.length) return 1;
    const step = Book.slots.length > 1 ? Book.slots[1].el.offsetTop - Book.slots[0].el.offsetTop : 1;
    const mid = box.scrollTop + box.clientHeight * 0.35 - Book.slots[0].el.offsetTop;
    return Math.min(Book.B.pages, Math.max(1, Math.floor(mid / step) + 1));
  }
  function bookRefresh() {
    if (!Book.B || $("book-group").hidden) return;
    const p = bookVisible();
    for (const s of Book.slots) if (Math.abs(s.n - p) > 6 && s.state !== "empty") bookClear(s);
    for (const d of [0, 1, -1, 2, 3, -2]) {
      const s = Book.slots[p + d - 1];
      if (s && s.state !== "drawn" && s.state !== "loading") { if (s.state === "stale") bookClear(s); bookDraw(s); }
    }
    if (p !== Book.current) bookSetCurrent(p);
  }
  function bookSetCurrent(p) {
    Book.current = p;
    if (document.activeElement !== $("b-page")) $("b-page").value = BN(p);
    prefs.bookPage = p;
    savePrefs();
    const ch = bookChapter();
    $("b-tip").textContent = ch ? `অধ্যায় ${BN(ch.num)}: ${ch.title}` : "বই পড়তে পড়তে বাঁ পাশে কোড লিখে চালান।";
  }
  function bookGo(n) {
    if (!Book.B) return;
    n = Math.max(1, Math.min(Book.B.pages, n | 0));
    const box = $("book-pages");
    box.scrollTop = Book.slots[n - 1].el.offsetTop - 10;
    bookSetCurrent(n);
    bookUpdate();
  }
  function bookChapter() {
    if (!Book.B) return null;
    let best = null;
    for (const t of Book.B.toc) if (t.kind === "chapter" && t.num && t.page <= Book.current) best = t;
    return best;
  }
  async function bookPractice() {
    const ch = bookChapter();
    const name = ch ? `অধ্যায়_${BN(ch.num)}.jn` : `পৃষ্ঠা_${BN(Book.current)}.jn`;
    const path = "বইয়ের_অনুশীলন/" + name;
    const head = ch ? `# অধ্যায় ${BN(ch.num)}: ${ch.title}\n# বইয়ের উদাহরণ নিজের হাতে লিখে F5 চেপে চালান। একটু বদলে আবার চালিয়ে দেখুন!\n\n` :
      "# বইয়ের উদাহরণ নিজের হাতে লিখে F5 চেপে চালান।\n\n";
    try { await api("fs/read", { path }); } catch (e) {
      try { await api("fs/create", { path, text: head }); } catch (e2) { toast(e2.message, true); return; }
    }
    expanded.add("বইয়ের_অনুশীলন");
    await refreshTree();
    const t = await openFile(path);
    if (t) { const last = t.model.getLineCount(); editor.setPosition({ lineNumber: last, column: t.model.getLineMaxColumn(last) }); }
  }

  // ───────────── সব বোতাম আর শর্টকাট জোড়া ─────────────
  function setupUI() {
    // মেনু
    const MENUS = {
      file: () => [
        { label: "নতুন ফাইল…", key: "Ctrl+Alt+N", action: () => newFile() },
        { label: "নতুন ফোল্ডার…", action: () => newFolder() },
        "-",
        { label: "ফাইল খুঁজে খোলো…", key: "Ctrl+P", action: quickOpen },
        { label: "অন্য ফোল্ডার খোলো…", action: pickFolder },
        "-",
        { label: "সংরক্ষণ", key: "Ctrl+S", disabled: !active, action: () => save(active) },
        { label: "অন্য নামে সংরক্ষণ…", key: "Ctrl+Shift+S", disabled: !active, action: () => save(active, { as: true }) },
        { label: "সব সংরক্ষণ", action: saveAll },
        { label: "অটো সেভ", check: prefs.autosave, action: () => { prefs.autosave = !prefs.autosave; savePrefs(); renderAuto(); } },
        "-",
        { label: "ট্যাব বন্ধ করো", key: "Alt+W", disabled: !active, action: () => active && closeTab(active) },
        { label: "সব ট্যাব বন্ধ করো", action: closeAll },
      ],
      edit: () => [
        { label: "আগের অবস্থায় (Undo)", key: "Ctrl+Z", action: () => edAct("undo") },
        { label: "আবার করো (Redo)", key: "Ctrl+Y", action: () => edAct("redo") },
        "-",
        { label: "খোঁজো", key: "Ctrl+F", action: () => edAct("actions.find") },
        { label: "খুঁজে বদলাও", key: "Ctrl+H", action: () => edAct("editor.action.startFindReplaceAction") },
        "-",
        { label: "মন্তব্য করো/সরাও", key: "Ctrl+/", action: () => edAct("editor.action.commentLine") },
        { label: "কোড সাজাও", key: "Shift+Alt+F", action: () => edAct("editor.action.formatDocument") },
        { label: "নাম বদলাও (সব জায়গায়)", key: "F2", action: () => edAct("editor.action.rename") },
        { label: "সংজ্ঞায় যাও", key: "F12", action: () => edAct("editor.action.revealDefinition") },
        { label: "রূপরেখা: কাজ আর শ্রেণীতে যাও", key: "Ctrl+Shift+O", action: () => edAct("editor.action.quickOutline") },
      ],
      view: () => [
        { label: "সব কমান্ড", key: "F1", action: () => edAct("editor.action.quickCommand") },
        "-",
        { label: "এক্সপ্লোরার", key: "Ctrl+Shift+E", action: () => showView("explorer") },
        { label: "পাঠশালা", action: () => showView("lessons") },
        { label: "অনুশীলন", action: () => showView("practice") },
        { label: "কোড চলার ছবি", key: "Ctrl+Shift+V", check: Tools.vizOpen(), action: () => (Tools.vizOpen() ? Tools.closeViz() : Tools.openViz()) },
        { label: "এআই সহকারী", action: () => showPanel("ai") },
        { label: "বই", key: "Ctrl+Shift+B", check: !$("book-group").hidden, action: toggleBook },
        { label: "পাশের তালিকা", key: "Ctrl+B", check: prefs.sideOpen, action: () => toggleSidebar() },
        { label: "টার্মিনাল", key: "Ctrl+J", check: prefs.panelOpen, action: () => togglePanel() },
        { label: "সমস্যার তালিকা", action: () => showPanel("problems") },
        "-",
        { label: "হালকা থিম", check: prefs.theme === "light", action: toggleTheme },
        { label: "লেখা বড় করো", action: () => setFontSize(prefs.fontSize + 1) },
        { label: "লেখা ছোট করো", action: () => setFontSize(prefs.fontSize - 1) },
        { label: "লম্বা লাইন ভেঙে দেখাও", check: prefs.wordWrap, action: () => { prefs.wordWrap = !prefs.wordWrap; savePrefs(); editor.updateOptions({ wordWrap: prefs.wordWrap ? "on" : "off" }); } },
        { label: "ছোট মানচিত্র (minimap)", check: prefs.minimap, action: () => { prefs.minimap = !prefs.minimap; savePrefs(); editor.updateOptions({ minimap: { enabled: prefs.minimap } }); } },
      ],
      run: () => [
        { label: "ফাইলটি চালাও", key: "F5", action: runCurrent },
        { label: "থামাও", key: "Shift+F5", disabled: !run, action: () => stopRun() },
        "-",
        { label: "পরীক্ষা চালাও (josna test)", action: () => runCommand(["test"], "পরীক্ষা") },
        { label: "সব ফাইলে ভুল খোঁজো (josna check)", action: () => runCommand(["check", "."], "ভুল খোঁজা") },
        { label: "সব ফাইল সাজাও (josna fmt)", action: () => runCommand(["fmt", "."], "সাজানো").then(() => refreshOpenFromDisk()) },
        { label: "কম্পিউটার পরীক্ষা (josna doctor)", action: () => runCommand(["doctor"], "ডাক্তার") },
        "-",
        { label: "পাইথন কোডটি দেখাও", disabled: !active || active.lang !== "josna", action: showPython },
        "-",
        ...Tools.runMenu(),
        ...extAll("run"),
      ],
      help: () => [
        { label: "স্বাগতম পাতা", action: showHome },
        { label: "পাঠশালা: ১৫টি পাঠ", action: () => showView("lessons") },
        { label: "বই: এআই এর যুগে জোছনা প্রোগ্রামিং", action: openBook },
        { label: "অনুশীলন: ৩৫টি সমস্যা", action: () => showView("practice") },
        "-",
        ...Tools.helpMenu(),
        ...extAll("help"),
        "-",
        { label: "জোছনার ওয়েবসাইট", action: () => window.open("https://josna.pages.dev/", "_blank", "noopener") },
        { label: "জোছনা এডিটর সম্পর্কে", action: () => dialog({ title: "জোছনা এডিটর", text: `জোছনা ${BN(info.version)} · পাইথন ${BN(info.python)}\nএডিটর: Monaco (VS Code এর এডিটর)\nখোলা ফোল্ডার: ${info.root}\n\nডেভেলপার: জিয়াউল হক · jeyaulhoque7654@gmail.com`, buttons: [{ id: "ok", label: "ঠিক আছে", primary: true }] }) },
      ],
    };
    document.querySelectorAll("#menus > button").forEach((b) => {
      const open = () => { const r = b.getBoundingClientRect(); showMenu(MENUS[b.dataset.menu](), r.left, r.bottom, b); };
      b.addEventListener("click", () => { if (openMenu && openMenu.button === b) closeMenu(); else open(); });
      b.addEventListener("mouseenter", () => { if (openMenu && openMenu.button && openMenu.button !== b) open(); });
    });

    $("t-run").addEventListener("click", runCurrent);
    $("t-debug").addEventListener("click", () => Tools.startDebug(false));
    $("t-viz").addEventListener("click", () => (Tools.vizOpen() ? Tools.closeViz() : Tools.openViz()));
    $("t-stop").addEventListener("click", () => stopRun());
    $("p-stop").addEventListener("click", () => stopRun());
    $("t-book").addEventListener("click", toggleBook);
    $("p-clear").addEventListener("click", () => { term.innerHTML = ""; });
    $("p-close").addEventListener("click", () => togglePanel(false));
    document.querySelectorAll(".ptab").forEach((b) => b.addEventListener("click", () => showPanel(b.dataset.ptab)));
    $("stdin").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); sendInput(); } });
    $("x-newfile").addEventListener("click", () => newFile());
    $("x-newfolder").addEventListener("click", () => newFolder());
    $("x-refresh").addEventListener("click", () => { dirCache.clear(); refreshTree(); });
    $("x-collapse").addEventListener("click", () => { expanded.clear(); renderTree(); saveSession(); });
    $("ws-name").addEventListener("click", pickFolder);
    $("s-ws").addEventListener("click", pickFolder);
    $("s-problems").addEventListener("click", () => showPanel("problems"));
    $("s-auto").addEventListener("click", () => { prefs.autosave = !prefs.autosave; savePrefs(); renderAuto(); });
    renderAuto();
    document.querySelectorAll("#activity button[data-view]").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
    $("tree-box").addEventListener("click", (e) => { if (e.target === $("tree-box")) selectedDir = ""; });
    $("tree-box").addEventListener("contextmenu", (e) => { if (!e.target.closest(".row")) { e.preventDefault(); treeMenu("", true, e.clientX, e.clientY); } });

    // বইয়ের বোতাম
    $("b-close").addEventListener("click", closeBook);
    $("b-prev").addEventListener("click", () => bookGo(Book.current - 1));
    $("b-next").addEventListener("click", () => bookGo(Book.current + 1));
    $("b-zin").addEventListener("click", () => { const k = Book.current; Book.zoom = Math.min(2.2, Book.zoom + 0.15); prefs.bookZoom = Book.zoom; bookLayout(); bookGo(k); });
    $("b-zout").addEventListener("click", () => { const k = Book.current; Book.zoom = Math.max(0.5, Book.zoom - 0.15); prefs.bookZoom = Book.zoom; bookLayout(); bookGo(k); });
    $("b-toc").addEventListener("change", (e) => { if (e.target.value) bookGo(+e.target.value); e.target.value = ""; });
    $("b-page").addEventListener("keydown", (e) => { if (e.key === "Enter") { bookGo(parseInt(EN(e.target.value), 10) || 1); e.target.blur(); } });
    $("b-page").addEventListener("blur", (e) => { e.target.value = BN(Book.current); });
    $("b-practice").addEventListener("click", bookPractice);
    $("book-pages").addEventListener("scroll", bookUpdate, { passive: true });
    $("book-group").addEventListener("contextmenu", (e) => e.preventDefault());
    $("book-group").addEventListener("dragstart", (e) => e.preventDefault());
    new ResizeObserver(() => { if (Book.B && !$("book-group").hidden) { const k = Book.current; bookLayout(); bookGo(k); } }).observe($("book-pages"));

    // সীমানা টানা
    $("sidebar").style.width = prefs.side + "px";
    $("panel").style.height = prefs.panel + "px";
    sash($("sash-side"), (e) => { prefs.side = Math.max(170, Math.min(innerWidth * 0.6, e.clientX - 48)); $("sidebar").style.width = prefs.side + "px"; });
    sash($("sash-panel"), (e) => { prefs.panel = Math.max(90, Math.min(innerHeight - 160, innerHeight - 22 - e.clientY)); $("panel").style.height = prefs.panel + "px"; });
    $("viz-group").style.width = (prefs.viz || 44) + "%";
    sash($("sash-viz"), (e) => {
      const r = $("groups").getBoundingClientRect();
      prefs.viz = Math.max(25, Math.min(70, ((r.right - e.clientX) / r.width) * 100));
      $("viz-group").style.width = prefs.viz + "%";
    });
    sash($("sash-book"), (e) => {
      const r = $("groups").getBoundingClientRect();
      prefs.book = Math.max(25, Math.min(75, ((r.right - e.clientX) / r.width) * 100));
      $("book-group").style.width = prefs.book + "%";
    });
    const sideWasOpen = prefs.sideOpen;
    togglePanel(prefs.panelOpen);
    showView("explorer", true);
    toggleSidebar(sideWasOpen);
    if (prefs.bookOpen) openBook();

    // শর্টকাট (ব্রাউজারের নিজের শর্টকাটের আগে ধরা)
    document.addEventListener("keydown", (e) => {
      const k = e.key.toLowerCase();
      const ctrl = e.ctrlKey || e.metaKey;
      const hit = (fn) => { e.preventDefault(); e.stopPropagation(); fn(); };
      if (!$("modal-back").hidden) return;
      if (Tools.debugging() && e.key === "F5" && !e.shiftKey) return hit(() => Tools.debugCmd("continue"));
      if (e.key === "F5" && !e.shiftKey) return hit(runCurrent);
      if (["F6", "F8", "F9", "F10", "F11"].includes(e.key) || ((ctrl && e.shiftKey) && (k === "v" || e.key === "Enter"))) {
        e.preventDefault(); e.stopPropagation();
        if (Tools.key(e)) return;
      }
      if (e.key === "F5" && e.shiftKey) return hit(() => stopRun());
      if (ctrl && !e.shiftKey && !e.altKey && k === "s") return hit(() => save(active));
      if (ctrl && e.shiftKey && k === "s") return hit(() => save(active, { as: true }));
      if (ctrl && !e.shiftKey && k === "p") return hit(quickOpen);
      if (ctrl && e.shiftKey && k === "p") return hit(() => edAct("editor.action.quickCommand"));
      if (ctrl && e.altKey && k === "n") return hit(() => newFile());
      if (e.altKey && !ctrl && k === "w") return hit(() => active && closeTab(active));
      if (ctrl && !e.shiftKey && k === "b") return hit(() => toggleSidebar());
      if (ctrl && e.shiftKey && k === "b") return hit(toggleBook);
      if (ctrl && e.shiftKey && k === "e") return hit(() => showView("explorer"));
      if (ctrl && (k === "j" || e.key === "`")) return hit(() => togglePanel());
      if (e.key === "F1") return hit(() => edAct("editor.action.quickCommand"));
    }, true);
    window.addEventListener("beforeunload", (e) => { if (tabs.some(isDirty)) { e.preventDefault(); e.returnValue = ""; } });
    // সার্ভারকে জানানো যে জানালা খোলা আছে; ফেরার সময় ফাইলের তালিকা হালনাগাদ
    setInterval(() => { api("ping").catch(() => {}); }, 20000);
    window.addEventListener("focus", () => { if (info.root) { refreshTree(); refreshOpenFromDisk(); } });
  }
  function edAct(id) {
    if (!editor.getModel() && id !== "editor.action.quickCommand") { toast("আগে একটা ফাইল খুলুন"); return; }
    editor.focus();
    editor.trigger("menu", id, null);
  }
  // বাইরে (অন্য প্রোগ্রামে বা josna fmt দিয়ে) বদলানো ফাইল, যেগুলো এডিটরে বদলানো হয়নি, নতুন করে পড়া
  async function refreshOpenFromDisk() {
    for (const t of tabs) {
      if (!t.path || isDirty(t)) continue;
      try {
        const r = await api("fs/read", { path: t.path });
        if (r.mtime !== t.mtime && r.text !== t.model.getValue()) {
          const view = t === active ? editor.saveViewState() : null;
          t.model.pushEditOperations([], [{ range: t.model.getFullModelRange(), text: r.text }], () => null);
          t.saved = t.model.getAlternativeVersionId();
          if (view) editor.restoreViewState(view);
        }
        t.mtime = r.mtime;
      } catch (e) { /* মুছে গেছে হয়তো */ }
    }
    renderTabs();
  }

  boot();
})();
