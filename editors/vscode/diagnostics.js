// জোছনা: টাইপ করার সাথে সাথে ভুল খোঁজা (লাল ঢেউ-দাগ), আর চালানোর সময়ের ত্রুটি দেখানো।
//
// একটি পাইথন প্রসেস (`python -m josna check --serve`) চালু রাখা হয়।
// প্রতিবার লেখা বদলালে (একটু থেমে) পুরো ফাইলটি JSON লাইনে পাঠানো হয়, আর
// উত্তরে আসে লাইন-কলামসহ সমস্যার তালিকা। এতে প্রতিবার পাইথন চালু করার সময় লাগে না।

"use strict";

const vscode = require("vscode");
const cp = require("child_process");
const path = require("path");

const SOURCE = "জোছনা";
const DEBOUNCE_MS = 350;
const MAX_RESTARTS = 3;
const REQUEST_TIMEOUT = 60000; // মিলিসেকেন্ড; প্রথমবার বড় লাইব্রেরি পড়তে সময় লাগে

class CheckServer {
  /**
   * @param {() => {command: string, args: string[], env: object, cwd?: string}} spawnInfo
   * @param {(msg: string) => void} onFatal
   */
  constructor(spawnInfo, onFatal) {
    this.spawnInfo = spawnInfo;
    this.onFatal = onFatal;
    this.proc = undefined;
    this.pending = new Map();
    this.nextId = 1;
    this.buffer = "";
    this.stderr = "";
    this.restarts = 0;
    this.dead = false;
  }

  ensure() {
    if (this.proc || this.dead) return !this.dead;
    const info = this.spawnInfo();
    let proc;
    try {
      proc = cp.spawn(info.command, info.args, { env: info.env, cwd: info.cwd, windowsHide: true });
    } catch (e) {
      this.fail(`পাইথন চালু করা যায়নি (${info.command}): ${e.message}`);
      return false;
    }
    this.proc = proc;
    this.buffer = "";
    this.stderr = "";
    proc.stdout.setEncoding("utf8");
    proc.stderr.setEncoding("utf8");
    proc.stdout.on("data", (chunk) => this.onData(chunk));
    proc.stderr.on("data", (chunk) => {
      this.stderr = (this.stderr + chunk).slice(-4000);
    });
    proc.on("error", (err) => {
      this.proc = undefined;
      this.fail(`পাইথন পাওয়া যায়নি (${info.command}): ${err.message}`);
    });
    proc.on("exit", () => {
      if (this.proc !== proc) return;
      this.proc = undefined;
      this.rejectAll();
      if (this.stderr.includes("No module named josna")) {
        this.fail("josna প্যাকেজ পাওয়া যায়নি");
      } else if (++this.restarts > MAX_RESTARTS) {
        this.fail("ভুল-পরীক্ষক বারবার বন্ধ হয়ে যাচ্ছে:\n" + this.stderr.trim());
      }
    });
    return true;
  }

  fail(message) {
    if (this.dead) return;
    this.dead = true;
    this.rejectAll();
    this.onFatal(message);
  }

  rejectAll() {
    for (const { reject } of this.pending.values()) reject(new Error("পরীক্ষক বন্ধ"));
    this.pending.clear();
  }

  onData(chunk) {
    this.buffer += chunk;
    let nl;
    while ((nl = this.buffer.indexOf("\n")) >= 0) {
      const line = this.buffer.slice(0, nl).trim();
      this.buffer = this.buffer.slice(nl + 1);
      if (!line) continue;
      let reply;
      try {
        reply = JSON.parse(line);
      } catch (e) {
        continue;
      }
      if (!reply || typeof reply !== "object") continue; // JSON, কিন্তু আমাদের উত্তর নয় (যেমন null)
      const waiter = this.pending.get(reply.id);
      if (!waiter) continue;
      this.pending.delete(reply.id);
      if (reply.error) waiter.reject(new Error(reply.error));
      else waiter.resolve(reply);
    }
  }

  /**
   * যেকোনো অনুরোধ পাঠাও (op: check, complete, resolve, signature, hover)।
   * @returns {Promise<object>} পুরো উত্তর
   */
  request(payload) {
    if (!this.ensure()) return Promise.resolve(undefined);
    const id = this.nextId++;
    return new Promise((res, rej) => {
      // উত্তর না এলে চিরকাল অপেক্ষা নয় (পরীক্ষক চলছে, কিন্তু সাড়া নেই)
      const timer = setTimeout(() => {
        if (this.pending.delete(id)) rej(new Error("পরীক্ষক সাড়া দেয়নি"));
      }, REQUEST_TIMEOUT);
      if (timer.unref) timer.unref();
      const resolve = (value) => { clearTimeout(timer); res(value); };
      const reject = (error) => { clearTimeout(timer); rej(error); };
      this.pending.set(id, { resolve, reject });
      try {
        this.proc.stdin.write(JSON.stringify(Object.assign({ id }, payload)) + "\n");
      } catch (e) {
        this.pending.delete(id);
        reject(e);
      }
    });
  }

