// ব্লক থেকে কোড আর কোড থেকে ব্লকের পরীক্ষা (DOM ছাড়া)।
// চালান:  node tests/blocks_test.mjs
// --emit দিলে পরীক্ষার বদলে কিছু প্রোগ্রাম JSON হিসেবে ছাপে; test_blocks.py সেগুলো সত্যিকার জোছনায় চালায়।
// --roundtrip ফাইল… দিলে প্রতিটি ফাইল ব্লক হয়ে ফিরে যে কোড দেয় সেটা ছাপে।
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const B = createRequire(import.meta.url)("../josna/ide/static/blocks.js");

// ───────────── ব্লক বানানোর ছোট সহায়ক ─────────────
const blk = (type, fields = {}, slots = {}, extra = {}) => ({ type, fields, slots, ...extra });
const st = (...blocks) => ({ version: 1, blocks });
const V = (name) => blk("var", { name });
const S = (text) => blk("str", { text });
const M = (op, a, b) => blk("math", { op }, { a, b });
const C = (op, a, b) => blk("compare", { op }, { a, b });
const L = (op, a, b) => blk("logic", { op }, { a, b });
const N = (a) => blk("not", {}, { a });
const join = (a, b) => blk("join", {}, { a, b });
const print = (...items) => blk("print", {}, {}, { items });
const set = (name, value) => blk("set", { name }, { value });
const change = (name, value, op = "+=") => blk("change", { name, op }, { value });
const iff = (cond, body, orelse = null, elifs = []) => blk("if", {}, { cond }, { body, elifs, orelse });
const repeat = (count, body) => blk("repeat", {}, { count }, { body });
const range = (name, start, end, body) => blk("for_range", { name }, { start, end }, { body });
const each = (name, seq, body) => blk("for_each", { name }, { seq }, { body });
const loop = (cond, body) => blk("while", {}, { cond }, { body });
const func = (fname, params, body, globals = true) => blk("func", { fname, globals }, {}, { params, body });
const call = (fname, ...items) => blk("call", { fname }, {}, { items });
const fcall = (fname, ...items) => blk("fcall", { fname }, {}, { items });
const ret = (value) => blk("return", {}, { value });

const code = (...blocks) => B.toCode(st(...blocks));
const gen = (...blocks) => B.generate(st(...blocks));
const lines = (...l) => l.join("\n") + "\n";
/** id আর ফাঁকা লাইনের চিহ্ন বাদে ব্লকের গড়ন। */
const shape = (x) => JSON.parse(JSON.stringify(x, (k, v) => (k === "id" || k === "gap" ? undefined : v)));
const types = (state) => state.blocks.map((b) => b.type);
const allTypes = (list, out = []) => {
  for (const b of list) {
    out.push(b.type);
    for (const k of ["body", "orelse"]) if (b[k]) allTypes(b[k], out);
    (b.elifs || []).forEach((e) => allTypes(e.body, out));
  }
  return out;
};

const tests = [];
const test = (name, fn) => tests.push([name, fn]);

test("দেখাও, ইনপুট আর চলক", () => {
  assert.equal(code(print("আম", "৫", "3.5", "-২")), 'দেখাও("আম", ৫, ৩.৫, -২)\n');
  assert.equal(code(print()), "দেখাও()\n");
  assert.equal(code(blk("input", { name: "নাম" }, { prompt: "নাম কী? " })), 'নাম = ইনপুট("নাম কী? ")\n');
  assert.equal(code(blk("input", { name: "ন", kind: "int" }, { prompt: "" })), "ন = পূর্ণসংখ্যা(ইনপুট())\n");
  assert.equal(code(blk("input", { name: "দ", kind: "float" }, { prompt: "দাম: " })), 'দ = দশমিক(ইনপুট("দাম: "))\n');
  assert.equal(code(set("ক", "১০"), change("ক", "২"), change("ক", "৩", "*=")), lines("ক = ১০", "ক += ২", "ক *= ৩"));
  assert.equal(code(print("০০৭", "১২.", "৫ টাকা")), 'দেখাও("০০৭", "১২.", "৫ টাকা")\n', "সংখ্যা নয় এমন লেখা লেখাই থাকে");
  assert.equal(B.toCode(st(set("ক", "১০")), { digits: "en" }), "ক = 10\n");
});

