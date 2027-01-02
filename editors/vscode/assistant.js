// জোছনা সহকারী: পাশের প্যানেলে আলাপ। কাজটা করে `python -m josna ai --json`।
//
// এই এক্সটেনশন কোনো API চাবি চায় না, রাখে না, দেখেও না — চাবি থাকে জোছনার নিজের সেটিং বা পরিবেশ চলকে।
// ওয়েবভিউতে বাইরের কিছু আসে না; সব লেখা textContent দিয়ে বসে; ওয়েবভিউর বার্তা যাচাই করে নেওয়া হয়।

"use strict";

const vscode = require("vscode");
const crypto = require("crypto");
const path = require("path");
const { StringDecoder } = require("string_decoder");
const { parseJson } = require("./josnaCli");
const { splitBlocks } = require("./media/markdown");

const VIEW_ID = "josna.assistant";
const MAX_TURNS = 12; // আগের কতগুলো বার্তা সাথে যায়
const MAX_HISTORY_CHARS = 40000;
const MAX_QUESTION = 4000;
const MAX_CODE = 60000;
const MAX_ANSWER = 200000;
const MAX_SHOWN = 100; // প্যানেলে কতগুলো বার্তা রাখা হয়
const IDLE_TIMEOUT = 180000; // এতক্ষণ কিছু না এলে থামাও
const QUICK = { hint: "একটা ইঙ্গিত দাও", explain: "কোডটা বুঝিয়ে বলো", error: "ভুলটা বুঝিয়ে বলো" };

const isJosnaDoc = (doc) => !!doc && (doc.languageId === "josna" || String(doc.fileName).endsWith(".jn"));

let lastEditor; // প্যানেলে ক্লিক করলে সক্রিয় এডিটর হারাতে পারে, তাই শেষ .jn এডিটর মনে রাখা

/** এখন যে .jn ফাইল নিয়ে কাজ হচ্ছে তার এডিটর */
function josnaEditor() {
  const active = vscode.window.activeTextEditor;
  if (active && isJosnaDoc(active.document)) return active;
  if (lastEditor && !lastEditor.document.isClosed) return lastEditor;
  return (vscode.window.visibleTextEditors || []).find((e) => isJosnaDoc(e.document));
}

/** ১২টি বার্তা আর ৪০,০০০ অক্ষরের মধ্যে রাখো; পুরনো প্রশ্ন-উত্তর আগে বাদ */
function trimHistory(history) {
  const size = () => history.reduce((sum, m) => sum + m.text.length, 0);
  while (history.length && (history.length > MAX_TURNS || size() > MAX_HISTORY_CHARS)) history.splice(0, 2);
  return history;
}

class Assistant {
  /**
   * @param {ReturnType<import("./josnaCli").createCli>} cli
   * @param {(doc: object) => ({text: string, name: string} | undefined)} findError
   */
  constructor(cli, findError) {
    this.cli = cli;
    this.findError = findError;
    this.view = undefined;
    this.messages = []; // প্যানেলে যা দেখা যায়
    this.history = []; // এআই এর কাছে যা যায়
    this.current = undefined;
    this.status = undefined;
    this.nextId = 1;
  }

  resolveWebviewView(view) {
    const media = vscode.Uri.file(path.join(__dirname, "media"));
    this.view = view;
    view.webview.options = { enableScripts: true, localResourceRoots: [media] };
    view.webview.html = this.html(view.webview);
    view.webview.onDidReceiveMessage((msg) => this.onMessage(msg));
    view.onDidDispose(() => {
      if (this.view === view) this.view = undefined;
    });
  }

  html(webview) {
    const nonce = crypto.randomBytes(18).toString("base64");
    const uri = (name) => webview.asWebviewUri(vscode.Uri.file(path.join(__dirname, "media", name)));
    return `<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource}; script-src 'nonce-${nonce}'; base-uri 'none'; form-action 'none';">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>জোছনা সহকারী</title>
<link rel="stylesheet" href="${uri("assistant.css")}">
</head>
<body>
<header>
  <div id="service" role="status">সেবার খোঁজ নেওয়া হচ্ছে…</div>
  <div class="row">
    <button type="button" class="link" id="choose">এআই বাছো</button>
    <button type="button" class="link" id="clear">নতুন আলাপ</button>
  </div>
</header>
<main id="log" role="log" aria-label="সহকারীর সাথে আলাপ"></main>
<footer>
  <div class="quick" role="group" aria-label="খোলা ফাইল নিয়ে সাহায্য">
    <button type="button" class="secondary" data-mode="hint">ইঙ্গিত</button>
    <button type="button" class="secondary" data-mode="explain">কোড বোঝাও</button>
    <button type="button" class="secondary" data-mode="error">ভুল বোঝাও</button>
  </div>
  <form id="form">
    <textarea id="question" rows="3" maxlength="${MAX_QUESTION}" aria-label="আপনার প্রশ্ন" placeholder="কোড নিয়ে প্রশ্ন লিখুন…"></textarea>
    <div class="row">
      <span class="keys">Enter: পাঠাও, Shift+Enter: নতুন লাইন</span>
      <button type="button" class="secondary" id="stop" hidden>থামাও</button>
      <button type="submit" id="send">পাঠাও</button>
    </div>
  </form>
</footer>
<script nonce="${nonce}" src="${uri("markdown.js")}"></script>
<script nonce="${nonce}" src="${uri("assistant.js")}"></script>
</body>
</html>`;
  }

