// সহকারী, ঠিক করে দাও, প্রজেক্ট, লিংক আর কোর্সের পরীক্ষা। run_panel_test.js থেকে চলে:
// আগে extend() নকল vscode তে বাড়তি অংশ যোগ করে, পরে run() পরীক্ষা করে।
"use strict";

const assert = require("assert");
const cp = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const EXT = path.resolve(__dirname, "..");
const REPO = path.resolve(EXT, "..", "..");
const FAKE = path.join(__dirname, "fake_python.js");

const spawned = []; // এক্সটেনশন যা যা চালিয়েছে
const realSpawn = cp.spawn;
const settings = {}; // ব্যবহারকারীর সেটিং
const workspaceSettings = {}; // খোলা ফোল্ডারের সেটিং
const seen = { info: [], warn: [], error: [], executed: [], clipboard: [], diagnostics: new Map() };
const answers = {}; // পরের ডায়ালগে কী বাছা হবে
const views = {};
const disposable = () => ({ dispose() {} });

class CodeAction {
  constructor(title, kind) { this.title = title; this.kind = kind; }
}
const QuickFix = { value: "quickfix", contains: (k) => k.value.startsWith("quickfix") };
const within = (value) => ({ value, contains: (k) => k.value === value || k.value.startsWith(value + ".") });

class CancellationTokenSource {
  constructor() {
    const listeners = [];
    this.token = {
      isCancellationRequested: false,
      onCancellationRequested: (fn) => { listeners.push(fn); return disposable(); },
    };
    this.listeners = listeners;
  }
  cancel() {
    if (this.token.isCancellationRequested) return;
    this.token.isCancellationRequested = true;
    this.listeners.forEach((fn) => fn());
  }
  dispose() {}
}

const offsetAt = (text, pos) => {
  const lines = text.split("\n");
  return lines.slice(0, pos.line).reduce((sum, l) => sum + l.length + 1, 0) + pos.character;
};
const splice = (text, range, insert) =>
  text.slice(0, offsetAt(text, range.start)) + insert + text.slice(offsetAt(text, range.end));

let docCount = 0;
function makeDoc(text, options = {}) {
  const fileName = options.fileName || path.join(os.tmpdir(), `পরীক্ষা_${++docCount}.jn`);
  const doc = {
    text, fileName,
    uri: { fsPath: fileName, toString: () => "file://" + fileName },
    languageId: options.languageId || "josna",
    isUntitled: !!options.untitled, isDirty: false, isClosed: false, version: 1,
    eol: text.includes("\r\n") ? 2 : 1,
    getText: () => doc.text,
    get lineCount() { return doc.text.split("\n").length; },
    lineAt: (i) => ({ text: doc.text.split(/\r?\n/)[i] }),
    save: async () => { doc.isDirty = false; return true; },
    change(next) { doc.text = next; doc.version++; },
  };
  return doc;
}

const at = (line, character) => ({ line, character });
// macOS এর অস্থায়ী ফোল্ডার একটা symlink: চাইল্ড প্রসেস আসল পথটা বলে
const real = (folder) => fs.realpathSync(folder);

function makeEditor(doc, anchor = at(0, 0), active = anchor) {
  const editor = {
    document: doc,
    viewColumn: 1,
    selection: { start: anchor, end: active, active, isEmpty: anchor.line === active.line && anchor.character === active.character },
    edit: async (build) => {
      build({
        insert: (pos, text) => doc.change(splice(doc.text, { start: pos, end: pos }, text)),
        replace: (range, text) => doc.change(splice(doc.text, range, text)),
      });
      return true;
    },
  };
  return editor;
}

