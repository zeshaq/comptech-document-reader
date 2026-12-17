"""Project confirmed evidence for inspection. This module has no reference labels or readings."""
from reader import amounts, digits
from reader.observations import cell_id
from .binding import subset
from .paper import label
from .transport import require

_FRAME = "width", "height", "image_base64", "copy_version"
_TITLES = {
    "amount_difference": label("Printed number differs from the reading", "ছাপা সংখ্যার সঙ্গে পাঠের অমিল"),
    "amount_unconfirmed": label("Check the printed number", "ছাপা সংখ্যাটি যাচাই করুন"),
    "digit_difference": label("Printed digits differ from the reading", "ছাপা অঙ্কের সঙ্গে পাঠের অমিল"),
    "possible_swap": label("Two values may have traded places", "দুটি মানের স্থান বদলে থাকতে পারে"),
    "split": label("One code appears in separate pieces", "একটি কোড কয়েক ভাগে পড়া হয়েছে"),
    "merged": label("One reading spans two areas", "একটি পাঠ দুটি ঘর জুড়ে রয়েছে"),
    "crossing": label("Reading crosses a boundary", "পাঠ ঘরের সীমানা ছাড়িয়েছে"),
    "shared_word": label("More than one field claims this word", "একাধিক ঘরে একই শব্দ রয়েছে"),
    "unread_ink": label("Printed marks have no matching text", "ছাপা অংশের পাঠ পাওয়া যায়নি"),
    "word_without_ink": label("No printed marks under this reading", "এই পাঠের নিচে ছাপার চিহ্ন নেই"),
    "invalid_id": label("Check the identifier", "পরিচিতি নম্বর যাচাই করুন"),
    "ambiguous_date": label("Date has two possible readings", "তারিখটি দুইভাবে পড়া যায়"),
    "invalid_date": label("Check the date", "তারিখ যাচাই করুন"),
    "invalid_amount": label("Check the amount", "টাকার পরিমাণ যাচাই করুন"),
    "invalid_number": label("Check the number", "সংখ্যা যাচাই করুন"),
    "value_limit": label("Value too long to convert", "মানটি প্রমিত রূপে বদলানোর জন্য অতিরিক্ত দীর্ঘ"),
    "fused_label": label("Label and value appear in one word", "শিরোনাম ও মান একই শব্দে পড়া হয়েছে"),
    "label_geometry": label("Check the position of the label", "শিরোনামের অবস্থান যাচাই করুন"),
    "unexpected_label": label("Another label may be present", "অন্য একটি শিরোনাম থাকতে পারে"),
    "value_outside_area": label("Value extends outside the field", "মান ঘরের সীমানা ছাড়িয়েছে"),
    "unlinked_word": label("Word has no clear field", "শব্দটি কোন ঘরের তা স্পষ্ট নয়"),
    "word_order": label("Check the word order", "শব্দের ক্রম যাচাই করুন"),
    "overlapping_words": label("Word boxes overlap", "শব্দের সীমানা পরস্পরের ওপর পড়েছে"),
    "missing_table": label("Table not found", "সারণি পাওয়া যায়নি"),
    "ambiguous_table": label("Table assignment is unclear", "কোন সারণিটি প্রযোজ্য তা স্পষ্ট নয়"),
    "shape_mismatch": label("Table differs from the template", "সারণিটি নমুনার সঙ্গে মেলেনি"),
    "irregular_grid": label("Check the cell borders", "ঘরের সীমানা যাচাই করুন"),
    "overlapping_tables": label("Tables overlap", "সারণিগুলো পরস্পরের ওপর পড়েছে"),
    "length": label("Unexpected number of digits", "অঙ্কের সংখ্যা মেলেনি"),
    "multiple": label("Several codes in one area", "একটি ঘরে একাধিক কোড"),
    "unexpected": label("Unexpected characters in a code", "কোডে অপ্রত্যাশিত অক্ষর"),
    "required": label("Required value missing", "প্রয়োজনীয় মান অনুপস্থিত"),
    "missing_label": label("Could not find the label", "শিরোনাম পাওয়া যায়নি"),
    "missing_value": label("Value missing after label", "শিরোনামের পরে মান নেই"),
    "duplicate_label": label("Multiple matching labels", "একাধিক শিরোনাম মিলেছে"),
    "line_conflict": label("Line text and words disagree", "লাইন ও শব্দের পাঠ মিলছে না"),
    "unconfirmed": label("Digit check unavailable", "অঙ্ক যাচাই করা যায়নি"),
}
_GENERIC = label("Check the captured evidence", "পাঠ ও ছবি যাচাই করুন")


