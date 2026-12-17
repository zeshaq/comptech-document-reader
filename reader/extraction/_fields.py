"""Fixed areas and literal, same-line labels for LTR printed pages."""
from dataclasses import dataclass
import unicodedata

from ._normalize import KINDS
from ._page import MAX_WORDS, contains, envelope, identifier, intersects, require


# Default detection requires a visible separator. The same dictionary helps
# end a requested value before the next, unrequested field on a shared line.
_DEFAULTS = (
    ("name", "name", ("Name", "Full name", "Customer name", "Applicant name",
                      "নাম", "গ্রাহকের নাম", "আবেদনকারীর নাম", "পূর্ণ নাম")),
    ("address", "address", ("Address", "Present address", "Permanent address",
                            "ঠিকানা", "বর্তমান ঠিকানা", "স্থায়ী ঠিকানা")),
    ("date", "date", ("Date", "Invoice date", "Issue date", "তারিখ", "ইস্যুর তারিখ")),
    ("amount", "amount", ("Amount", "Total", "Grand total", "Total amount", "Amount due",
                          "পরিমাণ", "টাকার পরিমাণ", "মোট", "সর্বমোট", "মোট টাকা")),
    ("id", "id", ("ID", "ID number", "ID no.", "NID", "Identifier", "আইডি", "পরিচিতি",
                  "আইডি নম্বর", "জাতীয় পরিচয়পত্র নম্বর")),
    ("account", "id", ("Account", "Account number", "Account no.", "Account no",
                       "হিসাব নং", "হিসাব নম্বর", "হিসাব নং.")),
    ("invoice", "id", ("Invoice", "Invoice number", "Invoice no.", "চালান নম্বর", "চালান নং")),
    ("receipt", "id", ("Receipt", "Receipt number", "Receipt no.", "রসিদ নম্বর", "রসিদ নং")),
)
_DELIMITERS = ":ঃ："


