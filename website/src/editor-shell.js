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
    /*__ENGINE__*/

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
