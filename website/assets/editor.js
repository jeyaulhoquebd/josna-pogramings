// জোছনা খেলার মাঠ — ওয়েবসাইটের VS Code এর মতো কোড লেখার জানালা।
// এই ফাইল থেকে build.py assets/editor.js বানায়: /*__ENGINE__*/ এর জায়গায় বসে
// tools/site_template.html এর এডিটর-ইঞ্জিন (রং, সাজেশন, ভুল খোঁজা, চালানো) — দুই জায়গায় একই কোড।
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  if (!$("vsc")) return;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const bn = (s) => String(s).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);

  // ছোট, মজার উদাহরণ — প্রতিটিতে "বদলে দেখো" ধরনের ইঙ্গিত
  const EXAMPLES = [
    { name: "হ্যালো.jn", stdin: "",
      tip: "নিচের নামটা নিজের নাম দিয়ে বদলে আবার চালান।",
      code: '# ▶ চালাও চাপুন। তারপর "জোছনা" এর জায়গায় নিজের নাম লিখে আবার চালান!\nনাম = "জোছনা"\nদেখাও(f"আসসালামু আলাইকুম, {নাম}! প্রোগ্রামিংয়ের জগতে স্বাগতম।")\n' },
    { name: "নামতা.jn", stdin: "",
      tip: "সংখ্যা = ৭ এর জায়গায় অন্য সংখ্যা দিয়ে নামতা দেখুন।",
      code: "# যেকোনো সংখ্যার নামতা — ৭ বদলে অন্য সংখ্যা দিয়ে দেখো\nসংখ্যা = ৭\nপ্রতিটি i মধ্যে পরিসর(১, ১১):\n    দেখাও(f\"{সংখ্যা} × {i} = {সংখ্যা * i}\")\n" },
    { name: "প্রশ্ন.jn", stdin: "রহিম\n১৫",
      tip: "নিচের \"ইনপুট\" ট্যাবে নাম আর বয়স বদলে আবার চালান।",
      code: "# নিচের \"ইনপুট\" ট্যাবে উত্তরগুলো লেখা আছে — বদলে দেখো\nনাম = ইনপুট(\"তোমার নাম কী? \")\nবয়স = পূর্ণসংখ্যা(ইনপুট(\"তোমার বয়স কত? \"))\n\nযদি বয়স >= ১৮:\n    দেখাও(নাম, \"তুমি ভোট দিতে পারবে।\")\nনাহলে:\n    দেখাও(নাম, \"আর\", ১৮ - বয়স, \"বছর পর ভোট দিতে পারবে।\")\n" },
    { name: "মৌলিক.jn", stdin: "",
      tip: "পরিসর(১, ৫০) বদলে ১০০ পর্যন্ত মৌলিক সংখ্যা বের করুন।",
      code: "# কাজ (ফাংশন) বানিয়ে মৌলিক সংখ্যা খোঁজা\nকাজ মৌলিক_কিনা(ন):\n    যদি ন < ২:\n        ফেরত মিথ্যা\n    প্রতিটি ভাজক মধ্যে পরিসর(২, ন):\n        যদি ন % ভাজক == ০:\n            ফেরত মিথ্যা\n    ফেরত সত্য\n\nমৌলিকগুলো = [ন প্রতিটি ন মধ্যে পরিসর(১, ৫০) যদি মৌলিক_কিনা(ন)]\nদেখাও(\"৫০ এর নিচে মৌলিক সংখ্যা:\", মৌলিকগুলো)\nদেখাও(\"মোট\", দৈর্ঘ্য(মৌলিকগুলো), \"টি\")\n" },
    { name: "টাকা.jn", stdin: "",
      tip: "দাম বদলে দেখুন, সংখ্যা কীভাবে কথায় লেখা হয়।",
      code: "# বাংলা লাইব্রেরি: টাকার অঙ্ক কথায় — চেক বা রসিদের মতো\nআমদানি বাংলা\n\nদাম = ১২৫০.৫\nদেখাও(বাংলা.টাকা(দাম))\nদেখাও(বাংলা.টাকা_কথায়(দাম))\nদেখাও(বাংলা.সংখ্যা_কথায়(১২৩৪৫৬৭))\n" },
    { name: "চার্ট.jn", stdin: "",
      tip: "ফলের নাম আর সংখ্যা বদলে নিজের চার্ট বানান।",
      code: "# চার্ট আঁকা — বাংলা লেখাসহ\nআমদানি চার্ট\n\nফল = [\"আম\", \"জাম\", \"লিচু\", \"কাঁঠাল\"]\nভোট = [১২, ৭, ৯, ৫]\nচার্ট.বার(ফল, ভোট, শিরোনাম=\"সবার প্রিয় ফল\").দেখাও()\n" },
    { name: "ভুল_খোঁজো.jn", stdin: "", challenge: true,
      tip: "\"ভুল_খোঁজো.jn\" ফাইলে দুটো ভুল আছে। লাল দাগ দেখে ঠিক করে চালান!",
      code: "# চ্যালেঞ্জ: এই কোডে দুটো ভুল আছে! লাল দাগ আর নিচের \"সমস্যা\" ট্যাব দেখে ঠিক করো\nমোট = ০\nপ্রতিটি সংখ্যা মধ্যে পরিসর(১, ১১)\n    মোট += সংখ্যা\nদেখাও(\"১ থেকে ১০ এর যোগফল:\", মটো)\n" },
  ];

  fetch("assets/josna-data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(start)
    .catch(() => { $("status").textContent = "খেলার মাঠ লোড হয়নি — পাতাটি আবার খুলুন"; });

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
      popList.addEventListener("mousedown", (e) => {
        const li = e.target.closest("li");
        if (!li || !popState) return;
        e.preventDefault();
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
      code.addEventListener("input", (e) => {
        afterEdit();
        if (e.isComposing) return;
        const typed = e.data || "";
        const deleting = (e.inputType || "").startsWith("delete");
        if (/[\p{L}\p{M}_.]/u.test(typed.slice(-1)) || (typed === " " ) || (deleting && popState)) updatePopup();
        else hidePopup();
      });
      code.addEventListener("compositionend", () => updatePopup());
      code.addEventListener("scroll", () => { syncScroll(); hidePopup(); hideSig(); });
      code.addEventListener("blur", () => setTimeout(() => { hidePopup(); hideSig(); }, 150));
      code.addEventListener("click", () => { hidePopup(); updateSignature(); });
      code.addEventListener("keyup", (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight" || e.key === "Home" || e.key === "End") updateSignature(); });
      code.addEventListener("keydown", (e) => {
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
      function runCheck() {
        if (!py) return;
        try { problems = JSON.parse(py.globals.get("_josna_check")(code.value)); } catch (err) { problems = []; }
        paintMarks();
        renderProblems();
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
      function loadPython() {
        if (loading) return loading;
        setStatus("পাইথন লোড হচ্ছে… (প্রথমবার ১০–২০ সেকেন্ড)");
        loading = new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = PYODIDE + "pyodide.js";
          s.onerror = () => reject(new Error("pyodide.js লোড হয়নি"));
          s.onload = async () => {
            try {
              const p = await window.loadPyodide({ indexURL: PYODIDE });
              for (const [file, text] of Object.entries(D.files)) {
                const full = "/josna_pkg/" + file;
                p.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
                p.FS.writeFile(full, text);
              }
              p.setStdout({ batched: (line) => addLine(line) });
              p.setStderr({ batched: (line) => addLine(line, "err") });
              p.runPython(SETUP);
              resolve(p);
            } catch (err) { reject(err); }
          };
          document.head.appendChild(s);
        });
        return loading;
      }
      async function run() {
        const btn = $("run");
        btn.disabled = true;
        out.innerHTML = "";
        if (typeof onRunStart === "function") onRunStart();   // অন্য পাতা (ওয়েবসাইট) এখানে কিছু যোগ করতে পারে
        try {
          py = py || await loadPython();
          if (checkerState !== "ready") { checkerState = "ready"; runCheck(); }
          setStatus("চলছে…");
          const t0 = performance.now();
          py.globals.get("_josna_run")(code.value, $("stdin").value);
          const loc = py.globals.get("_josna_last_error");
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


    // ── ওয়েবসাইটের জানালা: ফাইল, ট্যাব, প্যানেল, স্ট্যাটাস বার ──
    const files = EXAMPLES.map((e) => Object.assign({}, e));
    let current = -1;
    const list = $("files"), select = $("file-select");
    list.innerHTML = files.map((f, i) => '<li><button type="button" data-f="' + i + '"><img src="assets/logo.svg" alt="">' + esc(f.name) + "</button></li>").join("");
    select.innerHTML = files.map((f, i) => '<option value="' + i + '">' + esc(f.name) + "</option>").join("");

    function markDirty() {
      $("dirty").classList.toggle("on", code.value.trimEnd() !== EXAMPLES[current].code.trimEnd());
    }
    function openFile(i) {
      if (current >= 0) { files[current].code = code.value; files[current].stdin = $("stdin").value; }
      current = i;
      const f = files[i];
      ["tab-name", "crumb-file", "title-file"].forEach((id) => { $(id).textContent = f.name; });
      list.querySelectorAll("button").forEach((b, j) => b.setAttribute("aria-current", String(j === i)));
      select.value = String(i);
      $("stdin").value = f.stdin || "";
      $("tip").textContent = f.tip;
      hidePopup(); hideSig();
      setCode(f.code);
      markDirty();
      out.innerHTML = '<span class="note">▶ চালাও চাপলে ফল এখানে আসবে।</span>';
      updateCursor();
    }
    list.addEventListener("click", (e) => { const b = e.target.closest("button[data-f]"); if (b) { openFile(+b.dataset.f); code.focus(); } });
    select.addEventListener("change", () => openFile(+select.value));

    // নিচের প্যানেলের ট্যাব
    const panes = [["ptab-out", "pane-out"], ["ptab-problems", "pane-problems"], ["ptab-input", "pane-input"]];
    function showPane(tab) {
      panes.forEach(([t, p]) => { const on = t === tab; $(t).setAttribute("aria-selected", String(on)); $(p).hidden = !on; });
    }
    panes.forEach(([t]) => $(t).addEventListener("click", () => showPane(t)));

    // চালানোর শুরু আর শেষ (ইঞ্জিন এই কাজগুলো ডাকে)
    function onRunStart() {
      showPane("ptab-out");
      const p = document.createElement("span");
      p.className = "prompt";
      p.innerHTML = "PS C:\\আমার_প্রথম_প্রোজেক্ট&gt; <b>josna " + esc(files[current].name) + "</b>\n";
      out.appendChild(p);
    }
    function onRunEnd(ok) {
      const f = files[current];
      if (ok && f.challenge && !allProblems().length) {
        const c = document.createElement("span");
        c.className = "cheer";
        c.textContent = "\n★ দারুণ! দুটো ভুলই ঠিক করেছেন। আপনি প্রোগ্রামার হওয়ার পথে!\n";
        out.appendChild(c);
        $("tip").textContent = "চ্যালেঞ্জ শেষ! এবার \"মৌলিক.jn\" খুলে ১০০ পর্যন্ত মৌলিক সংখ্যা বের করে দেখুন।";
      }
    }
    // ভুলের সংখ্যা: প্যানেলের ট্যাবে আর স্ট্যাটাস বারে
    function onProblems(all) {
      const n = all ? all.length : 0;
      $("pcount").textContent = bn(n);
      $("pcount").classList.toggle("bad", n > 0);
      $("pstatus").textContent = all ? (n ? "⊗ " + bn(n) + "টি ভুল" : "✓ কোনো ভুল নেই") : "⊗ ০";
    }
    code.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) showPane("ptab-out"); }, true);

    // স্ট্যাটাস বারে কার্সরের লাইন-কলাম
    function updateCursor() {
      const before = code.value.slice(0, code.selectionStart);
      const line = before.split("\n").length;
      const col = before.length - before.lastIndexOf("\n");
      $("cursor").textContent = "লাইন " + bn(line) + ", কলাম " + bn(col);
    }
    ["keyup", "click", "input", "focus"].forEach((ev) => code.addEventListener(ev, updateCursor));
    code.addEventListener("input", markDirty);

    // খেলার মাঠ চোখে পড়লে তবেই পাইথন নামানো শুরু (পাতা খোলার সাথে সাথে নয়)
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((entries) => {
        if (entries.some((en) => en.isIntersecting)) { io.disconnect(); startChecker(); }
      }, { rootMargin: "200px" });
      io.observe($("vsc"));
    } else {
      startChecker();
    }
    // কোনো কারণে ওপরেরটা না চললেও: মাউস আনলে বা টাইপ শুরু করলেই
    $("vsc").addEventListener("pointerenter", startChecker, { once: true });
    code.addEventListener("keydown", startChecker, { once: true });

    openFile(0);
  }
})();
