"use strict";

// One in-memory selection. Never index by text because the same word can recur.
const $ = id => document.getElementById(id);
const examples = JSON.parse($("data").textContent);
const narrow = matchMedia("(max-width: 1100px)");
const controls = ["smaller", "larger", "zoomValue", "fit", "overlay", "original", "copy", "clipboard"];
const layerNames = {selected:"Selected", reported:"Reported", reference:"Reference", both:"Both", local:"Regions", off:"Hidden"};
const state = {page:null, items:[], index:0, mode:"copy", zoom:null, lastLayer:"selected",
  trial:null, scope:"all", clipboard:0};
const bp = n => String(n).padStart(2, "0");
let noticeTimer;

function node(tag, name = "", text = "") {
  const element = document.createElement(tag);
  if (name) element.className = name;
  if (text !== "") element.textContent = text;
  return element;
}

function token(tag, name, text) {
  const element = node(tag, name, text);
  element.lang = /[\u0980-\u09ff]/.test(text) ? "bn" : "en";
  return element;
}

function fact(label, value, mono = false) {
  const entry = node("div", mono ? "fact mono" : "fact");
  entry.append(node("span","",label), node("span","",value));
  return entry;
}

function note(message) {
  clearTimeout(noticeTimer);
  $("notice").textContent = message;
  if (message) noticeTimer = setTimeout(() => note(""), 3000);
}

function drawer(open, search = false) {
  const wasOpen = $("samples").classList.contains("open");
  const modal = open && narrow.matches;
  $("samples").classList.toggle("open", modal);
  $("browse").setAttribute("aria-expanded", String(modal));
  document.querySelector(".shade").hidden = !modal;
  for (const area of [document.querySelector("header"), $("workspace"), $("inspection")]) {
    area.inert = modal;
  }
  if (search || modal) $("filter").focus();
  else if (narrow.matches && wasOpen) $("browse").focus();
}
$("browse").onclick = () => drawer(true);
$("dismiss").onclick = document.querySelector(".shade").onclick = () => drawer(false);
// A breakpoint can hide the currently focused control before the
// matchMedia event. Track keyboard focus across that layout change.
let lastFocus;
document.addEventListener("focusin", e => { lastFocus = e.target; });
narrow.addEventListener("change", () => {
  const prior = document.activeElement === document.body ? lastFocus : document.activeElement;
  drawer(false);
  if (narrow.matches && $("samples").contains(prior)) $("browse").focus();
  else if (!narrow.matches && (prior === $("browse") || prior === $("dismiss"))) $("filter").focus();
});

function updateList() {
  const active = state.page?.key;
  for (const entry of $("list").querySelectorAll(".item")) {
    entry.setAttribute("aria-current", String(entry.dataset.key === active));
  }
}

function clearSearch() {
  $("filter").value = "";
  setScope("all");
  if (narrow.matches) {
    drawer(false);
    $("browse").focus();
  } else $("filter").focus();
}

function setScope(scope) {
  state.scope = scope;
  for (const button of $("scope").children) {
    button.setAttribute("aria-pressed", String(button.dataset.scope === scope));
  }
  filterSamples();
}
for (const button of $("scope").children) {
  button.onclick = () => setScope(button.dataset.scope);
}

function searchable(page) {
  const terms = [page.title, page.language, page.run.kind];
  if (page.trials) {
    for (const run of Object.values(page.trials)) {
      terms.push(run.title, run.model, run.whole, ...run.outputs);
    }
    terms.push(...page.crops.map(crop => crop.expected));
  } else {
    terms.push(page.run.model, ...page.lines.flatMap(line => line.map(word => word.text)));
  }
  return terms.join(" ").normalize().toLowerCase();
}