  /** @returns {Promise<Array<object>>} */
  async check(filePath, source) {
    const reply = await this.request({ op: "check", path: filePath, source });
    return (reply && reply.problems) || [];
  }

  reset() {
    this.dispose();
    this.dead = false;
    this.restarts = 0;
  }

  dispose() {
    const proc = this.proc;
    this.proc = undefined;
    this.rejectAll();
    if (proc) {
      try {
        proc.stdin.end();
        proc.kill();
      } catch (e) {
        /* আগেই বন্ধ */
      }
    }
  }
}

function severityFor(problem, cfg) {
  if (problem.severity === "error") return vscode.DiagnosticSeverity.Error;
  const level = cfg.get("diagnostics.undefinedNames", "error");
  if (level === "off") return undefined;
  if (level === "warning") return vscode.DiagnosticSeverity.Warning;
  if (level === "information") return vscode.DiagnosticSeverity.Information;
  return vscode.DiagnosticSeverity.Error;
}

function toDiagnostics(problems, doc, cfg) {
  const out = [];
  for (const p of problems) {
    const severity = severityFor(p, cfg);
    if (severity === undefined) continue;
    const line = Math.max(0, Math.min((p.line || 1) - 1, doc.lineCount - 1));
    const endLine = Math.max(line, Math.min((p.end_line || p.line || 1) - 1, doc.lineCount - 1));
    const text = doc.lineAt(line).text;
    let col = Math.max(0, Math.min(p.col || 0, text.length));
    let endCol = p.end_col || 0;
    if (endLine === line && endCol <= col) {
      // শুধু অবস্থান জানা — পুরো শব্দ বা লাইনটি দাগাও
      const word = doc.getWordRangeAtPosition(new vscode.Position(line, col));
      endCol = word ? word.end.character : Math.max(col + 1, text.trimEnd().length);
    }
    const range = new vscode.Range(line, col, endLine, endCol);
    const diag = new vscode.Diagnostic(range, p.message, severity);
    diag.source = SOURCE;
    if (p.code) diag.code = p.code;
    out.push(diag);
  }
  return out;
}

/**
 * VS Code এ সরাসরি ভুল দেখানোর ব্যবস্থা চালু করে।
 * @param {vscode.ExtensionContext} context
 * @param {() => object} spawnInfo
 */
