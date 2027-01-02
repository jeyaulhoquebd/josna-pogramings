// জোছনা সহকারীর প্যানেল (ওয়েবভিউর ভিতরে চলে)। সব লেখা textContent দিয়ে বসানো হয়, HTML হিসেবে নয়।
"use strict";

(function () {
  const vscode = acquireVsCodeApi();
  const { splitBlocks } = window.JosnaMarkdown;
  const $ = (id) => document.getElementById(id);
  const log = $("log");
  const question = $("question");
  const quick = Array.from(document.querySelectorAll("[data-mode]"));
  const nodes = new Map(); // বার্তার id → তার বাক্স
  let messages = [];
  let busy = false;
  const dirty = new Set();

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(text, cls, action) {
    const node = el("button", cls, text);
    node.type = "button";
    node.addEventListener("click", () => action(node));
    return node;
  }

  /** `কোড` আর **জোর** — বাকিটা যেমন আছে তেমন */
  function inline(parent, text) {
    for (const part of text.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/)) {
      if (!part) continue;
      if (part.startsWith("`") && part.endsWith("`") && part.length > 2) parent.appendChild(el("code", null, part.slice(1, -1)));
      else if (part.startsWith("**") && part.endsWith("**") && part.length > 4) parent.appendChild(el("strong", null, part.slice(2, -2)));
      else parent.appendChild(document.createTextNode(part));
    }
  }

  function codeBox(message, code, index) {
    const box = el("div", "codebox");
    const pre = el("pre");
    pre.tabIndex = 0; // কিবোর্ড দিয়ে পাশে সরিয়ে দেখা যায়
    pre.appendChild(el("code", null, code));
    box.appendChild(pre);
    if (!message.pending) {
      const bar = el("div", "row");
      bar.append(
        button("কপি", "secondary", (b) => {
          vscode.postMessage({ type: "copy", id: message.id, block: index });
          b.textContent = "কপি হলো";
          setTimeout(() => { b.textContent = "কপি"; }, 1500);
        }),
        button("ফাইলে বসাও", "secondary", () => vscode.postMessage({ type: "insert", id: message.id, block: index }))
      );
      box.appendChild(bar);
    }
    return box;
  }

  function fill(box, m) {
    box.textContent = "";
    box.className = "msg " + m.role + (m.ai === false ? " local" : "") + (m.error ? " failed" : "");
    if (m.role !== "assistant") {
      box.textContent = m.text;
      return;
    }
    if (m.ai === false) box.appendChild(el("div", "badge", "জোছনার নিজের ব্যাখ্যা (এআই ছাড়া)"));
    else if (m.by) box.appendChild(el("div", "badge", m.by));
    let index = 0;
    for (const block of splitBlocks(m.text)) {
      if (block.type === "code") {
        box.appendChild(codeBox(m, block.text, index++));
      } else {
        for (const para of block.text.split(/\n{2,}/)) {
          const p = el("p");
          inline(p, para);
          box.appendChild(p);
        }
      }
    }
    if (m.pending && !m.text) box.appendChild(el("p", "muted", "ভাবছে…"));
    if (m.stopped) box.appendChild(el("p", "muted", "আপনি থামিয়েছেন।"));
    if (m.error) box.appendChild(el("p", "error", m.error));
    if (m.note) {
      box.appendChild(el("p", "note", m.note));
      if (m.ai === false) box.appendChild(button("এআই বাছো", "secondary", () => vscode.postMessage({ type: "choose" })));
    }
  }

  const atBottom = () => log.scrollTop + log.clientHeight >= log.scrollHeight - 24;
  const toBottom = () => { log.scrollTop = log.scrollHeight; };

  function welcome() {
    const box = el("div", "welcome");
    box.append(
      el("p", null, "জোছনা সহকারী আপনার কোড বুঝতে আর ভুল ধরতে সাহায্য করে।"),
      el("p", "muted", "একটি .jn ফাইল খুলে নিচের বোতাম চাপুন, অথবা প্রশ্ন লিখুন।")
    );
    return box;
  }

  function show(m) {
    const follow = atBottom();
    let box = nodes.get(m.id);
    if (!box) {
      if (!nodes.size) log.textContent = "";
      box = el("div");
      nodes.set(m.id, box);
      log.appendChild(box);
    }
    fill(box, m);
    if (follow || m.role === "user") toBottom();
  }

  function renderAll() {
    nodes.clear();
    log.textContent = "";
    if (!messages.length) log.appendChild(welcome());
    else messages.forEach(show);
    toBottom();
  }

  function setBusy(on) {
    busy = on;
    $("send").disabled = on;
    quick.forEach((b) => { b.disabled = on; });
    const stop = $("stop");
    const hadFocus = document.activeElement === stop;
    stop.hidden = !on;
    log.setAttribute("aria-busy", String(on));
    if (!on && hadFocus) question.focus();
  }

  function setStatus(status) {
    if (!status) return;
    const node = $("service");
    node.textContent = status.text;
    node.className = status.ready ? "" : "off";
  }

  // টুকরো টুকরো আসা লেখা: প্রতিবার নয়, একটু জমিয়ে আঁকা (ধীর কম্পিউটারে হালকা থাকে)
  function flush() {
    for (const id of dirty) {
      const m = messages.find((x) => x.id === id);
      if (m) show(m);
    }
    dirty.clear();
  }

  window.addEventListener("message", (event) => {
    const data = event.data;
    if (data.type === "state") {
      messages = data.messages;
      dirty.clear();
      renderAll();
      setBusy(data.busy);
      setStatus(data.status);
    } else if (data.type === "message") {
      const i = messages.findIndex((m) => m.id === data.message.id);
      if (i < 0) messages.push(data.message);
      else messages[i] = data.message;
      dirty.delete(data.message.id);
      show(data.message);
    } else if (data.type === "delta") {
      const m = messages.find((x) => x.id === data.id);
      if (!m) return;
      m.text += data.text;
      if (!dirty.size) setTimeout(flush, 60);
      dirty.add(m.id);
    } else if (data.type === "busy") {
      setBusy(data.busy);
    } else if (data.type === "status") {
      setStatus(data.status);
    }
  });

  $("form").addEventListener("submit", (event) => {
    event.preventDefault();
    const text = question.value.trim();
    if (!text || busy) return;
    vscode.postMessage({ type: "ask", text });
    question.value = "";
    vscode.setState({ draft: "" });
  });
  question.addEventListener("keydown", (event) => {
    // অভ্র/মোবাইল কিবোর্ডে অক্ষর গড়ার মাঝের Enter পাঠানো নয়
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $("form").requestSubmit();
    }
  });
  question.addEventListener("input", () => vscode.setState({ draft: question.value }));
  quick.forEach((b) => b.addEventListener("click", () => vscode.postMessage({ type: "quick", mode: b.dataset.mode })));
  $("stop").addEventListener("click", () => vscode.postMessage({ type: "stop" }));
  $("clear").addEventListener("click", () => vscode.postMessage({ type: "clear" }));
  $("choose").addEventListener("click", () => vscode.postMessage({ type: "choose" }));

  const saved = vscode.getState();
  if (saved && saved.draft) question.value = saved.draft;
  renderAll();
  vscode.postMessage({ type: "ready" });
})();
