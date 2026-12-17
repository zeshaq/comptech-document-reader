// Shared offline browser check. Identify occurrences by their positions in the
// pack, including repeated titles, labels and multiple claims on a single word.
async function inspectIssues() {
  const get = id => document.getElementById(id);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const pack = JSON.parse(get("pack").textContent);
  const groups = pack.documents.flatMap((doc,d) => doc.pages.flatMap((page,p) => {
    if (!page.issues.length) return [];
    const cells = page.tables.flatMap(t => [...t.cells].sort((a,b) => a.row-b.row || a.column-b.column));
    const rows = page.issues.map((issue,i) => {
      const table = page.tables.find(t => t.cells.some(c => c.id === issue.cell_id));
      const values = table ? cells : page.fields;
      const owner = values.find(v => v.id === (table ? issue.cell_id : issue.field_id));
      return {doc,page,p,issue,i,table,owner,ordinal:values.indexOf(owner)};
    });
    return [{doc,d,page,rows}];
  }));
  const expected = groups.flatMap(group => group.rows);
  const info = get("info"), find = get("find"), image = get("image"), opener = get("allIssues");
  const lang = () => document.documentElement.lang;
  const selected = () => document.querySelector('.choice[aria-pressed="true"]');
  const rows = () => all("#infoBody button.issueLink");
  let visits = 0;
  function check(ok, label) {
    if (!ok) throw new Error(["All issues", innerWidth, lang(), visits, label].join(" · "));
  }
  function key(key, options = {}) {
    const event = new KeyboardEvent("keydown", {key, bubbles:true, cancelable:true, ...options});
    document.activeElement.dispatchEvent(event);
    return event.defaultPrevented;
  }
  function visible(el, region) {
    const b = el.getBoundingClientRect(), a = region.getBoundingClientRect();
    return b.width && b.height && b.left >= a.left-1 && b.right <= a.right+1 &&
      b.top >= a.top-1 && b.bottom <= a.bottom+1;
  }
  function revealed(el, pane) {
    // A wrapped warning or a zoomed mark can exceed a phone's pane.
    // Check both ends of each oversized axis, then restore the view.
    const b = el.getBoundingClientRect(), a = pane.getBoundingClientRect();
    if (b.height <= a.height && b.width <= a.width) return visible(el,pane);
    const fits = (start,end,first,last) => end > start && start >= first-1 &&
      (end-start > last-first ? start <= first+5 : end <= last+1);
    if (!fits(b.left,b.right,a.left,a.right) || !fits(b.top,b.bottom,a.top,a.bottom)) return false;
    const {scrollLeft,scrollTop} = pane;
    pane.scrollBy(Math.max(0,Math.ceil(b.right-a.right)), Math.max(0,Math.ceil(b.bottom-a.bottom)));
    const end = el.getBoundingClientRect();
    pane.scrollTo(scrollLeft,scrollTop);
    return end.bottom > a.top && end.bottom <= a.bottom+1 && end.right > a.left && end.right <= a.right+1;
  }
  async function close(dialog, button) {
    const closed = new Promise(resolve => dialog.addEventListener("close", resolve, {once:true}));
    button.click();
    check(!dialog.open, "dialog still open");
    await closed;
  }
  function filter(text) {
    find.value = text;
    find.dispatchEvent(new Event("input"));
  }
  function open(current) {
    check(key("i") && info.open, "shortcut");
    const links = rows();
    const title = (lang() === "bn" ? "সব সতর্কতা" : "All issues") + " · " + expected.length;
    check(get("infoTitle").textContent === title && opener.getAttribute("aria-label") === title, "localized count");
    check(links.length === expected.length && !info.querySelector("img,canvas"), "issue count or images");
    const active = links.filter(el => el.getAttribute("aria-current") === "true");
    check(current < 0 ? !active.length : active.length === 1 && active[0] === links[current], "current occurrence");
    const first = links[Math.max(0,current)];
    if (first) check(document.activeElement === first && visible(first,get("infoBody")), "opening focus");
    return links;
  }
  async function inspectList(links) {
    const sections = all("#infoBody section.issueGroup");
    check(sections.length === groups.length && info.scrollWidth <= info.clientWidth+1, "page groups");
    if (!links.length) {
      const message = get("infoBody").querySelector("p.empty")?.textContent;
      check(message && (lang() === "bn" ? /ভুল/ : /wrong|error|miss/i).test(message), "empty caution");
      return;
    }
    const total = pack.documents.reduce((sum,doc) => sum + doc.pages.length, 0);
    check(info.querySelector(".issueSummary b").textContent.endsWith(groups.length + " / " + total), "page count");
    for (const [n,{doc,d,page,rows}] of groups.entries()) {
      const section = sections[n], title = section.querySelector("h3").textContent;
      const numbers = title.replace(doc.title[lang()], "").match(/\d+/g);
      check(title.includes(doc.title[lang()]) && numbers?.[0] === String(d+1) &&
        numbers.includes(String(page.number),1), "document and page identifiers");
      check(section.querySelectorAll(".issueLink").length === rows.length, "page occurrences");
    }
    for (const [n, {doc,issue,owner,table}] of expected.entries()) {
      const row = links[n], context = row.querySelector(".issueOwner")?.textContent;
      const name = row.getAttribute("aria-label");
      check(name?.includes(doc.title[lang()]) && name.includes(issue.label[lang()]) && name.includes(context) &&
        row.querySelector(".issueNumber").textContent === String(n+1), "issue identity");
      check(row.querySelector(".issueTitle")?.textContent === issue.label[lang()], "issue heading");
      if (owner) check(context?.includes(owner.label[lang()]), "owner label");
      if (table) check(context?.includes(table.label[lang()]), "table label");
      if (!owner && issue.refs.length && issue.refs.every(pair => pair[0] === issue.refs[0][0]))
        check(context?.includes((lang() === "bn" ? "লাইন " : "Line ") + (issue.refs[0][0]+1)), "line number");
      if (!issue.box) check(row.textContent.includes(lang() === "bn" ? "অবস্থান দেওয়া হয়নি" :
        "No position supplied"), "unlocated issue");
    }
    links[0].focus();
    const last = links.length-1;
    for (const [name,index] of [["End",last],["ArrowUp",Math.max(0,last-1)],["ArrowDown",last],["Home",0]]) {
      key(name);
      check(document.activeElement === links[index], name + " focus");
      // Offscreen WebKit may scroll the focused button on a later display update.
      const shown = () => visible(links[index],get("infoBody"));
      for (let n = 0; n < 20 && !shown(); n++) await new Promise(resolve => setTimeout(resolve,20));
      check(shown(), name + " scrolling");
    }
  }
  function evidence({page,issue,i,table,owner,ordinal}) {
    const current = () => selected() === all("#issues .choice")[i] && selected() === document.activeElement;
    function back(related) {
      all("#details .jump.issue")[related.indexOf(issue)].click();
      check(current(), "reverse link");
    }
    if (owner) {
      const link = all("#details .related .jump").find(el => el.textContent === owner.label[lang()]);
      check(link, "owner link");
      link.click();
      check(selected() === all(table ? "#tables .choice" : "#fields .choice")[ordinal] &&
        selected() === document.activeElement, "owner selection");
      back(page.issues.filter(other => (table ? other.cell_id : other.field_id) === owner.id));
    }
    for (const [n,[line,word]] of issue.refs.entries()) {
      const link = all("#details .related .jump").filter(el => el.querySelector(".raw"))[n];
      check(link?.textContent === page.lines[line].words[word].text, "word link");
      link.click();
      check(selected() === all("#text .lineRow")[line].querySelectorAll(".word")[word] &&
        selected() === document.activeElement, "word occurrence");
      back(page.issues.filter(other => other.refs.some(([l,w]) => l === line && w === word)));
    }
  }
  opener.focus();
  for (const guard of ["ctrlKey","altKey","metaKey","isComposing"])
    check(!key("i", {[guard]:true}) && !info.open, guard);
  get("keys").click();
  const help = get("infoBody").textContent;
  check(!key("i") && get("infoBody").textContent === help && info.open, "modal guard");
  await close(info,get("dismiss"));
  opener.focus();
  key("/");
  check(document.activeElement === find && !key("i") && !info.open, "search guard");
  if (get("drawer").open) await close(get("drawer"),get("closeLibrary"));
  for (const language of ["en","bn"]) {
    if (lang() !== language) get("language").click();
    for (const version of ["copy","source"]) {
      get(version).click();
      get("fieldsTab").click();
      check(visible(opener,document.querySelector("header")) &&
        get("allIssueCount").textContent === String(expected.length), "header count");
      filter("__unmatched__");
      const before = selected(), src = image.src;
      opener.focus();
      await inspectList(open(-1));
      await close(info,get("dismiss"));
      check(selected() === before && image.src === src && find.value === "__unmatched__", "cancel");
      for (const [n,entry] of expected.entries()) {
        const {doc,page,p,issue,i} = entry;
        const query = n ? doc.title[language].normalize("NFD") : "__unmatched__";
        filter(query);
        if (!n) get("boxes").click();
        const links = open(n-1);
        await close(info, links[n]);
        await image.decode();
        const frame = version === "copy" ? page : page.source;
        check(lang() === language && image.src === "data:image/png;base64," + frame.image_base64 &&
          get(version).getAttribute("aria-pressed") === "true" && get("title").textContent === doc.title[language] &&
          get("pageCount").textContent === (p+1) + " / " + doc.pages.length, "page and image");
        check(find.value === (n ? query : "") && get("marks").hidden === !n, "filter and outline preference");
        if (!n) get("boxes").click();
        check(get("issuesTab").querySelector(".count").textContent === String(page.issues.length) &&
          selected() === all("#issues .choice")[i] && document.activeElement === selected() &&
          revealed(selected(),get("readings")), "selected issue");
        const region = document.querySelector("#marks .mark.issue.selected");
        const box = version === "copy" ? issue.box : issue.source_box;
        const label = get("details").querySelector(".bounds");
        check(box ? region?.dataset.index === String(i) && revealed(region,get("viewport")) &&
          label?.textContent === "[" + box.join(", ") + "] px" : !label && !region, "region");
        evidence(entry);
        visits++;
      }
      if (expected.length) {
        open(expected.length-1);
        await close(info,get("dismiss"));
        // A non-issue selection must reopen at a visible first row, even if
        // the previous dialog was scrolled to the final issue.
        get("fieldsTab").click();
        open(-1);
        await close(info,get("dismiss"));
      }
      filter("");
    }
  }
  return visits;
}

if (typeof module !== "undefined") module.exports = inspectIssues;
