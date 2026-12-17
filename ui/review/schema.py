"""Only the synthetic display contract may enter the local HTML bundle."""
import re

from reader import amount_shapes, amounts as amount_rules, digits, png
from reader.extraction._normalize import normalize

VERSION = "review-v1"
_FRAME = "width height image_base64 copy_version"
_VALUE = "id label kind status text normalized score box source_box refs issues"
_KINDS = {"text", "name", "address", "date", "id", "number", "amount"}
_STATUS = {"observed", "empty", "missing", "ambiguous", "invalid"}
_AMOUNT_ISSUES = {"differs": "amount_difference", "inconclusive": "amount_unconfirmed"}
_AMOUNT_REASONS = {"unsupported_token", "length_limit", "box_limit", "page_limit", "low_contrast",
                   "segmentation", "geometry", "ambiguous", "unavailable", "line_conflict"}


def _require(valid):
    if not valid:
        raise ValueError("Invalid synthetic review evidence")


def _keys(obj, names):
    _require(type(obj) is dict and obj.keys() == set(names.split()))


def _list(items):
    _require(type(items) is list)
    return items


def _name(s):
    _require(type(s) is str and s.strip())


def _label(label):
    _keys(label, "en bn")
    for text in label.values():
        _name(text)


def _count(n, minimum=0):
    _require(type(n) is int and minimum <= n <= 2**53 - 1)


def _unique(ids, key):
    _name(key)
    _require(key not in ids)
    ids.add(key)


def _image(frame):
    _name(frame["copy_version"])
    w, h = frame["width"], frame["height"]
    _count(w, 1)
    _count(h, 1)
    _require(png.validate(frame["image_base64"]) == (w, h))


def _inside(box, outer):
    _require(len(_list(box)) == 4 and all(type(n) is int for n in box))
    l, t, r, b = box
    x, y, u, v = outer
    _require(x <= l < r <= u and y <= t < b <= v)


def _bounds(item, page, outer=None, optional=False):
    if optional and item["box"] is None and item["source_box"] is None:
        return
    for key, frame in (("box", page), ("source_box", page["source"])):
        _inside(item[key], outer[key] if outer else (0, 0, frame["width"], frame["height"]))


def _comparison(check, text, line, word):
    if check is None:
        return
    for key, i in (("line_index", line), ("word_index", word)):
        _count(check[key])
        _require(check[key] == i)
    common = "line_index word_index status"
    state = check["status"]
    if len(text) > digits.MAX_LENGTH:
        _keys(check, common + " reason")
        _require(state == "inconclusive" and check["reason"] == "length_limit")
        return
    common += " observed"
    _require(check["observed"] == digits.describe(text))
    if state == "inconclusive":
        _keys(check, common + " reason")
        _name(check["reason"])
    elif state == "agrees":
        _keys(check, common)
        _require(check["observed"] is not None)
    else:
        _keys(check, common + " candidate indices change")
        alt = check["candidate"]["text"]
        _require(state == "differs" and type(alt) is str and len(alt) == len(text) and alt != text)
        decimal = digits.describe(alt)
        _require(decimal and check["candidate"] == dict(text=alt, **decimal))
        _require(all(type(i) is int for i in _list(check["indices"])))
        _require(check["indices"] == [i for i, (a, b) in enumerate(zip(text, alt)) if a != b])
        _require(check["change"] == digits.change(text, alt))


def _lines(page):
    positions = {}
    for i, line in enumerate(_list(page["lines"])):
        _keys(line, "text score box source_box words")
        _bounds(line, page)
        for j, word in enumerate(_list(line["words"])):
            _keys(word, "text script score box source_box check")
            _bounds(word, page, line)
            _name(word["script"])
            _comparison(word["check"], word["text"], i, j)
            positions[i, j] = word
        for item in (line, *line["words"]):
            _name(item["text"])
            _require(type(item["score"]) in (int, float) and 0 <= item["score"] <= 1)
    return positions


def _occurrences(refs, positions):
    previous = (-1, -1)
    for pair in _list(refs):
        _require(len(_list(pair)) == 2 and all(type(n) is int for n in pair))
        current = tuple(pair)
        _require(current in positions and previous < current)
        previous = current
        yield current, positions[current]


