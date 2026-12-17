// Optional offline Chromium regression for the built, synthetic review file.
"use strict";
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const inspectAmounts = require("./check-amounts.js");
const inspectIssues = require("./check-issues.js");

async function checkPage({documentIndex, pageIndex}) {
  const get = id => document.getElementById(id);
  const pack = JSON.parse(get("pack").textContent);
  const doc = pack.documents[documentIndex];
  const page = doc.pages[pageIndex];
  const image = get("image");
  const language = document.documentElement.lang;
  const original = get("source").getAttribute("aria-pressed") === "true";
  const frame = original ? page.source : page;
  const rect = item => original ? item.source_box : item.box;
  function verify(condition, label) {
    if (!condition) throw new Error([page.id, innerWidth, language, original ? "source" : "copy", label].join(" · "));
  }
  await image.decode();
  verify(image.naturalWidth === frame.width && image.naturalHeight === frame.height &&
    image.src === "data:image/png;base64," + frame.image_base64, "Wrong image");
  verify(get("title").textContent === doc.title[language], "Wrong title");
  verify(document.documentElement.scrollWidth <= innerWidth, "Horizontal overflow");
  function position(mark, item, name) {
    const paper = image.getBoundingClientRect();
    const b = mark.getBoundingClientRect();
    const actual = [b.left, b.top, b.right, b.bottom];
    for (const [i, n] of rect(item).entries()) {
      const expected = i % 2 ? paper.top + n * paper.height/frame.height :
        paper.left + n * paper.width/frame.width;
      verify(Math.abs(actual[i] - expected) < .15, name + " coordinate " + i);
    }
  }
  function visible(el, region, name) {
    const box = el.getBoundingClientRect(), area = region.getBoundingClientRect();
    if (box.height <= area.height - 4)
      verify(box.top >= area.top - 1 && box.bottom <= area.bottom + 1, name + " outside vertical view");
    if (box.width <= area.width - 4)
      verify(box.left >= area.left - 1 && box.right <= area.right + 1, name + " outside horizontal view");
  }
  const values = {
    fields:page.fields, issues:page.issues,
    text:page.lines.flatMap(line => [line, ...line.words]),
    tables:page.tables.flatMap(table => [...table.cells].sort((a,b) => a.row-b.row || a.column-b.column))
  };
  let positions = 0, checks = 0;
  for (const [key, records] of Object.entries(values)) {
    get(key+"Tab").click();
    const buttons = get(key).querySelectorAll(".choice");
    const marks = Array.from(get("marks").querySelectorAll(".mark:not(.linked)"));
    verify(buttons.length === records.length, key + " count");
    verify(marks.length === records.filter(rect).length, key + " mark count");
    if (!records.length) {
      verify(get("inspection").hidden && get(key).querySelector(".empty"), "Missing empty state");
      continue;
    }
    for (const mark of marks) {
      const index = Number(mark.dataset.index);
      position(mark, records[index], key + " " + index);
      positions++;
    }
    // All occurrences are checked in both directions, including duplicates and empty cells.
    for (const [i, item] of records.entries()) {
      const name = key + " " + i;
      const selected = marks.find(mark => Number(mark.dataset.index) === i);
      const button = buttons[i];
      button.click();
      verify(button.getAttribute("aria-pressed") === "true" &&
        get(key).querySelectorAll('[aria-pressed="true"]').length === 1, name + " pressed");
      verify(selected ? selected.classList.contains("selected") : !get("marks").querySelector(".selected"),
        name + " selection");
      visible(button, get("readings"), name);
      if (selected) {
        visible(selected, get("viewport"), name);
        verify(get("details").querySelector(".bounds").textContent === "[" + rect(item).join(", ") + "] px",
          name + " bounds");
      }
      if (item.label && key !== "tables") verify(button.textContent.includes(item.label[language]), name + " label");
      if (key === "issues" && !item.field_id && !item.cell_id && item.refs.length === 1) {
        const n = item.refs[0][0] + 1;
        verify(button.querySelector(".label").textContent === (language === "bn" ? "লাইন " : "Line ") + n,
          name + " line context");
      }
      if (item.text) {
        verify(get("details").querySelector(".observed .raw").textContent === item.text, name + " raw");
        if (!item.words) verify(button.querySelector(".raw").textContent === item.text, name + " reading");
      }
      if (item.score != null)
        verify(get("details").querySelector(".score").textContent === String(item.score), name + " score");
      else verify(!get("details").querySelector(".score"), name + " assigned a score");
      if (item.normalized != null)
        verify(get("details").querySelector(".normalized .raw").textContent === item.normalized, name + " normalization");
      if (key === "tables") {
        const td = button.parentElement;
        verify(td.tagName === "TD" && td.rowSpan === item.row_span && td.colSpan === item.column_span &&
          td.parentElement.rowIndex === item.row, name + " grid position");
        if (item.status === "empty") verify(button.querySelector(".absent"), name + " omitted empty");
      }
      if (item.refs) {
        const anchors = get("details").querySelectorAll(".anchors .jump");
        verify(anchors.length === (item.anchor_refs?.length || 0), name + " label word count");
        for (const [n, [line, word]] of (item.anchor_refs || []).entries())
          verify(anchors[n].textContent === page.lines[line].words[word].text, name + " label word");
        const linked = get("marks").querySelectorAll(".linked");
        verify(linked.length === item.refs.length, name + " reference count");
        for (const [n, [line, word]] of item.refs.entries()) {
          const b = linked[n].getBoundingClientRect(), ref = rect(page.lines[line].words[word]);
          const now = image.getBoundingClientRect();
          const xy = [b.left-now.left,b.top-now.top,b.right-now.left,b.bottom-now.top];
          verify(xy.every((n,k) => Math.abs(n - ref[k]*(k%2 ? now.height/frame.height : now.width/frame.width)) < .15),
            name + " linked geometry");
        }
      }
      const candidate = get("details").querySelector(".candidate");
      if (item.check?.status === "differs") {
        verify(candidate.querySelector(".raw").textContent === item.check.candidate.text, name + " suggestion");
        for (const [key, text] of [["observed",item.text],["candidate",item.check.candidate.text]]) {
          const diff = [...get("details").querySelectorAll("." + key + " mark")].map(m => m.textContent);
          verify(diff.join("") === item.check.indices.map(i => Array.from(text)[i]).join(""), name + " marks");
        }
        checks++;
      } else verify(!candidate, name + " unexpected suggestion");
    }
    for (const overlay of marks.reverse()) {
      overlay.click();
      verify(buttons[overlay.dataset.index].getAttribute("aria-pressed") === "true", key + " reverse link");
      if (key === "issues") {
        overlay.scrollIntoView({block:"nearest", inline:"nearest", behavior:"instant"});
        const b = overlay.getBoundingClientRect();
        const x = b.left+b.width/2, y = b.top+b.height/2;
        const top = document.elementFromPoint(x, y);
        verify(top?.matches(".mark.issue"), "Issue centre not on the page");
        top.dispatchEvent(new MouseEvent("click", {clientX:x, clientY:y, detail:1, bubbles:true}));
        verify(buttons[overlay.dataset.index].getAttribute("aria-pressed") === "true", "Issue centre mismatch");
      }
    }
  }
  return {positions, checks};
}