def _key(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


@dataclass(frozen=True)
class Field:
    id: str
    kind: str
    labels: tuple
    area: tuple | None = None
    bare: tuple = ()


_AUTO = tuple(Field(key, kind, tuple(map(_key, names))) for key, kind, names in _DEFAULTS)


def settings(page, items):
    require(type(items) is list and len(items) <= 64)
    rules = []
    for item in items:
        require(type(item) is dict and item.keys() <= {"id", "kind", "labels", "bounds"}
                and identifier(item.get("id")) and item.get("kind") in KINDS)
        area = page.bounds(item["bounds"]) if "bounds" in item else None
        labels, bare = [], []
        if "labels" in item:
            names = item["labels"]
            require(type(names) is list and 1 <= len(names) <= 16)
            for name in names:
                require(type(name) is str and 0 < len(name) <= 128 and name.isprintable())
                key = _key(name)
                if key.endswith(tuple(_DELIMITERS)):
                    key = key[:-1].rstrip()
                else:
                    bare.append(key)
                require(key and len(key.split()) <= 8 and key not in labels
                        and not any(c in key for c in _DELIMITERS))
                labels.append(key)
        require(area or labels)
        for previous in rules:
            require(previous.id != item["id"])
            if not (area and previous.area and not intersects(area, previous.area)):
                require(not set(labels).intersection(previous.labels))
        rules.append(Field(item["id"], item["kind"], tuple(labels), area, tuple(bare)))
    return rules


def _matches(words, labels, bare):
    """Take the longest known label. Never cut an OCR word to obtain a value."""
    start = 0
    while start < len(words):
        match = None
        pieces = []
        for end in range(start + 1, min(len(words), start + 8) + 1):
            word = words[end-1].text
            if len(word) > 256:
                break
            pos = next((i for i, ch in enumerate(word) if ch in _DELIMITERS), None)
            pieces.append(word if pos is None else word[:pos])
            key = _key(" ".join(pieces))
            if key in labels:
                if pos is not None:
                    match = (key, start, end, bool(word[pos+1:].strip()), True)
                elif end < len(words) and words[end].text in tuple(_DELIMITERS):
                    match = (key, start, end + 1, False, True)
                elif start == 0 and key in bare:
                    match = (key, start, end, False, False)
            if pos is not None:
                break
        if match is not None:
            yield match
            start = match[2]
        else:
            start += 1


def _unexpected(text):
    """A previously unknown label may have its value in the same OCR token."""
    if all(part.isdecimal() for part in text.replace("：", ":").split(":")):
        return False  # clock or ratio
    for i, c in enumerate(text):
        if c not in _DELIMITERS or (i <= 4 and text[:i] in ("মো", "মোছা", "ডা", "ড")):
            continue
        if i+1 < len(text):
            if c == "ঃ" and "\u0980" <= text[i+1] <= "\u09ff" and not text[i+1].isdecimal():
                continue  # a visarga inside a Bengali word
        return True
    return False


def _labelled(page, rules, excluded):
    hits = {rule.id: [] for rule in rules}
    by_key = {}
    for rule in rules:
        for label in rule.labels:
            by_key.setdefault(label, []).append(rule)
    if not by_key:
        return hits
    known = {label for rule in _AUTO for label in rule.labels} | by_key.keys()
    bare = {label for rule in rules for label in rule.bare}
    for line in page.lines:
        page.check()
        matches = list(_matches(line, known, bare))
        for i, (key, start, end, fused, separated) in enumerate(matches):
            anchors = line[start:end]
            label = envelope(anchors)
            if any(intersects(area, label) for area in excluded):
                continue
            stop = matches[i+1][1] if i+1 < len(matches) else len(line)
            for rule in by_key.get(key, ()):
                if not separated and key not in rule.bare:
                    continue
                if rule.area and not intersects(rule.area, label):
                    continue
                words = [w for w in line[end:stop]
                         if not rule.area or intersects(rule.area, w.bounds)]
                issues = []
                if len(words) < stop-end:
                    issues.append("value_outside_area")
                if fused:
                    issues.append("fused_label")
                if not words:
                    issues.append("missing_value")
                for word in words:
                    if (word.bounds[0] < label[2] or word.bounds[3] <= label[1]
                            or word.bounds[1] >= label[3]):
                        issues.append("label_geometry")
                    if _unexpected(word.text):
                        issues.append("unexpected_label")
                hits[rule.id].append((anchors, words, issues))
    return hits


def extract(page, rules, excluded):
    auto = rules is None
    rules = _AUTO if auto else rules
    hits = _labelled(page, rules, excluded)
    results = []
    uses = {}
    remaining = 2 * MAX_WORDS
    for rule in rules:
        page.check()
        issues, anchors = [], []
        if rule.labels:
            occurrences = hits[rule.id]
            if not occurrences:
                if auto:
                    continue
                issues.append("missing_label")
            if len(occurrences) > 1:
                issues.append("duplicate_label")
            words = []
            for label, values, problems in occurrences:
                anchors.extend(label)
                words.extend(values)
                issues.extend(problems)
            area = envelope(words)
        else:
            area = rule.area
            words = [w for w in page.words if intersects(area, w.bounds)]
        selected = anchors + words
        remaining -= len(selected)
        require(remaining >= 0)
        if rule.area and any(not contains(rule.area, w.bounds) for w in selected):
            issues.append("crossing")
        if rule.labels and any(intersects(b, w.bounds) for b in excluded for w in words):
            issues.append("crossing")
        inspect = rule.area or envelope(selected)
        if anchors:
            refs = {(w.line, w.index) for w in selected}
            if any(intersects(inspect, w.bounds) and (w.line, w.index) not in refs
                   for w in page.words):
                issues.append("unlinked_word")
            if any(a.line == b.line and a.bounds[2] > b.bounds[0]
                   for a, b in zip(anchors, anchors[1:])):
                issues.append("word_order")
        for word in selected:
            ref = word.line, word.index
            if ref in uses:
                uses[ref].append("shared_word")
                issues.append("shared_word")
            uses[ref] = issues
        results.append((rule, area, words, anchors, issues, inspect))

    fields = []
    for rule, area, words, anchors, issues, inspect in results:
        field = page.value(rule.kind, area, words, issues, anchors, inspect)
        field.update(id=rule.id, anchors=[page.evidence(w) for w in anchors])
        fields.append(field)
    return fields
