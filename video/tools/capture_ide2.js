// জোছনা এডিটরের রেকর্ডিং, ভয়েসের প্রতিটি বাক্যের জন্য আলাদা ছোট টুকরো (দৃশ্য ৫–৮)
const path = require("path");
const fs = require("fs");
const { launch, Clip, hover, click } = require("./rec");
const { startIde } = require("./ide_session");

const ASSETS = path.join(__dirname, "..", "assets");
async function typeSlow(page, text, delay = 95) { await page.keyboard.type(text, { delay }); }
async function newLine(page) { await page.keyboard.press("Escape"); await page.keyboard.press("Enter"); }
async function editorEnd(page) {
  await page.evaluate(() => { const ed = monaco.editor.getEditors()[0]; const m = ed.getModel(); const l = m.getLineCount(); ed.setPosition({ lineNumber: l, column: m.getLineMaxColumn(l) }); ed.focus(); });
}
async function runDone(page, timeout = 30000) { await page.waitForFunction(() => document.getElementById("t-stop").hidden, null, { timeout }); }
async function api(page, name, body) {
  return page.evaluate(([n, b]) => fetch("/api/" + n, { method: "POST", headers: { "X-Josna-Token": sessionStorage.getItem("josna-ide-token"), "Content-Type": "application/json" }, body: JSON.stringify(b) }).then((r) => r.json()), [name, body]);
}
// একটা টুকরো রেকর্ড: কাজ চালাও, শেষে একটু থামো
async function rec(page, name, fn, hold = 0.4) {
  const c = new Clip(page, name);
  await c.start();
  await fn();
  await c.stop(hold);
}