test("হিসাব আর লেখার ব্লক", () => {
  const p = (v) => code(print(v)).trimEnd();
  assert.equal(p(blk("random", {}, { from: "১", to: "৬" })), "আমদানি এলোমেলো\n\nদেখাও(এলোমেলো.সংখ্যা(১, ৬))");
  assert.equal(p(blk("round", {}, { value: "৩.৭" })), "দেখাও(গোল(৩.৭))");
  assert.equal(p(blk("round", {}, { value: "৩.৭১", places: "১" })), "দেখাও(গোল(৩.৭১, ১))");
  assert.equal(p(blk("neg", {}, { a: "৩" })), "দেখাও(-৩)");
  assert.equal(p(blk("neg", {}, { a: M("+", "১", "২") })), "দেখাও(-(১ + ২))");
  assert.equal(p(blk("neg", {}, { a: M("**", "২", "২") })), "দেখাও(-২ ** ২)");
  assert.equal(p(blk("bool", { value: "মিথ্যা" })), "দেখাও(মিথ্যা)");
  assert.equal(p(S("৫")), 'দেখাও("৫")');
  assert.equal(p(S("")), 'দেখাও("")');
  assert.equal(p(blk("len", {}, { value: "বাংলা" })), 'দেখাও(দৈর্ঘ্য("বাংলা"))');
  assert.equal(p(blk("convert", { fn: "পূর্ণসংখ্যা" }, { value: "৫" })), "দেখাও(পূর্ণসংখ্যা(৫))");
  assert.equal(p(join("বয়স: ", "১২")), 'দেখাও("বয়স: " + লেখা(১২))');
  assert.equal(p(join(join("ক", "খ"), join("গ", blk("convert", { fn: "লেখা" }, { value: "১" })))), 'দেখাও("ক" + "খ" + "গ" + লেখা(১))');
  assert.equal(code(set("ন", "১"), print(join("ন = ", V("ন")))), lines("ন = ১", 'দেখাও("ন = " + লেখা(ন))'));
  assert.equal(p(M("*", join("ক", "খ"), "২")), 'দেখাও(("ক" + "খ") * ২)');
});

test("তালিকার ব্লক", () => {
  const make = blk("list_new", { name: "ফল" }, {}, { items: ["আম", "জাম"] });
  assert.equal(
    code(make, blk("list_add", { name: "ফল" }, { value: "লিচু" }), blk("list_set", { name: "ফল" }, { index: "০", value: "কলা" }),
      print(blk("item", { name: "ফল" }, { index: "১" }), blk("len", {}, { value: V("ফল") }), blk("convert", { fn: "যোগফল" }, { value: blk("list", {}, {}, { items: ["১", "২"] }) }))),
    lines('ফল = ["আম", "জাম"]', 'ফল.যোগকরো("লিচু")', 'ফল[০] = "কলা"', "দেখাও(ফল[১], দৈর্ঘ্য(ফল), যোগফল([১, ২]))"));
});

test("শর্ত আর বারবার", () => {
  const out = code(set("ক", "১"), iff(C("==", V("ক"), "১"), [print("এক")], [print("অন্য")], [{ cond: C(">", V("ক"), "১"), body: [print("বড়")] }]),
    repeat("৩", [print("হাই")]), range("i", "১", "৪", [print(V("i"))]), range("j", "", "৩", []),
    each("জিনিস", blk("list", {}, {}, { items: ["১"] }), [blk("continue"), blk("break")]),
    loop(L("and", C("<", V("ক"), "৫"), N(blk("bool", { value: "মিথ্যা" }))), [change("ক", "১")]));
  assert.equal(out, lines("ক = ১", "যদি ক == ১:", '    দেখাও("এক")', "নাহলে যদি ক > ১:", '    দেখাও("বড়")', "নাহলে:", '    দেখাও("অন্য")',
    "প্রতিটি _ মধ্যে পরিসর(৩):", '    দেখাও("হাই")', "প্রতিটি i মধ্যে পরিসর(১, ৪):", "    দেখাও(i)", "প্রতিটি j মধ্যে পরিসর(৩):", "    পাস",
    "প্রতিটি জিনিস মধ্যে [১]:", "    চালিয়েযাও", "    থামো", "যতক্ষণ ক < ৫ এবং না মিথ্যা:", "    ক += ১"));
});

test("কাজ: ইনপুট, ফেরত, বৈশ্বিক আর ডাকা", () => {
  const out = code(set("মোট", "০"), func("যোগ করো", ["ক", "খ"], [change("মোট", M("+", V("ক"), V("খ"))), ret(V("মোট"))]),
    call("যোগ করো", "১", "২"), print(fcall("যোগ করো", "৩", "৪")));
  assert.equal(out, lines("মোট = ০", "", "কাজ যোগ_করো(ক, খ):", "    বৈশ্বিক মোট", "    মোট += ক + খ", "    ফেরত মোট", "", "যোগ_করো(১, ২)", "দেখাও(যোগ_করো(৩, ৪))"));
  assert.equal(code(func("চ", [], [set("স্থানীয়", "১"), ret("")])), lines("কাজ চ():", "    স্থানীয় = ১", "    ফেরত"), "শুধু ভিতরে লাগলে বৈশ্বিক নয়");
  assert.equal(code(func("চ", [], [set("ফল", "১")]), call("চ"), print(V("ফল"))), lines("কাজ চ():", "    বৈশ্বিক ফল", "    ফল = ১", "", "চ()", "দেখাও(ফল)"));
  const early = gen(call("চ"), func("চ", [], []));
  assert.equal(early.code, lines("চ()", "", "কাজ চ():", "    পাস"));
  assert.match(Object.values(early.problems)[0], /আগে কাজটা বানান/);
  const missing = gen(call("নেই"), print(fcall("নেই")));
  assert.equal(missing.code, lines("পাস", "দেখাও(০)"));
  assert.equal(Object.keys(missing.problems).length, 3, "ভিতরের ব্লক আর তার লাইন দুটোই দাগানো");
});