function filterSamples() {
  const query = $("filter").value.trim().normalize().toLowerCase();
  const found = examples.filter(p => (state.scope === "all" ||
    state.scope === (p.trials ? "text" : "words")) && searchable(p).includes(query));
  $("sampleCount").textContent = found.length;
  $("list").replaceChildren();
  for (const [kind, heading] of [["script","Scripted demos"],["printed","Printed trials"],["scans","Scan trials"],["text","Text-only trials"]]) {
    const group = found.filter(p => p.run.kind === kind);
    if (!group.length) continue;
    $("list").append(node("h3", "", heading));
    for (const page of group) {
      const entry = node("button", "item");
      entry.dataset.key = page.key;
      entry.dataset.kind = kind;
      const thumb = node("img");
      thumb.alt = "";
      thumb.src = "data:image/png;base64," + page.original.image;
      const caption = node("span");
      caption.append(node("b", "", page.title), node("small", "", page.language));
      entry.append(thumb, caption);
      entry.onclick = () => {
        if (page !== state.page) openPage(page);
        if (narrow.matches) drawer(false);
      };
      $("list").append(entry);
    }
  }
  if (!found.length) {
    const no = node("p","noresults","No matching samples.");
    const reset = node("button","","Clear search");
    reset.onclick = clearSearch;
    no.append(reset);
    $("list").append(no);
  }
  if (!found.includes(state.page)) openPage(found[0] || null);
  else updateList();
  $("list").scrollTop = 0;
  const current = $("list").querySelector('[aria-current="true"]');
  if (current) current.scrollIntoView({block:"nearest"});
}
$("filter").oninput = filterSamples;
$("clear").onclick = clearSearch;

function tab(showInfo, focus = false) {
  const blank = !state.page;
  for (const id of ["details", "transcript"]) {
    const active = showInfo === (id === "details");
    const button = $(id + "Tab");
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
    button.disabled = blank;
    $(id).hidden = blank || !active;
    if (active && focus && !blank) button.focus();
  }
  if (!blank && !showInfo) revealToken();
}
$("transcriptTab").onclick = () => tab(false);
$("detailsTab").onclick = () => tab(true);

function renderInfo(page) {
  const job = page.run;
  const demo = job.kind === "script";
  const scanned = job.kind === "scans";
  const section = (title, fields, summary) => {
    const block = node("section", "facts");
    block.append(node("h3", "", title), ...fields.map(([name, value]) => fact(name, value)), node("p", "", summary));
    $("details").append(block);
  };
  const size = part => page[part].size.join(" × ") + " px";
  if (page.trials) {
    const model = page.trials[state.trial];
    section("Text-only trial", [["Sample",page.title],["Language",page.language],["Run",model.title],
      ["Model",model.model],["Revision",model.revision]],
      "A frozen OCR evaluation on a synthetic page. The two runs used the same images. This view replays saved text without running a model.");
    section("Inputs", [["Original",size("original")],["Reading copy",size("copy")],
      ["Clockwise turn",page.angle+"°"],["Input crops",page.crops.length]],
      "The whole page result came from a single reading copy. Each crop result came from a separate image of one line. Highlights show the complete input crop, including its margins. Neither model supplied word positions or confidence.");
    const count = model.outputs.filter((v,i) => v !== page.crops[i].expected).length;
    section("Literal comparison", [["Different crop results",count + " of " + page.crops.length]],
      "Results and references preserve spaces and digit scripts. This direct comparison is separate from the benchmark’s normalised scores.");
    return;
  }
  section("Source", [
    ["Sample",page.title],["Language",page.language],["Origin",demo ? "Scripted demo" : "Archived trial"],
    ["Input image",scanned || demo ? "Reading copy" : "Original"],
  ], demo
    ? "The image is synthetic. A local script supplies the text, positions and scores for each line. No model ran."
    : "An earlier direct model trial on a synthetic page. Transcript rows are reconstructed from the fixture. The original word order and spelling are preserved.");
  if (demo) {
    section("Lab exchange", [["Reader",job.reader],["Stand-in",job.model],["Script",job.version],
      ["Line crops", page.lines.length],["Model usage","Not applicable"]],
      "The script fixes each word score at " + state.items[0].score + ". This does not measure recognition accuracy.");
  } else {
    section("Recorded run", [["Model",job.model],["Elapsed",job.seconds + " s"],
      ["Input tokens",job.usage.input_tokens],["Output tokens",job.usage.output_tokens]],
      "The archive provides word scores only. The model’s confidence is uncalibrated. No credentials or live calls are used here.");
  }
  if (page.transform) {
    section("Scan preparation", [["Original",size("original")],["Reading copy",size("copy")],
      ["Preparation",page.version],["Vertical shift",page.transform.rise + " px across the page"],
      ["Local regions",page.regions.length]],
      "The reader adjusts contrast and moves each column to straighten the lines. The original box encloses the shifted area and can include extra paper. Blue regions come from the image detector. They have no assigned text.");
    const inspect = node("button","button regionAction","Show local regions");
    inspect.onclick = () => {
      $("overlay").value = "local";
      overlays();
      tab(false,true);
      revealMark();
    };
    $("details").lastElementChild.append(inspect);
  } else {
    section("Image geometry", [["Original",size("original")],["Reading copy",size("copy")],
      ["Preparation",page.version],["Clockwise turn",page.angle + "°"]],
      job.kind === "printed"
      ? "The trial used the original image. A greyscale reading copy was prepared later for this viewer."
      : "The reading copy adjusts contrast after the indicated rotation. Original coordinates undo that rotation.");
  }
  section("Word details", [["Words",state.items.length],["Coordinate origin","Top left"]],
    "Bounds are left, top, right, bottom in pixels, excluding the right and bottom edges. Box overlap is intersection over union with the reference on the visible image, separate from confidence.");
  if (!demo) {
    const differences = state.items.map((w, i) => i)
      .filter(i => state.items[i].text.normalize() !== state.items[i].expected.normalize());
    const list = node("section", "facts differences");
    list.append(node("h3", "", "Reference comparison"), node("p", "",
      differences.length ? "Select a difference to inspect the reading and its location." :
      "Every word matches the fixture text. Its position may still differ."));
    for (const i of differences) {
      const word = state.items[i];
      const item = node("button");
      item.append(node("span","number",bp(i+1)), token("span","",word.text), node("span","","→"),
        token("span","",word.expected));
      item.onclick = () => {
        tab(false);
        select(i,true,true);
      };
      list.append(item);
    }
    $("details").insertBefore(list, $("details").children[1]);
  }
}

