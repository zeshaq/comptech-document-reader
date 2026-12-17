"use strict";
(() => {
  const get = id => document.getElementById(id);
  const pack = JSON.parse(get("pack").textContent);
  const bn = /*BENGALI*/{};
  const tabs = ["fields", "tables", "text", "issues"];
  const compact = matchMedia("(max-width:1080px)");
  const library = get("library"), drawer = get("drawer"), info = get("info");
  const viewport = get("viewport"), paper = get("paper");
  const state = {language:"en", version:"copy", zoom:"auto", outlines:true};
  let doc, page, groups, words, selected;
  const t = (key, ...values) => (state.language === "bn" ? bn[key] : key)
    .replace(/\{(\d+)\}/g, (_, i) => values[i]);
  const label = pair => pair[state.language];
  const url = frame => "data:image/png;base64," + frame.image_base64;
  const frame = () => state.version === "copy" ? page : page.source;
  const bounds = record => state.version === "copy" ? record.box : record.source_box;
  const entries = () => groups[state.tab];
  const version = () => state.version === "copy" ? t("Reading copy") : t("Original");
  const fieldKinds = {id:"Identifier", text:"Text", date:"Date", name:"Name",
    number:"Number", amount:"Amount", address:"Address"};
  const statuses = {observed:"Observed", missing:"Missing", empty:"Empty",
    ambiguous:"Ambiguous", invalid:"Invalid"};
  const changes = {value:"Different value", script:"Different digit script",
    value_and_script:"Different value and script", non_digit:"Letter in the reading"};
  const scripts = {ASCII:"ASCII", Bengali:"Bengali", Latin:"Latin", Mixed:"Mixed"};
  const otherIssues = {
    missing:"Missing", split:"Split reading", merged:"Merged reading", boundary:"Crosses a boundary",
    length:"Unexpected length", unexpected:"Unexpected reading", duplicate:"Duplicate",
    mismatch:"Mismatch", digit_difference:"Digit difference", invalid:"Invalid",
    line_conflict:"Line and words disagree", unconfirmed:"Unconfirmed",
    unread_ink:"Unread ink", invalid_id:"Invalid identifier", shared_word:"Word shared by two areas",
    crossing:"Crosses a boundary", possible_swap:"Possible swap",
    missing_label:"Missing label", duplicate_label:"Repeated label", missing_value:"Missing value",
    fused_label:"Label and value read together", value_outside_area:"Value outside the field",
    label_geometry:"Unclear label position", unexpected_label:"Unexpected label",
    unlinked_word:"Unassigned word", word_order:"Unclear word order",
    word_without_ink:"No print under this word", overlapping_words:"Overlapping words",
    invalid_number:"Invalid number", invalid_amount:"Invalid amount",
    invalid_date:"Invalid date", ambiguous_date:"Ambiguous date", value_limit:"Value too long"
  };
  const reason = {
    low_contrast:"Low contrast", ambiguous:"Ambiguous shapes", length_limit:"Length limit",
    box_limit:"Box size limit", page_limit:"Page limit", line_conflict:"Line and words disagree",
    unsupported_token:"Unsupported reading", geometry:"Unsuitable shapes", segmentation:"Unclear boundaries",
    unavailable:"Comparison unavailable"
  };
  function localized(labels, code) {
    return Object.hasOwn(labels, code) ? t(labels[code]) : code;
  }
  function make(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }
  function icon(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    const use = document.createElementNS(ns, "use");
    use.setAttribute("href", "#i-" + name);
    svg.setAttribute("aria-hidden", "true");
    svg.append(use);
    return svg;
  }
  function action(className, click) {
    const button = make("button", className);
    button.addEventListener("click", click);
    return button;
  }
  function raw(text, indices) {
    const out = make("span", "raw");
    out.dir = "auto";
    if (/[\u0980-\u09ff]/.test(text)) out.lang = "bn";
    else if (/[a-z]/i.test(text)) out.lang = "en";
    if (!indices?.length) out.textContent = text;
    else Array.from(text).forEach((char, i) =>
      out.append(indices.includes(i) ? make("mark", "", char) : char));
    return out;
  }
  function announce(message) {
    get("announce").textContent = message;
  }
  function blocked(id, disabled) {
    // Keep keyboard focus on the stepper at either end of a list.
    get(id).setAttribute("aria-disabled", disabled);
  }
  function reveal(element, scroller) {
    const box = element.getBoundingClientRect(), area = scroller.getBoundingClientRect();
    const adjust = (a, b, origin, length) => {
      if (a >= origin + 3 && b <= origin + length - 3) return 0;
      return b - a > length - 6 ? a - origin - 3 : (a + b - length) / 2 - origin;
    };
    scroller.scrollBy(adjust(box.left, box.right, area.left, scroller.clientWidth),
                      adjust(box.top, box.bottom, area.top, scroller.clientHeight));
  }

  // One occurrence per element. A repeated word never serves as a key.
  function indexPage() {
    groups = {fields:[], tables:[], text:[], issues:[]};
    function add(tab, type, data, attrs = {}) {
      const item = {tab, type, data, index:groups[tab].length, ...attrs};
      groups[tab].push(item);
      return item;
    }
    page.fields.forEach(f => add("fields", "field", f));
    page.tables.forEach(table => {
      const ordered = [...table.cells].sort((a, b) => a.row - b.row || a.column - b.column);
      ordered.forEach(c => add("tables", "cell", c, {table}));
    });
    words = page.lines.map((line, i) => {
      const row = add("text", "line", line, {i});
      const list = line.words.map((word, j) => add("text", "word", word, {i, j, row}));
      row.links = list;
      return list;
    });
    page.issues.forEach(data => add("issues", "issue", data));
    for (const items of Object.values(groups)) {
      for (const item of items) {
        if (item.data.refs) item.links = item.data.refs.map(([i, j]) => words[i][j]);
        if (item.data.anchor_refs) item.anchors = item.data.anchor_refs.map(([i, j]) => words[i][j]);
        item.issues = groups.issues.filter(issue => {
          if (item.type === "field") return item.data.id === issue.data.field_id;
          if (item.type === "cell") return item.data.id === issue.data.cell_id;
          if (item.type === "word") return issue.data.refs.some(([i,j]) => i === item.i && j === item.j);
          return false;
        });
      }
    }
    // A numeric comparison follows one word. A separately boxed currency
    // or label can lead back to its field, but never inherits this result.
    for (const owner of [...groups.fields, ...groups.tables]) {
      const check = owner.data.amount_check;
      if (!check) continue;
      const word = words[check.line_index][check.word_index];
      const issue = owner.issues.find(x => ["amount_difference","amount_unconfirmed"].includes(x.data.code));
      const amount = {owner, word, check, issue};
      owner.amount = word.amount = amount;
      if (issue) issue.amount = amount;
    }
  }

  // Library and navigation. Search both titles without changing the open page.
  const fold = s => s.normalize("NFC").toLowerCase();
  function matchesTitle(entry, query) {
    return Object.values(entry.title).some(name => fold(name).includes(query));
  }
  function documents() {
    const list = get("documents");
    list.replaceChildren();
    const query = fold(get("find").value.trim());
    let count = 0;
    for (const entry of pack.documents) {
      if (!matchesTitle(entry, query)) continue;
      const button = action("doc", () => {
        openPage(entry, 0);
        if (drawer.open) drawer.close();
        else list.querySelector("[aria-current]").focus();
      });
      const file = make("span", "file");
      file.dataset.format = entry.format;
      file.append(icon("document"));
      const summary = make("span");
      const total = entry.pages.length;
      summary.append(make("b", "", label(entry.title)),
        make("small", "", entry.format + " · " + (total === 1 ? t("1 page") : t("{0} pages", total))));
      button.append(file, summary);
      if (entry === doc) button.setAttribute("aria-current", "true");
      list.append(button);
      count++;
    }
    get("docCount").textContent = count;
    get("noMatches").hidden = count > 0;
    get("pages").hidden = !list.querySelector("[aria-current]");
    return count;
  }
  function thumbnails() {
    const list = get("thumbnails");
    list.replaceChildren();
    doc.pages.forEach((p, i) => {
      const button = action("thumb", () => {
        openPage(doc, i);
        if (drawer.open) drawer.close();
        else list.querySelector("[aria-current]").focus();
      });
      const img = make("img");
      img.alt = "";
      img.src = url(p);
      button.setAttribute("aria-label", t("Page {0}", p.number));
      if (p === page) button.setAttribute("aria-current", "page");
      button.append(img, String(p.number));
      list.append(button);
    });
  }
  function browse() {
    if (compact.matches && !drawer.open) {
      drawer.append(library);
      drawer.showModal();
    }
    get("find").focus();
  }
  drawer.addEventListener("close", () => {
    if (drawer.open) return; // A new browse request can precede the old close event.
    document.querySelector("main").prepend(library);
    if (compact.matches) get("browse").focus();
    else get("find").focus();
  });
  // Browsers can blur a hidden input before notifying the media query listener.
  library.addEventListener("focusout", event => {
    if (!event.relatedTarget && compact.matches && library.parentElement !== drawer) get("browse").focus();
  });
  get("browse").addEventListener("blur", () => {
    if (!compact.matches && !drawer.open) get("find").focus();
  });
  compact.addEventListener("change", () => {
    if (!compact.matches && drawer.open) drawer.close();
    else if (compact.matches && library.contains(document.activeElement)) get("browse").focus();
    else if (!compact.matches && document.activeElement === get("browse")) get("find").focus();
  });
  get("browse").onclick = browse;
  get("closeLibrary").onclick = () => drawer.close();
  get("find").oninput = () => {
    announce(t("Matching documents · {0}", documents()));
    get("navigation").scrollTop = 0;
  };
  get("find").onkeydown = event => {
    if (event.key === "Enter" && !event.isComposing) {
      // Closing a modal restores focus before Enter's default button activation.
      event.preventDefault();
      get("documents").firstElementChild?.click();
    }
  };
  get("clear").onclick = () => {
    get("find").value = "";
    documents();
    get("find").focus();
  };
  function openPage(entry, index, issueIndex) {
    if (!entry.pages[index]) return;
    doc = entry;
    page = doc.pages[index];
    indexPage();
    const difference = [...groups.fields, ...groups.tables].find(x => x.data.amount_check?.status === "differs");
    const issue = groups.issues[issueIndex];
    state.tab = issue?.tab || difference?.tab || tabs.find(tab => groups[tab].length) || "fields";
    selected = issue || difference || entries().find(x => x.links?.some(w => w.data.check?.status === "differs")) || entries()[0];
    state.zoom = "auto";
    viewport.scrollTo(0, 0);
    documents();
    thumbnails();
    pageBar();
    panel();
    announce(label(doc.title) + " · " + t("Page {0}", page.number));
  }
  function stepPage(by) {
    openPage(doc, doc.pages.indexOf(page) + by);
  }
  get("previousPage").onclick = () => stepPage(-1);
  get("nextPage").onclick = () => stepPage(1);

  // Draw only coordinates supplied for this page and this image.
  function pageBar() {
    const image = frame();
    const at = doc.pages.indexOf(page);
    get("title").textContent = get("title").title = label(doc.title);
    get("description").replaceChildren(doc.format,
      make("span", "dimensions", " · " + image.width + " × " + image.height + " px"), " · " + t("Synthetic"));
    get("pageCount").textContent = (at + 1) + " / " + doc.pages.length;
    get("pageCount").setAttribute("aria-label", t("Page {0} of {1}", at + 1, doc.pages.length));
    blocked("previousPage", at === 0);
    blocked("nextPage", at + 1 === doc.pages.length);
    for (const key of ["copy", "source"]) get(key).setAttribute("aria-pressed", state.version === key);
    get("image").src = url(image);
    get("image").alt = [label(doc.title), t("Page {0}", page.number), version()].join(" · ");
    for (const [tab, n] of [["fields", page.fields.length], ["tables", page.tables.length],
                            ["issues", page.issues.length]]) {
      const count = get(tab + "Tab").querySelector(".count");
      count.textContent = n;
      count.classList.toggle("hasIssues", tab === "issues" && n > 0);
    }
    size();
  }
  // A merged word can cross the middle of a narrower field. Use the
  // closest visible centre within the hit stack for pointer selection.
  function atPointer(event, item) {
    if (item.type !== "issue") return item;
    const {clientX:x, clientY:y} = event;
    let best = item, distance = Infinity;
    for (const node of document.elementsFromPoint(x, y)) {
      if (!node.matches(".mark.issue")) continue;
      const b = node.getBoundingClientRect();
      const d = Math.hypot(x-b.left-b.width/2, y-b.top-b.height/2);
      if (d < distance) {
        best = groups.issues[Number(node.dataset.index)];
        distance = d;
      }
    }
    return best;
  }
  function mark(item, linked = false) {
    const rect = bounds(item.data);
    if (!rect) return null;
    const {width, height} = frame();
    const [x, y, right, bottom] = rect;
    const overlay = make("div", "mark " + (linked ? "linked" : item.type));
    overlay.style.left = 100 * x / width + "%";
    overlay.style.top = 100 * y / height + "%";
    overlay.style.width = 100 * (right - x) / width + "%";
    overlay.style.height = 100 * (bottom - y) / height + "%";
    overlay.dataset.index = item.index;
    if (!linked) {
      overlay.title = description(item);
      overlay.onclick = event => {
        const target = event.detail ? atPointer(event, item) : item;
        choose(target);
        target.button.focus({preventScroll:true});
      };
      if (item.type === "issue") {
        let over;
        overlay.onpointermove = e => {
          if (e.pointerType !== "mouse") return;
          const target = atPointer(e, item);
          if (over === target) return;
          over?.button.classList.remove("over");
          over = target;
          over.button.classList.add("over");
          overlay.title = description(over);
        };
        overlay.onpointerleave = () => {
          over?.button.classList.remove("over");
          over = null;
        };
      } else hover(overlay, item.button);
    }
    get("marks").append(overlay);
    return overlay;
  }
  function hover(target, other) {
    target.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") other.classList.add("over");
    });
    target.addEventListener("pointerleave", () => other.classList.remove("over"));
  }
  function size() {
    const {width, height} = frame();
    const pad = getComputedStyle(get("surface"));
    const w = viewport.clientWidth - parseFloat(pad.paddingLeft) - parseFloat(pad.paddingRight);
    const h = viewport.clientHeight - parseFloat(pad.paddingTop) - parseFloat(pad.paddingBottom);
    const fit = Math.min(w / width, h / height);
    // In portrait layouts start at page width. Fit always restores the whole page.
    const stack = get("workspace").offsetTop !== get("review").offsetTop;
    const scale = state.zoom === "auto" ? (stack ? w / width : fit) : state.zoom ?? fit;
    paper.style.width = width * scale + "px";
    paper.style.height = height * scale + "px";
    get("percent").textContent = Math.round(scale * 100) + "%";
    get("fit").setAttribute("aria-pressed", scale === fit);
    blocked("zoomIn", scale >= 6);
    blocked("zoomOut", scale <= .05);
    if (scale === fit) viewport.scrollTo(0, 0);
    else if (state.outlines && selected?.overlay?.isConnected) reveal(selected.overlay, viewport);
  }
  function zoom(value) {
    state.zoom = value;
    size();
  }
  function stepZoom(by) {
    const scale = paper.getBoundingClientRect().width / frame().width;
    if (by > 1 ? scale < 6 : scale > .05) zoom(Math.max(.05, Math.min(6, scale * by)));
  }
  get("zoomOut").onclick = () => stepZoom(.8);
  get("zoomIn").onclick = () => stepZoom(1.25);
  get("percent").onclick = () => zoom(1);
  get("fit").onclick = () => zoom(null);
  get("boxes").onclick = () => {
    state.outlines = !state.outlines;
    get("boxes").setAttribute("aria-pressed", state.outlines);
    get("marks").hidden = !state.outlines;
    size();
  };
  function switchImage(key) {
    if (state.version === key) return;
    const focus = selected?.button === document.activeElement;
    state.version = key;
    pageBar();
    panel();
    if (focus) selected.button.focus({preventScroll:true});
    announce(version());
  }
  get("source").onclick = () => switchImage("source");
  get("copy").onclick = () => switchImage("copy");

  // Tabs, occurrence buttons and native table spans.
  function description(item) {
    const d = item.data;
    if (item.type === "word") return t("Line {0}, word {1} of {2}", item.i + 1, item.j + 1, words[item.i].length);
    if (item.type === "line") return t("Line {0}", item.i + 1);
    if (item.type === "cell") return t("Row {0}, column {1}", d.row + 1, d.column + 1);
    return label(d.label);
  }
  function missing(d) {
    return make("span", "absent", d.status === "empty" ? t("Empty") : t("No reading"));
  }
  function issueTag(text) {
    const tag = make("span", "problem");
    tag.append(icon("issue"), text);
    return tag;
  }
  function choice(item) {
    const d = item.data;
    const button = action("choice " + item.type, () => choose(item));
    button.dataset.index = item.index;
    button.tabIndex = -1;
    button.setAttribute("aria-pressed", "false");
    item.button = button;
    item.overlay = mark(item);
    if (item.overlay) hover(button, item.overlay);
    const problem = item.issues.length || d.issues?.length || d.check?.status === "differs";
    if (item.type === "field" || item.type === "issue") {
      const title = make("span", "label", description(item));
      const value = make("span", "value");
      const end = make("span", "end");
      if (item.type === "field") {
        value.append(d.text ? raw(d.text) : missing(d));
        end.append(problem ? issueTag(t("Issue")) : icon("right"));
      } else {
        title.className = "value";
        const target = linkedValues(item)[0];
        value.className = "label";
        const line = item.links[0]?.i;
        value.textContent = target ? label(target.data.label) :
          line !== undefined && item.links.every(word => word.i === line) ?
            t("Line {0}", line + 1) : t("Page {0}", page.number);
        end.append(icon("right"));
      }
      button.append(title, value, end);
    } else {
      let context = description(item);
      if (item.type === "line") {
        button.textContent = item.i + 1;
        button.setAttribute("aria-label", context);
        button.title = context;
      } else {
        if (item.type === "cell") context = label(item.table.label) + " · " + context;
        button.append(d.text ? raw(d.text) : missing(d));
        if (problem) {
          button.classList.add("exists");
          button.append(icon("issue"));
          context += " · " + t("Issue");
        }
        button.setAttribute("aria-description", context);
      }
    }
    return button;
  }
  function tables(out) {
    for (const table of page.tables) {
      const grid = make("table");
      const caption = make("caption", "", label(table.label));
      caption.append(make("small", "", table.rows + " × " + table.columns));
      grid.append(caption);
      const body = grid.createTBody();
      const rows = Array.from({length:table.rows}, () => body.insertRow());
      for (const item of entries().filter(x => x.table === table)) {
        const d = item.data;
        const cell = rows[d.row].insertCell();
        cell.rowSpan = d.row_span;
        cell.colSpan = d.column_span;
        cell.append(choice(item));
      }
      const wrap = make("div", "tableScroll");
      wrap.append(grid);
      out.append(wrap);
    }
  }
  function panel() {
    get("marks").replaceChildren();
    for (const key of tabs) {
      const active = key === state.tab;
      const tab = get(key + "Tab");
      tab.setAttribute("aria-selected", active);
      tab.tabIndex = active ? 0 : -1;
      get(key).hidden = !active;
      get(key).replaceChildren();
    }
    const out = get(state.tab);
    out.tabIndex = entries().length ? -1 : 0;
    if (!entries().length) {
      const empty = {fields:"No fields on this page.", tables:"No tables on this page.",
        text:"No lines on this page.", issues:"No issues reported. A reading may still be wrong."};
      out.append(make("p", "empty", t(empty[state.tab])));
    } else if (state.tab === "tables") tables(out);
    else {
      const heading = make("div", "sectionTitle");
      if (state.tab === "text") {
        heading.append(t("Select a line number or a word."));
        out.append(heading);
        for (const item of entries().filter(x => x.type === "line")) {
          const row = make("div", "lineRow");
          const tokens = make("div", "tokens");
          row.append(choice(item), tokens);
          for (const word of item.links) tokens.append(choice(word));
          out.append(row);
        }
      } else {
        if (state.tab === "issues") heading.append(icon("issue"), t("Observations on this page"));
        else heading.append(icon("bounds"), t("Select a field to see its position."));
        out.append(heading);
        for (const item of entries()) out.append(choice(item));
      }
    }
    choose(selected, false);
  }
  function choose(item, notify = true) {
    if (selected?.button) {
      selected.button.tabIndex = -1;
      selected.button.setAttribute("aria-pressed", "false");
      selected.overlay?.classList.remove("selected");
    }
    selected = item;
    get("inspection").hidden = !item;
    get("details").replaceChildren();
    get("marks").querySelectorAll(".linked").forEach(el => el.remove());
    if (!item) {
      get("selectedTitle").textContent = get("selectedTitle").title = get("itemCount").textContent = "";
      return;
    }
    item.button.tabIndex = 0;
    item.button.setAttribute("aria-pressed", "true");
    item.overlay?.classList.add("selected");
    if (item.type !== "line") item.links?.forEach(link => mark(link, true));
    get("selectedTitle").textContent = get("selectedTitle").title =
      item.type === "issue" ? t("Issue") : description(item);
    get("itemCount").textContent = (item.index + 1) + " / " + entries().length;
    blocked("previous", item.index === 0);
    blocked("next", item.index === entries().length - 1);
    details(item);
    get("details").scrollTop = 0;
    const scroll = item.button.closest(".tableScroll");
    if (scroll) reveal(item.button, scroll);
    reveal(item.button, get("readings"));
    if (item.overlay && state.outlines) reveal(item.overlay, viewport);
    if (notify) announce(description(item) + (item.data.text ? " · " + item.data.text : ""));
  }
  function move(index, focus = false) {
    const item = entries()[index];
    if (!item) return;
    choose(item);
    if (focus) item.button.focus({preventScroll:true});
  }
  function show(tab, target) {
    state.tab = tab;
    selected = target || entries()[0];
    panel();
    if (target) {
      target.button.focus({preventScroll:true});
      announce(description(target));
    }
  }
  for (const tab of tabs) {
    get(tab + "Tab").onclick = () => {
      if (state.tab === tab) return;
      const amount = selected?.amount;
      const first = tab === "text" ? amount?.word || selected?.links?.[0] || words.flat()[0]
        : tab === "issues" ? amount?.issue : amount?.owner;
      show(tab, first?.tab === tab ? first : null);
      get(tab + "Tab").focus();
    };
  }
  get("previous").onclick = () => move(selected.index - 1);
  get("next").onclick = () => move(selected.index + 1);
  get("tabs").onkeydown = event => {
    const by = tabs.indexOf(state.tab);
    const next = {ArrowLeft:by - 1, ArrowRight:by + 1, Home:0, End:tabs.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    get(tabs[(next + tabs.length) % tabs.length] + "Tab").click();
  };
  get("readings").onkeydown = event => {
    if (!selected || !event.target.closest(".choice")) return;
    const at = selected.index;
    const next = {ArrowLeft:at - 1, ArrowRight:at + 1, ArrowUp:at - 1, ArrowDown:at + 1,
      Home:0, End:entries().length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    move(next, true);
  };

  // A field or cell owns its area. Only a word owns a word score or digit comparison.
  function linkedValues(issue) {
    return [...groups.fields.filter(x => x.data.id === issue.data.field_id),
            ...groups.tables.filter(x => x.data.id === issue.data.cell_id)];
  }
  function jump(item, title, className = "") {
    const link = action("jump " + className, () => show(item.tab, item));
    link.append(title, icon("jump"));
    link.setAttribute("aria-description", description(item));
    return link;
  }
  function pair(...items) {
    const row = make("div", "pair");
    for (const [title, value, className] of items) {
      const block = make("div", className);
      const content = make("div", "readout");
      content.append(value);
      block.append(make("span", "valueLabel", title), content);
      row.append(block);
    }
    return row;
  }
  function ink(word) {
    const [x, y, right, bottom] = bounds(word.data);
    const panel = make("span", "ink");
    const bitmap = make("canvas");
    bitmap.width = right - x;
    bitmap.height = bottom - y;
    if (bitmap.height > bitmap.width) bitmap.className = "portrait";
    bitmap.setAttribute("role", "img");
    bitmap.setAttribute("aria-label", version() + " · " + description(word));
    panel.append(bitmap);
    const image = get("image");
    // Switching pages or frames replaces the panel. A previous decode must
    // never paint the next selection, even when both pages have the same size.
    image.decode().then(() => {
      if (!bitmap.isConnected) return;
      bitmap.getContext("2d").drawImage(image, x, y, bitmap.width, bitmap.height,
        0, 0, bitmap.width, bitmap.height);
      bitmap.dataset.ready = "true";
    }).catch(() => panel.replaceChildren(make("span", "absent", t("Image unavailable"))));
    return panel;
  }
  function amountDetails(out, item) {
    const {owner, word, check} = item.amount;
    const d = owner.data, text = word.data.text;
    const differs = check.status === "differs";
    const status = differs ? t("Number differs") :
      check.status === "agrees" ? t("Printed number") : t("Number unconfirmed");
    const indices = [];
    if (differs && text.length === check.candidate.length)
      for (let i = 0; i < text.length; i++) if (text[i] !== check.candidate[i]) indices.push(i);
    const result = () => differs ? [t("Suggested number"), raw(check.candidate, indices), "suggestedNumber"]
      : check.status === "agrees" ? [t("Comparison"), t("Number matches"), "finding"]
      : [t("Reason"), localized(reason, check.reason), "finding"];
    const block = make("section", "amountProof " + check.status);
    const header = make("div", "bar");
    const title = make("strong", "", status);
    if (check.status !== "agrees") title.prepend(icon("issue"));
    header.append(title, make("span", "", version()));
    const zoom = action("enlarge", () => explain(t("Printed number"), body => {
      body.append(make("h3", "", label(d.label) + " · " + version()), ink(word),
        pair([t("Word as read"), raw(text, indices), "numberRead"], result()),
        make("p", "position", description(word) + " · [" + bounds(word.data).join(", ") + "] px"),
        pair([t("Full reading"), raw(d.text)], [t("Normalized"), raw(d.normalized)]),
        make("p", "note", t("Only the number on the reading copy was checked. The comparison does not change the reading.")));
    }));
    zoom.title = t("Enlarge number");
    zoom.setAttribute("aria-label", zoom.title + " · " + description(word));
    zoom.setAttribute("aria-haspopup", "dialog");
    zoom.append(ink(word), icon("enlarge"));
    const observed = item === word ? raw(text, indices) : jump(word, raw(text, indices), "numberLink");
    const summary = pair([t("Word as read"), observed, "numberRead"], result());
    block.append(header, zoom, summary);
    out.append(block);
  }
  function comparison(out, word) {
    const {check, text} = word.data;
    const original = [t("Word as read"), raw(text, check?.indices), "observed"];
    const meta = make("div", "meta");
    meta.append(t("Word score"), make("b", "score", String(word.data.score)),
      localized(scripts, word.data.script));
    if (check?.status === "differs") {
      out.append(pair(original, [t("Word suggestion"), raw(check.candidate.text, check.indices), "candidate"]),
        meta, make("p", "note alert", localized(changes, check.change) + " · " + t("Only the original word has a score.")));
      out.append(pair([t("Read digits"), check.observed?.ascii ?? "—"],
                      [t("Suggested digits"), check.candidate.ascii]));
    } else {
      const decimal = check?.observed?.ascii;
      out.append(decimal ? pair(original, [t("Read digits"), decimal]) : pair(original), meta);
      if (check?.status === "inconclusive")
        out.append(make("p", "note", t("Inconclusive") + " · " + localized(reason, check.reason)));
      else if (check?.status === "agrees")
        out.append(make("p", "note", t("Digit shapes agree for this word. The field may be incomplete.")));
      else if (/[0-9০-৯]/.test(text)) out.append(make("p", "note", t("No digit comparison supplied.")));
    }
  }
  function details(item) {
    const d = item.data;
    const out = get("details");
    const rect = bounds(d);
    const position = make("div", "position");
    position.append(icon("bounds"), version(), rect
      ? make("code", "bounds", "[" + rect.join(", ") + "] px") : t("No position supplied"));
    if (item.amount) amountDetails(out, item);
    if (item.type === "word") {
      if (item.amount) out.append(make("h4", "digitTitle", t("Separate digit check")));
      comparison(out, item);
    }
    if (item.type === "line") {
      const meta = make("div", "meta");
      meta.append(t("Line score"), make("b", "score", String(d.score)));
      out.append(pair([t("Line as read"), raw(d.text), "observed"]), meta);
    }
    if (item.type === "field" || item.type === "cell") {
      const normalized = d.normalized === null ? make("span", "absent", t("Unavailable")) : raw(d.normalized);
      out.append(pair([item.amount ? t("Full reading") : t("As read"), d.text ? raw(d.text) : missing(d), "observed"],
                      [t("Normalized"), normalized, "normalized"]));
      const meta = make("div", "meta");
      meta.append(make("b", "", localized(fieldKinds, d.kind)), make("span", "", localized(statuses, d.status)),
        make("span", "", item.type === "cell" ? t("No cell score") : t("No field score")));
      out.append(meta);
      if (item.type === "cell") {
        const context = [label(item.table.label), label(d.label)];
        if (d.row_span > 1 || d.column_span > 1)
          context.push(t("Span · {0} rows × {1} columns", d.row_span, d.column_span));
        out.append(make("p", "note", context.join(" · ")));
      }
    }
    if (item.type === "issue") {
      out.append(issueTag(label(d.label)));
      const related = make("div", "related");
      for (const target of linkedValues(item)) related.append(jump(target, label(target.data.label)));
      if (related.childElementCount) out.append(related);
    }
    out.append(position);
    const links = make("div", "related");
    for (const issue of item.issues)
      links.append(jump(issue, label(issue.data.label), "issue"));
    for (const code of d.issues || []) {
      if (!item.issues.some(issue => issue.data.code === code))
        links.append(issueTag(localized(otherIssues, code)));
    }
    if (links.childElementCount) out.append(links);
    if (item.type === "word") {
      const row = make("div", "related");
      row.append(jump(item.row, t("View line {0}", item.i + 1)));
      for (const target of [...groups.fields, ...groups.tables])
        if (target.links.includes(item) || target.anchors?.includes(item))
          row.append(jump(target, label(target.data.label)));
      out.append(row);
    }
    if (item.anchors?.length) {
      const row = make("div", "related anchors");
      row.append(make("span", "valueLabel", t("Printed label")));
      for (const word of item.anchors) row.append(jump(word, raw(word.data.text)));
      out.append(row);
    }
    if (!item.links?.length) return;
    const refs = make("div", "related");
    refs.append(make("span", "valueLabel", t("Source words")));
    for (const word of item.links) {
      const alt = word.data.check?.status === "differs";
      const link = jump(word, raw(word.data.text, word.data.check?.indices), alt ? "difference" : "");
      if (alt) link.prepend(icon("issue"));
      refs.append(link);
    }
    out.append(refs);
    // Never project a suggestion onto the field, a neighbouring word or an assembled value.
    if (item.links.length === 1 && (d.code === "digit_difference" ||
        (d.status === "observed" && d.text === item.links[0].data.text))) {
      const word = item.links[0];
      const check = word.data.check;
      if (check?.status === "differs") {
        const row = make("div", "wordComparison");
        refs.after(row);
        const suggestion = make("div", "related");
        suggestion.append(make("span", "valueLabel", t("Word suggestion")),
          jump(word, raw(check.candidate.text, check.indices), "difference"));
        row.append(refs, suggestion);
      }
    }
  }

  // Keep evaluation totals separate from every page, field and selection.
  function facts(out, pairs) {
    const rows = make("dl");
    for (const [key, value] of pairs) rows.append(make("dt", "", t(key)), make("dd", "", value));
    out.append(rows);
  }
  function explain(title, build) {
    get("infoTitle").textContent = title;
    const out = get("infoBody");
    out.replaceChildren();
    build(out);
    info.showModal();
    info.scrollTop = 0;
  }
  get("dismiss").onclick = () => info.close();
  info.addEventListener("close", () => {
    if (!info.open) get("infoBody").replaceChildren();
  });
  // The list uses the displayed issues in document order. Neither the
  // evaluator nor the title filter determines its counts or destinations.
  const allPages = pack.documents.flatMap((entry, d) => entry.pages.map((p, i) => ({entry, d, p, i})));
  const flagged = allPages.filter(({p}) => p.issues.length);
  const issueCount = flagged.reduce((n, {p}) => n + p.issues.length, 0);
  get("allIssueCount").textContent = issueCount;
  get("allIssues").classList.toggle("hasIssues", issueCount > 0);

  function goToIssue({entry, p, i}, index) {
    info.close();
    const search = get("find");
    if (!matchesTitle(entry, fold(search.value.trim()))) search.value = "";
    if (p === page) {
      documents();
      show("issues", groups.issues[index]);
    } else {
      openPage(entry, i, index);
      selected.button.focus({preventScroll:true});
    }
    announce([label(doc.title), t("Page {0}", page.number),
      t("Issue {0} of {1}", index + 1, page.issues.length), description(selected)].join(" · "));
  }
  function issueList() {
    const buttons = [];
    explain(t("All issues") + " · " + issueCount, out => {
      if (!issueCount) {
        out.append(make("p", "empty", t("No issues reported. A reading may still be wrong.")));
        return;
      }
      const body = make("div", "issueList");
      const summary = make("div", "issueSummary");
      summary.append(make("b", "", t("Pages with issues") + " · " + flagged.length + " / " + allPages.length),
        make("p", "", t("All documents. Several issues can refer to the same reading.")));
      body.append(summary);
      for (const group of flagged) {
        const {entry, d, p} = group;
        const section = make("section", "issueGroup");
        const heading = make("h3");
        const title = [t("Document {0}", d+1), label(entry.title), t("Page {0}", p.number)];
        heading.append(make("small", "", title[0]), make("span", "", title[1]), make("small", "", title[2]));
        section.append(heading);
        const fields = new Map(p.fields.map(f => [f.id, label(f.label)]));
        const cells = new Map();
        for (const table of p.tables) {
          for (const c of table.cells) {
            const pos = t("Row {0}, column {1}", c.row+1, c.column+1);
            const name = label(c.label);
            cells.set(c.id, [label(table.label), name, ...(name === pos ? [] : [pos])].join(" · "));
          }
        }
        p.issues.forEach((record, index) => {
          const link = action("issueLink", () => goToIssue(group, index));
          const text = make("span");
          const line = record.refs[0]?.[0];
          const owner = fields.get(record.field_id) || cells.get(record.cell_id) ||
            (line !== undefined && record.refs.every(pair => pair[0] === line) ? t("Line {0}", line+1) : title[2]);
          const where = record.box ? owner : owner + " · " + t("No position supplied");
          const what = label(record.label);
          text.append(make("span", "issueOwner", where), make("span", "issueTitle", what));
          const number = buttons.length + 1;
          link.append(make("span", "issueNumber", number), text, icon("right"));
          link.setAttribute("aria-label",
            [t("Issue {0} of {1}", number, issueCount), ...title, where, what].join(" · "));
          if (selected?.data === record) link.setAttribute("aria-current", "true");
          section.append(link);
          buttons.push(link);
        });
        body.append(section);
      }
      out.append(body);
      body.onkeydown = event => {
        if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
        const at = buttons.indexOf(event.target);
        const next = {ArrowUp:at-1, ArrowDown:at+1, Home:0, End:buttons.length-1}[event.key];
        if (typeof next !== "number") return;
        event.preventDefault();
        buttons[Math.max(0, Math.min(buttons.length-1, next))].focus();
      };
    });
    // The shared dialog can reopen before its previous close event.
    // A previous issue near the end must not leave the first row offscreen.
    get("infoBody").scrollTop = 0;
    const active = buttons.find(row => row.hasAttribute("aria-current"));
    (active || buttons[0])?.focus({preventScroll:true});
    if (active) reveal(active, get("infoBody"));
  }
  get("allIssues").onclick = () => {
    get("allIssues").focus({preventScroll:true});
    issueList();
  };
  get("about").onclick = () => explain(t("Run details"), out => {
    out.append(make("p", "note", t("Invented pages and scripted readings. No live model or uploads.")));
    facts(out, [["Document", label(doc.title)], ["Page", page.number], ["Reader", page.reader_version],
      ["Model", page.model], ["Model version", page.model_version], ["Call ID", page.call_id],
      ["Original", page.source.copy_version], ["Reading copy", page.copy_version],
      ["Prompt tokens", page.usage.prompt_tokens], ["Completion tokens", page.usage.completion_tokens],
      ["Total tokens", page.usage.total_tokens]]);
    if (pack.amount_method) facts(out, [["Printed number", pack.amount_method]]);
    out.append(make("h3", "", t("Reading the evidence")),
      make("p", "note", t("A solid outline follows the selection. Blue dashes show linked word boxes. A field or cell can extend beyond its words.")),
      make("p", "note", t("Bounds are pixels from the top left of the visible image. Right and bottom edges are excluded.")),
      make("p", "note", t("Scores are scripted. A high score or a missing warning can still hide an error. Suggestions never replace a reading.")));
  });
  get("results").hidden = !pack.metrics;
  get("results").onclick = () => explain(t("Test results"), out => {
    const m = pack.metrics;
    out.append(make("p", "note", t("The evaluator checks synthetic pages against reference text and positions.")));
    facts(out, [["Exact pages", m.exact_pages + " / " + m.pages], ["Exact words", m.exact_words + " / " + m.words],
      ["Numeric errors", m.numeric_errors], ["Silent numeric errors", m.silent_numeric_errors]]);
    out.append(make("p", "note", t("A silent error has no warning or only partial coverage. Scripted results cannot establish live accuracy.")));
  });
  get("keys").onclick = () => explain(t("Keyboard shortcuts"), out => {
    const rows = make("dl", "shortcutList");
    for (const [key, ...shortcuts] of [
      ["Find a document","/"], ["All issues","I"], ["Previous or next item","←","→"], ["First or last item","Home","End"],
      ["Previous or next page","PgUp","PgDn"], ["Switch image","V"], ["Show outlines","B"],
      ["Zoom out or in","−","+"], ["Fit page","0"], ["Close","Esc"]]) {
      const dd = make("dd");
      for (const shortcut of shortcuts) dd.append(make("kbd", "", shortcut));
      rows.append(make("dt", "", t(key)), dd);
    }
    out.append(rows, make("p", "note", t("Tab to the selected reading. Use the arrow keys to move within a tab or across the tab bar.")));
  });
  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey ||
        event.isComposing || info.open || drawer.open || event.target === get("find")) return;
    const action = {
      "/":browse, "i":issueList, "0":() => zoom(null), "+":() => stepZoom(1.25), "=":() => stepZoom(1.25),
      "-":() => stepZoom(.8), "v":() => switchImage(state.version === "copy" ? "source" : "copy"),
      "b":() => get("boxes").click(), "pagedown":() => stepPage(1), "pageup":() => stepPage(-1)
    }[event.key.toLowerCase()];
    if (action) {
      event.preventDefault();
      action();
      if (document.activeElement === document.body && event.target !== document.body)
        get(state.tab + "Tab").focus();
    }
  });

  const labels = Array.from(document.querySelectorAll("[data-ui]"), el => [el, el.textContent]);
  function translate() {
    document.documentElement.lang = state.language;
    document.title = t("Document Reader") + " · Comptech";
    const toggle = get("language");
    toggle.lang = state.language === "en" ? "bn" : "en";
    toggle.textContent = toggle.lang === "bn" ? "বাংলা" : "English";
    toggle.title = toggle.lang === "bn" ? "বাংলায় দেখুন" : "View in English";
    for (const [el, key] of labels) el.textContent = t(key);
    for (const el of document.querySelectorAll("[data-hint],[data-name]")) {
      const name = t(el.dataset.hint || el.dataset.name);
      el.setAttribute("aria-label", name);
      if (el.dataset.hint) el.title = name;
    }
    get("find").placeholder = t("Find a document");
    get("allIssues").setAttribute("aria-label", t("All issues") + " · " + issueCount);
    get("allIssues").title = t("All issues") + " (I)";
    announce("");
  }
  get("language").onclick = () => {
    state.language = state.language === "en" ? "bn" : "en";
    translate();
    documents();
    thumbnails();
    pageBar();
    panel();
  };
  translate();
  document.querySelector("header").hidden = false;
  document.querySelector("main").hidden = false;
  const start = pack.amount_method && pack.documents.find(d => d.pages.some(hasDifference));
  function hasDifference(p) {
    return p.fields.some(f => f.amount_check?.status === "differs") ||
      p.tables.some(t => t.cells.some(c => c.amount_check?.status === "differs"));
  }
  if (start) openPage(start, start.pages.findIndex(hasDifference));
  else openPage(pack.documents[0], 0);
  new ResizeObserver(size).observe(viewport);
})();
