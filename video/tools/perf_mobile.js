// মোবাইলে ওয়েবসাইটের "এখনই চেষ্টা করুন" কতটা ধীর, তা মাপা (৪ গুণ ধীর প্রসেসর নকল করে)
const { chromium } = require("playwright-core");
const { spawn } = require("child_process");
const path = require("path");
const ROOT = path.resolve(__dirname, "..", "..");

(async () => {
  const srv = spawn("python", ["-m", "http.server", "8768", "--bind", "127.0.0.1", "--directory", path.join(ROOT, "website")], { stdio: "ignore" });
  await new Promise((r) => setTimeout(r, 1200));
  const browser = await chromium.launch({ executablePath: "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe", headless: true });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
    userAgent: "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36" });
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await page.addInitScript(() => {
    window.__long = [];
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__long.push([Math.round(e.startTime), Math.round(e.duration)]); }).observe({ type: "longtask", buffered: true });
  });
  const t0 = Date.now();
  await page.goto("http://127.0.0.1:8768/index.html", { waitUntil: "load" });
  const loadMs = Date.now() - t0;
  await page.waitForTimeout(2000);
  const before = await page.evaluate(() => window.__long.reduce((a, b) => a + b[1], 0));
  // "এখনই চেষ্টা করুন" পর্যন্ত স্ক্রল
  await page.evaluate(() => document.getElementById("try").scrollIntoView());
  await page.waitForTimeout(25000);
  const after = await page.evaluate(() => ({ total: window.__long.reduce((a, b) => a + b[1], 0), worst: Math.max(0, ...window.__long.map((x) => x[1])), n: window.__long.length,
    status: (document.getElementById("status") || {}).textContent }));
  // টাইপ করার সময়: প্রতিটা অক্ষরে কতক্ষণ লাগে (ইনপুট থেকে পরের ফ্রেম)
  await page.evaluate(() => { const c = document.getElementById("code"); c.focus(); c.selectionStart = c.selectionEnd = c.value.length; });
  const lat = [];
  for (const ch of "দেখাও(১২৩)\nদেখাও(\"শুভ\")") {
    const ms = await page.evaluate(async (ch) => {
      const c = document.getElementById("code");
      const t = performance.now();
      if (ch === "\n") c.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
      else { c.setRangeText(ch, c.selectionStart, c.selectionEnd, "end"); c.dispatchEvent(new InputEvent("input", { data: ch, inputType: "insertText", bubbles: true })); }
      await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));
      return performance.now() - t;
    }, ch);
    lat.push(Math.round(ms));
    await page.waitForTimeout(120);
  }
  await page.waitForTimeout(1500);
  const checkLong = await page.evaluate(() => window.__long.slice(-5));
  console.log(JSON.stringify({ loadMs, longBeforeScroll: before, afterScroll: after, typingMs: lat, avgTyping: Math.round(lat.reduce((a, b) => a + b, 0) / lat.length), lastLongTasks: checkLong }));
  await browser.close();
  srv.kill();
})().catch((e) => { console.error(e); process.exit(1); });