def _links(item, positions, *, crossing=False):
    _label(item["label"])
    tokens = []
    for _, word in _occurrences(item["refs"], positions):
        tokens.extend(word["text"].split())
        for key in ("box", "source_box"):
            if crossing:
                a, b = word[key], item[key]
                _require(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])
            else:
                _inside(word[key], item[key])
    return tokens


def _amount(item, positions):
    """Bind one comparison to the actual numeric word, never the currency or label."""
    check = item["amount_check"]
    i, j = check["line_index"], check["word_index"]
    _count(i)
    _count(j)
    numeric = [pair for pair in item["refs"] if re.search("[0-9০-৯]", positions[tuple(pair)]["text"])]
    _require(numeric == [[i, j]])
    state = check["status"]
    common = "line_index word_index status"
    if state == "inconclusive":
        _keys(check, common + " reason")
        _require(check["reason"] in _AMOUNT_REASONS)
        return

    def token(text):
        _require(type(text) is str and len(text) <= amount_shapes.MAX_GLYPHS and re.fullmatch(r"[+−-]?[0-9০-৯.,]+", text)
                 and normalize(item["kind"], text)[1] is None)

    # A sign attached to a separate currency is outside this crop. It cannot
    # be verified by a conclusive comparison of the numeric word alone.
    _require(not any(re.search("[+−-]", positions[tuple(p)]["text"]) for p in item["refs"] if p != [i, j]))
    word = positions[i, j]
    text = word["text"]
    token(text)
    if state == "agrees":
        _keys(check, common)
    else:
        _keys(check, common + " candidate")
        _require(state == "differs" and check["candidate"] != text)
        token(check["candidate"])
    prior = word["check"]
    if prior:
        _require(prior.get("reason") != "line_conflict")
        if prior["status"] != "inconclusive":
            _require(prior["status"] == state and
                     (state == "agrees" or prior["candidate"]["text"] == check["candidate"]))


def _value(item, page, ids, positions, amounts, table=None):
    extra = " row column row_span column_span" if table else ""
    checked = amounts and item["status"] == "observed" and item["kind"] in amount_rules.KINDS
    if checked:
        extra += " amount_check"
    if table is None and "anchor_refs" in item:
        extra += " anchor_refs"
        for pair, _ in _occurrences(item["anchor_refs"], positions):
            _require(list(pair) not in item["refs"])
    _keys(item, _VALUE + extra)
    _unique(ids, item["id"])
    state = item["status"]
    _bounds(item, page, table, optional=not table and state in ("missing", "ambiguous"))
    _require(item["kind"] in _KINDS and item["status"] in _STATUS)
    _require(type(item["text"]) is str and item["score"] is None)
    for code in _list(item["issues"]):
        _name(code)
    crossing = state == "ambiguous" and "crossing" in item["issues"]
    tokens = _links(item, positions, crossing=crossing)
    _require(tokens == item["text"].split())
    if state in ("empty", "missing"):
        _require(not tokens and not item["text"])
    if state in ("observed", "invalid"):
        _require(tokens)
    if state == "observed":
        canonical, reason = normalize(item["kind"], item["text"])
        _require(reason is None and item["normalized"] == canonical)
        if checked:
            _amount(item, positions)
    else:
        _require(item["normalized"] is None)


def _grid(table, page, cells, positions, amounts):
    _keys(table, "id label box source_box rows columns cells")
    _label(table["label"])
    _bounds(table, page)
    rows, columns = table["rows"], table["columns"]
    _count(rows, 1)
    _count(columns, 1)
    _require(rows * columns <= 65534)
    used = set()
    for cell in _list(table["cells"]):
        _value(cell, page, cells, positions, amounts, table)
        for key in ("row", "column"):
            _count(cell[key])
            _count(cell[key + "_span"], 1)
        r, c = cell["row"], cell["column"]
        stop_r, stop_c = r + cell["row_span"], c + cell["column_span"]
        _require(stop_r <= rows and stop_c <= columns and cell["column_span"] <= 1000)
        for i in range(r, stop_r):
            for j in range(c, stop_c):
                _require((i, j) not in used)
                used.add((i, j))
    _require(len(used) == rows * columns)


