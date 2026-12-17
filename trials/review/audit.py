"""Judge the printed layouts after all observations have been made."""
from collections import Counter
from unicodedata import normalize

from .paper import union
from .transport import require

# Expected occurrence, on the printed sheet, and any non-literal conversion.
# Neither keys nor scores below are needed by the observer or viewer.
_EXPECTED = {
    "invoice": {
        "invoice": (6, 0, 1, "00472"), "buyer": (7, 1, 3, None),
        "address": (8, 1, 4, None), "date": (9, 1, 2, "2026-12-17"),
        "total": (15, 1, 3, "4940.00"),
    },
    "dispatch": {
        "invoice": (5, 1, 2, "00472"), "buyer": (6, 1, 3, None), "address": (7, 1, 4, None),
    },
    "bank-form": {
        "name": (5, 1, 3, None), "address": (6, 1, 4, None), "date": (7, 1, 4, "2026-12-17"),
        "account": (9, 0, 1, "00172384"), "branch": (9, 1, 2, "0071"),
        "deposit": (11, 0, 2, "125400.50"),
    },
    "receipt": {
        "receipt": (5, 1, 2, "00913"), "date": (6, 1, 2, "2026-12-17"),
        "paid": (9, 1, 2, "230.00"),
    },
    "statement": {"account": (5, 1, 2, "00172384"), "name": (6, 1, 3, None)},
    "transfers": {
        "account": (5, 1, 2, "00172384"), "origin": (7, 0, 1, "0471"),
        "destination": (7, 1, 2, "0632"), "branch": (9, 0, 1, "0081"),
        "batch": (9, 1, 2, "0986"), "amount": (10, 1, 3, "1500.00"),
    },
}


def _located(words, actual, page):
    if len(words) != len(actual):
        return False
    for printed, item in zip(words, actual):
        i, j = item["line_index"], item["word_index"]
        if not (type(i) is type(j) is int and 0 <= i < len(page["lines"])
                and 0 <= j < len(page["lines"][i]["words"])):
            return False
        line = page["lines"][i]
        raw = line["words"][j]
        if (item["box"]["bounds"] != printed["box"] or item["text"] != printed["text"]
                or any(item[k] != raw[k] for k in ("text", "box", "confidence", "script"))
                or item["line_confidence"] != line["confidence"]):
            return False
    return True


def _index(rows, *keys):
    def key(item):
        return item[keys[0]] if len(keys) == 1 else tuple(item[k] for k in keys)
    result = {key(row): row for row in rows}
    require(len(result) == len(rows))
    return result


def _printed_cell(template, printed):
    """The printed controls use plain text, unsigned numbers and ISO dates."""
    j = printed["column"]
    kinds = set(template["kinds"][j:j+printed["column_span"]])
    kind = kinds.pop() if printed["row"] >= template["header_rows"] and len(kinds) == 1 else "text"
    raw = printed["text"]
    if not raw:
        return kind, None
    if kind == "text":
        return kind, normalize("NFC", raw)
    digits = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789", ",")
    return kind, raw.translate(digits)


def _in(box, region):
    x, y, r, b = box
    l, t, u, v = region
    return l <= x and t <= y and r <= u and b <= v


def inspect(paper, observed, page):
    """Check field assignments, grid topology, blank and merged cells, and value evidence."""
    result = observed["extraction"] if observed else {"fields": [], "tables": []}
    fields = _index(result["fields"], "id")
    tables = _index(result["tables"], "id")
    templates = _index(paper.fields, "id")
    grids = _index(paper.tables, "id")
    expected = _EXPECTED[paper.layout]
    counts = Counter(fields=len(expected), tables=len(paper.grids), cells=0, empty_cells=0,
                     spanning_cells=0, exact_fields=0, exact_tables=0, located_cells=0,
                     exact_cells=0, extra_fields=len(fields.keys()-expected.keys()),
                     extra_tables=len(tables.keys()-paper.grids.keys()), extra_cells=0)
    for key, (i, j, stop, canonical) in expected.items():
        words = paper.lines[i]["words"][j:stop]
        raw = " ".join(w["text"] for w in words)
        value = fields.get(key)
        spec = templates[key]
        labelled = "labels" in spec
        bounds = union([w["box"] for w in words]) if labelled else spec["bounds"]
        anchors = paper.lines[i]["words"][:j] if labelled else []
        if (value and value["status"] == "observed" and value["text"] == raw
                and value["kind"] == spec["kind"] and value["box"]["bounds"] == bounds
                and _located(words, value["words"], page)
                and _located(anchors, value["anchors"], page)
                and value["normalized"] == (canonical or normalize("NFC", raw))):
            counts["exact_fields"] += 1
    for key, grid in paper.grids.items():
        table = tables.get(key)
        cells = _index(table["cells"], "row", "column") if table else {}
        shape = (table and table["box"] and table["box"]["bounds"] == grid["box"]
                 and table["rows"] == grid["rows"] and table["columns"] == grid["columns"]
                 and len(table["cells"]) == len(grid["cells"]) == len(cells))
        for printed in grid["cells"]:
            counts["cells"] += 1
            counts["empty_cells"] += int(not printed["text"])
            counts["spanning_cells"] += int(printed["row_span"] * printed["column_span"] > 1)
            cell = cells.pop((printed["row"], printed["column"]), None)
            if not (cell and cell["box"]["bounds"] == printed["box"]
                    and cell["row_span"] == printed["row_span"]
                    and cell["column_span"] == printed["column_span"]):
                shape = False
                continue
            counts["located_cells"] += 1
            words = [w for line in paper.lines for w in line["words"] if _in(w["box"], printed["box"])]
            kind, conversion = _printed_cell(grids[key], printed)
            if (cell["status"] == ("observed" if words else "empty")
                    and cell["kind"] == kind and cell["normalized"] == conversion
                    and cell["text"] == printed["text"] and _located(words, cell["words"], page)):
                counts["exact_cells"] += 1
        counts["extra_cells"] += len(cells)
        counts["exact_tables"] += int(bool(shape))
    counts["extra_cells"] += sum(len(tables[k]["cells"]) for k in tables.keys()-paper.grids.keys())
    return counts
