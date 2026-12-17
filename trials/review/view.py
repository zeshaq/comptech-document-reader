"""Project confirmed evidence for inspection. This module has no reference labels or readings."""
from reader.observations import cell_id
from .binding import subset
from .paper import label

_FRAME = "width", "height", "image_base64", "copy_version"
_TITLES = {
    "digit_difference": label("Printed digits differ from the reading", "ছাপা অঙ্কের সঙ্গে পাঠের অমিল"),
    "possible_swap": label("Two values may have traded places", "দুটি মানের স্থান বদলে থাকতে পারে"),
    "split": label("One code appears in separate pieces", "একটি কোড কয়েক ভাগে পড়া হয়েছে"),
    "merged": label("One reading spans two areas", "একটি পাঠ দুটি ঘর জুড়ে রয়েছে"),
    "crossing": label("Reading crosses a boundary", "পাঠ ঘরের সীমানা ছাড়িয়েছে"),
    "shared_word": label("More than one field claims this word", "একাধিক ঘরে একই শব্দ রয়েছে"),
    "unread_ink": label("Printed marks have no matching text", "ছাপা অংশের পাঠ পাওয়া যায়নি"),
    "word_without_ink": label("No printed marks under this reading", "এই পাঠের নিচে ছাপার চিহ্ন নেই"),
    "invalid_id": label("Check the identifier", "পরিচিতি নম্বর যাচাই করুন"),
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


def _issues(observed, frame):
    # Show one headline per occurrence and area. The extraction and JSON
    # preserve each underlying reason even when two share a headline.
    priority = ("merged", "split", "crossing", "multiple", "unexpected", "length", "unread_ink")
    seen = {}
    for item in observed["issues"]:
        area = frame.positions(item["box"])
        key = (item["field_id"], item["cell_id"], tuple(tuple(r) for r in item["refs"]),
               tuple(area["box"] or ()), item.get("line_index"))
        code = item["code"]
        rank = priority.index(code) if code in priority else len(priority)
        if key not in seen or rank < seen[key][0]:
            row = subset(item, "code", "field_id", "cell_id", "refs")
            title = _TITLES.get(code, _GENERIC)
            if "line_index" in item:
                n = item["line_index"]+1
                title = label(f"Line {n} · {title['en']}", f"লাইন {n} · {title['bn']}")
            seen[key] = (rank, dict(row, label=title, **area))
    return [row for rank, row in seen.values()]


def _value(value, key, title, frame):
    refs = [[w["line_index"], w["word_index"]] for w in value["words"]]
    return dict(subset(value, "kind", "status", "text", "normalized", "issues"),
                id=key, label=title, score=None, refs=refs, **frame.positions(value["box"]))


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
    trace = subset(page, "model", "model_version", "reader_version", "call_id", "usage")
    return dict(subset(frame.copy, *_FRAME), id=key, number=page["page"], lines=lines,
                source=subset(frame.original, *_FRAME), fields=fields, tables=tables,
                issues=_issues(observed, frame), **trace)
