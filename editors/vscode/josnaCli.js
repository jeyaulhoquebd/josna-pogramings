// জোছনার কমান্ড (`python -m josna …`) চালানোর এক জায়গা: সহকারী, দ্রুত সমাধান, নতুন প্রজেক্ট আর লিংক।
//
// নিরাপত্তা: কোনো শেল নয়, আর্গুমেন্ট আলাদা আলাদা যায়। কাজের ফোল্ডার ডিফল্টে এক্সটেনশনের নিজের
// ফোল্ডার — `-m` চালানোর ফোল্ডারের josna.py থাকলে সেটাই চালিয়ে দেয়।

"use strict";

const cp = require("child_process");

const MIN_VERSION = [1, 2, 0];
const UPGRADE = "জোছনার নতুন সংস্করণ (১.২.০) দরকার। https://josna.pages.dev/download.html থেকে নামিয়ে বসান, তারপর আবার চেষ্টা করুন।";
const VERSION_TIMEOUT = 30000; // ধীর কম্পিউটারে পাইথন চালু হতেই সময় লাগে
const MAX_OUTPUT = 5 * 1024 * 1024;

/** লেখার ভিতরের সংখ্যা বাংলা অঙ্কে */
const bn = (value) => String(value).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);

function kill(proc) {
  if (!proc || proc.exitCode !== null) return;
  try {
    if (process.platform === "win32" && proc.pid) {
      cp.spawn("taskkill", ["/pid", String(proc.pid), "/T", "/F"], { windowsHide: true }).on("error", () => {});
    } else {
      proc.kill();
    }
  } catch (e) {
    /* আগেই বন্ধ */
  }
}

/** পুরো আউটপুট JSON, নয়তো শেষ লাইনটা (আগে কোনো সতর্কবার্তা ছাপা হলে)। না পারলে undefined। */
function parseJson(text) {
  const trimmed = String(text || "").trim();
  for (const candidate of [trimmed, trimmed.split("\n").pop()]) {
    try {
      return JSON.parse(candidate);
    } catch (e) {
      /* পরেরটা দেখো */
    }
  }
  return undefined;
}

function atLeast(found, wanted) {
  for (let i = 0; i < wanted.length; i++) {
    if (found[i] !== wanted[i]) return found[i] > wanted[i];
  }
  return true;
}

/**
 * @param {{pythonCommand: () => string, josnaEnv: () => object}} env
 */
function createCli(env) {
  const running = new Set();
  let checked; // যে পাইথন+পথের জোছনা নতুন বলে জানা গেছে

  function spawn(args, cwd) {
    const proc = cp.spawn(env.pythonCommand(), args, { cwd: cwd || __dirname, env: env.josnaEnv(), windowsHide: true });
    running.add(proc);
    const forget = () => running.delete(proc);
    proc.on("close", forget);
    proc.on("error", forget);
    // প্রসেস আগেই বন্ধ হলে stdin এ লেখার EPIPE যেন এক্সটেনশনকে না ভাঙে
    if (proc.stdin) proc.stdin.on("error", () => {});
    return proc;
  }

  /**
   * একবার চালিয়ে পুরো আউটপুট নাও। কখনো reject করে না।
   * @returns {Promise<{code?: number, stdout: string, stderr: string, spawnError?: Error,
   *                    timedOut?: boolean, cancelled?: boolean, tooBig?: boolean}>}
   */
  function run(args, options) {
    const { cwd, input = "", timeout = 30000, token } = options || {};
    return new Promise((resolve) => {
      const out = [];
      const err = [];
      let size = 0;
      let done = false;
      let timer;
      let subscription;
      const finish = (extra) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (subscription) subscription.dispose();
        resolve(Object.assign({
          stdout: Buffer.concat(out).toString("utf8"),
          stderr: Buffer.concat(err).toString("utf8").slice(-4000),
        }, extra));
      };
      if (token && token.isCancellationRequested) return finish({ cancelled: true });
      let proc;
      try {
        proc = spawn(args, cwd);
      } catch (e) {
        return finish({ spawnError: e });
      }
      const abort = (extra) => {
        kill(proc);
        finish(extra);
      };
      proc.on("error", (e) => finish({ spawnError: e }));
      proc.on("close", (code) => finish({ code }));
      timer = setTimeout(() => abort({ timedOut: true }), timeout);
      if (token) subscription = token.onCancellationRequested(() => abort({ cancelled: true }));
      if (!proc.stdout) return;
      proc.stdout.on("data", (data) => {
        size += data.length;
        if (size > MAX_OUTPUT) abort({ tooBig: true });
        else out.push(data);
      });
      proc.stderr.on("data", (data) => {
        err.push(data);
        if (err.length > 100) err.shift();
      });
      proc.stdin.end(input);
    });
  }

  /** চালাতেই না পারলে ব্যবহারকারীকে কী বলব; অন্য ক্ষেত্রে undefined */
  function explain(result) {
    if (result.spawnError || result.code === 9009) {
      return `পাইথন পাওয়া যায়নি (${env.pythonCommand()})। পাইথন ইনস্টল করুন, অথবা সেটিং-এ josna.pythonPath ঠিক করুন।`;
    }
    if (/No module named ['"]?josna/.test(result.stderr || "")) return "josna প্যাকেজটি পাওয়া যায়নি। " + UPGRADE;
    if (result.timedOut) return "জোছনা অনেকক্ষণ ধরে সাড়া দিচ্ছে না। আবার চেষ্টা করুন।";
    return undefined;
  }

  /**
   * নতুন কমান্ডগুলোর আগে সংস্করণ দেখা। পুরনো জোছনা "ai" কে ফাইলের নাম ধরে, আর "new --list" লিখলে
   * "--list" নামে ফোল্ডার বানিয়ে ফেলে — তাই আগে যাচাই না করে চালানো যায় না।
   * @returns {Promise<{ok: boolean, message?: string}>}
   */
  async function requireNew() {
    const key = `${env.pythonCommand()}\n${env.josnaEnv().PYTHONPATH || ""}`;
    if (checked === key) return { ok: true };
    const result = await run(["-m", "josna", "--version"], { timeout: VERSION_TIMEOUT });
    const found = /জোছনা\s+(\d+)\.(\d+)\.(\d+)/.exec(result.stdout);
    if (found && atLeast(found.slice(1).map(Number), MIN_VERSION)) {
      checked = key;
      return { ok: true };
    }
    if (found) return { ok: false, message: `${UPGRADE} (এখন আছে ${bn(found.slice(1).join("."))})` };
    return { ok: false, message: explain(result) || "জোছনা চালানো যায়নি। " + UPGRADE };
  }

  return {
    spawn,
    run,
    kill,
    explain,
    requireNew,
    reset() { checked = undefined; },
    dispose() {
      for (const proc of running) kill(proc);
      running.clear();
    },
  };
}

module.exports = { createCli, parseJson, kill, bn, UPGRADE };
