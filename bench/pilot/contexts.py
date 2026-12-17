"""Retrospective warning areas on the sealed synthetic format panel. Aggregates only."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import MappingProxyType

from . import evaluate, formats, roster_digest
from .geometry import require


VERSION = "format-contexts-v1"
# Complete output of the frozen formats CLI, including its final newline.
PRIOR_SHA256 = "31fca72dfd9e84cfbf7ee7c25036de0550e5804e8b2fe084392f83e13a9efd55"
RULES = (
    ("word_differences", "word", ("differs",)),
    ("band_differences", "band", ("differs",)),
    ("word_both", "word", ("differs", "inconclusive")),
    ("band_both", "band", ("differs", "inconclusive")),
)
CONTRASTS = (
    ("word_differences", "band_differences"),
    ("word_both", "band_both"),
    ("word_differences", "word_both"),
    ("band_differences", "band_both"),
)


def _freeze(decisions):
    """Commit every rule and crop-local rectangle before opening the page ledger."""
    digest = sha256(json.dumps(decisions, default=vars, sort_keys=True).encode()).hexdigest()
    require(digest == formats.DECISIONS and len(decisions) == 336)
    plans = {}
    for key, (width, height, items) in decisions.items():
        require(width == formats.W and 0 < height <= formats.H)
        for item in items:
            l, t, r, b = item.box
            require(0 <= l < r <= width and 0 <= t < b <= height)
            require(item.status in ("unselected", "agrees", "differs", "inconclusive"))
        plans[key] = {}
        for name, area, statuses in RULES:
            boxes = tuple(tuple(item.box) for item in items if item.status in statuses)
            if area == "band" and boxes:
                boxes = ((0, 0, width, height),)
            plans[key][name] = boxes
    record = dict(version=VERSION, decisions_sha256=digest, rules=RULES, flags=plans)
    commitment = sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    frozen = MappingProxyType({k: MappingProxyType(v) for k, v in plans.items()})
    return frozen, commitment


def _project(bands, plans, turn):
    """Only placement varies between repeated occurrences of the same crop."""
    flags = {name: [] for name, _, _ in RULES}
    for band in bands:
        _, top, _, _ = band["bounds"]
        for name, area, _ in RULES:
            for l, t, r, b in plans[band["id"]][name]:
                box = formats._stored((l, t+top, r, b+top), turn)
                if area == "band":
                    require(box == band["source"])
                flags[name].append(box)
    return flags


def _bind(stage, decisions, plans):
    """Keep the original format, member, copy, crop and page-budget checks."""
    archive = formats.archive
    ledger = archive.sealed(stage/"pages.jsonl", archive.PAGES)
    groups = defaultdict(list)
    seen, versions, used = set(), set(), set()
    for page in map(json.loads, ledger.splitlines()):
        kind, pair, member = page["format"], page["pair"], page["member"]
        require(kind in formats.PRIOR and pair in range(16) and member in (0, 1))
        require((kind, pair, member) not in seen)
        seen.add((kind, pair, member))
        order = (member+1, 2) if kind == "tiff" else (1, 1)
        require((page["number"], page["total"]) == order)
        source, pixels = formats._render(stage, page)
        formats._verify_crops(stage, page, pixels)
        bands, turn = page["bands"], page["orientation"]
        for band in bands:
            require(band["crop_version"] not in versions)
            versions.add(band["crop_version"])
            used.add(band["id"])
        identity = dict(id=f"n{pair}-{member}", sha256=source)
        observed = formats._observed(bands, decisions, turn, identity)
        flags = _project(bands, plans, turn)
        require(flags["word_differences"] == observed["flags"])
        groups[kind].append((formats._reference(page, identity), observed, flags))
    require(len(seen) == 128 and len(versions) == 768 and used == decisions.keys())
    return groups, dict(source_pages=32, occurrences=len(seen), unique_crops=len(used),
                        bands=len(versions), decisions_sha256=formats.DECISIONS)


def _prior(groups, panel):
    results = {kind: formats._compare(kind, [(ref, obs) for ref, obs, _ in rows])
               for kind, rows in groups.items()}
    original = dict(panel, version="format-audit-v1", formats=results)
    encoded = json.dumps(original, indent=2, sort_keys=True, allow_nan=False) + "\n"
    require(sha256(encoded.encode()).hexdigest() == PRIOR_SHA256)
    return results


def _score(rows, prior):
    """Re-evaluate identical observed words, varying only the frozen flag lists."""
    roster = dict(version="pilot-v1", pages=[ref for ref, _, _ in rows])
    run = dict(version="pilot-v1", roster_sha256=roster_digest(roster),
               revision="archived-"+formats.archive.OBSERVATIONS)
    scores = defaultdict(dict)
    for name, _, _ in RULES:
        pages = [dict(obs, flags=flags[name]) for _, obs, flags in rows]
        result = evaluate(roster, dict(run, pages=pages))
        if name == "word_differences":
            require(result["total"] == prior["marked"])
        require(all(result["total"][k] == v for k, v in prior["raw"].items()
                    if k.startswith("raw_") or k == "numeric_errors"))
        for key, page in result["pages"].items():
            scores[key][name] = page["counts"]
    return list(scores.items())


def _counts(c):
    # This panel has one word per field and no unowned numeric events.
    # Hold on any overlap, but count protection only from the scorer's full coverage.
    errors = c["numeric_errors"]
    require(errors == c["numeric_fields"] - c["raw_exact_numeric_fields"])
    correct = c["raw_exact_words"] - c["exact_words"]
    correct_numbers = c["raw_exact_numeric_fields"] - c["exact_numeric_fields"]
    reviewed_errors = c["reviewed_numeric_fields"] - correct_numbers
    require(c["covered_numeric_errors"] <= reviewed_errors <= errors)
    return dict(region_flags=c["region_flags"], reviewed_pages=c["reviewed_pages"],
                correct_pages_held=c["raw_exact_pages"]-c["exact_pages"],
                delivered_words=c["delivered_words"], withheld_words=c["withheld_words"],
                correct_words_held=correct,
                pages_with_correct_words_held=int(correct > 0),
                reviewed_numeric_fields=c["reviewed_numeric_fields"],
                correct_numeric_fields_held=correct_numbers,
                covered_numeric_errors=c["covered_numeric_errors"],
                partial_numeric_errors=reviewed_errors-c["covered_numeric_errors"],
                untouched_numeric_errors=errors-reviewed_errors,
                silent_numeric_errors=c["silent_numeric_errors"],
                silent_numeric_pages=c["silent_numeric_pages"])


def _summary(rows):
    raw = Counter()
    policies, changes = defaultdict(Counter), defaultdict(Counter)
    reviewed, affected = defaultdict(set), defaultdict(set)
    for source, scores in rows:
        base = scores["word_differences"]
        raw.update({k: base[k] for k in ("pages", "words", "emitted_words", "raw_exact_words",
                                        "raw_exact_pages", "numeric_fields",
                                        "raw_exact_numeric_fields", "numeric_errors")})
        for name, c in scores.items():
            policies[name].update(_counts(c))
            if c["reviewed_pages"]:
                reviewed[name].add(source)
        for first, second in CONTRASTS:
            a, b = scores[first], scores[second]
            extra = a["exact_words"] - b["exact_words"]
            require(extra >= 0 and a["covered_numeric_errors"] <= b["covered_numeric_errors"])
            key = second+"_vs_"+first
            changes[key].update(
                flag_change=b["region_flags"]-a["region_flags"],
                newly_reviewed_pages=b["reviewed_pages"]-a["reviewed_pages"],
                extra_correct_words_held=extra, pages_with_extra_correct_words_held=int(extra > 0),
                extra_correct_numeric_fields_held=a["exact_numeric_fields"]-b["exact_numeric_fields"],
                extra_covered_numeric_errors=b["covered_numeric_errors"]-a["covered_numeric_errors"])
            if extra:
                affected[key].add(source)
    for name, counts in policies.items():
        counts["reviewed_source_pages"] = len(reviewed[name])
    for key, counts in changes.items():
        counts["source_pages_with_extra_correct_words_held"] = len(affected[key])
    return dict(raw=dict(raw), policies=dict(policies), changes=dict(changes))


def verify(stage, run):
    """Return only aggregates. No page, crop, OCR string or proposed replacement is exported."""
    archive = formats.archive
    archive.sealed(stage/"metadata.json", archive.METADATA)
    decisions = archive.predict(stage/"inputs", run)
    plans, commitment = _freeze(decisions)
    groups, panel = _bind(stage, decisions, plans)
    prior = _prior(groups, panel)
    scores = {kind: _score(groups[kind], prior[kind]) for kind in formats.PRIOR}
    return dict(panel, version=VERSION, prior_sha256=PRIOR_SHA256, flags_sha256=commitment,
                formats={kind: _summary(rows) for kind, rows in scores.items()},
                total=_summary([row for rows in scores.values() for row in rows]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Use python3 -B -m bench.pilot.contexts STAGE RUN")
    try:
        result = verify(Path(sys.argv[1]), Path(sys.argv[2]))
    except (ImportError, KeyError, ValueError, OSError, TypeError, AttributeError, StopIteration):
        raise SystemExit("Could not verify the pinned synthetic format comparison.") from None
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
