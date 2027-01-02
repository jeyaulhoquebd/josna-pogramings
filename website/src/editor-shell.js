// জোছনা খেলার মাঠ — ওয়েবসাইটের "এখনই চেষ্টা করুন" অংশ, নতুনদের জন্য।
// কোড আগে থেকেই লেখা থাকে; ব্যবহারকারী চালান, আর "বদলে দেখুন" ঘরে নাম/সংখ্যা বদলান।
// build.py এই ফাইল থেকে assets/editor.js বানায়: /*__ENGINE__*/ এর জায়গায় বসে
// tools/site_template.html এর এডিটর-ইঞ্জিন (রং, সাজেশন, ভুল খোঁজা, চালানো) — দুই জায়গায় একই কোড।
// এই ফাইলেই আছে শেয়ার-লিংক (#jn1=…) খোলা ও বানানো আর "ব্লক দিয়ে কোড" (assets/blocks.js)।
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  if (!$("vsc") || !window.JOSNA_WORDS) return;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const bn = (s) => String(s).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
  const en = (s) => String(s).replace(/[০-৯]/g, (d) => "০১২৩৪৫৬৭৮৯".indexOf(d));
  const T = (key, bnText) => (window.josnaT ? window.josnaT(key, bnText) : bnText);

  // ───────── শেয়ার-লিংক: josna/share.py এর সাথে একই বিন্যাস আর একই সীমা ─────────
  // লিংক = খেলার মাঠ + "#jn1=" + (UTF-8 → raw deflate → base64url)। '#' এর পরের অংশ সার্ভারে যায় না।
  const PLAYGROUND = "https://josna.pages.dev/playground.html";
  const JN1_LIMIT = 1024 * 1024, WARN_LINK = 8000, MAX_LINK = 60000;
  async function decodeJn1(link) {
    const m = /(?:^|#)jn1=([A-Za-z0-9_-]+)=*(?:&|$)/.exec(link.replace(/\s+|%20|%0A|%0D/gi, ""));
    if (!m || m[1].length > 2 * JN1_LIMIT || m[1].length % 4 === 1) return null;
    const bin = atob(m[1].replace(/-/g, "+").replace(/_/g, "/"));
    const reader = new Blob([Uint8Array.from(bin, (c) => c.charCodeAt(0))]).stream()
      .pipeThrough(new DecompressionStream("deflate-raw")).getReader();
    const parts = [];
    for (let size = 0; ; ) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > JN1_LIMIT) { await reader.cancel(); return null; }   // ছোট লিংকে বিশাল লেখা ভরা আটকাতে
      parts.push(value);
    }
    const text = new TextDecoder("utf-8", { fatal: true }).decode(await new Blob(parts).arrayBuffer());
    return text.includes("\0") ? null : text;
  }
  async function encodeJn1(text) {
    const stream = new Blob([new TextEncoder().encode(text)]).stream().pipeThrough(new CompressionStream("deflate-raw"));
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer());
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return PLAYGROUND + "#jn1=" + btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  // পরিচিত সেবার চাবি: থাকলে লিংক বানানোই হয় না
  const KEY_RE = new RegExp("(^|[^A-Za-z0-9_-])(?:" +
    "sk-(?:ant-|proj-|or-v1-|svcacct-)?[A-Za-z0-9_-]{20,}" +
    "|(?:gsk_|xai-|csk-)[A-Za-z0-9_-]{20,}" +
    "|AIza[0-9A-Za-z_-]{30,}" +
    "|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}" +
    "|(?:hf|nfp|npm)_[A-Za-z0-9]{30,}" +
    "|AKIA[0-9A-Z]{16}" +
    "|xox[abprs]-[A-Za-z0-9-]{10,}" +
    "|[0-9]{8,10}:AA[A-Za-z0-9_-]{32,}" +
    ")|-----BEGIN [A-Z ]*PRIVATE KEY-----", "g");
  // নাম দেখে আন্দাজ (পাসওয়ার্ড = "…"): অনুশীলনের কোডেও থাকে, তাই শুধু সতর্ক করা
  const PASSWORD_RE = new RegExp("(?:password|passwd|secret|api_?key|token|পাসওয়ার্ড|পাস_ওয়ার্ড|গোপন|চাবি|টোকেন)".normalize("NFKC") +
    "[^\\s=:'\"()\\[\\]{},]*[\"']?\\s*[:=](?!=)\\s*[rRbBuU]{0,2}([\"'])[^\"'\\n]{4,}\\1", "gi");
  function matchLines(pattern, text) {
    const lines = new Set();
    for (const m of text.matchAll(pattern)) {
      lines.add(text.slice(0, m.index + (pattern === KEY_RE ? (m[1] || "").length : 0)).split("\n").length);
    }
    const shown = [...lines].sort((a, b) => a - b);
    return shown.slice(0, 5).map(bn).join(", ") + (shown.length > 5 ? " …" : "");
  }

  // কোডে «নাম» এর জায়গায় "বদলে দেখুন" ঘরের মান বসে। target: "stdin" হলে মানটি ইনপুট() এর উত্তর হয়।
  const EXAMPLES = [
    {
      file: "হ্যালো.jn", title: "শুভেচ্ছা", short: "নিজের নাম দিয়ে শুরু",
      desc: "আপনার নাম দিয়ে শুভেচ্ছা জানায়। নিচে নামটা বদলে ▶ চালাও চাপুন।",
      params: [{ key: "নাম", label: "আপনার নাম", type: "text", value: "জোছনা" }],
      code: '# নাম একটা চলকে (বাক্সে) রাখা, তারপর শুভেচ্ছা দেখানো\nনাম = "«নাম»"\nদেখাও(f"আসসালামু আলাইকুম, {নাম}!")\nদেখাও("জোছনায় প্রোগ্রামিংয়ের জগতে স্বাগতম।")\n',
      explain: [
        "# দিয়ে শুরু লাইনকে বলে মন্তব্য। কম্পিউটার এটা পড়ে না, মানুষের বোঝার জন্য লেখা।",
        "\"নাম\" নামের একটা চলক (নাম দেওয়া বাক্স) বানিয়ে তাতে লেখাটা রাখা হলো। লেখা সবসময় উদ্ধৃতিচিহ্নের ভিতরে থাকে।",
        "দেখাও() পর্দায় লেখা দেখায়। f\"...\" এর ভিতরে {নাম} এর জায়গায় বাক্সের মানটা বসে যায়।",
        "আরেকটা লাইন দেখানো হলো।",
      ],
    },
    {
      file: "নামতা.jn", title: "নামতা", short: "লুপ: একই কাজ বারবার",
      desc: "যেকোনো সংখ্যার নামতা তৈরি করে। সংখ্যা বদলালেই নতুন নামতা।",
      params: [
        { key: "সংখ্যা", label: "কোন সংখ্যার নামতা?", type: "number", value: "৭", min: -9999, max: 9999 },
        { key: "শেষ", label: "কত পর্যন্ত?", type: "number", value: "১০", min: 1, max: 50, int: true },
      ],
      code: "# একটা সংখ্যার নামতা: লুপ দিয়ে একই কাজ বারবার\nসংখ্যা = «সংখ্যা»\nপ্রতিটি i মধ্যে পরিসর(১, «শেষ» + ১):\n    দেখাও(f\"{সংখ্যা} × {i} = {সংখ্যা * i}\")\n",
      explain: [
        "মন্তব্য: কোডটা কী করে তা লেখা।",
        "\"সংখ্যা\" বাক্সে নামতার সংখ্যাটা রাখা হলো।",
        "প্রতিটি … মধ্যে হলো লুপ। i এর মান ১ থেকে শুরু করে একে একে বাড়ে, আর প্রতিবার নিচের সরে-বসা লাইনটা চলে।",
        "প্রতিবার একটা গুণফল দেখায়। * মানে গুণ।",
      ],
    },
    {
      file: "ভোট.jn", title: "ভোট দিতে পারবে?", short: "যদি / নাহলে: সিদ্ধান্ত",
      desc: "নাম আর বয়স দিলে বলে দেয় ভোট দেওয়া যাবে কিনা। বয়স বদলে দেখুন উত্তর কীভাবে বদলায়।",
      params: [
        { key: "নাম", label: "নাম", type: "text", value: "রহিম", target: "stdin" },
        { key: "বয়স", label: "বয়স", type: "number", value: "১৫", min: 0, max: 150, int: true, target: "stdin" },
      ],
      code: "# প্রশ্ন করে উত্তর নেওয়া, তারপর শর্ত দেখে সিদ্ধান্ত\nনাম = ইনপুট(\"তোমার নাম কী? \")\nবয়স = পূর্ণসংখ্যা(ইনপুট(\"তোমার বয়স কত? \"))\n\nযদি বয়স >= ১৮:\n    দেখাও(নাম, \"তুমি ভোট দিতে পারবে।\")\nনাহলে:\n    দেখাও(নাম, \"আর\", ১৮ - বয়স, \"বছর পর ভোট দিতে পারবে।\")\n",
      explain: [
        "মন্তব্য।",
        "ইনপুট() প্রশ্ন করে উত্তর নেয়। এখানে উত্তরটা আসে ওপরের \"বদলে দেখুন\" ঘর থেকে।",
        "উত্তর আসে লেখা হিসেবে; পূর্ণসংখ্যা() সেটাকে সংখ্যা বানায়, যাতে হিসাব করা যায়।",
        null,
        "যদি: শর্তটা (বয়স ১৮ বা তার বেশি) সত্য হলে নিচের সরে-বসা লাইন চলে।",
        "শর্ত সত্য হলে এটা দেখায়।",
        "নাহলে: শর্ত মিথ্যা হলে এই অংশ চলে।",
        "আর কত বছর বাকি, তা বিয়োগ করে দেখায়।",
      ],
    },
    {
      file: "মৌলিক.jn", title: "মৌলিক সংখ্যা", short: "নিজের কাজ (ফাংশন)",
      desc: "নিজে একটা কাজ বানিয়ে মৌলিক সংখ্যা খুঁজে বের করে। কত পর্যন্ত খুঁজবে, বদলে দেখুন।",
      params: [{ key: "পর্যন্ত", label: "কত পর্যন্ত খুঁজবে?", type: "number", value: "৫০", min: 2, max: 2000, int: true }],
      code: "# নিজের কাজ (ফাংশন) বানিয়ে মৌলিক সংখ্যা খোঁজা\nকাজ মৌলিক_কিনা(ন):\n    যদি ন < ২:\n        ফেরত মিথ্যা\n    প্রতিটি ভাজক মধ্যে পরিসর(২, ন):\n        যদি ন % ভাজক == ০:\n            ফেরত মিথ্যা\n    ফেরত সত্য\n\nপর্যন্ত = «পর্যন্ত»\nমৌলিকগুলো = [ন প্রতিটি ন মধ্যে পরিসর(১, পর্যন্ত + ১) যদি মৌলিক_কিনা(ন)]\nদেখাও(পর্যন্ত, \"পর্যন্ত মৌলিক সংখ্যা:\", মৌলিকগুলো)\nদেখাও(\"মোট\", দৈর্ঘ্য(মৌলিকগুলো), \"টি\")\n",
      explain: [
        "মন্তব্য।",
        "কাজ দিয়ে নিজের একটা কাজ (ফাংশন) বানানো হলো: একটা সংখ্যা ন দিলে বলবে সেটা মৌলিক কিনা।",
        "২ এর ছোট সংখ্যা মৌলিক নয়…",
        "…তাই সাথে সাথে মিথ্যা ফেরত দেয়।",
        "২ থেকে ন এর আগ পর্যন্ত প্রতিটি সংখ্যা দিয়ে ভাগ করে দেখা।",
        "% মানে ভাগশেষ। ভাগশেষ ০ হলে ভাগ যায়…",
        "…তাহলে মৌলিক নয়।",
        "কোনো সংখ্যা দিয়েই ভাগ না গেলে মৌলিক: সত্য।",
        null,
        "কত পর্যন্ত খুঁজবে।",
        "১ থেকে শুরু করে যেগুলো মৌলিক, শুধু সেগুলো নিয়ে একটা তালিকা বানানো।",
        "তালিকাটা দেখানো।",
        "দৈর্ঘ্য() বলে তালিকায় কয়টা জিনিস আছে।",
      ],
    },
    {
      file: "টাকা.jn", title: "টাকা কথায়", short: "বাংলা লাইব্রেরি",
      desc: "যেকোনো টাকার অঙ্ক কথায় লিখে দেয়, চেক বা রসিদের মতো। পরিমাণ বদলে দেখুন।",
      params: [{ key: "পরিমাণ", label: "টাকার পরিমাণ", type: "number", value: "১২৫০.৫", min: 0, max: 999999999 }],
      code: "# জোছনার বাংলা লাইব্রেরি: টাকার অঙ্ক কথায় লেখা\nআমদানি বাংলা\n\nপরিমাণ = «পরিমাণ»\nদেখাও(বাংলা.টাকা(পরিমাণ))\nদেখাও(বাংলা.টাকা_কথায়(পরিমাণ))\n",
      explain: [
        "মন্তব্য।",
        "আমদানি দিয়ে জোছনার \"বাংলা\" লাইব্রেরি আনা হলো। এতে সংখ্যা আর টাকা নিয়ে তৈরি অনেক কাজ আছে।",
        null,
        "টাকার পরিমাণটা বাক্সে রাখা।",
        "টাকা() লাখ-কোটির নিয়মে কমা আর ৳ চিহ্ন বসায়।",
        "টাকা_কথায়() পুরো অঙ্কটা কথায় লেখে।",
      ],
    },
    {
      file: "চার্ট.jn", title: "চার্ট আঁকা", short: "ছবিতে তথ্য",
      desc: "কোন ফল কতজনের প্রিয়, তার বার চার্ট আঁকে। ফলের নাম আর ভোট বদলে নিজের চার্ট বানান।",
      params: [
        { key: "ফল", label: "ফলের নাম (কমা দিয়ে আলাদা)", type: "list-text", value: "আম, জাম, লিচু, কাঁঠাল" },
        { key: "ভোট", label: "কতজন ভোট দিল (একই ক্রমে)", type: "list-number", value: "১২, ৭, ৯, ৫" },
      ],
      code: "# চার্ট আঁকা: কোন ফল কতজনের প্রিয়\nআমদানি চার্ট\n\nফল = «ফল»\nভোট = «ভোট»\nচার্ট.বার(ফল, ভোট, শিরোনাম=\"সবার প্রিয় ফল\").দেখাও()\n",
      explain: [
        "মন্তব্য।",
        "জোছনার \"চার্ট\" লাইব্রেরি আনা হলো।",
        null,
        "ফলের নামগুলো একটা তালিকায় ([ ] এর ভিতরে) রাখা।",
        "প্রতিটি ফলের ভোট, একই ক্রমে।",
        "চার্ট.বার() বার চার্ট বানায়, .দেখাও() সেটা দেখায়।",
      ],
    },
    {
      file: "ভুল_খোঁজো.jn", title: "চ্যালেঞ্জ: ভুল খোঁজো", short: "লাল দাগ দেখে ঠিক করুন", challenge: true,
      desc: "এই কোডে দুটো ভুল আছে! লাল দাগ আর \"ভুল\" ট্যাব দেখে কোডেই সরাসরি ঠিক করুন, তারপর চালান। আটকে গেলে \"সমাধান দেখাও\" চাপুন।",
      params: [],
      code: "# চ্যালেঞ্জ: ১ থেকে ১০ পর্যন্ত সব সংখ্যার যোগফল — কিন্তু দুটো ভুল আছে!\nমোট = ০\nপ্রতিটি সংখ্যা মধ্যে পরিসর(১, ১১)\n    মোট += সংখ্যা\nদেখাও(\"১ থেকে ১০ এর যোগফল:\", মটো)\n",
      solution: "# চ্যালেঞ্জ: ১ থেকে ১০ পর্যন্ত সব সংখ্যার যোগফল — ঠিক করা হয়েছে!\nমোট = ০\nপ্রতিটি সংখ্যা মধ্যে পরিসর(১, ১১):\n    মোট += সংখ্যা\nদেখাও(\"১ থেকে ১০ এর যোগফল:\", মোট)\n",
      explain: [
        "মন্তব্য।",
        "যোগফল রাখার বাক্স, শুরুতে ০।",
        "ইঙ্গিত: লুপের লাইনের শেষে কিছু একটা বাদ পড়েছে… (\"যদি\", \"প্রতিটি\" এর লাইনের শেষে কী থাকে?)",
        "প্রতিবার সংখ্যাটা মোট এর সাথে যোগ হয়। += মানে \"আগের মানের সাথে যোগ করো\"।",
        "ইঙ্গিত: বাক্সের নামের বানান দ্বিতীয় লাইনের সাথে মিলিয়ে দেখুন।",
      ],
    },
  ];

  const D = Object.assign({ files: null }, window.JOSNA_WORDS);
  start(D);

  function start(D) {
    /*__ENGINE__*/

    // ── জোছনার ফাইল (ব্রাউজারের পাইথনের জন্য) দরকারের সময় আনা ──
    let filesPromise = null;
    function ensureFiles() {
      if (D.files) return Promise.resolve();
      if (!filesPromise) {
        filesPromise = new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = "assets/josna-files.js";
          s.onload = () => { D.files = window.JOSNA_FILES; resolve(); };
          s.onerror = () => { filesPromise = null; reject(new Error("josna-files.js")); };
          document.head.appendChild(s);
        });
      }
      return filesPromise;
    }

    // ── উদাহরণের অবস্থা ──
    const BASE = EXAMPLES.length;   // এর পরের ঘরগুলো লিংক থেকে আসা কোড
    const state = EXAMPLES.map((ex) => ({ values: Object.fromEntries(ex.params.map((p) => [p.key, p.value])), code: null }));
    let current = -1;
    let autoRunTimer = null;
    let done = new Set();
    try { done = new Set(JSON.parse(localStorage.getItem("josna-done") || "[]")); } catch (e) { /* ব্যক্তিগত মোড */ }

    function formatValue(p, raw) {
      const text = String(raw).trim();
      if (p.type === "text") return { ok: text.length > 0, value: text.replace(/["\\\n]/g, "") };
      if (p.type === "number") {
        const n = Number(en(text));
        const ok = text !== "" && /^-?[0-9০-৯]+([.][0-9০-৯]+)?$/.test(text) && n >= p.min && n <= p.max && (!p.int || Number.isInteger(n));
        return { ok, value: bn(en(text)) };
      }
      const parts = text.split(/[,،]/).map((x) => x.trim()).filter(Boolean);
      if (p.type === "list-text") return { ok: parts.length > 0, value: "[" + parts.map((x) => '"' + x.replace(/["\\]/g, "") + '"').join(", ") + "]" };
      const nums = parts.map((x) => en(x));
      const ok = nums.length > 0 && nums.every((x) => /^-?[0-9]+([.][0-9]+)?$/.test(x));
      return { ok, value: "[" + nums.map(bn).join(", ") + "]" };
    }
    function buildCode(i) {
      const ex = EXAMPLES[i];
      let src = ex.code;
      ex.params.filter((p) => p.target !== "stdin").forEach((p) => {
        src = src.split("«" + p.key + "»").join(formatValue(p, state[i].values[p.key]).value);
      });
      return src;
    }
    function buildStdin(i) {
      return EXAMPLES[i].params.filter((p) => p.target === "stdin").map((p) => formatValue(p, state[i].values[p.key]).value).join("\n");
    }

    // ── ধাপের তালিকা ──
    const steps = $("steps");
    function renderSteps() {
      steps.innerHTML = EXAMPLES.map((ex, i) =>
        '<li class="' + (done.has(ex.file) && !ex.shared ? "done" : "") + '"><button type="button" data-i="' + i + '" aria-current="' + (i === current) + '">' +
        '<span class="num">' + (ex.shared ? "↓" : done.has(ex.file) ? "✓" : bn(i + 1)) + '</span><span class="t">' + esc(ex.title) + '</span><span class="d">' + esc(ex.short) + "</span></button></li>").join("");
      const ran = EXAMPLES.slice(0, BASE).filter((ex) => done.has(ex.file)).length;
      $("progress").textContent = ran ? bn(BASE) + "টির মধ্যে " + bn(ran) + "টি চালিয়েছেন" : bn(BASE) + "টি উদাহরণ — যেকোনোটা দিয়ে শুরু করুন";
    }
    steps.addEventListener("click", (e) => { const b = e.target.closest("button[data-i]"); if (b) open(+b.dataset.i); });

    // ── "বদলে দেখুন" ঘর ──
    function renderKnobs() {
      const ex = EXAMPLES[current];
      $("knobs").hidden = !ex.params.length;
      $("knob-list").innerHTML = ex.params.map((p, j) =>
        '<div class="knob"><label for="knob-' + j + '">' + esc(p.label) + '</label>' +
        '<input id="knob-' + j + '" data-key="' + esc(p.key) + '" value="' + esc(state[current].values[p.key]) + '" ' +
        (p.type === "number" ? 'inputmode="decimal" ' : "") + 'autocomplete="off">' +
        (p.type === "number" ? "<small>" + bn(p.min) + " থেকে " + bn(p.max) + (p.int ? ", পূর্ণসংখ্যা" : "") + "</small>" : "") + "</div>").join("");
    }
    $("knob-list").addEventListener("input", (e) => {
      const input = e.target.closest("input[data-key]");
      if (!input) return;
      const p = EXAMPLES[current].params.find((x) => x.key === input.dataset.key);
      const f = formatValue(p, input.value);
      input.setAttribute("aria-invalid", String(!f.ok));
      if (!f.ok) return;
      state[current].values[p.key] = input.value;
      state[current].code = null;
      if (p.target === "stdin") $("stdin").value = buildStdin(current);
      else { setCode(buildCode(current)); markDirty(); if (blocksOn) loadBlocks(); }
      // পাইথন প্রস্তুত থাকলে মান বদলালেই আবার চালানো
      clearTimeout(autoRunTimer);
      if (py) autoRunTimer = setTimeout(run, 700);
    });

    // ── লাইন ধরে ব্যাখ্যা ──
    function renderExplain() {
      const ex = EXAMPLES[current];
      const lines = code.value.replace(/\n$/, "").split("\n");
      $("explain-list").innerHTML = lines.map((line, k) => {
        const note = ex.explain[k];
        if (!line.trim() || !note) return "";
        return "<li><code>" + highlight(line) + "</code><p>" + esc(note) + "</p></li>";
      }).join("");
    }

    function markDirty() {
      $("dirty").classList.toggle("on", code.value.trimEnd() !== buildCode(current).trimEnd());
    }

    function open(i) {
      if (current >= 0) state[current].code = code.value;
      clearTimeout(autoRunTimer);   // আগের উদাহরণের স্বয়ংক্রিয় চালানো নতুন কোডে যেন না লাগে
      current = i;
      const ex = EXAMPLES[i];
      $("ex-title").textContent = (ex.shared ? "" : bn(i + 1) + ". ") + ex.title;
      $("shared-note").hidden = !ex.shared;
      $("explain").hidden = !!ex.shared;
      $("share-box").hidden = true;
      $("ex-desc").textContent = ex.desc;
      $("tab-name").textContent = ex.file;
      $("solution").hidden = !ex.solution;
      const usesInput = ex.params.some((p) => p.target === "stdin");
      $("ptab-input").hidden = !usesInput;
      $("stdin").value = buildStdin(i);
      $("prev").disabled = i === 0;
      $("next").textContent = i === EXAMPLES.length - 1 ? "প্রথম উদাহরণে ফেরো ↺" : "পরের উদাহরণ →";
      $("reset").title = ex.shared ? "পাঠানো কোডটি আবার আনো" : "উদাহরণটি আগের মতো করো";
      hidePopup(); hideSig();
      renderKnobs();
      setCode(state[i].code || buildCode(i));
      if (blocksOn) loadBlocks();
      markDirty();
      renderExplain();
      renderSteps();
      showPane("ptab-out");
      out.innerHTML = '<span class="note">উপরের ▶ চালাও চাপুন — ফল এখানে আসবে।</span>';
      updateCursor();
    }

    $("reset").addEventListener("click", () => {
      const ex = EXAMPLES[current];
      state[current] = { values: Object.fromEntries(ex.params.map((p) => [p.key, p.value])), code: null };
      open(current);
    });
    $("solution").addEventListener("click", () => {
      setCode(EXAMPLES[current].solution);
      if (blocksOn) loadBlocks();
      markDirty(); renderExplain();
      out.innerHTML = '<span class="note">সমাধান বসানো হলো: লুপের লাইনের শেষে কোলন (:), আর "মটো" এর জায়গায় "মোট"। এবার ▶ চালাও চাপুন।</span>';
    });
    $("prev").addEventListener("click", () => { if (current > 0) open(current - 1); });
    $("next").addEventListener("click", () => open((current + 1) % EXAMPLES.length));
    // ব্যাখ্যা শুধু খোলা থাকলে নতুন করে আঁকা (প্রতি অক্ষরে পুরোটা আঁকলে মোবাইলে ধীর হয়)
    let explainTimer = 0;
    code.addEventListener("input", () => {
      markDirty();
      if (!$("explain").open) return;
      clearTimeout(explainTimer);
      explainTimer = setTimeout(renderExplain, 250);
    });
    $("explain").addEventListener("toggle", () => { if ($("explain").open) renderExplain(); });

    // নিচের প্যানেলের ট্যাব
    const panes = [["ptab-out", "pane-out"], ["ptab-problems", "pane-problems"], ["ptab-input", "pane-input"]];
    function showPane(tab) {
      panes.forEach(([t, p]) => { const on = t === tab; $(t).setAttribute("aria-selected", String(on)); $(p).hidden = !on; });
    }
    panes.forEach(([t]) => $(t).addEventListener("click", () => showPane(t)));

    // চালানোর শুরু আর শেষ (ইঞ্জিন এগুলো ডাকে)
    function onRunStart() {
      showPane("ptab-out");
      const p = document.createElement("span");
      p.className = "prompt";
      p.innerHTML = "▶ <b>" + esc(EXAMPLES[current].file) + "</b> চালানো হলো\n";
      out.appendChild(p);
    }
    function onRunEnd(ok) {
      const ex = EXAMPLES[current];
      if (!ok || allProblems().length) return;
      if (ex.shared) return;
      if (!done.has(ex.file)) {
        done.add(ex.file);
        try { localStorage.setItem("josna-done", JSON.stringify([...done])); } catch (e) { /* ব্যক্তিগত মোড */ }
        renderSteps();
      }
      const msg = document.createElement("span");
      msg.className = "cheer";
      msg.textContent = ex.challenge
        ? "\n★ দারুণ! দুটো ভুলই ঠিক হয়েছে। আপনি সত্যিকারের প্রোগ্রামারের মতো ডিবাগ করলেন!\n"
        : (ex.params.length ? "\n✓ চলেছে! এবার ওপরের \"বদলে দেখুন\" ঘরে কিছু বদলে দেখুন।\n" : "\n✓ চলেছে!\n");
      out.appendChild(msg);
    }
    // ভুলের সংখ্যা: প্যানেলের ট্যাবে আর স্ট্যাটাস বারে
    function onProblems(all) {
      const n = all ? all.length : 0;
      $("pcount").textContent = bn(n);
      $("pcount").classList.toggle("bad", n > 0);
      $("pstatus").textContent = all ? (n ? "⊗ " + bn(n) + "টি ভুল" : "✓ কোনো ভুল নেই") : "";
      if (blocksOn && n) blocks.highlight(all[0].line);
    }
    code.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) showPane("ptab-out"); }, true);

    // স্ট্যাটাস বারে কার্সরের লাইন-কলাম
    function updateCursor() {
      const before = code.value.slice(0, code.selectionStart);
      $("cursor").textContent = "লাইন " + bn(before.split("\n").length) + ", কলাম " + bn(before.length - before.lastIndexOf("\n"));
    }
    ["keyup", "click", "input", "focus"].forEach((ev) => code.addEventListener(ev, updateCursor));

    // অংশটি চোখে পড়লে, মাউস আনলে বা লেখা শুরু করলে পাইথন নামানো শুরু (পাতা খুলেই নয়)
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((entries) => {
        if (entries.some((en2) => en2.isIntersecting)) { io.disconnect(); startChecker(); }
      }, { rootMargin: "200px" });
      io.observe($("vsc"));
    }
    $("try").addEventListener("pointerenter", startChecker, { once: true });
    $("try").addEventListener("focusin", startChecker, { once: true });

    // ── লিংক থেকে আসা কোড: আলাদা ঘরে খোলে, তাই আগের লেখা থেকে যায়; নিজে থেকে কখনো চলে না ──
    let linkError = null;   // [চাবি, বাংলা]: ভাষা বদলালে আবার লেখার জন্য
    function showLinkError(key, text) {
      linkError = key ? [key, text] : null;
      $("pg-notice").textContent = key ? T(key, text) : "";
      $("pg-notice").hidden = !key;
    }
    document.addEventListener("josna:lang", () => { if (linkError) showLinkError(...linkError); });

    function openShared(text) {
      let i = EXAMPLES.findIndex((ex) => ex.shared && ex.code === text);
      if (i < 0) {
        const nth = EXAMPLES.length - BASE + 1;
        const tail = nth > 1 ? "_" + bn(nth) : "";
        i = EXAMPLES.push({
          file: "পাঠানো" + tail + ".jn", title: "পাঠানো কোড" + (nth > 1 ? " " + bn(nth) : ""), short: "লিংক থেকে আসা", shared: true,
          desc: "লিংকের ভিতরে থাকা প্রোগ্রাম। এটি চলেনি; পড়ে দেখে ▶ চালাও চাপলে চলবে।", params: [], code: text, explain: [],
        }) - 1;
        state.push({ values: {}, code: null });
      }
      open(i);
    }
    async function readHash() {
      const hash = location.hash;
      if (hash === "#blocks") { setBlockMode(true); return; }
      if (!hash.startsWith("#jn1=")) return;
      showLinkError(null);
      if (!window.DecompressionStream) {
        showLinkError("pg.link.old", "এই ব্রাউজারে শেয়ার-লিংক খোলা যায় না। ব্রাউজার আপডেট করে আবার খুলুন।");
      } else {
        let text = null;
        try { text = await decodeJn1(hash); } catch (e) { /* নষ্ট লিংক */ }
        if (text === null || !text.trim()) {
          showLinkError("pg.link.bad", "লিংকটি অসম্পূর্ণ বা নষ্ট, তাই কোড খোলা গেল না। যিনি পাঠিয়েছেন, তাঁর কাছ থেকে পুরো লিংকটি আবার কপি করে নিন।");
        } else {
          openShared(text.replace(/\r\n?/g, "\n"));
        }
      }
      $("try").scrollIntoView();
    }
    window.addEventListener("hashchange", readHash);

    // ── "লিংক বানাও" ──
    function shareMessage(notes, link) {
      $("share-box").hidden = false;
      $("share-row").hidden = !link;
      $("share-link").value = link || "";
      $("share-copy").setAttribute("data-copy", link || "");
      $("share-notes").replaceChildren(...notes.map(([text, kind]) => {
        const li = document.createElement("li");
        li.textContent = text;
        if (kind) li.className = kind;
        return li;
      }));
    }
    async function makeLink() {
      const source = code.value.replace(/\r\n?/g, "\n");
      const refuse = (text) => shareMessage([[text, "bad"]]);
      if (!source.trim()) return refuse(T("pg.share.empty", "কোডের ঘর খালি, তাই শেয়ার করার কিছু নেই।"));
      if (new TextEncoder().encode(source).length > JN1_LIMIT) return refuse(T("pg.share.big", "কোডটা ১ MB এর বেশি, লিংক বানানো যাবে না। ফাইলটি সরাসরি পাঠান।"));
      const keys = matchLines(KEY_RE, source);
      if (keys) return refuse(T("pg.share.key", "এই লাইনে API চাবি বা গোপন টোকেনের মতো লেখা আছে, তাই লিংক বানানো হলো না। চাবিটা কোড থেকে সরিয়ে আবার চেষ্টা করুন। লাইন:") + " " + keys);
      if (!window.CompressionStream) return refuse(T("pg.share.old", "এই ব্রাউজারে লিংক বানানো যায় না। ব্রাউজার আপডেট করুন।"));
      const link = await encodeJn1(source);
      if (code.value.replace(/\r\n?/g, "\n") !== source) return;   // বানাতে বানাতে কোড বদলে গেছে
      if (link.length > MAX_LINK) return refuse(T("pg.share.long", "কোডটা লিংকের জন্য অনেক বড়। ফাইলটি সরাসরি পাঠান অথবা GitHub এ রাখুন।"));
      const notes = [];
      const passwords = matchLines(PASSWORD_RE, source.normalize("NFKC"));
      if (passwords) notes.push([T("pg.share.password", "সাবধান: পাসওয়ার্ডের মতো কিছু আছে। আসল পাসওয়ার্ড হলে লিংকটি কাউকে দেবেন না। লাইন:") + " " + passwords, "warn"]);
      if (link.length > WARN_LINK) notes.push([T("pg.share.warnlong", "লিংকটি লম্বা। কোনো কোনো অ্যাপে পাঠালে কেটে যেতে পারে।"), "warn"]);
      notes.push([T("pg.share.privacy", "কোডটা আছে লিংকের # এর পরের অংশে। ব্রাউজার এই অংশ সার্ভারে পাঠায় না। তবে লিংকটা যার কাছে যাবে, সে পুরো কোড পড়তে পারবে।")]);
      shareMessage(notes, link);
      $("share-link").select();
    }
    $("share").addEventListener("click", makeLink);
    $("share-close").addEventListener("click", () => { $("share-box").hidden = true; $("share").focus(); });
    $("share-link").addEventListener("focus", () => $("share-link").select());

    // ── ব্লক দিয়ে কোড ──
    // কোডের ঘর (#code) সবসময় আসল ঠিকানা: ▶ চালাও, লিংক আর অ্যান্ড্রয়েড অ্যাপ সেটাই পড়ে।
    // ব্লক বদলালে তবেই সেখানে লেখা হয়; শুধু দেখলে আপনার লেখা যেমন ছিল তেমনই থাকে।
    let blocks = null, blocksOn = false, blocksAsset = null;
    let loadingBlocks = false, writing = false;
    let blockStart = "", textStart = "", approved = null;
    const trimmed = (text) => String(text).replace(/\s+$/, "");

    function loadBlockFiles() {
      if (!blocksAsset) {
        const box = $("vsc");
        const css = document.createElement("link");
        css.rel = "stylesheet";
        css.href = box.dataset.blocksCss;
        document.head.appendChild(css);
        blocksAsset = new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = box.dataset.blocks;
          s.onload = resolve;
          s.onerror = () => { blocksAsset = null; s.remove(); css.remove(); reject(new Error("blocks.js")); };
          document.head.appendChild(s);
        });
      }
      return blocksAsset;
    }
    function write(text) {
      writing = true;
      code.value = text;
      code.dispatchEvent(new Event("input", { bubbles: true }));   // রং, ভুল খোঁজা আর অ্যাপ টের পায়
      writing = false;
    }
    function onBlocks(source) {
      if (loadingBlocks || !blocksOn) return;
      // "আগেরটা" চেপে শুরুর অবস্থায় ফিরলে আপনার নিজের লেখাটাই ফেরে
      write(source === blockStart ? textStart : source);
    }
    // এই কোড আমাদের দেওয়া উদাহরণ, নাকি আপনার নিজের হাতে লেখা?
    function isTyped(text) {
      const ex = EXAMPLES[current];
      return trimmed(text) !== trimmed(buildCode(current)) && (!ex.solution || trimmed(text) !== trimmed(ex.solution));
    }
    function loadBlocks() {
      loadingBlocks = true;
      textStart = code.value;
      blocks.setState(window.JosnaBlocks.fromCode(textStart), { fresh: true });
      blockStart = blocks.getCode();
      loadingBlocks = false;
      if (trimmed(blockStart) === trimmed(textStart) || !isTyped(textStart) || approved === trimmed(textStart)) return;
      if (window.confirm(T("pg.blocks.ask", "ব্লক বদলালে আপনার লেখা কোড ব্লকের সাজে নতুন করে লেখা হবে: ফাঁকা লাইন বা বন্ধনী বদলাতে পারে। ব্লক দিয়ে কোডে যাবেন?"))) {
        approved = trimmed(textStart);
      } else {
        setBlockMode(false);
      }
    }
    function showMode() {
      $("blocks-host").hidden = !blocksOn;
      $("editor-box").hidden = blocksOn;
      $("cursor").hidden = blocksOn;
      $("mode-text").setAttribute("aria-pressed", String(!blocksOn));
      $("mode-blocks").setAttribute("aria-pressed", String(blocksOn));
    }
    async function setBlockMode(on) {
      if (on === blocksOn) return;
      if (!on) { blocksOn = false; showMode(); paint(); return; }
      try { await loadBlockFiles(); } catch (e) {
        showLinkError("pg.blocks.fail", "ব্লকের ফাইল আনা যায়নি। ইন্টারনেট সংযোগ দেখে আবার চেষ্টা করুন।");
        return;
      }
      if (blocksOn) return;
      blocksOn = true;
      hidePopup(); hideSig();
      showMode();
      if (!blocks) {
        loadingBlocks = true;
        blocks = window.JosnaBlocks.mount($("blocks-host"), { onChange: onBlocks, digits: "bn" });
        loadingBlocks = false;
      }
      loadBlocks();
      startChecker();
    }
    $("mode-text").addEventListener("click", () => setBlockMode(false));
    $("mode-blocks").addEventListener("click", () => setBlockMode(true));
    // বাইরে থেকে কোড বসলে (অ্যান্ড্রয়েড অ্যাপ ফাইল খুললে) ব্লকও বদলায়
    code.addEventListener("input", () => { if (blocksOn && !writing) loadBlocks(); });
    code.addEventListener("input", () => { $("share-box").hidden = true; });
    $("blocks-host").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); showPane("ptab-out"); run(); }
    });
    $("problems").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-p]");
      if (b && blocksOn) blocks.highlight(allProblems()[+b.dataset.p].line);
    });

    open(0);
    readHash();
  }
})();