test("ভুল জায়গার থামো আর ফেরত ক্ষতিহীন", () => {
  const out = gen(blk("break"), ret("১"), func("চ", [], [blk("break")]), repeat("১", [func("ছ", [], [blk("continue")])]));
  assert.ok(!/থামো|চালিয়েযাও|ফেরত/.test(out.code), out.code);
  assert.equal(Object.keys(out.problems).length, 4);
});

test("আঁকা আর মন্তব্য", () => {
  const turtle = [blk("turtle_move", { dir: "পিছাও" }, { amount: "৫" }), blk("turtle_turn", { dir: "বামে" }, { angle: "৯০" }),
    blk("turtle_pen", { pen: "কলম_নামাও" }), blk("turtle_color", { color: "green" }), blk("turtle_width", {}, { size: "৩" }),
    blk("turtle_circle", {}, { radius: "৫০" }), blk("turtle_goto", {}, { x: "০", y: "-১০" }), blk("turtle_write", {}, { text: "জোছনা" }), blk("turtle_hide")];
  assert.equal(code(blk("comment", { text: "আঁকা\nশুরু" }), ...turtle), lines("# আঁকা শুরু", "আমদানি কচ্ছপ", "কাছিম = কচ্ছপ.কচ্ছপ()", "",
    "কাছিম.পিছাও(৫)", "কাছিম.বামে(৯০)", "কাছিম.কলম_নামাও()", 'কাছিম.রং("green")', "কাছিম.মোটা(৩)", "কাছিম.বৃত্ত(৫০)", "কাছিম.যাও(০, -১০)",
    'কাছিম.লেখো("জোছনা")', "কাছিম.লুকাও()", "", "কচ্ছপ.শেষ()"));
  assert.match(code(set("কাছিম", "১"), turtle[0]), /কাছিম_২ = কচ্ছপ\.কচ্ছপ\(\)/);
  assert.equal(code(repeat("১", [blk("comment", { text: "কিছু নেই" })])), lines("প্রতিটি _ মধ্যে পরিসর(১):", "    # কিছু নেই", "    পাস"));
});

test("অগ্রাধিকার অনুযায়ী বন্ধনী", () => {
  const p = (v) => code(print(v)).slice("দেখাও(".length, -2);
  assert.equal(p(M("*", M("+", "১", "২"), "৩")), "(১ + ২) * ৩");
  assert.equal(p(M("+", M("*", "১", "২"), "৩")), "১ * ২ + ৩");
  assert.equal(p(M("-", "১", M("-", "২", "৩"))), "১ - (২ - ৩)");
  assert.equal(p(M("-", M("-", "১", "২"), "৩")), "১ - ২ - ৩");
  assert.equal(p(M("**", M("**", "২", "৩"), "২")), "(২ ** ৩) ** ২");
  assert.equal(p(M("**", "২", M("**", "৩", "২"))), "২ ** ৩ ** ২");
  assert.equal(p(M("**", "-২", "২")), "(-২) ** ২");
  assert.equal(p(M("-", "১", "-২")), "১ - (-২)");
  assert.equal(p(C("==", C("<", "১", "২"), blk("bool", {}))), "(১ < ২) == সত্য");
  assert.equal(p(C("==", N(blk("bool", {})), "১")), "(না সত্য) == ১");
  assert.equal(p(N(C("==", "১", "২"))), "না ১ == ২");
  assert.equal(p(N(L("or", blk("bool", {}), blk("bool", {})))), "না (সত্য অথবা সত্য)");
  assert.equal(p(L("and", L("or", "সত্য", "মিথ্যা"), "সত্য")), "(সত্য অথবা মিথ্যা) এবং সত্য");
  assert.equal(p(L("or", L("and", "সত্য", "মিথ্যা"), "সত্য")), "সত্য এবং মিথ্যা অথবা সত্য");
  assert.equal(p(C("in", M("+", "১", "২"), blk("list", {}, {}, { items: ["৩"] }))), "১ + ২ মধ্যে [৩]");
});

