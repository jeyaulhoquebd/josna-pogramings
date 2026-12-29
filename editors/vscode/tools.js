// জোছনা: ডিবাগার, সংজ্ঞায় যাও (F12), সব ব্যবহার, নাম বদল (F2), রূপরেখা, কোড সাজানো,
// আর পাইথন থেকে জোছনায় রূপান্তর।
//
// ডিবাগার: পাইথনের debugpy নিজেই VS Code এর ডিবাগ প্রোটোকল (DAP) বোঝে। জোছনা লাইন বদলায় না,
// তাই .jn ফাইলের লাইনে breakpoint দিলে ঠিক সেখানেই থামে, আর চলকগুলো বাংলা নামেই দেখা যায়।

"use strict";

const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const path = require("path");

function rangeOf(loc) {
  const line = Math.max(0, (loc.line || 1) - 1);
  return new vscode.Range(line, loc.col || 0, line, loc.end_col || loc.col || 0);
}

/**
 * @param {vscode.ExtensionContext} context
 * @param {{request: (p: object) => Promise<object>}} server
 * @param {{pythonCommand: () => string, josnaEnv: (extra?: object) => object}} env
 */
function activateTools(context, server, env) {
  const selector = { language: "josna" };
  const base = (doc, pos) => ({
    path: doc.isUntitled ? "<জোছনা>" : doc.uri.fsPath,
    source: doc.getText(),
    line: pos ? pos.line + 1 : 1,
    col: pos ? pos.character : 0,
  });
  const ask = async (payload) => {
    try {
      return await server.request(payload);
    } catch (e) {
      return undefined;
    }
  };
  const toLocation = (doc, loc) => {
    const uri = !loc.path || loc.path.startsWith("<") ? doc.uri : vscode.Uri.file(loc.path);
    return new vscode.Location(uri, rangeOf(loc));
  };

  // ── সংজ্ঞায় যাও, সব ব্যবহার, নাম বদল ──
  const definition = {
    async provideDefinition(doc, pos) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "definition" }));
      return ((reply && reply.locations) || []).map((loc) => toLocation(doc, loc));
    },
  };
  const references = {
    async provideReferences(doc, pos) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "references" }));
      return ((reply && reply.locations) || []).map((loc) => new vscode.Location(doc.uri, rangeOf(loc)));
    },
  };
  const rename = {
    async prepareRename(doc, pos) {
      const word = doc.getWordRangeAtPosition(pos);
      if (!word) throw new Error("এখানে বদলানোর মতো কোনো নাম নেই");
      return word;
    },
    async provideRenameEdits(doc, pos, newName) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "rename", new_name: newName }));
      if (!reply) return undefined;
      if (reply.error_bn) throw new Error(reply.error_bn);
      const edit = new vscode.WorkspaceEdit();
      for (const loc of reply.edits || []) edit.replace(doc.uri, rangeOf(loc), reply.text);
      return edit;
    },
  };

  // ── রূপরেখা (Outline, Ctrl+Shift+O) ──
  const KIND = { class: "Class", function: "Function", method: "Method", variable: "Variable", constant: "Constant" };
  const toSymbol = (s) => {
    const full = new vscode.Range(s.line - 1, 0, Math.max(s.line, s.end_line || s.line) - 1, 1000);
    const pick = new vscode.Range(s.line - 1, s.col, s.line - 1, s.end_col || s.col);
    const sym = new vscode.DocumentSymbol(s.name, "", vscode.SymbolKind[KIND[s.kind] || "Variable"], full, pick);
    sym.children = (s.children || []).map(toSymbol);
    return sym;
  };
  const symbols = {
    async provideDocumentSymbols(doc) {
      const reply = await ask(Object.assign(base(doc), { op: "symbols" }));
      return ((reply && reply.symbols) || []).map(toSymbol);
    },
  };

  // ── কোড সাজানো (Shift+Alt+F) ──
  const formatting = {
    async provideDocumentFormattingEdits(doc) {
      const reply = await ask(Object.assign(base(doc), { op: "format" }));
      if (!reply || typeof reply.text !== "string" || reply.text === doc.getText()) return [];
      const all = new vscode.Range(0, 0, doc.lineCount, 0);
      return [vscode.TextEdit.replace(all, reply.text)];
    },
  };

  // ── পাইথন থেকে জোছনায় রূপান্তর ──
  async function convertPython(uri) {
    let doc;
    if (uri && uri.fsPath) doc = await vscode.workspace.openTextDocument(uri);
    else if (vscode.window.activeTextEditor) doc = vscode.window.activeTextEditor.document;
    if (!doc || !(doc.languageId === "python" || doc.fileName.endsWith(".py"))) {
      vscode.window.showWarningMessage("একটি পাইথন (.py) ফাইল খুলে তারপর রূপান্তর করুন।");
      return;
    }
    const editor = vscode.window.activeTextEditor;
    const selection = editor && editor.document === doc && !editor.selection.isEmpty ? editor.selection : undefined;
    const source = selection ? doc.getText(selection) : doc.getText();
    const reply = await ask({ op: "convert", source, path: doc.fileName });
    if (!reply) {
      vscode.window.showErrorMessage("জোছনা সার্ভার চালু হয়নি — josna ইনস্টল আছে কিনা দেখুন।");
      return;
    }
    if (reply.error_bn) {
      vscode.window.showErrorMessage(reply.error_bn);
      return;
    }
    if (selection) {
      const opened = await vscode.workspace.openTextDocument({ language: "josna", content: reply.text });
      await vscode.window.showTextDocument(opened, vscode.ViewColumn.Beside);
      return;
    }
    const target = doc.fileName.replace(/\.py$/i, "") + ".jn";
    if (fs.existsSync(target)) {
      const ok = await vscode.window.showWarningMessage(
        `${path.basename(target)} আগে থেকেই আছে। নতুন করে লিখব?`, { modal: true }, "হ্যাঁ, লেখো");
      if (!ok) return;
    }
    fs.writeFileSync(target, reply.text, "utf8");
    const opened = await vscode.workspace.openTextDocument(target);
    await vscode.window.showTextDocument(opened, vscode.ViewColumn.Beside);
    vscode.window.showInformationMessage(`রূপান্তর হয়েছে: ${path.basename(target)} (মূল পাইথন কোডের সাথে মিলিয়ে যাচাই করা)`);
  }

  // ── ডিবাগার ──
  function hasDebugpy() {
    try {
      const r = cp.spawnSync(env.pythonCommand(), ["-c", "import debugpy"], { env: env.josnaEnv(), timeout: 15000 });
      return r.status === 0;
    } catch (e) {
      return false;
    }
  }

  const debugConfig = {
    resolveDebugConfiguration(folder, config) {
      if (!config.type && !config.request && !config.name) {
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.document.languageId !== "josna") return undefined;
        config = { type: "josna", request: "launch", name: "জোছনা: এই ফাইল ডিবাগ করো", program: "${file}" };
      }
      return config;
    },
    resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
      const program = config.program;
      if (!program || !program.endsWith(".jn")) {
        vscode.window.showWarningMessage("ডিবাগ করার জন্য একটি .jn ফাইল দিন (program)।");
        return undefined;
      }
      const extra = { PYTHONIOENCODING: "utf-8" };
      const merged = env.josnaEnv(extra);
      if (merged.PYTHONPATH) extra.PYTHONPATH = merged.PYTHONPATH;
      return Object.assign(config, {
        module: "josna",
        args: [program].concat(config.args || []),
        cwd: config.cwd || (folder ? folder.uri.fsPath : path.dirname(program)),
        python: [env.pythonCommand()],
        console: config.console || "integratedTerminal",
        justMyCode: config.justMyCode !== undefined ? config.justMyCode : true,
        // জোছনার নিজের ভিতরের কোডে ঢুকে না পড়ে, শুধু আপনার .jn কোডে থামে
        rules: (config.rules || []).concat([{ module: "josna", include: false }]),
        env: Object.assign({}, extra, config.env || {}),
        stopOnEntry: !!config.stopOnEntry,
      });
    },
  };

  const adapterFactory = {
    createDebugAdapterDescriptor() {
      if (!hasDebugpy()) {
        vscode.window.showErrorMessage(
          "ডিবাগ করতে debugpy লাগবে। টার্মিনালে একবার চালান:  pip install debugpy");
        return undefined;
      }
      return new vscode.DebugAdapterExecutable(env.pythonCommand(), ["-m", "debugpy.adapter"], {
        env: env.josnaEnv(),
      });
    },
  };

  async function debugFile(uri) {
    const file = uri && uri.fsPath ? uri.fsPath : vscode.window.activeTextEditor && vscode.window.activeTextEditor.document.fileName;
    if (!file || !file.endsWith(".jn")) {
      vscode.window.showWarningMessage("একটি .jn ফাইল খুলে তারপর ডিবাগ করুন।");
      return;
    }
    const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
    if (doc && doc.isDirty) await doc.save();
    const folder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(file));
    await vscode.debug.startDebugging(folder, {
      type: "josna", request: "launch", name: "জোছনা ডিবাগ", program: file,
    });
  }

  // ── পেস্ট করা পাইথন কোড → জোছনা; টাইপের সময় বাঁকা উদ্ধৃতিচিহ্ন সোজা ──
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
  const PY_HINT = /(^|\n)[ \t]*(def |class |import |from |print[(]|for [A-Za-z_]+ in |while |if .*:|return )/;
  let busy = false;
  async function onEdit(e) {
    const doc = e.document;
    if (doc.languageId !== "josna" || busy || e.contentChanges.length !== 1) return;
    if (e.reason === vscode.TextDocumentChangeReason.Undo || e.reason === vscode.TextDocumentChangeReason.Redo) return;
    const ch = e.contentChanges[0];
    const cfg = vscode.workspace.getConfiguration("josna");
    if (ch.text.length === 1 && CURLY[ch.text] && cfg.get("fixQuotes", true)) {
      const line = doc.lineAt(ch.range.start.line).text.slice(0, ch.range.start.character);
      if (!straighten(line, ch.text)) return;
      const edit = new vscode.WorkspaceEdit();
      edit.replace(doc.uri, new vscode.Range(ch.range.start, ch.range.start.translate(0, 1)), CURLY[ch.text]);
      busy = true;
      try { await vscode.workspace.applyEdit(edit); } finally { busy = false; }
      return;
    }
    const mode = cfg.get("convertPastedPython", "ask");
    if (mode === "never" || ch.text.length < 6 || !PY_HINT.test(ch.text)) return;
    const clip = (await vscode.env.clipboard.readText()).replace(/\r/g, "");
    if (clip.trim() !== ch.text.replace(/\r/g, "").trim()) return;   // টাইপ নয়, পেস্ট হলে তবেই
    const reply = await ask({ op: "paste", source: ch.text, path: doc.uri.fsPath });
    if (!reply || !reply.python || reply.text === ch.text) return;
    const start = ch.range.start;
    const end = doc.positionAt(doc.offsetAt(start) + ch.text.length);
    if (doc.getText(new vscode.Range(start, end)) !== ch.text) return;
    let choice = "রূপান্তর করো";
    if (mode !== "always") {
      choice = await vscode.window.showInformationMessage("পেস্ট করা কোডটা পাইথন মনে হচ্ছে — জোছনায় (বাংলা কিওয়ার্ডে) রূপান্তর করব?",
        "রূপান্তর করো", "সবসময় করো", "আর জিজ্ঞেস কোরো না");
      if (choice === "সবসময় করো") await cfg.update("convertPastedPython", "always", vscode.ConfigurationTarget.Global);
      if (choice === "আর জিজ্ঞেস কোরো না") await cfg.update("convertPastedPython", "never", vscode.ConfigurationTarget.Global);
    }
    if (choice !== "রূপান্তর করো" && choice !== "সবসময় করো") return;
    if (doc.getText(new vscode.Range(start, end)) !== ch.text) return;
    const edit = new vscode.WorkspaceEdit();
    edit.replace(doc.uri, new vscode.Range(start, end), reply.text);
    busy = true;
    try { await vscode.workspace.applyEdit(edit); } finally { busy = false; }
  }

  // ── বোর্ড আর .exe এর জন্য বানানো ──
  // টার্মিনালে লেখা কমান্ডে পথ "…" এর ভিতরে বসে; পথে " ` $ % ! থাকলে শেল সেটাকে আদেশ হিসেবে চালাতে পারে
  function terminalSafePath(file) {
    if (/["`$%!\r\n]/.test(file) || (process.platform !== "win32" && file.includes("\\"))) {
      vscode.window.showWarningMessage(
        "ফাইল বা ফোল্ডারের নামে এমন চিহ্ন আছে (\" ` $ % ! বা \\) যা টার্মিনালে নিরাপদ নয়। নাম বদলে আবার চেষ্টা করুন।");
      return false;
    }
    return true;
  }

  function buildFor(flag, label) {
    return async (uri) => {
      const file = uri && uri.fsPath ? uri.fsPath : vscode.window.activeTextEditor && vscode.window.activeTextEditor.document.fileName;
      if (!file || !file.endsWith(".jn")) { vscode.window.showWarningMessage(`একটি .jn ফাইল খুলে তারপর ${label} বানান।`); return; }
      if (!terminalSafePath(file)) return;
      const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
      if (doc && doc.isDirty) await doc.save();
      let terminal = vscode.window.terminals.find((t) => t.name === "জোছনা");
      if (!terminal) terminal = vscode.window.createTerminal({ name: "জোছনা", env: { PYTHONIOENCODING: "utf-8" } });
      terminal.show();
      const py = env && env.pythonCommand ? env.pythonCommand() : "python";
      terminal.sendText(`cd "${path.dirname(file)}"; ${py} -m josna build "${path.basename(file)}" ${flag}`);
    };
  }

  context.subscriptions.push(
    vscode.workspace.onDidChangeTextDocument((e) => { onEdit(e).catch(() => {}); }),
    vscode.commands.registerCommand("josna.buildArduino", buildFor("--arduino", "Arduino প্রোগ্রাম")),
    vscode.commands.registerCommand("josna.buildMicropython", buildFor("--micropython", "MicroPython ফাইল")),
    vscode.commands.registerCommand("josna.buildExe", buildFor("--exe", ".exe")),
    vscode.languages.registerDefinitionProvider(selector, definition),
    vscode.languages.registerReferenceProvider(selector, references),
    vscode.languages.registerRenameProvider(selector, rename),
    vscode.languages.registerDocumentSymbolProvider(selector, symbols),
    vscode.languages.registerDocumentFormattingEditProvider(selector, formatting),
    vscode.commands.registerCommand("josna.convertPython", convertPython),
    vscode.commands.registerCommand("josna.debug", debugFile),
    vscode.debug.registerDebugConfigurationProvider("josna", debugConfig),
    vscode.debug.registerDebugAdapterDescriptorFactory("josna", adapterFactory)
  );
  return { definition, references, rename, symbols, formatting, debugConfig, convertPython };
}

module.exports = { activateTools };
