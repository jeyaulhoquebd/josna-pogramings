// জোছনা এডিটরের আসল রেকর্ডিং: পরিচিতি, প্রথম কোড, ইনপুট, নামতা, ভুল ঠিক করা, বই, পাঠশালা
const { launch, Clip, hover, click } = require("./rec");
const { startIde } = require("./ide_session");

const only = process.argv.slice(2);
const want = (n) => !only.length || only.includes(n);

async function typeSlow(page, text, delay = 95) { await page.keyboard.type(text, { delay }); }
async function newLine(page) { await page.keyboard.press("Escape"); await page.keyboard.press("Enter"); }
async function focusEditorEnd(page) {
  await page.evaluate(() => { const ed = monaco.editor.getEditors()[0]; const m = ed.getModel(); const l = m.getLineCount(); ed.setPosition({ lineNumber: l, column: m.getLineMaxColumn(l) }); ed.focus(); });
}
async function waitRunDone(page, timeout = 30000) {
  await page.waitForFunction(() => document.getElementById("t-stop").hidden, null, { timeout });
}

(async () => {
  const ide = await startIde(8792);
  const { browser, page } = await launch();
  await page.addInitScript(() => {
    try { localStorage.setItem("josna-ide-prefs", JSON.stringify({ fontSize: 17, panel: 210, side: 230 })); } catch (e) {}
  });
  await page.goto(ide.url);
  await page.waitForSelector("#boot", { state: "detached", timeout: 40000 });
  await page.waitForTimeout(1500);

  // ── ১. এডিটরের পরিচিতি (স্বাগতম পাতা থেকে জায়গাগুলো দেখানো) ──
  if (want("ide_tour")) {
    const c = new Clip(page, "ide_tour");
    await c.start();
    await page.waitForTimeout(1200);
    await hover(page, "#sidebar", { fy: 0.25, pause: 1600 });
    await hover(page, "#welcome", { fx: 0.45, fy: 0.4, pause: 1600 });
    await hover(page, "#t-run", { pause: 1600 });
    await hover(page, "#panel", { fx: 0.4, fy: 0.45, pause: 1600 });
    await hover(page, '#activity button[data-view="lessons"]', { pause: 1100 });
    await hover(page, '#activity button[data-view="book"]', { pause: 1100 });
    await hover(page, "#ws-name", { pause: 1400 });
    await c.stop(1);
  }

  // ── ২. প্রথম ফাইল আর প্রথম কোড ──
  if (want("ide_first")) {
    const c = new Clip(page, "ide_first");
    await c.start();
    await page.waitForTimeout(600);
    await click(page, "#x-newfile", { after: 700 });
    await page.fill("#m-input", "");
    await typeSlow(page, "প্রথম.jn", 140);
    await page.waitForTimeout(500);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(1200);
    await typeSlow(page, "দে", 220);
    await page.waitForTimeout(1800);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(500);
    await typeSlow(page, '"আসসালামু আলাইকুম!', 110);
    await page.keyboard.press("End");
    await page.waitForTimeout(900);
    await click(page, "#t-run", { after: 200 });
    await waitRunDone(page);
    await page.waitForTimeout(2200);
    await c.stop(0.5);
  }

  // ── ৩. ইনপুট: নাম জিজ্ঞেস করা ──
  if (want("ide_input")) {
    const c = new Clip(page, "ide_input");
    await c.start();
    await focusEditorEnd(page);
    await page.waitForTimeout(400);
    await newLine(page);
    await newLine(page);
    await typeSlow(page, 'নাম = ইনপুট("আপনার নাম কী? ', 90);
    await page.keyboard.press("End");
    await newLine(page);
    await typeSlow(page, 'দেখাও(f"স্বাগতম, {নাম}! চলুন প্রোগ্রামিং শিখি।"', 85);
    await page.keyboard.press("Escape");
    await page.keyboard.press("End");
    await page.waitForTimeout(800);
    await page.keyboard.press("F5");
    await page.waitForTimeout(2600);
    await typeSlow(page, "রাফি", 260);
    await page.waitForTimeout(500);
    await page.keyboard.press("Enter");
    await waitRunDone(page);
    await page.waitForTimeout(2500);
    await c.stop(0.5);
  }

  // ── ৪. তিন লাইনে নামতা ──
  if (want("ide_loop")) {
    const c = new Clip(page, "ide_loop");
    await c.start();
    await page.click("#p-clear");
    await click(page, "#x-newfile", { after: 600 });
    await page.fill("#m-input", "");
    await typeSlow(page, "নামতা.jn", 120);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(1000);
    await typeSlow(page, "সংখ্যা = ৭", 100);
    await newLine(page);
    await typeSlow(page, "প্রতিটি ক মধ্যে পরিসর(১, ১১", 90);
    await page.keyboard.press("End");
    await typeSlow(page, ":", 90);
    await newLine(page);
    await typeSlow(page, 'দেখাও(f"{সংখ্যা} × {ক} = {সংখ্যা * ক}"', 80);
    await page.keyboard.press("Escape");
    await page.keyboard.press("End");
    await page.waitForTimeout(900);
    await click(page, "#t-run", { after: 200 });
    await waitRunDone(page);
    await page.waitForTimeout(3000);
    await c.stop(0.5);
  }

  // ── ৫. ভুল হলে: লাল দাগ, বাংলা বার্তা, এক ক্লিকে ঠিক ──
  if (want("ide_error")) {
    await page.click('#tabs .tab:has-text("প্রথম.jn")');
    await page.waitForTimeout(800);
    await page.click("#p-clear");
    const c = new Clip(page, "ide_error");
    await c.start();
    await focusEditorEnd(page);
    await newLine(page);
    await typeSlow(page, "দেখাও(নমা", 160);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(1800);
    // লাল দাগের উপর মাউস রাখা
    const pos = await page.evaluate(() => {
      const ed = monaco.editor.getEditors()[0];
      const l = ed.getModel().getLineCount();
      const p = ed.getScrolledVisiblePosition({ lineNumber: l, column: 8 });
      const r = ed.getDomNode().getBoundingClientRect();
      return { x: r.left + p.left, y: r.top + p.top + p.height / 2 };
    });
    await page.mouse.move(pos.x, pos.y, { steps: 30 });
    await page.waitForTimeout(3800);
    await page.mouse.move(pos.x + 300, pos.y + 160, { steps: 20 });
    await page.waitForTimeout(400);
    await page.evaluate(() => { const ed = monaco.editor.getEditors()[0]; const l = ed.getModel().getLineCount(); ed.setPosition({ lineNumber: l, column: 8 }); ed.focus(); });
    await page.keyboard.press("Control+.");
    await page.waitForTimeout(2200);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(1500);
    await page.keyboard.press("F5");
    await page.waitForTimeout(2600);
    await typeSlow(page, "রাফি", 200);
    await page.keyboard.press("Enter");
    await waitRunDone(page);
    await page.waitForTimeout(2200);
    await c.stop(0.5);
  }

  // ── ৬. বই: পাশে খোলা, অধ্যায়ে যাওয়া, অনুশীলন ফাইল ──
  if (want("ide_book")) {
    await page.click("#p-clear");
    const c = new Clip(page, "ide_book");
    await c.start();
    await click(page, "#t-book", { after: 300 });
    await page.waitForFunction(() => document.querySelectorAll(".bpage.done").length >= 2, null, { timeout: 60000 });
    await page.waitForTimeout(1800);
    await hover(page, "#b-toc", { pause: 700 });
    const val = await page.evaluate(() => [...document.querySelectorAll("#b-toc option")].find((o) => o.textContent.includes("লুপ")).value);
    await page.selectOption("#b-toc", val);
    await page.waitForFunction(() => document.querySelectorAll(".bpage.done").length >= 1, null, { timeout: 60000 });
    await page.waitForTimeout(2600);
    await page.mouse.move(1000, 400, { steps: 20 });
    await page.mouse.wheel(0, 260);
    await page.waitForTimeout(2200);
    await click(page, "#b-practice", { after: 1200 });
    await focusEditorEnd(page);
    await typeSlow(page, "প্রতিটি ক মধ্যে পরিসর(১, ৬", 90);
    await page.keyboard.press("End");
    await typeSlow(page, ":", 90);
    await newLine(page);
    await typeSlow(page, 'দেখাও(ক, "এর বর্গ", ক * ক', 85);
    await page.keyboard.press("Escape");
    await page.keyboard.press("End");
    await page.waitForTimeout(700);
    await page.keyboard.press("F5");
    await waitRunDone(page);
    await page.waitForTimeout(3000);
    await c.stop(0.5);
    await page.click("#b-close");
  }

  // ── ৭. পাঠশালা ──
  if (want("ide_lessons")) {
    await page.click("#p-clear");
    const c = new Clip(page, "ide_lessons");
    await c.start();
    await click(page, '#activity button[data-view="lessons"]', { after: 1500 });
    await hover(page, ".lesson >> nth=4", { pause: 500 });
    await hover(page, ".lesson >> nth=10", { pause: 500 });
    await click(page, ".lesson >> nth=0", { after: 1800 });
    await page.keyboard.press("F5");
    await waitRunDone(page);
    await page.waitForTimeout(3000);
    await c.stop(0.5);
  }

  // স্থির ছবি: স্বাগতম পাতা আর পুরো এডিটর
  await page.screenshot({ path: require("path").join(__dirname, "..", "assets", "ide_final.png") });
  await browser.close();
  ide.proc.kill();
})().catch((e) => { console.error(e); process.exit(1); });
