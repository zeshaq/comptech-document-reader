// Exercise the generated local file, both languages and all seven word links.
"use strict";
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

async function verify(tab, index, language) {
  const checks = await tab.evaluate(async ({index, language}) => {
    const by = id => document.getElementById(id);
    const data = JSON.parse(by("example").textContent);
    const item = data.items[index];
    const {word, check} = item;
    await Promise.all(Array.from(document.images, img => img.decode()));
    const image = by("document").getBoundingClientRect();
    const region = document.querySelector(".zone[aria-pressed=true]");
    const box = region.getBoundingClientRect();
    const actual = [box.left-image.left, box.top-image.top, box.right-image.left, box.bottom-image.top];
    const record = JSON.parse(by("record").textContent);
    const width = document.documentElement.clientWidth;
    return {
      selection:document.querySelectorAll(".zone[aria-pressed=true]").length === 1 &&
        region.getAttribute("aria-label").includes(item.title[language]) &&
        by("name").textContent === item.title[language],
      geometry:actual.every((v, i) => Math.abs(v - word.box.bounds[i] *
        (i % 2 ? image.height / data.size[1] : image.width / data.size[0])) < 0.5),
      details:by("crop").src === "data:image/png;base64," + item.crop && by("crop").alt.length > 0 &&
        by("crop").naturalWidth === item.size[0] && by("crop").naturalHeight === item.size[1],
      raw:by("raw").textContent === word.text && by("score").textContent === String(word.confidence),
      highlights:Array.from(by("raw").children).every((child, i) =>
        (child.tagName === "MARK") === Boolean(check.indices?.includes(i))),
      candidate:by("candidate").textContent === (check.candidate?.text ?? "—"),
      evidence:JSON.stringify(record) === JSON.stringify({method:data.method, word, check}),
      status:by("state").dataset.status === check.status && by("explanation").textContent.length > 20,
      extent:document.documentElement.scrollWidth <= width &&
        ["raw","candidate","record","counter","finding","score"].every(id => by(id).scrollWidth <= by(id).clientWidth + 1)
    };
  }, {index,language});
  for (const [name, passed] of Object.entries(checks))
    assert.ok(passed, name + " at " + tab.viewportSize().width + "px, sample " + index + " language " + language);
}

async function run(file) {
  const browser = await chromium.launch();
  try {
    const tab = await browser.newPage({offline:true});
    const issues = [];
    tab.on("request", req => {
      if (!req.url().startsWith("data:") && req.url() !== pathToFileURL(file).href) issues.push(req.url());
    });
    tab.on("console", msg => { if (msg.type() === "error") issues.push(msg.text()); });
    tab.on("pageerror", error => issues.push(error.message));
    for (const width of [1370, 970, 820, 761, 390, 320]) {
      await tab.setViewportSize({width, height:830});
      await tab.goto(pathToFileURL(file).href);
      await tab.keyboard.press("Tab");
      assert.equal(await tab.evaluate(() => document.activeElement.id), "language");
      await tab.keyboard.press("Tab");
      assert.equal(await tab.evaluate(() => document.activeElement.getAttribute("aria-pressed")), "true");
      await tab.keyboard.press("ArrowLeft");
      await verify(tab, 6, 0);
      await tab.keyboard.press("ArrowRight");
      await verify(tab, 0, 0);
      await tab.locator("#evidence").click();
      for (let i = 0; i < 7; i++) {
        await tab.locator(".zone").nth(i).click();
        await verify(tab, i, 0);
        const english = await tab.locator("#explanation").textContent();
        await tab.locator("#language").click();
        assert.equal(await tab.locator("html").getAttribute("lang"), "bn");
        assert.notEqual(await tab.locator("#explanation").textContent(), english);
        await verify(tab, i, 1);
        await tab.locator("#language").click();
      }
      await tab.locator("#next").click();
      await verify(tab, 0, 0);
      await tab.locator("#prev").click();
      await verify(tab, 6, 0);
    }
    assert.deepEqual(issues, []);
    console.log("Seven examples in two languages at six widths passed offline, including keyboard and coordinates.");
  } finally {
    await browser.close();
  }
}
run(process.argv[2]).catch(error => { console.error(error); process.exitCode = 1; });
