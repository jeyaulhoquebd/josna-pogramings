// টার্মিনালে জোছনা চালানো — শেলে কমান্ড লিখে নয়, পাইথনকেই সরাসরি আলাদা আলাদা আর্গুমেন্ট দিয়ে।
//
// আগে `python -m josna "পথ"` লিখে শেলে পাঠানো হতো। পথে ” (PowerShell এটাকেও উদ্ধৃতিচিহ্ন ধরে), ` বা $
// থাকলে ফাইলের নামের অংশই আদেশ হিসেবে চলে যেত। শেল না থাকলে সেই সুযোগই থাকে না।
"use strict";

const path = require("path");
const vscode = require("vscode");

/**
 * @param {string} python পাইথনের পথ বা কমান্ড
 * @param {string[]} args যেমন ["-m", "josna", file]
 * @param {string} cwd
 * @param {object} env বাড়তি পরিবেশ-চলক
 */
function runInProgramTerminal(python, args, cwd, env) {
  const terminal = vscode.window.createTerminal({
    name: "জোছনা",
    shellPath: python,
    shellArgs: ["-I", "-X", "utf8", path.join(__dirname, "terminal_run.py"), ...args],
    cwd,
    env,
  });
  terminal.show();
  return terminal;
}

module.exports = { runInProgramTerminal };
