// জোছনা VS Code এক্সটেনশন
//
// টার্মিনাল (xterm.js) প্রতিটি অক্ষর আলাদা ঘরে আঁকে, তাই বাংলা যুক্তাক্ষর ভেঙে যায়।
// এই এক্সটেনশন জোছনা প্রোগ্রাম চালিয়ে তার আউটপুট দেখায় একটি ওয়েবভিউ প্যানেলে।
// সেখানে ব্রাউজার ইঞ্জিন বাংলা আঁকে, ফলে লেখা এডিটরের মতোই নিখুঁত দেখায়।
// প্যানেলের নিচের বাক্সে লিখে ইনপুট() এর উত্তর দেওয়া যায়।

"use strict";

const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { activateDiagnostics, registerTerminalLinks, openLocation } = require("./diagnostics");
const { activateIntellisense } = require("./intellisense");
const { activateTools } = require("./tools");
const { runInProgramTerminal } = require("./terminal");
const { createCli, bn } = require("./josnaCli");
const { activateAssistant, josnaEditor } = require("./assistant");
const { activateQuickFix } = require("./quickfix");
const { activateProjects } = require("./projects");

const RICH_START = "\u001eJOSNA:";
const RICH_END = "\u001f";
const BANGLA_FONTS ="'Nirmala UI', 'Noto Sans Bengali', 'Kalpurush', 'SolaimanLipi', 'Vrinda', sans-serif";

/** @type {JosnaRunPanel | undefined} */
let panel;
/** @type {ReturnType<typeof activateDiagnostics> | undefined} */
let diagnostics;
let tools;
let cli;
let assistant;
let quickFix;

function config() {
  return vscode.workspace.getConfiguration("josna");
}

/** অবিশ্বস্ত ফোল্ডারে সেই ফোল্ডারের নিজের মান নয় — VS Code ও এটা করে, তবু এখানেও নিশ্চিত করা */
function trustedSetting(key) {
  if (vscode.workspace.isTrusted !== false) return config().get(key);
  const found = config().inspect(key);
  return found && found.globalValue;
}

function pythonCommand() {
  const configured = trustedSetting("pythonPath");
  if (configured) return configured;
  return process.platform === "win32" ? "python" : "python3";
}

/** জোছনার জন্য বাড়তি পরিবেশ-চলক: UTF-8, সাথে সাথে আউটপুট, আর দরকার হলে PYTHONPATH */
function josnaVars(extra) {
  const vars = Object.assign({
    PYTHONIOENCODING: "utf-8",
    PYTHONUNBUFFERED: "1", // আউটপুট সাথে সাথে আসুক
  }, extra || {});
  const extraPath = trustedSetting("extraPythonPath");
  if (extraPath) {
    // ফাঁকা অংশ রাখা যাবে না: PYTHONPATH এ ফাঁকা মানে "এখনকার ফোল্ডার" — খোলা প্রকল্পের .py চলে যেত
    vars.PYTHONPATH = [extraPath, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter);
  }
  return vars;
}

function josnaEnv(extra) {
  return Object.assign({}, process.env, josnaVars(extra));
}

function checkServerInfo() {
  return {
    command: pythonCommand(),
    args: ["-m", "josna", "check", "--serve"],
    env: josnaEnv(),
    // খোলা প্রকল্পের ফোল্ডার নয়: `-m` সেই ফোল্ডারের josna.py থাকলে সেটাই চালিয়ে দিত — শুধু .jn ফাইল খুললেই
    cwd: __dirname,
  };
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

let tempDir;
/** শুধু নিজের পড়া-লেখার অস্থায়ী ফোল্ডার (সবার /tmp এ জানা নামের ফাইল নয়) */
function privateTempDir() {
  if (!tempDir || !fs.existsSync(tempDir)) tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "josna-vscode-"));
  return tempDir;
}

function readErrorFile(file) {
  try {
    if (!fs.existsSync(file)) return undefined;
    const data = JSON.parse(fs.readFileSync(file, "utf8"));
    fs.unlinkSync(file);
    return data;
  } catch (e) {
    return undefined;
  }
}

function nonce() {
  let text = "";
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  for (let i = 0; i < 32; i++) text += chars.charAt(Math.floor(Math.random() * chars.length));
  return text;
}

