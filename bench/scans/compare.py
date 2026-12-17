"""Compare geometry on paired synthetic pages. Development data are the default."""
import argparse
from base64 import b64decode
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from bench.word_spacing import candidate, paper
from reader import layout, png, scan
from reader.geometry import ScanLimit, ScanMap
from . import score

MANIFEST = "000e18f953fc0dab3059fc1921df5118746dd01ef91ee429f95fdf8ef8d9cc32"
CONDITIONS = {"clean", "shaded", "speckled", "left", "right", "combined"}
GROUPS = {"bn", "en", "mixed", "blank"}
METHODS = ("current", "dark", "scan")


def methods(w, h, pixels):
    """Pass identical raw pixels to the three methods, with no labels or settings."""
    original = ScanMap(w, h, 0, 0)
    page, prepared = layout.prepare_with_pixels(w, h, pixels)
    bands = layout.line_bands(w, h, prepared)
    fixed = paper.dark_bounds(w, prepared, candidate.regions(w, h, prepared))
    for name, boxes in (("current", page["regions"]), ("dark", fixed)):
        reason = "lines" if bands is None else "regions" if boxes is None else None
        yield name, original, boxes, bands, page["image_base64"], reason
    try:
        item = scan.prepare(w, h, pixels)
    except ScanLimit as exc:
        yield "scan", original, None, None, None, str(exc)
    else:
        yield "scan", item.geometry, item.regions, item.bands, item.image_base64, None


def page_result(page):
    w, h, raw = page["width"], page["height"], page["pixels"]
    detail = {key: page[key] for key in ("name", "source", "group", "condition", "angle")}
    detail["input_sha256"] = sha256(raw).hexdigest()
    results = {}
    for name, geom, boxes, bands, image, failure in methods(w, h, raw):
        counts = score.measure(page, geom, boxes, bands)
        if counts["overflow"] != int(failure is not None):
            raise ValueError("Inconsistent limit handling")
        item = dict(reason=failure, counts=score.report(counts))
        if failure is None:
            encoded = b64decode(image, validate=True)
            if len(encoded) > png.MAX_COPY_BYTES:
                raise ValueError("Oversized reading copy")
            item.update(rise=geom.rise, bytes=len(encoded), copy_sha256=sha256(encoded).hexdigest())
            geometry = json.dumps([geom.rise, boxes, bands], separators=(",", ":")).encode()
            item["geometry_sha256"] = sha256(geometry).hexdigest()
        detail[name] = item
        results[name] = counts
    return detail, results


def _new():
    return {method: Counter() for method in METHODS}


def _totals(totals):
    return {name: score.report(counts) for name, counts in totals.items()}


def paired(sources):
    """One vote per nonblank source, summing all paired defects before comparing."""
    comparisons = {}
    for control in ("current", "dark"):
        fields = {}
        for metric in ("pairs", "complete_lines", "mark_both", "iou_sum"):
            votes = dict(better=0, tied=0, worse=0)
            denominator = "marks" if metric == "mark_both" else "words"
            for group in sources.values():
                if not group["scan"][denominator]:
                    continue
                delta = group["scan"][metric] - group[control][metric]
                votes["tied" if abs(delta) < 1e-9 else "better" if delta > 0 else "worse"] += 1
            fields[metric] = votes
        comparisons[control] = fields
    return comparisons


def run(pages):
    seen, sources = set(), {}
    all_counts = _new()
    totals = {key: defaultdict(_new) for key in ("source", "group", "condition")}
    details = []
    for page in pages:
        name, source = page["name"], page["source"]
        group, condition = page["group"], page["condition"]
        if (not isinstance(name, str) or not name or name in seen
                or not isinstance(source, str) or not source
                or group not in GROUPS or condition not in CONDITIONS
                or type(page["angle"]) not in (float, int) or not isfinite(page["angle"])):
            raise ValueError("Invalid page identity")
        seen.add(name)
        signature = (group, tuple(page["lines"]), tuple(i for i, _ in page["marks"]))
        first, variants = sources.setdefault(source, (signature, set()))
        if signature != first or condition in variants:
            raise ValueError("Mismatched or repeated source variant")
        variants.add(condition)
        detail, results = page_result(page)
        details.append(detail)
        for method, counts in results.items():
            all_counts[method].update(counts)
            for key in totals:
                totals[key][page[key]][method].update(counts)
    if set(totals["group"]) != GROUPS or any(v != CONDITIONS for _, v in sources.values()):
        raise ValueError("Incomplete paired comparison")
    result = dict(layouts=len(sources), pages=len(seen), overall=_totals(all_counts),
                  paired=paired(totals["source"]), details=details)
    for key, by_category in totals.items():
        result[key] = {category: _totals(counts) for category, counts in by_category.items()}
    return result


def evaluate():
    manifest = Path(__file__).with_name("heldout.json")
    if sha256(manifest.read_bytes()).hexdigest() != MANIFEST:
        raise ValueError("Unrecognised evaluation manifest")
    from .heldout import pages
    report = run(pages())
    first = report["overall"]["current"]
    if (report["pages"], first["lines"], first["words"], first["marks"]) != (78, 432, 2028, 648):
        raise ValueError("Incomplete evaluation inputs")
    report["manifest_sha256"] = MANIFEST
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", action="store_true", help="use the frozen independent set")
    parser.add_argument("--details", action="store_true", help="include per-source and per-page checksums")
    args = parser.parse_args()
    if args.evaluation:
        result = evaluate()
    else:
        from .development import pages
        result = run(pages())
    if not args.details:
        del result["details"], result["source"]
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
