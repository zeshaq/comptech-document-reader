"""Score only after observing both variants. Never pass the answer key to review_page."""
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass

from .design import VERSION, cases
from .render import HEIGHT, WIDTH, bind, digest, manifest, render

METHOD = "printed-amount-v1"
CODES = {"differs": "amount_difference", "inconclusive": "amount_unconfirmed"}
STATES = ("agrees", "differs", "inconclusive", "not_observed", "unassigned", "missing_check",
          "call_failed", "invalid_reply")


def _require(ok):
    if not ok:
        raise ValueError("Invalid synthetic panel or review evidence")


def _same(left, right):
    if type(left) is not type(right):
        return False
    if type(right) is dict:
        return left.keys() == right.keys() and all(_same(left[k], v) for k, v in right.items())
    if type(right) is list:
        return len(left) == len(right) and all(map(_same, left, right))
    return left == right


def _frame(item):
    return (type(item) is dict and type(item.get("page")) is int and item["page"] == 1
            and item.get("copy_version") == VERSION)


def _rect(box):
    if not _frame(box) or box.get("coordinates") != "pixels-top-left":
        return None
    rect = box.get("bounds")
    if (type(rect) is list and len(rect) == 4 and all(type(x) is int for x in rect)
            and 0 <= rect[0] < rect[2] <= WIDTH and 0 <= rect[1] < rect[3] <= HEIGHT):
        return tuple(rect)
    return None


def _coverage(boxes, marks):
    # Like the strict pilot, require one enclosing mark per source word.
    full = 0
    touched = False
    for x, y, r, b in boxes:
        full += any(l <= x and t <= y and u >= r and v >= b for l, t, u, v in marks)
        touched |= any(l < r and u > x and t < b and v > y for l, t, u, v in marks)
    return "full" if full == len(boxes) else "partial" if touched else "none"


@dataclass(frozen=True)
class Outcome:
    state: str
    proposal: str | None = None
    linked: bool = False
    link_fault: bool = False
    amount: str = "none"
    other: str = "none"
    combined: str = "none"


def _assignment(sheet, extraction, page):
    _require(_frame(extraction))
    if sheet.case.layout == "cell":
        matches = [cell for table in extraction["tables"] if table["id"] == "charges"
                   for cell in table["cells"] if _same(cell["row"], 1) and _same(cell["column"], 1)]
    else:
        matches = [field for field in extraction["fields"] if field["id"] == "charge"]
    if not matches:
        return "unassigned"
    _require(len(matches) == 1)
    value, = matches
    _require(value["kind"] == sheet.case.kind)
    if value["status"] != "observed":
        _require(value["status"] in ("invalid", "ambiguous", "missing", "empty"))
        return "not_observed"
    _require(_rect(value["box"]) == sheet.area)
    line = page["lines"][1]
    words = [dict(word, line_index=1, word_index=i, line_confidence=line["confidence"])
             for i, word in enumerate(line["words"]) if i]
    _require(_same(value["words"], words) and value["text"] == " ".join(w["text"] for w in words))
    return "observed"


def _decision(sheet, page, report, assignment):
    _require(_frame(report) and report["method"] == METHOD and type(report["items"]) is list)
    items = report["items"]
    if assignment != "observed":
        _require(not items)
        return assignment, None
    if not items:
        return "missing_check", None
    _require(len(items) == 1)
    item, = items
    field, cell = sheet.owner
    i, j = sheet.target
    state = item["status"]
    expected = dict(field_id=field, cell_id=cell, line_index=i, word_index=j, status=state)
    token = page["lines"][i]["words"][j]["text"].removeprefix("৳")
    if state == "differs":
        proposal = item["candidate"]
        _require(type(proposal) is str and proposal.split() == [proposal] and proposal != token)
        expected["candidate"] = proposal
    elif state == "inconclusive":
        _require(type(item["reason"]) is str and item["reason"].strip())
        expected["reason"] = item["reason"]
        proposal = None
    else:
        _require(state == "agrees")
        proposal = token
    _require(_same(item, expected))
    return state, proposal