  post(message) {
    if (this.view) this.view.webview.postMessage(message);
  }

  postState() {
    this.post({ type: "state", messages: this.messages, busy: !!this.current, status: this.status });
  }

  onMessage(msg) {
    if (!msg || typeof msg !== "object") return undefined;
    const block = Number.isInteger(msg.id) && Number.isInteger(msg.block) ? this.codeBlock(msg.id, msg.block) : undefined;
    switch (msg.type) {
      case "ready":
        this.postState();
        // চালু না থাকলে আবার দেখা: এর মধ্যে চাবি দেওয়া বা জোছনা নতুন করা হয়ে থাকতে পারে
        return this.status && this.status.ready ? undefined : this.refreshStatus();
      case "ask": {
        const text = typeof msg.text === "string" ? msg.text.trim() : "";
        return text && text.length <= MAX_QUESTION ? this.ask("ask", text) : undefined;
      }
      case "quick":
        return Object.prototype.hasOwnProperty.call(QUICK, msg.mode) ? this.ask(msg.mode) : undefined;
      case "stop":
        return this.stop();
      case "clear":
        return this.clear();
      case "choose":
        return this.chooseAI();
      case "copy":
        return block === undefined ? undefined : this.copy(block);
      case "insert":
        return block === undefined ? undefined : this.insert(block);
      default:
        return undefined;
    }
  }

  /** ওয়েবভিউ থেকে কোড নেওয়া হয় না, শুধু নম্বর: নিজের রাখা উত্তর থেকেই কোডটা বের করা */
  codeBlock(id, index) {
    const message = this.messages.find((m) => m.id === id && m.role === "assistant");
    if (!message) return undefined;
    const blocks = splitBlocks(message.text).filter((b) => b.type === "code");
    return blocks[index] ? blocks[index].text : undefined;
  }

  add(role, fields) {
    const message = Object.assign({ id: this.nextId++, role, text: "" }, fields);
    this.messages.push(message);
    if (this.messages.length > MAX_SHOWN) {
      this.messages.splice(0, this.messages.length - MAX_SHOWN);
      this.postState();
    } else {
      this.post({ type: "message", message });
    }
    return message;
  }

  clear() {
    this.stop();
    this.messages = [];
    this.history = [];
    this.postState();
  }

  /** @param {"ask"|"hint"|"explain"|"error"} mode */
  async ask(mode, question = "") {
    if (this.current) return;
    const editor = josnaEditor();
    const label = QUICK[mode] || question;
    let error;
    if (mode !== "ask") {
      if (!editor) {
        this.add("info", { text: "আগে একটি .jn ফাইল খুলুন, তারপর এই বোতাম চাপুন।" });
        return;
      }
      if (mode === "error") error = this.findError(editor.document);
      if (mode === "error" && !error) {
        this.add("info", { text: "এই ফাইলে এখন কোনো ভুল ধরা পড়েনি। প্রোগ্রামটা চালিয়ে দেখুন, ভুল এলে আবার চাপুন।" });
        return;
      }
    }
    const request = {
      mode,
      code: editor ? editor.document.getText().slice(0, MAX_CODE) : "",
      error: error ? error.text : "",
      question,
      name: error ? error.name : "",
      messages: this.history.slice(),
    };
    this.add("user", { text: label });
    const job = { message: undefined, proc: undefined, timer: undefined, asked: label };
    this.current = job;
    job.message = this.add("assistant", { pending: true });
    this.post({ type: "busy", busy: true });

    const version = await this.cli.requireNew();
    if (this.current !== job) return; // এর মধ্যে থামানো হয়েছে
    if (!version.ok) {
      this.finish(job, { error: version.message });
      return;
    }
    this.start(job, request);
  }

