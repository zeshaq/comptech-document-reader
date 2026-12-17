"""Offline word-region comparison. No detector receives labels or text."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from bench.line_pages.word_regions import measure
from reader import layout
from . import candidate

MANIFEST = "169c00b97f94fcdd19ce6ddc2e7713f3f1690b0325a2cc6786efcf7b159cee83"


def scores(words, regions, width, height):
    """Score a full page. Overflow is a miss for every reference word."""
    overflow = regions is None
    if overflow:
        regions = []
    if len(regions) > layout.MAX_REGIONS:
        raise ValueError("Excess regions")
    for box in regions:
        x0, y0, x1, y1 = box
        if not (all(type(v) is int for v in box) and 0 <= x0 < x1 <= width
                and 0 <= y0 < y1 <= height):
            raise ValueError("Invalid region")
    counts, ious = measure(words, regions)
    del counts["more"], counts["fewer"]  # These are line-level statistics.

    # Independently map pixels to owners. Track distinct words even when
    # several touching regions merge the same word with its neighbours.
    owners = {pixel: i for i, ink in enumerate(words) for pixel in ink}
    if any(not ink for ink in words) or len(owners) != sum(map(len, words)):
        raise ValueError("Empty or overlapping reference ink")
    if any(not (0 <= x < width and 0 <= y < height) for x, y in owners):
        raise ValueError("Reference ink outside page")
    merged = set()
    hits = []
    for x0, y0, x1, y1 in regions:
        touched = {owners[x, y] for y in range(y0, y1) for x in range(x0, x1)
                   if (x, y) in owners}
        if len(touched) > 1:
            merged.update(touched)
        hits.append(touched)
    freq = Counter(i for touched in hits for i in touched)
    singles = [next(iter(touched)) for touched in hits if len(touched) == 1]
    order = [i for i in singles if freq[i] == 1]
    if len(order) != counts["pairs"]:
        raise ValueError("Inconsistent one-to-one pair counts")
    counts.update(pages=1, overflow=int(overflow), merged_words=len(merged),
                  unordered=int(order != sorted(order)), iou_sum=sum(ious))
    return counts


def report(counts):
    data = dict(counts)
    total = data.pop("iou_sum")
    for name, denominator in (("pair_iou", "pairs"), ("all_word_iou", "words")):
        data[name] = round(total / data[denominator], 6) if data[denominator] else None
    return data


def compare(pages):
    totals = defaultdict(lambda: defaultdict(Counter))
    details = {}
    for name, group, width, height, pixels, words in pages:
        if name in details or group not in ("bn", "en", "mixed"):
            raise ValueError("Duplicate page or unknown group")
        copy, prepared = layout.prepare_with_pixels(width, height, pixels)
        detected = candidate.regions(width, height, prepared)
        details[name] = {}
        for arm, regions in (("current", copy["regions"]), ("candidate", detected)):
            counts = scores(words, regions, width, height)
            details[name][arm] = report(counts)
            for category in (group, "all"):
                totals[category][arm].update(counts)
    if set(totals) != {"bn", "en", "mixed", "all"}:
        raise ValueError("Missing language group")
    summary = {g: {arm: report(c) for arm, c in results.items()} for g, results in totals.items()}
    return dict(summary=summary, pages=details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=("development", "heldout"))
    parser.add_argument("--details", action="store_true", help="include per-page scores")
    args = parser.parse_args()
    if args.dataset == "development":
        from .development import pages
    else:
        if sha256(Path(__file__).with_name("heldout.json").read_bytes()).hexdigest() != MANIFEST:
            parser.error("Changed evaluation manifest")
        from .heldout import pages
    result = compare(pages())
    if not args.details:
        del result["pages"]
    print(json.dumps(dict(dataset=args.dataset, **result), indent=2))
