// Optional regression checks. Run against a built local file, with Playwright installed.
"use strict";
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

// Check what the browser exposes to assistive technology, including repeated words.
async function checkReadingPositions(page, choose, keys) {
  const session = await page.context().newCDPSession(page);
  let count = 0;
  for (const key of keys) {
    await choose(key);
    const {trials,lines,kind} = await page.evaluate(key => {
      const s = JSON.parse(document.getElementById("data").textContent).find(s => s.key === key);
      return {trials:s.trials, lines:s.lines?.map(row => row.map(word => word.text)), kind:s.run.kind};
    },key);
    const runs = trials ? [["base",false],["base",true],["v1",false],["v1",true]] :
      [[null,false],[null,true]];
    for (const [run,bn] of runs) {
      if (run && !bn) await page.locator("#"+run+"Run").click();
      const readings = trials ? trials[run].outputs.map(text => [text]) : lines;
      const {nodes} = await session.send("Accessibility.getFullAXTree");
      const buttons = new Map();
      for (const node of nodes) {
        if (node.role.value !== "button") continue;
        const id = node.properties?.find(p => p.name === "describedby")?.value.value;
        if (id?.startsWith("reading-position-")) buttons.set(id,node);
      }
      assert.equal(buttons.size,readings.flat().length);
      let pos = 0;
      for (const [i,line] of readings.entries()) {
        for (const [j,word] of line.entries()) {
          const node = buttons.get("reading-position-"+pos++);
          assert.equal(node.name.value,word);
          const archived = kind !== "script";
          const row = bn ? (archived ? "পুনর্গঠিত লাইন " : "লাইন ") :
            (archived ? "Reconstructed row " : "Line ");
          const expected = trials ? (bn ? "পাঠানো অংশ " : "Input crop ")+(i+1) :
            row+(i+1)+(bn ? ", "+line.length+"টি শব্দের মধ্যে "+(j+1)+" নম্বর শব্দ" :
              ", word "+(j+1)+" of "+line.length);
          assert.equal(node.description.value,expected);
          count++;
        }
      }
      await page.locator("#language").click();
    }
  }
  await session.detach();
  assert.equal(count,546);
  console.log(count+" reading names and descriptions checked in the accessibility tree");
}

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
      if (window.delay) return new Promise((resolve, reject) => {
        window.rejectCopy = reject;
        window.finishCopy = resolve;
      });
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
  const keys = await p.locator('.item:not([data-kind="text"])').evaluateAll(entries => entries.map(e => e.dataset.key));
  assert.deepEqual(keys,["bookshop","notice","workshop","bangla","english","mixed","rotated","faded","dense","form"]);
  assert.equal(await pressed(),"18");
  // The Python geometry test binds each correction to its source pixels.
  const noticeRise = await p.evaluate(() => JSON.parse(document.getElementById("data").textContent)
    .find(x => x.key === "notice").transform.rise);
  assert.ok([36,37].includes(noticeRise));
  const sourceOverlap = noticeRise === 36 ? /Original box IoU\s+0\.871/ : /Original box IoU\s+0\.931/;
  let positions = 0, differences = 0;
  for (const key of keys) {
    await choose(key);
    assert.deepEqual(await el("localOption").evaluate(o => [o.disabled, o.hidden]), [key !== "notice", key !== "notice"]);
    if (key === "notice") {
      assert.equal(await el("original").getAttribute("aria-pressed"),"true");
      assert.match(await el("metrics").innerText(), sourceOverlap);
    }
    if (key === "workshop") {
      assert.equal(await el("original").innerText(),"Colour");
      assert.equal(await el("original").getAttribute("aria-pressed"),"true");
      assert.equal(await pressed(),"5");
      await p.keyboard.press("v");
      assert.equal(await el("copy").getAttribute("aria-pressed"),"true");
      assert.equal(await pressed(),"5");
      await p.keyboard.press("v");
      assert.equal(await el("original").getAttribute("aria-pressed"),"true");
      const facts = await el("details").textContent();
      for (const label of ["Colour conversion","png-white-v1","original-v1","contrast-v1","white paper"]) {
        assert.ok(facts.includes(label));
      }
    } else assert.equal(await el("original").innerText(),"Original");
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
  assert.equal(positions,868);
  assert.equal(differences,13);
  const scope = async kind => {
    if (drawer) await el("browse").click();
    await p.locator('[data-scope="'+kind+'"]').click();
    if (drawer) await el("dismiss").click();
  };
  await scope("text");
  const trials = await p.evaluate(() => JSON.parse(document.getElementById("data").textContent)
    .filter(page => page.trials).map(({key,trials,crops}) => ({key,trials,crops})));
  assert.equal(trials.length,6);
  assert.equal(await el("sampleCount").textContent(),"6");
  let bandCount = 0;
  const cropVisible = () => p.evaluate(() => {
    const token = document.querySelector('.token[aria-pressed="true"]').getBoundingClientRect();
    const rows = document.getElementById("rows").getBoundingClientRect();
    return token.height > 0 && token.top >= Math.max(0,rows.top)-.5 &&
      token.bottom <= Math.min(window.innerHeight,rows.bottom)+.5;
  });
  for (const {key,trials:runs,crops} of trials) {
    await choose(key);
    assert.ok(await cropVisible(),key+" initial crop");
    assert.ok(await el("evidence").isHidden());
    assert.equal(await el("metrics").textContent(),"");
    assert.equal(await el("comparison").textContent(),"");
    assert.deepEqual(await el("overlay").evaluate(o => [...o.options].filter(x=>!x.disabled && !x.hidden)
      .map(x=>x.textContent)), ["Selected input crop","All input crops","Hide crops"]);
    await el("overlay").selectOption("reported");
    for (const mode of ["original","copy"]) {
      await el(mode).click();
      const positionsOk = await p.evaluate(async ({mode,crops}) => {
        const image = document.getElementById("page");
        await image.decode();
        const box = image.getBoundingClientRect();
        const bands = [...document.querySelectorAll(".cropMark")];
        return bands.length === crops.length && bands.every((marker,i) => {
          const r = marker.getBoundingClientRect();
          return marker.title === "Input crop "+(i+1) && [r.left,r.top,r.right,r.bottom].every((v,k) => {
            const t = crops[i][mode][k];
            return Math.abs(v - (k%2 ? box.top+box.height*t/image.naturalHeight :
              box.left+box.width*t/image.naturalWidth)) < 0.2;
          });
        });
      },{mode,crops});
      assert.ok(positionsOk);
      bandCount += crops.length;
    }
    const last = String(crops.length-1);
    await p.locator(".cropMark").last().click();
    assert.equal(await pressed(),last);
    assert.ok(await cropVisible(),key+" last crop");
    await p.locator(".token").nth(1).click();
    assert.equal(await p.locator(".cropMark.selected").getAttribute("data-index"),"1");
    await el("original").click();
    await el("larger").click();
    const zoom = await el("zoomValue").innerText();
    for (const id of ["base","v1"]) {
      const run = runs[id];
      await el(id+"Run").click();
      assert.equal(await pressed(),"1");
      assert.equal(await el("original").getAttribute("aria-pressed"),"true");
      assert.equal(await el("zoomValue").innerText(),zoom);
      assert.equal(await el("whole").textContent(), run.whole);
      assert.deepEqual(await p.locator(".token").allTextContents(),run.outputs);
      assert.deepEqual(await p.locator(".cropReference span:last-child").allTextContents(),crops.map(x=>x.expected));
      assert.equal(await p.locator(".different").count(),id==="v1" && key==="mixed-birds" ? 4 : 0);
      await el("copyWhole").click();
      await el("clipboard").click();
      assert.deepEqual(await p.evaluate(() => window.writes.slice(-2)),[run.whole,run.outputs.join("\n")]);
      await el("detailsTab").click();
      assert.ok((await el("details").textContent()).includes(run.revision));
      await el("transcriptTab").click();
      for (const i of [...crops.keys(),1]) {
        await p.locator(".cropMark").nth(i).evaluate(mark => mark.click());
        assert.ok(await cropVisible(),key+" "+id+" crop "+i);
      }
    }
  }
  assert.equal(bandCount,56);
  await choose("mixed-birds");
  await p.evaluate(() => {window.delay = true;});
  await el("clipboard").click();
  await el("v1Run").click();
  await p.evaluate(() => {window.delay = false; window.rejectCopy(new Error("Denied"));});
  assert.ok(await el("manual").isHidden());
  await p.evaluate(() => { window.deny = true; });
  for (const id of ["copyWhole","clipboard"]) {
    await el(id).click();
    await el("manual").waitFor();
    const run = trials.find(x=>x.key==="mixed-birds").trials.v1;
    assert.equal(await el("plain").inputValue(),id==="copyWhole" ? run.whole : run.outputs.join("\n"));
    await p.keyboard.press("Escape");
    await p.waitForFunction(() => !document.getElementById("plain").value);
  }
  await p.evaluate(() => { window.deny = false; });
  // A temporary in-memory example checks literal preservation, including
  // whitespace and combining marks that the archived samples lack.
  if (!drawer) {
    const sampleText = "  বাংলা   ১২৩  \nA\u0301  <b>literal</b> ";
    await p.evaluate(value => {
      const original = state.page;
      const synthetic = structuredClone(original);
      synthetic.trials.base.whole = synthetic.trials.base.outputs[0] = value;
      openPage(synthetic);
    },sampleText);
    assert.equal(await el("whole").textContent(),sampleText);
    assert.equal(await p.locator(".token").first().textContent(),sampleText);
    assert.equal(await p.locator("#whole b, .token b").count(),0);
    assert.equal(await el("whole").evaluate(t=>getComputedStyle(t).whiteSpace),"pre-wrap");
    await el("copyWhole").click();
    assert.equal(await p.evaluate(() => window.writes.at(-1)), sampleText);
    await choose("mixed-birds");
  }
  await p.keyboard.press("/");
  await el("filter").fill("Sparrow 21");
  assert.equal(await el("sampleCount").textContent(),"1");
  if (drawer) await el("dismiss").click();
  await el("baseRun").click();
  assert.equal(await el("title").innerText(),"Bird count");
  await p.keyboard.press("/");
  await el("filter").fill("no matching test crop");
  assert.equal(await el("whole").textContent(),"");
  assert.equal(await el("marks").textContent(),"");
  await el("filter").fill("");
  if (drawer) await el("dismiss").click();
  await scope("words");
  assert.equal(await el("sampleCount").textContent(),"10");
  assert.equal(await el("whole").textContent(),"");
  assert.ok(await el("trial").isHidden());
  await scope("all");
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
    assert.match(await el("metrics").innerText(), mode === "copy" ? /Copy box IoU\s+1\.000/ : sourceOverlap);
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
  if (!drawer) {
    await el("filter").focus();
    await p.setViewportSize({width:1000,height});
    await p.waitForFunction(() => document.activeElement.id === "browse");
    await p.setViewportSize({width,height});
    await p.waitForFunction(() => document.activeElement.id === "filter");
    await p.setViewportSize({width:1000,height});
    await el("browse").click();
    await el("dismiss").focus();
    await p.setViewportSize({width,height});
    await p.waitForFunction(() => document.activeElement.id === "filter");
  }
  await p.evaluate(() => {window.deny = false;});
  const proof = await p.evaluate(readFileSync(join(__dirname,"check-languages.js"),"utf8"));
  assert.deepEqual(proof, {pages:16, selections:273});
  if (!drawer) await checkReadingPositions(p,choose,[...keys,...trials.map(t => t.key)]);
  await choose("notice");
  await el("overlay").selectOption("local");
  await p.keyboard.press("b");
  await el("language").press("Enter");
  assert.equal(await focused(), "language");
  await p.keyboard.press("b");
  assert.equal(await el("overlay").inputValue(), "local");
  assert.equal(await p.locator(".localBox").count(), 42);
  await el("shortcuts").click();
  assert.equal(await el("helpTitle").innerText(), "কিবোর্ড শর্টকাট");
  await p.keyboard.press("Escape");
  await choose("mixed-birds");
  await el("v1Run").click();
  await el("copyWhole").click();
  assert.equal(await el("notice").textContent(), "পুরো পাতার ফল কপি হয়েছে");
  await p.evaluate(() => {window.deny = true;});
  await el("clipboard").click();
  await el("manual").waitFor();
  assert.equal(await el("manualTitle").innerText(), "অংশগুলোর প্রতিলিপি কপি করুন");
  assert.equal(await el("plain").inputValue(), trials.find(x=>x.key==="mixed-birds").trials.v1.outputs.join("\n"));
  await p.keyboard.press("Escape");
  await p.waitForFunction(() => !document.getElementById("plain").value);
  for (const ok of [true,false]) {
    await p.evaluate(() => {window.delay = true;});
    await el("clipboard").click();
    await el("language").click();
    await p.evaluate(ok => {
      if (ok) window.finishCopy();
      else window.rejectCopy(new Error("Denied"));
    },ok);
    assert.equal(await el("notice").textContent(),"");
    assert.ok(await el("manual").isHidden());
  }
  await p.evaluate(() => {window.delay = window.deny = false;});
  // Preserve raw values even when a reading looks exactly like an interface label.
  const raw = "  বাংলা  ১২৩\nA\u0301  {0}  <em>raw</em> ";
  await p.evaluate(raw => {
    const sample = state.page;
    sample.trials.v1.whole = raw;
    sample.trials.v1.outputs[0] = "Reference";
    sample.crops[0].expected = "Original";
  }, raw);
  for (let i=0; i<2; i++) {
    await el("language").click();
    assert.equal(await el("whole").textContent(),raw);
    assert.equal(await p.locator(".token").first().textContent(),"Reference");
    assert.equal(await p.locator(".cropReference span:last-child").first().textContent(),"Original");
    assert.equal(await p.locator("#whole em").count(),0);
    await el("copyWhole").click();
    assert.equal(await p.evaluate(() => window.writes.at(-1)),raw);
  }
  assert.deepEqual(requests,[url]);
  assert.deepEqual(errors,[]);
  assert.deepEqual(await ctx.cookies(),[]);
  assert.deepEqual(await p.evaluate(async () =>
    [localStorage.length,sessionStorage.length,(await indexedDB.databases()).length]), [0,0,0]);
  await ctx.close();
  console.log(width+"×"+height+": "+positions+" word boxes, 84 local regions, 56 input crops, "+differences+" differences, 273 bilingual selections, controls and offline checks passed");
}

(async () => {
  if (process.argv.length !== 3) throw new Error("Usage: node ui/check.cjs FILE.html");
  const browser = await chromium.launch({headless:true});
  try {
    const url = pathToFileURL(process.argv[2]).href;
    for (const [w,h] of [[1440,900],[761,620],[390,844],[320,568]]) {
      await check(browser,url,w,h);
    }
    const ctx = await browser.newContext({offline:true,javaScriptEnabled:false,viewport:{width:320,height:568}});
    const page = await ctx.newPage();
    await page.goto(url);
    assert.equal(await page.locator("main").isVisible(),false);
    const warning = page.locator("#jsRequired");
    assert.match(await warning.innerText(),/Enable JavaScript/);
    assert.match(await warning.locator('[lang="bn"]').innerText(),/জাভাস্ক্রিপ্ট/);
    const box = await warning.boundingBox();
    assert.ok(box && box.x >= 0 && box.y >= 0 && box.x+box.width <= 320 && box.y+box.height <= 568);
    await ctx.close();
    console.log("Bilingual warning with scripts disabled passed");
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