class JosnaRunPanel {
  constructor() {
    this.process = undefined;
    this.file = undefined;
    this.webview = vscode.window.createWebviewPanel(
      "josnaOutput",
      "জোছনা আউটপুট",
      { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true },
      { enableScripts: true, retainContextWhenHidden: true }
    );
    this.webview.webview.html = this.html();
    this.webview.onDidDispose(() => {
      this.stop();
      panel = undefined;
    });
    this.webview.webview.onDidReceiveMessage((msg) => this.onMessage(msg));
  }

  post(message) {
    this.webview.webview.postMessage(message);
  }

  onMessage(msg) {
    if (msg.type === "input") {
      if (this.process && this.process.stdin.writable) {
        this.process.stdin.write(msg.text + "\n");
        this.post({ type: "echo", text: msg.text + "\n" });
      }
    } else if (msg.type === "stop") {
      this.stop();
    } else if (msg.type === "rerun" && this.file) {
      this.run(this.file);
    } else if (msg.type === "saveSvg" && msg.svg) {
      this.saveSvg(msg.svg, msg.title);
    } else if (msg.type === "goto" && msg.path) {
      openLocation(msg.path, msg.line || 1, msg.col || 0);
    }
  }

  async saveSvg(svg, title) {
    const base = this.file ? path.dirname(this.file) : os.homedir();
    const name = (title || "চার্ট").replace(/[\\/:*?"<>|]/g, "_") + ".svg";
    const uri = await vscode.window.showSaveDialog({
      defaultUri: vscode.Uri.file(path.join(base, name)),
      filters: { "SVG ছবি": ["svg"], "ওয়েব পাতা": ["html"] },
    });
    if (!uri) return;
    let text = svg;
    if (uri.fsPath.toLowerCase().endsWith(".html")) {
      text = `<!doctype html><meta charset="utf-8"><title>${escapeHtml(title || "চার্ট")}</title><body style="margin:0;display:flex;justify-content:center">${svg}</body>`;
    }
    fs.writeFileSync(uri.fsPath, text, "utf8");
    vscode.window.showInformationMessage(`চার্ট রাখা হয়েছে: ${uri.fsPath}`);
  }

  /** এখনকার প্রোগ্রাম কিনা — "আবার চালাও" চাপলে আগেরটার শেষ বার্তা যেন নতুনটার ঘাড়ে না পড়ে */
  isCurrent(proc) {
    return this.latest === proc;
  }

  /** stdout থেকে টেবিল/চার্টের চিহ্ন (\x1eJOSNA:{json}\x1f) আলাদা করে প্যানেলে পাঠাও */
  onStdout(text) {
    let s = (this.pendingRich || "") + text;
    this.pendingRich = "";
    for (;;) {
      const i = s.indexOf(RICH_START);
      if (i < 0) break;
      const j = s.indexOf(RICH_END, i);
      if (j < 0) {
        if (i > 0) this.post({ type: "stdout", text: s.slice(0, i) });
        this.pendingRich = s.slice(i);
        return;
      }
      if (i > 0) this.post({ type: "stdout", text: s.slice(0, i) });
      try {
        this.post({ type: "rich", payload: JSON.parse(s.slice(i + RICH_START.length, j)) });
      } catch (e) {
        /* ভাঙা চিহ্ন — বাদ */
      }
      s = s.slice(j + 1).replace(/^\r?\n/, "");
    }
    const partial = s.lastIndexOf("\u001e");
    if (partial >= 0 && RICH_START.startsWith(s.slice(partial, partial + RICH_START.length))) {
      this.pendingRich = s.slice(partial);
      s = s.slice(0, partial);
    }
    if (s) this.post({ type: "stdout", text: s });
  }

  stop() {
    if (this.process) {
      const proc = this.process;
      this.process = undefined;
      try {
        if (process.platform === "win32") {
          cp.spawn("taskkill", ["/pid", String(proc.pid), "/T", "/F"]);
        } else {
          proc.kill();
        }
      } catch (e) {
        /* আগেই বন্ধ হয়ে গেছে */
      }
    }
  }

  run(file) {
    this.stop();
    this.file = file;
    const folder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(file));
    const cwd = folder ? folder.uri.fsPath : path.dirname(file);
    const args = ["-m", "josna"];
    if (!config().get("banglaOutput", true)) args.push("--en");
    args.push(file);

    // প্রোগ্রাম ত্রুটিতে থামলে জোছনা এই ফাইলে ত্রুটির লাইন-কলাম লিখে রাখে
    const errorFile = path.join(privateTempDir(), `josna-error-${Date.now()}.json`);
    // JOSNA_PANEL=1: টেবিল আর চার্ট প্যানেলে আসল টেবিল/ছবি হিসেবে আসবে
    const env = josnaEnv({ JOSNA_ERROR_FILE: errorFile, JOSNA_PANEL: "1" });
    this.pendingRich = "";
    if (diagnostics) diagnostics.clearRuntime();

    // সহকারীর "ভুল বোঝাও" এর জন্য: কোন কোড চালিয়ে কী ভুল এলো
    const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
    const lastRun = { file, source: doc && doc.getText(), stderr: "" };
    this.lastRun = lastRun;

    this.post({ type: "start", file: path.basename(file) });
    this.webview.reveal(undefined, true);

    let proc;
    try {
      proc = cp.spawn(pythonCommand(), args, { cwd, env });
    } catch (e) {
      this.post({ type: "stderr", text: `পাইথন চালু করা যায়নি: ${e.message}\n` });
      this.post({ type: "exit", code: -1 });
      return;
    }
    this.process = proc;
    this.latest = proc;
    proc.stdout.setEncoding("utf8");
    proc.stderr.setEncoding("utf8");
    proc.stdout.on("data", (text) => { if (this.isCurrent(proc)) this.onStdout(text); });
    proc.stderr.on("data", (text) => {
      if (!this.isCurrent(proc)) return;
      this.post({ type: "stderr", text });
      lastRun.stderr = (lastRun.stderr + text).slice(-4000);
      if (text.includes("No module named josna")) {
        this.post({
          type: "hint",
          text:
            "জোছনা প্যাকেজটি পাওয়া যায়নি। জোছনার ফোল্ডারে একবার চালান:  pip install -e .\n" +
            "অথবা সেটিং-এ josna.extraPythonPath দিয়ে জোছনার ফোল্ডারের পথ দিন।\n",
        });
      }
    });
    proc.on("error", (err) => {
      if (!this.isCurrent(proc)) return;
      this.post({
        type: "stderr",
        text: `পাইথন পাওয়া যায়নি (${pythonCommand()}): ${err.message}\nসেটিং-এ josna.pythonPath ঠিক করুন।\n`,
      });
    });
    proc.on("close", (code) => {
      if (this.process === proc) this.process = undefined;
      const loc = readErrorFile(errorFile);
      if (!this.isCurrent(proc)) return;
      if (loc && code !== 0) {
        if (diagnostics) diagnostics.showRuntimeError(loc);
        this.post({ type: "errorAt", path: loc.path, line: loc.line, col: loc.col });
      }
      this.post({ type: "exit", code });
    });
  }

  html() {
    const n = nonce();
    // সংখ্যা ছাড়া কিছু নয়: মানটা সরাসরি <style> এ বসে
    const fontSize = Math.min(72, Math.max(8, Number(config().get("outputFontSize", 16)) || 16));
    return `<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'nonce-${n}';">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
  :root { --bangla: ${BANGLA_FONTS}; }
  body {
    margin: 0; padding: 0; display: flex; flex-direction: column; height: 100vh;
    background: var(--vscode-editor-background); color: var(--vscode-editor-foreground);
    font-family: var(--bangla);
  }
  header {
    display: flex; gap: 8px; align-items: center; padding: 6px 10px;
    border-bottom: 1px solid var(--vscode-panel-border, #444);
    font-size: 13px;
  }
  header .title { flex: 1; opacity: .85; }
  button {
    font-family: var(--bangla); font-size: 13px; cursor: pointer;
    background: var(--vscode-button-secondaryBackground, #3a3d41);
    color: var(--vscode-button-secondaryForeground, #fff);
    border: none; border-radius: 3px; padding: 3px 10px;
  }
  button.primary { background: var(--vscode-button-background); color: var(--vscode-button-foreground); }
  button:disabled { opacity: .4; cursor: default; }
  #out {
    flex: 1; overflow: auto; margin: 0; padding: 10px 12px;
    font-family: var(--bangla); font-size: ${fontSize}px; line-height: 1.6;
    white-space: pre-wrap; word-break: break-word;
  }
  .stderr { color: var(--vscode-errorForeground, #f48771); }
  .echo { color: var(--vscode-textLink-foreground, #3794ff); }
  .hint { color: var(--vscode-editorWarning-foreground, #cca700); }
  .meta { opacity: .6; font-size: .85em; }
  .rich { display: block; margin: 8px 0 12px; white-space: normal; }
  .rich img { max-width: 100%; height: auto; border-radius: 10px; background: #fff;
    box-shadow: 0 1px 6px rgba(0,0,0,.25); }
  .rich .tools { margin-top: 4px; }
  table.josna { border-collapse: collapse; font-size: .92em; margin: 2px 0; }
  table.josna caption { text-align: left; opacity: .75; padding: 2px 0 6px; font-size: .9em; }
  table.josna th, table.josna td { border: 1px solid var(--vscode-panel-border, #555); padding: 3px 10px; text-align: left; }
  table.josna th { background: var(--vscode-editorWidget-background, #252526); font-weight: 600; }
  table.josna tr:nth-child(even) td { background: var(--vscode-list-hoverBackground, rgba(128,128,128,.08)); }
  .goto {
    display: inline-block; margin: 6px 0 2px; font-size: 13px;
    background: var(--vscode-inputValidation-errorBackground, #5a1d1d);
    color: var(--vscode-errorForeground, #f48771);
    border: 1px solid var(--vscode-inputValidation-errorBorder, #be1100);
  }
  form { display: flex; gap: 6px; padding: 8px 10px; border-top: 1px solid var(--vscode-panel-border, #444); }
  input {
    flex: 1; font-family: var(--bangla); font-size: ${fontSize}px; padding: 4px 8px;
    background: var(--vscode-input-background); color: var(--vscode-input-foreground);
    border: 1px solid var(--vscode-input-border, #555); border-radius: 3px;
  }
</style>
</head>
<body>
<header>
  <span class="title" id="title">জোছনা আউটপুট</span>
  <button id="rerun" class="primary" title="আবার চালাও">▶ আবার চালাও</button>
  <button id="stop" title="থামাও" disabled>■ থামাও</button>
  <button id="clear" title="পরিষ্কার করো">পরিষ্কার</button>
</header>
<pre id="out"></pre>
<form id="form">
  <input id="input" placeholder="ইনপুট() এর উত্তর এখানে লিখে Enter চাপুন" autocomplete="off" disabled>
  <button class="primary" id="send" disabled>পাঠাও</button>
</form>
<script nonce="${n}">
  const vscode = acquireVsCodeApi();
  const out = document.getElementById("out");
  const input = document.getElementById("input");
  const send = document.getElementById("send");
  const stop = document.getElementById("stop");
  const title = document.getElementById("title");
  const toBn = (s) => String(s).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  let started = 0;

  function append(text, cls) {
    const atBottom = out.scrollTop + out.clientHeight >= out.scrollHeight - 4;
    const span = document.createElement("span");
    if (cls) span.className = cls;
    span.textContent = text;
    out.appendChild(span);
    if (atBottom) out.scrollTop = out.scrollHeight;
  }
  // টেবিল আর চার্ট: সব লেখা textContent দিয়ে বসানো, তাই প্রোগ্রামের আউটপুট কোড চালাতে পারে না
  function showRich(p) {
    const box = document.createElement("div");
    box.className = "rich";
    if (p.kind === "table") {
      const table = document.createElement("table");
      table.className = "josna";
      if (p.title) { const cap = document.createElement("caption"); cap.textContent = p.title; table.appendChild(cap); }
      const head = document.createElement("tr");
      (p.columns || []).forEach((c) => { const th = document.createElement("th"); th.textContent = c; head.appendChild(th); });
      const thead = document.createElement("thead"); thead.appendChild(head); table.appendChild(thead);
      const tbody = document.createElement("tbody");
      (p.rows || []).forEach((r) => {
        const tr = document.createElement("tr");
        r.forEach((v) => { const td = document.createElement("td"); td.textContent = v; tr.appendChild(td); });
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      box.appendChild(table);
    } else if (p.kind === "svg") {
      const img = document.createElement("img");
      img.alt = p.title || "চার্ট";
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(p.svg);
      box.appendChild(img);
      const tools = document.createElement("div");
      tools.className = "tools";
      const save = document.createElement("button");
      save.textContent = "চার্টটি ফাইলে রাখো";
      save.addEventListener("click", () => vscode.postMessage({ type: "saveSvg", svg: p.svg, title: p.title || "" }));
      tools.appendChild(save);
      box.appendChild(tools);
    } else return;
    const atBottom = out.scrollTop + out.clientHeight >= out.scrollHeight - 4;
    out.appendChild(box);
    if (atBottom || p.kind === "svg") out.scrollTop = out.scrollHeight;
  }
  function running(on) {
    input.disabled = !on; send.disabled = !on; stop.disabled = !on;
    if (on) input.focus();
  }

  window.addEventListener("message", (event) => {
    const m = event.data;
    if (m.type === "start") {
      out.textContent = "";
      title.textContent = "চলছে: " + m.file;
      started = Date.now();
      running(true);
    } else if (m.type === "stdout") append(m.text);
    else if (m.type === "stderr") append(m.text, "stderr");
    else if (m.type === "echo") append(m.text, "echo");
    else if (m.type === "hint") append(m.text, "hint");
    else if (m.type === "rich") showRich(m.payload);
    else if (m.type === "errorAt") {
      const btn = document.createElement("button");
      btn.className = "goto";
      btn.textContent = "↪ ভুলের জায়গায় যাও (লাইন " + toBn(m.line) + ")";
      btn.addEventListener("click", () => vscode.postMessage({ type: "goto", path: m.path, line: m.line, col: m.col }));
      out.appendChild(btn);
      out.scrollTop = out.scrollHeight;
    }
    else if (m.type === "exit") {
      running(false);
      const secs = ((Date.now() - started) / 1000).toFixed(2);
      const ok = m.code === 0;
      title.textContent = (ok ? "শেষ হয়েছে" : "থেমেছে") + " (" + toBn(secs) + " সেকেন্ড)";
      append("\\n[প্রোগ্রাম " + (ok ? "শেষ" : "থেমেছে, কোড " + toBn(m.code === null ? "-" : m.code)) + "]\\n", "meta");
    }
  });

  document.getElementById("form").addEventListener("submit", (e) => {
    e.preventDefault();
    vscode.postMessage({ type: "input", text: input.value });
    input.value = "";
  });
  stop.addEventListener("click", () => vscode.postMessage({ type: "stop" }));
  document.getElementById("rerun").addEventListener("click", () => vscode.postMessage({ type: "rerun" }));
  document.getElementById("clear").addEventListener("click", () => { out.textContent = ""; });
</script>
</body>
</html>`;
  }
}

/**
 * ফাইলটার এখনকার ভুল: শেষ চালানোর বার্তা (কোড না বদলালে), নইলে লাল দাগগুলো।
 * @returns {{text: string, name: string} | undefined}
 */
function findError(doc) {
  const run = panel && panel.lastRun;
  const same = (text) => String(text).replace(/\r\n/g, "\n");
  if (run && run.stderr.trim() && run.file === doc.fileName && run.source !== undefined &&
      same(run.source) === same(doc.getText())) {
    const name = /\(([A-Za-z]+(?:Error|Exception))\)/.exec(run.stderr);
    return { text: run.stderr.trim(), name: name ? name[1] : "" };
  }
  const problems = vscode.languages.getDiagnostics(doc.uri)
    .filter((d) => String(d.source || "").startsWith("জোছনা"))
    .sort((a, b) => a.severity - b.severity)
    .slice(0, 10);
  if (!problems.length) return undefined;
  return { text: problems.map((d) => `লাইন ${bn(d.range.start.line + 1)}: ${d.message}`).join("\n"), name: "" };
}

async function runCurrentFile(uri) {
  let file;
  if (uri && uri.fsPath) {
    file = uri.fsPath;
  } else if (vscode.window.activeTextEditor || josnaEditor()) {
    // শুরুর গাইডের "চালাও" বোতামে চাপলে কোনো এডিটর সক্রিয় থাকে না — তখন শেষ .jn ফাইলটা
    const doc = (vscode.window.activeTextEditor || josnaEditor()).document;
    if (doc.isUntitled) {
      vscode.window.showWarningMessage("আগে ফাইলটি .jn নামে সেভ করুন।");
      return;
    }
    file = doc.fileName;
  }
  if (!file || !file.endsWith(".jn")) {
    vscode.window.showWarningMessage("একটি .jn ফাইল খুলে তারপর চালান।");
    return;
  }
  const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
  if (doc && doc.isDirty) await doc.save();
  if (!panel) panel = new JosnaRunPanel();
  panel.run(file);
}

async function runInTerminal(uri) {
  const file = uri && uri.fsPath ? uri.fsPath : vscode.window.activeTextEditor && vscode.window.activeTextEditor.document.fileName;
  if (!file || !file.endsWith(".jn")) {
    vscode.window.showWarningMessage("একটি .jn ফাইল খুলে তারপর চালান।");
    return;
  }
  const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
  if (doc && doc.isDirty) await doc.save();
  const folder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(file));
  runInProgramTerminal(pythonCommand(), ["-m", "josna", file],
    folder ? folder.uri.fsPath : path.dirname(file), josnaVars());
}