def _page(page, amounts):
    _keys(page, _FRAME + " id number source lines fields tables issues model model_version reader_version call_id usage")
    _keys(page["source"], _FRAME)
    _image(page)
    _image(page["source"])
    for key in ("model", "model_version", "reader_version", "call_id"):
        _name(page[key])
    usage = page["usage"]
    _keys(usage, "prompt_tokens completion_tokens total_tokens")
    for n in usage.values():
        _count(n)
    _require(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"])
    positions = _lines(page)
    fields, tables, cells = set(), set(), set()
    for field in _list(page["fields"]):
        _value(field, page, fields, positions, amounts)
    for table in _list(page["tables"]):
        _unique(tables, table["id"])
        _grid(table, page, cells, positions, amounts)
    values = {(f["id"], None): f for f in page["fields"]}
    values.update({(None, c["id"]): c for t in page["tables"] for c in t["cells"]})
    expected = {}
    checked = set()
    for key, value in values.items():
        if "amount_check" in value:
            check = value["amount_check"]
            occurrence = (check["line_index"], check["word_index"])
            _require(occurrence not in checked)
            checked.add(occurrence)
            if check["status"] in _AMOUNT_ISSUES:
                expected[key] = _AMOUNT_ISSUES[check["status"]]
    for issue in _list(page["issues"]):
        _keys(issue, "code label refs box source_box field_id cell_id")
        _name(issue["code"])
        _bounds(issue, page, optional=True)
        _links(issue, positions, crossing=issue["code"] in ("crossing", "shared_word", "length"))
        owner = issue["field_id"], issue["cell_id"]
        if issue["code"] in _AMOUNT_ISSUES.values():
            _require(expected.pop(owner, None) == issue["code"])
            _require(all(issue[k] == values[owner][k] for k in ("box", "source_box", "refs")))
        fused = issue["code"] == "fused_label"
        if fused:
            _require(issue["field_id"] is not None and len(issue["refs"]) == 1)
        if owner != (None, None):
            _require(owner in values)
            target = values[owner]
            if (amounts and target["kind"] in ("id", *amount_rules.KINDS) and target["status"] == "observed"
                    and issue["code"] in ("digit_difference", "possible_swap")):
                _require(all(issue[k] == target[k] for k in ("box", "source_box")))
                if "amount_check" in target:
                    check = target["amount_check"]
                    _require(issue["refs"] == [[check["line_index"], check["word_index"]]])
                else:
                    _require(issue["refs"] == target["refs"])
            if issue["refs"]:
                if fused or not all(pair in target["refs"] for pair in issue["refs"]):
                    # A fused or orphaned label stays separate from the value.
                    _require(len(issue["refs"]) == 1 and issue["refs"][0] in target.get("anchor_refs", []))
                    _require(issue["code"] in target["issues"] and
                             (fused or
                              (not target["refs"] and {"unlinked_word", "duplicate_label"} & set(target["issues"]))))
                    word = positions[tuple(issue["refs"][0])]
                    if fused:
                        _require(any(mark in word["text"][:-1] for mark in ":ঃ："))
                    _require(all(issue[k] == word[k] for k in ("box", "source_box")))
            else:
                _require(all(issue[k] == target[k] for k in ("box", "source_box")))
    _require(not expected)


def validate(pack):
    """Reject broken occurrence links, excess metadata and ambiguous grids."""
    try:
        amounts = "amount_method" in pack
        _keys(pack, "version documents" + (" metrics" if "metrics" in pack else "")
              + (" amount_method" if amounts else ""))
        _require(not amounts or pack["amount_method"] == amount_rules.METHOD)
        _require(pack["version"] == VERSION and _list(pack["documents"]))
        docs = set()
        for doc in pack["documents"]:
            _keys(doc, "id title format pages")
            _unique(docs, doc["id"])
            _label(doc["title"])
            _require(doc["format"] in ("PDF", "TIFF", "PNG", "JPEG") and _list(doc["pages"]))
            ids, last = set(), 0
            for page in doc["pages"]:
                _unique(ids, page["id"])
                _count(page["number"], last + 1)
                last = page["number"]
                _page(page, amounts)
        metrics = pack.get("metrics")
        if metrics is not None:
            _keys(metrics, "pages exact_pages words exact_words numeric_errors silent_numeric_errors")
            for n in metrics.values():
                _count(n)
            _require(metrics["exact_pages"] <= metrics["pages"] and metrics["exact_words"] <= metrics["words"])
            _require(metrics["silent_numeric_errors"] <= metrics["numeric_errors"])
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError("Invalid synthetic review pack") from None