def _issues(observed, frame, labels):
    # Show one headline per occurrence and area. The extraction and JSON
    # preserve each underlying reason even when two share a headline.
    priority = ("merged", "crossing", "split", "multiple", "unexpected", "length", "unread_ink",
                "amount_difference", "amount_unconfirmed")
    seen = {}
    for item in observed["issues"]:
        area = frame.positions(item["box"])
        code = item["code"]
        table = item.get("table_id")
        key = (item["field_id"], item["cell_id"], table, tuple(tuple(r) for r in item["refs"]),
               tuple(area["box"] or ()), item.get("line_index"), code if not area["box"] else None)
        rank = priority.index(code) if code in priority else len(priority)
        if key not in seen or rank < seen[key][0]:
            row = subset(item, "code", "field_id", "cell_id", "refs")
            title = _TITLES.get(code, _GENERIC)
            if table is not None:
                title = {lang: f"{labels[table][lang]} · {text}" for lang, text in title.items()}
            if "line_index" in item:
                n = item["line_index"]+1
                title = label(f"Line {n} · {title['en']}", f"লাইন {n} · {title['bn']}")
            seen[key] = (rank, dict(row, label=title, **area))
    return [row for rank, row in seen.values()]


def _value(value, key, title, frame):
    refs = [[w["line_index"], w["word_index"]] for w in value["words"]]
    data = dict(subset(value, "kind", "status", "text", "normalized", "issues"),
                id=key, label=title, score=None, refs=refs, **frame.positions(value["box"]))
    if value.get("anchors"):
        data["anchor_refs"] = [[w["line_index"], w["word_index"]] for w in value["anchors"]]
    return data


def _table(table, title, frame):
    cells = []
    for cell in table["cells"]:
        y, x = cell["row"]+1, cell["column"]+1
        name = label(f"Row {y}, column {x}", f"সারি {y}, কলাম {x}")
        data = _value(cell, cell_id(table, cell), name, frame)
        data.update(subset(cell, "row", "column", "row_span", "column_span"))
        cells.append(data)
    return dict(subset(table, "id", "rows", "columns"),
                label=title, cells=cells, **frame.positions(table["box"]))


def _amounts(report, fields, tables, page):
    """Bind the ordered checks before removing their page and owner IDs."""
    require(type(report) is dict and report.keys() == {"method", "page", "copy_version", "items"}
            and report["method"] == amounts.METHOD and type(report["page"]) is int
            and report["page"] == page["page"] and report["copy_version"] == page["copy_version"]
            and type(report["items"]) is list)
    owners = [(f["id"], None, f) for f in fields]
    owners.extend((None, c["id"], c) for t in tables for c in t["cells"])
    expected = (row for row in owners if row[2]["kind"] in amounts.KINDS and row[2]["status"] == "observed")
    for (field, cell, target), item in zip(expected, report["items"], strict=True):
        require(type(item) is dict and {"field_id", "cell_id", "line_index", "word_index", "status"} <= item.keys()
                and (item["field_id"], item["cell_id"]) == (field, cell)
                and type(item["line_index"]) is int and type(item["word_index"]) is int)
        numeric = [[i, j] for i, j in target["refs"] if
                   any(c in digits.NATIVES for c in page["lines"][i]["words"][j]["text"])]
        require(numeric == [[item["line_index"], item["word_index"]]])
        target["amount_check"] = {k: v for k, v in item.items() if k not in ("field_id", "cell_id")}


def project(key, page, observed, labels, frame):
    checks = {(c["line_index"], c["word_index"]): c for c in observed["checks"]["items"]}
    lines = []
    for i, line in enumerate(page["lines"]):
        words = [dict(subset(w, "text", "script"), score=w["confidence"],
                      check=checks.get((i, j)), **frame.positions(w["box"]))
                 for j, w in enumerate(line["words"])]
        lines.append(dict(text=line["text"], score=line["confidence"],
                          words=words, **frame.positions(line["box"])))
    result = observed["extraction"]
    fields = [_value(f, f["id"], labels[f["id"]], frame) for f in result["fields"]]
    tables = [_table(t, labels[t["id"]], frame) for t in result["tables"] if t["cells"]]
    if "amount_checks" in observed:
        _amounts(observed["amount_checks"], fields, tables, page)
    trace = subset(page, "model", "model_version", "reader_version", "call_id", "usage")
    return dict(subset(frame.copy, *_FRAME), id=key, number=page["page"], lines=lines,
                source=subset(frame.original, *_FRAME), fields=fields, tables=tables,
                issues=_issues(observed, frame, labels), **trace)
