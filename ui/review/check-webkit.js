// Injected by the optional WebKitGTK check only. Exercise keyboard handlers and focus.
(async () => {
  "use strict";
  const get = id => document.getElementById(id);
  const pack = JSON.parse(get("pack").textContent);
  const image = get("image"), drawer = get("drawer"), find = get("find");
  let views = 0, selections = 0, suggestions = 0, amounts = 0;
  function check(ok, name) {
    if (!ok) throw new Error([name, views, selections].join(" · "));
  }
  function key(key) {
    const event = new KeyboardEvent("keydown", {key, bubbles:true, cancelable:true});
    check(!document.activeElement.dispatchEvent(event), "unhandled " + key);
  }
  function visible(element, container) {
    const b = element.getBoundingClientRect(), pane = get(container).getBoundingClientRect();
    return b.height && b.width && b.left >= pane.left - 1 && b.right <= pane.right + 1 &&
      b.top >= pane.top - 1 && b.bottom <= pane.bottom + 1;
  }
  async function openDocument(title) {
    key("/");
    check(drawer.open === (innerWidth <= 1080) && document.activeElement === find, "search focus");
    find.value = title.normalize("NFD");
    find.dispatchEvent(new Event("input"));
    check(get("documents").childElementCount === 1, "document filter");
    const closed = drawer.open && new Promise(resolve => drawer.addEventListener("close", resolve, {once:true}));
    key("Enter");
    await closed;
    check(!drawer.open && document.activeElement !== find, "drawer focus");
  }
  function inspect(tab, items, frame, original) {
    const heading = get(tab + "Tab");
    check(document.activeElement === heading && heading.getAttribute("aria-selected") === "true", "tab focus");
    const buttons = get(tab).querySelectorAll(".choice");
    check(buttons.length === items.length, "item count");
    if (!buttons.length) {
      check(get("inspection").hidden && get(tab).querySelector(".empty"), "empty panel");
      return;
    }
    get(tab).querySelector('[aria-pressed="true"]').focus();
    for (const [index, item] of items.entries()) {
      key(index ? "ArrowDown" : "Home");
      const button = buttons[index], mark = get("marks").querySelector(".selected");
      check(document.activeElement === button && button.tabIndex === 0 &&
        button.getAttribute("aria-pressed") === "true" && mark.dataset.index === String(index), "selection");
      check(visible(button, "readings") && visible(mark, "viewport"), "selection clipped");
      const box = original ? item.source_box : item.box;
      const a = image.getBoundingClientRect(), m = mark.getBoundingClientRect();
      const actual = [m.left - a.left, m.top - a.top, m.right - a.left, m.bottom - a.top];
      check(box.every((v,i) => Math.abs(actual[i] - v * (i % 2 ? a.height/frame.height : a.width/frame.width)) < .2),
        "outline geometry");
      if (item.text) check(get("details").querySelector(".observed .raw").textContent === item.text, "raw reading");
      const candidate = get("details").querySelector(".candidate .raw");
      if (item.check?.status === "differs") {
        check(candidate?.textContent === item.check.candidate.text && candidate.querySelector("mark"), "suggestion");
        suggestions++;
      } else check(!candidate, "unexpected suggestion");
      selections++;
    }
    heading.focus();
  }
  for (const lang of ["en", "bn"]) {
    if (lang === "bn") get("language").click();
    check(document.documentElement.lang === lang, "language");
    for (const [documentIndex, doc] of pack.documents.entries()) {
      await openDocument(doc.title[lang]);
      for (const [index, page] of doc.pages.entries()) {
        if (index) key("PageDown");
        check(get("title").textContent === doc.title[lang] &&
          get("pageCount").textContent === (index+1) + " / " + doc.pages.length, "page");
        for (const original of [false, true]) {
          const frame = original ? page.source : page;
          await image.decode();
          check(get(original ? "source" : "copy").getAttribute("aria-pressed") === "true" &&
            image.naturalWidth === frame.width && image.naturalHeight === frame.height &&
            image.src === "data:image/png;base64," + frame.image_base64, "decoded image");
          key("0");
          check(visible(image, "viewport"), "fit page");
          const fit = image.getBoundingClientRect().width;
          key("+");
          check(fit > 0 && image.getBoundingClientRect().width > fit, "zoom");
          key("b");
          check(get("marks").hidden, "hide outlines");
          key("b");
          check(!get("marks").hidden && document.documentElement.scrollWidth <= innerWidth, "layout");
          get("fieldsTab").click();
          get("fieldsTab").focus();
          inspect("fields", page.fields, frame, original);
          key("ArrowRight");
          inspect("tables", page.tables.flatMap(t => [...t.cells].sort((a,b) => a.row-b.row || a.column-b.column)),
            frame, original);
          key("ArrowRight");
          inspect("text", page.lines.flatMap(l => [l, ...l.words]), frame, original);
          key("ArrowRight");
          inspect("issues", page.issues, frame, original);
          if (pack.amount_method) amounts += await inspectAmounts({documentIndex,pageIndex:index});
          key("v");
          views++;
        }
      }
      if (doc.pages.length > 1) {
        key("PageUp");
        check(get("pageCount").textContent === "1 / 2", "return to first page");
      }
    }
  }
  const visits = await inspectIssues();
  check(!localStorage.length && !sessionStorage.length && !document.cookie, "browser storage");
  const clean = pack.metrics.numeric_errors === 0;
  check(clean || pack.metrics.numeric_errors === 8, "script variant");
  check(selections === (clean ? 1548 : pack.amount_method ? 1580 : 1576) &&
    suggestions === (clean ? 0 : 12) && amounts === (pack.amount_method ? 88 : 0), "trial counts");
  check(visits === (clean ? 0 : pack.amount_method ? 36 : 32), "issue jumps");
  return [innerWidth, innerHeight, views, selections, suggestions, amounts, visits];
})()
