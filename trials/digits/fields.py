"""Link an already validated lab result to one caller-selected code area."""
from dataclasses import dataclass

from reader import digits, document_lab, engine, png
from reader.gateway import identifier


@dataclass(frozen=True)
class CodeArea:
    call_id: str
    correlation_id: str
    page: int
    copy_version: str
    size: tuple[int, int]
    bounds: tuple[int, int, int, int]
    length: int
    document_version: str | None = None


@dataclass(frozen=True)
class Link:
    area: CodeArea
    state: str
    words: tuple[tuple[int, int], ...]
    check_index: int | None = None


def _require(ok):
    if not ok:
        raise ValueError


def _exact(actual, expected):
    """The JSON number 0, boolean false and floating point 0.0 are distinct here."""
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return actual.keys() == expected.keys() and all(_exact(actual[k], v) for k, v in expected.items())
    if type(expected) is list:
        return len(actual) == len(expected) and all(_exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _within(inner, outer):
    l, t, r, b = inner
    x, y, u, v = outer
    return all(type(c) is int for c in inner) and x <= l < r <= u and y <= t < b <= v


def _intersects(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def _bound(obj, area):
    return _exact(obj["page"], area.page) and obj["copy_version"] == area.copy_version


def _validate(page, area):
    _require(type(area) is CodeArea and type(area.page) is int and area.page > 0
             and type(area.size) is tuple and type(area.bounds) is tuple
             and type(area.length) is int and 1 <= area.length <= digits.MAX_LENGTH)
    w, h = area.size
    _require(type(w) is int and type(h) is int and w > 0 and h > 0 and w*h <= png.MAX_PIXELS
             and _within(area.bounds, (0, 0, w, h)))
    _require(page["status"] == "success" and _bound(page, area) and identifier(area.copy_version)
             and identifier(area.call_id) and page["call_id"] == area.call_id
             and identifier(area.correlation_id) and page["correlation_id"] == area.correlation_id
             and page["model"] == engine.MODEL and page["model_version"] == engine.MODEL_VERSION)
    if area.document_version is None:
        _require(area.page == 1 and "document_version" not in page and "raster" not in page
                 and page["reader_version"] in (engine.VERSION, engine.LINE_VERSION, engine.SCAN_VERSION))
    else:
        _require(page["reader_version"] == document_lab.VERSION and identifier(area.document_version)
                 and page["document_version"] == area.document_version and "raster" in page)
    if "reading_copy" in page or "raster" in page:
        frame = page["reading_copy"] if "reading_copy" in page else page["raster"]
        _require(_bound(frame, area) and frame["coordinates"] == "pixels-top-left"
                 and _exact(frame["width"], w) and _exact(frame["height"], h))
    else:
        # Unprepared PNG dimensions come from the caller's original image.
        _require(area.copy_version == engine.COPY and page["reader_version"] == engine.VERSION)


def _box(item, area, outer):
    box = item["box"]
    _require(_bound(box, area) and box["coordinates"] == "pixels-top-left"
             and type(box["bounds"]) is list and _within(box["bounds"], outer))
    return box["bounds"]


def _check_index(page, area, conflicts, numeric):
    if "digit_checks" not in page:
        return {}
    report = page["digit_checks"]
    limit = digits.MAX_WORDS
    _require(_bound(report, area) and report["method"] == digits.VERSION
             and _exact(report["line_conflicts"], conflicts[:limit])
             and _exact(report["omitted_conflicts"], max(0, len(conflicts)-limit))
             and _exact(report["omitted_words"], max(0, len(numeric)-limit)))
    items = report["items"]
    _require(type(items) is list)
    positions = {}
    for k, (pair, item) in enumerate(zip(numeric[:limit], items, strict=True)):
        _require(_exact([item["line_index"], item["word_index"]], list(pair)))
        positions[pair] = k
    return positions


def _consistent(item, text, indices):
    if item["status"] == "inconclusive":
        _require(type(item["reason"]) is str and item["reason"] and "candidate" not in item)
        return False
    expected = dict(line_index=indices[0], word_index=indices[1], observed=digits.describe(text))
    if item["status"] == "agrees":
        _require(expected["observed"] is not None)
        expected.update(status="agrees")
    else:
        candidate = item["candidate"]["text"]
        _require(type(candidate) is str)
        description = digits.describe(candidate)
        _require(description is not None and candidate != text
                 and len(candidate) == len(text) and digits._eligible(text))
        expected.update(status="differs", change=digits.change(text, candidate),
                        indices=[i for i, (a, b) in enumerate(zip(text, candidate)) if a != b],
                        candidate=dict(text=candidate, **description))
    _require(_exact(item, expected))
    return True


def _select(page, area):
    _validate(page, area)
    hits, numeric, conflicts = [], [], []
    crossing = conflict = False
    _require(type(page["lines"]) is list and page["lines"])
    for i, line in enumerate(page["lines"]):
        bounds = _box(line, area, (0, 0, *area.size))
        words = line["words"]
        _require(type(words) is list and words)
        tokens = [t for word in words for t in word["text"].split()]
        if digits._tokens(line["text"]) != [t for t in tokens if digits._numeric(t)]:
            conflicts.append(i)
        # A missing neighbouring label can change the field even when all
        # digit-bearing words agree. Check beyond the report's display cap.
        if line["text"].split() != tokens:
            conflict |= _intersects(bounds, area.bounds)
        for j, word in enumerate(words):
            box = _box(word, area, bounds)
            if digits._numeric(word["text"]):
                numeric.append((i, j))
            if _intersects(box, area.bounds):
                hits.append((i, j))
                crossing |= not _within(box, area.bounds)
    positions = _check_index(page, area, conflicts, numeric)
    index = None
    if crossing:
        state = "crossing"
    elif len(hits) > 1:
        state = "multiple_words"
    elif conflict:
        state = "line_conflict"
    elif not hits:
        state = "no_word"
    else:
        pair, = hits
        i, j = pair
        text = page["lines"][i]["words"][j]["text"]
        if len(text) != area.length:
            state = "length_conflict"
        elif pair not in positions:
            state = "no_check"
        elif not _consistent(page["digit_checks"]["items"][positions[pair]], text, pair):
            state = "inconclusive"
        else:
            state, index = "word_link", positions[pair]
    return Link(area, state, tuple(hits), index)


def inspect_code(page, area):
    """Return only source indices. A word link never asserts field correctness.

    Use the intact, validated lab read for the caller's current view.
    A stale selection or inconsistent frame or index raises ValueError.
    """
    try:
        return _select(page, area)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise ValueError("The code area and reading evidence cannot be linked.") from None
