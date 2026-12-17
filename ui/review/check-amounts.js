// Shared DOM check for both offline engines. Never included in a preview.
async function inspectAmounts({documentIndex, pageIndex}) {
  const get = id => document.getElementById(id);
  const pack = JSON.parse(get("pack").textContent);
  if (!pack.amount_method) return 0;
  const page = pack.documents[documentIndex].pages[pageIndex];
  const lang = document.documentElement.lang;
  const original = get("source").getAttribute("aria-pressed") === "true";
  const box = item => original ? item.source_box : item.box;
  const image = get("image"), details = get("details");
  const raster = document.createElement("canvas");
  raster.width = image.naturalWidth;
  raster.height = image.naturalHeight;
  const context = raster.getContext("2d", {willReadFrequently:true});
  context.drawImage(image, 0, 0);
  const same = (a,b) => a.length === b.length && a.every((v,i) => v === b[i]);
  let count = 0;
  function check(ok, name) {
    if (!ok) throw new Error([page.id, lang, original, count, name].join(" · "));
  }
  const grid = page.tables.flatMap(t => [...t.cells].sort((a,b) => a.row-b.row || a.column-b.column));
  for (const [tab, values] of [["fields",page.fields],["tables",grid]]) {
    for (const [index, value] of values.entries()) {
      const checkData = value.amount_check;
      if (!checkData) continue;
      get(tab+"Tab").click();
      get(tab).querySelectorAll(".choice")[index].click();
      const word = page.lines[checkData.line_index].words[checkData.word_index];
      const [x,y,r,b] = box(word);
      const expected = context.getImageData(x,y,r-x,b-y);
      async function verify() {
        const card = details.querySelector(".amountProof");
        check(card?.classList.contains(checkData.status), "result state");
        check(card.querySelector(".numberRead .raw").textContent === word.text, "numeric word");
        check(card.querySelector(".suggestedNumber .raw")?.textContent === checkData.candidate, "suggestion");
        check(!card.querySelector(".score"), "score leaked into comparison");
        check(card.querySelector(".bar span").textContent === get(original ? "source" : "copy").textContent,
              "image label");
        const canvas = card.querySelector("canvas");
        await image.decode();
        check(canvas.dataset.ready && canvas.width === r-x && canvas.height === b-y, "crop dimensions");
        const actual = canvas.getContext("2d").getImageData(0,0,r-x,b-y);
        check(same(expected.data,actual.data), "crop pixels");
      }
      await verify();
      const issue = page.issues.find(i => (tab === "fields" ? i.field_id : i.cell_id) === value.id &&
        ["amount_difference","amount_unconfirmed"].includes(i.code));
      if (issue) {
        const link = [...details.querySelectorAll(".jump.issue")].find(a => a.textContent === issue.label[lang]);
        link.click();
        await verify();
        check(get("issuesTab").getAttribute("aria-selected") === "true" &&
          details.querySelector(".bounds").textContent === "[" + box(value).join(", ") + "] px", "review area");
      }
      details.querySelector(".numberLink").click();
      await verify();
      check(get("textTab").getAttribute("aria-selected") === "true" &&
        details.querySelector(".score").textContent === String(word.score) &&
        details.querySelector(".bounds").textContent === "[" + box(word).join(", ") + "] px", "word evidence");
      get(tab+"Tab").click();
      check(get(tab).querySelectorAll(".choice")[index].getAttribute("aria-pressed") === "true", "return to area");
      for (const [i,j] of value.refs) {
        if (i === checkData.line_index && j === checkData.word_index) continue;
        const currency = page.lines[i].words[j];
        [...details.querySelectorAll(".jump")].find(link => link.textContent === currency.text).click();
        check(!details.querySelector(".amountProof"), "currency inherited a comparison");
        get(tab+"Tab").click();
        get(tab).querySelectorAll(".choice")[index].click();
      }
      count++;
    }
  }
  raster.width = 0;
  return count;
}

if (typeof module !== "undefined") module.exports = inspectAmounts;
