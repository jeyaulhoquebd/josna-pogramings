// জোছনা এডিটর (josna ide) চালু করা, ভিডিওর জন্য একটা পরিষ্কার "জোছনা" ফোল্ডারে
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");
const os = require("os");

const ROOT = path.resolve(__dirname, "..", "..");

function startIde(port, ws) {
  ws = ws || path.join(os.tmpdir(), "josna-video-ws", "জোছনা");
  fs.rmSync(path.dirname(ws), { recursive: true, force: true });
  fs.mkdirSync(ws, { recursive: true });
  return new Promise((resolve, reject) => {
    const proc = spawn("python", ["-m", "josna", "ide", ws, "--no-open", "--port", String(port)], {
      cwd: ROOT,
      env: Object.assign({}, process.env, { PYTHONPATH: ROOT, PYTHONUNBUFFERED: "1", PYTHONIOENCODING: "utf-8" }),
    });
    let buf = "";
    proc.stdout.on("data", (d) => {
      buf += d.toString("utf8");
      const m = /#t=(\S+)/.exec(buf);
      if (m) resolve({ proc, url: `http://127.0.0.1:${port}/#t=${m[1]}`, ws });
    });
    proc.stderr.on("data", (d) => process.stderr.write(d));
    proc.on("exit", (c) => reject(new Error("ide বন্ধ হয়ে গেল: " + c)));
    setTimeout(() => reject(new Error("ide চালু হয়নি")), 30000);
  });
}

module.exports = { startIde, ROOT };
