// ছোট রেকর্ডার: Edge কে Playwright দিয়ে চালিয়ে পর্দার আসল ভিডিও (CDP screencast) রাখা।
// প্রতিটি "ক্লিপ" আলাদা mp4 হয়: video/assets/clips/<নাম>.mp4
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const CLIPS = path.join(__dirname, "..", "assets", "clips");
fs.mkdirSync(CLIPS, { recursive: true });
const FFMPEG = (() => {
  try { return execFileSync("where", ["ffmpeg"], { encoding: "utf8" }).split(/\r?\n/)[0].trim(); } catch (e) { return "ffmpeg"; }
})();

// পাতায় একটা নকল মাউস-কার্সর (হেডলেস ব্রাউজারে আসল কার্সর ছবিতে আসে না)
const CURSOR = `
(() => {
  if (window.__fakeCursor) return; window.__fakeCursor = true;
  const add = () => {
    const c = document.createElement('div');
    c.id = '__cursor';
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M4 2.5 L4 19.5 L8.6 15.2 L11.6 21.6 L14.4 20.3 L11.4 14 L17.6 14 Z" fill="#ffffff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'-100px', top:'-100px', zIndex: 2147483647, pointerEvents:'none', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.45))', transform:'translate(-3px,-2px)'});
    const ring = document.createElement('div');
    Object.assign(ring.style, {position:'fixed', width:'44px', height:'44px', marginLeft:'-22px', marginTop:'-22px', borderRadius:'50%', border:'3px solid #f2c14e', zIndex: 2147483646, pointerEvents:'none', opacity:0, transition:'transform .45s ease-out, opacity .45s ease-out'});
    document.documentElement.appendChild(c); document.documentElement.appendChild(ring);
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', e => {
      ring.style.transition = 'none'; ring.style.left = e.clientX + 'px'; ring.style.top = e.clientY + 'px';
      ring.style.transform = 'scale(.4)'; ring.style.opacity = '1';
      requestAnimationFrame(() => requestAnimationFrame(() => { ring.style.transition = 'transform .45s ease-out, opacity .45s ease-out'; ring.style.transform = 'scale(1.3)'; ring.style.opacity = '0'; }));
    }, true);
  };
  if (document.documentElement) add(); else addEventListener('DOMContentLoaded', add);
})();`;

async function launch(opts = {}) {
  const browser = await chromium.launch({ executablePath: EDGE, headless: true, args: ["--force-color-profile=srgb", "--hide-scrollbars", "--lang=bn"] });
  // ১২৮০x৭২০ কে ১.৫ গুণে আঁকা = ১৯২০x১০৮০ ছবি, কিন্তু লেখা বড় (ভিডিওতে পড়তে সুবিধা)
  const context = await browser.newContext({ viewport: opts.viewport || { width: 1280, height: 720 }, deviceScaleFactor: opts.dpr || 1.5,
    locale: "bn-BD", acceptDownloads: false, colorScheme: opts.colorScheme || "dark" });
  await context.addInitScript(CURSOR);
  const page = await context.newPage();
  return { browser, context, page };
}

class Clip {
  constructor(page, name) { this.page = page; this.name = name; this.frames = []; this.dir = path.join(CLIPS, "_" + name); }
  async start() {
    fs.rmSync(this.dir, { recursive: true, force: true });
    fs.mkdirSync(this.dir, { recursive: true });
    this.cdp = await this.page.context().newCDPSession(this.page);
    let n = 0;
    this.cdp.on("Page.screencastFrame", async ({ data, metadata, sessionId }) => {
      const file = path.join(this.dir, `f${String(n++).padStart(6, "0")}.jpg`);
      fs.writeFileSync(file, Buffer.from(data, "base64"));
      this.frames.push({ t: metadata.timestamp, file });
      try { await this.cdp.send("Page.screencastFrameAck", { sessionId }); } catch (e) { /* বন্ধ */ }
    });
    await this.cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
    // প্রথম ফ্রেম আসা নিশ্চিত করতে পাতায় প্রায় অদৃশ্য একটা বদল (মাউস না সরিয়ে)
    await this.page.evaluate(() => {
      let d = document.getElementById("__tick");
      if (!d) {
        d = document.createElement("div");
        d.id = "__tick";
        Object.assign(d.style, { position: "fixed", right: "0", bottom: "0", width: "2px", height: "2px", zIndex: 2147483647, pointerEvents: "none", opacity: "0.02", background: "#000" });
        document.documentElement.appendChild(d);
      }
      d.style.background = d.style.background === "rgb(0, 0, 0)" ? "#010101" : "#000";
    });
    await this.page.waitForTimeout(300);
    this.t0 = Date.now() / 1000;
  }
  async stop(holdEnd = 0.8) {
    await this.page.waitForTimeout(holdEnd * 1000);
    const tEnd = Date.now() / 1000;
    await this.cdp.send("Page.stopScreencast");
    await this.page.waitForTimeout(200);
    const fr = this.frames.slice().sort((a, b) => a.t - b.t);
    if (!fr.length) throw new Error("কোনো ফ্রেম আসেনি: " + this.name);
    let list = "";
    for (let i = 0; i < fr.length; i++) {
      const next = i + 1 < fr.length ? fr[i + 1].t : tEnd;
      const d = Math.max(0.001, next - fr[i].t);
      list += `file '${fr[i].file.replace(/\\/g, "/")}'\nduration ${d.toFixed(4)}\n`;
    }
    list += `file '${fr[fr.length - 1].file.replace(/\\/g, "/")}'\n`;
    const listFile = path.join(this.dir, "list.txt");
    fs.writeFileSync(listFile, list);
    const out = path.join(CLIPS, this.name + ".mp4");
    execFileSync(FFMPEG, ["-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listFile,
      "-vf", "fps=30,scale=1920:1080:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "15", out]);
    fs.rmSync(this.dir, { recursive: true, force: true });
    const dur = fr.length ? tEnd - fr[0].t : 0;
    console.log(`ক্লিপ: ${this.name}.mp4  (${dur.toFixed(1)} সে, ${fr.length} ফ্রেম)`);
    return out;
  }
}

// মাউস ধীরে ধীরে একটা জিনিসের মাঝখানে নিয়ে যাওয়া
async function hover(page, target, opts = {}) {
  const loc = typeof target === "string" ? page.locator(target).first() : target;
  const box = await loc.boundingBox();
  if (!box) throw new Error("দেখা যাচ্ছে না: " + target);
  const x = box.x + box.width * (opts.fx ?? 0.5), y = box.y + box.height * (opts.fy ?? 0.5);
  await page.mouse.move(x, y, { steps: opts.steps ?? 28 });
  await page.waitForTimeout(opts.pause ?? 250);
  return { x, y };
}
async function click(page, target, opts = {}) {
  await hover(page, target, opts);
  await page.mouse.down();
  await page.waitForTimeout(90);
  await page.mouse.up();
  await page.waitForTimeout(opts.after ?? 400);
}

module.exports = { launch, Clip, hover, click, CLIPS };
