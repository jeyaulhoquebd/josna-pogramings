// পরীক্ষা: Monaco তে বাংলা টাইপ ঠিক হয় কিনা, আর ছবি কেমন আসে
const { launch } = require("./rec");
const { startIde } = require("./ide_session");

(async () => {
  const ide = await startIde(8791);
  const { browser, page } = await launch();
  await page.goto(ide.url);
  await page.waitForSelector("#boot", { state: "detached", timeout: 30000 });
  await page.evaluate(() => fetch("/api/fs/create", { method: "POST", headers: { "X-Josna-Token": sessionStorage.getItem("josna-ide-token"), "Content-Type": "application/json" }, body: JSON.stringify({ path: "পরীক্ষা.jn", text: "" }) }));
  await page.click("#x-refresh");
  await page.waitForTimeout(500);
  await page.click('#tree .row[data-path="পরীক্ষা.jn"]');
  await page.waitForTimeout(800);
  await page.click(".monaco-editor .view-lines");
  await page.keyboard.type("দে", { delay: 120 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: "../assets/_test_suggest.png" });
  await page.keyboard.press("Enter");
  await page.keyboard.type('("আসসালামু আলাইকুম!")', { delay: 60 });
  await page.waitForTimeout(800);
  const text = await page.evaluate(() => monaco.editor.getModels()[0].getValue());
  console.log(JSON.stringify(text));
  await page.screenshot({ path: "../assets/_test_typed.png" });
  await browser.close();
  ide.proc.kill();
})().catch((e) => { console.error(e); process.exit(1); });