const NASTY = ['সে বলল "হ্যাঁ"', "C:\\নতুন\\t", "{ক} আর }{ আর {{", "প্রথম\nদ্বিতীয়\tট্যাব", "'একক' \"\"\" তিন", "শেষে ব্যাকস্ল্যাশ\\", "a # b", "দাঁড়ি। শেষঃ", "“বাঁকা” × ÷ –"];

test("লেখার ভিতরের চিহ্ন", () => {
  assert.equal(code(print(NASTY[0])), 'দেখাও("সে বলল \\"হ্যাঁ\\"")\n');
  assert.equal(code(print("ক\nখ\\{গ}")), 'দেখাও("ক\\nখ\\\\{গ}")\n');
  assert.equal(code(print("ক\rখ")), 'দেখাও("ক\\rখ")\n');
  for (const text of NASTY) {
    const back = B.fromCode(code(print(text)));
    assert.deepEqual(shape(back.blocks), shape(B.clean(st(print(text))).state.blocks), text);
  }
});

test("নাম ঠিক করা", () => {
  const p = (name) => code(set(name, "১")).split(" = ")[0];
  assert.equal(p("মোট সংখ্যা"), "মোট_সংখ্যা");
  assert.equal(p("  a-b  "), "a_b");
  assert.equal(p("১ম"), "ন_১ম");
  assert.equal(p("দাম (টাকা)!"), "দাম_টাকা");
  assert.equal(p("যদি"), "যদি_১");
  assert.equal(p("যোগকরো"), "যোগকরো_১");
  assert.equal(p("index"), "index_১");
  assert.equal(p("লেখা"), "লেখা_১");
  assert.equal(p("print"), "print_১");
  assert.equal(p("কচ্ছপ"), "কচ্ছপ_১");
  assert.equal(p("!!!"), "চলক");
  assert.equal(code(set("a b", "১"), set("a_b", "২")), lines("a_b = ১", "a_b_২ = ২"), "দুটো আলাদা নাম এক হয় না");
  assert.equal(code(set("যোগ", "১"), func("যোগ", [], []), call("যোগ")), lines("যোগ = ১", "", "কাজ যোগ_কাজ():", "    পাস", "", "যোগ_কাজ()"));
  assert.equal(code(func("চ", ["ক", "ক"], [])), lines("কাজ চ(ক, ক_২):", "    পাস"));
  assert.ok(Object.keys(gen(set("যদি", "১")).problems).length);
});

test("ফাঁকা বা ভুল ঘরে ক্ষতিহীন মান আর দাগ", () => {
  const out = gen(print(""), set("ক", M("+", "", "আম")), loop("", []), iff("হয়তো", []), range("i", "", "", []), each("খ", "", []));
  assert.equal(out.code, lines('দেখাও("")', "ক = ০ + ০", "যতক্ষণ মিথ্যা:", "    পাস", "যদি মিথ্যা:", "    পাস",
    "প্রতিটি i মধ্যে পরিসর(০):", "    পাস", "প্রতিটি খ মধ্যে []:", "    পাস"));
  assert.ok(Object.keys(out.problems).length >= 6);
});

test("আগে রাখা হয়নি এমন চলক", () => {
  const out = gen(print(V("মোট")), change("গণনা_১", "১"), blk("list_add", { name: "ফল" }, { value: "আম" }));
  assert.equal(out.code, lines("মোট = ০", "গণনা_১ = ০", "ফল = []", "দেখাও(মোট)", "গণনা_১ += ১", 'ফল.যোগকরো("আম")'));
  assert.equal(out.lines[0], out.lines[3], "শুরুর লাইনটাও একই ব্লকের");
  assert.equal(code(func("চ", ["ন"], [print(V("ন"))])), lines("কাজ চ(ন):", "    দেখাও(ন)"));
  assert.match(code(func("চ", ["ন"], []), print(V("ন"))), /^ন = ০\n/);
});

test("লাইন থেকে ব্লক", () => {
  const out = B.generate({ blocks: [blk("repeat", {}, { count: "২" }, { id: "r", body: [blk("print", {}, {}, { id: "p", items: ["ক"] })] })] });
  assert.deepEqual(out.lines, ["r", "p"]);
  assert.equal(out.code.split("\n").length - 1, out.lines.length);
  const raw = B.generate({ blocks: [blk("code", {}, {}, { id: "c", code: 'x = """এক\nদুই"""' }), blk("print", {}, {}, { id: "p", items: [] })] });
  assert.deepEqual(raw.lines, ["c", "c", "p"]);
});