  start(job, request) {
    let proc;
    try {
      proc = this.cli.spawn(["-m", "josna", "ai", "--json"]);
    } catch (e) {
      this.finish(job, { error: this.cli.explain({ spawnError: e }) });
      return;
    }
    job.proc = proc;
    const decoder = new StringDecoder("utf8"); // বাংলা অক্ষর দুই টুকরোয় ভাগ হয়ে আসতে পারে
    let buffer = "";
    let stderr = "";
    let bad = false;
    const arm = () => {
      clearTimeout(job.timer);
      job.timer = setTimeout(() => {
        this.finish(job, { error: "অনেকক্ষণ কোনো উত্তর আসেনি, তাই থামানো হলো। আবার চেষ্টা করুন।" });
      }, IDLE_TIMEOUT);
    };
    const onLine = (line) => {
      if (this.current !== job || !line.trim()) return;
      let reply;
      try {
        reply = JSON.parse(line);
      } catch (e) {
        bad = true; // পাইথনের কোনো সতর্কবার্তা হতে পারে — শেষ বার্তার জন্য অপেক্ষা
        return;
      }
      if (!reply || typeof reply !== "object") return;
      if (reply.type === "delta" && typeof reply.text === "string") {
        job.message.text += reply.text;
        this.post({ type: "delta", id: job.message.id, text: reply.text });
        if (job.message.text.length > MAX_ANSWER) this.finish(job, { error: "উত্তরটা অনেক বড় হয়ে গেছে, তাই থামানো হলো।" });
      } else if (reply.type === "done") {
        if (typeof reply.text === "string" && reply.text) job.message.text = reply.text.slice(0, MAX_ANSWER);
        this.finish(job, {
          ai: reply.ai !== false,
          by: typeof reply.by === "string" ? reply.by : "",
          note: typeof reply.note === "string" ? reply.note : "",
        }, true);
      } else if (reply.type === "error") {
        const why = typeof reply.message === "string" && reply.message ? reply.message : "উত্তর আনা যায়নি।";
        this.finish(job, { error: why }, true);
      }
    };

    proc.on("error", (e) => {
      if (this.current === job) this.finish(job, { error: this.cli.explain({ spawnError: e }) });
    });
    if (proc.stdout) {
      proc.stdout.on("data", (data) => {
        if (this.current !== job) return;
        arm();
        buffer += decoder.write(data);
        let end;
        while ((end = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, end);
          buffer = buffer.slice(end + 1);
          onLine(line);
        }
        if (buffer.length > 4 * MAX_ANSWER) this.finish(job, { error: "জোছনার উত্তর বোঝা যায়নি।" });
      });
      proc.stderr.on("data", (data) => {
        stderr = (stderr + data).slice(-4000);
      });
      proc.on("close", (code) => {
        if (this.current !== job) return;
        onLine(buffer + decoder.end());
        if (this.current !== job) return;
        // শেষের বার্তা ছাড়াই থেমেছে
        const why = this.cli.explain({ code, stderr }) ||
          (job.message.text ? "উত্তর পুরো আসেনি। আবার চেষ্টা করুন।"
            : bad ? "জোছনার উত্তর বোঝা যায়নি। আবার চেষ্টা করুন।"
              : "জোছনা কোনো উত্তর দেয়নি। আবার চেষ্টা করুন।");
        this.finish(job, { error: why });
      });
      arm();
      proc.stdin.end(JSON.stringify(request) + "\n");
    }
  }

  /**
   * উত্তর শেষ: বার্তা আর স্মৃতি গুছিয়ে রাখো।
   * @param {boolean} [exiting] শেষ বার্তা এসে গেছে, প্রসেস নিজেই বন্ধ হচ্ছে — সাথে সাথে মারতে হবে না
   */
  finish(job, fields, exiting) {
    if (this.current !== job) return;
    this.current = undefined;
    clearTimeout(job.timer);
    if (exiting) setTimeout(() => this.cli.kill(job.proc), 5000).unref();
    else this.cli.kill(job.proc);
    const message = job.message;
    delete message.pending;
    Object.assign(message, fields);
    // এআই ছাড়া দেওয়া স্থানীয় ব্যাখ্যা আর ব্যর্থ উত্তর পরের প্রশ্নের স্মৃতিতে যায় না
    if (message.text && message.ai !== false) {
      this.history.push({ role: "user", text: job.asked }, { role: "assistant", text: message.text });
      trimHistory(this.history);
    }
    this.post({ type: "message", message });
    this.post({ type: "busy", busy: false });
  }