(async () => {
  const ide = await startIde(8793);
  const { browser, page } = await launch();
  await page.addInitScript(() => {
    try { localStorage.setItem("josna-ide-prefs", JSON.stringify({ fontSize: 17, panel: 210, side: 230 })); } catch (e) {}
  });
  await page.goto(ide.url);
  await page.waitForSelector("#boot", { state: "detached", timeout: 40000 });
  await page.mouse.move(900, 470);
  await page.waitForTimeout(1500);

  // ── দৃশ্য ৫: স্বাগতম পাতা (স্থির ছবি) ──
  await page.screenshot({ path: path.join(ASSETS, "ide_welcome.png") });

  // ── দৃশ্য ৬: প্রথম কোড ──
  await rec(page, "s6_newfile", async () => { await page.waitForTimeout(300); await click(page, "#x-newfile", { after: 900 }); });
  await rec(page, "s6_name", async () => {
    await page.fill("#m-input", "");
    await typeSlow(page, "প্রথম.jn", 170);
    await page.waitForTimeout(700);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(900);
  });
  await rec(page, "s6_de", async () => { await typeSlow(page, "দে", 260); await page.waitForTimeout(1600); });
  await rec(page, "s6_accept", async () => { await page.keyboard.press("Enter"); await page.waitForTimeout(900); });
  await rec(page, "s6_text", async () => { await typeSlow(page, '"আসসালামু আলাইকুম!', 120); await page.keyboard.press("End"); await page.waitForTimeout(500); });
  await rec(page, "s6_runclick", async () => { await hover(page, "#t-run", { steps: 40, pause: 900 }); await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up(); await page.waitForTimeout(300); });
  await rec(page, "s6_output", async () => { await runDone(page); await page.waitForTimeout(1200); });
  await page.mouse.move(900, 500, { steps: 10 });
  await rec(page, "s6_inputcode", async () => {
    await editorEnd(page);
    await newLine(page); await newLine(page);
    await typeSlow(page, 'নাম = ইনপুট("আপনার নাম কী? ', 95);
    await page.keyboard.press("End");
    await newLine(page);
    await typeSlow(page, 'দেখাও(f"স্বাগতম, {নাম}! চলুন প্রোগ্রামিং শিখি।"', 85);
    await page.keyboard.press("Escape"); await page.keyboard.press("End");
    await page.waitForTimeout(400);
  });
  await page.click("#p-clear");
  await rec(page, "s6_inputrun", async () => { await page.keyboard.press("F5"); await page.waitForFunction(() => /নাম কী/.test(document.getElementById("term").innerText), null, { timeout: 20000 }); await page.waitForTimeout(600); });
  await rec(page, "s6_inputtype", async () => { await typeSlow(page, "রাফি", 300); await page.waitForTimeout(400); await page.keyboard.press("Enter"); await runDone(page); await page.waitForTimeout(1000); });
  // নামতা: ফাইলটা আগে থেকে বানিয়ে খোলা (রেকর্ডিংয়ের বাইরে)
  await api(page, "fs/create", { path: "নামতা.jn", text: "" });
  await page.click("#x-refresh"); await page.waitForTimeout(500);
  await page.click('#tree .row[data-path="নামতা.jn"]'); await page.waitForTimeout(900);
  await page.click("#p-clear");
  await page.mouse.move(950, 420, { steps: 5 });
  await rec(page, "s6_looptype", async () => {
    await editorEnd(page);
    await typeSlow(page, "সংখ্যা = ৭", 80);
    await newLine(page);
    await typeSlow(page, "প্রতিটি ক মধ্যে পরিসর(১, ১১", 70);
    await page.keyboard.press("End"); await typeSlow(page, ":", 70);
    await newLine(page);
    await typeSlow(page, 'দেখাও(f"{সংখ্যা} × {ক} = {সংখ্যা * ক}"', 65);
    await page.keyboard.press("Escape"); await page.keyboard.press("End");
    await page.waitForTimeout(300);
  });
  await rec(page, "s6_looprun", async () => { await page.keyboard.press("F5"); await runDone(page); await page.waitForTimeout(1500); });

  // ── দৃশ্য ৭: ভুল ──
  await page.click('#tabs .tab:has-text("প্রথম.jn")'); await page.waitForTimeout(800);
  await page.click("#p-clear");
  await page.mouse.move(1000, 520, { steps: 5 });
  await editorEnd(page);
  await rec(page, "s7_type", async () => { await newLine(page); await typeSlow(page, "দেখাও(নমা", 200); await page.keyboard.press("Escape"); await page.waitForTimeout(300); });
  await rec(page, "s7_squiggle", async () => { await page.waitForTimeout(1500); });
  const pos = await page.evaluate(() => {
    const ed = monaco.editor.getEditors()[0]; const l = ed.getModel().getLineCount();
    const p = ed.getScrolledVisiblePosition({ lineNumber: l, column: 8 }); const r = ed.getDomNode().getBoundingClientRect();
    return { x: r.left + p.left, y: r.top + p.top + p.height / 2 };
  });
  await rec(page, "s7_hover", async () => { await page.mouse.move(pos.x, pos.y, { steps: 35 }); await page.waitForTimeout(2600); });
  await rec(page, "s7_quickfix", async () => {
    await page.mouse.move(pos.x + 320, pos.y + 170, { steps: 20 });
    await page.evaluate(() => { const ed = monaco.editor.getEditors()[0]; const l = ed.getModel().getLineCount(); ed.setPosition({ lineNumber: l, column: 8 }); ed.focus(); });
    await page.keyboard.press("Control+."); await page.waitForTimeout(1600);
  });
  await rec(page, "s7_fixed", async () => { await page.keyboard.press("Enter"); await page.waitForTimeout(1600); });
  // চলার সময়ের ভুল: শূন্য দিয়ে ভাগ, ক্লিক করে সেই লাইনে যাওয়া
  await api(page, "fs/create", { path: "ভাগ.jn", text: "ক = ১০\nখ = ০\n\nদেখাও(\"ভাগফল:\", ক / খ)\n" });
  await page.click("#x-refresh"); await page.waitForTimeout(500);
  await page.click('#tree .row[data-path="ভাগ.jn"]'); await page.waitForTimeout(900);
  await page.evaluate(() => { const ed = monaco.editor.getEditors()[0]; ed.setPosition({ lineNumber: 1, column: 1 }); });
  await page.click("#p-clear");
  await page.mouse.move(1100, 300, { steps: 5 });
  await rec(page, "s7_runtime", async () => {
    await page.keyboard.press("F5"); await runDone(page); await page.waitForTimeout(1200);
    await hover(page, "#term a.loc >> nth=0", { steps: 35, pause: 700 });
    await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
    await page.waitForTimeout(1800);
  });

  // ── দৃশ্য ৮: বই আর পাঠশালা ──
  await page.click('#tabs .tab:has-text("নামতা.jn")'); await page.waitForTimeout(600);
  await page.click("#p-clear");
  await page.mouse.move(900, 400, { steps: 5 });
  await rec(page, "s8_bookclick", async () => { await hover(page, "#t-book", { steps: 40, pause: 600 }); await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up(); await page.waitForTimeout(400); });
  await page.waitForFunction(() => document.querySelectorAll(".bpage.done").length >= 2, null, { timeout: 90000 });
  await page.waitForTimeout(800);
  await rec(page, "s8_bookopen", async () => { await page.waitForTimeout(1200); });
  await rec(page, "s8_toc", async () => {
    await hover(page, "#b-toc", { steps: 30, pause: 600 });
    const val = await page.evaluate(() => [...document.querySelectorAll("#b-toc option")].find((o) => o.textContent.includes("লুপ")).value);
    await page.selectOption("#b-toc", val);
    await page.waitForFunction(() => { const s = document.querySelectorAll(".bpage.done"); return s.length >= 1; }, null, { timeout: 60000 });
    await page.waitForTimeout(1800);
  });
  await rec(page, "s8_scroll", async () => {
    await page.mouse.move(1030, 430, { steps: 25 });
    for (let i = 0; i < 5; i++) { await page.mouse.wheel(0, 70); await page.waitForTimeout(260); }
    await page.waitForTimeout(1500);
  });
  await rec(page, "s8_practice", async () => { await hover(page, "#b-practice", { steps: 35, pause: 500 }); await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up(); await page.waitForTimeout(1500); });
  await rec(page, "s8_typerun", async () => {
    await editorEnd(page);
    await typeSlow(page, "প্রতিটি ক মধ্যে পরিসর(১, ৬", 75);
    await page.keyboard.press("End"); await typeSlow(page, ":", 75);
    await newLine(page);
    await typeSlow(page, 'দেখাও(ক, "এর বর্গ", ক * ক', 70);
    await page.keyboard.press("Escape"); await page.keyboard.press("End");
    await page.waitForTimeout(300);
    await page.keyboard.press("F5"); await runDone(page); await page.waitForTimeout(1500);
  });
  await page.click("#b-close"); await page.waitForTimeout(600);
  await page.click("#p-clear");
  await rec(page, "s8_lessons", async () => {
    await click(page, '#activity button[data-view="lessons"]', { after: 1200 });
    await hover(page, ".lesson >> nth=3", { steps: 25, pause: 400 });
    await hover(page, ".lesson >> nth=8", { steps: 25, pause: 400 });
    await hover(page, ".lesson >> nth=12", { steps: 25, pause: 600 });
  });
  await rec(page, "s8_lessonopen", async () => {
    await click(page, ".lesson >> nth=0", { after: 1300 });
    await page.keyboard.press("F5"); await runDone(page); await page.waitForTimeout(1200);
  });

  await browser.close();
  ide.proc.kill();
})().catch((e) => { console.error(e); process.exit(1); });
