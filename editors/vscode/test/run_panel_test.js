// এক্সটেনশনের রানার পরীক্ষা — VS Code ছাড়াই, নকল vscode মডিউল দিয়ে।
// চালাতে (জোছনার মূল ফোল্ডার থেকে):  node editors/vscode/test/run_panel_test.js
"use strict";

const Module = require("module");
const path = require("path");
const fs = require("fs");
const os = require("os");
const assert = require("assert");

const posted = [];
let messageHandler;
let html = "";
const commands = {};
const collections = {};
let linkProvider;
const disposable = () => ({ dispose() {} });

class Position {
  constructor(line, character) { this.line = line; this.character = character; }
}
class Range {
  constructor(a, b, c, d) {
    this.start = new Position(a, b);
    this.end = new Position(c, d);
  }
}
class Diagnostic {
  constructor(range, message, severity) { this.range = range; this.message = message; this.severity = severity; }
}

const providers = {};
class CompletionItem { constructor(label, kind) { this.label = label; this.kind = kind; } }
class CompletionList { constructor(items, isIncomplete) { this.items = items; this.isIncomplete = isIncomplete; } }
class SnippetString { constructor(value) { this.value = value; } }
class MarkdownString { constructor(value) { this.value = value; } }
class SignatureHelp { constructor() { this.signatures = []; } }
class SignatureInformation { constructor(label, doc) { this.label = label; this.documentation = doc; } }
class ParameterInformation { constructor(label) { this.label = label; } }
class Hover { constructor(contents, range) { this.contents = contents; this.range = range; } }

class Location { constructor(uri, range) { this.uri = uri; this.range = range; } }
class WorkspaceEdit {
  constructor() { this.edits = []; }
  replace(uri, range, text) { this.edits.push({ uri, range, text }); }
}
class DocumentSymbol {
  constructor(name, detail, kind, range, selectionRange) { Object.assign(this, { name, detail, kind, range, selectionRange, children: [] }); }
}
const TextEdit = { replace: (range, newText) => ({ range, newText }) };
class DebugAdapterExecutable { constructor(command, args, options) { Object.assign(this, { command, args, options }); } }

const fakeVscode = {
  Location, WorkspaceEdit, DocumentSymbol, TextEdit, DebugAdapterExecutable,
  SymbolKind: { Class: 4, Method: 5, Function: 11, Variable: 12, Constant: 13 },
  debug: {
    registerDebugConfigurationProvider: (t, p) => { providers.debugConfig = p; return { dispose() {} }; },
    registerDebugAdapterDescriptorFactory: (t, f) => { providers.adapter = f; return { dispose() {} }; },
    startDebugging: async () => true,
  },
  CompletionItem, CompletionList, SnippetString, MarkdownString,
  SignatureHelp, SignatureInformation, ParameterInformation, Hover,
  CompletionItemKind: { Text: 0, Method: 1, Function: 2, Field: 4, Variable: 5, Class: 6, Module: 8,
    Property: 9, Keyword: 13, Snippet: 14, Constant: 20 },
  ViewColumn: { Beside: -2, One: 1 },
  ConfigurationTarget: { Global: 1, Workspace: 2 },
  DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2, Hint: 3 },
  Position,
  Range,
  Diagnostic,
  Uri: { file: (p) => ({ fsPath: p, scheme: "file", toString: () => "file://" + p }) },
  languages: {
    registerCompletionItemProvider: (sel, p, ...triggers) => { providers.completion = p; providers.triggers = triggers; return { dispose() {} }; },
    registerSignatureHelpProvider: (sel, p) => { providers.signature = p; return { dispose() {} }; },
    registerHoverProvider: (sel, p) => { providers.hover = p; return { dispose() {} }; },
    registerDefinitionProvider: (sel, p) => { providers.definition = p; return { dispose() {} }; },
    registerReferenceProvider: (sel, p) => { providers.references = p; return { dispose() {} }; },
    registerRenameProvider: (sel, p) => { providers.rename = p; return { dispose() {} }; },
    registerDocumentSymbolProvider: (sel, p) => { providers.symbols = p; return { dispose() {} }; },
    registerDocumentFormattingEditProvider: (sel, p) => { providers.formatting = p; return { dispose() {} }; },
    createDiagnosticCollection: (name) => {
      const map = new Map();
      collections[name] = map;
      return {
        set: (uri, d) => map.set(uri.fsPath, d),
        delete: (uri) => map.delete(uri.fsPath),
        clear: () => map.clear(),
        dispose() {},
      };
    },
  },
  workspace: {
    textDocuments: [],
    workspaceFolders: undefined,
    onDidOpenTextDocument: disposable,
    onDidChangeTextDocument: disposable,
    onDidSaveTextDocument: disposable,
    onDidCloseTextDocument: disposable,
    onDidChangeConfiguration: disposable,
    getWorkspaceFolder: () => undefined,
    getConfiguration: () => ({
      get: (key, def) => (key === "extraPythonPath" ? path.resolve(__dirname, "..", "..", "..") : def),
      update: async () => {},
    }),
  },
  window: {
    activeTextEditor: undefined,
    terminals: [],
    showWarningMessage: (m) => { console.log("WARN:", m); return Promise.resolve(undefined); },
    registerTerminalLinkProvider: (p) => { linkProvider = p; return { dispose() {} }; },
    showInformationMessage: async () => undefined,
    createWebviewPanel: () => ({
      webview: {
        set html(v) { html = v; },
        get html() { return html; },
        postMessage: (m) => { posted.push(m); return Promise.resolve(true); },
        onDidReceiveMessage: (fn) => { messageHandler = fn; },
      },
      onDidDispose: () => {},
      reveal: () => {},
    }),
  },
  commands: { all: commands, registerCommand: (name, fn) => { commands[name] = fn; return { dispose() {} }; } },
};

