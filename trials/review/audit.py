"""Judge the printed layouts after all observations have been made."""
from collections import Counter
from unicodedata import normalize

from reader import engine
from .binding import _same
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


def _extraction(observed, page):
    if observed is None:
        return {"fields": [], "tables": []}
    result = observed["extraction"]
    require(page.get("status") == "success" and type(page.get("page")) is int and page["page"] > 0
            and type(page.get("copy_version")) is str and page["copy_version"].strip()
            and _same(result.get("page"), page["page"])
            and _same(result.get("copy_version"), page["copy_version"]))
    for table in result["tables"]:
        # A failed search may retain an outline even without a single cell.
        if table["box"] is not None or table["cells"]:
            _bounds(table, page)
    return result


def _located(words, actual, page):
    if type(actual) is not list or len(words) != len(actual):
        return False
    for printed, item in zip(words, actual):
        if type(item) is not dict:
            return False
        i, j = item.get("line_index"), item.get("word_index")
        if not (type(i) is type(j) is int and 0 <= i < len(page["lines"])
                and 0 <= j < len(page["lines"][i]["words"])):
            return False
        line = page["lines"][i]
        raw = line["words"][j]
        # A stale word copied faithfully from a stale response still cannot
        # establish a link on this page. Check the frame against the page too.
        expected = dict(page=page["page"], copy_version=page["copy_version"],
                        coordinates="pixels-top-left", bounds=printed["box"])
        try:
            engine.check_script(printed["text"], raw.get("script"))
            engine.score(raw.get("confidence"))
            engine.score(line.get("confidence"))
        except ValueError:
            return False
        if (not _same(item.get("box"), expected) or not _same(item.get("text"), printed["text"])
                or any(not _same(item.get(k), raw.get(k))
                       for k in ("text", "box", "confidence", "script"))
                or not _same(item.get("line_confidence"), line["confidence"])):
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


def _exact_cell(paper, page, template, printed, cell):
    words = [w for line in paper.lines for w in line["words"] if _in(w["box"], printed["box"])]
    kind, conversion = _printed_cell(template, printed)
    return (cell["status"] == ("observed" if words else "empty")
            and cell["kind"] == kind and cell["normalized"] == conversion
            and cell["text"] == printed["text"] and _located(words, cell["words"], page))


def inspect(paper, observed, page):
    """Check field assignments, grid topology, blank and merged cells, and value evidence."""
    result = _extraction(observed, page)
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
                and value["kind"] == spec["kind"] and _same(_bounds(value, page), bounds)
                and _located(words, value["words"], page)
                and _located(anchors, value["anchors"], page)
                and value["normalized"] == (canonical or normalize("NFC", raw))):
            counts["exact_fields"] += 1
    for key, grid in paper.grids.items():
        table = tables.get(key)
        cells = _cells(table) if table else {}
        shape = (table and table["box"] and _same(table["box"]["bounds"], grid["box"])
                 and table["rows"] == grid["rows"] and table["columns"] == grid["columns"]
                 and len(table["cells"]) == len(grid["cells"]) == len(cells))
        for printed in grid["cells"]:
            counts["cells"] += 1
            counts["empty_cells"] += int(not printed["text"])
            counts["spanning_cells"] += int(printed["row_span"] * printed["column_span"] > 1)
            cell = cells.pop((printed["row"], printed["column"]), None)
            if not (cell and _same(_bounds(cell, page), printed["box"])
                    and cell["row_span"] == printed["row_span"]
                    and cell["column_span"] == printed["column_span"]):
                shape = False
                continue
            counts["located_cells"] += 1
            if _exact_cell(paper, page, grids[key], printed, cell):
                counts["exact_cells"] += 1
        counts["extra_cells"] += len(cells)
        counts["exact_tables"] += int(bool(shape))
    counts["extra_cells"] += sum(len(tables[k]["cells"]) for k in tables.keys()-paper.grids.keys())
    return counts


def _bounds(item, page):
    """Only compare rectangles in the same page and copy frame."""
    box = item["box"]
    require(type(box) is dict and type(box.get("page")) is int and box["page"] == page["page"]
            and box.get("copy_version") == page["copy_version"]
            and box.get("coordinates") == "pixels-top-left")
    rect = box.get("bounds")
    require(type(rect) is list and len(rect) == 4 and all(type(n) is int for n in rect)
            and 0 <= rect[0] < rect[2] and 0 <= rect[1] < rect[3])
    return rect