function openPage(page) {
  const text = !!page?.trials;
  state.clipboard++;
  Object.assign(state, {page, index:0, items:[], trial:text ? "base" : null, zoom:null, mode:"copy"});
  note("");
  updateList();
  for (const id of ["details", "rows", "summary", "comparison", "metrics", "marks", "legend", "whole"]) {
    $(id).replaceChildren();
  }
  $("rows").scrollTop = $("details").scrollTop = 0;
  $("legend").hidden = true;
  $("empty").hidden = !!page;
  document.querySelector(".noWord").hidden = !!page;
  document.querySelector(".zoom").hidden = !page;
  $("viewport").hidden = $("dimensions").hidden = !page;
  for (const id of controls) $(id).disabled = !page;
  $("title").textContent = page?.title || "Samples";
  $("kind").textContent = "";
  $("dimensions").textContent = $("position").textContent = "";
  $("page").removeAttribute("src");
  $("page").alt = "";
  $("overlay").value = state.lastLayer = "selected";
  $("localOption").hidden = $("localOption").disabled = !page?.regions;
  for (const option of $("overlay").options) {
    if (["reference","both"].includes(option.value)) option.hidden = option.disabled = text;
    if (option.value === "selected") option.textContent = text ? "Selected input crop" : "Selected word";
    if (option.value === "reported") option.textContent = text ? "All input crops" : "All reported boxes";
    if (option.value === "off") option.textContent = text ? "Hide crops" : "Hide boxes";
  }
  $("trial").hidden = !text;
  $("evidence").hidden = text;
  $("transcript").classList.toggle("textOnly", text);
  $("overlay").setAttribute("aria-label", text ? "Input crop display" : "Box display");
  $("rows").setAttribute("aria-label", text ? "Crop results in reading order" : "Words in reading order");
  $("viewport").setAttribute("aria-label", text ? "Document image. Select input crops from the transcript." :
    "Document image. Use the transcript to select words.");
  $("clipboard").title = text ? "Copy crop transcript" : "Copy transcript";
  $("clipboard").setAttribute("aria-label",$("clipboard").title);
  $("layerName").textContent = layerNames.selected;
  tab(false);
  if (!page) return;

  populate();
  setVersion(page.initial || "copy");
  select(page.focus ?? 0, false);
}