test("সহজ কোড পুরোটাই ব্লক হয়", () => {
  const src = lines("# শুরু", "মোট = ০", "", "কাজ বর্গ(ন):", "    ফেরত ন * ন", "",
    "প্রতিটি ক মধ্যে পরিসর(১, ৬):  # পাঁচ বার", "    যদি ক % ২ == ০ এবং ক > ১:", "        মোট += বর্গ(ক)", "    নাহলে যদি ক == ৩:", "        চালিয়েযাও",
    "    নাহলে:", "        দেখাও(f)", "    # শেষ", "তালিকা_ক = [১, -২, ৩.৫]", "তালিকা_ক[০] = বর্গ(৩) ** ২", "তালিকা_ক.যোগকরো(তালিকা_ক[১])",
    'f = "ক" + লেখা(মোট)', "দেখাও(f, দৈর্ঘ্য(তালিকা_ক), গোল(৩.৭), সত্য)");
  const state = B.fromCode(src.replace("        দেখাও(f)", "        দেখাও(মোট)"));
  assert.ok(!allTypes(state.blocks).includes("code"), JSON.stringify(allTypes(state.blocks)));
  assert.equal(B.toCode(state), src.replace("        দেখাও(f)", "        দেখাও(মোট)"));
});

test("লেখার ভিন্ন ভঙ্গি একই ব্লক", () => {
  const out = (src) => B.toCode(B.fromCode(src));
  assert.equal(out("x=5\nযদি x>3 :\n  দেখাও( 'বড়' )।\nনা হলে যদি x>1:\n  পাস\nঅন্যথায়:\n  দেখাও(x)\n"),
    lines("x = ৫", "যদি x > ৩:", '    দেখাও("বড়")', "নাহলে যদি x > ১:", "    পাস", "নাহলে:", "    দেখাও(x)"));
  assert.equal(out("ক = ১\r\nক += (২ + ৩) * ৪\r\n"), lines("ক = ১", "ক += (২ + ৩) * ৪"));
  assert.equal(out("যতক্ষণ সত্য:\n\tথামো\n"), lines("যতক্ষণ সত্য:", "    থামো"));
  assert.equal(out("দেখাও(১,\n      ২)\n"), "দেখাও(১, ২)\n");
  const late = "দেখাও(১)\nআমদানি এলোমেলো\nদেখাও(এলোমেলো.সংখ্যা(১, ২))\n";
  assert.equal(out(late), late, "মাঝখানের আমদানি জায়গা বদলায় না");
  assert.deepEqual(types(B.fromCode("# ক\nআমদানি কচ্ছপ\nআমদানি এলোমেলো\nকাছিম = কচ্ছপ.কচ্ছপ()\nকাছিম.এগোও(এলোমেলো.সংখ্যা(১, ৯))\nকচ্ছপ.শেষ()\n")), ["comment", "turtle_move"]);
});

// যা ব্লকে ধরে না, তা অক্ষরে অক্ষরে থাকে
const KEPT = [
  'দেখাও(f"{ক} টাকা")\n', 'print("hi")\n', "ক, খ = ১, ২\n", "দেখাও(১ < ২ < ৩)\n", 'দেখাও("ক", sep="")\n', "x = [i প্রতিটি i মধ্যে পরিসর(৩)]\n",
  "শ্রেণী ক:\n    কাজ চ(নিজ):\n        পাস\n", "চেষ্টা:\n    দেখাও(১)\nধরো ত্রুটি:\n    পাস\nঅবশেষে:\n    পাস\n",
  "প্রতিটি i মধ্যে পরিসর(০, ১০, ২):\n    দেখাও(i)\nনাহলে:\n    পাস\n", "@দ্রুত\nকাজ চ(ন):\n    ফেরত ন\n",
  "কাজ চ(ন=১):\n    ফেরত ন\nচ()\n", "কাজ চ(a, b, c, d):\n    পাস\nচ(১, ২, ৩, ৪)\n", 'লেখা_ক = """এক\n  দুই\n"""\n',
  "যদি x:\n    দেখাও(১)\n", "থামো\n", "ফেরত ১\n", "x = 0x1f\n", "x = 'a\\qb'\n", "ক = ১; খ = ২\n", "দেখাও(\n    ১,  # এক\n    ২)\n", "যদি সত্য: পাস\n",
];
test("যা ব্লকে ধরে না তা হুবহু থাকে", () => {
  for (const src of KEPT) {
    const state = B.fromCode(src);
    assert.equal(B.toCode(state), src, src);
    assert.ok(types(state).includes("code") || /যদি x/.test(src), src + JSON.stringify(types(state)));
  }
});

test("ভিতরের কোড ব্লক গভীরতা ঠিক রাখে", () => {
  const src = 'যদি সত্য:\n    ক = """এক\nদুই"""\n    খ = {\n        "a": ১,\n    }\n';
  const state = B.fromCode(src);
  assert.deepEqual(allTypes(state.blocks), ["if", "code", "code"]);
  assert.equal(B.toCode(state), src);
  const moved = B.toCode({ blocks: [state.blocks[0].body[1]] });
  assert.equal(moved, 'খ = {\n    "a": ১,\n}\n');
});

