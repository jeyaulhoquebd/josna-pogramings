// জোছনা ব্লক — ব্লক টেনে প্রোগ্রাম বানানো, পাশে আসল জোছনা কোড।
// এডিটর বা Monaco এর উপর নির্ভর করে না: ওয়েবসাইটেও এই ফাইলটাই চলে (সাথে app.blocks.css)।
// toCode / fromCode / generate এ DOM লাগে না, তাই node দিয়ে পরীক্ষা করা যায়।
(function (root) {
  "use strict";

  const VERSION = 1;
  // অন্যের দেওয়া .blocks.json যেন ব্রাউজার আটকে না দেয়
  const MAX_BLOCKS = 3000, MAX_DEPTH = 60, MAX_TEXT = 20000, MAX_CODE = 400000, MAX_ITEMS = 50, MAX_PARAMS = 3;
  // কোড পড়ার সময় আরও কম গভীরতা, যাতে বানানো ব্লক কখনো MAX_DEPTH ছাড়িয়ে বাদ না পড়ে
  const MAX_NEST = 20;
  const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
  const toBn = (s) => String(s).replace(/[0-9]/g, (d) => BN_DIGITS[d]);
  const toAscii = (s) => String(s).replace(/[০-৯]/g, (d) => BN_DIGITS.indexOf(d));
  // অনুবাদকের মতোই নাম মেলানো: অদৃশ্য অক্ষর বাদ, NFKC, আর চন্দ্রবিন্দু সবসময় কারের পরে
  const norm = (w) => String(w).replace(/[\u200c\u200d]/g, "").normalize("NFKC").replace(/\u0981([\u09be-\u09cc\u09d7])/g, "$1\u0981");
  const words = (s) => s.split(" ").map(norm);
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);

  // ───────────── কোন নাম চলকের নাম হতে পারে না (josna/keywords.py, builtins_bn.py এর সাথে মিল রাখতে হয়) ─────────────
  const KEYWORDS = {};
  for (const pair of ("যদি:if নাহলেযদি:elif নাহলে:else অন্যথায়:else মিলাও:match ক্ষেত্রে:case যতক্ষণ:while প্রতিটি:for মধ্যে:in থামো:break " +
    "চালিয়েযাও:continue পাস:pass কাজ:def ফাংশন:def ফেরত:return লাম্বডা:lambda ফলন:yield শ্রেণী:class শ্রেণি:class বৈশ্বিক:global " +
    "অস্থানীয়:nonlocal আমদানি:import থেকে:from হিসেবে:as এবং:and অথবা:or না:not হলো:is সত্য:True মিথ্যা:False কিছুনা:None " +
    "চেষ্টা:try ধরো:except অবশেষে:finally তোলো:raise নিশ্চিত:assert সাথে:with মুছো:del অসমলয়:async অপেক্ষা:await সমান্তরালে:parallel").split(" ")) {
    const [bn, en] = pair.split(":");
    KEYWORDS[norm(bn)] = en;
  }
  const ALIASES = {};
  for (const pair of ("__শুরু__:__init__ __লেখা__:__str__ __প্রতিনিধি__:__repr__ __দৈর্ঘ্য__:__len__ __সমান__:__eq__ __ছোট__:__lt__ " +
    "__যোগ__:__add__ __ডাকো__:__call__ __নাম__:__name__ __ফাইল__:__file__ অভিভাবক:super যোগকরো:append বাড়াও:extend ঢোকাও:insert " +
    "সরাও:remove তুলেনাও:pop ক্রমেসাজাও:sort উল্টেদাও:reverse খালিকরো:clear অনুলিপি:copy গণোকত:count অবস্থান:index বড়হাতের:upper " +
    "ছোটহাতের:lower ভাগকরো:split জুড়ে:join বদলাও:replace ছাঁটো:strip শুরুহয়:startswith শেষহয়:endswith খোঁজো:find বিন্যাস:format " +
    "চাবিগুলো:keys মানগুলো:values জোড়াগুলো:items পাও:get হালনাগাদ:update").split(" ")) {
    const [bn, en] = pair.split(":");
    ALIASES[norm(bn)] = en;
  }
  const RESERVED = new Set([
    ...Object.keys(KEYWORDS), ...Object.keys(ALIASES), ...Object.values(ALIASES),
    ...words("দেখাও বাংলা_আউটপুট ইনপুট খোলো পূর্ণসংখ্যা দশমিক লেখা বুলিয়ান তালিকা অভিধান সেট টাপল বস্তু ধরন দৈর্ঘ্য পরিসর যোগফল " +
      "সর্বোচ্চ সর্বনিম্ন পরম গোল ঘাত সাজাও উল্টাও গণনা জোড়া মানচিত্র ছাঁকো সব যেকোনো পরবর্তী পুনরাবৃত্তিকারী অক্ষর অক্ষরকোড দ্রুত " +
      "সমান্তরাল_পরিসর উদাহরণকিনা বৈশিষ্ট্যআছে সাহায্য প্রস্থান ত্রুটি মানত্রুটি ধরনত্রুটি সূচকত্রুটি চাবিত্রুটি শূন্যভাগত্রুটি " +
      "ফাইলনেইত্রুটি নামত্রুটি বৈশিষ্ট্যত্রুটি আমদানিত্রুটি রানটাইমত্রুটি এখনওবানানোহয়নি কচ্ছপ এলোমেলো"),
    ...("False None True and as assert async await break class continue def del elif else except finally for from global if import in is " +
      "lambda nonlocal not or pass raise return try while with yield print input len range int float str bool list dict set tuple object " +
      "type abs max min sum round pow open sorted reversed enumerate zip map filter all any next iter chr ord isinstance hasattr help " +
      "exit turtle random __builtins__ __doc__ __spec__ __debug__").split(" "),
  ]);

  const isNumber = (s) => /^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/.test(toAscii(s.trim()));
  const nameKey = (raw) => norm(raw).trim();
  function cleanName(raw, fallback) {
    let s = nameKey(raw).replace(/[\s-]+/g, "_").replace(/[^\p{L}\p{Mn}\p{Mc}\p{Nd}_]/gu, "");
    if (!s) return fallback;
    if (!/^[\p{L}_]/u.test(s)) s = "ন_" + s;  // নাম সংখ্যা বা কার দিয়ে শুরু হতে পারে না
    return RESERVED.has(s) ? s + "_১" : s;
  }
  function quote(text) {
    const s = text.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/\t/g, "\\t")
      .replace(/[\x00-\x1f\x7f-\x9f\u2028\u2029\p{Cs}]/gu, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
    return '"' + s + '"';
  }

  // ───────────── ব্লকের তালিকা ─────────────
  const CATS = [
    { id: "io", label: "দেখানো ও নেওয়া", color: "#2563a8" }, { id: "var", label: "চলক", color: "#a04f08" },
    { id: "math", label: "হিসাব", color: "#2e7d32" }, { id: "cond", label: "শর্ত", color: "#7b3fb5" },
    { id: "loop", label: "বারবার", color: "#a8432a" }, { id: "list", label: "তালিকা", color: "#0f6f68" },
    { id: "text", label: "লেখা", color: "#9d2f6b" }, { id: "func", label: "কাজ", color: "#4f46a5" },
    { id: "turtle", label: "আঁকা", color: "#3f6b1a" }, { id: "note", label: "মন্তব্য", color: "#5b6068" },
  ];
  const COLOR = Object.fromEntries(CATS.map((c) => [c.id, c.color]));

  const opts = (list) => list.split("|").map((p) => p.split("="));  // "মান=দেখানো নাম|…"
  const KIND = [["text", "লেখা"], ["int", "পূর্ণসংখ্যা"], ["float", "দশমিক সংখ্যা"]];
  const CHANGE = [["+=", "বাড়াও"], ["-=", "কমাও"], ["*=", "গুণ করো"], ["/=", "ভাগ করো"]];
  const MATH = [["+", "+"], ["-", "−"], ["*", "×"], ["/", "÷"], ["%", "ভাগশেষ"], ["//", "ভাগফল"], ["**", "ঘাত"]];
  const COMPARE = [["==", "সমান"], ["!=", "সমান নয়"], ["<", "<"], [">", ">"], ["<=", "≤"], [">=", "≥"], ["in", "আছে, এর মধ্যে"]];
  const CONVERT = opts("পূর্ণসংখ্যা=পূর্ণসংখ্যা বানাও|দশমিক=দশমিক বানাও|লেখা=লেখা বানাও|পরম=পরম মান|যোগফল=যোগফল|সর্বোচ্চ=সবচেয়ে বড়|সর্বনিম্ন=সবচেয়ে ছোট");
  const COLORS = opts("red=লাল|blue=নীল|green=সবুজ|orange=কমলা|yellow=হলুদ|purple=বেগুনি|pink=গোলাপি|black=কালো");

  // label এর {নাম} হলো fields বা slots এর চাবি; {items}, {args}, {params} হলো যত খুশি ঘর।
  // fields: [ধরন, শুরুর মান, পছন্দের তালিকা]; slots: "any" (যেকোনো), "num" (সংখ্যা), "bool" (শর্ত)
  const SPECS = {
    print: { cat: "io", label: "দেখাও {items}" },
    input: { cat: "io", label: "{prompt} জিজ্ঞেস করে {kind} নাও {name} এ", fields: { kind: ["op", "text", KIND], name: ["var", "নাম"] }, slots: { prompt: "any" } },
    set: { cat: "var", label: "রাখো {name} = {value}", fields: { name: ["var", "ক"] }, slots: { value: "any" } },
    change: { cat: "var", label: "{name} {op} {value}", fields: { name: ["var", "ক"], op: ["op", "+=", CHANGE] }, slots: { value: "num" } },
    list_new: { cat: "list", label: "তালিকা বানাও {name} = [ {items} ]", fields: { name: ["var", "ফল"] } },
    list_add: { cat: "list", label: "{name} তালিকায় যোগকরো {value}", fields: { name: ["var", "ফল"] }, slots: { value: "any" } },
    list_set: { cat: "list", label: "{name} এর ঘর {index} এ রাখো {value}", fields: { name: ["var", "ফল"] }, slots: { index: "num", value: "any" } },
    if: { cat: "cond", label: "যদি {cond}", slots: { cond: "bool" }, body: true },
    repeat: { cat: "loop", label: "{count} বার করো", slots: { count: "num" }, body: true },
    for_range: { cat: "loop", label: "প্রতিটি {name} মধ্যে পরিসর {start} থেকে {end} এর আগে", fields: { name: ["var", "ক"] }, slots: { start: "num", end: "num" }, body: true, optional: "start" },
    for_each: { cat: "loop", label: "প্রতিটি {name} মধ্যে {seq}", fields: { name: ["var", "জিনিস"] }, slots: { seq: "any" }, body: true },
    while: { cat: "loop", label: "যতক্ষণ {cond}", slots: { cond: "bool" }, body: true },
    break: { cat: "loop", label: "থামো" },
    continue: { cat: "loop", label: "চালিয়েযাও (পরের বারে)" },
    func: { cat: "func", label: "কাজ {fname} ( {params} )", fields: { fname: ["fname", "আমার_কাজ"], globals: ["flag", true] }, body: true },
    call: { cat: "func", label: "ডাকো {fname} ( {args} )", fields: { fname: ["fref", ""] } },
    return: { cat: "func", label: "ফেরত {value}", slots: { value: "any" } },
    comment: { cat: "note", label: "মন্তব্য {text}", fields: { text: ["text", ""] } },
    turtle_move: { cat: "turtle", label: "{dir} {amount}", fields: { dir: ["op", "এগোও", opts("এগোও=সামনে এগোও|পিছাও=পিছনে যাও")] }, slots: { amount: "num" } },
    turtle_turn: { cat: "turtle", label: "{dir} ঘোরো {angle} ডিগ্রি", fields: { dir: ["op", "ডানে", opts("ডানে=ডানে|বামে=বামে")] }, slots: { angle: "num" } },
    turtle_pen: { cat: "turtle", label: "কলম {pen}", fields: { pen: ["op", "কলম_তোলো", opts("কলম_তোলো=তোলো|কলম_নামাও=নামাও")] } },
    turtle_color: { cat: "turtle", label: "রং {color}", fields: { color: ["op", "red", COLORS] } },
    turtle_width: { cat: "turtle", label: "কলম মোটা {size}", slots: { size: "num" } },
    turtle_circle: { cat: "turtle", label: "বৃত্ত আঁকো, ব্যাসার্ধ {radius}", slots: { radius: "num" } },
    turtle_goto: { cat: "turtle", label: "যাও x {x} y {y}", slots: { x: "num", y: "num" } },
    turtle_write: { cat: "turtle", label: "লেখো {text}", slots: { text: "any" } },
    turtle_hide: { cat: "turtle", label: "কচ্ছপ লুকাও" },
    code: { cat: "note", label: "কোড" },

    var: { value: true, cat: "var", label: "{name}", fields: { name: ["var", "ক"] } },
    bool: { value: true, cat: "cond", label: "{value}", fields: { value: ["op", "সত্য", opts("সত্য=সত্য|মিথ্যা=মিথ্যা")] }, shape: "bool" },
    str: { value: true, cat: "text", label: "“ {text} ”", fields: { text: ["text", ""] } },
    math: { value: true, cat: "math", label: "{a} {op} {b}", fields: { op: ["op", "+", MATH] }, slots: { a: "num", b: "num" } },
    neg: { value: true, cat: "math", label: "− {a}", slots: { a: "num" } },
    compare: { value: true, cat: "cond", label: "{a} {op} {b}", fields: { op: ["op", "==", COMPARE] }, slots: { a: "any", b: "any" }, shape: "bool" },
    logic: { value: true, cat: "cond", label: "{a} {op} {b}", fields: { op: ["op", "and", opts("and=এবং|or=অথবা")] }, slots: { a: "bool", b: "bool" }, shape: "bool" },
    not: { value: true, cat: "cond", label: "না {a}", slots: { a: "bool" }, shape: "bool" },
    random: { value: true, cat: "math", label: "এলোমেলো {from} থেকে {to}", slots: { from: "num", to: "num" } },
    round: { value: true, cat: "math", label: "গোল {value} দশমিকের পরে {places} ঘর", slots: { value: "num", places: "num" }, optional: "places" },
    join: { value: true, cat: "text", label: "জোড়া {a} {b}", slots: { a: "any", b: "any" } },
    len: { value: true, cat: "list", label: "দৈর্ঘ্য {value}", slots: { value: "any" } },
    convert: { value: true, cat: "math", label: "{fn} {value}", fields: { fn: ["op", "পূর্ণসংখ্যা", CONVERT] }, slots: { value: "any" } },
    list: { value: true, cat: "list", label: "[ {items} ]" },
    item: { value: true, cat: "list", label: "{name} এর ঘর {index}", fields: { name: ["var", "ফল"] }, slots: { index: "num" } },
    fcall: { value: true, cat: "func", label: "{fname} ( {args} ) এর ফল", fields: { fname: ["fref", ""] } },
  };
  const usesItems = (type) => /\{(items|args)\}/.test(SPECS[type].label);
  const NAME_TYPES = new Set(["input", "set", "list_new", "for_range", "for_each"]);  // যেগুলো চলকে মান রাখে
  const LIST_USES = new Set(["list_add", "list_set", "item"]);

  // ───────────── ব্লকের গড়ন: ভিতরের ঘর আর তালিকা ─────────────
  let uid = 0;
  const newId = () => "b" + (++uid).toString(36) + "_" + Math.random().toString(36).slice(2, 6);

  function make(type, fields, slots, extra) {
    const spec = SPECS[type];
    const b = { id: newId(), type, fields: {}, slots: {} };
    for (const [k, f] of Object.entries(spec.fields || {})) b.fields[k] = f[1];
    for (const k of Object.keys(spec.slots || {})) b.slots[k] = "";
    Object.assign(b.fields, fields);
    Object.assign(b.slots, slots);
    if (usesItems(type)) b.items = [];
    if (spec.body) b.body = [];
    if (type === "func") b.params = [];
    if (type === "if") { b.elifs = []; b.orelse = null; }
    if (type === "code") b.code = "";
    return Object.assign(b, extra && JSON.parse(JSON.stringify(extra)));  // তাকের ব্লকগুলো যেন একই তালিকা ভাগ না করে
  }
  const slotKeys = (b) => Object.keys(b.slots).concat((b.items || []).map((_, i) => "items." + i), (b.elifs || []).map((_, i) => "elifs." + i));
  function getSlot(b, key) {
    const [k, i] = key.split(".");
    if (k === "items") return b.items[i] === undefined ? "" : b.items[i];
    if (k === "elifs") return b.elifs[i].cond;
    return b.slots[k];
  }
  function setSlot(b, key, value) {
    const [k, i] = key.split(".");
    if (k === "items") { while (b.items.length < +i) b.items.push(""); b.items[i] = value; }
    else if (k === "elifs") b.elifs[i].cond = value;
    else b.slots[k] = value;
  }
  function listKeys(b) {
    const keys = b.body ? ["body"] : [];
    (b.elifs || []).forEach((_, i) => keys.push("elifs." + i));
    if (b.orelse) keys.push("orelse");
    return keys;
  }
  const getList = (b, key) => (key.startsWith("elifs.") ? b.elifs[key.slice(6)].body : b[key]);
  /** সব ব্লক (ভিতরের মান-ব্লকসহ) লেখার ক্রমে ঘোরা। */
  function walk(list, fn, parents) {
    parents = parents || [];
    for (const b of list) walkOne(b, fn, parents);
  }
  function walkOne(b, fn, parents) {
    fn(b, parents);
    const inner = parents.concat(b);
    for (const k of slotKeys(b)) { const v = getSlot(b, k); if (isObj(v)) walkOne(v, fn, inner); }
    for (const k of listKeys(b)) walk(getList(b, k), fn, inner);
  }

  // ───────────── অবস্থা যাচাই (ফাইল থেকে আসা JSON এ যা খুশি থাকতে পারে) ─────────────
  const emptyState = () => ({ version: VERSION, blocks: [], vars: [], imports: [], turtle: false });
  function clean(input) {
    const messages = [], ids = new Set();
    let count = 0, data = input;
    const say = (m) => { if (!messages.includes(m)) messages.push(m); };
    if (typeof data === "string") { try { data = JSON.parse(data); } catch (e) { data = null; } }
    if (!isObj(data)) return { state: emptyState(), messages: ["ব্লকের ফাইলটি পড়া যায়নি।"], bad: true };
    if (data.version > VERSION) say("ফাইলটি জোছনার নতুন সংস্করণে বানানো, সব ব্লক নাও মিলতে পারে।");
    const str = (v, d, max) => {
      if (typeof v === "number") return String(v);
      if (typeof v !== "string") return d;
      if (v.length > (max || MAX_TEXT)) say("খুব লম্বা একটা লেখা ছেঁটে ফেলা হলো।");
      return v.slice(0, max || MAX_TEXT);
    };
    const list = (v, depth) => (Array.isArray(v) ? v : []).map((b) => block(b, depth, false)).filter(Boolean);
    const slot = (v, depth) => (isObj(v) ? block(v, depth + 1, true) || "" : str(v, ""));
    function block(b, depth, value) {
      if (!isObj(b)) return null;
      if (++count > MAX_BLOCKS || depth > MAX_DEPTH) { say("ব্লক অনেক বেশি, কিছু বাদ পড়েছে।"); return null; }
      const type = typeof b.type === "string" ? b.type : "";
      const spec = has(SPECS, type) ? SPECS[type] : null;
      if (!spec || !!spec.value !== value) {
        if (!value && typeof b.code === "string") return block({ type: "code", code: b.code }, depth, false);
        say(`অচেনা ব্লক বাদ দেওয়া হলো: ${str(b.type, "?").slice(0, 40)}`);
        return null;
      }
      const out = make(type);
      if (typeof b.id === "string" && /^\w{1,40}$/.test(b.id) && !ids.has(b.id)) out.id = b.id;
      ids.add(out.id);
      const fields = isObj(b.fields) ? b.fields : {}, slots = isObj(b.slots) ? b.slots : {};
      for (const [k, [kind, def, choices]] of Object.entries(spec.fields || {})) {
        if (kind === "flag") out.fields[k] = fields[k] === undefined ? def : !!fields[k];
        else if (kind === "op") out.fields[k] = choices.some((c) => c[0] === fields[k]) ? fields[k] : def;
        else out.fields[k] = str(fields[k], def);
      }
      for (const k of Object.keys(spec.slots || {})) out.slots[k] = slot(slots[k], depth);
      if (out.items) out.items = (Array.isArray(b.items) ? b.items.slice(0, MAX_ITEMS) : []).map((v) => slot(v, depth));
      if (out.params) out.params = (Array.isArray(b.params) ? b.params.slice(0, MAX_PARAMS) : []).map((v) => str(v, ""));
      if (out.body) out.body = list(b.body, depth + 1);
      if (type === "if") {
        out.elifs = (Array.isArray(b.elifs) ? b.elifs.slice(0, MAX_ITEMS) : []).filter(isObj)
          .map((e) => ({ cond: slot(e.cond, depth), body: list(e.body, depth + 1) }));
        out.orelse = Array.isArray(b.orelse) ? list(b.orelse, depth + 1) : null;
      }
      if (type === "code") out.code = str(b.code, "", MAX_CODE);
      if (typeof b.note === "string") out.note = str(b.note, "");
      if (b.gap) out.gap = true;  // মূল কোডে আগে একটা ফাঁকা লাইন ছিল
      return out;
    }
    const state = emptyState();
    state.blocks = list(data.blocks, 0);
    state.vars = (Array.isArray(data.vars) ? data.vars : []).filter((v) => typeof v === "string" && v.trim()).slice(0, MAX_ITEMS * 4);
    state.imports = Array.isArray(data.imports) && data.imports.includes("এলোমেলো") ? ["এলোমেলো"] : [];
    state.turtle = !!data.turtle;
    return { state, messages };
  }

  // ───────────── নাম: ব্যবহারকারীর লেখা নাম → কোডে চলে এমন নাম ─────────────
  function collectNames(state) {
    const vars = new Map(), funcs = new Map(), taken = new Set();
    const add = (map, raw, fallback, suffix) => {
      const key = nameKey(raw);
      if (map.has(key)) return;
      const base = cleanName(raw, fallback);
      let name = base, n = 1;
      if (suffix && taken.has(name)) name = base + suffix;
      while (taken.has(name)) name = base + "_" + toBn(++n);  // আলাদা দুটো নাম যেন এক না হয়ে যায়
      taken.add(name);
      map.set(key, name);
    };
    const defined = [];
    walk(state.blocks, (b) => {
      if (b.fields.name !== undefined) add(vars, b.fields.name, "চলক");
      (b.params || []).forEach((p) => add(vars, p, "ক"));
      if (b.type === "func") defined.push(b);
    });
    state.vars.forEach((v) => add(vars, v, "চলক"));
    defined.forEach((b) => add(funcs, b.fields.fname, "আমার_কাজ", "_কাজ"));
    return { vars, funcs, taken, v: (raw) => vars.get(nameKey(raw)) || cleanName(raw, "চলক") };
  }

  /** কোডের ভিতরের সব শব্দ ("কোড" ব্লকে ব্যবহৃত নাম চেনার জন্য)। */
  const identifiers = (code) => new Set((norm(code).match(/[\p{L}_][\p{L}\p{Mn}\p{Mc}\p{Nd}_]*/gu) || []));

  /** কোন চলক আগে রাখা হয়নি, আর কোন কাজে "বৈশ্বিক" লাগবে। */
  function scopes(state, names) {
    const top = { func: null, params: new Set(), assigns: new Set(), uses: new Set() };
    const byFunc = new Map(), defined = new Set(), refs = [], raw = new Set();
    walk(state.blocks, (b, parents) => {
      const fn = [...parents].reverse().find((p) => p.type === "func");
      if (b.type === "func") byFunc.set(b, { func: b, params: new Set(b.params.map(names.v)), assigns: new Set(), uses: new Set() });
      const scope = fn ? byFunc.get(fn) : top;
      if (b.type === "code") identifiers(b.code).forEach((w) => raw.add(w));
      if (b.fields.name === undefined) return;
      const name = names.v(b.fields.name);
      scope.uses.add(name);
      if (NAME_TYPES.has(b.type) || b.type === "change") scope.assigns.add(name);
      if (NAME_TYPES.has(b.type)) defined.add(name);
      else {
        const line = SPECS[b.type].value ? [...parents].reverse().find((p) => !SPECS[p.type].value) : b;  // যে লাইনে ব্যবহার
        refs.push({ name, id: line ? line.id : b.id, scope, list: LIST_USES.has(b.type) });
      }
    });
    const init = new Map();  // নাম → {value, id}
    for (const r of refs) {
      if (defined.has(r.name) || raw.has(r.name) || r.scope.params.has(r.name)) continue;
      const old = init.get(r.name);
      if (!old) init.set(r.name, { value: r.list ? "[]" : "০", id: r.id });
      else if (r.list) old.value = "[]";
    }
    const all = [top, ...byFunc.values()];
    const globals = new Map();
    for (const s of byFunc.values()) {
      if (!s.func.fields.globals) continue;
      const shared = [...s.assigns].filter((n) => !s.params.has(n) && (init.has(n) || all.some((o) => o !== s && o.uses.has(n) && !o.params.has(n))));
      if (shared.length) globals.set(s.func, shared);
    }
    return { init, globals };
  }

  // ───────────── ব্লক → জোছনা কোড ─────────────
  const ATOM = 9, NEG = 7;
  const MATH_PREC = { "+": 5, "-": 5, "*": 6, "/": 6, "%": 6, "//": 6, "**": 8 };
  const EMPTY = { any: ['""', "ফাঁকা ঘরে কিছু লিখুন বা একটা ব্লক বসান।"], num: ["০", "এখানে সংখ্যা লিখুন বা হিসাবের ব্লক বসান।"], bool: ["মিথ্যা", "এখানে একটা শর্তের ব্লক বসান।"] };

  function generate(input, options) {
    const state = clean(input || {}).state;
    const digits = options && options.digits === "en" ? toAscii : toBn;
    const names = collectNames(state);
    const { init, globals } = scopes(state, names);
    const lines = [], map = [], problems = {};
    const funcs = new Map();  // কোডের নাম → কটা ইনপুট
    const made = new Set();   // যে কাজগুলো কোডে এর মধ্যে লেখা হয়ে গেছে
    let stmtId = "", inFunc = false, usesRandom = false, usesTurtle = false;

    const emit = (depth, text, id) => { lines.push("    ".repeat(depth) + text); map.push(id || ""); };
    const blank = () => { if (lines.length && lines[lines.length - 1] !== "") emit(0, ""); };
    const mark = (id, message) => {
      if (!problems[id]) problems[id] = message;
      if (stmtId && !problems[stmtId]) problems[stmtId] = message;  // ভিতরের ব্লকের ভুল বাইরের লাইনেও দেখা যাক
    };
    const name = (b, key) => {
      const original = b.fields[key], code = names.v(original);
      if (!original.trim()) mark(b.id, "চলকের একটা নাম দিন।");
      else if (code !== nameKey(original).replace(/\s+/g, "_")) mark(b.id, `‘${original}’ নামটা কোডে চলে না, তাই ‘${code}’ লেখা হলো।`);
      if (init.has(code)) mark(b.id, `‘${code}’ এ আগে কিছু রাখা হয়নি, তাই শুরুতে ${init.get(code).value === "[]" ? "ফাঁকা তালিকা" : "০"} ধরা হয়েছে।`);
      return code;
    };

    // একটি ঘরের কোড: {c: লেখা, p: অগ্রাধিকার, s: নিশ্চিতভাবে লেখা (string) কিনা}
    function slot(value, mode, owner) {
      if (isObj(value)) return expr(value);
      const t = value.trim();
      if (mode === "bool") {
        if (t === "সত্য" || t === "মিথ্যা") return { c: t, p: ATOM };
      } else if (isNumber(value)) {
        const negative = t.startsWith("-");
        return { c: digits(t), p: negative ? NEG : ATOM, negative };
      } else if (mode === "any" && value !== "") return { c: quote(value), p: ATOM, s: true };
      mark(owner.id, EMPTY[mode][1]);
      return { c: digits(EMPTY[mode][0]), p: ATOM, s: mode === "any" };
    }
    const at = (b, key) => slot(b.slots[key], SPECS[b.type].slots[key], b);
    // বাইরের অপারেটরের চেয়ে ঢিলা হলে বন্ধনী; ঋণাত্মক সংখ্যা সবসময় বন্ধনীতে (পড়তে সুবিধা)
    const wrap = (x, need) => (x.p < need || x.negative ? "(" + x.c + ")" : x.c);
    const items = (b) => b.items.map((v) => slot(v, "any", b).c).join(", ");

    function call(b) {
      const target = names.funcs.get(nameKey(b.fields.fname));
      if (!funcs.has(target)) { mark(b.id, b.fields.fname ? `‘${b.fields.fname}’ নামে কোনো কাজ বানানো নেই।` : "আগে ‘কাজ’ ব্লক দিয়ে একটা কাজ বানান।"); return null; }
      if (!inFunc && !made.has(target)) mark(b.id, "আগে কাজটা বানান, তারপর ডাকুন: ‘কাজ’ ব্লকটা এর উপরে রাখুন।");
      const args = [];
      for (let i = 0; i < funcs.get(target); i++) args.push(slot(b.items[i] === undefined ? "" : b.items[i], "any", b).c);
      return `${target}(${args.join(", ")})`;
    }

    function expr(b) {
      const f = b.fields;
      switch (b.type) {
        case "var": return { c: name(b, "name"), p: ATOM };
        case "bool": return { c: f.value, p: ATOM };
        case "str": return { c: quote(f.text), p: ATOM, s: true };
        case "math": {
          const p = MATH_PREC[f.op], power = f.op === "**";
          const a = at(b, "a"), c = at(b, "b");
          // ঘাত ডান দিক থেকে জোড়ে, বাকি সব বাম দিক থেকে
          return { c: `${wrap(a, power ? ATOM : p)} ${f.op} ${wrap(c, power ? NEG : p + 1)}`, p };
        }
        case "neg": return { c: "-" + wrap(at(b, "a"), 8), p: NEG };
        case "compare": {
          const op = f.op === "in" ? "মধ্যে" : f.op;
          return { c: `${wrap(at(b, "a"), 5)} ${op} ${wrap(at(b, "b"), 5)}`, p: 4 };  // তুলনা পরপর জুড়লে অর্থ বদলায়
        }
        case "logic": {
          const p = f.op === "and" ? 2 : 1;
          return { c: `${wrap(at(b, "a"), p)} ${f.op === "and" ? "এবং" : "অথবা"} ${wrap(at(b, "b"), p + 1)}`, p };
        }
        case "not": return { c: "না " + wrap(at(b, "a"), 3), p: 3 };
        case "random": usesRandom = true; return { c: `এলোমেলো.সংখ্যা(${at(b, "from").c}, ${at(b, "to").c})`, p: ATOM };
        case "round": {
          const places = b.slots.places === "" ? "" : ", " + at(b, "places").c;
          return { c: `গোল(${at(b, "value").c}${places})`, p: ATOM };
        }
        case "join": {
          const part = (key) => {
            const v = b.slots[key], x = at(b, key);
            return x.s ? (isObj(v) && v.type === "join" ? x.c : wrap(x, ATOM)) : `লেখা(${x.c})`;
          };
          return { c: `${part("a")} + ${part("b")}`, p: 5, s: true };
        }
        case "len": return { c: `দৈর্ঘ্য(${at(b, "value").c})`, p: ATOM };
        case "convert": return { c: `${f.fn}(${at(b, "value").c})`, p: ATOM, s: f.fn === "লেখা" };
        case "list": return { c: `[${items(b)}]`, p: ATOM };
        case "item": return { c: `${name(b, "name")}[${at(b, "index").c}]`, p: ATOM };
        case "fcall": return { c: call(b) || "০", p: ATOM };
        default: return { c: "০", p: ATOM };
      }
    }

    function body(list, depth, ctx) {
      if (!statements(list, depth, ctx)) emit(depth, "পাস", ctx.owner);
    }
    /** তালিকার ব্লকগুলো লেখে; আসল বাক্য (শুধু মন্তব্য নয়) কটা হলো ফেরত দেয়। */
    function statements(list, depth, ctx) {
      let real = 0;
      list.forEach((b, i) => {
        const prev = list[i - 1];
        if (depth === 0 && prev && (prev.type === "func" || (b.type === "func" && prev.type !== "comment"))) blank();
        real += statement(b, depth, ctx);
      });
      return real;
    }
    function statement(b, depth, ctx) {
      const f = b.fields;
      const line = (text) => emit(depth, text, b.id);
      const value = (key) => at(b, key).c;
      const block = (list, extra) => body(list, depth + 1, Object.assign({}, ctx, { owner: b.id }, extra));
      const turtle = (method) => { usesTurtle = true; line(`${turtleName}.${method}`); };
      if (b.gap) blank();
      const start = lines.length;
      stmtId = b.id;
      inFunc = !!ctx.func;
      let real = 1;
      switch (b.type) {
        case "print": line(`দেখাও(${items(b)})`); break;
        case "input": {
          const ask = `ইনপুট(${b.slots.prompt === "" ? "" : value("prompt")})`;
          const kind = { int: "পূর্ণসংখ্যা", float: "দশমিক" }[f.kind];
          line(`${name(b, "name")} = ${kind ? `${kind}(${ask})` : ask}`);
          break;
        }
        case "set": { const v = value("value"); line(`${name(b, "name")} = ${v}`); break; }
        case "change": { const v = value("value"); line(`${name(b, "name")} ${f.op} ${v}`); break; }
        case "list_new": { const v = items(b); line(`${name(b, "name")} = [${v}]`); break; }
        case "list_add": { const v = value("value"); line(`${name(b, "name")}.যোগকরো(${v})`); break; }
        case "list_set": { const i = value("index"), v = value("value"); line(`${name(b, "name")}[${i}] = ${v}`); break; }
        case "if":
          line(`যদি ${value("cond")}:`);
          block(b.body);
          b.elifs.forEach((e, i) => { stmtId = b.id; line(`নাহলে যদি ${slot(getSlot(b, "elifs." + i), "bool", b).c}:`); block(e.body); });
          if (b.orelse) { line("নাহলে:"); block(b.orelse); }
          break;
        case "repeat": line(`প্রতিটি _ মধ্যে পরিসর(${value("count")}):`); block(b.body, { loop: true }); break;
        case "for_range": {
          const from = b.slots.start === "" ? "" : value("start") + ", ", to = value("end");  // শুরু না দিলে ০ থেকে
          line(`প্রতিটি ${name(b, "name")} মধ্যে পরিসর(${from}${to}):`);
          block(b.body, { loop: true });
          break;
        }
        case "for_each": {
          let seq = "[]";
          if (b.slots.seq === "") mark(b.id, "কোন তালিকার জিনিস নেবেন, সেটা বসান।");
          else seq = value("seq");
          line(`প্রতিটি ${name(b, "name")} মধ্যে ${seq}:`);
          block(b.body, { loop: true });
          break;
        }
        case "while": line(`যতক্ষণ ${value("cond")}:`); block(b.body, { loop: true }); break;
        case "break": case "continue":
          if (ctx.loop) line(b.type === "break" ? "থামো" : "চালিয়েযাও");
          else { mark(b.id, "এই ব্লকটা শুধু ‘বারবার’ ব্লকের ভিতরে চলে।"); line("পাস"); }
          break;
        case "func": {
          const fname = names.funcs.get(nameKey(f.fname));
          if (!f.fname.trim()) mark(b.id, "কাজটার একটা নাম দিন।");
          else if (fname !== nameKey(f.fname).replace(/\s+/g, "_")) mark(b.id, `‘${f.fname}’ নামটা কোডে চলে না, তাই ‘${fname}’ লেখা হলো।`);
          const params = [];
          b.params.forEach((p) => {
            let n = names.v(p);
            while (params.includes(n)) { n += "_২"; mark(b.id, "একই নামে দুটো ইনপুট দেওয়া যায় না।"); }
            params.push(n);
          });
          if (made.has(fname)) mark(b.id, "একই নামে দুটো কাজ আছে, নিচেরটাই চলবে।");
          made.add(fname);
          line(`কাজ ${fname}(${params.join(", ")}):`);
          if (globals.has(b)) emit(depth + 1, "বৈশ্বিক " + globals.get(b).join(", "), b.id);
          block(b.body, { func: true, loop: false });
          break;
        }
        case "call": line(call(b) || "পাস"); break;
        case "return":
          if (!ctx.func) { mark(b.id, "‘ফেরত’ শুধু কাজের ভিতরে চলে।"); line("পাস"); }
          else line(b.slots.value === "" ? "ফেরত" : "ফেরত " + value("value"));
          break;
        case "comment": line(("# " + f.text.replace(/\s*[\r\n]+\s*/g, " ")).trimEnd()); real = 0; break;
        case "turtle_move": turtle(`${f.dir}(${value("amount")})`); break;
        case "turtle_turn": turtle(`${f.dir}(${value("angle")})`); break;
        case "turtle_pen": turtle(`${f.pen}()`); break;
        case "turtle_color": turtle(`রং("${f.color}")`); break;
        case "turtle_width": turtle(`মোটা(${value("size")})`); break;
        case "turtle_circle": turtle(`বৃত্ত(${value("radius")})`); break;
        case "turtle_goto": turtle(`যাও(${value("x")}, ${value("y")})`); break;
        case "turtle_write": turtle(`লেখো(${value("text")})`); break;
        case "turtle_hide": turtle("লুকাও()"); break;
        case "code":
          real = b.code.split("\n").some((l) => l.trim() && !l.trim().startsWith("#")) ? 1 : 0;
          reindent(b.code, "    ".repeat(depth)).forEach((text) => { lines.push(text); map.push(b.id); });
          break;
      }
      if (b.note !== undefined && b.type !== "comment" && b.type !== "code" && lines[start] !== undefined) {
        lines[start] += "  # " + b.note.replace(/[\r\n]+/g, " ");
      }
      return real;
    }

    walk(state.blocks, (b) => { if (b.type === "func") funcs.set(names.funcs.get(nameKey(b.fields.fname)), b.params.length); });
    let turtleName = "কাছিম";
    if (!state.turtle) for (let n = 2; names.taken.has(turtleName); n++) turtleName = "কাছিম_" + toBn(n);

    // শুরুর মন্তব্য (ফাইলের পরিচয়, `কঠোর_ধরন`) সবার আগে, তারপর আমদানি
    let lead = 0;
    while (lead < state.blocks.length && state.blocks[lead].type === "comment") statement(state.blocks[lead++], 0, {});
    const head = lines.length;
    statements(state.blocks.slice(lead), 0, { loop: false, func: false, owner: "" });
    const main = { lines: lines.splice(head), map: map.splice(head) };

    const imported = (module) => state.blocks.some((b) => b.type === "code" && new RegExp(`^(আমদানি|import)\\s+${module}\\s*(#.*)?$`, "m").test(norm(b.code)));
    const turtle = usesTurtle || state.turtle;
    const random = usesRandom || state.imports.includes("এলোমেলো");
    if (random && !imported("এলোমেলো")) emit(0, "আমদানি এলোমেলো");
    if (turtle) { emit(0, "আমদানি কচ্ছপ"); emit(0, `${turtleName} = কচ্ছপ.কচ্ছপ()`); }
    if (lines.length > head) blank();
    for (const [n, { value, id }] of init) emit(0, `${n} = ${value}`, id);
    main.lines.forEach((text, i) => {
      if (text === "" && lines[lines.length - 1] === "") return;  // দুটো ফাঁকা লাইন পাশাপাশি নয়
      lines.push(text);
      map.push(main.map[i]);
    });
    if (turtle) { blank(); emit(0, "কচ্ছপ.শেষ()"); }
    while (lines.length && lines[lines.length - 1] === "") { lines.pop(); map.pop(); }
    return { code: lines.length ? lines.join("\n") + "\n" : "", lines: map, problems };
  }
  const toCode = (state, options) => generate(state, options).code;

  // ───────────── জোছনা কোড পড়া ─────────────
  function stringEnd(src, i) {
    const q = src[i], delim = src.startsWith(q + q + q, i) ? q + q + q : q;
    let j = i + delim.length;
    while (j < src.length) {
      if (src[j] === "\\") { j += 2; continue; }
      if (src.startsWith(delim, j)) return j + delim.length;
      if (src[j] === "\n" && delim.length === 1) return j;
      j++;
    }
    return src.length;
  }
  /** যৌক্তিক লাইনে ভাগ: লেখা (string), খোলা বন্ধনী আর `\` দিয়ে কয়েক লাইনে ছড়ানো বাক্য একটাই লাইন। */
  function logicalLines(src) {
    const out = [];
    let i = 0;
    while (i < src.length) {
      const start = i, inString = new Set();
      let depth = 0, hash = -1, innerComment = false, row = 0;
      while (i < src.length) {
        const c = src[i];
        if (c === "#") {
          const end = src.indexOf("\n", i);
          hash = i;
          i = end < 0 ? src.length : end;
          continue;
        }
        if (c === '"' || c === "'") {
          const end = stringEnd(src, i);
          for (; i < end; i++) if (src[i] === "\n") inString.add(++row);
          continue;
        }
        if (c === "\\" && src[i + 1] === "\n") { i += 2; row++; continue; }
        if (c === "\n") {
          if (!depth) break;
          if (hash >= 0) innerComment = true;
          hash = -1;
          row++;
        } else if ("([{".includes(c)) depth++;
        else if (")]}".includes(c)) depth = Math.max(0, depth - 1);
        i++;
      }
      const text = src.slice(start, i);
      i++;
      const lead = /^[ \t]*/.exec(text)[0];
      let indent = 0;
      for (const c of lead) indent = c === "\t" ? indent - (indent % 8) + 8 : indent + 1;
      const code = (hash >= 0 && !innerComment ? text.slice(0, hash - start) : text).trim();
      const comment = hash >= 0 && !innerComment ? src.slice(hash + 1, start + text.length).trim() : null;
      out.push({ text, indent, code, comment, innerComment, inString });
    }
    return out;
  }
  /** "কোড" ব্লকের লাইনগুলো গভীরতা অনুযায়ী সরানো; বহু-লাইনের লেখার ভিতরে হাত দেওয়া হয় না। */
  function reindent(code, pad) {
    const out = [];
    for (const line of logicalLines(code)) {
      line.text.split("\n").forEach((part, row) => out.push(line.inString.has(row) || !part.trim() ? part : pad + part));
    }
    return out;
  }
  function dedent(lines, base) {
    return lines.map((line) => line.text.split("\n").map((part, row) => {
      if (line.inString.has(row)) return part;
      let width = 0, k = 0;
      for (; k < part.length && (part[k] === " " || part[k] === "\t"); k++) width = part[k] === "\t" ? width - (width % 8) + 8 : width + 1;
      return part.slice(k) ? " ".repeat(Math.max(0, width - base)) + part.slice(k) : "";
    }).join("\n")).join("\n");
  }

  const TOKEN = /(?:\s|\\\n)*(?:([0-9০-৯][\p{L}\p{M}\p{N}_.]*)|([\p{L}_][\p{L}\p{M}\p{Nd}_\u200c\u200d]*)|(\*\*=|\/\/=|>>=|<<=|\*\*|\/\/|==|!=|<=|>=|\+=|-=|\*=|\/=|%=|->|:=|<<|>>|[-+*/%<>=()[\]{},.:;@|&^~!])|(["'])|(.))/suy;
  const ESCAPES = { "\\": "\\", "'": "'", '"': '"', n: "\n", t: "\t", r: "\r" };
  /** লেখার literal এর আসল মান; অচেনা escape থাকলে null (তখন লাইনটা যেমন আছে তেমনই থাকে)। */
  function decodeString(text) {
    const q = text[0];
    if (text.startsWith(q + q + q) || text.length < 2 || !text.endsWith(q)) return null;
    let bad = false;
    const value = text.slice(1, -1).replace(/\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|[\s\S])/g, (m, e) => {
      if (e.length > 1) return String.fromCharCode(parseInt(e.slice(1), 16));
      if (!has(ESCAPES, e)) bad = true;
      return ESCAPES[e];
    });
    return bad ? null : value;
  }
  /** একটা লাইনের টুকরো। যা ব্লকে ধরা যাবে না তা "other" হয়, ভুল ছোড়া হয় না। */
  function tokenize(code) {
    const out = [];
    TOKEN.lastIndex = 0;
    let m;
    while (TOKEN.lastIndex < code.length && (m = TOKEN.exec(code))) {
      if (m[1]) out.push({ t: "num", v: toAscii(m[1]) });
      else if (m[2]) {
        const raw = norm(m[2]), prev = out[out.length - 1];
        if (prev && prev.v === "." && prev.t === "op") out.push({ t: "name", v: raw });
        else if (has(KEYWORDS, raw)) out.push({ t: "kw", v: KEYWORDS[raw], raw });
        else out.push({ t: "name", v: raw });
        if (code[TOKEN.lastIndex] === '"' || code[TOKEN.lastIndex] === "'") out.push({ t: "other" });  // f"…", r"…"
      } else if (m[3]) out.push({ t: "op", v: m[3] });
      else if (m[4]) {
        const at = TOKEN.lastIndex - 1, end = stringEnd(code, at), v = decodeString(code.slice(at, end));
        out.push(v === null ? { t: "other" } : { t: "str", v });
        TOKEN.lastIndex = end;
      } else if (m[5].trim()) out.push({ t: "other" });
    }
    // "না হলে", "নাহলে যদি" — একাধিক শব্দের কিওয়ার্ড
    for (let i = 0; i < out.length; i++) {
      if (out[i].raw === norm("না") && out[i + 1] && out[i + 1].v === "হলে") out.splice(i, 2, { t: "kw", v: "else", raw: "না হলে" });
      if (out[i].t === "kw" && out[i].v === "else" && out[i + 1] && out[i + 1].v === "if") out.splice(i, 2, { t: "kw", v: "elif" });
    }
    return out;
  }

  const UNSUPPORTED = { unsupported: true };
  const fail = () => { throw UNSUPPORTED; };
  class Parser {
    constructor(tokens) { this.t = tokens; this.i = 0; this.depth = 0; }
    peek(v) { const x = this.t[this.i]; return x && (x.t === "op" || x.t === "kw") && x.v === v; }
    eat(v) { if (!this.peek(v)) return false; this.i++; return true; }
    need(v) { if (!this.eat(v)) fail(); }
    end() { return this.i >= this.t.length; }
    name() { const x = this.t[this.i++]; if (!x || x.t !== "name") fail(); return x.v; }
    deeper(next) {
      if (++this.depth > MAX_NEST) fail();
      const result = next.call(this);
      this.depth--;
      return result;
    }
    chain(next, ops, kind) {
      let a = next.call(this);
      for (let n = 0; ; n++) {
        const op = ops.find((o) => this.peek(o));
        if (!op) return a;
        if (n > MAX_NEST) fail();
        this.i++;
        a = { k: kind, op, a, b: next.call(this) };
      }
    }
    expr() { return this.deeper(() => this.chain(this.and, ["or"], "logic")); }
    and() { return this.chain(this.not, ["and"], "logic"); }
    not() { return this.eat("not") ? { k: "not", a: this.deeper(this.not) } : this.compare(); }
    compare() {
      const ops = ["==", "!=", "<", ">", "<=", ">=", "in"];
      const a = this.arith(), op = ops.find((o) => this.peek(o));
      if (!op) return a;
      this.i++;
      const b = this.arith();
      if (ops.some((o) => this.peek(o))) fail();  // a < b < c
      return { k: "compare", op, a, b };
    }
    arith() { return this.chain(this.term, ["+", "-"], "math"); }
    term() { return this.chain(this.factor, ["*", "/", "%", "//"], "math"); }
    factor() {
      if (this.eat("-")) return { k: "neg", a: this.deeper(this.factor) };
      const a = this.primary();
      return this.eat("**") ? { k: "math", op: "**", a, b: this.deeper(this.factor) } : a;
    }
    sequence(close) {
      const items = [];
      while (!this.eat(close)) {
        items.push(this.expr());
        if (!this.eat(",")) { this.need(close); break; }
      }
      if (items.length > MAX_ITEMS) fail();
      return items;
    }
    atom() {
      const x = this.t[this.i++];
      if (!x) fail();
      if (x.t === "num") return /^(0|[1-9][0-9]*)(\.[0-9]+)?$/.test(x.v) ? { k: "num", v: x.v } : fail();
      if (x.t === "str") return { k: "str", v: x.v };
      if (x.t === "name") return { k: "name", v: x.v };
      if (x.t === "kw" && (x.v === "True" || x.v === "False")) return { k: "bool", v: x.v === "True" ? "সত্য" : "মিথ্যা" };
      if (x.t === "op" && x.v === "(") { const e = this.expr(); this.need(")"); return e; }
      if (x.t === "op" && x.v === "[") return { k: "list", items: this.sequence("]") };
      return fail();
    }
    primary() {
      let a = this.atom();
      for (;;) {
        if (this.eat("(")) a = { k: "call", fn: a, args: this.sequence(")") };
        else if (this.eat("[")) { a = { k: "index", obj: a, index: this.expr() }; this.need("]"); }
        else if (this.eat(".")) a = { k: "attr", obj: a, name: this.name() };
        else return a;
      }
    }
  }

  const isCall = (e, fn, n) => e.k === "call" && e.fn.k === "name" && e.fn.v === fn && e.args.length === n;
  const stringish = (e) => e.k === "str" || isCall(e, "লেখা", 1) || (e.k === "math" && e.op === "+" && stringish(e.a) && stringish(e.b));

  /** পার্স করা প্রকাশ → ঘরের মান (লেখা বা ব্লক)। */
  function toSlot(e, mode, env) {
    const sub = (x, m) => toSlot(x, m, env);
    switch (e.k) {
      case "num": return mode === "bool" ? fail() : toBn(e.v);
      case "neg":
        if (e.a.k === "num" && mode !== "bool") return "-" + toBn(e.a.v);
        return make("neg", {}, { a: sub(e.a, "num") });
      case "str": return mode === "any" && e.v !== "" && !isNumber(e.v) ? e.v : make("str", { text: e.v });
      case "name": return env.variable(e.v) ? make("var", { name: e.v }) : fail();
      case "bool": return make("bool", { value: e.v });
      case "math": {
        if (e.op === "+" && stringish(e)) {
          const part = (x) => sub(isCall(x, "লেখা", 1) ? x.args[0] : x, "any");
          return make("join", {}, { a: part(e.a), b: part(e.b) });
        }
        return make("math", { op: e.op }, { a: sub(e.a, "num"), b: sub(e.b, "num") });
      }
      case "compare": return make("compare", { op: e.op }, { a: sub(e.a, "any"), b: sub(e.b, "any") });
      case "logic": return make("logic", { op: e.op }, { a: sub(e.a, "bool"), b: sub(e.b, "bool") });
      case "not": return make("not", {}, { a: sub(e.a, "bool") });
      case "list": return make("list", {}, {}, { items: e.items.map((x) => sub(x, "any")) });
      case "index":
        if (e.obj.k !== "name" || !env.variable(e.obj.v)) fail();
        return make("item", { name: e.obj.v }, { index: sub(e.index, "num") });
      case "call": {
        const n = e.args.length, f = e.fn;
        if (f.k === "attr") {
          if (env.random && f.obj.k === "name" && f.obj.v === "এলোমেলো" && f.name === "সংখ্যা" && n === 2) {
            return make("random", {}, { from: sub(e.args[0], "num"), to: sub(e.args[1], "num") });
          }
          return fail();
        }
        if (f.k !== "name") return fail();
        if (f.v === "দৈর্ঘ্য" && n === 1) return make("len", {}, { value: sub(e.args[0], "any") });
        if (f.v === "গোল" && (n === 1 || n === 2)) return make("round", {}, { value: sub(e.args[0], "num"), places: n === 2 ? sub(e.args[1], "num") : "" });
        if (CONVERT.some((c) => c[0] === f.v) && n === 1) return make("convert", { fn: f.v }, { value: sub(e.args[0], "any") });
        if (env.funcs.get(f.v) === n) return make("fcall", { fname: f.v }, {}, { items: e.args.map((x) => sub(x, "any")) });
        return fail();
      }
      default: return fail();
    }
  }

  const TURTLE_CALLS = {
    "এগোও": ["turtle_move", { dir: "এগোও" }, ["amount"]], "পিছাও": ["turtle_move", { dir: "পিছাও" }, ["amount"]],
    "ডানে": ["turtle_turn", { dir: "ডানে" }, ["angle"]], "বামে": ["turtle_turn", { dir: "বামে" }, ["angle"]],
    "কলম_তোলো": ["turtle_pen", { pen: "কলম_তোলো" }, []], "কলম_নামাও": ["turtle_pen", { pen: "কলম_নামাও" }, []],
    "মোটা": ["turtle_width", {}, ["size"]], "বৃত্ত": ["turtle_circle", {}, ["radius"]], "যাও": ["turtle_goto", {}, ["x", "y"]],
    "লেখো": ["turtle_write", {}, ["text"]], "লুকাও": ["turtle_hide", {}, []],
  };

  /** একটা সরল বাক্য → ব্লক (null মানে বাদ দেওয়া যায়); না পারলে fail()। */
  function simple(tokens, env) {
    const p = new Parser(tokens), first = tokens[0];
    const done = (block) => (p.end() ? block : fail());
    const value = (mode) => toSlot(p.expr(), mode, env);
    if (!first) return fail();
    if (first.t === "kw") {
      p.i++;
      if (first.v === "pass") return done(null);
      if (first.v === "break" || first.v === "continue") return env.loop ? done(make(first.v)) : fail();
      if (first.v === "return" && env.func) return p.end() ? make("return") : done(make("return", {}, { value: value("any") }));
      return fail();
    }
    if (first.t !== "name") return fail();
    const id = p.name();
    if (p.eat("(")) {
      const args = p.sequence(")");
      const items = () => args.map((a) => toSlot(a, "any", env));
      if (id === "দেখাও") return done(make("print", {}, {}, { items: items() }));
      if (env.funcs.get(id) === args.length) return done(make("call", { fname: id }, {}, { items: items() }));
      return fail();
    }
    if (env.turtle && id === "কাছিম") {
      p.need(".");
      const method = p.name();
      p.need("(");
      const args = p.sequence(")");
      if (method === "রং" && args.length === 1 && args[0].k === "str" && COLORS.some((c) => c[0] === args[0].v)) {
        return done(make("turtle_color", { color: args[0].v }));
      }
      if (!has(TURTLE_CALLS, method) || TURTLE_CALLS[method][2].length !== args.length) return fail();
      const [type, fields, keys] = TURTLE_CALLS[method];
      return done(make(type, fields, Object.fromEntries(keys.map((k, i) => [k, toSlot(args[i], SPECS[type].slots[k], env)]))));
    }
    if (!env.variable(id)) return fail();
    if (p.eat("=")) {
      const e = p.expr();
      const kind = isCall(e, "পূর্ণসংখ্যা", 1) ? "int" : isCall(e, "দশমিক", 1) ? "float" : "text";
      const ask = kind === "text" ? e : e.args[0];
      if (isCall(ask, "ইনপুট", 0) || isCall(ask, "ইনপুট", 1)) {
        const prompt = ask.args.length ? toSlot(ask.args[0], "any", env) : "";
        return done(make("input", { name: id, kind }, { prompt }));
      }
      if (e.k === "list") return done(make("list_new", { name: id }, {}, { items: e.items.map((x) => toSlot(x, "any", env)) }));
      return done(make("set", { name: id }, { value: toSlot(e, "any", env) }));
    }
    const change = CHANGE.find((c) => p.peek(c[0]));
    if (change) { p.i++; return done(make("change", { name: id, op: change[0] }, { value: value("num") })); }
    if (p.eat(".")) {
      const method = p.name();
      if ((ALIASES[method] || method) !== "append") fail();
      p.need("(");
      const v = value("any");
      p.need(")");
      return done(make("list_add", { name: id }, { value: v }));
    }
    if (p.eat("[")) {
      const index = value("num");
      p.need("]");
      p.need("=");
      return done(make("list_set", { name: id }, { index, value: value("any") }));
    }
    return fail();
  }

  const CONTINUATION = new Set(["elif", "else", "except", "finally"]);
  const firstWord = (node) => (node.tokens[0] && node.tokens[0].t === "kw" ? node.tokens[0].v : "");

  /** ইন্ডেন্ট দেখে লাইনগুলোর গাছ। গভীরতা না মিললে fail()। */
  function tree(lines, from, to, depth) {
    const nodes = [];
    let level = null;
    for (let i = from; i < to; i++) {
      const line = lines[i];
      if (line.blank) continue;
      if (level === null) level = line.depth;
      if (line.depth !== level || depth > MAX_NEST) fail();
      let j = i + 1, last = i + 1;
      while (j < to && (lines[j].blank || lines[j].depth > level)) { if (!lines[j].blank) last = j + 1; j++; }
      nodes.push({ line, tokens: line.tokens, start: i, end: last, kids: tree(lines, i + 1, last, depth + 1) });
      i = last - 1;
    }
    return nodes;
  }

  function convert(nodes, lines, env) {
    const out = [];
    const add = (block, node) => {
      if (out.length && node.start && lines[node.start - 1].blank) block.gap = true;
      out.push(block);
    };
    for (let i = 0; i < nodes.length; i++) {
      const node = nodes[i], line = node.line;
      if (!line.code) {
        if (line.comment !== null) add(make("comment", { text: line.comment }), node);
        continue;
      }
      // যদি…নাহলে বা চেষ্টা…ধরো একসাথে একটাই জিনিস; মাঝের মন্তব্য আগের অংশের ভিতরে যায়
      const chain = [node], between = [[]];
      let j = i;
      while (chain[chain.length - 1].line.code.startsWith("@") && j + 1 < nodes.length) { chain.push(nodes[++j]); between.push([]); }
      for (;;) {
        let k = j + 1;
        while (k < nodes.length && !nodes[k].line.code) k++;
        if (k >= nodes.length || !CONTINUATION.has(firstWord(nodes[k]))) break;
        between[between.length - 1] = nodes.slice(j + 1, k);
        chain.push(nodes[k]);
        between.push([]);
        j = k;
      }
      try {
        const block = chain.length === 1 && !node.line.code.endsWith(":") ? plain(node, env) : compound(chain, between, lines, env);
        if (block) add(block, node);
        else if (line.comment !== null) add(make("comment", { text: line.comment }), node);
      } catch (e) {
        if (e !== UNSUPPORTED) throw e;
        const end = nodes[j].end;
        add(make("code", {}, {}, { code: dedent(lines.slice(node.start, end), line.indent) }), node);
      }
      i = j;
    }
    return out;
  }
  function plain(node, env) {
    if (node.kids.length || node.line.innerComment) fail();
    const tokens = node.tokens.slice();
    if (tokens.length > 1 && tokens[tokens.length - 1].v === undefined && node.line.code.endsWith("।")) tokens.pop();
    const block = simple(tokens, env);
    if (block && node.line.comment !== null) block.note = node.line.comment;
    return block;
  }
  function compound(chain, between, lines, env) {
    const inside = (k, extra) => {
      const node = chain[k];
      if (!node.kids.length || node.line.innerComment) fail();
      const body = convert(node.kids.concat(between[k]), lines, Object.assign({}, env, extra));
      if (node.line.comment !== null && k > 0) body.unshift(make("comment", { text: node.line.comment }));
      return body;
    };
    const head = (k) => {
      const t = chain[k].tokens, last = t[t.length - 1];
      if (!last || last.v !== ":") fail();
      const p = new Parser(t.slice(0, -1));
      p.i = 1;
      return p;
    };
    const ended = (p, block) => (p.end() ? block : fail());
    const word = firstWord(chain[0]);
    let block;
    if (word === "if") {
      let p = head(0);
      block = make("if", {}, { cond: toSlot(p.expr(), "bool", env) });
      ended(p);
      block.body = inside(0);
      for (let k = 1; k < chain.length; k++) {
        p = head(k);
        const w = firstWord(chain[k]);
        if (block.orelse || (w !== "elif" && w !== "else")) fail();
        if (w === "elif") {
          const cond = toSlot(p.expr(), "bool", env);
          ended(p);
          block.elifs.push({ cond, body: inside(k) });
        } else {
          ended(p);
          block.orelse = inside(k);
        }
      }
    } else {
      if (chain.length > 1) fail();
      const p = head(0);
      if (word === "while") {
        block = make("while", {}, { cond: toSlot(p.expr(), "bool", env) });
        ended(p);
        block.body = inside(0, { loop: true });
      } else if (word === "for") {
        const name = p.name();
        p.need("in");
        const seq = p.expr();
        ended(p);
        const range = seq.k === "call" && seq.fn.k === "name" && seq.fn.v === "পরিসর" ? seq.args : null;
        if (range && range.length === 1 && name === "_") block = make("repeat", {}, { count: toSlot(range[0], "num", env) });
        else {
          if (!env.variable(name) && name !== "_") fail();
          if (range && (range.length === 1 || range.length === 2)) {
            const start = range.length === 2 ? toSlot(range[0], "num", env) : "";
            block = make("for_range", { name }, { start, end: toSlot(range[range.length - 1], "num", env) });
          } else if (range) fail();
          else block = make("for_each", { name }, { seq: toSlot(seq, "any", env) });
        }
        block.body = inside(0, { loop: true });
      } else if (word === "def") {
        const name = p.name();
        p.need("(");
        const params = [];
        while (!p.eat(")")) {
          params.push(p.name());
          if (!p.eat(",")) { p.need(")"); break; }
        }
        ended(p);
        if (!env.funcs.has(name) || params.length > MAX_PARAMS || !params.every(env.variable)) fail();
        block = make("func", { fname: name, globals: false }, {}, { params });
        block.body = inside(0, { func: true, loop: false });
      } else fail();
    }
    if (chain[0].line.comment !== null) block.note = chain[0].line.comment;
    return block;
  }

  /** ফাইলে কোন কোন নামে মান রাখা হয় আর কোন কোন কাজ আছে। */
  function survey(lines) {
    const assigned = new Set(), funcs = new Map(), clash = new Set();
    for (const { tokens } of lines) {
      if (!tokens.length) continue;
      const first = tokens[0];
      let depth = 0;
      const eq = tokens.findIndex((x) => {  // বন্ধনীর ভিতরের = (sep="") মান রাখা নয়
        if (x.t !== "op") return false;
        if ("([{".includes(x.v)) depth++;
        else if (")]}".includes(x.v)) depth--;
        return !depth && /^([+\-*/%|&^]|\*\*|\/\/|<<|>>|:)?=$/.test(x.v);
      });
      const add = (list) => list.forEach((x) => { if (x.t === "name") assigned.add(x.v); });
      if (first.t === "kw" && first.v === "def" && tokens[1] && tokens[1].t === "name") {
        const p = new Parser(tokens);
        p.i = 2;
        add(tokens.slice(2));
        let n = 0;
        if (p.eat("(")) while (!p.end() && !p.peek(")")) { if (p.t[p.i++].t === "name") n++; p.eat(","); }
        if (funcs.has(tokens[1].v) && funcs.get(tokens[1].v) !== n) clash.add(tokens[1].v);
        funcs.set(tokens[1].v, n);
      } else if (first.t === "kw" && (first.v === "for" || first.v === "import" || first.v === "from" || first.v === "class" || first.v === "global")) {
        const stop = tokens.findIndex((x) => x.t === "kw" && x.v === "in");
        add(tokens.slice(1, stop < 0 ? tokens.length : stop));
      } else if (eq > 0) add(tokens.slice(0, eq));
      tokens.forEach((x, i) => { if (x.t === "kw" && x.v === "as") add(tokens.slice(i + 1, i + 2)); });
    }
    clash.forEach((n) => funcs.delete(n));
    return { assigned, funcs };
  }

  function fromCode(source) {
    const src = String(source || "").replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
    const state = emptyState();
    const asCode = () => {
      state.blocks = src.trim() ? [make("code", {}, {}, { code: src.replace(/\n+$/, "") })] : [];
      return clean(state).state;
    };
    const lines = logicalLines(src);
    // মন্তব্যের নিজের ইন্ডেন্ট পাইথন দেখে না: সে কোন ব্লকে পড়বে তা আশেপাশের কোড থেকে ঠিক করা
    let stack = [0];
    const next = new Array(lines.length);
    for (let i = lines.length - 1, n = 0; i >= 0; i--) {
      next[i] = n;
      if (lines[i].code) n = lines[i].indent;
    }
    lines.forEach((line, i) => {
      line.blank = !line.code && line.comment === null;
      line.tokens = line.code ? tokenize(line.code) : [];
      if (line.code) {
        while (stack[stack.length - 1] > line.indent) stack.pop();
        if (stack[stack.length - 1] < line.indent) stack.push(line.indent);
        line.depth = line.indent;
      } else {
        const fits = stack.filter((level) => level <= line.indent);
        line.depth = Math.max(next[i], fits.length ? fits[fits.length - 1] : 0);
      }
    });
    const { assigned, funcs } = survey(lines);
    for (const name of [...funcs.keys()]) {
      if (RESERVED.has(name)) funcs.delete(name);
      else if (assigned.has(name)) return asCode();  // একই নাম কাজ আর চলক দুটোই: ব্লকে আলাদা করা যাবে না
    }

    // শুরুর আমদানির লাইনগুলো ব্লক থেকে নিজে থেকেই লেখা হয়। মাঝখানের আমদানি জায়গা না বদলে কোড ব্লকই থাকে।
    const program = lines.filter((l) => l.code);
    const text = (l) => l && !l.indent ? norm(l.code).replace(/\s+/g, " ") : "";
    const [IMPORT_RANDOM, IMPORT_TURTLE, NEW_TURTLE, CLOSE_TURTLE] =
      ["আমদানি এলোমেলো", "আমদানি কচ্ছপ", "কাছিম = কচ্ছপ.কচ্ছপ()", "কচ্ছপ.শেষ()"].map(norm);
    let lead = 0;
    while ([IMPORT_RANDOM, IMPORT_TURTLE, NEW_TURTLE].includes(text(program[lead]))) lead++;
    const header = program.slice(0, lead), has = (t) => header.some((l) => text(l) === t);
    const random = has(IMPORT_RANDOM);
    const turtle = has(IMPORT_TURTLE) && has(NEW_TURTLE) && text(program[program.length - 1]) === CLOSE_TURTLE;
    const env = {
      funcs, turtle, random, loop: false, func: false,
      variable: (name) => assigned.has(name) && !RESERVED.has(name) && !funcs.has(name) && name !== "_" && !(turtle && name === "কাছিম"),
    };
    const implicit = header.filter((l) => turtle || text(l) === IMPORT_RANDOM);
    if (turtle) implicit.push(program[program.length - 1]);
    for (const line of implicit) {
      line.code = "";
      line.tokens = [];
      line.blank = line.comment === null;
    }
    try {
      const nodes = tree(lines, 0, lines.length, 0);
      for (;;) {
        state.blocks = convert(nodes, lines, env);
        // যে কাজ শেষ পর্যন্ত ব্লক হতে পারেনি, তার ডাকগুলোও কোড হিসেবেই রাখতে হবে
        const made = new Set();
        walk(state.blocks, (b) => { if (b.type === "func") made.add(b.fields.fname); });
        const missing = [...funcs.keys()].filter((n) => !made.has(n));
        if (!missing.length) break;
        missing.forEach((n) => funcs.delete(n));
      }
    } catch (e) {
      if (e !== UNSUPPORTED) throw e;
      return asCode();
    }
    state.turtle = turtle;
    if (random) state.imports = ["এলোমেলো"];
    const result = clean(state);
    return result.messages.length ? asCode() : result.state;  // সীমার বাইরে গেলে কিছু হারানোর চেয়ে পুরোটা কোড
  }

  // ───────────── তৈরি উদাহরণ ─────────────
  const EXAMPLES = [
    { title: "নাম জেনে শুভেচ্ছা", sub: "ইনপুট আর দেখাও", code:
      '# নাম জেনে শুভেচ্ছা\nনাম = ইনপুট("আপনার নাম কী? ")\nদেখাও("আসসালামু আলাইকুম, " + লেখা(নাম))\n' },
    { title: "নামতার ঘর", sub: "কাজ আর বারবার", code:
      '# যেকোনো সংখ্যার নামতা\nকাজ নামতা(ন):\n    প্রতিটি ক মধ্যে পরিসর(১, ১১):\n        দেখাও(ন, "×", ক, "=", ন * ক)\n\nনামতা(৭)\n' },
    { title: "জোড় না বিজোড়", sub: "যদি আর নাহলে", code:
      'সংখ্যা = পূর্ণসংখ্যা(ইনপুট("একটা সংখ্যা লিখুন: "))\nযদি সংখ্যা % ২ == ০:\n    দেখাও(সংখ্যা, "জোড় সংখ্যা")\nনাহলে:\n    দেখাও(সংখ্যা, "বিজোড় সংখ্যা")\n' },
    { title: "বাজারের ফর্দ", sub: "তালিকা", code:
      'ফর্দ = ["চাল", "ডাল"]\nফর্দ.যোগকরো("তেল")\nদেখাও("মোট জিনিস:", দৈর্ঘ্য(ফর্দ))\nপ্রতিটি জিনিস মধ্যে ফর্দ:\n    দেখাও("কিনতে হবে:", জিনিস)\n' },
    { title: "রঙিন নকশা", sub: "কচ্ছপ দিয়ে আঁকা", code:
      'আমদানি কচ্ছপ\nকাছিম = কচ্ছপ.কচ্ছপ()\n\nকাছিম.রং("blue")\nপ্রতিটি _ মধ্যে পরিসর(১২):\n    প্রতিটি _ মধ্যে পরিসর(৪):\n        কাছিম.এগোও(১০০)\n        কাছিম.ডানে(৯০)\n    কাছিম.ডানে(৩০)\n\nকচ্ছপ.শেষ()\n' },
  ];

  // ───────────── প্যালেট ─────────────
  function palette(category, vars) {
    const v = vars.find((x) => x !== "ফল") || "ক";
    const m = (type, fields, slots, extra) => () => make(type, fields, slots, extra);
    const fruits = () => make("list", {}, {}, { items: ["আম", "জাম"] });
    const turtle = [["turtle_move", { dir: "এগোও" }, { amount: "১০০" }], ["turtle_move", { dir: "পিছাও" }, { amount: "৫০" }],
      ["turtle_turn", { dir: "ডানে" }, { angle: "৯০" }], ["turtle_turn", { dir: "বামে" }, { angle: "৯০" }],
      ["turtle_pen", { pen: "কলম_তোলো" }], ["turtle_pen", { pen: "কলম_নামাও" }], ["turtle_color"], ["turtle_width", {}, { size: "৩" }],
      ["turtle_circle", {}, { radius: "৫০" }], ["turtle_goto", {}, { x: "০", y: "০" }], ["turtle_write", {}, { text: "জোছনা" }], ["turtle_hide"]];
    const all = {
      io: [m("print", {}, {}, { items: ["আসসালামু আলাইকুম"] }), m("input", { name: "নাম" }, { prompt: "আপনার নাম কী? " }),
        m("input", { name: "সংখ্যা", kind: "int" }, { prompt: "একটা সংখ্যা লিখুন: " })],
      var: [...vars.map((name) => m("var", { name })), m("set", { name: v }, { value: "০" }),
        m("change", { name: v }, { value: "১" }), m("change", { name: v, op: "-=" }, { value: "১" })],
      math: [...["+", "-", "*", "/", "%"].map((op) => m("math", { op }, { a: "১০", b: "৩" })),
        m("random", {}, { from: "১", to: "৬" }), m("round", {}, { value: "৩.১৪১৬", places: "২" }), m("convert", {}, { value: "৫" })],
      cond: [m("if"), m("if", {}, {}, { orelse: [] }), m("compare", {}, { a: "১", b: "১" }), m("compare", { op: "<" }, { a: "১", b: "২" }),
        m("compare", { op: ">" }, { a: "২", b: "১" }), m("logic"), m("logic", { op: "or" }), m("not"), m("bool")],
      loop: [m("repeat", {}, { count: "৫" }), m("for_range", { name: "ক" }, { start: "১", end: "১১" }),
        () => make("for_each", {}, { seq: fruits() }), m("while"), m("break"), m("continue")],
      list: [m("list_new", {}, {}, { items: ["আম", "জাম"] }), m("list_add", {}, { value: "লিচু" }), m("item", {}, { index: "০" }),
        m("list_set", {}, { index: "০", value: "কলা" }), () => make("len", {}, { value: make("var", { name: "ফল" }) }), fruits,
        () => make("convert", { fn: "যোগফল" }, { value: make("var", { name: "ফল" }) })],
      text: [m("str", { text: "বাংলা" }), m("join", {}, { a: "আমার সোনার ", b: "বাংলা" }), m("len", {}, { value: "বাংলা" }),
        m("convert", { fn: "লেখা" }, { value: "৫" })],
      func: [m("func"), m("call"), m("return", {}, { value: "০" }), m("fcall")],
      turtle: turtle.map(([type, fields, slots]) => m(type, fields, slots)),
      note: [m("comment", { text: "এখানে কী হচ্ছে লিখে রাখুন" })],
    };
    return all[category] || [];
  }

  // ───────────── পর্দা ─────────────
  function mount(element, options) {
    options = options || {};
    const doc = element.ownerDocument, win = doc.defaultView;
    const digits = options.digits === "en" ? "en" : "bn";
    let state = emptyState(), gen = generate(state), category = "io";
    let undoStack = [], redoStack = [], selected = "", lastSlot = null, editing = false;
    let press = null, drag = null, suppressClick = false, measure = null;

    const h = (tag, cls, text) => {
      const e = doc.createElement(tag);
      if (cls) e.className = cls;
      if (text !== undefined) e.textContent = text;
      return e;
    };
    const button = (cls, text, label, fn) => {
      const b = h("button", cls, text);
      b.type = "button";
      if (label) { b.setAttribute("aria-label", label); b.title = label; }
      if (fn) b.addEventListener("click", fn);
      return b;
    };

    element.classList.add("jb");
    element.textContent = "";
    const side = h("div", "jb-side"), cats = h("div", "jb-cats"), pal = h("div", "jb-pal"), main = h("div", "jb-main");
    const bar = h("div", "jb-bar"), canvas = h("div", "jb-canvas"), note = h("div", "jb-note"), bin = h("div", "jb-bin", "মুছতে এখানে ছাড়ুন");
    cats.setAttribute("role", "tablist");
    cats.setAttribute("aria-label", "ব্লকের ভাগ");
    pal.setAttribute("aria-label", "ব্লকের তাক");
    canvas.setAttribute("aria-label", "আপনার প্রোগ্রাম");
    canvas.tabIndex = -1;
    note.setAttribute("role", "status");
    const undoButton = button("jb-tool", "↶ আগেরটা", "আগের অবস্থায় ফিরুন (Ctrl+Z)", () => undo());
    const redoButton = button("jb-tool", "↷ পরেরটা", "আবার করুন (Ctrl+Y)", () => redo());
    const clearButton = button("jb-tool", "সব মুছুন", "সব ব্লক মুছে ফেলুন (আগেরটা চাপলে ফিরে আসবে)", () => clear());
    bar.append(undoButton, redoButton, clearButton);
    side.append(cats, pal);
    main.append(bar, canvas, note, bin);
    element.append(side, main);

    const resize = win.ResizeObserver ? new win.ResizeObserver(() => element.classList.toggle("jb-narrow", element.clientWidth < 620)) : null;
    if (resize) resize.observe(element);
    element.classList.toggle("jb-narrow", element.clientWidth > 0 && element.clientWidth < 620);

    // ── অবস্থা ──
    function find(id) {
      let found = null;
      const inList = (list, owner, key) => list.forEach((b, index) => {
        if (b.id === id) found = { block: b, list, index, owner, key };
        inBlock(b);
      });
      const inBlock = (b) => {
        for (const key of slotKeys(b)) {
          const v = getSlot(b, key);
          if (!isObj(v)) continue;
          if (v.id === id) found = { block: v, owner: b, key };
          inBlock(v);
        }
        for (const key of listKeys(b)) inList(getList(b, key), b, key);
      };
      inList(state.blocks, null, "root");
      return found;
    }
    function variables() {
      const seen = new Map();
      const add = (n) => { if (n.trim() && !seen.has(nameKey(n))) seen.set(nameKey(n), n); };
      walk(state.blocks, (b) => { if (b.fields.name !== undefined) add(b.fields.name); (b.params || []).forEach(add); });
      state.vars.forEach(add);
      return [...seen.values()];
    }
    function functions() {
      const out = new Map();
      walk(state.blocks, (b) => { if (b.type === "func") out.set(nameKey(b.fields.fname), b); });
      return out;
    }
    const snapshot = () => JSON.stringify(state);
    function push(before) {
      undoStack.push(before);
      if (undoStack.length > 100) undoStack.shift();
      redoStack = [];
    }
    function mutate(fn, focusId) {
      const before = snapshot();
      fn();
      if (snapshot() === before) return;
      push(before);
      render(focusId);
      changed();
    }
    function restore(from, to) {
      if (!from.length) return;
      to.push(snapshot());
      state = JSON.parse(from.pop());
      selected = "";
      render();
      changed();
    }
    const undo = () => restore(undoStack, redoStack);
    const redo = () => restore(redoStack, undoStack);
    const clear = () => { say(""); mutate(() => { state = emptyState(); selected = ""; lastSlot = null; }); };
    let noteTimer = 0;
    const say = (text) => {
      note.textContent = text;
      win.clearTimeout(noteTimer);
      if (text) noteTimer = win.setTimeout(() => { note.textContent = ""; }, 8000);
    };

    function changed() {
      gen = generate(state, { digits });
      element.querySelectorAll(".jb-err, .jb-found").forEach((e) => e.classList.remove("jb-err", "jb-found"));
      canvas.querySelectorAll(".jb-b").forEach((node) => {
        const message = gen.problems[node.dataset.id] || "";
        node.classList.toggle("jb-bad", !!message);
        const box = node.querySelector(":scope > .jb-msg");
        if (box) box.textContent = message;
        else node.title = message;
      });
      undoButton.disabled = !undoStack.length;
      redoButton.disabled = !redoStack.length;
      clearButton.disabled = !state.blocks.length;
      if (options.onChange) options.onChange(gen.code);
    }

    // ── আঁকা ──
    // ঘর আর বাছাই-তালিকা ভিতরের লেখার সমান চওড়া, নইলে ব্লক অকারণে লম্বা হয়
    function fit(input) {
      if (!measure) measure = doc.createElement("canvas").getContext("2d");
      const style = win.getComputedStyle(input);
      measure.font = `${style.fontSize || "14px"} ${style.fontFamily || "sans-serif"}`;
      const list = input.tagName === "SELECT";
      const text = list ? (input.options[input.selectedIndex] || {}).text : input.value || input.placeholder;
      const width = measure.measureText(text || "").width;
      input.style.width = Math.min(240, Math.max(36, Math.ceil(width) + (list ? 34 : 22))) + "px";
    }
    function textInput(value, label, attrs) {
      const input = h("input", "jb-in");
      input.type = "text";
      input.value = value;
      input.maxLength = MAX_TEXT;
      input.autocomplete = "off";
      input.spellcheck = false;
      input.setAttribute("aria-label", label);
      Object.assign(input.dataset, attrs);
      return input;
    }
    function dropdown(choices, value, label, attrs) {
      const box = h("select", "jb-sel");
      for (const [v, text] of choices) {
        const o = h("option", "", text);
        o.value = v;
        box.appendChild(o);
      }
      box.value = value;
      box.setAttribute("aria-label", label);
      Object.assign(box.dataset, attrs);
      return box;
    }
    function slotElement(b, key, mode, preview) {
      const wrap = h("span", "jb-slot" + (mode === "bool" ? " jb-slot-bool" : ""));
      wrap.dataset.owner = b.id;
      wrap.dataset.key = key;
      const value = getSlot(b, key);
      if (isObj(value)) wrap.appendChild(blockElement(value, preview));
      else if (preview) wrap.appendChild(h("span", "jb-chip", value || (mode === "bool" ? "শর্ত" : "\u00a0")));
      else {
        const input = textInput(value, mode === "bool" ? "শর্তের ঘর" : mode === "num" ? "সংখ্যার ঘর" : "মানের ঘর", { slot: key });
        if (mode === "bool") input.placeholder = "শর্ত";
        else if (SPECS[b.type].optional === key) input.placeholder = "০";
        wrap.appendChild(input);
      }
      return wrap;
    }
    function fieldElement(b, key, preview) {
      const [kind, , choices] = SPECS[b.type].fields[key];
      const value = b.fields[key];
      if (preview) {
        const shown = choices ? (choices.find((c) => c[0] === value) || ["", value])[1] : value || (kind === "fref" ? "কাজের নাম" : "");
        return h("span", "jb-chip jb-pick", shown);
      }
      if (kind === "op") return dropdown(choices, value, "বাছাই", { field: key });
      if (kind === "var") {
        const list = variables();
        const current = list.find((n) => nameKey(n) === nameKey(value));
        const items = list.map((n) => [n, n]);
        if (current === undefined) items.unshift([value, value || "?"]);
        items.push(["\u0001new", "+ নতুন চলক…"], ["\u0001rename", "নাম বদলান…"]);
        return dropdown(items, current === undefined ? value : current, "চলক", { field: key });
      }
      if (kind === "fref") {
        const items = [...functions().values()].map((f) => [f.fields.fname, f.fields.fname]);
        const current = items.find((c) => nameKey(c[0]) === nameKey(value));
        if (!current) items.unshift([value, value || "কাজ বাছুন"]);
        return dropdown(items, current ? current[0] : value, "কোন কাজ", { field: key });
      }
      return textInput(value, kind === "fname" ? "কাজের নাম" : "লেখা", { field: key });
    }
    function counter(node, label, minus, plus) {
      const box = h("span", "jb-count");
      if (minus) box.appendChild(button("jb-mini", "−", label + " কমান", minus));
      if (plus) box.appendChild(button("jb-mini", "+", label + " যোগ করুন", plus));
      node.appendChild(box);
    }
    function fillRow(row, b, preview) {
      const spec = SPECS[b.type];
      for (const part of spec.label.split(/(\{\w+\})/)) {
        const key = (/^\{(\w+)\}$/.exec(part) || [])[1];
        if (!key) { if (part.trim()) row.appendChild(h("span", "jb-t", part.trim())); continue; }
        if (key === "items") {
          b.items.forEach((_, i) => row.appendChild(slotElement(b, "items." + i, "any", preview)));
          if (!preview) {
            counter(row, "ঘর", b.items.length && (() => mutate(() => b.items.pop(), b.id)),
              b.items.length < MAX_ITEMS && (() => mutate(() => b.items.push(""), b.id)));
          }
        } else if (key === "args") {
          const def = functions().get(nameKey(b.fields.fname));
          (def ? def.params : []).forEach((p, i) => {
            row.appendChild(h("span", "jb-t jb-param", p + " ="));
            row.appendChild(slotElement(b, "items." + i, "any", preview));
          });
        } else if (key === "params") {
          (b.params || []).forEach((p, i) => row.appendChild(preview ? h("span", "jb-chip", p) : textInput(p, "ইনপুটের নাম", { param: i })));
          if (!preview) {
            counter(row, "ইনপুট", b.params.length && (() => mutate(() => b.params.pop(), b.id)),
              b.params.length < MAX_PARAMS && (() => mutate(() => b.params.push(["ক", "খ", "গ"][b.params.length]), b.id)));
          }
        } else if (spec.slots && has(spec.slots, key)) row.appendChild(slotElement(b, key, spec.slots[key], preview));
        else row.appendChild(fieldElement(b, key, preview));
      }
    }
    function listElement(list, owner, key, emptyText) {
      const box = h("div", "jb-stack");
      box.dataset.owner = owner;
      box.dataset.list = key;
      list.forEach((b) => box.appendChild(blockElement(b, false)));
      if (!list.length) box.appendChild(h("div", "jb-empty", emptyText));
      return box;
    }
    function blockElement(b, preview) {
      const spec = SPECS[b.type];
      const node = h(spec.value ? "span" : "div", "jb-b " + (spec.value ? "jb-val" : "jb-stmt") + (spec.shape === "bool" ? " jb-bool" : "") +
        (b.id === selected ? " jb-sel-on" : ""));
      node.style.setProperty("--jb-c", COLOR[spec.cat]);
      node.dataset.id = b.id;
      if (!preview) {
        node.tabIndex = 0;
        node.setAttribute("role", "group");
        node.setAttribute("aria-label", "ব্লক: " + spec.label.replace(/\{\w+\}/g, "…"));
      }
      const row = h(spec.value ? "span" : "div", "jb-row");
      if (!spec.value && !preview) {
        const grip = h("span", "jb-grip", "⠿");
        grip.setAttribute("aria-hidden", "true");
        row.appendChild(grip);
      }
      fillRow(row, b, preview);
      node.appendChild(row);
      if (b.type === "code") node.appendChild(h("pre", "jb-code", b.code));
      if (b.note !== undefined) row.appendChild(h("span", "jb-remark", "# " + b.note));
      if (!preview && b.body) {
        const inner = (list, key) => {
          const mouth = h("div", "jb-mouth");
          mouth.appendChild(listElement(list, b.id, key, "এর ভিতরে ব্লক দিন"));
          node.appendChild(mouth);
        };
        inner(b.body, "body");
        if (b.type === "if") {
          b.elifs.forEach((e, i) => {
            const head = h("div", "jb-row");
            head.append(h("span", "jb-t", "নাহলে যদি"), slotElement(b, "elifs." + i, "bool", false));
            head.appendChild(button("jb-mini", "✕", "এই ‘নাহলে যদি’ অংশ মুছুন", () => mutate(() => b.elifs.splice(i, 1), b.id)));
            node.appendChild(head);
            inner(e.body, "elifs." + i);
          });
          if (b.orelse) {
            const head = h("div", "jb-row");
            head.append(h("span", "jb-t", "নাহলে"), button("jb-mini", "✕", "‘নাহলে’ অংশ মুছুন", () => mutate(() => { b.orelse = null; }, b.id)));
            node.appendChild(head);
            inner(b.orelse, "orelse");
          }
          const foot = h("div", "jb-row jb-foot");
          foot.appendChild(button("jb-mini", "+ নাহলে যদি", "", () => mutate(() => b.elifs.push({ cond: "", body: [] }), b.id)));
          if (!b.orelse) foot.appendChild(button("jb-mini", "+ নাহলে", "", () => mutate(() => { b.orelse = []; }, b.id)));
          node.appendChild(foot);
        } else node.appendChild(h("div", "jb-end"));
      }
      if (preview && b.body) {
        node.appendChild(h("div", "jb-end"));
        if (b.orelse) node.append(h("span", "jb-t", "নাহলে"), h("div", "jb-end"));
      }
      if (!spec.value) {
        if (!preview) {
          const tools = h("span", "jb-tools");
          tools.append(button("jb-mini", "⧉", "নকল করুন (Ctrl+D)", () => duplicate(b.id)),
            button("jb-mini", "✕", "ব্লকটি মুছুন (Delete)", () => remove(b.id)));
          row.appendChild(tools);
        }
        node.appendChild(h("div", "jb-msg"));
      }
      return node;
    }

    function renderPalette() {
      cats.textContent = "";
      for (const c of CATS) {
        const tab = button("jb-cat", c.label, "", () => { category = c.id; renderPalette(); cats.querySelector("[aria-selected=true]").focus(); });
        tab.setAttribute("role", "tab");
        tab.setAttribute("aria-selected", String(c.id === category));
        tab.style.setProperty("--jb-c", c.color);
        cats.appendChild(tab);
      }
      const top = pal.scrollTop, focused = [...pal.children].indexOf(doc.activeElement);
      pal.textContent = "";
      if (category === "var") {
        pal.appendChild(button("jb-tool jb-newvar", "+ নতুন চলক বানান", "", async () => {
          const name = await prompt("নতুন চলকের নাম", "");
          if (name) mutate(() => state.vars.push(name));
        }));
      }
      for (const factory of palette(category, variables())) {
        const block = factory();
        if (block.type === "func") block.params = ["ক"];
        const item = h("div", "jb-item");
        item.setAttribute("role", "button");
        item.tabIndex = 0;
        item.factory = () => {
          const made = factory();
          if (made.type === "func") { made.params = ["ক"]; made.fields.fname = freeName(); }
          if (made.type === "call" || made.type === "fcall") {
            const first = [...functions().values()][0];
            if (first) { made.fields.fname = first.fields.fname; made.items = first.params.map(() => "১"); }
          }
          return made;
        };
        item.appendChild(blockElement(block, true));
        item.setAttribute("aria-label", "যোগ করুন: " + item.textContent.trim());
        pal.appendChild(item);
      }
      pal.scrollTop = top;
      if (focused >= 0 && pal.children[focused]) pal.children[focused].focus({ preventScroll: true });
    }
    function freeName() {
      const used = functions();
      let name = "আমার_কাজ";
      for (let n = 2; used.has(nameKey(name)); n++) name = "আমার_কাজ_" + toBn(n);
      return name;
    }

    const focusKey = (e) => {
      const block = e && e.closest && e.closest(".jb-b");
      if (!block || !canvas.contains(e)) return null;
      return { id: block.dataset.id, slot: e.dataset.slot, field: e.dataset.field, param: e.dataset.param, self: e === block };
    };
    function focusOn(key) {
      if (!key) return;
      const block = canvas.querySelector(`.jb-b[data-id="${key.id}"]`);
      if (!block) return;
      let target = block;
      if (!key.self) {
        const attr = ["slot", "field", "param"].find((a) => key[a] !== undefined);
        // ভিতরের ব্লকের একই নামের ঘর যেন না ধরা হয়
        if (attr) target = [...block.querySelectorAll(`[data-${attr}="${key[attr]}"]`)].find((x) => x.closest(".jb-b") === block) || block;
      }
      target.focus({ preventScroll: true });
    }
    function render(focusId) {
      const active = focusKey(doc.activeElement), top = canvas.scrollTop, left = canvas.scrollLeft;
      canvas.textContent = "";
      canvas.appendChild(listElement(state.blocks, "", "root", "এখানে ব্লক টেনে আনুন, অথবা তাকের ব্লকে চাপ দিন"));
      canvas.querySelectorAll("input.jb-in, select.jb-sel").forEach(fit);
      canvas.scrollTop = top;
      canvas.scrollLeft = left;
      renderPalette();
      if (focusId) {
        selected = focusId;
        markSelected(focusId);
        focusOn({ id: focusId, self: true });
        const node = canvas.querySelector(`.jb-b[data-id="${focusId}"]`);
        if (node) node.scrollIntoView({ block: "nearest", inline: "nearest" });
      } else focusOn(active);
      // ফোকাস করা ব্লক মুছে বা ফিরে গেলে ফোকাস হারায় না, তাই Ctrl+Z চলতেই থাকে
      if (active && !element.contains(doc.activeElement)) canvas.focus({ preventScroll: true });
      changed();
    }
    function markSelected(id) {
      selected = id;
      canvas.querySelectorAll(".jb-sel-on").forEach((e) => e.classList.remove("jb-sel-on"));
      const node = canvas.querySelector(`.jb-b[data-id="${id}"]`);
      if (node) node.classList.add("jb-sel-on");
    }

    // ── ব্লক যোগ, সরানো, মোছা ──
    function detach(id) {
      const f = find(id);
      if (!f) return null;
      if (f.list) f.list.splice(f.index, 1);
      else setSlot(f.owner, f.key, "");
      return f.block;
    }
    function remove(id) {
      const f = find(id);
      if (!f) return;
      const next = f.list ? f.list[f.index + 1] || f.list[f.index - 1] || f.owner : f.owner;
      selected = "";
      mutate(() => detach(id), next ? next.id : "");
    }
    function duplicate(id) {
      const f = find(id);
      if (!f || !f.list) return;
      const copy = JSON.parse(JSON.stringify(f.block));
      walkOne(copy, (b) => { b.id = newId(); }, []);
      mutate(() => f.list.splice(f.index + 1, 0, copy), copy.id);
    }
    /** তাকের ব্লকে চাপ বা Enter: বাছাই করা ব্লকের পরে (বা বাছাই করা ঘরে) বসে। */
    function append(block) {
      say("");
      if (SPECS[block.type].value) {
        const target = lastSlot && find(lastSlot.id) ? lastSlot : emptySlot();
        if (!target) { say("আগে একটা ঘরে ক্লিক করুন, তারপর এই ব্লকে চাপ দিন।"); return; }
        mutate(() => setSlot(find(target.id).block, target.key, block));
        lastSlot = null;
        return;
      }
      const f = selected && find(selected);
      mutate(() => {
        if (!f || !f.list) state.blocks.push(block);
        else if (f.block.body && !f.block.body.length) f.block.body.push(block);
        else f.list.splice(f.index + 1, 0, block);
      });
      markSelected(block.id);
      const node = canvas.querySelector(`.jb-b[data-id="${block.id}"]`);
      if (node) node.scrollIntoView({ block: "nearest" });
    }
    function emptySlot() {
      const f = selected && find(selected);
      let found = null;
      walk(f && f.list ? [f.block] : state.blocks, (b) => {
        if (!found) for (const key of slotKeys(b)) if (getSlot(b, key) === "" && SPECS[b.type].optional !== key) { found = { id: b.id, key }; break; }
      });
      return found;
    }
    /** কিবোর্ডে সরানো: লেখার ক্রমে আগের বা পরের ফাঁকে, ভিতরে ঢোকা-বেরোনোসহ। */
    function move(id, direction) {
      const f = find(id);
      if (!f || !f.list) return;
      mutate(() => {
        f.list.splice(f.index, 1);
        if (direction === "out") {
          const parent = f.owner && find(f.owner.id);
          if (parent && parent.list) parent.list.splice(parent.index + 1, 0, f.block);
          else f.list.splice(f.index, 0, f.block);
          return;
        }
        if (direction === "in") {
          const before = f.list[f.index - 1];
          if (before && before.body) before.body.push(f.block);
          else f.list.splice(f.index, 0, f.block);
          return;
        }
        const gaps = [];
        const visit = (list) => {
          for (let i = 0; i <= list.length; i++) {
            gaps.push({ list, index: i });
            if (list[i]) for (const key of listKeys(list[i])) visit(getList(list[i], key));
          }
        };
        visit(state.blocks);
        const here = gaps.findIndex((g) => g.list === f.list && g.index === f.index);
        const gap = gaps[Math.max(0, Math.min(gaps.length - 1, here + direction))];
        gap.list.splice(gap.index, 0, f.block);
      }, id);
    }

    // ── নাম ──
    function prompt(title, value) {
      return new Promise((resolve) => {
        const opener = doc.activeElement;
        const back = h("div", "jb-ask"), box = h("div", "jb-ask-box"), input = textInput(value, title, {});
        box.setAttribute("role", "dialog");
        box.setAttribute("aria-label", title);
        const done = (ok) => {
          back.remove();
          if (opener && opener.isConnected) opener.focus();
          resolve(ok ? input.value.trim().slice(0, 60) : "");
        };
        const row = h("div", "jb-ask-row");
        row.append(button("jb-tool jb-primary", "ঠিক আছে", "", () => done(true)), button("jb-tool", "বাতিল", "", () => done(false)));
        box.append(h("div", "jb-ask-title", title), input, row);
        back.appendChild(box);
        back.addEventListener("keydown", (e) => {
          e.stopPropagation();
          if (e.key === "Enter" && e.target === input) { e.preventDefault(); done(true); }
          if (e.key === "Escape") { e.preventDefault(); done(false); }
        });
        element.appendChild(back);
        input.focus();
        input.select();
      });
    }
    function renameVariable(list, from, to) {
      const same = (n) => nameKey(n) === nameKey(from);
      walk(list, (b) => {
        if (b.fields.name !== undefined && same(b.fields.name)) b.fields.name = to;
        if (b.params) b.params = b.params.map((p) => (same(p) ? to : p));
      });
    }

    // ── ঘটনা ──
    function onSelect(e) {
      const box = e.target, block = box.closest(".jb-b"), f = block && find(block.dataset.id);
      if (!f || !box.dataset.field) return;
      const b = f.block, key = box.dataset.field, value = box.value;
      if (value === "\u0001new" || value === "\u0001rename") {
        const old = b.fields[key];
        box.value = old;
        prompt(value === "\u0001new" ? "নতুন চলকের নাম" : `‘${old}’ এর নতুন নাম`, value === "\u0001new" ? "" : old).then((name) => {
          if (!name || !find(b.id)) return;
          mutate(() => {
            if (value === "\u0001new") { state.vars.push(name); find(b.id).block.fields[key] = name; return; }
            renameVariable(state.blocks, old, name);
            state.vars = state.vars.map((v) => (nameKey(v) === nameKey(old) ? name : v));
          });
        });
        return;
      }
      mutate(() => {
        b.fields[key] = value;
        const def = (b.type === "call" || b.type === "fcall") && functions().get(nameKey(value));
        if (def) while (b.items.length < def.params.length) b.items.push("১");
      });
    }
    function onInput(e) {
      const input = e.target;
      if (input.tagName !== "INPUT" || !canvas.contains(input)) return;
      const block = input.closest(".jb-b"), f = block && find(block.dataset.id);
      if (!f) return;
      if (!editing) { push(snapshot()); editing = true; }  // একটানা টাইপ = এক ধাপ
      const b = f.block, d = input.dataset;
      if (d.slot !== undefined) setSlot(b, d.slot, input.value);
      else if (d.field !== undefined) b.fields[d.field] = input.value;
      else if (d.param !== undefined) b.params[d.param] = input.value;
      fit(input);
      changed();
    }
    // কাজ বা ইনপুটের নাম লেখা শেষ হলে যেখানে যেখানে ব্যবহার, সেখানেও বদলানো
    function onCommit(input, old) {
      const block = input.closest(".jb-b"), f = block && find(block.dataset.id);
      if (!f || input.value === old) return;
      const b = f.block, value = input.value;
      const isName = input.dataset.field === "fname", isParam = input.dataset.param !== undefined;
      if (!isName && !isParam) return;
      if (old.trim() && value.trim()) {
        if (isName) walk(state.blocks, (x) => { if ((x.type === "call" || x.type === "fcall") && nameKey(x.fields.fname) === nameKey(old)) x.fields.fname = value; });
        else renameVariable(b.body, old, value);
      }
      // নতুন ফোকাস বসার পরে আঁকা, নইলে ফোকাস হারায়
      win.setTimeout(() => { render(); }, 0);
    }
    function onFocus(e) {
      const t = e.target, block = t.closest && t.closest(".jb-b");
      editing = false;
      if (!block || !canvas.contains(t)) return;
      t.dataset.old = t.tagName === "INPUT" ? t.value : "";
      markSelected(block.dataset.id);
      if (t.dataset.slot !== undefined) lastSlot = { id: block.dataset.id, key: t.dataset.slot };
      else lastSlot = null;
    }
    function onKey(e) {
      const t = e.target, ctrl = e.ctrlKey || e.metaKey, key = e.key.toLowerCase();
      const typing = t.tagName === "INPUT";
      if (ctrl && !typing && (key === "z" || key === "y")) {
        e.preventDefault();
        e.stopPropagation();
        if (key === "y" || e.shiftKey) redo();
        else undo();
        return;
      }
      const item = t.closest(".jb-item");
      if (item) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); append(item.factory()); }
        const next = e.key === "ArrowDown" ? item.nextElementSibling : e.key === "ArrowUp" ? item.previousElementSibling : null;
        if (next && next.classList.contains("jb-item")) { e.preventDefault(); next.focus(); }
        return;
      }
      const block = t.closest(".jb-b");
      if (!block || !canvas.contains(t)) return;
      if (t !== block) {
        if (e.key === "Escape" || (typing && e.key === "Enter")) { e.preventDefault(); e.stopPropagation(); block.focus(); }
        return;
      }
      const id = block.dataset.id;
      const handled = () => { e.preventDefault(); e.stopPropagation(); };
      if (e.key === "Delete" || e.key === "Backspace") { handled(); remove(id); }
      else if (ctrl && key === "d") { handled(); duplicate(id); }
      else if (e.key === "ArrowUp") { handled(); move(id, -1); }
      else if (e.key === "ArrowDown") { handled(); move(id, 1); }
      else if (e.key === "ArrowLeft") { handled(); move(id, "out"); }
      else if (e.key === "ArrowRight") { handled(); move(id, "in"); }
      else if (e.key === "Enter") {
        handled();
        const first = block.querySelector("input,select");
        if (first) first.focus();
      }
    }

    // ── টানা-ছাড়া (মাউস আর আঙুল একই পথে) ──
    function onDown(e) {
      suppressClick = false;
      if (press || drag || e.button > 0) return;
      const grip = !!e.target.closest(".jb-grip");
      if (e.target.closest("input,select,textarea,button")) return;
      const item = e.target.closest(".jb-item");
      let node = item ? item.firstElementChild : e.target.closest(".jb-b");
      if (!node || (!item && !canvas.contains(node))) return;
      const touch = e.pointerType !== "mouse";
      press = { node, item, x: e.clientX, y: e.clientY, pointer: e.pointerId, touch, grip };
      // আঙুলে একটু ধরে রাখলে টানা শুরু; তার আগে নড়লে সেটা পাতা গড়ানো
      if (touch && !grip) press.timer = win.setTimeout(() => startDrag(press.x, press.y), 300);
      win.addEventListener("pointermove", onMove);
      win.addEventListener("pointerup", onUp);
      win.addEventListener("pointercancel", onCancel);
      win.addEventListener("keydown", onEscape, true);
    }
    function startDrag(x, y) {
      if (!press) return;
      const { node, item } = press;
      const block = item ? item.factory() : (find(node.dataset.id) || {}).block;
      if (!block) return;
      if (doc.activeElement && element.contains(doc.activeElement)) doc.activeElement.blur();
      const rect = node.getBoundingClientRect();
      const ghost = h("div", "jb jb-float");
      const copy = node.cloneNode(true);
      copy.querySelectorAll("select").forEach((s, i) => { s.value = node.querySelectorAll("select")[i].value; });
      ghost.appendChild(copy);
      const mark = h("div", "jb-mark");
      doc.body.append(ghost, mark);
      if (!item) node.classList.add("jb-dragging");
      element.classList.add("jb-drag");
      drag = { block, node: item ? null : node, value: !!SPECS[block.type].value, ghost, mark, x, y, target: null, moved: false,
        dx: Math.max(8, Math.min(press.x - rect.left, 60)), dy: Math.max(8, Math.min(press.y - rect.top, 24)) };
      if (press.touch && win.navigator.vibrate) win.navigator.vibrate(15);
      aim(x, y);
      drag.frame = win.requestAnimationFrame(autoScroll);
    }
    function onMove(e) {
      if (!press || e.pointerId !== press.pointer) return;
      const far = Math.hypot(e.clientX - press.x, e.clientY - press.y);
      if (drag) {
        e.preventDefault();
        if (far > 8) drag.moved = true;
        aim(e.clientX, e.clientY);
        return;
      }
      if (press.touch && !press.grip) { if (far > 10) stopPress(); }
      else if (far > 5) {
        startDrag(e.clientX, e.clientY);
        if (drag) drag.moved = true;
      }
    }
    function onUp(e) {
      if (!press || e.pointerId !== press.pointer) return;
      if (drag) {
        aim(e.clientX, e.clientY);
        if (drag.moved) drop();
        suppressClick = true;  // টানার শেষে যে click আসে সেটা নতুন ব্লক যোগ করবে না
        win.setTimeout(() => { suppressClick = false; }, 0);
      } else if (!press.item && press.node.isConnected) press.node.focus({ preventScroll: true });
      stopPress();
    }
    const onCancel = (e) => { if (press && e.pointerId === press.pointer) stopPress(); };
    const onEscape = (e) => {
      if (!drag || e.key !== "Escape") return;
      e.preventDefault();
      e.stopPropagation();
      suppressClick = true;
      stopPress();
    };
    function stopPress() {
      if (press) win.clearTimeout(press.timer);
      press = null;
      win.removeEventListener("pointermove", onMove);
      win.removeEventListener("pointerup", onUp);
      win.removeEventListener("pointercancel", onCancel);
      win.removeEventListener("keydown", onEscape, true);
      if (!drag) return;
      win.cancelAnimationFrame(drag.frame);
      drag.ghost.remove();
      drag.mark.remove();
      if (drag.node) drag.node.classList.remove("jb-dragging");
      clearTargets();
      element.classList.remove("jb-drag");
      drag = null;
    }
    const clearTargets = () => {
      element.querySelectorAll(".jb-over").forEach((e) => e.classList.remove("jb-over"));
      if (drag) drag.mark.style.display = "none";
    };
    const inside = (r, x, y, pad) => x >= r.left - pad && x <= r.right + pad && y >= r.top - pad && y <= r.bottom + pad;
    function aim(x, y) {
      drag.x = x;
      drag.y = y;
      drag.ghost.style.left = x - drag.dx + "px";
      drag.ghost.style.top = y - drag.dy + "px";
      clearTargets();
      drag.target = null;
      const trash = [bin, side].find((e) => inside(e.getBoundingClientRect(), x, y, 0));
      if (trash) { drag.target = { trash: true }; if (drag.node) trash.classList.add("jb-over"); return; }
      if (!inside(canvas.getBoundingClientRect(), x, y, 0)) return;
      const own = (e) => drag.node && drag.node.contains(e);
      if (drag.value) {
        let best = null, area = Infinity;
        canvas.querySelectorAll(".jb-slot").forEach((slot) => {
          const r = slot.getBoundingClientRect();
          if (!own(slot) && inside(r, x, y, 4) && r.width * r.height < area) { best = slot; area = r.width * r.height; }
        });
        if (best) { best.classList.add("jb-over"); drag.target = { owner: best.dataset.owner, key: best.dataset.key }; }
        return;
      }
      let best = null, score = Infinity;
      canvas.querySelectorAll(".jb-stack").forEach((stack) => {
        if (own(stack)) return;
        const r = stack.getBoundingClientRect();
        const kids = [...stack.children].filter((c) => c.classList.contains("jb-stmt"));
        const gaps = kids.map((kid, index) => ({ y: kid.getBoundingClientRect().top - 2, index }));
        gaps.push({ y: kids.length ? kids[kids.length - 1].getBoundingClientRect().bottom + 2 : r.top + r.height / 2, index: kids.length });
        for (const gap of gaps) {
          // বাঁ দিকে থাকলে বাইরের তালিকা, ডান দিকে ভিতরেরটা
          const s = Math.abs(y - gap.y) + Math.max(0, r.left - x) * 1.5;
          if (s < score) { score = s; best = { owner: stack.dataset.owner, key: stack.dataset.list, index: gap.index, y: gap.y, left: r.left, width: r.width }; }
        }
      });
      if (!best) return;
      if (score > 90) {
        const end = canvas.firstElementChild.getBoundingClientRect();
        best = { owner: "", key: "root", index: state.blocks.length, y: end.bottom + 2, left: end.left, width: end.width };
      }
      drag.target = best;
      Object.assign(drag.mark.style, { display: "block", left: best.left + "px", top: best.y - 2 + "px", width: Math.max(90, best.width) + "px" });
    }
    function autoScroll() {
      if (!drag) return;
      const r = canvas.getBoundingClientRect();
      if (drag.x >= r.left && drag.x <= r.right) {
        const step = drag.y < r.top + 40 && drag.y > r.top - 40 ? -9 : drag.y > r.bottom - 40 && drag.y < r.bottom + 10 ? 9 : 0;
        if (step) {
          const before = canvas.scrollTop;
          canvas.scrollTop += step;
          if (canvas.scrollTop !== before) aim(drag.x, drag.y);
          else if (r.bottom > win.innerHeight - 40 && step > 0) win.scrollBy(0, step);
          else if (r.top < 40 && step < 0) win.scrollBy(0, step);
        }
      }
      drag.frame = win.requestAnimationFrame(autoScroll);
    }
    function drop() {
      const { block, node, target, value } = drag;
      if (!target) return;  // কোথাও না পড়লে আগের জায়গাতেই থাকে
      if (target.trash) { if (node) remove(block.id); return; }
      const owner = target.owner ? (find(target.owner) || {}).block : null;
      if (value) {
        if (!owner || getSlot(owner, target.key) === block) return;
        mutate(() => {
          if (node) detach(block.id);
          setSlot(owner, target.key, block);
        });
        return;
      }
      const list = owner ? getList(owner, target.key) : state.blocks;
      let index = target.index;
      mutate(() => {
        if (node) {
          const from = find(block.id);
          if (from.list === list && from.index < index) index--;
          detach(block.id);
        }
        list.splice(index, 0, block);
        selected = block.id;
      });
      markSelected(block.id);
    }

    const onTouchMove = (e) => { if (drag) e.preventDefault(); };
    const onClick = (e) => {
      const item = e.target.closest(".jb-item");
      if (item && !suppressClick) append(item.factory());
      suppressClick = false;
    };
    const onMenu = (e) => { if (e.target.closest(".jb-b") && e.target.tagName !== "INPUT") e.preventDefault(); };
    element.addEventListener("pointerdown", onDown);
    element.addEventListener("touchmove", onTouchMove, { passive: false });
    element.addEventListener("contextmenu", onMenu);
    pal.addEventListener("click", onClick);
    element.addEventListener("keydown", onKey);
    canvas.addEventListener("input", onInput);
    canvas.addEventListener("change", (e) => {
      if (e.target.tagName === "SELECT") onSelect(e);
      else if (e.target.tagName === "INPUT") { onCommit(e.target, e.target.dataset.old || ""); e.target.dataset.old = e.target.value; editing = false; }
    });
    canvas.addEventListener("focusin", onFocus);
    canvas.addEventListener("pointerdown", (e) => { if (e.target === canvas || e.target.classList.contains("jb-stack")) { markSelected(""); lastSlot = null; } });

    render();

    return {
      getCode: () => gen.code,
      getState: () => JSON.parse(snapshot()),
      /** fresh দিলে আগের ইতিহাস মুছে যায়: অন্য প্রোগ্রাম খুললে ‘আগেরটা’ আগের ফাইলের ব্লক ফেরাবে না। */
      setState(json, how) {
        const result = clean(json);
        say(result.messages.join(" "));
        if (result.bad) return result.messages;
        const load = () => { state = result.state; selected = ""; lastSlot = null; };
        if (how && how.fresh) {
          undoStack = [];
          redoStack = [];
          load();
          render();
          changed();
        } else mutate(load);
        return result.messages;
      },
      clear,
      undo,
      redo,
      /** কোডের n নম্বর লাইন যে ব্লক থেকে এসেছে সেটা দাগানো। found দিলে ভুলের দাগ নয়, শুধু দেখানো। */
      highlight(line, found) {
        element.querySelectorAll(".jb-err, .jb-found").forEach((e) => e.classList.remove("jb-err", "jb-found"));
        const node = gen.lines[line - 1] && canvas.querySelector(`.jb-b[data-id="${gen.lines[line - 1]}"]`);
        if (!node) return false;
        node.classList.add(found ? "jb-found" : "jb-err");
        node.scrollIntoView({ block: "center", inline: "nearest" });
        return true;
      },
      destroy() {
        stopPress();
        if (resize) resize.disconnect();
        element.removeEventListener("pointerdown", onDown);
        element.removeEventListener("touchmove", onTouchMove);
        element.removeEventListener("keydown", onKey);
        element.removeEventListener("contextmenu", onMenu);
        element.textContent = "";
        element.classList.remove("jb", "jb-narrow", "jb-drag");
      },
    };
  }

  const api = { mount, toCode, fromCode, generate, clean, examples: EXAMPLES, reserved: RESERVED, version: VERSION };
  root.JosnaBlocks = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
