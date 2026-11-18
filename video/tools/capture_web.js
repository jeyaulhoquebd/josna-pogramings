// ওয়েবসাইটের রেকর্ডিং (নতুন ০.৮.০ সংস্করণ, নিজের কম্পিউটার থেকে), আর VS Code এর ডাউনলোড পাতার ছবি
const { spawn } = require("child_process");
const path = require("path");
const { launch, Clip, hover, click } = require("./rec");

const ROOT = path.resolve(__dirname, "..", "..");
const ASSETS = path.join(__dirname, "..", "assets");
const only = process.argv.slice(2);
const want = (n) => !only.length || only.includes(n);

(async () => {
  const srv = spawn("python", ["-m", "http.server", "8766", "--bind", "127.0.0.1", "--directory", path.join(ROOT, "website")], { stdio: "ignore" });
  await new Promise((r) => setTimeout(r, 1500));
  const { browser, page } = await launch();
  await page.goto("http://127.0.0.1:8766/index.html");
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(1500);

  if (want("site_download")) {
    await page.screenshot({ path: path.join(ASSETS, "site_hero.png") });
    const c = new Clip(page, "site_download");
    await c.start();
    await page.waitForTimeout(1500);
    await hover(page, "#download-btn", { steps: 40, pause: 1800 });
    await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
    await page.waitForTimeout(1800);
    await c.stop(0.5);
  }

  if (want("site_try")) {
    const c = new Clip(page, "site_try");
    await c.start();
    await page.evaluate(() => { const r = document.getElementById("vsc").getBoundingClientRect(); window.scrollBy({ top: r.top - 60, behavior: "smooth" }); });
    await page.waitForTimeout(2200);
    await hover(page, "#run", { steps: 30, pause: 900 });
    await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
    await page.waitForTimeout(1500);
    await c.stop(0.2);
    // ব্রাউজারে পাইথন নামতে সময় লাগে; ফল আসার পরে আবার রেকর্ড
    await page.waitForFunction(() => /আসসালামু|নমস্কার|স্বাগত|শুভ/.test(document.getElementById("out").innerText) && !/চলছে|লোড/.test(document.getElementById("status").innerText), null, { timeout: 120000 }).catch(() => {});
    await page.waitForTimeout(1000);
    const c2 = new Clip(page, "site_try_result");
    await c2.start();
    await page.waitForTimeout(3500);
    await c2.stop(0.3);
    await page.screenshot({ path: path.join(ASSETS, "site_try_result.png") });
  }

  if (want("site_book")) {
    await page.evaluate(() => document.getElementById("book").scrollIntoView());
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(ASSETS, "site_book.png") });
  }

  if (want("vscode_site")) {
    const p2 = await page.context().newPage();
    await p2.setViewportSize({ width: 1280, height: 720 });
    try {
      await p2.goto("https://code.visualstudio.com/", { waitUntil: "networkidle", timeout: 60000 });
      await p2.waitForTimeout(1500);
      // কুকির বার্তা থাকলে বন্ধ (শুধু প্রয়োজনীয়)
      for (const t of ["Reject", "Reject all", "Decline"]) {
        const b = p2.getByRole("button", { name: t }).first();
        if (await b.isVisible().catch(() => false)) { await b.click(); break; }
      }
      await p2.waitForTimeout(800);
      await p2.screenshot({ path: path.join(ASSETS, "vscode_site.png") });
    } catch (e) { console.error("VS Code এর পাতা আনা যায়নি:", e.message); }
  }

  await browser.close();
  srv.kill();
})().catch((e) => { console.error(e); process.exit(1); });