function activateDiagnostics(context, spawnInfo) {
  const collection = vscode.languages.createDiagnosticCollection("josna");
  const runtime = vscode.languages.createDiagnosticCollection("josna-runtime");
  const timers = new Map();
  let warned = false;

  const cfg = () => vscode.workspace.getConfiguration("josna");
  const enabled = () => cfg().get("diagnostics.enabled", true);

  const server = new CheckServer(spawnInfo, (message) => {
    if (warned) return;
    warned = true;
    const fix = "সমাধান দেখাও";
    vscode.window
      .showWarningMessage(
        `জোছনা: টাইপ করার সময় ভুল খোঁজা যাচ্ছে না। ${message}। ` +
          "জোছনার ফোল্ডারে `pip install -e .` চালান, অথবা সেটিং-এ josna.pythonPath / josna.extraPythonPath ঠিক করুন।",
        fix
      )
      .then((choice) => {
        if (choice === fix) vscode.commands.executeCommand("workbench.action.openSettings", "josna");
      });
  });

  const isJosna = (doc) => doc && doc.languageId === "josna" && doc.uri.scheme !== "output";

  async function check(doc) {
    if (!isJosna(doc) || !enabled()) return;
    const version = doc.version;
    const filePath = doc.isUntitled ? "<জোছনা>" : doc.uri.fsPath;
    let problems;
    try {
      problems = await server.check(filePath, doc.getText());
    } catch (e) {
      return; // পরীক্ষক আবার চালু হবে, পরের পরিবর্তনে আবার চেষ্টা
    }
    if (doc.isClosed || doc.version !== version) return; // এর মধ্যে লেখা বদলেছে
    collection.set(doc.uri, toDiagnostics(problems, doc, cfg()));
  }

  function schedule(doc, delay = DEBOUNCE_MS) {
    if (!isJosna(doc)) return;
    const key = doc.uri.toString();
    clearTimeout(timers.get(key));
    timers.set(key, setTimeout(() => {
      timers.delete(key);
      check(doc);
    }, delay));
  }

  function recheckAll() {
    collection.clear();
    if (!enabled()) return;
    for (const doc of vscode.workspace.textDocuments) schedule(doc, 0);
  }

  context.subscriptions.push(
    collection,
    runtime,
    { dispose: () => server.dispose() },
    vscode.workspace.onDidOpenTextDocument((doc) => schedule(doc, 0)),
    vscode.workspace.onDidChangeTextDocument((e) => {
      if (!isJosna(e.document) || e.contentChanges.length === 0) return;
      runtime.delete(e.document.uri); // কোড বদলালে পুরনো চালানোর ত্রুটি আর প্রযোজ্য নয়
      schedule(e.document);
    }),
    vscode.workspace.onDidSaveTextDocument((doc) => schedule(doc, 0)),
    vscode.workspace.onDidCloseTextDocument((doc) => {
      collection.delete(doc.uri);
      runtime.delete(doc.uri);
    }),
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (e.affectsConfiguration("josna")) {
        if (e.affectsConfiguration("josna.pythonPath") || e.affectsConfiguration("josna.extraPythonPath")) {
          server.reset();
          warned = false;
        }
        recheckAll();
      }
    })
  );
  recheckAll();

  return {
    server,
    collection,
    /** চালানোর সময়ের ত্রুটি (JOSNA_ERROR_FILE থেকে) এডিটরে লাল দাগ হিসেবে দেখাও */
    showRuntimeError(loc) {
      if (!loc || !loc.path || loc.path.startsWith("<")) return;
      const uri = vscode.Uri.file(loc.path);
      const line = Math.max(0, (loc.line || 1) - 1);
      const end = loc.end_col > loc.col ? loc.end_col : (loc.col || 0) + 1;
      const diag = new vscode.Diagnostic(
        new vscode.Range(line, loc.col || 0, line, end),
        loc.message || "চালানোর সময় ত্রুটি",
        vscode.DiagnosticSeverity.Error
      );
      diag.source = SOURCE + " (চালানোর সময়)";
      diag.code = "runtime";
      runtime.set(uri, [diag]);
    },
    clearRuntime() {
      runtime.clear();
    },
  };
}

/** টার্মিনালে `ফাইল "x.jn", লাইন ৫` লেখায় ক্লিক করলে ফাইলের সেই লাইনে নিয়ে যায়। */
const LOCATION_RE = /ফাইল "([^"]+?\.jn)", লাইন ([০-৯0-9]+)/g;
const BN_DIGITS = "০১২৩৪৫৬৭৮৯";

function parseNumber(text) {
  return Number(String(text).replace(/[০-৯]/g, (d) => String(BN_DIGITS.indexOf(d))));
}

function findLocations(lineText) {
  const found = [];
  LOCATION_RE.lastIndex = 0;
  let m;
  while ((m = LOCATION_RE.exec(lineText))) {
    found.push({ startIndex: m.index, length: m[0].length, file: m[1], line: parseNumber(m[2]) });
  }
  return found;
}

async function openLocation(file, line, col = 0) {
  let target = file;
  if (!path.isAbsolute(target)) {
    const folders = vscode.workspace.workspaceFolders || [];
    const base = folders.length ? folders[0].uri.fsPath : process.cwd();
    target = path.join(base, target);
  }
  const doc = await vscode.workspace.openTextDocument(vscode.Uri.file(target));
  const pos = new vscode.Position(Math.max(0, line - 1), Math.max(0, col));
  await vscode.window.showTextDocument(doc, {
    selection: new vscode.Range(pos, pos),
    viewColumn: vscode.ViewColumn.One,
  });
}

function registerTerminalLinks(context) {
  if (!vscode.window.registerTerminalLinkProvider) return;
  context.subscriptions.push(
    vscode.window.registerTerminalLinkProvider({
      provideTerminalLinks(ctx) {
        return findLocations(ctx.line).map((loc) => ({
          startIndex: loc.startIndex,
          length: loc.length,
          tooltip: "ফাইলের এই লাইনে যাও",
          data: loc,
        }));
      },
      handleTerminalLink(link) {
        return openLocation(link.data.file, link.data.line);
      },
    })
  );
}

module.exports = {
  CheckServer,
  activateDiagnostics,
  registerTerminalLinks,
  findLocations,
  openLocation,
  toDiagnostics,
};
