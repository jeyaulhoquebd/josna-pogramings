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
      // ── বাংলা কোডের রং ──
      const KW = new Set(D.hl_keywords.flatMap((w) => w.split(" ")));
      const BI = new Set(D.hl_builtins);
      const WORD = /[\p{L}\p{M}\p{N}_‌‍]/u;
      function highlight(src) {
        let out = "", i = 0;
        const n = src.length;
        while (i < n) {
          const c = src[i];
          if (c === "#") {
            let j = src.indexOf("\n", i); if (j < 0) j = n;
            out += '<span class="c">' + esc(src.slice(i, j)) + "</span>"; i = j;
          } else if (c === '"' || c === "'") {
            const q = src.startsWith(c.repeat(3), i) ? c.repeat(3) : c;
            let j = i + q.length;
            while (j < n && !src.startsWith(q, j) && !(q.length === 1 && src[j] === "\n")) j += src[j] === "\\" ? 2 : 1;
            j = Math.min(n, src.startsWith(q, j) ? j + q.length : j);
            out += '<span class="s">' + esc(src.slice(i, j)) + "</span>"; i = j;
          } else if (/[0-9০-৯]/.test(c) && !WORD.test(src[i - 1] || " ")) {
            let j = i; while (j < n && /[0-9০-৯._a-fA-FxXoObBjJe]/.test(src[j])) j++;
            out += '<span class="n">' + esc(src.slice(i, j)) + "</span>"; i = j;
          } else if (WORD.test(c)) {
            let j = i; while (j < n && WORD.test(src[j])) j++;
            const w = src.slice(i, j).normalize("NFKC");
            const afterDot = src[i - 1] === ".";
            let rest = j; while (src[rest] === " ") rest++;
            let cls = "";
            if (!afterDot && KW.has(w)) cls = "k";
            else if (!afterDot && BI.has(w)) cls = "b";
            else if (src[rest] === "(") cls = "f";
            out += cls ? '<span class="' + cls + '">' + esc(src.slice(i, j)) + "</span>" : esc(src.slice(i, j));
            i = j;
          } else { out += esc(c); i++; }
        }
        return out;
      }
      const codeBlock = (src) => '<pre class="code">' + highlight(src.replace(/\n+$/, "")) + "</pre>";
      document.querySelectorAll("pre[data-hl]").forEach((p) => { p.innerHTML = highlight(p.textContent); });

      // ── খেলার মাঠের এডিটর ──
      const code = $("code"), hl = $("hl"), marks = $("marks"), gutter = $("gutter"), area = $("area");
      const pop = $("suggest"), popList = $("suggest-list"), popDoc = $("suggest-doc"), sigBox = $("sig");
      const ID = "[\\p{L}\\p{M}_][\\p{L}\\p{M}\\p{N}_\\u200c\\u200d]*";
      const re = (src, flags) => new RegExp(src, "u" + (flags || ""));
      let problems = [];          // টাইপ করার সময়ের ভুল (ব্রাউজারের পাইথন পরীক্ষক থেকে)
      let runtimeProblem = null;  // শেষবার চালানোর সময়ের ত্রুটি

      function syncScroll() {
        hl.scrollTop = marks.scrollTop = code.scrollTop;
        hl.scrollLeft = marks.scrollLeft = code.scrollLeft;
        gutter.scrollTop = code.scrollTop;
      }
      function allProblems() { return runtimeProblem ? problems.concat([runtimeProblem]) : problems; }

      // ভুলের নিচে লাল ঢেউ-দাগ, আর লাইন নম্বরে লাল চিহ্ন
      function paintMarks() {
        const lines = code.value.split("\n");
        const byLine = new Map();
        allProblems().forEach((p) => { if (!byLine.has(p.line)) byLine.set(p.line, []); byLine.get(p.line).push(p); });
        marks.innerHTML = lines.map((text, i) => {
          const ps = (byLine.get(i + 1) || []).slice().sort((a, b) => a.col - b.col);
          if (!ps.length) return esc(text);
          let out = "", pos = 0;
          ps.forEach((p) => {
            const s = Math.max(pos, Math.min(p.col || 0, text.length));
            const e = Math.max(s + 1, Math.min(p.end_col || 0, text.length));
            out += esc(text.slice(pos, s)) + '<span class="wave">' + esc(text.slice(s, e) || " ") + "</span>";
            pos = e;
          });
          return out + esc(text.slice(pos));
        }).join("\n") + "\n";
        gutter.innerHTML = lines.map((_, i) => "<div" + (byLine.has(i + 1) ? ' class="bad"' : "") + ">" + bn(i + 1) + "</div>").join("") + "<div></div>";
        syncScroll();
      }
      function paint() {
        hl.innerHTML = highlight(code.value) + "\n";
        $("lines").textContent = bn(code.value.split("\n").length) + " লাইন";
        paintMarks();
      }
      function setCode(src) {
        code.value = src.replace(/\s+$/, "") + "\n";
        runtimeProblem = null; problems = [];
        paint(); renderProblems(); scheduleCheck(0);
      }

      // কার্সরের পর্দার অবস্থান (একই ফন্টের অদৃশ্য নকল দিয়ে মাপা)
      const mirror = document.createElement("div");
      mirror.className = "mirror";
      mirror.setAttribute("aria-hidden", "true");
      area.appendChild(mirror);
      function caretXY(index) {
        mirror.textContent = code.value.slice(0, index);
        const m = document.createElement("span");
        m.textContent = "​";
        mirror.appendChild(m);
        return { x: m.offsetLeft - code.scrollLeft, y: m.offsetTop - code.scrollTop, h: m.offsetHeight || 25 };
      }

      // ── সাজেশন ──
      const STATEMENT = new Set(["যদি", "যতক্ষণ", "প্রতিটি", "কাজ", "শ্রেণী", "ফেরত", "আমদানি", "থেকে", "চেষ্টা", "থামো", "চালিয়েযাও",
        "পাস", "তোলো", "নিশ্চিত", "সাথে", "মুছো", "বৈশ্বিক", "অস্থানীয়", "মিলাও", "ক্ষেত্রে", "ফলন", "অসমলয়", "নাহলে", "নাহলে যদি", "ধরো", "অবশেষে"].map((w) => w.normalize("NFKC")));
      const EXPR = new Set(["এবং", "অথবা", "না", "মধ্যে", "হলো", "সত্য", "মিথ্যা", "কিছুনা", "লাম্বডা", "যদি", "নাহলে", "অপেক্ষা"].map((w) => w.normalize("NFKC")));
      const SPACE_AFTER = new Set(["যদি", "নাহলে যদি", "যতক্ষণ", "প্রতিটি", "কাজ", "শ্রেণী", "ফেরত", "আমদানি", "থেকে", "তোলো", "নিশ্চিত", "সাথে", "মুছো",
        "এবং", "অথবা", "না", "মধ্যে", "হলো", "হিসেবে", "ধরো", "লাম্বডা", "ফলন", "মিলাও", "ক্ষেত্রে", "বৈশ্বিক"].map((w) => w.normalize("NFKC")));
      const COLON_AFTER = new Set(["নাহলে", "চেষ্টা", "অবশেষে", "অন্যথায়"].map((w) => w.normalize("NFKC")));
      const BLOCK_NEXT = { "যদি": ["নাহলে যদি", "নাহলে"], "নাহলে যদি": ["নাহলে যদি", "নাহলে"], "চেষ্টা": ["ধরো", "অবশেষে"],
        "ধরো": ["ধরো", "অবশেষে"], "প্রতিটি": ["নাহলে"], "যতক্ষণ": ["নাহলে"] };
      const PY_MODULES = ["math", "random", "json", "os", "sys", "time", "datetime", "re", "collections", "itertools", "statistics",
        "string", "csv", "pathlib", "urllib", "numpy", "pandas", "sklearn", "torch"];

      const KW_ITEMS = D.keywords.map((k) => ({ label: k.bn, kind: "কিওয়ার্ড", detail: k.en, doc: k.desc + "\n\n" + k.example,
        keys: [k.bn, k.en].concat(k.roman.split(" ")), insert: k.bn, rank: 3 }));
      const KW_BY = new Map(KW_ITEMS.map((k) => [k.label.normalize("NFKC"), k]));
      const BI_ITEMS = D.builtins.map((b) => ({ label: b.bn, kind: b.is_class ? "শ্রেণী" : "কাজ", detail: b.en || "",
        doc: b.bn + "(" + b.params.join(", ") + ")\n" + b.desc + (b.example ? "\n\n" + b.example : ""),
        keys: [b.bn, b.en || ""], insert: b.bn, call: !b.is_class, rank: 4 }));
      const BI_BY = new Map(D.builtins.map((b) => [b.bn.normalize("NFKC"), b]));
      const METHOD_ITEMS = D.methods.map((m) => ({ label: m.bn, kind: "মেথড", detail: "." + m.en + "()", doc: m.desc,
        keys: [m.bn, m.en], insert: m.bn, call: true, rank: 2 }));
      const MODULES = new Map(D.modules.map((m) => [m.name.normalize("NFKC"), m]));
      const memberItems = (mod) => mod.members.map((m) => ({ label: m.name, kind: m.kind, detail: m.params ? "(" + m.params.join(", ") + ")" : "",
        doc: (m.doc || "").trim(), keys: [m.name], insert: m.name, call: m.kind !== "মান", rank: 2 }));
      const moduleNameItems = () => D.modules.map((m) => ({ label: m.name, kind: "জোছনা", detail: "", doc: m.summary, keys: [m.name], insert: m.name, rank: 1 }))
        .concat(PY_MODULES.map((n) => ({ label: n, kind: "পাইথন", detail: "", doc: "", keys: [n], insert: n, rank: 5 })));

      // কোডের ভিতরে কোন নাম কোথায় তৈরি হয়েছে (সাজেশন আর প্যারামিটারের ইঙ্গিতের জন্য)
      function scanDoc(src) {
        const names = new Map(), imports = new Map(), funcs = new Map(), selfAttrs = new Set();
        const add = (n, kind) => { n = n.normalize("NFKC"); if (!KW_BY.has(n) && !names.has(n)) names.set(n, kind); };
        src.split("\n").forEach((line) => {
          let m;
          if ((m = line.match(re("^\\s*(?:অসমলয়\\s+)?(?:কাজ|ফাংশন|def)\\s+(" + ID + ")\\s*\\(([^)]*)")))) {
            names.set(m[1].normalize("NFKC"), "কাজ");
            const params = m[2].split(",").map((s) => s.trim()).filter(Boolean);
            funcs.set(m[1].normalize("NFKC"), params.filter((p) => !/^(নিজ|self)$/.test(p)));
            params.forEach((p) => { const n = p.replace(/^\*+/, "").split("=")[0].trim(); if (n) add(n, "প্যারামিটার"); });
          } else if ((m = line.match(re("^\\s*(?:শ্রেণী|শ্রেণি|class)\\s+(" + ID + ")")))) {
            names.set(m[1].normalize("NFKC"), "শ্রেণী");
          } else if ((m = line.match(re("^\\s*(?:আমদানি|import)\\s+(" + ID + "(?:\\." + ID + ")*)(?:\\s+(?:হিসেবে|as)\\s+(" + ID + "))?")))) {
            const local = (m[2] || m[1].split(".")[0]).normalize("NFKC");
            imports.set(local, (m[2] ? m[1] : m[1].split(".")[0]).normalize("NFKC"));
            names.set(local, "মডিউল");
          } else if ((m = line.match(re("^\\s*(?:থেকে|from)\\s+(" + ID + ")\\s+(?:আমদানি|import)\\s+(.+)")))) {
            m[2].replace(/[()]/g, "").split(",").forEach((part) => { const bits = part.trim().split(/\s+/); const local = bits[bits.length - 1]; if (local && local !== "*") add(local, "নাম"); });
          } else if ((m = line.match(re("^\\s*(?:প্রতিটি|for)\\s+(.+?)\\s+(?:মধ্যে|in)(?=\\s|:|$)")))) {
            (m[1].match(re(ID, "g")) || []).forEach((n) => add(n, "চলক"));
          } else if ((m = line.match(re("^\\s*((?:" + ID + "\\s*,\\s*)*" + ID + ")\\s*[-+*/%]?=(?!=)")))) {
            (m[1].match(re(ID, "g")) || []).forEach((n) => add(n, "চলক"));
          }
          for (const a of line.matchAll(re("(?:নিজ|self)\\.(" + ID + ")\\s*=(?!=)", "g"))) selfAttrs.add(a[1].normalize("NFKC"));
        });
        return { names, imports, funcs, selfAttrs };
      }

      function inStringOrComment(prefix) {
        let quote = null;
        for (let i = 0; i < prefix.length; i++) {
          const c = prefix[i];
          if (quote) {
            if (c === "\\") { i++; continue; }
            if (prefix.startsWith(quote, i)) { i += quote.length - 1; quote = null; }
          } else if (c === "#") return true;
          else if (c === '"' || c === "'") { quote = prefix.startsWith(c.repeat(3), i) ? c.repeat(3) : c; i += quote.length - 1; }
        }
        return quote !== null;
      }

      function previousBlockWord(text, lineStart, indent) {
        const lines = text.slice(0, Math.max(0, lineStart - 1)).split("\n");
        for (let i = lines.length - 1; i >= 0; i--) {
          const l = lines[i];
          if (!l.trim() || l.trim().startsWith("#")) continue;
          const ind = l.length - l.trimStart().length;
          if (ind < indent) return null;
          if (ind === indent) {
            const t = l.trim().normalize("NFKC");
            if (/^(নাহলে|না\s+হলে)\s+যদি/u.test(t)) return "নাহলে যদি";
            const w = (t.match(re("^" + ID)) || [""])[0];
            return w;
          }
        }
        return null;
      }

      function score(item, q) {
        if (!q) return 0;
        let best = -1;
        for (const key of item.keys) {
          if (!key) continue;
          const k = key.normalize("NFKC").toLowerCase();
          if (k === q) best = Math.max(best, 4);
          else if (k.startsWith(q)) best = Math.max(best, 3);
          else if (q.length >= 2 && k.includes(q)) best = Math.max(best, 1);
        }
        return best;
      }

      function computeSuggestions() {
        const pos = code.selectionStart;
        if (pos !== code.selectionEnd) return null;
        const text = code.value;
        const lineStart = text.lastIndexOf("\n", pos - 1) + 1;
        const before = text.slice(lineStart, pos);
        if (inStringOrComment(before)) return null;
        const word = (before.match(/[\p{L}\p{M}\p{N}_‌‍]*$/u) || [""])[0];
        if (/^[\p{N}]/u.test(word)) return null;
        const pre = before.slice(0, before.length - word.length);
        const preN = pre.normalize("NFKC");
        const atStart = pre.trim() === "";
        const doc = scanDoc(text);
        let items = [];
        let strong = false;
        let m;
        if (pre.endsWith(".")) {
          const expr = ((pre.slice(0, -1).match(re("(" + ID + "(?:\\." + ID + ")*)$")) || [])[1] || "").normalize("NFKC");
          const root = expr.split(".")[0];
          if (root === "নিজ" || root === "self") {
            items = [...doc.selfAttrs].map((n) => ({ label: n, kind: "বৈশিষ্ট্য", detail: "", doc: "", keys: [n], insert: n, rank: 1 }))
              .concat([...doc.funcs.keys()].map((n) => ({ label: n, kind: "মেথড", detail: "(" + doc.funcs.get(n).join(", ") + ")", doc: "", keys: [n], insert: n, call: true, rank: 2 })));
          } else if (doc.imports.has(root) && MODULES.has(doc.imports.get(root))) {
            items = memberItems(MODULES.get(doc.imports.get(root)));
          } else if (doc.imports.has(root) || /^[\p{N}]/u.test(expr)) {
            return null;   // পাইথনের লাইব্রেরির জিনিসের তালিকা এখানে নেই
          } else {
            items = METHOD_ITEMS;
          }
          strong = true;
        } else if ((m = preN.match(re("^\\s*(?:থেকে|from)\\s+(" + ID + ")\\s+(?:আমদানি|import)\\s+\\(?\\s*(?:" + ID + "\\s*,\\s*)*$")))) {
          items = MODULES.has(m[1]) ? memberItems(MODULES.get(m[1])) : [];
          strong = true;
        } else if (re("^\\s*(?:আমদানি|import|থেকে|from)\\s+$").test(preN)) {
          items = moduleNameItems();
          strong = true;
        } else {
          // প্রসঙ্গ বুঝে পরের শব্দ
          let next = null;
          if (re("^\\s*(?:অসমলয়\\s+)?(?:প্রতিটি|for)\\s+" + ID + "(?:\\s*,\\s*" + ID + ")*\\s+$").test(preN)) next = "মধ্যে";
          else if (re("^\\s*(?:থেকে|from)\\s+" + ID + "(?:\\." + ID + ")*\\s+$").test(preN)) next = "আমদানি";
          else if (re("^\\s*(?:আমদানি|import)\\s+" + ID + "(?:\\." + ID + ")*\\s+$").test(preN)) next = "হিসেবে";
          else if (re("^\\s*(?:ধরো|except)\\s+" + ID + "\\s+$").test(preN)) next = "হিসেবে";
          else if (/^\s*(?:নাহলে|না\s+হলে)\s+$/u.test(preN)) next = "যদি";
          if (next) {
            const k = KW_BY.get(next.normalize("NFKC")) || { label: next, keys: [next], doc: "" };
            items.push(Object.assign({}, k, { insert: next, rank: -1, kind: "পরের শব্দ", after: " " }));
            strong = true;
          }
          if (!word && !strong) return null;
          if (word || !strong) {
            const follow = atStart ? (BLOCK_NEXT[previousBlockWord(text, lineStart, pre.length)] || []) : [];
            KW_ITEMS.forEach((k) => {
              const n = k.label.normalize("NFKC");
              if (!(atStart ? (STATEMENT.has(n) || EXPR.has(n)) : EXPR.has(n))) return;
              const extra = atStart && COLON_AFTER.has(n) ? ":" : (SPACE_AFTER.has(n) ? " " : "");
              items.push(Object.assign({}, k, { rank: follow.includes(n) ? 0 : 3, after: extra }));
            });
            doc.names.forEach((kind, n) => {
              if (n === word.normalize("NFKC")) return;
              const call = kind === "কাজ" || kind === "শ্রেণী";
              const detail = doc.funcs.has(n) ? "(" + doc.funcs.get(n).join(", ") + ")" : "";
              items.push({ label: n, kind, detail, doc: "", keys: [n], insert: n, call, rank: 2 });
            });
            items = items.concat(BI_ITEMS);
          }
        }
        const q = word.normalize("NFKC").toLowerCase();
        const seen = new Set();
        const ranked = items.map((it) => ({ it, s: score(it, q) }))
          .filter((x) => x.s >= 0 && !seen.has(x.it.label) && seen.add(x.it.label))
          .sort((a, b) => (b.s - a.s) || (a.it.rank - b.it.rank) || (a.it.label.length - b.it.label.length))
          .slice(0, 40).map((x) => x.it);
        if (!ranked.length) return null;
        if (ranked.length === 1 && ranked[0].label.normalize("NFKC") === word.normalize("NFKC") && !ranked[0].after) return null;
        return { items: ranked, start: pos - word.length, word };
      }

      let popState = null;   // { items, index, start }
      function hidePopup() { pop.hidden = true; popState = null; code.removeAttribute("aria-activedescendant"); }
      function renderPopup() {
        const { items, index, word } = popState;
        const q = word.normalize("NFKC");
        popList.innerHTML = items.map((it, i) => {
          const lbl = it.label.normalize("NFKC");
          let label = esc(it.label);
          if (q && lbl.startsWith(q)) {
            // মোটা অংশ পুরো অক্ষর পর্যন্ত বাড়াও: কার-চিহ্ন বা যুক্তাক্ষর মাঝখানে কাটলে "গ◌োল" দেখায়
            let n = q.length;
            while (n < lbl.length && (/[\p{M}‌‍]/u.test(lbl[n]) || lbl[n - 1] === "্")) n++;
            label = "<b>" + esc(lbl.slice(0, n)) + "</b>" + esc(lbl.slice(n));
          }
          return '<li role="option" id="sg-' + i + '" data-i="' + i + '" aria-selected="' + (i === index) + '"><span class="lbl">' + label +
            '</span><span class="kind">' + esc(it.kind) + '</span><span class="det">' + esc(it.detail || "") + "</span></li>";
        }).join("");
        popDoc.textContent = items[index].doc || "";
        code.setAttribute("aria-activedescendant", "sg-" + index);
        const sel = popList.children[index];
        if (sel) sel.scrollIntoView({ block: "nearest" });
      }
      function placeFloating(el, index, above) {
        const xy = caretXY(index);
        const maxLeft = Math.max(0, area.clientWidth - el.offsetWidth - 6);
        el.style.left = Math.max(4, Math.min(xy.x, maxLeft)) + "px";
        let top = above ? xy.y - el.offsetHeight - 4 : xy.y + xy.h + 2;
        if (!above && top + el.offsetHeight > area.clientHeight && xy.y - el.offsetHeight > 0) top = xy.y - el.offsetHeight - 2;
        if (above && top < 0) top = xy.y + xy.h + 4;
        el.style.top = top + "px";
      }
      function updatePopup() {
        const found = computeSuggestions();
        if (!found) { hidePopup(); return; }
        popState = { items: found.items, index: 0, start: found.start, word: found.word };
        pop.hidden = false;
        renderPopup();
        placeFloating(pop, found.start, false);
      }
      function accept(item) {
        code.focus();   // মোবাইলে তালিকায় চাপ দিলে লেখার বাক্স ফোকাস হারাতে পারে
        const end = code.selectionStart;
        let insert = item.insert;
        let back = 0;
        if (item.call && code.value[end] !== "(") { insert += "()"; back = 1; }
        else if (item.after && code.value[end] !== item.after) insert += item.after;
        code.setRangeText(insert, popState.start, end, "end");
        code.selectionStart = code.selectionEnd = code.selectionEnd - back;
        hidePopup();
        afterEdit();
        if (item.after === " ") updatePopup();   // যেমন "আমদানি " এর পরে লাইব্রেরির তালিকা
      }
      // কম্পিউটারে মাউস চাপলেই বসে; মোবাইলে আঙুল তুললে (click) — যাতে তালিকা স্ক্রল করা যায়।
      // pointerdown আটকালে লেখার বাক্স ফোকাস হারায় না, তাই মোবাইলের কিবোর্ডও বন্ধ হয় না।
      popList.addEventListener("pointerdown", (e) => {
        if (!e.target.closest("li") || !popState) return;
        e.preventDefault();
        if (e.pointerType === "mouse") { popList.dataset.took = "1"; accept(popState.items[+e.target.closest("li").dataset.i]); }
      });
      popList.addEventListener("mousedown", (e) => e.preventDefault());
      popList.addEventListener("click", (e) => {
        if (popList.dataset.took) { delete popList.dataset.took; return; }
        const li = e.target.closest("li");
        if (!li || !popState) return;
        accept(popState.items[+li.dataset.i]);
      });

      // ── প্যারামিটারের ইঙ্গিত: দেখাও( লিখলে কী কী দিতে হয় ──
      function callInfo() {
        const pos = code.selectionStart, text = code.value, stop = Math.max(0, pos - 800);
        let depth = 0, commas = 0;
        for (let i = pos - 1; i >= stop; i--) {
          const c = text[i];
          if (c === '"' || c === "'") {
            const j = text.lastIndexOf(c, i - 1);
            if (j >= stop && text.lastIndexOf("\n", i - 1) < j) { i = j; continue; }
          }
          if (c === ")" || c === "]" || c === "}") depth++;
          else if (c === "(" || c === "[" || c === "{") {
            if (depth === 0) {
              if (c !== "(") return null;
              const name = (text.slice(Math.max(0, i - 120), i).match(re("(" + ID + "(?:\\." + ID + ")*)\\s*$")) || [])[1];
              return name ? { name: name.normalize("NFKC"), commas, open: i } : null;
            }
            depth--;
          } else if (c === "," && depth === 0) commas++;
        }
        return null;
      }
      function signatureFor(name, doc) {
        const parts = name.split(".");
        const last = parts[parts.length - 1];
        if (parts.length === 1) {
          const b = BI_BY.get(name);
          if (b) return { label: name, params: b.params, doc: b.desc };
          if (doc.funcs.has(name)) return { label: name, params: doc.funcs.get(name), doc: "" };
          return null;
        }
        const mod = doc.imports.get(parts[0]);
        if (mod && MODULES.has(mod)) {
          const m = MODULES.get(mod).members.find((x) => x.name.normalize("NFKC") === last);
          if (m && m.params) return { label: last, params: m.params, doc: (m.doc || "").split("\n")[0] };
        }
        if (parts[0] === "নিজ" || parts[0] === "self") {
          if (doc.funcs.has(last)) return { label: last, params: doc.funcs.get(last), doc: "" };
        }
        return null;
      }
      function hideSig() { sigBox.hidden = true; }
      function updateSignature() {
        const info = callInfo();
        const s = info && signatureFor(info.name, scanDoc(code.value));
        if (!s) { hideSig(); return; }
        let active = info.commas;
        const star = s.params.findIndex((p) => p.startsWith("*") && !p.startsWith("**"));
        if (star >= 0 && active > star) active = star;
        const typed = code.value.slice(code.value.lastIndexOf(info.commas ? "," : "(", code.selectionStart - 1) + 1, code.selectionStart);
        const kw = (typed.match(re("^\\s*(" + ID + ")\\s*=(?!=)")) || [])[1];
        if (kw) { const k = s.params.findIndex((p) => p.replace(/^\*+/, "").split("=")[0].trim() === kw.normalize("NFKC")); if (k >= 0) active = k; }
        sigBox.innerHTML = esc(s.label) + "(" + s.params.map((p, i) => (i === active ? "<b>" + esc(p) + "</b>" : esc(p))).join(", ") + ")" +
          (s.doc ? "<small>" + esc(s.doc) + "</small>" : "");
        sigBox.hidden = false;
        placeFloating(sigBox, info.open, true);
      }

      // ── সম্পাদনার ঘটনা ──
      function afterEdit() {
        if (runtimeProblem) { runtimeProblem = null; renderProblems(); }  // কোড বদলালে পুরনো চালানোর ত্রুটি আর প্রযোজ্য নয়
        paint();
        updateSignature();
        scheduleCheck();
      }
      // মোবাইলের কিবোর্ড (Gboard, Samsung, SwiftKey) পুরো শব্দটা "composition" হিসেবে লেখে —
      // তখনও সাজেশন দেখাতে হবে, নাহলে মোবাইলে সাজেশন কখনো আসে না
      let composing = false;
      code.addEventListener("compositionstart", () => { composing = true; });
      code.addEventListener("input", (e) => {
        afterEdit();
        const typed = e.data || "";
        const deleting = (e.inputType || "").startsWith("delete");
        if (/[\p{L}\p{M}_.]/u.test(typed.slice(-1)) || (typed === " " ) || (deleting && popState)) updatePopup();
        else hidePopup();
      });
      code.addEventListener("compositionend", () => { composing = false; updatePopup(); });
      code.addEventListener("scroll", () => { syncScroll(); hidePopup(); hideSig(); });
      code.addEventListener("blur", () => setTimeout(() => { hidePopup(); hideSig(); }, 150));
      code.addEventListener("click", () => { hidePopup(); updateSignature(); });
      code.addEventListener("keyup", (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight" || e.key === "Home" || e.key === "End") updateSignature(); });
      const touchScreen = matchMedia("(pointer: coarse)").matches;
      code.addEventListener("keydown", (e) => {
        // কিবোর্ড শব্দ গড়ছে (IME): তার Enter/তীর তারই, আমাদের নয়। মোবাইলে Enter মানে নতুন লাইন — সাজেশন বসে আঙুলের চাপে।
        if (e.isComposing || composing || e.keyCode === 229) return;
        if (popState && touchScreen && e.key === "Enter") hidePopup();
        if (popState) {
          const n = popState.items.length;
          if (e.key === "ArrowDown") { e.preventDefault(); popState.index = (popState.index + 1) % n; renderPopup(); return; }
          if (e.key === "ArrowUp") { e.preventDefault(); popState.index = (popState.index - 1 + n) % n; renderPopup(); return; }
          if (e.key === "Enter" || e.key === "Tab") {
            if (!(e.ctrlKey || e.metaKey)) { e.preventDefault(); accept(popState.items[popState.index]); return; }
          }
          if (e.key === "Escape") { e.preventDefault(); hidePopup(); return; }
        }
        if (e.key === "Escape" && !sigBox.hidden) { e.preventDefault(); hideSig(); return; }
        if (e.key === " " && (e.ctrlKey || e.metaKey)) { e.preventDefault(); updatePopup(); return; }
        if (e.key === "Tab") {
          e.preventDefault();
          const s = code.selectionStart;
          if (e.shiftKey) {
            const ls = code.value.lastIndexOf("\n", s - 1) + 1;
            const spaces = (code.value.slice(ls).match(/^ {1,4}/) || [""])[0].length;
            if (spaces) { code.setRangeText("", ls, ls + spaces, "end"); code.selectionStart = code.selectionEnd = Math.max(ls, s - spaces); }
          } else {
            code.setRangeText("    ", s, code.selectionEnd, "end");
          }
          afterEdit();
        } else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
          e.preventDefault(); run();
        } else if (e.key === "Enter") {
          // নতুন লাইনে আগের ইন্ডেন্ট রাখো, : এর পরে চার স্পেস বাড়াও, ফেরত/থামো এর পরে কমাও
          const s = code.selectionStart;
          const lineStart = code.value.lastIndexOf("\n", s - 1) + 1;
          const line = code.value.slice(lineStart, s);
          let indent = (line.match(/^\s*/) || [""])[0];
          if (/:\s*(#.*)?$/.test(line)) indent += "    ";
          else if (/^\s*(ফেরত|থামো|চালিয়েযাও|পাস|তোলো|return|break|continue|pass|raise)\b/u.test(line.normalize("NFKC"))) indent = indent.slice(0, Math.max(0, indent.length - 4));
          e.preventDefault();
          code.setRangeText("\n" + indent, s, code.selectionEnd, "end");
          afterEdit();
          hidePopup();
        }
      });

      // ── টাইপ করার সময় ভুল খোঁজা (ব্রাউজারের পাইথন দিয়ে) ──
      let checkTimer = null;
      let checkerState = "loading";   // loading | ready | failed
      function scheduleCheck(delay) {
        clearTimeout(checkTimer);
        checkTimer = setTimeout(runCheck, delay === undefined ? 450 : delay);
      }
      // পাইথন আলাদা থ্রেডে (Web Worker) চলে, তাই উত্তর আসে পরে; একবারে একটাই পরীক্ষা চলে
      let checkBusy = false, checkAgain = false;
      async function runCheck() {
        if (!py) return;
        if (checkBusy) { checkAgain = true; return; }
        checkBusy = true;
        const src = code.value;
        let res = "[]";
        try { res = await py.check(src); } catch (err) { res = "[]"; }
        checkBusy = false;
        if (code.value === src) {
          try { problems = JSON.parse(res); } catch (err) { problems = []; }
          paintMarks();
          renderProblems();
        }
        if (checkAgain || code.value !== src) { checkAgain = false; scheduleCheck(250); }
      }
      function lineIndex(line) {
        let idx = 0;
        for (let i = 1; i < line; i++) { const j = code.value.indexOf("\n", idx); if (j < 0) break; idx = j + 1; }
        return idx;
      }
      function renderProblems() {
        if (typeof onProblems === "function") onProblems(checkerState === "ready" ? allProblems() : null);
        const box = $("problems");
        if (checkerState === "loading") { box.innerHTML = '<span class="wait">ভুল খোঁজার ব্যবস্থা চালু হচ্ছে… (প্রথমবার কয়েক সেকেন্ড লাগে)</span>'; return; }
        if (checkerState === "failed") { box.innerHTML = '<span class="wait">এই পাতায় টাইপ করার সময় ভুল খোঁজা চালু করা যায়নি — ইন্টারনেট সংযোগ দেখুন। সাজেশন তবু কাজ করবে।</span>'; return; }
        const all = allProblems();
        if (!all.length) { box.innerHTML = '<span class="ok">✓ কোনো ভুল পাওয়া যায়নি</span>'; return; }
        box.innerHTML = all.slice(0, 6).map((p, i) =>
          '<button type="button" data-p="' + i + '"><span class="where">লাইন ' + bn(p.line) + "</span>" +
          esc((p.runtime ? "চালানোর সময়: " : "") + String(p.message).split("\n").join(" — ")) + "</button>").join("") +
          (all.length > 6 ? '<span class="wait">আরও ' + bn(all.length - 6) + "টি…</span>" : "");
      }
      $("problems").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-p]");
        if (!b) return;
        const p = allProblems()[+b.dataset.p];
        const start = lineIndex(p.line) + (p.col || 0);
        code.focus();
        code.setSelectionRange(start, start + Math.max(1, (p.end_col || 0) - (p.col || 0)));
        const xy = caretXY(start);
        if (xy.y < 0 || xy.y > code.clientHeight - xy.h) code.scrollTop += xy.y - code.clientHeight / 3;
        syncScroll();
      });

      // ── ফলাফল: সাধারণ লেখা, ত্রুটি, আর টেবিল/চার্ট ──
      const out = $("out");
      function addText(text, cls) {
        const span = document.createElement("span");
        if (cls) span.className = cls;
        span.textContent = text;
        out.appendChild(span);
      }
      function addLine(line, cls) {
        const at = line.indexOf("\u001eJOSNA:");
        const end = line.indexOf("\u001f", at);
        if (at >= 0 && end > at) {
          if (at > 0) addText(line.slice(0, at), cls);
          try { addRich(JSON.parse(line.slice(at + 7, end))); } catch (e) { /* ভাঙা চিহ্ন */ }
          const rest = line.slice(end + 1);
          if (rest) addText(rest + "\n", cls);
          return;
        }
        addText(line + "\n", cls);
      }
      function addRich(p) {
        if (p.kind === "svg") {
          const img = document.createElement("img");
          img.alt = p.title || "চার্ট";
          img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(p.svg);
          out.appendChild(img);
        } else if (p.kind === "table") {
          const t = document.createElement("table");
          if (p.title) { const cap = t.createCaption(); cap.textContent = p.title; }
          const head = t.createTHead().insertRow();
          p.columns.forEach((c) => { const th = document.createElement("th"); th.textContent = c; head.appendChild(th); });
          const body = t.createTBody();
          p.rows.forEach((r) => { const tr = body.insertRow(); r.forEach((v) => { tr.insertCell().textContent = v; }); });
          out.appendChild(t);
        }
      }

      // ── ব্রাউজারে পাইথন (Pyodide) ──
      const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@0.26.4/";
      const SETUP = [
        "import sys, os, builtins",
        "sys.path.insert(0, '/josna_pkg')",
        "os.environ['JOSNA_PANEL'] = '1'",
        "os.environ['JOSNA_NO_BROWSER'] = '1'",
        "os.makedirs('/home/pyodide', exist_ok=True); os.chdir('/home/pyodide')",
        "import josna",
        "from josna.runtime import setup as _setup",
        "_setup()",
        "from josna.errors import format_error as _format_error, error_location as _error_location",
        "import json as _json",
        "from dataclasses import asdict as _asdict",
        "from josna.checker import check_source as _check_source",
        "_josna_last_error = None",
        "def _josna_check(code):",
        "    try:",
        "        return _json.dumps([_asdict(p) for p in _check_source(code, '<জোছনা খেলার মাঠ>')], ensure_ascii=False)",
        "    except Exception:",
        "        return '[]'",
        "from josna.convert import convert_pasted as _convert_pasted",
        "def _josna_convert(text):",
        "    try:",
        "        return _json.dumps(list(_convert_pasted(text, True)), ensure_ascii=False)",
        "    except Exception:",
        "        return _json.dumps([False, text], ensure_ascii=False)",
        "def _josna_run(code, stdin_text):",
        "    global _josna_last_error",
        "    _josna_last_error = None",
        "    answers = list(reversed(stdin_text.split('\\n'))) if stdin_text else []",
        "    def _input(prompt=''):",
        "        sys.stdout.write(str(prompt))",
        "        if not answers:",
        "            sys.stdout.write('\\n')",
        "            raise EOFError('ইনপুট বাক্সে আর কোনো উত্তর নেই — কোডের নিচের ইনপুট বাক্সে প্রতি লাইনে একটি উত্তর লিখুন')",
        "        value = answers.pop()",
        "        sys.stdout.write(value + '\\n')",
        "        return value",
        "    builtins.input = _input",
        "    setattr(builtins, 'ইনপুট', _input)",
        "    ns = {'__name__': '__main__', '__builtins__': builtins}",
        "    try:",
        "        josna.run_source(code, '<জোছনা খেলার মাঠ>', ns)",
        "    except SystemExit:",
        "        pass",
        "    except BaseException as e:",
        "        sys.stderr.write(_format_error(e, e.__traceback__))",
        "        try:",
        "            _josna_last_error = _json.dumps(_error_location(e, e.__traceback__), ensure_ascii=False)",
        "        except Exception:",
        "            _josna_last_error = None",
        "    sys.stdout.flush(); sys.stderr.flush()",
      ].join("\n");
      let py = null, loading = null;
      const status = $("status");
      function setStatus(text, cls) { status.textContent = text; status.className = "status" + (cls ? " " + cls : ""); }
      // পাইথন পাতার মূল থ্রেডে নয়, আলাদা Web Worker এ চলে: চালু হতে যত সময়ই লাগুক, পাতা
      // (স্ক্রল, টাইপ, ছোঁয়া) আটকায় না — মোবাইলে এটাই সবচেয়ে বড় পার্থক্য।
      const WORKER_SRC = [
        "let py = null;",
        "onmessage = async (e) => {",
        "  const m = e.data;",
        "  if (m.type === 'init') {",
        "    try {",
        "      importScripts(m.indexURL + 'pyodide.js');",
        "      py = await loadPyodide({ indexURL: m.indexURL });",
        "      for (const [file, text] of Object.entries(m.files)) {",
        "        const full = '/josna_pkg/' + file;",
        "        py.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));",
        "        py.FS.writeFile(full, text);",
        "      }",
        "      py.setStdout({ batched: (line) => postMessage({ type: 'out', line }) });",
        "      py.setStderr({ batched: (line) => postMessage({ type: 'err', line }) });",
        "      py.runPython(m.setup);",
        "      postMessage({ type: 'ready' });",
        "    } catch (err) { postMessage({ type: 'fail', message: String(err) }); }",
        "  } else if (m.type === 'check') {",
        "    let r = '[]';",
        "    try { r = py.globals.get('_josna_check')(m.code); } catch (err) { r = '[]'; }",
        "    postMessage({ type: 'checked', id: m.id, result: r });",
        "  } else if (m.type === 'convert') {",
        "    let r = null;",
        "    try { r = py.globals.get('_josna_convert')(m.code); } catch (err) { r = null; }",
        "    postMessage({ type: 'converted', id: m.id, result: r });",
        "  } else if (m.type === 'run') {",
        "    try { py.globals.get('_josna_run')(m.code, m.stdin); } catch (err) { postMessage({ type: 'err', line: String(err) }); }",
        "    let loc = null;",
        "    try { loc = py.globals.get('_josna_last_error') || null; } catch (err) { loc = null; }",
        "    postMessage({ type: 'ran', id: m.id, lastError: loc });",
        "  }",
        "};",
      ].join("\n");
      async function josnaFiles() {
        if (typeof ensureFiles === "function") await ensureFiles();   // ওয়েবসাইট জোছনার ফাইল দরকারের সময় আনে
        return D.files;
      }
      function workerPython() {
        return new Promise(async (resolve, reject) => {
          let files;
          try { files = await josnaFiles(); } catch (err) { reject(err); return; }
          let w;
          try { w = new Worker(URL.createObjectURL(new Blob([WORKER_SRC], { type: "text/javascript" }))); } catch (err) { reject(err); return; }
          const waiting = new Map();
          let nextId = 1;
          const ask = (msg) => new Promise((res) => { const id = nextId++; waiting.set(id, res); w.postMessage(Object.assign({ id }, msg)); });
          w.onmessage = (e) => {
            const m = e.data;
            if (m.type === "out") addLine(m.line);
            else if (m.type === "err") addLine(m.line, "err");
            else if (m.type === "ready") resolve({
              check: (src) => ask({ type: "check", code: src }).then((r) => r.result),
              convert: (src) => ask({ type: "convert", code: src }).then((r) => r.result),
              run: (src, stdin) => ask({ type: "run", code: src, stdin }).then((r) => r.lastError),
            });
            else if (m.type === "fail") reject(new Error(m.message));
            else if (waiting.has(m.id)) { const res = waiting.get(m.id); waiting.delete(m.id); res(m); }
          };
          w.onerror = (e) => reject(new Error(e.message || "worker"));
          w.postMessage({ type: "init", indexURL: PYODIDE, files, setup: SETUP });
        });
      }
      function mainThreadPython() {   // Web Worker না চললে আগের মতো পাতার ভিতরেই
        return new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = PYODIDE + "pyodide.js";
          s.onerror = () => reject(new Error("pyodide.js লোড হয়নি"));
          s.onload = async () => {
            try {
              const p = await window.loadPyodide({ indexURL: PYODIDE });
              const files = await josnaFiles();
              for (const [file, text] of Object.entries(files)) {
                const full = "/josna_pkg/" + file;
                p.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
                p.FS.writeFile(full, text);
              }
              p.setStdout({ batched: (line) => addLine(line) });
              p.setStderr({ batched: (line) => addLine(line, "err") });
              p.runPython(SETUP);
              resolve({
                check: async (src) => p.globals.get("_josna_check")(src),
                convert: async (src) => p.globals.get("_josna_convert")(src),
                run: async (src, stdin) => { p.globals.get("_josna_run")(src, stdin); return p.globals.get("_josna_last_error") || null; },
              });
            } catch (err) { reject(err); }
          };
          document.head.appendChild(s);
        });
      }
      function loadPython() {
        if (loading) return loading;
        setStatus("পাইথন লোড হচ্ছে… (প্রথমবার ১০–২০ সেকেন্ড)");
        loading = (window.Worker ? workerPython().catch(() => mainThreadPython()) : mainThreadPython());
        return loading;
      }
      async function run() {
        const btn = $("run");
        btn.disabled = true;
        out.innerHTML = "";
        if (typeof onRunStart === "function") onRunStart();   // অন্য পাতা (ওয়েবসাইট) এখানে কিছু যোগ করতে পারে
        try {
          if (!py) setStatus("পাইথন লোড হচ্ছে… (প্রথমবার ১০–২০ সেকেন্ড)");
          py = py || await loadPython();
          if (checkerState !== "ready") { checkerState = "ready"; runCheck(); }
          setStatus("চলছে…");
          const t0 = performance.now();
          const loc = await py.run(code.value, $("stdin").value);
          const where = loc ? JSON.parse(loc) : null;
          runtimeProblem = where && where.path === "<জোছনা খেলার মাঠ>" ?
            { line: where.line, col: where.col, end_col: where.end_col, message: where.message, severity: "error", runtime: true } : null;
          paintMarks(); renderProblems();
          if (typeof onRunEnd === "function") onRunEnd(!runtimeProblem);
          setStatus((runtimeProblem ? "ত্রুটিতে থেমেছে" : "শেষ") + " (" + bn(((performance.now() - t0) / 1000).toFixed(2)) + " সেকেন্ড)",
            runtimeProblem ? "bad" : "ok");
        } catch (err) {
          loading = null;
          checkerState = "failed"; renderProblems();
          setStatus("এই পাতায় কোড চালানো যাচ্ছে না", "bad");
          addText("ব্রাউজারে পাইথন (Pyodide) লোড করা যায়নি। ইন্টারনেট সংযোগ দেখুন।\n" +
            "নিজের কম্পিউটারে খেলার মাঠ খুলতে টার্মিনালে লিখুন:  josna খেলার_মাঠ\n" +
            "অথবা কোডটি কপি করে ফাইলে রেখে চালান:  josna ফাইল.jn\n", "note");
        } finally { btn.disabled = false; }
      }
      $("run").addEventListener("click", run);
      function startChecker() {
        if (py || checkerState === "failed") return;
        loadPython().then((p) => {
          py = p; checkerState = "ready";
          setStatus("প্রস্তুত — ▶ চালাও চাপুন", "ok");
          runCheck();
        }).catch(() => {
          loading = null; checkerState = "failed";
          setStatus("পাইথন লোড হয়নি — ইন্টারনেট সংযোগ দেখুন", "bad");
          renderProblems();
        });
      }
      code.addEventListener("focus", startChecker, { once: true });

      // ── পেস্ট: পাইথন কোড → জোছনা; টাইপের সময় বাঁকা উদ্ধৃতিচিহ্ন সোজা ──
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
      function replaceRange(start, end, text) {
        code.focus();
        code.setSelectionRange(start, end);
        // execCommand রাখলে Ctrl+Z দিয়ে আগের অবস্থায় ফেরা যায়
        if (!document.execCommand || !document.execCommand("insertText", false, text)) {
          code.setRangeText(text, start, end, "end");
        }
        afterEdit();
      }
      code.addEventListener("beforeinput", (e) => {
        if (e.inputType !== "insertText" || !e.data || !(e.data in CURLY)) return;
        const before = code.value.slice(code.value.lastIndexOf("\n", code.selectionStart - 1) + 1, code.selectionStart);
        if (!straighten(before, e.data)) return;
        e.preventDefault();
        replaceRange(code.selectionStart, code.selectionEnd, CURLY[e.data]);
      });
      const PY_HINT = /(^|\n)[ \t]*(def |class |import |from |print[(]|for [A-Za-z_]+ in |while |if .*:|return )/;
      code.addEventListener("paste", (e) => {
        const text = (e.clipboardData || window.clipboardData).getData("text") || "";
        if (text.length < 6 || !PY_HINT.test(text)) return;
        const start = code.selectionStart;
        setTimeout(async () => {
          const end = start + text.length;
          if (code.value.slice(start, end) !== text) return;
          try {
            py = py || await loadPython();
            if (!py.convert) return;
            const [isPython, converted] = JSON.parse(await py.convert(text));
            if (!isPython || converted === text || code.value.slice(start, end) !== text) return;
            replaceRange(start, end, converted);
            setStatus("পাইথন কোড জোছনায় রূপান্তর হলো — আগের মতো চাইলে Ctrl+Z", "ok");
          } catch (err) { /* রূপান্তর না হলে যেমন পেস্ট হয়েছে তেমন থাকে */ }
        }, 0);
      });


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
