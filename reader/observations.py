"""Local review observations. No references, quality thresholds or automatic repairs."""
from collections import defaultdict
import json

from . import amounts, digits
from .extraction import extract_page


def _require(ok):
    if not ok:
        raise ValueError("Invalid review evidence or field settings")


def cell_id(table, cell):
    return f"{table['id']}.{cell['row']}.{cell['column']}"


def _ref(word):
    return word["line_index"], word["word_index"]


def _settings(settings, fields):
    known = {item["id"]: item["kind"] for item in fields}
    _require(type(settings) is dict and settings.keys() <= known.keys())
    for key, rule in settings.items():
        _require(type(rule) is dict and rule.keys() <= {"required", "digits"}
                 and type(rule.get("required", False)) is bool)
        length = rule.get("digits")
        _require(length is None or (type(length) is int and 1 <= length <= digits.MAX_LENGTH
                                    and known[key] == "id"))


def _issue(code, box, refs, field_id=None, cell_id=None):
    if box is not None:
        box = dict(box, bounds=list(box["bounds"]))
    return dict(code=code, box=box, refs=[list(pair) for pair in refs],
                field_id=field_id, cell_id=cell_id)


def _distinct(a, b):
    return (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _field_reason(item, rule):
    """Inspect an expected single identifier without joining its pieces."""
    words = item["words"]
    if not words:
        if item["status"] == "empty" and rule.get("required"):
            return "required"
        return None
    length = rule.get("digits")
    if length is None:
        return None
    codes = [digits.describe(w["text"]) for w in words]
    if len(words) > 1:
        if all(codes):
            if all(len(w["text"]) == length for w in words):
                return "multiple"
            if (sum(len(w["text"]) for w in words) == length
                    and all(_ref(w) == (words[0]["line_index"], words[0]["word_index"] + j)
                            for j, w in enumerate(words))):
                return "split"
        return "unexpected"
    if not codes[0]:
        return "unexpected"
    if len(words[0]["text"]) != length:
        return "length"
    return None


def _report_field(item, code, refs):
    """Keep duplicate labels from claiming the space between occurrences."""
    key = item["id"]
    if code == "fused_label":
        for anchor in item["anchors"]:
            if any(mark in anchor["text"][:-1] for mark in ":ঃ："):
                yield _issue(code, anchor["box"], [_ref(anchor)], field_id=key)
    elif ("duplicate_label" in item["issues"] or "unlinked_word" in item["issues"]):
        for word in item["words"] or item["anchors"]:
            yield _issue(code, word["box"], [_ref(word)], field_id=key)
    else:
        yield _issue(code, item["box"], refs, field_id=key)


def _targets(result, settings, issues, check):
    """Record ownership using exact word occurrences, including conflicting ones."""
    owners = defaultdict(list)
    for item in result["fields"]:
        check()
        key = item["id"]
        refs = [_ref(w) for w in item["words"]]
        for ref in refs:
            owners[ref].append((key, None, item))
        for code in item["issues"]:
            if code != "line_conflict":
                issues.extend(_report_field(item, code, refs))
        reason = _field_reason(item, settings.get(key, {}))
        if reason:
            issues.extend(_report_field(item, reason, refs))
    for table in result["tables"]:
        check()
        for code in table["issues"]:
            if code != "crossing" or not table["unassigned_words"]:
                issues.append(dict(_issue(code, table["box"], []), table_id=table["id"]))
        for word in table["unassigned_words"]:
            issues.append(dict(_issue("crossing", word["box"], [_ref(word)]), table_id=table["id"]))
        for cell in table["cells"]:
            key = cell_id(table, cell)
            refs = [_ref(w) for w in cell["words"]]
            for ref in refs:
                owners[ref].append((None, key, cell))
            for code in cell["issues"]:
                if code != "line_conflict":
                    issues.append(_issue(code, cell["box"], refs, cell_id=key))
    for code in result["warnings"]:
        issues.append(_issue(code, None, []))
    return owners


def _line_disputes(i, line):
    """Dispute only the changed word positions. A line-only insertion has no box."""
    tokens = [(token, j) for j, word in enumerate(line["words"]) for token in word["text"].split()]
    a, b = [t for t, j in tokens], line["text"].split()
    if a == b:
        return
    if len(a) == len(b):
        indexes = [k for k in range(len(a)) if a[k] != b[k]]
    else:
        left, end = 0, 0
        while left < min(len(a), len(b)) and a[left] == b[left]:
            left += 1
        while end < min(len(a), len(b))-left and a[-end-1] == b[-end-1]:
            end += 1
        indexes = range(left, len(a)-end)
    if len(b) > len(a):
        yield dict(_issue("line_conflict", None, []), line_index=i)
    for j in dict.fromkeys(tokens[k][1] for k in indexes):
        yield _issue("line_conflict", line["words"][j]["box"], [(i, j)])


def _changes(page, comparisons, owners, issues, context):
    """A reciprocal pair of alternatives can indicate misassignment. Never swap values."""
    changes = defaultdict(list)
    for item in comparisons["items"]:
        i, j = ref = _ref(item)
        word = page["lines"][i]["words"][j]
        links = owners[ref]
        field, cell = links[0][:2] if len(links) == 1 else (None, None)
        if item["status"] == "differs":
            changes[word["text"], item["candidate"]["text"]].append((ref, word, field, cell))
        elif item.get("reason") in ("length_limit", "page_limit", "box_limit", "unavailable"):
            issues.append(_issue("unconfirmed", word["box"], [ref], field, cell))
    for (text, alt), matches in changes.items():
        others = changes.get((alt, text), ())
        for ref, word, field, cell in matches:
            swap = (len(matches) == len(others) == 1 and (field or cell)
                    and any(others[0][2:]) and others[0][2:] != (field, cell)
                    and _distinct(word["box"]["bounds"], others[0][1]["box"]["bounds"]))
            code = "possible_swap" if swap else "digit_difference"
            box = word["box"]
            if context and len(owners[ref]) == 1:
                target = owners[ref][0][2]
                if target["status"] == "observed" and target["kind"] in ("id", *amounts.KINDS):
                    box = target["box"]
            issues.append(_issue(code, box, [ref], field, cell))


def _amounts(result, width, height, pixels, checks, issues, check):
    values = {(f["id"], None): f for f in result["fields"]}
    values.update({(None, cell_id(t, c)): c for t in result["tables"] for c in t["cells"]})
    targets = ((f, c, v) for (f, c), v in values.items())
    comparisons = amounts.compare_values(targets, width, height, pixels, checks, check)
    for item in comparisons["items"]:
        if item["status"] != "agrees":
            key = item["field_id"], item["cell_id"]
            target = values[key]
            code = "amount_difference" if item["status"] == "differs" else "amount_unconfirmed"
            issues.append(_issue(code, target["box"], [_ref(w) for w in target["words"]], *key))
    return comparisons


def review_page(page, width, height, pixels, *, template=None, settings=None,
                check_amounts=False, check=lambda: None):
    """Extract and check one caller-bound page in its reading frame.

    settings maps field IDs to optional required and digits constraints.
    Recompute comparisons from these exact pixels. Supplied reports for
    enabled checks must agree, including page and version. The amount check
    compares the printed numeric token and shows its complete assigned area.
    No normalisation or proposed spelling replaces OCR.
    """
    _require(type(check_amounts) is bool)
    result = extract_page(page, width, height, pixels, template=template, check=check)
    settings = {} if settings is None else settings
    _settings(settings, result["fields"])
    checks = digits.compare_page(width, height, pixels, page["lines"], check)
    checks.update(page=page["page"], copy_version=page["copy_version"])
    if "digit_checks" in page:
        _require(json.dumps(checks, sort_keys=True) == json.dumps(page["digit_checks"], sort_keys=True))
    issues = []
    owners = _targets(result, settings, issues, check)
    checked = {_ref(item) for item in checks["items"]}
    for i, line in enumerate(page["lines"]):
        check()
        issues.extend(_line_disputes(i, line))
        for j, word in enumerate(line["words"]):
            ref = i, j
            if not any(c.isdigit() for c in word["text"]):
                continue
            if ref not in checked:
                issues.append(_issue("unconfirmed", word["box"], [ref]))
            links = owners[ref]
            if len(links) > 1:
                boxes = [item["box"]["bounds"] for _, _, item in links]
                disjoint = any(_distinct(a, b) for k, a in enumerate(boxes) for b in boxes[k+1:])
                issues.append(_issue("merged" if disjoint else "shared_word", word["box"], [ref]))
    _changes(page, checks, owners, issues, check_amounts)
    report = dict(version="observations-v1", extraction=result, checks=checks, issues=issues)
    if check_amounts:
        report["amount_checks"] = _amounts(result, width, height, pixels, checks, issues, check)
        if "amount_checks" in page:
            _require(json.dumps(report["amount_checks"], sort_keys=True)
                     == json.dumps(page["amount_checks"], sort_keys=True))
    check()
    return report