function extend(fake) {
  cp.spawn = (command, args, options) => {
    spawned.push({ command, args: args || [], options: options || {} });
    if (command === "fake-python") return realSpawn(process.execPath, [FAKE, ...args], options);
    return realSpawn(command, args, options);
  };
  const oldConfig = fake.workspace.getConfiguration;
  fake.workspace.getConfiguration = () => {
    const base = oldConfig();
    const own = (key) => (key in workspaceSettings ? workspaceSettings[key] : settings[key]);
    return {
      get: (key, def) => (own(key) !== undefined ? own(key) : base.get(key, def)),
      inspect: (key) => ({ globalValue: settings[key], workspaceValue: workspaceSettings[key] }),
      update: base.update,
    };
  };
  Object.assign(fake, {
    CodeAction,
    CodeActionKind: { QuickFix },
    CodeActionTriggerKind: { Invoke: 1, Automatic: 2 },
    CancellationTokenSource,
    ProgressLocation: { Notification: 15 },
    env: { clipboard: { writeText: async (t) => { seen.clipboard.push(t); }, readText: async () => "" } },
  });
  Object.assign(fake.languages, {
    registerCodeActionsProvider: (selector, provider) => { views.codeActions = provider; return disposable(); },
    getDiagnostics: (uri) => seen.diagnostics.get(uri.fsPath) || [],
  });
  Object.assign(fake.window, {
    visibleTextEditors: [],
    registerWebviewViewProvider: (id, provider) => { views[id] = provider; return disposable(); },
    registerTreeDataProvider: (id, provider) => { views[id] = provider; return disposable(); },
    onDidChangeActiveTextEditor: (fn) => { views.editorChanged = fn; return disposable(); },
    showWarningMessage: async (message, ...rest) => { seen.warn.push({ message, rest }); return answers.warn; },
    showInformationMessage: async (message, ...rest) => { seen.info.push({ message, rest }); return answers.info; },
    showErrorMessage: async (message) => { seen.error.push(message); },
    setStatusBarMessage: () => disposable(),
    showTextDocument: async (doc) => {
      views.shown = doc;
      const current = fake.window.activeTextEditor;
      return current && current.document === doc ? current : makeEditor(doc);
    },
    showQuickPick: async (items) => { views.picks = items; return answers.pick && answers.pick(items); },
    showOpenDialog: async () => answers.folder && [{ fsPath: answers.folder }],
    showInputBox: async (options) => { views.input = options; return answers.name; },
    withProgress: async (options, task) => task({ report() {} }, new CancellationTokenSource().token),
  });
  Object.assign(fake.workspace, {
    isTrusted: true,
    onDidChangeWorkspaceFolders: disposable,
    onDidCreateFiles: disposable,
    onDidDeleteFiles: disposable,
    onDidGrantWorkspaceTrust: disposable,
    openTextDocument: async (what) => {
      if (typeof what === "string") return makeDoc(fs.readFileSync(what, "utf8"), { fileName: what });
      if (what.fsPath) return views.docs.get(what.fsPath) || makeDoc(fs.readFileSync(what.fsPath, "utf8"), { fileName: what.fsPath });
      return makeDoc(what.content, { untitled: true, languageId: what.language, fileName: "Untitled-1" });
    },
    applyEdit: async (edit) => {
      for (const e of edit.edits) {
        const doc = views.docs.get(e.uri.fsPath);
        doc.change(splice(doc.text, e.range, e.text));
      }
      return true;
    },
  });
  fake.commands.executeCommand = async (...call) => { seen.executed.push(call); };
  views.docs = new Map();
}

function fakeView() {
  const view = { posted: [], handler: undefined };
  view.webview = {
    options: undefined,
    html: "",
    cspSource: "vscode-resource:",
    asWebviewUri: (uri) => "vscode-resource:/" + path.basename(uri.fsPath),
    postMessage: (m) => { view.posted.push(JSON.parse(JSON.stringify(m))); return Promise.resolve(true); },
    onDidReceiveMessage: (fn) => { view.handler = fn; return disposable(); },
  };
  view.onDidDispose = () => disposable();
  view.send = (msg) => view.handler(msg);
  return view;
}

async function until(check, what, ms = 15000) {
  const start = Date.now();
  while (!check()) {
    if (Date.now() - start > ms) throw new Error("অপেক্ষা শেষ: " + what);
    await new Promise((r) => setTimeout(r, 15));
  }
}

const alive = (pid) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return false;
  }
};

async function run({ fake, ext }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "josna-feat-"));
  const logFile = path.join(dir, "calls.log");
  process.env.JOSNA_FAKE_LOG = logFile;
  const plan = (value) => { process.env.JOSNA_FAKE = JSON.stringify(value || {}); };
  const calls = () => (fs.existsSync(logFile)
    ? fs.readFileSync(logFile, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []);
  const josnaArgs = (call) => call.argv.slice(call.argv[0] === "-m" ? 2 : 1);
  const clearCalls = () => fs.rmSync(logFile, { force: true });
  plan();

  // শুধু চালু হওয়া আর ফাইল খোলায় নতুন কোনো অংশ পাইথন চালায় না
  assert.ok(!spawned.some((s) => s.args.includes("--version") || s.args.includes("ai")), "চালু হতেই পাইথন চলেছে");

  packageChecks(fake, ext);
  markdownChecks();
  lineEditChecks();

  // ── সাম্প্রতিক চালানোর ভুল "ভুল বোঝাও" এ যায় ──
  delete settings.pythonPath;
  const failing = path.join(dir, "ভাগ.jn");
  fs.writeFileSync(failing, "দেখাও(১ / ০)\n", "utf8");
  const failingDoc = makeDoc("দেখাও(১ / ০)\n", { fileName: failing });
  fake.workspace.textDocuments.push(failingDoc);
  await fake.commands.all["josna.run"]({ fsPath: failing });
  await until(() => ext._panel().lastRun.stderr.includes("শূন্য") && !ext._panel().process, "চালানোর ভুল");
  const found = ext._findError(failingDoc);
  assert.ok(found.text.includes("শূন্য দিয়ে ভাগ"), found.text);
  assert.strictEqual(found.name, "ZeroDivisionError");
  failingDoc.change("দেখাও(১ / ২)\n");
  assert.strictEqual(ext._findError(failingDoc), undefined, "কোড বদলালে পুরনো ভুল যায় না");
  fake.workspace.textDocuments.length = 0;
  // শুরুর গাইডের বোতাম: কোনো এডিটর সক্রিয় নেই, তবু খোলা .jn ফাইলটা চলে
  fake.window.visibleTextEditors = [makeEditor(makeDoc("দেখাও(১)\n", { fileName: failing }))];
  await fake.commands.all["josna.run"]();
  assert.strictEqual(ext._panel().file, failing);
  await until(() => !ext._panel().process, "গাইড থেকে চালানো");
  fake.window.visibleTextEditors = [];

  settings.pythonPath = "fake-python";
  await assistantChecks({ fake, ext, plan, calls, clearCalls, josnaArgs });
  await quickFixChecks({ fake, ext, plan, calls, clearCalls, josnaArgs });
  await projectChecks({ fake, ext, plan, calls, clearCalls, josnaArgs, dir });
  await trustChecks({ fake, ext, plan, calls, clearCalls, dir });
  launcherCheck(dir);

  ext.deactivate();
  cp.spawn = realSpawn;
  fs.rmSync(dir, { recursive: true, force: true });
  console.log("সহকারী, ঠিক করে দাও, প্রজেক্ট আর লিংকের পরীক্ষা সফল ✓");
}