async function inspect(browser, file, width, height) {
  const ctx = await browser.newContext({viewport:{width,height}, offline:true, hasTouch:width <= 400});
  const errors = [], requests = [];
  ctx.on("request", req => requests.push(req.url()));
  const page = await ctx.newPage();
  page.setDefaultTimeout(4000);
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => {
    if (["warning","error"].includes(m.type())) errors.push(m.text().slice(0,200));
  });
  await page.goto(file);
  const by = id => page.locator("#" + id);
  const click = async el => width <= 400 ? el.tap() : el.click();
  const browse = async () => {
    if (await by("browse").isVisible()) await click(by("browse"));
  };
  const selected = () => page.locator('.choice[aria-pressed="true"]').getAttribute("data-index");
  const focused = () => page.evaluate(() => document.activeElement.id || document.activeElement.dataset.index);
  const docs = await by("pack").evaluate(el => JSON.parse(el.textContent).documents.map(d => ({
    pages:d.pages.length, title:d.title
  })));
  await page.keyboard.press("Tab");
  assert.equal(await focused(), "allIssues");
  await page.keyboard.press("Tab");
  assert.equal(await focused(), "language");
  await click(by("keys"));
  assert.equal(await by("info").isVisible(), true);
  await page.keyboard.press("Escape");
  assert.equal(await focused(), "keys");
  await click(by("about"));
  assert.match(await by("infoBody").textContent(), /scripted/);
  await click(by("dismiss"));
  const [optedIn, discrepancy, numericErrors] = await by("pack").evaluate(el => {
    const pack = JSON.parse(el.textContent);
    return [!!pack.amount_method, pack.documents.some(d => d.pages.some(p =>
      p.issues.some(issue => issue.code === "amount_difference"))), pack.metrics.numeric_errors];
  });
  const clean = numericErrors === 0;
  assert.ok(clean || numericErrors === 8);
  assert.equal(discrepancy, optedIn && !clean);
  if (optedIn && discrepancy) {
    assert.equal(await by("title").textContent(), "Payment receipt");
    assert.equal(await page.locator(".numberRead .raw").textContent(), "২৮০.০০");
    assert.equal(await page.locator(".suggestedNumber .raw").textContent(), "২৩০.০০");
    const crop = page.locator("#details .enlarge");
    for (const version of ["copy", "source"]) {
      await click(by(version));
      await crop.focus();
      if (version === "copy") await page.keyboard.press("Enter");
      else await click(crop);
      await page.locator("#infoBody canvas[data-ready]").waitFor();
      assert.equal(await page.locator("#infoBody .suggestedNumber .raw").textContent(), "২৩০.০০");
      assert.equal(await page.locator("#infoBody .numberRead .raw").textContent(), "২৮০.০০");
      await page.keyboard.press("Escape");
      assert.equal(await crop.evaluate(el => el === document.activeElement), true);
    }
    await click(by("copy"));
  }
  await page.keyboard.press("/");
  await by("find").fill("no such document");
  assert.equal(await by("noMatches").isVisible(), true);
  await click(by("clear"));
  assert.equal(await focused(), "find");
  await by("find").fill(docs[0].title.bn.normalize("NFD"));
  await page.keyboard.press("Enter");
  assert.equal(await by("drawer").isVisible(), false);
  await page.keyboard.press("/");
  await by("find").fill("");
  if (await by("results").isVisible()) {
    await click(by("results"));
    assert.match(await by("infoBody").textContent(), /Silent numeric errors/);
    await page.keyboard.press("Escape");
  }
  if (await by("drawer").isVisible()) await page.keyboard.press("Escape");
  let positions = 0, checks = 0, amounts = 0;
  for (const [documentIndex, doc] of docs.entries()) {
    await browse();
    await click(page.locator(".doc").nth(documentIndex));
    for (let pageIndex = 0; pageIndex < doc.pages; pageIndex++) {
      if (pageIndex) await click(by("nextPage"));
      for (const lang of ["en","bn"]) {
        assert.equal(await page.locator("html").getAttribute("lang"), lang);
        for (const version of ["copy","source"]) {
          await click(by(version));
          const result = await page.evaluate(checkPage, {documentIndex,pageIndex});
          positions += result.positions;
          checks += result.checks;
          if (optedIn) amounts += await page.evaluate(inspectAmounts, {documentIndex,pageIndex});
        }
        await click(by("language"));
      }
    }
  }
  await browse();
  await click(page.locator(".doc").first());
  await click(by("copy"));
  await click(by("fieldsTab"));
  await click(page.locator(".choice.field").nth(1));
  assert.equal(await selected(), "1");
  await page.keyboard.press("ArrowRight");
  assert.equal(await selected(), "2");
  await page.keyboard.press("Home");
  assert.equal(await selected(), "0");
  await click(by("zoomIn"));
  const zoom = await by("percent").textContent();
  await click(by("language"));
  assert.equal(await by("percent").textContent(), zoom);
  await click(by("language"));
  await click(by("fit"));
  await page.keyboard.press("b");
  assert.equal(await by("marks").isVisible(), false);
  await page.keyboard.press("b");
  await click(page.locator(".mark.field").nth(2));
  assert.equal(await selected(), "2");
  await click(by("fieldsTab"));
  await page.keyboard.press("ArrowRight");
  assert.equal(await focused(), "tablesTab");
  await click(page.locator(".mark.cell").nth(2));
  assert.equal(await selected(), "2");
  const invoice = await by("pack").evaluate(el =>
    JSON.parse(el.textContent).documents[0].pages[0].lines[6].words[0]);
  if (invoice.check?.status === "differs") {
    await click(by("issuesTab"));
    await click(page.locator(".wordComparison .jump").first());
    assert.equal(await page.locator(".candidate .raw").textContent(), "০০৪৭২");
    assert.equal(invoice.text, "০০৮৭২");
  } else {
    await click(by("fieldsTab"));
    await click(page.locator(".related .jump").first());
    assert.equal(await page.locator(".candidate").count(), 0);
  }
  assert.equal(await by("textTab").getAttribute("aria-selected"), "true");
  assert.equal(await page.locator(".observed .raw").textContent(), invoice.text);
  const word = page.locator('.word[aria-pressed="true"]');
  const ax = await ctx.newCDPSession(page);
  for (const lang of ["en", "bn"]) {
    const tree = await ax.send("Accessibility.getFullAXTree");
    const node = tree.nodes.find(n => n.role.value === "button" && n.name?.value === invoice.text);
    assert.ok(node);
    assert.equal(node.description.value, await word.getAttribute("aria-description"));
    assert.match(node.description.value, lang === "en" ? /Line 7, word 1/ : /লাইন 7/);
    await click(by("language"));
  }
  await ax.detach();
  await click(page.locator(".mark.word").first());
  assert.equal(await page.locator(".observed .raw").textContent(), "SHALUK");
  await page.keyboard.press("v");
  assert.equal(await by("source").getAttribute("aria-pressed"), "true");
  assert.equal(await focused(), await selected());
  await browse();
  await click(page.locator(".thumb").nth(1));
  assert.equal(await by("pageCount").textContent(), "2 / 2");
  await click(by("previousPage"));
  assert.equal(await by("pageCount").textContent(), "1 / 2");
  // Native keyboard cancellation and touch activation complement the shared
  // DOM checks of every occurrence, including the two owners of the joined word.
  await page.keyboard.press("/");
  await by("find").fill("");
  await page.keyboard.press("i");
  assert.equal(await by("find").inputValue(), "i");
  assert.equal(await by("info").isVisible(), false);
  await by("find").fill("unmatched title");
  if (await by("drawer").isVisible()) {
    await click(by("closeLibrary"));
    // The native close event restores both the drawer contents and focus.
    await page.locator("main > #library").waitFor({state:"attached"});
    assert.equal(await focused(), "browse");
  }
  const start = await selected();
  await by("allIssues").focus();
  await page.keyboard.press("i");
  assert.equal(await by("info").isVisible(), true);
  await page.keyboard.press("Escape");
  assert.equal(await focused(), "allIssues");
  assert.equal(await selected(), start);
  assert.equal(await by("find").inputValue(), "unmatched title");
  assert.equal(await by("pageCount").textContent(), "1 / 2");
  await click(by("allIssues"));
  const links = page.locator("#infoBody .issueLink");
  assert.equal(await links.count(), clean ? 0 : optedIn ? 9 : 8);
  if (clean) await click(by("dismiss"));
  else {
    await click(links.last());
    assert.equal(await by("find").inputValue(), "");
    assert.equal(await focused(), "4");
    assert.equal(await selected(), "4");
    await page.keyboard.press("i");
    assert.equal(await links.last().getAttribute("aria-current"), "true");
    await page.keyboard.press("Home");
    await page.keyboard.press("Enter");
    assert.equal(await focused(), "0");
    assert.equal(await selected(), "0");
    assert.equal(await by("title").textContent(), docs[0].title.en);
  }
  const visits = await page.evaluate(inspectIssues);
  assert.equal(visits, clean ? 0 : optedIn ? 36 : 32);
  if (width > 1080) {
    await by("find").focus();
    for (const [n, id] of [[1080, "browse"], [1081, "find"]]) {
      await page.setViewportSize({width:n,height});
      await page.waitForFunction(id => document.activeElement.id === id, id, {timeout:2000});
    }
  }
  assert.deepEqual(await page.evaluate(() => [sessionStorage.length, localStorage.length, document.cookie]), [0,0,""]);
  assert.deepEqual(requests, [file]);
  assert.deepEqual(errors, []);
  assert.equal(positions, clean ? 1548 : optedIn ? 1580 : 1576);
  assert.equal(checks, clean ? 0 : 12);
  assert.equal(amounts, optedIn ? 88 : 0);
  console.log(width + " × " + height + " · " + positions + " placements, " + checks + " marked suggestions, " +
    (optedIn ? amounts + " numeric crops, " : "") + visits + " issue jumps, keyboard and privacy passed.");
  await ctx.close();
}

async function main(path) {
  const file = pathToFileURL(path).href;
  const browser = await chromium.launch();
  try {
    for (const [w,h] of [[1440,900], [761,620], [390,844], [320,568]]) await inspect(browser,file,w,h);
    const page = await browser.newPage({offline:true, javaScriptEnabled:false, viewport:{width:320,height:568}});
    await page.goto(file);
    assert.equal(await page.locator("button:visible").count(), 0);
    assert.equal(await page.locator("noscript p:visible").count(), 2);
  } finally {
    await browser.close();
  }
}
main(process.argv[2]).catch(e => { console.error(e); process.exitCode = 1; });