const realLoad = Module._load;
Module._load = function (request, ...rest) {
  if (request === "vscode") return fakeVscode;
  return realLoad.call(this, request, ...rest);
};

// সহকারী, ঠিক করে দাও, প্রজেক্ট আর লিংকের পরীক্ষা (আলাদা ফাইলে, নকল পাইথন দিয়ে)
const features = require("./features_test.js");
features.extend(fakeVscode);

const ext = require("../extension.js");
ext.activate({ subscriptions: [] });

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "josna-ext-"));
const file = path.join(dir, "প্রশ্ন.jn");
fs.writeFileSync(file, 'নাম = ইনপুট("তোমার নাম? ")\nদেখাও("স্বাগতম,", নাম, "| যোগফল:", ১২ + ৩০)\n', "utf8");

function waitFor(pred, ms = 20000) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    const tick = () => {
      if (pred()) return resolve();
      if (Date.now() - t0 > ms) return reject(new Error("সময় শেষ: " + JSON.stringify(posted)));
      setTimeout(tick, 50);
    };
    tick();
  });
}

(async () => {
  await commands["josna.run"]({ fsPath: file });
  assert.ok(html.includes("Nirmala UI"), "প্যানেলে বাংলা ফন্ট থাকতে হবে");
  assert.ok(html.includes("Content-Security-Policy"), "CSP থাকতে হবে");
  // প্যানেলের স্ক্রিপ্টে যেন কোনো বাক্যগঠনের ভুল না থাকে
  const script = html.match(/<script nonce="[^"]*">([\s\S]*?)<\/script>/)[1];
  assert.doesNotThrow(() => new Function(script), "প্যানেলের স্ক্রিপ্ট বৈধ জাভাস্ক্রিপ্ট হতে হবে");

  // প্রশ্ন (prompt) আসা পর্যন্ত অপেক্ষা — PYTHONUNBUFFERED ঠিকমতো কাজ করছে কিনা
  await waitFor(() => posted.some((m) => m.type === "stdout" && m.text.includes("তোমার নাম?")));
  messageHandler({ type: "input", text: "জোছনা" });
  await waitFor(() => posted.some((m) => m.type === "exit"));

  const stdout = posted.filter((m) => m.type === "stdout").map((m) => m.text).join("");
  const exit = posted.find((m) => m.type === "exit");
  console.log("stdout:", JSON.stringify(stdout));
  assert.strictEqual(exit.code, 0, "প্রোগ্রাম সফলভাবে শেষ হওয়ার কথা");
  assert.ok(stdout.includes("স্বাগতম, জোছনা | যোগফল: ৪২"), "বাংলা আউটপুট আসার কথা");
  assert.ok(posted.some((m) => m.type === "echo" && m.text === "জোছনা\n"), "ইনপুট প্যানেলে দেখানোর কথা");

  // ত্রুটি হলে stderr এ বাংলা বার্তা
  posted.length = 0;
  fs.writeFileSync(file, "দেখাও(১ / ০)\n", "utf8");
  messageHandler({ type: "rerun" });
  await waitFor(() => posted.some((m) => m.type === "exit"));
  const stderr = posted.filter((m) => m.type === "stderr").map((m) => m.text).join("");
  assert.ok(stderr.includes("শূন্য দিয়ে ভাগ করা যায় না"), "বাংলা ত্রুটি আসার কথা: " + stderr);
  assert.ok(!stderr.includes("\u001b["), "প্যানেলে ANSI রঙের কোড আসার কথা নয়");
  assert.notStrictEqual(posted.find((m) => m.type === "exit").code, 0);
  // চালানোর সময়ের ত্রুটি: প্যানেলে "ভুলের জায়গায় যাও" বোতাম আর এডিটরে লাল দাগ
  const errorAt = posted.find((m) => m.type === "errorAt");
  assert.ok(errorAt && errorAt.line === 1, "ত্রুটির লাইন জানার কথা: " + JSON.stringify(errorAt));
  const runtimeDiags = collections["josna-runtime"].get(file);
  assert.ok(runtimeDiags && runtimeDiags.length === 1, "চালানোর ত্রুটি এডিটরে দেখানোর কথা");
  assert.strictEqual(runtimeDiags[0].range.start.character, 6, "দাগ শুরু হবে '১ / ০' থেকে");
  assert.strictEqual(runtimeDiags[0].range.end.character, 11);
  assert.strictEqual(runtimeDiags[0].severity, fakeVscode.DiagnosticSeverity.Error);

  // টাইপ করার সময় ভুল খোঁজা — সত্যিকারের পাইথন পরীক্ষক দিয়ে
  const diag = require("../diagnostics.js");
  const server = new diag.CheckServer(
    () => ({
      command: process.platform === "win32" ? "python" : "python3",
      args: ["-m", "josna", "check", "--serve"],
      env: Object.assign({}, process.env, {
        PYTHONIOENCODING: "utf-8",
        PYTHONPATH: path.resolve(__dirname, "..", "..", ".."),
      }),
    }),
    (msg) => { throw new Error("পরীক্ষক চালু হয়নি: " + msg); }
  );
  const source = "নাম = 'রহিম'\nযদি সত্য:\n    দেখাও(নমা)\n";
  const problems = await server.check("x.jn", source);
  assert.strictEqual(problems.length, 1);
  assert.strictEqual(problems[0].line, 3);
  assert.strictEqual(problems[0].col, 10);
  assert.strictEqual(problems[0].end_col, 13);
  assert.ok(problems[0].message.includes("'নাম'"), "বানানের পরামর্শ: " + problems[0].message);
  const lines = source.split("\n");
  const fakeDoc = {
    lineCount: lines.length,
    lineAt: (i) => ({ text: lines[i] }),
    getWordRangeAtPosition: () => undefined,
  };
  const cfg = { get: (k, d) => d };
  const diags = diag.toDiagnostics(problems, fakeDoc, cfg);
  assert.strictEqual(diags[0].severity, fakeVscode.DiagnosticSeverity.Error, "ভুল নাম লাল দাগে");
  assert.strictEqual(lines[2].slice(diags[0].range.start.character, diags[0].range.end.character), "নমা");
  const syntax = await server.check("y.jn", "যদি ৫ > ৩\n    দেখাও('হ্যাঁ')\n");
  assert.strictEqual(syntax[0].severity, "error");
  assert.ok(syntax[0].message.includes("কোলন"), syntax[0].message);
  const clean = await server.check("z.jn", "দেখাও('সব ঠিক')\n");
  assert.deepStrictEqual(clean, []);
  server.dispose();

  // সাজেশন (IntelliSense) — এক্সটেনশনের নিজের সার্ভার দিয়ে
  const token = { isCancellationRequested: false };
  const editorDoc = (text) => ({
    isUntitled: false,
    uri: { fsPath: path.join(dir, "সাজেশন.jn") },
    getText: () => text,
  });
  const at = (text) => {
    const lines = text.split("\n");
    return { line: lines.length - 1, character: lines[lines.length - 1].length };
  };
  const suggest = async (text, trigger) => {
    const list = await providers.completion.provideCompletionItems(editorDoc(text), at(text), token,
      { triggerCharacter: trigger });
    return list.items.slice().sort((a, b) => (a.sortText < b.sortText ? -1 : 1));
  };
  assert.deepStrictEqual(providers.triggers, [".", " "]);
  let got = await suggest("যদি ক > ১:\n    দেখাও(ক)\nনা");
  assert.ok(["নাহলে", "নাহলে যদি"].includes(got[0].label), "যদি ব্লকের পরে নাহলে আগে: " + got[0].label);
  got = await suggest("প্রতিটি ফল ", " ");
  assert.deepStrictEqual(got.map((i) => i.label), ["মধ্যে"], "স্পেসের পরে শুধু পরের শব্দ");
  got = await suggest("দেখ");
  const show = got.find((i) => i.label === "দেখাও");
  assert.ok(show && show.insertText.value === "দেখাও($0)" && show.command, "দেখাও( বসবে আর ইঙ্গিত দেখাবে");
  assert.ok(show.filterText.includes("print"), "ইংরেজি print লিখলেও দেখাও আসবে");
  const yadi = got.find((i) => i.label === "যদি");
  assert.ok(yadi && yadi.filterText.includes("if") && yadi.filterText.includes("jodi"));
  got = await suggest("আমদানি গণিত\nগণিত.");
  assert.ok(got.some((i) => i.label === "ফ্যাক্টরিয়াল"), "গণিত মডিউলের কাজ আসবে");
  got = await suggest("ফল = [১, ২]\nফল.যো");
  assert.ok(got.some((i) => i.label === "যোগকরো"), "তালিকার বাংলা মেথড আসবে");
  const sig = await providers.signature.provideSignatureHelp(editorDoc("দেখাও('ক', "), at("দেখাও('ক', "), token);
  assert.strictEqual(sig.signatures[0].label, 'দেখাও(*মানগুলো, sep=" ", end="\\n")');
  assert.strictEqual(sig.activeParameter, 0, "*মানগুলো সব মান নেয়");
  const hov = await providers.hover.provideHover(editorDoc("যদি সত্য:"), { line: 0, character: 1 }, token);
  assert.ok(hov.contents.value.includes("if"), "যদি এর বাংলা ব্যাখ্যা");

  // সংজ্ঞায় যাও, নাম বদল, রূপরেখা, কোড সাজানো
  const navSrc = "মোট = ০\nকাজ যোগ(ক, খ):\n    ফেরত ক + খ\nমোট = যোগ(মোট, ১)\n";
  const navDoc = Object.assign(editorDoc(navSrc), {
    lineCount: 5,
    getWordRangeAtPosition: (pos) => new Range(pos.line, 0, pos.line, 3),
  });
  const defs = await providers.definition.provideDefinition(navDoc, { line: 3, character: 7 }, token);
  assert.strictEqual(defs[0].range.start.line, 1, "যোগ এর সংজ্ঞা লাইন ২ এ");
  assert.strictEqual(defs[0].range.start.character, 4);
  const refs = await providers.references.provideReferences(navDoc, { line: 0, character: 1 }, {}, token);
  assert.strictEqual(refs.length, 3, "মোট তিনবার আছে");
  const edit = await providers.rename.provideRenameEdits(navDoc, { line: 0, character: 1 }, "সমষ্টি", token);
  assert.strictEqual(edit.edits.length, 3);
  assert.ok(edit.edits.every((e) => e.text === "সমষ্টি"));
  await assert.rejects(providers.rename.provideRenameEdits(navDoc, { line: 0, character: 1 }, "যদি", token), /কিওয়ার্ড/);
  const syms = await providers.symbols.provideDocumentSymbols(navDoc, token);
  assert.deepStrictEqual(syms.map((s) => s.name), ["মোট", "যোগ"]);
  const fmtEdits = await providers.formatting.provideDocumentFormattingEdits(
    Object.assign(editorDoc("যদি সত্য :\n  দেখাও(১,২)\n"), { lineCount: 3 }), {}, token);
  assert.strictEqual(fmtEdits[0].newText, "যদি সত্য:\n    দেখাও(১, ২)\n");

  // ডিবাগার: কনফিগারেশন debugpy এর রূপে
  const dbg = providers.debugConfig.resolveDebugConfigurationWithSubstitutedVariables(undefined,
    { type: "josna", request: "launch", name: "ক", program: file });
  assert.strictEqual(dbg.module, "josna");
  assert.deepStrictEqual(dbg.args, [file]);
  assert.ok(dbg.rules.some((r) => r.module === "josna" && r.include === false));
  const adapter = providers.adapter.createDebugAdapterDescriptor();
  assert.ok(adapter && adapter.args.join(" ") === "-m debugpy.adapter", "debugpy adapter চালু হবে");

  // টার্মিনালের ত্রুটি-বার্তায় ক্লিকযোগ্য লিঙ্ক
  const links = linkProvider.provideTerminalLinks({ line: '  ফাইল "examples\\hello.jn", লাইন ১২, মূল অংশে' });
  assert.strictEqual(links.length, 1);
  assert.strictEqual(links[0].data.line, 12);
  assert.strictEqual(links[0].data.file, "examples\\hello.jn");

  // চার্ট প্যানেলে ছবি হিসেবে আসে (চিহ্ন আলাদা হয়ে যায়, লেখায় মিশে না)
  posted.length = 0;
  fs.writeFileSync(file, "দেখাও('আগে')\nআমদানি চার্ট\nচার্ট.বার(['ক', 'খ'], [১, ২], শিরোনাম='পরীক্ষা').দেখাও()\nদেখাও('পরে')\n", "utf8");
  messageHandler({ type: "rerun" });
  await waitFor(() => posted.some((m) => m.type === "exit"));
  const rich = posted.filter((m) => m.type === "rich");
  assert.strictEqual(rich.length, 1, "একটি চার্ট আসার কথা: " + JSON.stringify(posted).slice(0, 400));
  assert.strictEqual(rich[0].payload.kind, "svg");
  assert.ok(rich[0].payload.svg.includes("পরীক্ষা"));
  const plain = posted.filter((m) => m.type === "stdout").map((m) => m.text).join("");
  assert.ok(plain.includes("আগে") && plain.includes("পরে") && !plain.includes("JOSNA:"), plain);
  // ভাঙা টুকরোয় আসা চিহ্নও ঠিকমতো জোড়া লাগে
  posted.length = 0;
  ext._panel().onStdout("ক\u001eJOS");
  ext._panel().onStdout('NA:{"kind":"table","columns":["ক"],"rows":[["১"]]}\u001f\nখ');
  assert.deepStrictEqual(posted.map((m) => m.type), ["stdout", "rich", "stdout"]);

  // লম্বা প্রোগ্রাম থামানো
  posted.length = 0;
  fs.writeFileSync(file, "আমদানি time\nযতক্ষণ সত্য:\n    time.sleep(০.১)\n", "utf8");
  messageHandler({ type: "rerun" });
  await new Promise((r) => setTimeout(r, 1500));
  messageHandler({ type: "stop" });
  await waitFor(() => posted.some((m) => m.type === "exit"));

  // "আবার চালাও": আগের প্রোগ্রামের শেষ বার্তা যেন নতুনটার নামে না আসে
  posted.length = 0;
  messageHandler({ type: "rerun" });
  await new Promise((r) => setTimeout(r, 300));
  messageHandler({ type: "rerun" });
  await new Promise((r) => setTimeout(r, 1500));
  assert.strictEqual(posted.filter((m) => m.type === "exit").length, 0, "নতুন প্রোগ্রাম চলছে, তবু শেষের বার্তা এসেছে");
  messageHandler({ type: "stop" });
  await waitFor(() => posted.some((m) => m.type === "exit"));

  // টার্মিনালে: ফাইলের নাম কোনো শেলে যায় না, আলাদা আর্গুমেন্ট হিসেবে যায়
  const opened = [];
  fakeVscode.window.createTerminal = (o) => { opened.push(o); return { show() {} }; };
  const nasty = path.join(dir, "a”; Write-Output INJECTED; ”$(x)`y`.jn");
  await commands["josna.runInTerminal"]({ fsPath: nasty });
  await commands["josna.buildArduino"]({ fsPath: nasty });
  assert.strictEqual(opened.length, 2);
  assert.ok(Array.isArray(opened[0].shellArgs) && opened[0].shellArgs.slice(-3).join("|") === ["-m", "josna", nasty].join("|"));
  assert.deepStrictEqual(opened[1].shellArgs.slice(-3), ["build", path.basename(nasty), "--arduino"]);
  assert.strictEqual(opened[1].cwd, dir);
  // সেই একই আর্গুমেন্ট দিয়ে সত্যিই চলে কিনা
  const oddName = path.join(dir, "a & b”.jn");
  fs.writeFileSync(oddName, "দেখাও('টার্মিনাল ঠিক')\n", "utf8");
  await commands["josna.runInTerminal"]({ fsPath: oddName });
  const t = require("child_process").spawnSync(opened[2].shellPath, opened[2].shellArgs, {
    cwd: path.resolve(__dirname, "..", "..", ".."), input: "\n", encoding: "utf8",
    env: Object.assign({}, process.env, opened[2].env, { PYTHONPATH: path.resolve(__dirname, "..", "..", "..") }),
  });
  assert.ok(t.stdout.includes("টার্মিনাল ঠিক"), t.stdout + t.stderr);

  // ভুল-পরীক্ষক খোলা প্রকল্পের ফোল্ডারে চলে না (সেখানকার josna.py চলে যেত)
  assert.ok(!ext.checkServerInfo().cwd.startsWith(dir));

  assert.ok(ext.TERMINAL_SETTINGS["terminal.integrated.gpuAcceleration"] === "off");

  // ওয়েবসাইটের (খেলার মাঠ) স্ক্রিপ্টে যেন বাক্যগঠনের ভুল না থাকে
  const sitePath = path.resolve(__dirname, "..", "..", "..", "docs", "site-body.html");
  if (fs.existsSync(sitePath)) {
    const site = fs.readFileSync(sitePath, "utf8");
    const scripts = [...site.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
    assert.ok(scripts.length >= 1, "খেলার মাঠের স্ক্রিপ্ট থাকার কথা");
    scripts.forEach((s) => assert.doesNotThrow(() => new Function(s), "খেলার মাঠের স্ক্রিপ্ট বৈধ জাভাস্ক্রিপ্ট হতে হবে"));
    assert.ok(site.includes("_josna_check"), "খেলার মাঠে ভুল খোঁজার ব্যবস্থা থাকার কথা");
  }
  fs.rmSync(dir, { recursive: true, force: true });
  await features.run({ fake: fakeVscode, ext });
  console.log("সব পরীক্ষা সফল ✓");
  process.exit(0);
})().catch((e) => {
  console.error("ব্যর্থ:", e);
  process.exit(1);
});
