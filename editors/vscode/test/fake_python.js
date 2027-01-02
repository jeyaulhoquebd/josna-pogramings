// নকল "python": `python -m josna …` এর নতুন কমান্ডগুলোর মতো উত্তর দেয় (features_test.js এটা চালায়)।
// কী করবে তা JOSNA_FAKE এ, আর কী দিয়ে চালানো হলো তা JOSNA_FAKE_LOG ফাইলে।
"use strict";

const fs = require("fs");
const path = require("path");

const plan = JSON.parse(process.env.JOSNA_FAKE || "{}");
let args = process.argv.slice(2);
if (args[0] === "-m" && args[1] === "josna") args = args.slice(2);
else if (args[0] && args[0].endsWith("josna_run.py")) args = args.slice(1);

let stdin = "";
const record = () => {
  fs.appendFileSync(process.env.JOSNA_FAKE_LOG,
    JSON.stringify({ argv: process.argv.slice(2), cwd: process.cwd(), pid: process.pid, stdin }) + "\n");
};
const say = (value) => process.stdout.write(JSON.stringify(value) + "\n");
const hang = () => setInterval(() => {}, 1000);

/** বাইটগুলো নির্দিষ্ট জায়গায় কেটে আলাদা আলাদা করে পাঠাও */
function sendInPieces(buffer, cuts) {
  const points = [0, ...cuts, buffer.length];
  let i = 0;
  const next = () => {
    if (i + 1 >= points.length) return;
    process.stdout.write(buffer.subarray(points[i], points[i + 1]));
    i++;
    setTimeout(next, 40);
  };
  next();
}

function answer() {
  const text = "ধাপে ধাপে দেখুন।\n```jn\nযদি সত্য:\n    দেখাও(\"হ্যাঁ\")\n```\nশেষ।";
  const lines = [
    { type: "delta", text: text.slice(0, 10) },
    { type: "delta", text: text.slice(10) },
    { type: "done", text, ai: true, by: "নকল সেবা", note: "" },
  ].map((o) => JSON.stringify(o) + "\n").join("");
  const bytes = Buffer.from("সতর্কবার্তা: এটা JSON নয়\n" + lines, "utf8");
  // একটা বাংলা অক্ষরের (তিন বাইট) মাঝখানে, আর একটা JSON লাইনের মাঝখানে কাটা
  const inChar = bytes.indexOf(Buffer.from("ধ", "utf8")) + 1;
  const inLine = bytes.indexOf(Buffer.from('"done"', "utf8")) + 2;
  sendInPieces(bytes, [inChar, inChar + 1, inLine]);
}

function assistant() {
  const mode = plan.ai || "ok";
  if (mode === "ok") answer();
  else if (mode === "hang") { say({ type: "delta", text: "আধখানা উত্তর " }); hang(); }
  else if (mode === "error") say({ type: "error", message: "আজকের ফ্রি সীমা শেষ।" });
  else if (mode === "partial") say({ type: "delta", text: "অর্ধেক" });
  else if (mode === "garbage") { process.stdout.write("Traceback (most recent call last):\n{oops\n"); process.exitCode = 1; }
  else if (mode === "local") say({ type: "done", text: "নিজে চেষ্টা করুন।", ai: false, by: "", note: "চাবি দিন।" });
}

function fix() {
  const mode = plan.fix || "colon";
  if (mode === "hang") return hang();
  if (mode === "garbage") return process.stdout.write('{"fixes": oops\n');
  if (mode === "empty") return say({ fixes: [] });
  const n = Number(args[args.indexOf("--line") + 1]);
  const lines = stdin.split(/\r?\n/);
  const before = lines[n - 1];
  const changed = lines.slice();
  changed[n - 1] = before + ":";
  const added = ["আমদানি গণিত"].concat(lines);
  return say({
    fixes: [
      { id: "colon", title: "কোলন বসাও", line: n, before, after: before + ":", new_source: changed.join("\n"), sure: true },
      { id: "import", title: "গণিত আমদানি করো", line: 1, before: "", after: "আমদানি গণিত", new_source: added.join("\n"), sure: false },
      { id: "broken", title: 5, new_source: null },
    ],
  });
}

function newProject() {
  if (args[1] === "--list") {
    return say([
      { id: "চ্যাটবট", title: "চ্যাটবট", about: "প্রশ্নের উত্তর দেয়", needs: "ফ্রি চাবি" },
      { id: "খেলা", title: "খেলা", about: "ছোট খেলা", needs: [] },
      { id: "--bad", title: "ভুল", about: "" },
    ]);
  }
  if (plan.new === "fail") {
    process.stdout.write("ত্রুটি: নমুনাটি পাওয়া যায়নি।\n");
    return (process.exitCode = 2);
  }
  fs.mkdirSync(args[1]);
  fs.writeFileSync(path.join(args[1], "main.jn"), 'দেখাও("নতুন")\n', "utf8");
  return undefined;
}

function share() {
  const mode = plan.share || "ok";
  if (mode === "refuse") { say({ error: "কোডে API চাবির মতো লেখা আছে।" }); process.exitCode = 1; }
  else if (mode === "text") { process.stderr.write("ত্রুটি: কোডটা অনেক বড়।\n"); process.exitCode = 2; }
  else if (mode === "bad") say({ link: "javascript:alert(1)", warning: "" });
  else say({ link: "https://josna.pages.dev/playground.html#jn1=abc", warning: "কোডটা লিংকের ভিতরেই থাকে।" });
}

function main() {
  record();
  if (args[0] === "--version") {
    if (plan.version === "missing") {
      process.stderr.write("python.exe: No module named josna\n");
      return (process.exitCode = 1);
    }
    return process.stdout.write(`জোছনা ${plan.version || "1.2.0"} (পাইথন 3.12.1)\n`);
  }
  if (args[0] === "ai" && args[1] === "--status") {
    if (plan.status === "garbage") return process.stdout.write("এটা JSON নয়\n");
    return say(plan.status || {
      provider: "gemini", ready: true, model: "gemini-test",
      providers: [{ id: "gemini", name: "Google Gemini (জেমিনি)" }],
    });
  }
  if (args[0] === "ai") return assistant();
  if (args[0] === "fix") return fix();
  if (args[0] === "new") return newProject();
  if (args[0] === "share") return share();
  process.stderr.write("অচেনা কমান্ড: " + args.join(" ") + "\n");
  return (process.exitCode = 2);
}

const needsInput = (args[0] === "ai" && args[1] === "--json") || args[0] === "fix";
if (needsInput) {
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (data) => { stdin += data; });
  process.stdin.on("end", main);
} else {
  main();
}
