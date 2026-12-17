// Optional offline browser checks against a freshly built format comparison.
"use strict";
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

async function check(file) {
  const browser = await chromium.launch();
  try {
    const tab = await browser.newPage({offline: true});
    const issues = [];
    tab.on("request", req => {
      if (!req.url().startsWith("file:") && !req.url().startsWith("data:")) issues.push(req.url());
    });
    tab.on("console", msg => { if (msg.type() === "error") issues.push(msg.text()); });
    tab.on("pageerror", err => issues.push(err.message));
    for (const width of [1320, 820, 390, 320]) {
      await tab.setViewportSize({width, height: 850});
      await tab.goto(pathToFileURL(file).href);
      await tab.keyboard.press("Tab");
      for (const name of ["pdf", "jpeg", "tiff"]) {
        if (name !== "pdf") await tab.keyboard.press("ArrowRight");
        assert.equal(await tab.locator("input:checked").first().getAttribute("id"), name);
        const panel = tab.locator("section:visible");
        assert.equal(await panel.getAttribute("class"), name);
        assert.equal(await panel.locator("img").count(), 2);
        assert.ok(await tab.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
        assert.ok(await panel.locator("img").evaluateAll(images =>
          images.every(img => img.alt && img.complete && img.naturalWidth > 0 && img.width > 0 &&
            Math.abs(img.width * img.naturalHeight / img.naturalWidth - img.height) < 1.5)));
        assert.ok(await panel.locator("i").evaluateAll(areas =>
          areas.length === 4 && areas.every(a => {
            const box = a.getBoundingClientRect(), sheet = a.parentElement.getBoundingClientRect();
            return getComputedStyle(a).outlineStyle === "solid" && box.width > 2 && box.height > 2 &&
              box.x >= sheet.x && box.y >= sheet.y && box.right <= sheet.right && box.bottom <= sheet.bottom;
          })));
      }
      await tab.keyboard.press("Tab");
      await tab.keyboard.press("Space");
      assert.equal(await tab.locator("#areas").isChecked(), false);
      assert.equal(await tab.locator("section:visible i").first().evaluate(el => getComputedStyle(el).outlineStyle), "none");
      await tab.locator('label[for="pdf"]').click();
      assert.equal(await tab.locator("section:visible").getAttribute("class"), "pdf");
    }
    assert.deepEqual(issues, []);
    console.log("Three formats at four widths passed offline, including keyboard controls and reference boxes.");
  } finally {
    await browser.close();
  }
}

check(process.argv[2]).catch(error => { console.error(error); process.exitCode = 1; });
