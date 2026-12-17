// Optional regression checks. Run against a built local file, with Playwright installed.
"use strict";
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

async function check(browser, url, width, height) {
  const ctx = await browser.newContext({viewport:{width,height}, offline:true});
  const errors = [], requests = [];
  ctx.on("request", req => requests.push(req.url().slice(0,512)));
  const p = await ctx.newPage();
  p.setDefaultTimeout(4000);
  p.on("pageerror", e => errors.push(e.message));
  p.on("console", msg => {
    if (["error","warning"].includes(msg.type())) errors.push(msg.text().slice(0,300));
  });
  // Avoid touching the user's clipboard. Simulate both automatic copy and denial.
  await p.addInitScript(() => {
    window.writes = [];
    Object.defineProperty(navigator, "clipboard", {value: {async writeText(text) {
      if (window.deny) throw new Error("Denied");
      window.writes.push(text);
    }}});
  });
  await p.goto(url);
  const drawer = width <= 1100;
  const el = id => p.locator("#"+id);
  const focused = () => p.evaluate(() => document.activeElement.id || document.activeElement.className);
  const pressed = () => p.locator('.token[aria-pressed="true"]').getAttribute("data-index");
  const choose = async key => {
    if (drawer) await el("browse").click();
    await p.locator('.item[data-key="'+key+'"]').click();
  };
  const keys = await p.locator(".item").evaluateAll(entries => entries.map(e => e.dataset.key));
  assert.equal(keys.length,9);
  assert.equal(await pressed(),"18");
  let positions = 0, differences = 0;
  for (const key of keys) {
    await choose(key);
    assert.deepEqual(await el("localOption").evaluate(o => [o.disabled, o.hidden]), [key !== "notice", key !== "notice"]);
    if (key === "notice") {
      assert.equal(await el("original").getAttribute("aria-pressed"),"true");
      assert.match(await el("metrics").innerText(), /Original box IoU\s+0\.871/);
    }
    await el("overlay").selectOption("both");
    for (const version of ["original","copy"]) {
      await el(version).click();
      const result = await p.evaluate(async ({key,version}) => {
        const get = id => document.getElementById(id);
        const sample = JSON.parse(get("data").textContent).find(page => page.key === key);
        const words = sample.lines.flat(), [w,h] = sample[version].size;
        const image = get("page");
        await image.decode();
        const rect = image.getBoundingClientRect();
        const marks = Array.from(get("marks").children);
        const selected = document.querySelector('.token[aria-pressed="true"]');
        if (image.naturalWidth !== w || image.naturalHeight !== h || rect.width <= 0 ||
            rect.height <= 0 || marks.length !== 2*words.length ||
            get("title").textContent !== sample.title ||
            document.documentElement.scrollWidth > innerWidth) throw new Error("Page mismatch");
        for (const mark of marks) {
          const ref = mark.classList.contains("reference");
          const coords = words[mark.dataset.index][ref ? "reference" : "box"][version];
          const box = mark.getBoundingClientRect();
          const expected = coords.map((v,i) => i%2 ? rect.top+rect.height*v/h : rect.left+rect.width*v/w);
          const actual = [box.left,box.top,box.right,box.bottom];
          if (actual.some((v,i) => Math.abs(v-expected[i]) > 0.2)) throw new Error("Misplaced overlay");
        }
        const curr = words[selected.dataset.index];
        for (const [name,boxes] of [["Reported",curr.box],["Reference",curr.reference]]) {
          const label = name + " · " + version + "[" + boxes[version].join(", ") + "]";
          if (!get("metrics").textContent.includes(label)) throw new Error("Wrong coordinates");
        }
        if (selected.textContent !== curr.text) throw new Error("Selection mismatch");
        return marks.length;
      }, {key,version});
      positions += result;
    }
    await el("clipboard").click();
    assert.equal(await p.evaluate(() => window.writes.at(-1)), await p.evaluate(() =>
      Array.from(document.querySelectorAll(".phrase"), row =>
        Array.from(row.children, word => word.textContent).join(" ")).join("\n")));
    await el("detailsTab").click();
    const mismatches = p.locator(".differences button");
    differences += await mismatches.count();
    if (await mismatches.count()) {
      const number = await mismatches.first().locator(".number").innerText();
      await mismatches.first().click();
      assert.equal(Number(await pressed()), Number(number)-1);
    } else await el("transcriptTab").click();
  }
  assert.equal(positions,788);
  assert.equal(differences,13);
  await choose("notice");
  await el("detailsTab").click();
  await p.locator(".regionAction").click();
  assert.equal(await el("overlay").inputValue(),"local");
  assert.equal(await focused(),"transcriptTab");
  for (const mode of ["copy","original"]) {
    await el(mode).click();
    assert.equal(await p.locator(".localBox").count(),42);
    const valid = await p.evaluate(mode => {
      const sample = JSON.parse(document.querySelector("#data").textContent).find(x => x.key === "notice");
      const image = document.querySelector("#page").getBoundingClientRect();
      const [w,h] = sample[mode].size;
      return Array.from(document.querySelectorAll(".localBox")).every((box,i) => {
        const r = box.getBoundingClientRect(), expected = sample.regions[i][mode];
        return !box.hasAttribute("data-index") &&
          [r.left,r.top,r.right,r.bottom].every((v,k) => Math.abs(v-
            (k%2 ? image.top+image.height*expected[k]/h : image.left+image.width*expected[k]/w)) < .2);
      });
    },mode);
    assert.ok(valid);
    assert.match(await el("metrics").innerText(), mode === "copy" ? /Copy box IoU\s+1\.000/ : /Original box IoU\s+0\.871/);
  }
  await p.keyboard.press("b");
  assert.equal(await p.locator(".localBox").count(),0);
  await p.keyboard.press("b");
  assert.equal(await p.locator(".localBox").count(),42);
  await choose("faded");
  assert.equal(await p.locator(".localBox").count(),0);
  assert.equal(await el("overlay").inputValue(),"selected");
  await el("overlay").selectOption("reference");
  await p.locator('.mark.reference[data-index="2"]').click();
  assert.equal(await pressed(),"2");
  assert.deepEqual(await p.locator("#comparison p").allTextContents(), ["রিসদ","রসিদ"]);
  await p.locator('.token[data-index="1"]').click();
  assert.equal(await p.locator(".mark.selected").getAttribute("data-index"),"1");
  await el("prev").press("Enter");
  assert.equal(await pressed(),"0");
  assert.equal(await focused(),"token");
  await p.locator('.token[data-index="6"]').click();
  await el("next").press("Enter");
  assert.equal(await pressed(),"7");
  assert.equal(await focused(),"token");
  await p.keyboard.press("ArrowLeft");
  assert.equal(await pressed(),"6");
  await p.keyboard.press("v");
  assert.equal(await el("original").getAttribute("aria-pressed"),"true");
  await p.keyboard.press("b");
  assert.equal(await el("marks").locator(".mark").count(),0);
  await p.keyboard.press("b");
  assert.equal(await el("overlay").inputValue(),"reference");
  for (const [id,limit] of [["larger","400%"],["smaller","10%"]]) {
    await el("zoomValue").click();
    await el(id).focus();
    for (let i=0; i<15 && await el(id).isEnabled(); i++) await p.keyboard.press("Enter");
    assert.equal(await focused(),"zoomValue");
    assert.equal(await el("zoomValue").innerText(),limit);
  }
  await p.keyboard.press("0");
  assert.equal(await el("fit").getAttribute("aria-pressed"),"true");
  await choose("dense");
  const tokens = p.locator(".token");
  const all = await tokens.allTextContents();
  const duplicate = all.findIndex((v,i) => all.indexOf(v)!==i);
  assert.ok(duplicate>0);
  await tokens.nth(duplicate).click();
  assert.equal(await pressed(), String(duplicate));
  await el("transcriptTab").press("ArrowRight");
  assert.equal(await focused(),"detailsTab");
  await p.keyboard.press("ArrowLeft");
  assert.equal(await focused(),"transcriptTab");
  await el("shortcuts").click();
  await el("help").waitFor();
  await p.keyboard.press("Escape");
  await el("help").waitFor({state:"hidden"});
  await p.evaluate(() => { window.deny = true; });
  await el("clipboard").click();
  await el("manual").waitFor();
  const plain = el("plain");
  assert.equal((await plain.inputValue()).split(/\s+/).length, all.length);
  await p.keyboard.press("Escape");
  await p.waitForFunction(() => !document.getElementById("plain").value);
  await p.keyboard.press("/");
  await el("filter").fill("গল্পের");
  assert.equal(await p.locator('.item[data-key="bookshop"]').count(),1);
  await el("filter").fill("definitely-no-match");
  assert.equal(await el("sampleCount").innerText(),"0");
  assert.ok(await el("clipboard").isDisabled());
  assert.equal(await el("page").getAttribute("src"),null);
  for (const id of ["rows","comparison","marks","metrics","details","position"]) {
    assert.equal(await el(id).textContent(),"");
  }
  if (drawer) await p.keyboard.press("Escape");
  await el("clear").press("Enter");
  assert.equal(await focused(), drawer ? "browse" : "filter");
  assert.equal(await el("title").innerText(),"Bookshop invoice");
  assert.deepEqual(requests,[url]);
  assert.deepEqual(errors,[]);
  assert.deepEqual(await ctx.cookies(),[]);
  assert.deepEqual(await p.evaluate(async () =>
    [localStorage.length,sessionStorage.length,(await indexedDB.databases()).length]), [0,0,0]);
  await ctx.close();
  console.log(width+"×"+height+": "+positions+" word boxes, 84 local regions, "+differences+" differences, controls and offline checks passed");
}

(async () => {
  if (process.argv.length !== 3) throw new Error("Usage: node ui/check.cjs FILE.html");
  const browser = await chromium.launch({headless:true});
  try {
    for (const [w,h] of [[1440,900],[390,844],[320,568]]) {
      await check(browser,pathToFileURL(process.argv[2]).href,w,h);
    }
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
