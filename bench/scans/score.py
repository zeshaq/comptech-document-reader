"""Score the geometry of a single scan without assuming the reader knows its labels."""
from array import array
from collections import Counter

from reader import layout
from reader.geometry import ScanMap


def _point(point, width, height):
    x, y = point
    if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < height):
        raise ValueError("Invalid reference pixel")


def validate(page):
    w, h = page["width"], page["height"]
    ScanMap(w, h, 0, 0)
    if type(page["pixels"]) is not bytes or len(page["pixels"]) != w*h:
        raise ValueError("Invalid source")
    words, lines = page["words"], page["lines"]
    if len(words) != len(lines):
        raise ValueError("Each reference word needs one line")
    pixels = set()
    last = -1
    for ink, line in zip(words, lines):
        if type(line) is not int or line < 0 or line not in (last, last+1):
            raise ValueError("Invalid reference order")
        if not ink or not pixels.isdisjoint(ink):
            raise ValueError("Overlapping or empty reference word")
        for pixel in ink:
            _point(pixel, w, h)
        pixels.update(ink)
        last = line
    pixels.clear()
    for i, mark in page["marks"]:
        if not (type(i) is int and 0 <= i < len(words) and mark
                and mark <= words[i] and pixels.isdisjoint(mark)):
            raise ValueError("Invalid or overlapping mark")
        for pixel in mark:
            _point(pixel, w, h)
        pixels.update(mark)
    if (page["group"] == "blank") != (not words):
        raise ValueError("Inconsistent blank control")


def _crop_owners(height, bands):
    if len(bands) > layout.MAX_LINES:
        raise ValueError("Unreported line overflow")
    owner = [-1]*height
    for i, (top, bottom) in enumerate(bands):
        if not (type(top) is int and type(bottom) is int and 0 <= top < bottom <= height):
            raise ValueError("Invalid crop")
        if any(v != -1 for v in owner[top:bottom]):
            raise ValueError("Overlapping crops")
        owner[top:bottom] = [i]*(bottom-top)
    return owner


def _region_owners(geometry, regions):
    if len(regions) > layout.MAX_REGIONS:
        raise ValueError("Unreported region overflow")
    w = geometry.width
    owner = array("h", [-1]) * (w * geometry.padded_height)
    originals = []
    for i, rect in enumerate(regions):
        originals.append(geometry.original(rect))
        a, b, c, d = rect
        run = array("h", [i]) * (c-a)
        for y in range(b, d):
            start, end = y*w+a, y*w+c
            if owner[start:end].count(-1) != c-a:
                raise ValueError("Overlapping regions")
            owner[start:end] = run
    return owner, originals


def _hits(targets, n, references, predictions):
    """Keep -1 in targets as evidence of partial or wholly missing coverage."""
    reverse = [set() for _ in range(n)]
    for index, ids in enumerate(targets):
        for partner in ids - {-1}:
            reverse[partner].add(index)
    singles = {}
    for index, ids in enumerate(targets):
        matched = ids - {-1}
        if len(matched) == 1:
            partner = next(iter(matched))
            if len(reverse[partner]) == 1:
                singles[index] = partner
    merged = set()
    for group in reverse:
        if len(group) > 1:
            merged.update(group)
    counts = {
        "missed_"+references: sum(ids == {-1} for ids in targets),
        "split_"+references: sum(len(ids - {-1}) > 1 for ids in targets),
        "merged_"+references: len(merged),
        "merged_"+predictions: sum(len(group) > 1 for group in reverse),
        "empty_"+predictions: sum(not group for group in reverse),
    }
    return singles, counts


def _ordered(pairs):
    """Discard both members of any inversion. Blank proposals do not count."""
    return {i: j for i, j in pairs.items()
            if all((i-k)*(j-v) >= 0 for k, v in pairs.items())}


def _bounds(word):
    xs, ys = zip(*word)
    return [min(xs), min(ys), max(xs)+1, max(ys)+1]


def measure(page, geometry, regions, bands):
    """One method on one page. A missing plan is an overflow for the whole page."""
    validate(page)
    w, h = page["width"], page["height"]
    if (geometry.width, geometry.height, geometry.clockwise) != (w, h, 0):
        raise ValueError("The benchmark takes upright inputs with mild skew only")
    overflow = regions is None or bands is None
    if overflow:
        regions, bands = [], []
    words, lines, marks = page["words"], page["lines"], page["marks"]
    count = lines[-1]+1 if lines else 0
    blank = not words
    result = Counter(pages=1, words=len(words), regions=len(regions), lines=count,
                     crops=len(bands), marks=len(marks), overflow=int(overflow),
                     blank_pages=int(blank), blank_overflow=int(blank and overflow),
                     blank_detected=int(blank and bool(regions or bands)),
                     extra_crops=max(0, len(bands)-count))
    owner, originals = _region_owners(geometry, regions)
    crop = _crop_owners(geometry.padded_height, bands)
    shifts = geometry.shifts
    by_word = [set() for _ in words]
    by_line = [set() for _ in range(count)]
    for i, ink in enumerate(words):
        word_hits, line_hits = by_word[i], by_line[lines[i]]
        for x, y in ink:
            row = y + shifts[x]
            word_hits.add(owner[row*w+x])
            line_hits.add(crop[row])
    pairs, word_stats = _hits(by_word, len(regions), "words", "regions")
    result.update(word_stats)
    line_pairs, line_stats = _hits(by_line, len(bands), "lines", "crops")
    result.update(line_stats)
    in_order = _ordered(line_pairs)
    ordered = {i: j for i, j in in_order.items() if -1 not in by_line[i]}
    result.update(pairs=len(pairs), complete_words=sum(-1 not in by_word[i] for i in pairs),
                  unordered_word_pages=int(list(pairs.values()) != sorted(pairs.values())),
                  complete_lines=len(ordered), unordered_line_pages=int(len(in_order) != len(line_pairs)),
                  unassigned_crops=len(bands)-len(ordered),
                  iou_sum=sum(layout.overlap(_bounds(words[i]), originals[j])
                              for i, j in pairs.items()))

    in_word = in_line = both = 0
    for i, mark in marks:
        word_ok = i in pairs and all(owner[(y+shifts[x])*w+x] == pairs[i] for x, y in mark)
        line_ok = lines[i] in ordered
        in_word += int(word_ok)
        in_line += int(line_ok)
        both += int(word_ok and line_ok)
    result.update(mark_word=in_word, mark_line=in_line, mark_both=both)
    return result


def report(counts):
    """Round only aggregate results. Every unpaired word contributes zero."""
    totals = dict(counts)
    iou = totals.pop("iou_sum")
    for name, value, denom in [
        ("pair_iou", iou, "pairs"), ("all_word_iou", iou, "words"),
        ("pair_rate", counts["pairs"], "words"), ("line_rate", counts["complete_lines"], "lines"),
        ("mark_word_rate", counts["mark_word"], "marks"),
        ("mark_line_rate", counts["mark_line"], "marks"),
        ("mark_both_rate", counts["mark_both"], "marks"),
    ]:
        totals[name] = round(value/counts[denom], 6) if counts[denom] else None
    return totals