  stop() {
    if (this.current) this.finish(this.current, { stopped: true });
  }

  async refreshStatus() {
    const version = await this.cli.requireNew();
    if (!version.ok) {
      this.status = { ready: false, text: version.message };
    } else {
      const result = await this.cli.run(["-m", "josna", "ai", "--status", "--json"]);
      const info = parseJson(result.stdout);
      if (!info || typeof info !== "object") {
        this.status = { ready: false, text: this.cli.explain(result) || "এআই সেবার অবস্থা জানা যায়নি।" };
      } else if (info.ready) {
        const provider = (Array.isArray(info.providers) ? info.providers : []).find((p) => p && p.id === info.provider);
        const name = (provider && provider.name) || info.provider;
        this.status = { ready: true, text: "সেবা: " + [name, info.model].filter(Boolean).join(" · ") };
      } else {
        this.status = { ready: false, text: "এআই চালু নেই। এখন জোছনার নিজের ব্যাখ্যা দেখাবে।" };
      }
    }
    this.post({ type: "status", status: this.status });
  }

  async chooseAI() {
    const open = "জোছনা এডিটর খোলো";
    const again = "অবস্থা আবার দেখো";
    const choice = await vscode.window.showInformationMessage(
      "এআই সেবা আর চাবি এখানে দিতে হয় না",
      {
        modal: true,
        detail: "জোছনার নিজের এডিটর (josna ide) খুলে সেটিংসের এআই অংশে সেবা বাছুন আর চাবি দিন। " +
          "অথবা পরিবেশ চলকে চাবি রাখুন, যেমন GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY বা ANTHROPIC_API_KEY, " +
          "তারপর VS Code বন্ধ করে আবার খুলুন।\n\nএই এক্সটেনশন কোনো চাবি চায় না, রাখেও না।",
      },
      open,
      again
    );
    if (choice === open) await vscode.commands.executeCommand("josna.openCourse");
    else if (choice === again) await this.refreshStatus();
  }

  async copy(code) {
    await vscode.env.clipboard.writeText(code);
    vscode.window.setStatusBarMessage("কোড কপি হলো", 3000);
  }

  /** কার্সরের জায়গায় (বা বাছাই করা অংশে) এক ধাপে বসাও, যাতে Ctrl+Z দিলেই ফেরে */
  async insert(code) {
    let editor = josnaEditor();
    if (!editor) {
      vscode.window.showWarningMessage("আগে একটি .jn ফাইল খুলুন, তারপর \"ফাইলে বসাও\" চাপুন।");
      return;
    }
    editor = await vscode.window.showTextDocument(editor.document, { viewColumn: editor.viewColumn });
    const selection = editor.selection;
    let text = code;
    if (selection.isEmpty) {
      const line = editor.document.lineAt(selection.active.line).text;
      const before = line.slice(0, selection.active.character);
      if (/^[ \t]*$/.test(before)) {
        // ইন্ডেন্ট করা জায়গায় বসালে বাকি লাইনগুলোও একই ইন্ডেন্টে, নইলে ব্লক ভেঙে যায়
        text = code.split("\n").map((l, i) => (i && l ? before + l : l)).join("\n");
        if (line.slice(selection.active.character).trim()) text += "\n" + before;
      }
    }
    await editor.edit((edit) => {
      if (selection.isEmpty) edit.insert(selection.active, text);
      else edit.replace(selection, text);
    });
  }
}

function activateAssistant(context, cli, findError) {
  const assistant = new Assistant(cli, findError);
  const remember = (editor) => {
    if (editor && isJosnaDoc(editor.document)) lastEditor = editor;
  };
  remember(vscode.window.activeTextEditor);
  const command = (mode) => async () => {
    await vscode.commands.executeCommand(`${VIEW_ID}.focus`);
    return assistant.ask(mode);
  };
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(VIEW_ID, assistant),
    vscode.window.onDidChangeActiveTextEditor(remember),
    vscode.commands.registerCommand("josna.askHint", command("hint")),
    vscode.commands.registerCommand("josna.askExplain", command("explain")),
    vscode.commands.registerCommand("josna.askError", command("error")),
    vscode.commands.registerCommand("josna.newChat", () => assistant.clear()),
    vscode.commands.registerCommand("josna.chooseAI", () => assistant.chooseAI()),
    { dispose: () => assistant.stop() }
  );
  return assistant;
}

module.exports = { activateAssistant, Assistant, trimHistory, josnaEditor, isJosnaDoc };