def _judge(sheet, page, reply):
    assignment = _assignment(sheet, reply["extraction"], page)
    state, proposal = _decision(sheet, page, reply["amount_checks"], assignment)
    issues = reply["issues"]
    _require(type(issues) is list)
    boxes = [rect for _, rect in sheet.lines[1][1:]]
    refs = [[1, i+1] for i in range(len(boxes))]
    amount, other, warnings = [], [], []
    for issue in issues:
        mark = _rect(issue["box"])
        specific = issue["code"] in CODES.values()
        if specific:
            warnings.append(issue)
        if mark:
            (amount if specific else other).append(mark)
    linked = False
    if state in CODES and len(warnings) == 1:
        warning = warnings[0]
        linked = (warning["code"] == CODES[state] and amount == [sheet.area]
                  and {"field_id", "cell_id"} <= warning.keys()
                  and (warning.get("field_id"), warning.get("cell_id")) == sheet.owner
                  and _same(warning.get("refs"), refs))
    fault = not linked if state in CODES else bool(warnings)
    return Outcome(state, proposal, linked, fault, _coverage(boxes, amount),
                   _coverage(boxes, other), _coverage(boxes, amount+other))


def observe(sheet, changed, reviewer):
    page = sheet.page(changed)
    template = deepcopy(sheet.template)
    try:
        reply = reviewer(page, WIDTH, HEIGHT, sheet.pixels, template=template, check_amounts=True)
    except Exception:
        # A failed reader call is still an attempted arm. Retain no private
        # exception, candidate, reason or raw diagnostic in the report.
        return Outcome("call_failed")
    if not _same(page, sheet.page(changed)) or not _same(template, sheet.template):
        return Outcome("invalid_reply")
    try:
        return _judge(sheet, page, reply)
    except (KeyError, IndexError, TypeError, ValueError):
        return Outcome("invalid_reply")


def _arm(result, changed, truth):
    choice = result.state == "differs"
    row = Counter({key: int(result.state == key) for key in STATES})
    row.update(attempts=1, exact_suggestions=int(choice and result.proposal == truth),
               wrong_suggestions=int(choice and result.proposal != truth),
               false_agreements=int(changed and result.state == "agrees"),
               linked_warnings=int(result.linked), link_faults=int(result.link_fault),
               correct_amount_warnings=int(not changed and result.amount != "none"),
               changed_without_link=int(changed and not result.linked),
               newly_marked=int(result.amount != "none" and result.other == "none"),
               newly_full=int(result.combined == "full" and result.other != "full"))
    for name, value in (("amount", result.amount), ("combined", result.combined)):
        for scope in ("full", "partial", "none"):
            row[name + "_" + scope] = int(value == scope)
    return row


def _strata(case):
    yield "groups", case.group
    if case.group == "clear":
        for label in ("layout", "kind", "edit", "face", "capture", "script", "currency", "size"):
            yield "by_" + label, str(getattr(case, label))
        yield "by_sign", case.printed[0] if case.printed[0] in "+-−" else "none"
        groups = case.printed.split(",")
        yield "by_grouping", ("none" if len(groups) == 1 else
                              "lakh" if len(groups) > 2 and len(groups[1]) == 2 else "thousands")
    else:
        yield "controls", case.condition


def _bucket():
    return dict(paired=Counter(), correct=Counter(), changed=Counter())


def summarize(sheets, reviewer):
    fingerprint = digest()
    results = defaultdict(lambda: defaultdict(_bucket))
    for sheet in sheets:
        bind(fingerprint, sheet)
        case = sheet.case
        order = (True, False) if case.changed_first else (False, True)
        observed = {changed: observe(sheet, changed, reviewer) for changed in order}
        clean, error = observed[False], observed[True]
        truth = case.printed.removeprefix("৳")
        correct = _arm(clean, False, truth)
        changed = _arm(error, True, truth)
        both = clean.proposal is not None and error.proposal is not None
        paired = dict(pairs=1, both_decisive=int(both),
                      conflicting_proposals=int(both and clean.proposal != error.proposal),
                      discriminated=int(clean.state == "agrees" and not clean.link_fault
                                        and error.linked and bool(changed["exact_suggestions"])))
        for axis, key in _strata(case):
            bucket = results[axis][key]
            bucket["paired"].update(paired)
            bucket["correct"].update(correct)
            bucket["changed"].update(changed)
    _require(results)
    return dict(version=VERSION, method=METHOD, design_sha256=fingerprint.hexdigest(), **results)


def evaluate(expected):
    # Reconstruct and verify every pair first, without buffering a full panel.
    # Repeat the digest during observation to catch a changed renderer.
    _require(expected == manifest()["design_sha256"])
    from reader.observations import review_page
    result = summarize(map(render, cases()), review_page)
    _require(result["design_sha256"] == expected)
    return result