function packageChecks(fake) {
  const pkg = require("../package.json");
  const c = pkg.contributes;
  assert.strictEqual(pkg.version, "1.0.0");
  assert.ok(!pkg.activationEvents.includes("*") && !pkg.activationEvents.includes("onStartupFinished"));
  const declared = c.commands.map((x) => x.command);
  for (const list of Object.values(c.menus)) {
    for (const entry of list) assert.ok(declared.includes(entry.command), "মেনুতে অঘোষিত কমান্ড: " + entry.command);
  }
  for (const name of declared) assert.ok(fake.commands.all[name], "ঘোষিত কিন্তু নিবন্ধিত নয়: " + name);
  for (const view of c.views.josna) assert.ok(views[view.id], "view এর provider নেই: " + view.id);
  const texts = c.viewsWelcome.map((w) => w.contents).concat(c.walkthroughs[0].steps.map((s) => s.description));
  for (const text of texts) {
    for (const [, name] of text.matchAll(/\(command:([\w.]+)\)/g)) {
      assert.ok(declared.includes(name) || name.startsWith("workbench."), "বোতামে অচেনা কমান্ড: " + name);
    }
  }
  assert.strictEqual(c.walkthroughs[0].steps.length, 3);
  const files = c.walkthroughs[0].steps.map((s) => s.media.markdown)
    .concat(c.viewsContainers.activitybar[0].icon);
  for (const file of files) assert.ok(fs.existsSync(path.join(EXT, file)), "ফাইল নেই: " + file);
  const ignore = fs.readFileSync(path.join(EXT, ".vscodeignore"), "utf8").split(/\r?\n/);
  assert.ok(ignore.includes("test/**"));
  assert.ok(!ignore.some((l) => /media|walkthrough|josna/.test(l)), "দরকারি ফাইল প্যাকেজ থেকে বাদ পড়ছে");
}

function markdownChecks() {
  const { splitBlocks } = require("../media/markdown.js");
  assert.deepStrictEqual(splitBlocks("ক\n```jn\nখ\n```\nগ"), [
    { type: "text", text: "ক" }, { type: "code", text: "খ", closed: true }, { type: "text", text: "গ" }]);
  // আসার মাঝখানে বন্ধ না হওয়া ব্লক
  assert.deepStrictEqual(splitBlocks("ক\r\n```jn\r\nযদি সত্য:\r\n    "), [
    { type: "text", text: "ক" }, { type: "code", text: "যদি সত্য:\n    ", closed: false }]);
  // তালিকার ভিতরের ইন্ডেন্ট করা ব্লক থেকে বাড়তি ফাঁকা বাদ
  assert.strictEqual(splitBlocks("  ```\n  কাজ ক():\n      ফেরত ১\n  ```")[0].text, "কাজ ক():\n    ফেরত ১");
  assert.deepStrictEqual(splitBlocks(""), []);
}

function lineEditChecks() {
  const { lineEdit } = require("../quickfix.js");
  const apply = (old, edit) => {
    if (!edit) return old;
    const range = { start: at(...edit.start), end: at(...edit.end) };
    return splice(old, range, edit.text);
  };
  const pool = ["ক", "খ", "", "    গ", "ঘ:"];
  let seed = 7;
  const random = (n) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
  const text = (eol) => Array.from({ length: random(6) }, () => pool[random(pool.length)]).join(eol);
  for (let i = 0; i < 3000; i++) {
    const eol = i % 2 ? "\r\n" : "\n";
    const before = text(eol);
    const after = text(eol);
    const edit = lineEdit(before, after, eol);
    assert.strictEqual(apply(before, edit), after, JSON.stringify({ before, after, edit }));
  }
  assert.deepStrictEqual(lineEdit("ক\nখ\nগ", "ক\nখখ\nগ", "\n"), { start: [1, 0], end: [1, 1], text: "খখ" });
  assert.strictEqual(lineEdit("ক\r\nখ", "ক\nখ", "\r\n"), undefined, "শুধু লাইন-শেষের তফাত কোনো বদল নয়");
}