const TERMINAL_SETTINGS = {
  // DOM রেন্ডারার ব্রাউজারকে দিয়ে লেখা আঁকায়, তাই যুক্তাক্ষর অনেক ভালো দেখায়
  "terminal.integrated.gpuAcceleration": "off",
  "terminal.integrated.fontFamily": "Consolas, 'Nirmala UI', 'Noto Sans Bengali', monospace",
  "terminal.integrated.unicodeVersion": "11",
  "terminal.integrated.lineHeight": 1.3,
};

async function fixTerminal() {
  const choice = await vscode.window.showInformationMessage(
    "টার্মিনালে বাংলা ভালো দেখানোর জন্য এই সেটিংগুলো বদলাবে: GPU অ্যাক্সিলারেশন বন্ধ, " +
      "বাংলা ফন্ট (Nirmala UI), ইউনিকোড ১১ আর লাইনের উচ্চতা ১.৩। এতে টার্মিনাল অনেক ভালো দেখাবে, " +
      "তবে পুরোপুরি নিখুঁত হবে না। নিখুঁত দেখাতে \"জোছনা: চালাও\" (F5) ব্যবহার করুন।",
    { modal: true },
    "সব জায়গায় (User)",
    "শুধু এই প্রোজেক্টে"
  );
  if (!choice) return;
  const target = choice.startsWith("সব")
    ? vscode.ConfigurationTarget.Global
    : vscode.ConfigurationTarget.Workspace;
  const settings = vscode.workspace.getConfiguration();
  for (const [key, value] of Object.entries(TERMINAL_SETTINGS)) {
    await settings.update(key, value, target);
  }
  vscode.window.showInformationMessage("সেটিং বদলানো হয়েছে। পুরনো টার্মিনাল বন্ধ করে নতুন টার্মিনাল খুলুন।");
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand("josna.run", runCurrentFile),
    vscode.commands.registerCommand("josna.runInTerminal", runInTerminal),
    vscode.commands.registerCommand("josna.stop", () => panel && panel.stop()),
    vscode.commands.registerCommand("josna.fixTerminal", fixTerminal),
    vscode.commands.registerCommand("josna.showProblems", () =>
      vscode.commands.executeCommand("workbench.actions.view.problems")
    )
  );
  // টাইপ করার সাথে সাথে ভুলের নিচে লাল দাগ
  diagnostics = activateDiagnostics(context, checkServerInfo);
  // সাজেশন, প্যারামিটারের ইঙ্গিত আর বাংলা ব্যাখ্যা (একই পাইথন সার্ভার দিয়ে)
  activateIntellisense(context, diagnostics.server);
  // ডিবাগার, F12, নাম বদল, রূপরেখা, কোড সাজানো, পাইথন থেকে রূপান্তর
  tools = activateTools(context, diagnostics.server, { pythonCommand, josnaEnv, josnaVars });
  // টার্মিনালের ত্রুটি-বার্তায় ক্লিক করে ফাইলের লাইনে যাওয়া
  registerTerminalLinks(context);
  // সহকারী, দ্রুত সমাধান, নমুনা থেকে প্রজেক্ট, লিংক আর কোর্স
  cli = createCli({ pythonCommand, josnaEnv });
  assistant = activateAssistant(context, cli, findError);
  quickFix = activateQuickFix(context, cli);
  activateProjects(context, cli, { pythonCommand, josnaVars });
  const changedPython = () => {
    cli.reset();
    quickFix.reset();
    assistant.status = undefined;
    if (assistant.view) assistant.refreshStatus();
  };
  context.subscriptions.push(
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (e.affectsConfiguration("josna.pythonPath") || e.affectsConfiguration("josna.extraPythonPath")) changedPython();
    }),
    vscode.workspace.onDidGrantWorkspaceTrust(changedPython),
    { dispose: () => cli.dispose() }
  );
}

function deactivate() {
  if (panel) panel.stop();
  if (diagnostics) diagnostics.server.dispose();
  if (cli) cli.dispose();
}

module.exports = {
  activate, deactivate, TERMINAL_SETTINGS, checkServerInfo,
  _panel: () => panel, _tools: () => tools, _assistant: () => assistant, _quickFix: () => quickFix, _findError: findError,
};