function populate() {
  const page = state.page;
  const demo = page.run.kind === "script";
  const trial = page.trials?.[state.trial];
  for (const id of ["rows","summary","details","whole"]) $(id).replaceChildren();
  let lines;
  if (trial) {
    $("kind").textContent = "Text-only trial";
    for (const name of ["base","v1"]) {
      $(name+"Run").setAttribute("aria-pressed", String(state.trial === name));
    }
    $("whole").append(token("span","",trial.whole));
    $("summary").append(node("span","",page.crops.length+" line crops"));
    lines = page.crops.map((crop, i) => [{text:trial.outputs[i], expected:crop.expected, crop}]);
  } else {
    $("kind").textContent = demo ? "Scripted example" : "Archived trial";
    lines = page.lines;
    $("summary").append(node("span","",lines.flat().length + " words"),
      node("small","", demo ? "· " + lines.length + " lines" : "· Reconstructed rows"));
  }
  state.items = lines.flat();
  let index = 0;
  for (const [i, line] of lines.entries()) {
    const row = node("div","row");
    const number = node("span","number",bp(i+1));
    number.setAttribute("aria-hidden","true");
    const phrase = node("div","phrase");
    for (const word of line) {
      const pos = index++;
      const button = token("button","token",word.text);
      button.dataset.index = pos;
      button.onclick = () => select(pos, true);
      button.onpointerenter = () => highlight(pos, true);
      button.onpointerleave = () => highlight(pos, false);
      phrase.append(button);
      if (trial) {
        button.setAttribute("aria-label","Input crop "+(i+1)+", result "+word.text);
        const comparison = node("span", "cropReference");
        comparison.append(node("span","","Reference"),token("span","",word.expected));
        if (word.text !== word.expected) {
          comparison.classList.add("different");
          comparison.firstChild.textContent = "Different · Reference";
        }
        phrase.append(comparison);
      }
    }
    row.append(number, phrase);
    $("rows").append(row);
  }
  renderInfo(page);
}

for (const name of ["base","v1"]) {
  $(name+"Run").onclick = () => {
    if (!state.page?.trials || state.trial === name) return;
    state.clipboard++;
    state.trial = name;
    note("");
    populate();
    select(state.index,false);
  };
}

function highlight(index, on) {
  for (const item of document.querySelectorAll('[data-index="'+index+'"]')) {
    item.classList.toggle("highlight", on);
  }
}

function overlays() {
  for (const el of $("rows").querySelectorAll(".highlight")) el.classList.remove("highlight");
  const shown = $("overlay").value;
  const trial = !!state.trial;
  $("layerName").textContent = trial && shown === "reported" ? "Crops" : layerNames[shown];
  $("marks").replaceChildren();
  $("legend").replaceChildren();
  $("legend").hidden = !["both","reference","local"].includes(shown);
  if (!state.page || shown === "off") return;
  state.lastLayer = shown;
  const [width, height] = state.page[state.mode].size;
  const place = (mark, [x,y,r,b]) => Object.assign(mark.style,
    {left:100*x/width+"%",top:100*y/height+"%",width:100*(r-x)/width+"%",height:100*(b-y)/height+"%"});
  if (shown === "local") {
    $("legend").append(node("div","legendItem local","Local regions"));
    for (const bounds of state.page.regions) {
      const region = node("span","localBox");
      place(region,bounds[state.mode]);
      $("marks").append(region);
    }
  }
  const layers = shown === "both" ? ["reported","reference"] : [shown === "local" ? "selected" : shown];
  for (const type of layers) {
    const ref = type === "reference";
    $("legend").append(node("div",ref ? "legendItem ref" : "legendItem",
      trial ? "Input crops" : ref ? "Reference" : "Reported"));
    for (const [index, word] of state.items.entries()) {
      const mark = node("span", "mark" + (type === "selected" ? "" : " " + type));
      mark.dataset.index = index;
      if (trial) {
        mark.classList.add("cropMark");
        place(mark,word.crop[state.mode]);
        mark.title = "Input crop " + (index+1);
      } else {
        place(mark,word[ref ? "reference" : "box"][state.mode]);
        mark.title = ref ? "Reference · " + word.expected : "Reported · " + word.text;
      }
      mark.onpointerenter = () => highlight(index, true);
      mark.onpointerleave = () => highlight(index, false);
      mark.onclick = () => {
        tab(false);
        select(index,false);
      };
      mark.classList.toggle("selected",index === state.index);
      $("marks").append(mark);
    }
  }
}
$("overlay").onchange = () => {
  overlays();
  revealMark();
};