test("কোড → ব্লক → কোড দুবারে আর বদলায় না", () => {
  for (const src of [...KEPT, ...B.examples.map((e) => e.code), "x = ১\n  y = ২\n", "# শুধু মন্তব্য\n", "", "\n\n", "যদি ক:\n", "((((\n", '"""\n']) {
    const once = B.toCode(B.fromCode(src));
    assert.equal(B.toCode(B.fromCode(once)), once, JSON.stringify(src));
  }
  for (const e of B.examples) {
    const state = B.fromCode(e.code);
    assert.ok(!allTypes(state.blocks).includes("code"), e.title);
    assert.equal(B.toCode(state), e.code, e.title);
    assert.deepEqual(B.generate(state).problems, {}, e.title);
  }
});

test("ফাঁকা লাইন বারবার খুললে বাড়ে না", () => {
  const src = "আমদানি কচ্ছপ\nকাছিম = কচ্ছপ.কচ্ছপ()\n\nকাছিম.এগোও(১)\n\nকচ্ছপ.শেষ()\n";
  assert.equal(B.toCode(B.fromCode(src)), src);
});

test("সীমার বাইরে গেলে কিছু হারায় না", () => {
  const long = "ক = " + Array(200).fill("১").join(" + ") + "\n";
  assert.equal(B.toCode(B.fromCode(long)), long);
  let deep = "";
  for (let i = 0; i < 80; i++) deep += " ".repeat(i) + "যদি সত্য:\n";
  deep += " ".repeat(80) + "পাস\n";
  assert.equal(B.toCode(B.fromCode(deep)), deep);
  const many = Array(3500).fill("ক = ১").join("\n") + "\n";
  assert.equal(B.toCode(B.fromCode(many)), many);
  const huge = 'ক = "' + "অ".repeat(30000) + '"\n';
  assert.equal(B.toCode(B.fromCode(huge)), huge);
  for (const s of ["(".repeat(5000), "[".repeat(3000) + "]".repeat(3000), "না ".repeat(3000) + "ক", "ক = " + "-".repeat(5000) + "১"]) {
    assert.doesNotThrow(() => B.fromCode("ক = ১\n" + s + "\n"));
  }
});

test("যেকোনো টুকরো পড়তে গিয়ে ভুল ছোড়ে না", () => {
  const pieces = ["যদি ", "কাজ ", "ক", " = ", "(", ")", "[", "]", ":", "\n", "    ", '"', "'", '"""', "#", "\\", ",", ".", "নাহলে", "১", " + ", "দেখাও", "ফেরত ", "আমদানি কচ্ছপ", "।", "f", "।\n"];
  let seed = 7;
  const random = (n) => (seed = (seed * 48271) % 2147483647) % n;
  for (let i = 0; i < 3000; i++) {
    let src = "";
    for (let n = random(25); n > 0; n--) src += pieces[random(pieces.length)];
    let state;
    assert.doesNotThrow(() => { state = B.fromCode(src); B.toCode(state); }, JSON.stringify(src));
  }
});

test("ভুলভাল অবস্থা কখনো ভুল ছোড়ে না", () => {
  const cyclic = { blocks: [] };
  let node = cyclic;
  for (let i = 0; i < 500; i++) { const next = { type: "if", slots: { cond: "" }, body: [] }; (node.blocks || node.body).push(next); node = next; }
  const bad = [null, undefined, 5, "ভাঙা {", "[]", [], {}, { blocks: "x" }, { blocks: [null, 1, "a", {}, { type: 7 }] }, { blocks: [{ type: "constructor" }, { type: "__proto__" }] },
    { blocks: [{ type: "print", items: "x", slots: null, fields: 3 }] }, { blocks: [{ type: "math" }] }, { blocks: [{ type: "set", slots: { value: { type: "print" } } }] },
    { blocks: [{ type: "if", elifs: "x", orelse: 1, body: {} }] }, { version: 99, blocks: [{ type: "নতুন_ধরন" }] }, { vars: [1, null, ""], imports: ["os"], turtle: "yes" }, cyclic];
  for (const input of bad) {
    assert.doesNotThrow(() => { B.clean(input); B.toCode(input); }, JSON.stringify(input === cyclic ? "deep" : input));
  }
  const unknown = B.clean({ blocks: [{ type: "জাদু" }, { type: "জাদু", code: "ক = ১" }, { type: "print", items: ["ক"] }] });
  assert.deepEqual(types(unknown.state), ["code", "print"]);
  assert.equal(unknown.messages.length, 1);
  assert.equal(B.clean({ blocks: [{ type: "change", fields: { op: "; rm", name: "ক" } }] }).state.blocks[0].fields.op, "+=");
  assert.equal(B.clean({ blocks: [{ type: "turtle_color", fields: { color: '") + 1 #' } }] }).state.blocks[0].fields.color, "red");
  assert.deepEqual(B.clean({ imports: ["os", "এলোমেলো"] }).state.imports, ["এলোমেলো"]);
  const ids = B.clean({ blocks: [blk("break", {}, {}, { id: "a" }), blk("break", {}, {}, { id: "a" }), blk("break", {}, {}, { id: '"]' })] }).state.blocks.map((b) => b.id);
  assert.equal(new Set(ids).size, 3);
  assert.ok(ids.every((id) => /^\w+$/.test(id)));
});