def _cells(grid):
    require(type(grid["cells"]) is list)
    minimum = 1 if grid["cells"] else 0
    for key in ("rows", "columns"):
        require(type(grid[key]) is int and grid[key] >= minimum)
    for cell in grid["cells"]:
        for key in ("row", "column"):
            require(type(cell[key]) is int and cell[key] >= 0)
            span = cell[key + "_span"]
            require(type(span) is int and span >= 1)
    return _index(grid["cells"], "row", "column")


def _table_counts(paper, observed, page):
    """Pair tables first. A text match can neither move nor rescue a border."""
    templates = _index(paper.tables, "id")
    require(templates.keys() == paper.grids.keys())
    expected = {key: _cells(grid) for key, grid in paper.grids.items()}
    counts = Counter(pages=1, failed_pages=int(observed is None),
                     tables=len(expected), detected_tables=0, unresolved_tables=0,
                     located_tables=0, exact_tables=0,
                     cells=sum(map(len, expected.values())), detected_cells=0, unresolved_cells=0,
                     located_cells=0, raw_text_cells=0, located_text_cells=0, exact_cells=0)
    found = _index(_extraction(observed, page)["tables"], "id")
    for key, table in found.items():
        require(type(key) is str and key)
        predicted = _cells(table)
        if not predicted:
            # An unanswered search is not a predicted grid, even when the
            # detector retained an outline explaining its refusal.
            counts["unresolved_tables"] += 1
            continue
        counts["detected_tables"] += 1
        counts["detected_cells"] += len(predicted)
        for cell in predicted.values():
            _bounds(cell, page)
            require(cell["status"] in ("observed", "empty", "missing", "ambiguous", "invalid"))
            counts["unresolved_cells"] += int(cell["status"] not in ("observed", "empty"))
        if key not in expected or not _same(paper.grids[key]["box"], table["box"]["bounds"]):
            continue
        counts["located_tables"] += 1
        grid = paper.grids[key]
        located = 0
        for pos in expected[key].keys() & predicted.keys():
            printed, cell = expected[key][pos], predicted[pos]
            # Same address, independent of the cell's own span and borders.
            raw = printed["text"] == cell["text"]
            counts["raw_text_cells"] += int(raw)
            if (not _same(printed["box"], cell["box"]["bounds"]) or printed["row_span"] != cell["row_span"]
                    or printed["column_span"] != cell["column_span"]):
                continue
            located += 1
            counts["located_text_cells"] += int(raw)
            counts["exact_cells"] += int(_exact_cell(paper, page, templates[key], printed, cell))
        counts["located_cells"] += located
        counts["exact_tables"] += int(located == len(expected[key]) == len(predicted)
                                      and all(table[k] == grid[k] for k in ("rows", "columns")))
    for unit in ("tables", "cells"):
        counts["missing_" + unit] = counts[unit] - counts["located_" + unit]
        counts["extra_" + unit] = counts["detected_" + unit] - counts["located_" + unit]
    return counts


def _rates(counts):
    row = dict(counts)
    for label, matches, unit in (
            ("table", "located_tables", "tables"), ("grid", "exact_tables", "tables"),
            ("structure", "located_cells", "cells"), ("raw_text", "raw_text_cells", "cells"),
            ("located_text", "located_text_cells", "cells"), ("value", "exact_cells", "cells")):
        predicted = counts["detected_" + unit]
        row[label + "_precision"] = counts[matches] / predicted if predicted else None
        row[label + "_recall"] = counts[matches] / counts[unit] if counts[unit] else None
    return row


def metrics(assessments):
    """Pool matched and unmatched counts before computing each ratio."""
    pages, total = {}, Counter()
    for key, paper, observed, page in assessments:
        require(type(key) is str and key and key not in pages)
        counts = _table_counts(paper, observed, page)
        pages[key] = _rates(counts)
        total.update(counts)
    require(pages)
    return dict(version="table-metrics-v1", total=_rates(total), pages=pages)