function revealToken() {
  const area = $("rows");
  const row = area.querySelector(".row.active");
  if (!row || $("transcript").hidden) return;
  const target = row.getBoundingClientRect();
  const view = area.getBoundingClientRect();
  if (target.top < view.top || target.bottom > view.bottom) {
    area.scrollTop += (target.top + target.bottom - view.top - view.bottom)/2;
  }
}

function revealMark() {
  if (!state.page || $("overlay").value === "off") return;
  const viewport = $("viewport");
  const target = $("marks").querySelector(".selected")?.getBoundingClientRect();
  if (!target) return;
  const view = viewport.getBoundingClientRect();
  if (target.left < view.left+6 || target.right > view.right-6) {
    viewport.scrollLeft += (target.left + target.right - view.left - view.right)/2;
  }
  if (target.top < view.top+6 || target.bottom > view.bottom-57) {
    viewport.scrollTop += (target.top + target.bottom - view.top - view.bottom + 57)/2;
  }
}

function setLimit(button, disabled, fallback) {
  if (disabled && button === document.activeElement) fallback.focus({preventScroll:true});
  button.disabled = disabled;
}

function evidence() {
  if (state.trial) return;
  const word = state.items[state.index];
  if (!word) return;
  const pair = $("comparison");
  pair.replaceChildren();
  for (const [label, value, marker] of [["Reported",word.text,""],["Reference",word.expected," ref"]]) {
    const item = node("div");
    item.append(node("div","legendItem"+marker,label), token("p","",value));
    pair.append(item);
  }
  const demo = state.page.run.kind === "script";
  const bounds = (name, boxes) => fact(name + " · " + state.mode,
    "[" + boxes[state.mode].join(", ") + "]", true);
  $("metrics").replaceChildren(
    fact(demo ? "Scripted score" : "Model confidence", word.score),
    fact(state.mode === "copy" ? "Copy box IoU" : "Original box IoU",
      (state.mode === "copy" ? word.iou : word.source_iou).toFixed(3)),
    bounds("Reported", word.box), bounds("Reference", word.reference));
  $("position").textContent = (state.index+1) + " / " + state.items.length;
  const active = $("rows").querySelector('[aria-pressed="true"]');
  if (active) {
    setLimit($("prev"), state.index === 0, active);
    setLimit($("next"), state.index === state.items.length-1, active);
  }
}

function select(index, pan, focus = false) {
  if (!state.page || index < 0 || index >= state.items.length) return;
  state.index = index;
  for (const token of $("rows").querySelectorAll(".token")) {
    const selected = Number(token.dataset.index) === index;
    token.setAttribute("aria-pressed", String(selected));
    token.tabIndex = selected ? 0 : -1;
    if (selected && focus) token.focus({preventScroll:true});
  }
  for (const row of $("rows").children) {
    row.classList.toggle("active", !!row.querySelector('[aria-pressed="true"]'));
  }
  for (const box of $("marks").children) {
    box.classList.toggle("selected", Number(box.dataset.index) === index);
  }
  evidence();
  revealToken();
  if (pan) revealMark();
}
$("prev").onclick = () => select(state.index-1,true);
$("next").onclick = () => select(state.index+1,true);

