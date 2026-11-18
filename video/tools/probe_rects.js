// ভিডিওর হাইলাইটের জন্য: এডিটর আর ওয়েবসাইটের জিনিসগুলোর অবস্থান (রেকর্ডিংয়ের ১৯২০x১০৮০ ছবির পিক্সেলে)
const path = require("path");
const fs = require("fs");
const { spawn } = require("child_process");
const { launch } = require("./rec");
const { startIde, ROOT } = require("./ide_session");

const DPR = 1.5;
async function rects(page, sels) {
  const out = {};
  for (const [k, s] of Object.entries(sels)) {
    const b = await page.locator(s).first().boundingBox().catch(() => null);
    if (b) out[k] = [b.x * DPR, b.y * DPR, b.width * DPR, b.height * DPR].map((v) => Math.round(v));
  }
  return out;
}

(async () => {
  const ide = await startIde(8794);
  const { browser, page } = await launch();
  await page.addInitScript(() => { try { localStorage.setItem("josna-ide-prefs", JSON.stringify({ fontSize: 17, panel: 210, side: 230 })); } catch (e) {} });
  await page.goto(ide.url);
  await page.waitForSelector("#boot", { state: "detached", timeout: 40000 });
  await page.waitForTimeout(800);
  const res = { ide: await rects(page, {
    activity: "#activity", sidebar: "#sidebar", explorer: '#sidebar [data-pane="explorer"]', newfile: "#x-newfile", ws: "#ws-name",
    editor: "#editor-wrap", tabs: "#tabs", run: "#t-run", book: "#t-book", panel: "#panel", term: "#pane-term", stdin: "#term-input",
    act_explorer: '#activity button[data-view="explorer"]', act_lessons: '#activity button[data-view="lessons"]', act_book: '#activity button[data-view="book"]',
    status: "#statusbar", autosave: "#s-auto", menus: "#menus",
  }) };
  await browser.close();
  ide.proc.kill();

  const srv = spawn("python", ["-m", "http.server", "8767", "--bind", "127.0.0.1", "--directory", path.join(ROOT, "website")], { stdio: "ignore" });
  await new Promise((r) => setTimeout(r, 1200));
  const w = await launch();
  await w.page.goto("http://127.0.0.1:8767/index.html");
  await w.page.waitForLoadState("networkidle");
  res.site = await rects(w.page, { download: "#download-btn", nav: "header nav", try_nav: 'a[href="#try"]' });
  await w.browser.close();
  srv.kill();
  fs.writeFileSync(path.join(__dirname, "..", "assets", "rects.json"), JSON.stringify(res, null, 1));
  console.log(JSON.stringify(res));
})().catch((e) => { console.error(e); process.exit(1); });
