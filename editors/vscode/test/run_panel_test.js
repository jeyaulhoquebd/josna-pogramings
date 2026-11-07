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

const fakeVscode = {
  ViewColumn: { Beside: -2, One: 1 },
  ConfigurationTarget: { Global: 1, Workspace: 2 },
  DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2, Hint: 3 },
  Position,
  Range,
  Diagnostic,
  Uri: { file: (p) => ({ fsPath: p, scheme: "file", toString: () => "file://" + p }) },
  languages: {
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
  commands: { registerCommand: (name, fn) => { commands[name] = fn; return { dispose() {} }; } },
};

const realLoad = Module._load;
Module._load = function (request, ...rest) {
  if (request === "vscode") return fakeVscode;
  return realLoad.call(this, request, ...rest);
};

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

  // টার্মিনালের ত্রুটি-বার্তায় ক্লিকযোগ্য লিঙ্ক
  const links = linkProvider.provideTerminalLinks({ line: '  ফাইল "examples\\hello.jn", লাইন ১২, মূল অংশে' });
  assert.strictEqual(links.length, 1);
  assert.strictEqual(links[0].data.line, 12);
  assert.strictEqual(links[0].data.file, "examples\\hello.jn");

  // লম্বা প্রোগ্রাম থামানো
  posted.length = 0;
  fs.writeFileSync(file, "আমদানি time\nযতক্ষণ সত্য:\n    time.sleep(০.১)\n", "utf8");
  messageHandler({ type: "rerun" });
  await new Promise((r) => setTimeout(r, 1500));
  messageHandler({ type: "stop" });
  await waitFor(() => posted.some((m) => m.type === "exit"));

  assert.ok(ext.TERMINAL_SETTINGS["terminal.integrated.gpuAcceleration"] === "off");
  fs.rmSync(dir, { recursive: true, force: true });
  console.log("সব পরীক্ষা সফল ✓");
  process.exit(0);
})().catch((e) => {
  console.error("ব্যর্থ:", e);
  process.exit(1);
});
