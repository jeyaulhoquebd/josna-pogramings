/* শেখা ও ক্লাস: ধাপে ধাপে কোর্স, আইসিটি অনুশীলন আর শিক্ষকের ক্লাস।
   সার্ভার বা ফাইল থেকে আসা কোনো লেখা কখনো HTML হিসেবে বসানো হয় না (শুধু textContent)। */
"use strict";
(() => {
  const LABELS = "কখগঘ";
  const KINDS = { read: "পড়া", quiz: "প্রশ্ন", code: "কোড" };
  const TABS = [["course", "কোর্স"], ["ict", "আইসিটি"], ["class", "ক্লাস"]];
  const S = { tab: "course", step: null, question: null, mock: null, filter: "", role: "student",
    open: new Set(), howClosed: false, maker: null, review: null, certificate: null };
  let ctx, box, panel, turn = 0;

  // ───────────── পর্দার ছোট সহায়ক ─────────────
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "class") el.className = v;
      else if (k in el && typeof v !== "string") el[k] = v;
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat(Infinity)) if (kid !== null && kid !== undefined && kid !== false) el.append(kid);
    return el;
  }
  const bn = (n) => ctx.BN(n);
  const btn = (label, onclick, secondary, attrs) =>
    h("button", Object.assign({ type: "button", class: "btn" + (secondary ? " secondary" : ""), onclick }, attrs), label);
  const back = (label, onclick) => h("button", { type: "button", class: "lr-back", onclick }, "← " + label);
  const pre = (text, label) => [label ? h("div", { class: "lr-label" }, label) : null, h("pre", { class: "lr-code" }, text)];
  const paras = (text) => String(text).split("\n\n").map((p) => h("p", { class: "lr-text" }, p));
  const note = (text, kind) => h("p", { class: "lr-note" + (kind ? " " + kind : "") }, text);
  const heading = (text) => h("h3", { class: "lr-h", tabindex: "-1" }, text);
  const bar = (done, total) => h("div", { class: "pr-bar", role: "progressbar", "aria-valuemin": "0",
    "aria-valuemax": String(total), "aria-valuenow": String(done), "aria-label": "অগ্রগতি" },
  h("span", { style: `width:${total ? (100 * done) / total : 0}%` }));

  /* বোতাম চাপার পর উত্তর আসা পর্যন্ত বন্ধ রাখা, আর ভুল হলে জানানো */
  function act(fn) {
    return async (ev) => {
      const b = ev.currentTarget;
      if (b.dataset.busy) return;
      b.dataset.busy = "1"; b.disabled = true;
      try { await fn(ev, b); } catch (e) { ctx.toast(e.message, true); } finally { delete b.dataset.busy; b.disabled = false; }
    };
  }
  /* পাতা আঁকা: অনুরোধ চলার সময় অন্য পাতায় গেলে পুরনো উত্তর বাদ */
  async function page(build) {
    const mine = ++turn;
    try {
      const nodes = await build();
      if (mine !== turn) return;
      panel.replaceChildren(...nodes.flat(Infinity).filter(Boolean));
      box.scrollTop = 0;
    } catch (e) {
      if (mine === turn) panel.replaceChildren(note(e.message, "bad"), btn("আবার চেষ্টা করুন", () => draw(), true));
    }
  }
  const focusHeading = () => { const t = panel.querySelector(".lr-h"); if (t) t.focus({ preventScroll: true }); };

  // ───────────── ফাইল খোলা আর যাচাই ─────────────
  async function openCreated(r) {
    if (r.created) await ctx.refreshTree();
    const tab = await ctx.openFile(r.path);
    if (tab && ctx.isDirty(tab) && !(await ctx.save(tab))) throw new Error("ফাইলটি সংরক্ষণ হয়নি।");
    return tab;
  }
  function resultList(results) {
    return h("ul", { class: "lr-results" }, results.map((r) => h("li", { class: r.ok ? "ok" : "bad" },
      h("b", null, (r.ok ? "✓ " : "✗ ") + r.label),
      r.ok ? null : [r.why ? h("div", { class: "lr-why" }, r.why) : null,
        r.want !== undefined ? pre(r.want, "চাওয়া হয়েছিল") : null, r.got !== undefined ? pre(r.got || "(কিছুই ছাপা হয়নি)", "পাওয়া গেছে") : null])));
  }
  /* কোডের ধাপ আর আইসিটির কোডের প্রশ্নের একই অংশ */
  function codeTools(kind, item) {
    const out = h("div", { class: "lr-out", role: "status" });
    const open = () => ctx.api(kind + "/open", { id: item.id }).then(openCreated);
    const check = act(async () => {
      out.replaceChildren(note("যাচাই চলছে…"));
      try {
        await open();
        const r = await ctx.api(kind + "/check", { id: item.id });
        const all = r.passed === r.total;
        out.replaceChildren(
          note(all ? "সব পরীক্ষা পাস হয়েছে।" : `${bn(r.total)}টির মধ্যে ${bn(r.passed)}টি পাস। আবার চেষ্টা করুন।`, all ? "good" : "bad"),
          resultList(r.results), r.warning ? note(r.warning, "bad") : "");
      } catch (e) { out.replaceChildren(); throw e; }
    });
    return [
      h("div", { class: "lr-row" }, btn("কোডটি খুলুন", act(open)), btn("যাচাই করুন", check, true)),
      out,
      h("details", { class: "lr-help" }, h("summary", null, "ইঙ্গিত"), h("p", { class: "lr-text" }, item.hint)),
      h("details", { class: "lr-help" }, h("summary", null, "একটি সমাধান দেখুন"), pre(item.solution)),
    ];
  }
  /* বহুনির্বাচনী: চাপলেই উত্তর যাচাই, সাথে ব্যাখ্যা */
  function choiceList(choices, ask, labels) {
    const out = h("div", { class: "lr-out", role: "status" });
    const list = h("div", { class: "lr-choices", role: "group", "aria-label": "উত্তরগুলো" });
    choices.forEach((text, i) => {
      list.append(h("button", { type: "button", class: "lr-choice", onclick: act(async () => {
        const r = await ask(i);
        list.querySelectorAll(".lr-choice").forEach((c) => c.classList.remove("good", "bad"));
        list.children[i].classList.add(r.correct ? "good" : "bad");
        out.replaceChildren(note((r.correct ? "ঠিক হয়েছে। " : "ঠিক হয়নি। ") + (r.why || r.explain), r.correct ? "good" : "bad"),
          r.warning ? note(r.warning, "bad") : "");
      }) }, h("span", { class: "lr-key" }, labels ? LABELS[i] : bn(i + 1)), h("span", null, text)));
    });
    return [list, out];
  }

  // ───────────── কোর্স ─────────────
  function coursePage() {
    return page(async () => {
      if (S.step !== null) return stepPage(await ctx.api("course/step", { id: S.step }));
      const d = await ctx.api("course/overview", {});
      return [
        h("div", { class: "pr-head" }, heading(d.title),
          h("div", null, `${bn(d.total)}টি ধাপের মধ্যে ${bn(d.done)}টি শেষ`), bar(d.done, d.total),
          d.next ? btn(d.done ? "পরের ধাপে যান" : "শুরু করুন", () => showStep(d.next)) : note("কোর্সের সব ধাপ শেষ হয়েছে।", "good")),
        d.warning ? note(d.warning, "bad") : null,
        d.units.map((u) => unitBox(u, d.next)),
        certificateBox(d),
      ];
    });
  }
  function unitBox(u, next) {
    const done = u.steps.filter((s) => s.done).length;
    const key = "unit" + u.id;
    const open = S.open.has(key) || (![...S.open].some((k) => k.startsWith("unit")) && u.steps.some((s) => s.id === next));
    return h("details", { class: "lr-unit", open, ontoggle: (e) => { if (e.target.open) S.open.add(key); else S.open.delete(key); } },
      h("summary", null, h("span", null, `${bn(u.id)}. ${u.title}`), h("small", null, `${bn(done)}/${bn(u.steps.length)}`)),
      u.steps.map((s) => h("button", { type: "button", class: "lesson pr-item" + (s.done ? " solved" : ""), onclick: () => showStep(s.id) },
        h("b", null, `${s.done ? "✓ " : ""}${bn(s.id)}. ${s.title}`), h("span", null, KINDS[s.kind] + (s.done ? ", শেষ" : "")))));
  }
  function certificateBox(d) {
    if (!d.complete) {
      return h("div", { class: "lr-box" }, h("b", null, "সনদ"), note(`সব ধাপ শেষ হলে সনদ বানানো যাবে। আরও ${bn(d.total - d.done)}টি ধাপ বাকি।`));
    }
    const name = h("input", { type: "text", maxlength: "60", autocomplete: "off", id: "lr-cert-name" });
    const out = h("div", { class: "lr-out", role: "status" });
    const show = (r) => out.replaceChildren(
      note(`সনদ তৈরি হলো: ${r.path}`, "good"), note(`তারিখ: ${r.date}\nযাচাই কোড: ${r.code}`),
      btn("ব্রাউজারে খুলুন", act(() => ctx.api("learn/open_page", { path: r.path })), true),
      note("খোলার পর Ctrl+P দিয়ে ছাপান বা PDF বানান।"));
    if (S.certificate) show(S.certificate);
    return h("div", { class: "lr-box" }, h("b", null, "সনদ"),
      note("এটি নিজে নিজে শেখার সনদ। কোনো সরকারি বা বোর্ডের সনদ নয়।"),
      h("label", { for: "lr-cert-name" }, "সনদে যে নাম থাকবে"), name,
      btn("সনদ বানান", act(async () => {
        S.certificate = await ctx.api("course/certificate", { name: name.value });
        await ctx.refreshTree();
        show(S.certificate);
      })), out);
  }
  function showStep(id) { S.tab = "course"; S.step = id; draw().then(focusHeading); }
  function stepPage(s) {
    const go = (id) => () => showStep(id);
    const next = act(async () => {
      if (s.kind === "read") {
        const r = await ctx.api("course/read_done", { id: s.id });
        if (r.warning) ctx.toast(r.warning, true);
      }
      if (s.id < s.total) showStep(s.id + 1); else { S.step = null; draw().then(focusHeading); }
    });
    const nextLabel = s.id >= s.total ? "তালিকায় ফিরুন" : s.kind === "read" ? "পড়েছি, পরের ধাপ" : "পরের ধাপ";
    let body;
    if (s.kind === "read") {
      body = [s.text.map((t) => h("p", { class: "lr-text" }, t)), pre(s.code, "উদাহরণ"),
        s.input ? note("চালানোর সময় এগুলো লিখে দেখুন: " + s.input.trim().split("\n").join(" তারপর ")) : null,
        h("div", { class: "lr-row" }, btn("কোডটি খুলুন", act(() => ctx.api("course/open", { id: s.id }).then(openCreated)), true),
          btn("চালান", act(async () => { await openCreated(await ctx.api("course/open", { id: s.id })); await ctx.runCurrent(); }), true))];
    } else if (s.kind === "quiz") {
      body = [paras(s.question), s.code ? pre(s.code) : null,
        choiceList(s.choices, (i) => ctx.api("course/answer", { id: s.id, choice: i }), false)];
    } else {
      body = [paras(s.task), codeTools("course", s)];
    }
    return [
      back("সব ধাপ", () => { S.step = null; draw().then(focusHeading); }),
      h("div", { class: "lr-body" },
        h("div", { class: "lr-meta" }, `${s.unit_title} · ধাপ ${bn(s.id)}/${bn(s.total)}${s.done ? " · শেষ হয়েছে" : ""}`),
        heading(s.title), body,
        h("div", { class: "lr-row lr-nav" }, s.id > 1 ? btn("আগের ধাপ", go(s.id - 1), true) : h("span"), btn(nextLabel, next, s.kind !== "read"))),
    ];
  }

  // ───────────── আইসিটি ─────────────
  function ictPage() {
    return page(async () => {
      if (S.mock) return mockPage();
      const d = await ctx.api("ict/list", {});
      const items = d.items.filter((q) => !S.filter || q.class === S.filter);
      if (S.question !== null) return questionPage(await ctx.api("ict/question", { id: S.question }), items);
      const select = h("select", { "aria-label": "শ্রেণি বাছুন", onchange: (e) => { S.filter = e.target.value; draw(); } },
        [["", "সব শ্রেণি"], ...d.classes.map((c) => [c, c])].map(([v, t]) => h("option", { value: v, selected: v === S.filter }, t)));
      const groups = new Map();
      for (const q of items) {
        const key = `${q.class} · ${q.chapter}`;
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(q);
      }
      const done = items.filter((q) => q.done).length;
      return [
        h("div", { class: "pr-head" }, heading("আইসিটি অনুশীলন"),
          h("div", null, `${bn(items.length)}টি প্রশ্নের মধ্যে ${bn(done)}টি শেষ`), bar(done, items.length),
          select, btn("নমুনা পরীক্ষা (১০টি প্রশ্ন)", act(async () => {
            const m = await ctx.api("ict/mock", { class: S.filter });
            S.mock = { questions: m.questions, answers: {}, result: null };
            await draw(); focusHeading();
          })),
          note("অধ্যায়গুলো বিষয় ধরে সাজানো। প্রশ্নগুলো অনুশীলনের জন্য লেখা, বোর্ডের প্রশ্ন নয়।")),
        d.warning ? note(d.warning, "bad") : null,
        [...groups].map(([key, list]) => h("details", { class: "lr-unit", open: S.open.has(key),
          ontoggle: (e) => { if (e.target.open) S.open.add(key); else S.open.delete(key); } },
        h("summary", null, h("span", null, key), h("small", null, `${bn(list.filter((q) => q.done).length)}/${bn(list.length)}`)),
        list.map((q) => h("button", { type: "button", class: "lesson pr-item" + (q.done ? " solved" : ""), onclick: () => showQuestion(q.id) },
          h("b", null, `${q.done ? "✓ " : ""}${bn(q.id)}. ${q.title}`),
          h("span", null, (q.type === "code" ? "কোড লেখার প্রশ্ন" : "বহুনির্বাচনী") + (q.done ? ", শেষ" : "")))))),
      ];
    });
  }
  function showQuestion(id) { S.tab = "ict"; S.question = id; S.mock = null; draw().then(focusHeading); }
  function questionPage(q, items) {
    const at = items.findIndex((x) => x.id === q.id);
    const body = q.type === "mcq"
      ? [paras(q.question), q.c ? pre(q.c, "সি") : null, q.josna ? pre(q.josna, "জোছনা") : null, q.code ? pre(q.code) : null,
        choiceList(q.choices, (i) => ctx.api("ict/answer", { id: q.id, choice: i }), true)]
      : [paras(q.task), q.c ? pre(q.c, "সি প্রোগ্রাম") : null, codeTools("ict", q)];
    return [
      back("সব প্রশ্ন", () => { S.question = null; draw().then(focusHeading); }),
      h("div", { class: "lr-body" },
        h("div", { class: "lr-meta" }, `${q.class} · ${q.chapter}${q.done ? " · শেষ হয়েছে" : ""}`),
        heading(q.type === "code" ? `${bn(q.id)}. ${q.title}` : `প্রশ্ন ${bn(q.id)}`), body,
        h("div", { class: "lr-row lr-nav" },
          at > 0 ? btn("আগের প্রশ্ন", () => showQuestion(items[at - 1].id), true) : h("span"),
          at >= 0 && at < items.length - 1 ? btn("পরের প্রশ্ন", () => showQuestion(items[at + 1].id), true) : h("span"))),
    ];
  }
  function mockPage() {
    const m = S.mock;
    const leave = back("পরীক্ষা থেকে বের হন", () => { S.mock = null; draw().then(focusHeading); });
    if (m.result) {
      const r = m.result;
      return [leave, h("div", { class: "lr-body" }, heading("পরীক্ষার ফল"),
        h("p", { class: "lr-score" }, `${bn(r.total)}টির মধ্যে ${bn(r.score)}টি ঠিক`), bar(r.score, r.total),
        r.wrong.length ? h("h4", null, "ভুলগুলো দেখে নিন") : note("সব উত্তর ঠিক হয়েছে।", "good"),
        r.wrong.map((w) => h("div", { class: "lr-box" }, paras(w.question), w.code ? pre(w.code) : null,
          note("আপনার উত্তর: " + (w.chosen || "দেননি"), "bad"), note("ঠিক উত্তর: " + w.right, "good"),
          h("p", { class: "lr-text" }, w.explain))),
        btn("নতুন পরীক্ষা", act(async () => {
          const d = await ctx.api("ict/mock", { class: S.filter });
          S.mock = { questions: d.questions, answers: {}, result: null };
          await draw(); focusHeading();
        })))];
    }
    return [leave, h("div", { class: "lr-body" }, heading("নমুনা পরীক্ষা"),
      note(`${bn(m.questions.length)}টি প্রশ্ন। সবশেষে "উত্তর জমা দিন" চাপুন।`),
      m.questions.map((q, n) => h("fieldset", { class: "lr-q" },
        h("legend", null, `প্রশ্ন ${bn(n + 1)}`), paras(q.question), q.c ? pre(q.c, "সি") : null, q.code ? pre(q.code) : null,
        q.choices.map((c, i) => h("label", { class: "lr-radio" },
          h("input", { type: "radio", name: "lr-q" + q.id, value: String(i), checked: m.answers[q.id] === i,
            onchange: () => { m.answers[q.id] = i; } }),
          h("span", null, `${LABELS[i]}) ${c}`))))),
      btn("উত্তর জমা দিন", act(async () => {
        const left = m.questions.filter((q) => m.answers[q.id] === undefined).length;
        if (left) {
          const a = await ctx.dialog({ title: "পরীক্ষা জমা দেবেন?", text: `${bn(left)}টি প্রশ্নের উত্তর দেননি।`,
            buttons: [{ id: "no", label: "ফিরে যান" }, { id: "yes", label: "জমা দিন", primary: true }] });
          if (a.button !== "yes") return;
        }
        const answers = Object.fromEntries(m.questions.map((q) => [q.id, m.answers[q.id] === undefined ? null : m.answers[q.id]]));
        m.result = await ctx.api("ict/mock_score", { answers });
        await draw(); focusHeading();
      })))];
  }

  // ───────────── ক্লাস ─────────────
  function classPage() {
    return page(async () => {
      const roles = h("div", { class: "lr-seg", role: "group", "aria-label": "আপনি কে" },
        [["student", "আমি ছাত্র"], ["teacher", "আমি শিক্ষক"]].map(([id, label]) =>
          h("button", { type: "button", "aria-pressed": String(S.role === id), onclick: () => { S.role = id; draw(); } }, label)));
      const how = h("details", { class: "lr-how", open: !S.howClosed, ontoggle: (e) => { S.howClosed = !e.target.open; } },
        h("summary", null, "কীভাবে কাজ করে"),
        h("ol", null, [
          "শিক্ষক কাজের ফাইল (.jnclass) বানিয়ে ছাত্রদের পাঠান।",
          "ছাত্র ফাইলটি নিজের ফোল্ডারে রেখে খোলে আর কাজ করে।",
          "ছাত্র জমা ফাইল (.jnsubmit) বানিয়ে শিক্ষককে ফেরত পাঠায়।",
          "শিক্ষক সব জমা এক ফোল্ডারে রেখে যাচাই করেন।",
        ].map((t) => h("li", null, t))),
        note("কোনো সার্ভার বা অ্যাকাউন্ট নেই। ফাইল পাঠাতে হয় মেসেঞ্জার, পেনড্রাইভ বা ইমেইলে।"));
      const found = await ctx.api("class/scan", {});
      return [h("div", { class: "lr-body" }, heading("ক্লাস"), roles, how,
        S.role === "student" ? await studentPart(found) : teacherPart(found))];
    });
  }
  async function studentPart(found) {
    const works = [];
    for (const folder of found.works.slice(0, 5)) {
      try { works.push(workBox(folder, await ctx.api("class/work", { folder }))); }
      catch (e) { works.push(h("div", { class: "lr-box" }, h("b", null, folder || "এই ফোল্ডার"), note(e.message, "bad"))); }
    }
    const rescan = btn("আবার খুঁজুন", () => draw(), true);
    if (!found.classes.length) {
      return [works, h("div", { class: "lr-box" }, h("b", null, "নতুন কাজ খুলুন"),
        note("খোলা ফোল্ডারে কোনো কাজের ফাইল (.jnclass) পাওয়া যায়নি। শিক্ষকের পাঠানো ফাইলটি এই ফোল্ডারে কপি করুন, তারপর \"আবার খুঁজুন\" চাপুন।"), rescan)];
    }
    const file = h("select", { id: "lr-class-file" }, found.classes.map((p) => h("option", { value: p }, p)));
    const name = h("input", { id: "lr-name", type: "text", maxlength: "60", autocomplete: "off" });
    const roll = h("input", { id: "lr-roll", type: "text", maxlength: "20", autocomplete: "off" });
    const open = act(async () => {
      const r = await ctx.api("class/open", { path: file.value, name: name.value, roll: roll.value });
      await ctx.refreshTree();
      await ctx.openFile(r.files[0]);
      ctx.toast(`কাজের ফোল্ডার তৈরি হলো: ${r.folder}`);
      await draw();
    });
    return [works, h("div", { class: "lr-box" }, h("b", null, "নতুন কাজ খুলুন"),
      h("label", { for: "lr-class-file" }, "কাজের ফাইল"), file,
      h("label", { for: "lr-name" }, "আপনার নাম"), name,
      h("label", { for: "lr-roll" }, "রোল"), roll,
      h("div", { class: "lr-row" }, btn("কাজ খুলুন", open), rescan))];
  }
  function workBox(folder, w) {
    const out = h("div", { class: "lr-out", role: "status" });
    const path = (f) => (folder ? folder + "/" : "") + f;
    /* যাচাইয়ের আগে অরক্ষিত লেখা রাখা। যে ফাইলে বদল বাকি, শুধু সেটিতে যাওয়া, তারপর আগের ফাইলে ফেরা */
    const saveAll = async () => {
      const before = ctx.active() && ctx.active().path;
      let moved = false;
      for (const t of w.tasks) {
        const model = ctx.monaco().editor.getModel(ctx.uriFor(path(t.file)));
        if (!model) continue;
        const disk = await ctx.api("fs/read", { path: path(t.file) });
        if (disk.text.replace(/\r\n/g, "\n") === model.getValue().replace(/\r\n/g, "\n")) continue;
        const front = ctx.active();
        const here = front && front.path === path(t.file);     // সামনের ফাইল আবার খোলা লাগে না
        const tab = here ? front : await ctx.openFile(path(t.file));
        moved = moved || !here;
        if (tab && ctx.isDirty(tab) && !(await ctx.save(tab))) throw new Error("ফাইলটি সংরক্ষণ হয়নি।");
      }
      if (moved && before) await ctx.openFile(before);
    };
    const report = (d) => d.tasks.map((t) => h("div", { class: "lr-taskres" },
      h("b", { class: t.passed === t.total ? "good" : "bad" }, `কাজ ${bn(t.no)}: ${bn(t.passed)}/${bn(t.total)}`),
      t.missing ? note(`${t.file} ফাইলটি নেই।`, "bad") : resultList(t.results),
      t.risks.length ? note("শিক্ষকের যাচাইয়ে এই কোড আটকে যেতে পারে: " + t.risks.join("; "), "warn") : null));
    const check = act(async () => {
      out.replaceChildren(note("যাচাই চলছে…"));
      try { await saveAll(); out.replaceChildren(...report(await ctx.api("class/selfcheck", { folder }))); }
      catch (e) { out.replaceChildren(); throw e; }
    });
    const send = act(async () => {
      out.replaceChildren(note("জমা ফাইল বানানো হচ্ছে…"));
      try {
        await saveAll();
        const r = await ctx.api("class/submit", { folder });
        await ctx.refreshTree();
        out.replaceChildren(note(`জমা ফাইল তৈরি হলো: ${r.path}`, "good"),
          note("এই ফাইলটি শিক্ষককে পাঠান। পরে আবার বানালে সবচেয়ে নতুন ফাইলটি পাঠান।"), ...report(r.check));
      } catch (e) { out.replaceChildren(); throw e; }
    });
    return h("div", { class: "lr-box" }, h("b", null, w.title),
      h("div", { class: "lr-meta" }, `${w.name}, রোল ${w.roll}${w.deadline ? " · শেষ তারিখ: " + w.deadline : ""}`),
      w.tasks.map((t) => h("button", { type: "button", class: "lesson", onclick: () => ctx.openFile(path(t.file)) },
        h("b", null, `${bn(t.no)}. ${t.title}`), h("span", null, t.file))),
      h("div", { class: "lr-row" }, btn("যাচাই করুন", check, true), btn("জমা ফাইল বানান", send)), out);
  }

  function teacherPart(found) {
    if (!S.maker) S.maker = makerBox();
    const inbox = h("div", { class: "lr-box" }, h("b", null, "জমা দেখুন ও যাচাই করুন"),
      found.inboxes.length
        ? found.inboxes.map((x) => h("button", { type: "button", class: "lesson", onclick: act(() => review(x.folder)) },
          h("b", null, x.folder || "এই ফোল্ডার"), h("span", null, `${bn(x.count)}টি জমা`)))
        : note("ছাত্রদের জমা ফাইল (.jnsubmit) আর কাজের ফাইল (.jnclass) এই ফোল্ডারের ভিতরে একটি ফোল্ডারে রাখুন, তারপর \"আবার খুঁজুন\" চাপুন।"),
      btn("আবার খুঁজুন", () => draw(), true));
    return [S.review ? reviewBox() : inbox, S.maker];
  }
  async function review(folder) {
    const data = await ctx.api("class/review", { folder });
    S.review = { folder, data, allow: new Set(), seen: new Set(), report: null };
    await draw();
  }
  function reviewBox() {
    const R = S.review, d = R.data;
    const close = back("জমার তালিকা", () => { S.review = null; draw(); });
    if (R.report) return h("div", { class: "lr-box" }, close, reportView(R.report), btn("আবার যাচাই", () => { R.report = null; draw(); }, true));
    const rows = d.subs.map((s) => {
      const code = h("div", { class: "lr-out" });
      const allow = h("input", { type: "checkbox", checked: s.flags.some((f) => R.allow.has(f.key)), disabled: !R.seen.has(s.file),
        onchange: (e) => { for (const f of s.flags) if (e.target.checked) R.allow.add(f.key); else R.allow.delete(f.key); } });
      const view = act(async (ev, b) => {
        if (code.childNodes.length) { code.replaceChildren(); b.setAttribute("aria-expanded", "false"); return; }
        const src = await ctx.api("class/source", { folder: R.folder, file: s.file });
        code.replaceChildren(...src.answers.flatMap((a) => [h("div", { class: "lr-label" }, `কাজ ${bn(a.no)}`),
          a.reasons.length ? note(a.reasons.join("; "), "warn") : "", h("pre", { class: "lr-code" }, a.source)]));
        // ফাইল বদলে থাকলে আগের অনুমতি আর খাটে না
        s.flags = src.answers.filter((a) => a.key).map((a) => ({ no: a.no, key: a.key, reasons: a.reasons }));
        R.seen.add(s.file); allow.disabled = false; b.setAttribute("aria-expanded", "true");
      });
      return h("div", { class: "lr-sub" }, h("b", null, `রোল ${s.roll}: ${s.name}`),
        h("div", { class: "lr-meta" }, s.file),
        s.flags.map((f) => note(`⚠ কাজ ${bn(f.no)} আটকানো: ${f.reasons.join("; ")}`, "warn")),
        h("div", { class: "lr-row" }, btn("কোড দেখুন", view, true, { "aria-expanded": "false" })),
        s.flags.length ? h("label", { class: "lr-radio" }, allow, h("span", null, "কোড দেখেছি, তবু চালান")) : null, code);
    });
    const run = act(async () => {
      const a = await ctx.dialog({ title: "ছাত্রদের কোড চালাবেন?", text: d.warning,
        buttons: [{ id: "no", label: "না" }, { id: "yes", label: "হ্যাঁ, চালান", primary: true }] });
      if (a.button !== "yes") return;
      ctx.toast("যাচাই চলছে…");
      R.report = await ctx.api("class/run", { folder: R.folder, confirm: true, allow: [...R.allow] });
      await ctx.refreshTree();
      await draw();
    });
    return h("div", { class: "lr-box" }, close, h("b", null, d.title),
      h("div", { class: "lr-meta" }, `${bn(d.subs.length)}টি জমা · ${bn(d.tasks.length)}টি কাজ। এখনও কিছু চালানো হয়নি।`),
      d.notes.map((t) => note(t, "warn")), d.bad.map((b) => note(`${b.file}: ${b.why}`, "bad")), rows,
      note(d.warning, "warn"), btn("যাচাই চালান", run));
  }
  function reportView(r) {
    const total = r.tasks.reduce((sum, t) => sum + t.tests, 0);
    const words = { missing: "নেই", held: "আটকানো" };
    const table = h("table", { class: "lr-table" },
      h("thead", null, h("tr", null, h("th", null, "রোল"), h("th", null, "নাম"),
        r.tasks.map((t) => h("th", { title: t.title }, `কাজ ${bn(t.no)}`)), h("th", null, "মোট"))),
      h("tbody", null, r.rows.map((row) => h("tr", null, h("td", null, row.roll), h("td", null, row.name),
        row.cells.map((c) => h("td", { class: c.passed === c.total ? "good" : "bad", title: c.why },
          words[c.status] || `${bn(c.passed)}/${bn(c.total)}`, c.similar.length ? h("abbr", { title: "মিল আছে, দেখে নিন" }, " *") : null)),
        h("td", null, `${bn(row.passed)}/${bn(total)}`)))));
    const remarks = [];
    for (const row of r.rows) {
      for (const c of row.cells) {
        if (c.similar.length) remarks.push(`রোল ${row.roll}, কাজ ${bn(c.no)}: রোল ${c.similar.join(", ")} এর সাথে মিল আছে, দেখে নিন।`);
        if (c.why) remarks.push(`রোল ${row.roll}, কাজ ${bn(c.no)}: ${c.why}`);
      }
    }
    return h("div", null, h("b", null, r.title),
      h("div", { class: "lr-scroll", tabindex: "0", role: "region", "aria-label": "ফলাফলের টেবিল" }, table),
      note(`ফলাফল রাখা হলো:\n${r.csv}\n${r.html}`, "good"),
      btn("ছাপার পাতা খুলুন", act(() => ctx.api("learn/open_page", { path: r.html })), true),
      remarks.length ? h("details", { class: "lr-help" }, h("summary", null, `মন্তব্য (${bn(remarks.length)})`),
        h("ul", null, remarks.map((t) => h("li", null, t)))) : null);
  }

  /* কাজের ফাইল বানানোর ফর্ম; একবার বানিয়ে রাখা হয়, যাতে অন্য ট্যাবে গেলে লেখা না হারায় */
  function makerBox() {
    const field = (label, el) => h("label", { class: "lr-field" }, h("span", null, label), el);
    const line = (max) => h("input", { type: "text", maxlength: String(max), autocomplete: "off" });
    const area = (rows) => h("textarea", { rows: String(rows), spellcheck: "false" });
    const title = line(120), cls = line(60), deadline = line(60);
    const own = h("div"), out = h("div", { class: "lr-out", role: "status" });
    const picks = new Set();
    const lists = h("div", null, note("তালিকা আনা হচ্ছে…"));
    ctx.api("class/sources", {}).then((src) => {
      lists.replaceChildren(...[["practice", "অনুশীলন থেকে"], ["course", "কোর্স থেকে"], ["ict", "আইসিটি থেকে"]].map(([kind, label]) =>
        h("details", { class: "lr-help" }, h("summary", null, label), src[kind].map((x) => h("label", { class: "lr-radio" },
          h("input", { type: "checkbox", "data-pick": `${kind}:${x.id}`,
            onchange: (e) => { const key = `${kind}:${x.id}`; if (e.target.checked) picks.add(key); else picks.delete(key); } }),
          h("span", null, `${bn(x.id)}. ${x.title}`))))));
    }).catch((e) => lists.replaceChildren(note(e.message, "bad")));

    const addTask = () => {
      const tests = h("div");
      const addTest = () => tests.append(h("div", { class: "lr-test" },
        field("ইনপুট (না থাকলে ফাঁকা)", h("textarea", { rows: "2", spellcheck: "false", "data-f": "input" })),
        field("যে আউটপুট চান", h("textarea", { rows: "2", spellcheck: "false", "data-f": "output" }))));
      addTest();
      const task = h("fieldset", { class: "lr-q" }, h("legend", null, "নিজের কাজ"),
        field("শিরোনাম", Object.assign(line(120), { name: "title" })),
        field("কী করতে হবে", Object.assign(area(3), { name: "prompt" })),
        field("শুরুর কোড (না চাইলে ফাঁকা)", Object.assign(area(3), { name: "starter" })),
        tests, h("div", { class: "lr-row" }, btn("আরেকটি পরীক্ষা", addTest, true), btn("কাজটি সরান", () => task.remove(), true)));
      own.append(task);
      task.querySelector("input").focus();
    };
    const readOwn = () => [...own.children].map((task) => ({
      title: task.querySelector("[name=title]").value,
      prompt: task.querySelector("[name=prompt]").value,
      starter: task.querySelector("[name=starter]").value,
      tests: [...task.querySelectorAll(".lr-test")].map((t) => ({
        input: t.querySelector('[data-f="input"]').value, output: t.querySelector('[data-f="output"]').value }))
        .filter((t) => t.output.trim()),
    }));
    const make = act(async () => {
      const chosen = [...picks].map((key) => { const [kind, no] = key.split(":"); return [kind, Number(no)]; });
      const r = await ctx.api("class/create", { title: title.value, class_name: cls.value, deadline: deadline.value,
        picks: chosen, own: readOwn() });
      await ctx.refreshTree();
      out.replaceChildren(note(`কাজের ফাইল তৈরি হলো (${bn(r.tasks)}টি কাজ): ${r.path}`, "good"), note("ফাইলটি ছাত্রদের পাঠান।"));
    });
    return h("div", { class: "lr-box" }, h("b", null, "নতুন কাজ বানান"),
      field("শিরোনাম", title), field("শ্রেণি বা শাখা", cls), field("শেষ তারিখ", deadline),
      lists, own, h("div", { class: "lr-row" }, btn("নিজের কাজ যোগ করুন", addTask, true), btn("কাজের ফাইল বানান", make)), out);
  }

  // ───────────── ট্যাব আর সংযোগ ─────────────
  function draw() {
    if (!box) return Promise.resolve();
    box.querySelectorAll(".lr-tabs button").forEach((b) => {
      const on = b.dataset.tab === S.tab;
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;
    });
    return S.tab === "ict" ? ictPage() : S.tab === "class" ? classPage() : coursePage();
  }
  function render(el) {
    if (box !== el || !el.querySelector(".lr")) {
      box = el;
      const tabs = h("div", { class: "lr-tabs", role: "tablist", "aria-label": "শেখা ও ক্লাস",
        onkeydown: (e) => {
          const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
          if (!step) return;
          e.preventDefault();
          S.tab = TABS[(TABS.findIndex((t) => t[0] === S.tab) + step + TABS.length) % TABS.length][0];
          draw();
          tabs.querySelector(`[data-tab="${S.tab}"]`).focus();
        } },
      TABS.map(([id, label]) => h("button", { type: "button", role: "tab", "data-tab": id, onclick: () => { S.tab = id; draw(); } }, label)));
      panel = h("div", { class: "lr-panel", role: "tabpanel" });
      el.replaceChildren(h("div", { class: "lr" }, tabs, panel));
    }
    draw();
  }
  function go(tab) { S.tab = tab; ctx.showView("course", true); }

  const ICON = '<g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
    + '<circle cx="12" cy="9" r="5.5"/><path d="M8.6 13.4 7 21l5-2.6 5 2.6-1.6-7.6M9.6 9l1.8 1.8 3.1-3.3"/></g>';
  (window.JosnaExt = window.JosnaExt || []).push({
    id: "course",
    init(c) { ctx = c; },
    view: { title: "কোর্স, আইসিটি ও ক্লাস", head: "শেখা ও ক্লাস", icon: ICON, render },
    welcome() {
      return [
        { label: "ধাপে ধাপে কোর্স", sub: "একদম শুরু থেকে", icon: ICON, action: () => go("course") },
        { label: "ক্লাসের কাজ", sub: "শিক্ষক ও ছাত্রের জন্য", icon: ICON, action: () => go("class") },
      ];
    },
    help() {
      return [{ label: "ধাপে ধাপে কোর্স", action: () => go("course") }, { label: "আইসিটি অনুশীলন", action: () => go("ict") }];
    },
    actions() {
      return [["learn.course", "শেখা: কোর্স খুলুন", () => go("course")],
        ["learn.ict", "শেখা: আইসিটি অনুশীলন", () => go("ict")],
        ["learn.class", "শেখা: ক্লাসের কাজ", () => go("class")]];
    },
  });
})();
