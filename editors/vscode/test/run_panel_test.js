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

const fakeVscode = {
  ViewColumn: { Beside: -2 },
  ConfigurationTarget: { Global: 1, Workspace: 2 },
  Uri: { file: (p) => ({ fsPath: p }) },
  workspace: {
    textDocuments: [],
    getWorkspaceFolder: () => undefined,
    getConfiguration: () => ({
      get: (key, def) => (key === "extraPythonPath" ? path.resolve(__dirname, "..", "..", "..") : def),
      update: async () => {},
    }),
  },
  window: {
    activeTextEditor: undefined,
    terminals: [],
    showWarningMessage: (m) => console.log("WARN:", m),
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
  assert.notStrictEqual(posted.find((m) => m.type === "exit").code, 0);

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