async function assistantChecks({ fake, ext, plan, calls, clearCalls, josnaArgs }) {
  const { trimHistory } = require("../assistant.js");
  const long = Array.from({ length: 30 }, (_, i) => ({ role: i % 2 ? "assistant" : "user", text: String(i) }));
  assert.strictEqual(trimHistory(long).length, 12);
  assert.strictEqual(long[0].role, "user");
  const big = [{ role: "user", text: "ক".repeat(30000) }, { role: "assistant", text: "খ".repeat(30000) },
    { role: "user", text: "গ" }, { role: "assistant", text: "ঘ" }];
  assert.deepStrictEqual(trimHistory(big).map((m) => m.text), ["গ", "ঘ"]);

  const assistant = ext._assistant();
  const view = fakeView();
  views["josna.assistant"].resolveWebviewView(view);
  const html = view.webview.html;
  assert.ok(/default-src 'none'; style-src vscode-resource:; script-src 'nonce-[^']+'/.test(html), "কড়া CSP");
  assert.ok(!/unsafe-|https?:\/\//.test(html), "বাইরের কিছু বা unsafe নেই");
  assert.strictEqual((html.match(/<script/g) || []).length, (html.match(/<script nonce="[^"]+" src="/g) || []).length);
  assert.strictEqual(view.webview.options.localResourceRoots[0].fsPath, path.join(EXT, "media"));
  const panelScript = fs.readFileSync(path.join(EXT, "media", "assistant.js"), "utf8");
  assert.ok(!/innerHTML|insertAdjacentHTML|\beval\(/.test(panelScript));

  const last = () => assistant.messages[assistant.messages.length - 1];
  const idle = () => until(() => !assistant.current, "উত্তর শেষ");
  const aiCalls = () => calls().filter((c) => josnaArgs(c).join(" ") === "ai --json");

  clearCalls();
  view.send({ type: "ready" });
  await until(() => view.posted.some((m) => m.type === "status"), "সেবার অবস্থা");
  assert.strictEqual(assistant.status.text, "সেবা: Google Gemini (জেমিনি) · gemini-test");
  assert.deepStrictEqual(josnaArgs(calls()[1]), ["ai", "--status", "--json"]);
  assert.strictEqual(real(calls()[1].cwd), real(EXT), "খোলা প্রকল্পের ফোল্ডারে চলে না");

  // টুকরো টুকরো (অক্ষর আর লাইনের মাঝখানে কাটা) উত্তর
  const doc = makeDoc('নাম = "ক"\nদেখাও(নাম)\n');
  views.docs.set(doc.uri.fsPath, doc);
  fake.window.activeTextEditor = makeEditor(doc);
  views.editorChanged(fake.window.activeTextEditor);
  view.posted.length = 0;
  view.send({ type: "ask", text: "এটা কী করে?" });
  await idle();
  const answer = last();
  assert.strictEqual(answer.text, "ধাপে ধাপে দেখুন।\n```jn\nযদি সত্য:\n    দেখাও(\"হ্যাঁ\")\n```\nশেষ।");
  assert.ok(!answer.error && answer.by === "নকল সেবা" && !answer.pending);
  const streamed = view.posted.filter((m) => m.type === "delta").map((m) => m.text).join("");
  assert.strictEqual(streamed, answer.text, "ভাঙা অক্ষর ঠিকভাবে জোড়া লেগেছে");
  assert.deepStrictEqual(JSON.parse(aiCalls()[0].stdin), {
    mode: "ask", code: doc.getText(), error: "", question: "এটা কী করে?", name: "", messages: [],
  });

  // পরের প্রশ্নে আগের আলাপ যায়; ভুল বোঝাও এ লাল দাগের বার্তা
  seen.diagnostics.set(doc.uri.fsPath, [
    { source: "জোছনা", message: "কোলন নেই", severity: 0, range: { start: at(1, 0), end: at(1, 2) } },
    { source: "অন্য", message: "বাদ", severity: 0, range: { start: at(0, 0), end: at(0, 1) } },
  ]);
  view.send({ type: "quick", mode: "error" });
  await idle();
  const second = JSON.parse(aiCalls()[1].stdin);
  assert.strictEqual(second.mode, "error");
  assert.strictEqual(second.error, "লাইন ২: কোলন নেই");
  assert.deepStrictEqual(second.messages.map((m) => m.role), ["user", "assistant"]);
  assert.strictEqual(second.messages[0].text, "এটা কী করে?");

  // কপি আর ফাইলে বসানো: ওয়েবভিউ শুধু নম্বর পাঠায়
  await view.send({ type: "copy", id: answer.id, block: 0 });
  assert.strictEqual(seen.clipboard.pop(), 'যদি সত্য:\n    দেখাও("হ্যাঁ")');
  await view.send({ type: "copy", id: answer.id, block: 5 });
  await view.send({ type: "insert", id: 9999, block: 0 });
  await view.send({ type: "copy", code: "rm -rf" });
  assert.strictEqual(seen.clipboard.length, 0);
  assert.strictEqual(doc.version, 1);
  const target = makeDoc("কাজ ক():\n    ");
  fake.window.activeTextEditor = makeEditor(target, at(1, 4));
  await view.send({ type: "insert", id: answer.id, block: 0 });
  assert.strictEqual(target.text, "কাজ ক():\n    যদি সত্য:\n        দেখাও(\"হ্যাঁ\")", "ইন্ডেন্ট বজায় থাকে");
  assert.strictEqual(target.version, 2, "এক ধাপে (undo যোগ্য)");
  const chosen = makeDoc("পুরনো\nবাকি\n");
  fake.window.activeTextEditor = makeEditor(chosen, at(0, 0), at(0, 5));
  await view.send({ type: "insert", id: answer.id, block: 0 });
  assert.strictEqual(chosen.text, 'যদি সত্য:\n    দেখাও("হ্যাঁ")\nবাকি\n', "বাছাই করা অংশ বদলায়");

  // অচেনা বা ভাঙা বার্তা কিছু চালায় না
  const count = spawned.length;
  for (const junk of [null, 5, "ask", {}, { type: "ask" }, { type: "ask", text: 7 }, { type: "ask", text: "ক".repeat(4001) },
    { type: "quick", mode: "toString" }, { type: "quick" }, { type: "insert", id: "1", block: 0 }, { type: "exec" }]) {
    await view.send(junk);
  }
  assert.strictEqual(spawned.length, count);

  // থামাও
  plan({ ai: "hang" });
  fake.window.activeTextEditor = makeEditor(doc);
  view.send({ type: "ask", text: "লম্বা উত্তর" });
  await until(() => last().text.includes("আধখানা"), "প্রথম টুকরো");
  const pid = aiCalls().pop().pid;
  const before = aiCalls().length;
  view.send({ type: "ask", text: "আরেকটা" });
  view.send({ type: "stop" });
  await until(() => !alive(pid), "প্রসেস থামা");
  assert.ok(last().stopped && !assistant.current);
  assert.strictEqual(aiCalls().length, before, "চলার সময় আরেকটা প্রশ্ন যায় না");
  assert.strictEqual(assistant.history[assistant.history.length - 1].text, "আধখানা উত্তর ");
  assert.deepStrictEqual(view.posted.filter((m) => m.type === "busy").pop(), { type: "busy", busy: false });

  // ভুল, অর্ধেক উত্তর, বাজে আউটপুট, এআই ছাড়া উত্তর
  const askWith = async (mode) => {
    plan({ ai: mode });
    const size = assistant.history.length;
    view.send({ type: "ask", text: "প্রশ্ন " + mode });
    await idle();
    return { message: last(), added: assistant.history.length - size };
  };
  assistant.history = [];
  let got = await askWith("error");
  assert.strictEqual(got.message.error, "আজকের ফ্রি সীমা শেষ।");
  assert.strictEqual(got.added, 0);
  got = await askWith("partial");
  assert.strictEqual(got.message.text, "অর্ধেক");
  assert.ok(got.message.error.includes("পুরো আসেনি"));
  got = await askWith("garbage");
  assert.ok(got.message.error.includes("বোঝা যায়নি"), got.message.error);
  got = await askWith("local");
  assert.strictEqual(got.message.ai, false);
  assert.strictEqual(got.message.note, "চাবি দিন।");
  assert.strictEqual(got.added, 0, "স্থানীয় ব্যাখ্যা স্মৃতিতে যায় না");

  plan({ status: "garbage" });
  await assistant.refreshStatus();
  assert.ok(assistant.status.text.includes("জানা যায়নি"));
  plan({ status: { ready: false } });
  await assistant.refreshStatus();
  assert.ok(assistant.status.text.includes("চালু নেই"));

  view.send({ type: "clear" });
  assert.deepStrictEqual([assistant.messages.length, assistant.history.length], [0, 0]);

  // ফাইল না থাকলে, বা ভুল না থাকলে পাইথন চলে না
  plan();
  clearCalls();
  seen.diagnostics.clear();
  await fake.commands.all["josna.askError"]();
  assert.ok(last().text.includes("ভুল ধরা পড়েনি"));
  assert.deepStrictEqual(seen.executed.pop(), ["josna.assistant.focus"]);
  doc.isClosed = true;
  fake.window.activeTextEditor = undefined;
  await fake.commands.all["josna.askHint"]();
  assert.ok(last().text.includes(".jn ফাইল খুলুন"));
  assert.strictEqual(calls().length, 0);

  // "এআই বাছো": শুধু বুঝিয়ে বলে, চাবি চায় না
  answers.info = undefined;
  await view.send({ type: "choose" });
  assert.ok(seen.info.pop().rest[0].detail.includes("GEMINI_API_KEY"));

  // পুরনো, অনুপস্থিত জোছনা আর অনুপস্থিত পাইথন
  for (const [version, expected] of [["1.1.1", "১.২.০"], ["missing", "পাওয়া যায়নি। জোছনার নতুন সংস্করণ"]]) {
    ext._assistant().cli.reset();
    plan({ version });
    clearCalls();
    view.send({ type: "ask", text: "প্রশ্ন" });
    await idle();
    assert.ok(last().error.includes(expected) && last().error.includes("josna.pages.dev/download"), last().error);
    assert.ok(version !== "1.1.1" || last().error.includes("এখন আছে ১.১.১"), last().error);
    assert.deepStrictEqual(calls().map(josnaArgs), [["--version"]], "পুরনো জোছনায় নতুন কমান্ড চালানো হয় না");
  }
  settings.pythonPath = path.join(os.tmpdir(), "নেই-এমন-পাইথন");
  await assistant.refreshStatus();
  assert.ok(assistant.status.text.startsWith("পাইথন পাওয়া যায়নি"), assistant.status.text);
  settings.pythonPath = "fake-python";
  assistant.cli.reset();
  plan();
}

async function quickFixChecks({ fake, ext, plan, calls, clearCalls, josnaArgs }) {
  const provider = views.codeActions;
  const source = "নম্বর = ৭৫\r\nযদি নম্বর >= ৩৩\r\n    দেখাও('পাস')\r\n";
  const doc = makeDoc(source);
  views.docs.set(doc.uri.fsPath, doc);
  const diagnostic = { source: "জোছনা", message: "কোলন নেই", range: { start: at(1, 0), end: at(1, 5) } };
  const invoke = (triggerKind, extra = {}, token = new CancellationTokenSource().token) =>
    provider.provideCodeActions(doc, diagnostic.range,
      Object.assign({ diagnostics: [diagnostic], triggerKind }, extra), token);
  const fixCalls = () => calls().filter((c) => josnaArgs(c)[0] === "fix");
  ext._quickFix().reset();
  ext._assistant().cli.reset();
  plan();
  clearCalls();

  assert.strictEqual(await invoke(1, { diagnostics: [] }), undefined);
  assert.strictEqual(await invoke(1, { diagnostics: [{ source: "অন্য" }] }), undefined);
  assert.strictEqual(await invoke(1, { only: within("source") }), undefined);
  // VS Code নিজে থেকে জিজ্ঞেস করলে পাইথন চলে না, শুধু "খোঁজো"
  const auto = await invoke(2);
  assert.deepStrictEqual(auto.map((a) => a.title), ["ঠিক করে দাও: সমাধান খোঁজো"]);
  assert.strictEqual(auto[0].command.command, "josna.findFix");
  assert.strictEqual(calls().length, 0);

  // ব্যবহারকারী চাইলে: আসল সমাধান
  const [first, second] = await Promise.all([invoke(1), invoke(1, { only: within("quickfix") })]);
  assert.strictEqual(fixCalls().length, 1, "একসাথে দুবার চাইলেও পাইথন একবার");
  assert.deepStrictEqual(josnaArgs(fixCalls()[0]), ["fix", "--json", "--stdin", doc.uri.fsPath, "--line", "2"]);
  assert.strictEqual(fixCalls()[0].stdin, source);
  assert.deepStrictEqual(first.map((a) => a.title), ["ঠিক করে দাও: কোলন বসাও", "ঠিক করে দাও: গণিত আমদানি করো"]);
  assert.deepStrictEqual(first.map((a) => a.isPreferred), [true, false], "নিশ্চিত হলেই preferred");
  assert.strictEqual(second.length, 2);
  const [change] = first[0].edit.edits;
  assert.deepStrictEqual([change.range.start.line, change.range.end.line], [1, 1], "শুধু বদলানো লাইন");
  assert.strictEqual(splice(source, change.range, change.text), source.replace("৩৩", "৩৩:"), "CRLF বজায় থাকে");
  const added = first[1].edit.edits[0];
  assert.strictEqual(splice(source, added.range, added.text), "আমদানি গণিত\r\n" + source);
  // একই সংস্করণে আর চলে না, নিজে থেকে জিজ্ঞেস করলেও আসল সমাধান
  assert.strictEqual((await invoke(2)).length, 2);
  assert.strictEqual(fixCalls().length, 1);

  // বাল্বের "খোঁজো": আগে-পরে দেখিয়ে বাছা, তারপর বদল
  answers.pick = (items) => items[0];
  await fake.commands.all["josna.findFix"](doc.uri, 2);
  assert.ok(views.picks[0].detail.includes("আগে: যদি নম্বর >= ৩৩") && views.picks[0].detail.includes("৩৩:"));
  assert.ok(views.picks[1].description.includes("লাইন ১") && views.picks[1].description.includes("নিশ্চিত নয়"));
  assert.strictEqual(doc.text, source.replace("৩৩", "৩৩:"));
  assert.strictEqual(fixCalls().length, 1, "জানা সমাধান আবার খোঁজে না");

  // লেখা বদলালে নতুন করে; সরে গেলে থামানো
  plan({ fix: "hang" });
  const source2 = new CancellationTokenSource();
  const waiting = invoke(1, {}, source2.token);
  await until(() => fixCalls().length === 2, "দ্বিতীয় অনুরোধ");
  source2.cancel();
  assert.strictEqual(await waiting, undefined);
  await until(() => !alive(fixCalls()[1].pid), "বাতিল করলে প্রসেস থামে");
  // থামার আগেই বাতিল হলে পাইথন চালুই হয় না (debounce)
  const source3 = new CancellationTokenSource();
  const dropped = invoke(1, {}, source3.token);
  source3.cancel();
  assert.strictEqual(await dropped, undefined);
  assert.strictEqual(fixCalls().length, 2);

  plan({ fix: "garbage" });
  assert.strictEqual(await invoke(1), undefined);
  plan({ fix: "empty" });
  doc.change(source);
  assert.deepStrictEqual(await invoke(1), []);
  assert.deepStrictEqual(await invoke(2), [], "সমাধান নেই জানা থাকলে বাল্ব নয়");
  await fake.commands.all["josna.findFix"](doc.uri, 2);
  assert.ok(seen.info.pop().message.includes("নিরাপদ সমাধান পাওয়া যায়নি"));

  // পুরনো জোছনা: একবারই জানানো
  ext._quickFix().reset();
  ext._assistant().cli.reset();
  plan({ version: "1.1.1" });
  seen.warn.length = 0;
  assert.strictEqual(await invoke(1), undefined);
  assert.strictEqual(await invoke(1), undefined);
  assert.strictEqual(seen.warn.length, 1);
  assert.ok(seen.warn[0].message.includes("josna.pages.dev/download"));
  // নিজে "খোঁজো" চাপলে প্রতিবারই কারণ বলা হয়
  await fake.commands.all["josna.findFix"](doc.uri, 2);
  assert.ok(seen.warn.length === 2 && seen.warn[1].message.includes("josna.pages.dev/download"));
  ext._quickFix().reset();
  seen.warn.length = 0;
  await fake.commands.all["josna.findFix"](doc.uri, 2);
  assert.strictEqual(seen.warn.length, 1, "প্রথমবারেই দুটো বার্তা নয়");
  ext._assistant().cli.reset();
  ext._quickFix().reset();
  plan();
}

async function projectChecks({ fake, ext, plan, calls, clearCalls, josnaArgs, dir }) {
  const { nameProblem, MISTAKE } = require("../projects.js");
  for (const bad of ["", " ", "ক/খ", "ক\\খ", "..", "-x", ".git", "a:b", "ক ", "ক."]) assert.ok(nameProblem(dir, bad), bad);
  assert.strictEqual(nameProblem(dir, "আমার দোকান"), undefined);
  const commands = fake.commands.all;
  const parent = path.join(dir, "প্রজেক্টগুলো");
  fs.mkdirSync(parent);

  // নমুনা থেকে নতুন প্রজেক্ট
  clearCalls();
  views.shown = undefined;
  answers.pick = (items) => items.find((i) => i.id === "চ্যাটবট");
  answers.folder = parent;
  answers.name = "আমার_বট";
  await commands["josna.newProject"]();
  assert.deepStrictEqual(views.picks.map((i) => i.id), ["", "চ্যাটবট", "খেলা"]);
  assert.strictEqual(views.picks[1].description, "লাগবে: ফ্রি চাবি");
  const created = calls().pop();
  assert.strictEqual(created.argv[0], path.join(EXT, "josna_run.py"), "ফোল্ডারের josna.py যেন না চলে");
  assert.deepStrictEqual(josnaArgs(created), ["new", "আমার_বট", "--নমুনা", "চ্যাটবট"]);
  assert.strictEqual(real(created.cwd), real(parent));
  assert.strictEqual(views.shown.fileName, path.join(parent, "আমার_বট", "main.jn"));
  // আগের নাম আর নেওয়া যায় না; বাতিল করলে কিছু হয় না
  assert.ok(views.input.validateInput("আমার_বট"));
  clearCalls();
  await commands["josna.newProject"]();
  answers.pick = () => undefined;
  await commands["josna.newProject"]();
  assert.ok(!calls().some((c) => josnaArgs(c)[0] === "new" && josnaArgs(c)[1] !== "--list"));
  answers.pick = (items) => items[0];
  answers.name = "খালি";
  plan({ new: "fail" });
  seen.error.length = 0;
  await commands["josna.newProject"]();
  assert.deepStrictEqual(seen.error, ["ত্রুটি: নমুনাটি পাওয়া যায়নি।"]);
  assert.deepStrictEqual(josnaArgs(calls().pop()), ["new", "খালি"]);
  plan();

  // লিংক: আগে সতর্কবার্তা, রাজি হলে কপি
  const file = path.join(dir, "ভাগ করুন.jn");
  fs.writeFileSync(file, "দেখাও(১)\n", "utf8");
  clearCalls();
  seen.warn.length = 0;
  seen.clipboard.length = 0;
  answers.warn = undefined;
  await commands["josna.shareLink"]({ fsPath: file });
  assert.strictEqual(seen.warn[0].message, "কোডটা লিংকের ভিতরেই থাকে।");
  assert.strictEqual(seen.warn[0].rest[0].modal, true);
  assert.strictEqual(seen.clipboard.length, 0, "রাজি না হলে কপি নয়");
  assert.deepStrictEqual(josnaArgs(calls().pop()), ["share", file, "--json"]);
  answers.warn = "লিংক কপি করো";
  await commands["josna.shareLink"]({ fsPath: file });
  assert.deepStrictEqual(seen.clipboard, ["https://josna.pages.dev/playground.html#jn1=abc"]);
  for (const [share, expected] of [["refuse", "API চাবি"], ["text", "অনেক বড়"], ["bad", "বানানো যায়নি"]]) {
    plan({ share });
    seen.error.length = 0;
    await commands["josna.shareLink"]({ fsPath: file });
    assert.ok(seen.error[0].includes(expected), seen.error[0]);
    assert.strictEqual(seen.clipboard.length, 1);
  }
  plan();
  clearCalls();
  fake.window.activeTextEditor = makeEditor(makeDoc("ক", { untitled: true }));
  await commands["josna.shareLink"]();
  assert.strictEqual(calls().length, 0, "সেভ না করা ফাইলের লিংক হয় না");
  fake.window.activeTextEditor = undefined;

  // পাঠ ও কোর্স
  const terminals = [];
  fake.window.createTerminal = (o) => { terminals.push(o); return { show() {} }; };
  fake.workspace.workspaceFolders = [{ uri: { fsPath: parent, scheme: "file" } }];
  await commands["josna.openCourse"]();
  assert.deepStrictEqual(terminals[0].shellArgs.slice(-4), ["-m", "josna", "ide", parent]);
  assert.strictEqual(terminals[0].cwd, EXT);
  assert.strictEqual(terminals[0].shellPath, "fake-python");
  fake.workspace.isTrusted = false;
  await commands["josna.openCourse"]();
  assert.deepStrictEqual(terminals[1].shellArgs.slice(-3), ["-m", "josna", "ide"]);
  fake.workspace.isTrusted = true;

  // নতুন ফাইল: আগেরটা কখনো মোছে না
  await commands["josna.newFile"]();
  assert.strictEqual(views.shown.fileName, path.join(parent, "প্রথম.jn"));
  fs.writeFileSync(path.join(parent, "প্রথম.jn"), "আমার কোড", "utf8");
  await commands["josna.newFile"]();
  assert.strictEqual(views.shown.fileName, path.join(parent, "প্রথম_২.jn"));
  assert.strictEqual(fs.readFileSync(path.join(parent, "প্রথম.jn"), "utf8"), "আমার কোড");
  fake.workspace.workspaceFolders = undefined;
  await commands["josna.newFile"]();
  assert.ok(views.shown.isUntitled);

  // "ভুল ঠিক করুন" ধাপের কোডে সত্যিই একটা কোলনের ভুল আছে
  await commands["josna.practiceMistake"]();
  assert.strictEqual(views.shown.getText(), MISTAKE);
  const mistake = path.join(dir, "অভ্যাস.jn");
  fs.writeFileSync(mistake, MISTAKE, "utf8");
  const report = cp.spawnSync(process.platform === "win32" ? "python" : "python3", ["-m", "josna", "check", mistake], {
    cwd: REPO, encoding: "utf8", env: Object.assign({}, process.env, { PYTHONPATH: REPO, PYTHONIOENCODING: "utf-8" }),
  });
  assert.ok(report.status !== 0 && (report.stdout + report.stderr).includes("কোলন"), report.stdout + report.stderr);
}

async function trustChecks({ fake, ext, plan, calls, clearCalls, dir }) {
  // অবিশ্বস্ত ফোল্ডারের সেটিং থেকে পাইথনের পথ নেওয়া হয় না
  plan();
  workspaceSettings.pythonPath = path.join(dir, "evil-python");
  workspaceSettings.extraPythonPath = dir;
  fake.workspace.isTrusted = false;
  ext._assistant().cli.reset();
  clearCalls();
  spawned.length = 0;
  await ext._assistant().refreshStatus();
  assert.ok(spawned.length >= 2 && spawned.every((s) => s.command !== workspaceSettings.pythonPath), "ফোল্ডারের পাইথন চলেছে");
  assert.ok(spawned.filter((s) => s.command === "fake-python").every((s) => !String(s.options.env.PYTHONPATH).includes(dir)));
  assert.strictEqual(calls().length, 2);
  fake.workspace.isTrusted = true;
  delete workspaceSettings.pythonPath;
  delete workspaceSettings.extraPythonPath;
  const pkg = require("../package.json");
  assert.strictEqual(pkg.capabilities.untrustedWorkspaces.supported, "limited");
  assert.deepStrictEqual(pkg.capabilities.untrustedWorkspaces.restrictedConfigurations,
    ["josna.pythonPath", "josna.extraPythonPath"]);
}

/** আসল পাইথন দিয়ে: ফোল্ডারে josna.py থাকলেও josna_run.py আসল জোছনাই চালায় */
function launcherCheck(dir) {
  const folder = path.join(dir, "ফাঁদ");
  fs.mkdirSync(folder);
  fs.writeFileSync(path.join(folder, "josna.py"), "open('ran.txt', 'w').write('x')\n", "utf8");
  const result = cp.spawnSync(process.platform === "win32" ? "python" : "python3", [path.join(EXT, "josna_run.py"), "--version"], {
    cwd: folder, encoding: "utf8", env: Object.assign({}, process.env, { PYTHONPATH: REPO, PYTHONIOENCODING: "utf-8" }),
  });
  assert.strictEqual(result.status, 0, result.stderr);
  assert.ok(/জোছনা \d+\.\d+\.\d+/.test(result.stdout), result.stdout);
  assert.ok(!fs.existsSync(path.join(folder, "ran.txt")), "ফোল্ডারের josna.py চলে গেছে");
}

module.exports = { extend, run };
