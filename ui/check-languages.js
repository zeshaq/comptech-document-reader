// Shared DOM checks for the optional Chromium and WebKitGTK probes. Never bundled.
(() => {
  const get = id => document.getElementById(id);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const must = (ok, description) => {
    if (!ok) throw new Error("Language check failed at " + description);
  };
  const lang = get("language");
  const word = () => document.querySelector('.token[aria-pressed="true"]');
  const press = id => get(id).click();
  const type = text => {
    get("filter").value = text;
    get("filter").dispatchEvent(new Event("input"));
  };
  const view = () => JSON.stringify([
    get("zoomValue").textContent, get("overlay").value, get("original").getAttribute("aria-pressed"),
    get("transcriptTab").getAttribute("aria-selected"), get("v1Run").getAttribute("aria-pressed"),
    get("whole").textContent, word()?.dataset.index,
    all(".token, .cropReference span:last-child, #comparison p, .differences [lang], #metrics .fact span:last-child")
      .map(t => t.textContent),
    all("#marks > *").map(m => [m.className, m.dataset.index, m.style.cssText])
  ]);
  const visible = element => {
    const box = element.getBoundingClientRect();
    return box.width > 0 && box.left >= -.5 && box.right <= innerWidth+.5 &&
      box.top >= -.5 && box.bottom <= innerHeight+.5;
  };
  const snapshot = () => {
    const before = view();
    const src = get("page").src;
    const title = get("title").textContent;
    const titleFits = () => get("title").scrollWidth <= get("title").clientWidth + 1 &&
      get("title").parentElement.offsetHeight <= get("title").closest(".stage-head").offsetHeight;
    must(titleFits(), "English title fits");
    const action = lang.textContent;
    lang.click();
    must(document.documentElement.lang === "bn" && lang.lang === "en" && lang.textContent === "English", "bn");
    must(document.activeElement === lang && visible(lang), "language focus");
    must(document.documentElement.scrollWidth <= innerWidth, "viewport");
    must(get("title").textContent !== title && get("title").textContent.match(/[\u0980-\u09ff]/), "title");
    must(titleFits(), "Bangla title fits");
    must(get("detailsTab").textContent === "বিস্তারিত" && get("filter").placeholder === "নমুনা খুঁজুন","controls");
    must(get("page").src === src && view() === before, "data and geometry in bn");
    lang.click();
    must(document.documentElement.lang === "en" && lang.lang === "bn" && action === lang.textContent, "en");
    must(get("page").src === src && view() === before && get("title").textContent === title, "round trip");
  };
  let selections = 0, pages = 0;
  for (const item of all(".item")) {
    const id = item.dataset.key;
    document.querySelector('.item[data-key="'+id+'"]').click();
    pages++;
    press("original");
    press("larger");
    get("overlay").value = id === "notice" ? "local" : get("trial").hidden ? "both" : "reported";
    get("overlay").dispatchEvent(new Event("change"));
    const runs = get("trial").hidden ? [] : ["baseRun","v1Run"];
    for (const run of runs.length ? runs : [null]) {
      if (run) press(run);
      all(".token").at(-1).click();
      snapshot();
      press("detailsTab");
      snapshot();
      press("transcriptTab");
      press("copy");
      press("fit");
      lang.click();
      for (const token of all(".token")) {
        token.click();
        const bounds = token.getBoundingClientRect(), pane = get("rows").getBoundingClientRect();
        must(word() === token && pane.top-.6 <= bounds.top && pane.bottom+.6 >= bounds.bottom, "selected row " + id);
        if (run) must(visible(token), "visible selected crop " + id);
        selections++;
      }
      lang.click();
      snapshot();
    }
  }
  must(get("scope").children.length === 3 && pages === 16 && selections === 273, "sample count");
  type("কাগজের নৌকার কর্মশালা");
  must(get("sampleCount").textContent === "1" && get("original").textContent === "Colour", "colour notice");
  must(get("page").alt === "Paper boat workshop colour preview" && word().textContent === "নৌকা", "colour image");
  lang.click();
  must(get("original").textContent === "রঙিন" && get("page").alt.includes("রঙিন ছবি"), "colour toggle");
  must(get("details").textContent.includes("রঙের রূপান্তর") && get("details").textContent.includes("সাদা কাগজ"), "colour note");
  press("copy");
  must(word().textContent === "নৌকা" && get("page").alt.includes("পড়ার কপি"), "converted image");
  lang.click();
  press("clear");
  get("scope").children[2].click();
  type("পাখি গণনা");
  must(get("title").textContent === "Bird count" && get("sampleCount").textContent === "1", "Bangla search");
  lang.click();
  must(get("filter").value === "পাখি গণনা" && get("title").textContent === "পাখি গণনা", "retained query");
  type("Bird count");
  must(get("title").textContent === "পাখি গণনা" && get("sampleCount").textContent === "1", "English search");
  type("zz-unmatched");
  must(!get("empty").hidden && get("clipboard").disabled, "empty");
  lang.click();
  must(!get("empty").hidden && get("filter").value === "zz-unmatched" && !get("page").hasAttribute("src"),"empty switch");
  press("clear");
  return {pages,selections};
})()