test("অবস্থা JSON হয়ে ফিরে একই থাকে", () => {
  for (const e of B.examples) {
    const state = B.fromCode(e.code);
    assert.deepEqual(B.clean(JSON.stringify(state)).state, state);
  }
});

// ───────────── test_blocks.py এর জন্য প্রোগ্রাম ─────────────
const run = (name, output, ...blocks) => ({ name, code: code(...blocks), output });
function programs() {
  const fruit = blk("list_new", { name: "ফল" }, {}, { items: ["আম", "জাম"] });
  const list = [
    run("লেখা", "আসসালামু আলাইকুম\n", print("আসসালামু আলাইকুম")),
    run("যোগ", "৭\n", set("ক", "৩"), change("ক", "৪"), print(V("ক"))),
    run("অগ্রাধিকার", "৯ ৭ ২\n", print(M("*", M("+", "১", "২"), "৩"), M("+", "১", M("*", "২", "৩")), M("-", "১০", M("-", "১০", "২")))),
    run("ভাগ", "২.৫ ২ ১ ৮ ৪ -৪\n", print(M("/", "৫", "২"), M("//", "৫", "২"), M("%", "৫", "২"), M("**", "২", "৩"), M("**", "-২", "২"), blk("neg", {}, { a: M("**", "২", "২") }))),
    run("তুলনা", "সত্য মিথ্যা সত্য সত্য\n", print(C("<", "১", "২"), N(C("<=", "১", "২")), L("or", "মিথ্যা", "সত্য"), C("in", "আ", "আম"))),
    run("যদি", "বড়\n", set("ক", "৮"), iff(C(">", V("ক"), "৫"), [print("বড়")], [print("ছোট")])),
    run("যদি-নাহলে-যদি", "মাঝারি\n", set("ক", "৩"), iff(C(">", V("ক"), "৫"), [print("বড়")], [print("ছোট")], [{ cond: C(">", V("ক"), "১"), body: [print("মাঝারি")] }])),
    run("বার বার", "জোছনা\nজোছনা\n", repeat("২", [print("জোছনা")])),
    run("পরিসর", "১\n২\n৩\n", range("i", "১", "৪", [print(V("i"))])),
    run("যতক্ষণ আর থামো", "১\n২\n", set("ন", "০"), loop("সত্য", [change("ন", "১"), iff(C("==", V("ন"), "৩"), [blk("break")]), print(V("ন"))])),
    run("তালিকা", "২\n৩ লিচু\n", fruit, print(blk("len", {}, { value: V("ফল") })), blk("list_add", { name: "ফল" }, { value: "লিচু" }),
      print(blk("len", {}, { value: V("ফল") }), blk("item", { name: "ফল" }, { index: "২" }))),
    run("তালিকার ঘর", "['কলা', 'জাম'] কলা\n", fruit, blk("list_set", { name: "ফল" }, { index: "০", value: "কলা" }), print(V("ফল"), blk("item", { name: "ফল" }, { index: "০" }))),
    run("প্রতিটি আর যোগফল", "১\n২\n৩\n৬ ৩ ১\n", set("সব_১", blk("list", {}, {}, { items: ["১", "২", "৩"] })), each("x", V("সব_১"), [print(V("x"))]),
      print(blk("convert", { fn: "যোগফল" }, { value: V("সব_১") }), blk("convert", { fn: "সর্বোচ্চ" }, { value: V("সব_১") }), blk("convert", { fn: "সর্বনিম্ন" }, { value: V("সব_১") }))),
    run("জোড়া", "বয়স: ১২ বছর\n", set("বয়স", "১২"), print(join(join("বয়স: ", V("বয়স")), " বছর"))),
    ...NASTY.map((text, i) => run("চিহ্ন " + i, null, print(text))),
    run("নাম", "১৫\n", set("যদি", "১"), set("মোট সংখ্যা", "২"), set("print", "৪"), set("১ম", "৮"), print(M("+", M("+", V("যদি"), V("মোট সংখ্যা")), M("+", V("print"), V("১ম"))))),
    run("কাজ", "৫\n১০\n১০\n", set("মোট", "০"), func("যোগ করো", ["ক", "খ"], [change("মোট", M("+", V("ক"), V("খ"))), ret(V("মোট"))]),
      print(fcall("যোগ করো", "২", "৩")), call("যোগ করো", "২", "৩"), print(V("মোট")), print(fcall("যোগ করো", "০", "০"))),
    run("গোল আর দৈব", "৩ ৩.১৪ ৫\n", print(blk("round", {}, { value: "৩.৪" }), blk("round", {}, { value: "৩.১৪১৬", places: "২" }), blk("random", {}, { from: "৫", to: "৫" }))),
    run("ফাঁকা ঘর", "\n০\n", print(""), set("ক", M("+", "", "ভুল")), loop("", [print("না")]), iff("", [blk("break")]), print(V("ক"))),
    run("ভুল জায়গা", "শেষ\n", blk("break"), ret("১"), call("নেই"), blk("comment", { text: "মন্তব্য" }), print("শেষ")),
    run("আগে রাখা হয়নি", "০ ['আম']\n১\n", blk("list_add", { name: "ঝুড়ি" }, { value: "আম" }), print(V("অজানা"), V("ঝুড়ি")), change("গুনতি", "১"), print(V("গুনতি"))),
    // ইনপুট আর আঁকা: চালানো হয় না, শুধু josna check
    { name: "ইনপুট", code: code(blk("input", { name: "নাম", kind: "int" }, { prompt: "কত? " }), print(V("নাম"))), output: null, norun: true },
    { name: "আঁকা", code: code(repeat("৪", [blk("turtle_move", {}, { amount: "১০০" }), blk("turtle_turn", {}, { angle: "৯০" })]), blk("turtle_color"), blk("turtle_hide")), output: null, norun: true },
    ...B.examples.map((e) => ({ name: e.title, code: B.toCode(B.fromCode(e.code)), output: null, norun: true })),
  ];
  // চিহ্নওয়ালা লেখাগুলোর আউটপুট হুবহু সেই লেখা (ইংরেজি অঙ্ক নেই, তাই বাংলা আউটপুটে বদলায় না)
  NASTY.forEach((text, i) => { list.find((p) => p.name === "চিহ্ন " + i).output = text + "\n"; });
  return list;
}