function sizePage() {
  if (!state.page) return;
  const [w,h] = state.page[state.mode].size;
  const frame = $("viewport");
  const padding = getComputedStyle($("surface"));
  const wide = frame.clientWidth - parseFloat(padding.paddingLeft) - parseFloat(padding.paddingRight);
  const high = frame.clientHeight - parseFloat(padding.paddingTop) - parseFloat(padding.paddingBottom);
  const fit = Math.max(0.05, Math.min(wide/w, high/h));
  const zoom = state.zoom ?? fit;
  $("sheet").style.width = w*zoom + "px";
  $("sheet").style.height = h*zoom + "px";
  $("zoomValue").textContent = Math.round(zoom*100) + "%";
  setLimit($("smaller"), zoom <= 0.1, $("zoomValue"));
  setLimit($("larger"), zoom >= 4, $("zoomValue"));
  $("fit").setAttribute("aria-pressed", String(state.zoom === null));
  if (state.zoom === null) frame.scrollTo(0,0);
  else revealMark();
  revealToken();
}

function setVersion(mode) {
  if (!state.page) return;
  state.mode = mode;
  const view = state.page[mode];
  $("original").setAttribute("aria-pressed", String(mode === "original"));
  $("copy").setAttribute("aria-pressed", String(mode === "copy"));
  $("page").src = "data:image/png;base64,"+view.image;
  $("page").alt = state.page.title + (mode === "copy" ? " reading copy" : " original");
  $("dimensions").textContent = view.size.join(" × ") + " px";
  overlays();
  evidence();
  sizePage();
}

function adjust(factor) {
  if (!state.page) return;
  const current = state.zoom ?? $("sheet").getBoundingClientRect().width / state.page[state.mode].size[0];
  state.zoom = Math.min(4, Math.max(0.1, current*factor));
  sizePage();
}
$("original").onclick = () => setVersion("original");
$("copy").onclick = () => setVersion("copy");
$("fit").onclick = () => {state.zoom = null; sizePage();};
$("zoomValue").onclick = () => {state.zoom = 1; sizePage();};
$("smaller").onclick = () => adjust(0.8);
$("larger").onclick = () => adjust(1.25);
new ResizeObserver(sizePage).observe($("viewport"));

async function copyResult(whole) {
  const sample = state.page;
  if (!sample) return;
  const trial = sample.trials?.[state.trial];
  const text = trial ? (whole ? trial.whole : trial.outputs.join("\n")) :
    sample.lines.map(row => row.map(w => w.text).join(" ")).join("\n");
  const ticket = ++state.clipboard;
  try {
    await navigator.clipboard.writeText(text);
    if (ticket === state.clipboard) note(whole ? "Whole page result copied" : "Transcript copied");
  } catch {
    if (ticket !== state.clipboard || $("help").open || $("manual").open) return;
    $("manualTitle").textContent = whole ? "Copy whole page result" : trial ? "Copy crop transcript" : "Copy transcript";
    $("plain").value = text;
    $("manual").showModal();
    $("plain").focus();
    $("plain").select();
  }
}
$("clipboard").onclick = () => copyResult(false);
$("copyWhole").onclick = () => copyResult(true);

$("manual").onclose = () => { $("plain").value = ""; };
$("shortcuts").onclick = () => $("help").showModal();
document.addEventListener("keydown", e => {
  if ($("help").open || $("manual").open || e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
  if (e.key === "Escape") {
    if ($("samples").classList.contains("open")) drawer(false);
    else if ($("filter").value || state.scope !== "all") clearSearch();
    else return;
    e.preventDefault();
    return;
  }
  if (e.target.matches("input,select,textarea")) return;
  if (e.key === "/") {
    e.preventDefault();
    drawer(true,true);
    $("filter").select();
    return;
  }
  if (!state.page || $("samples").classList.contains("open")) return;
  const key = e.key.toLowerCase();
  if (key === "arrowleft" || key === "arrowright") {
    if (e.target.matches('[role="tab"]')) tab($("details").hidden,true);
    else if (!$("transcript").hidden) {
      select(state.index + (key === "arrowright" ? 1 : -1), true, e.target.matches(".token"));
    } else return;
  } else if (key === "+") adjust(1.25);
  else if (key === "-") adjust(0.8);
  else if (key === "0") $("fit").click();
  else if (key === "v") setVersion(state.mode === "copy" ? "original" : "copy");
  else if (key === "b") {
    $("overlay").value = $("overlay").value === "off" ? state.lastLayer : "off";
    overlays();
  } else return;
  e.preventDefault();
});
filterSamples();