/** এলোমেলো গভীর হিসাবের ব্লক: আমাদের কম-বন্ধনীর কোড আর সব-বন্ধনীর কোডের অর্থ একই হতে হবে। */
function precedence() {
  let seed = 11;
  const random = (n) => (seed = (seed * 48271) % 2147483647) % n;
  const pick = (a) => a[random(a.length)];
  const tree = (depth) => {
    if (depth > 3 || random(3) === 0) return String(random(7) - 2);
    const next = () => tree(depth + 1);
    // শর্তের ঘরে সরাসরি সংখ্যা লেখা যায় না, তাই গোল() ব্লকে মুড়ে দেওয়া
    const truth = () => { const v = next(); return typeof v === "string" ? blk("round", {}, { value: v }) : v; };
    switch (random(6)) {
      case 0: return blk("neg", {}, { a: next() });
      case 1: return N(truth());
      case 2: return C(pick(["==", "<", ">=", "!="]), next(), next());
      case 3: return L(pick(["and", "or"]), truth(), truth());
      default: return M(pick(["+", "-", "*", "/", "%", "//", "**"]), next(), next());
    }
  };
  return Array.from({ length: 400 }, () => {
    const block = tree(0);
    return [code(set("r", block)), `r = ${full(block)}\n`];
  });
}
/** সব জায়গায় বন্ধনী দেওয়া কোড: জেনারেটরের অগ্রাধিকারের নিয়ম এতে লাগে না। */
function full(v) {
  if (typeof v === "string") return v.startsWith("-") ? `(${v})` : v;
  const s = v.slots;
  if (v.type === "neg") return `(-${full(s.a)})`;
  if (v.type === "not") return `(না ${full(s.a)})`;
  if (v.type === "round") return `গোল(${full(s.value)})`;
  const op = v.type === "logic" ? (v.fields.op === "and" ? "এবং" : "অথবা") : v.fields.op;
  return `(${full(s.a)} ${op} ${full(s.b)})`;
}

if (process.argv.includes("--roundtrip")) {
  const files = process.argv.slice(process.argv.indexOf("--roundtrip") + 1);
  process.stdout.write(JSON.stringify(files.map((f) => B.toCode(B.fromCode(readFileSync(f, "utf8"))))));
} else if (process.argv.includes("--emit")) {
  process.stdout.write(JSON.stringify({ programs: programs(), precedence: precedence(), reserved: [...B.reserved] }));
} else {
  let failed = 0;
  for (const [name, fn] of tests) {
    try { fn(); console.log("ok   " + name); }
    catch (e) { failed++; console.error("FAIL " + name + "\n" + (e.stack || e)); }
  }
  assert.ok(programs().length >= 20);
  console.log(`${tests.length - failed}/${tests.length} পাস`);
  process.exit(failed ? 1 : 0);
}
