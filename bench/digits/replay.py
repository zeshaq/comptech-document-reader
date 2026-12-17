"""Aggregate-only retrospective replay of the sealed synthetic Reader format study."""
import base64
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

from reader import digits, layout, png

METADATA = "1b1d9309df2ccc84498b6a6d12274c46557c60c9cfc230bac49fee81f6684c18"
PAGES = "8e3ee7d577f05116cc33dceb3555c27ba21a8bda964ce1a08393312367c8d266"
MANIFEST = "44488a1b01f0254495177a2d0887954db623816d51f28571312ea48c37972854"
OBSERVATIONS = "05e1ecb5be982db46a471ff887f96d0aed264bbc3050213ac5ab1cb715190f1b"
SUMMARY = "a816e942285ca91fbfd95bbc437762063d2e45817d32655c1a306b7c06335c48"
DECIMAL = dict(zip("0123456789০১২৩৪৫৬৭৮৯", "0123456789"*2))


def require(condition):
    if not condition:
        raise ValueError


def sealed(path, digest):
    require(not path.is_symlink() and path.is_file())
    with path.open("rb") as f:
        blob = f.read(png.MAX_BYTES + 1)
    require(len(blob) <= png.MAX_BYTES and sha256(blob).hexdigest() == digest)
    return blob


@dataclass(frozen=True)
class Reading:
    text: str
    box: tuple
    status: str
    proposed: str
    reason: str | None = None


def check_crop(width, height, pixels, words):
    """No metadata, scores, page order or ground truth enters the check."""
    # The saved observer has words only. Its line is the space-joined sequence.
    line = dict(text=" ".join(w["text"] for w in words), words=words)
    result = digits.compare_page(width, height, pixels, [line], lambda: None)
    require(not result["omitted_words"] and not result["line_conflicts"])
    items = {item["word_index"]: item for item in result["items"]}
    readings = []
    for j, word in enumerate(words):
        item = items.get(j, {})
        require(item.get("reason") != "unavailable")
        proposed = item.get("candidate", {}).get("text", word["text"])
        readings.append(Reading(word["text"], tuple(word["box"]["bounds"]),
                                item.get("status", "unselected"), proposed, item.get("reason")))
    return tuple(readings)


def predict(inputs, run):
    sealed(run/"summary.json", SUMMARY)
    rows = sealed(inputs/"manifest.jsonl", MANIFEST).splitlines()
    observations = sealed(run/"observations.jsonl", OBSERVATIONS).splitlines()
    records = {item["id"]: item for item in map(json.loads, observations)}
    require(len(records) == len(observations) == len(rows) == 336)
    decisions = {}
    for row in map(json.loads, rows):
        key = row["id"]
        record = records[key]
        require(key not in decisions and row["img"] == key+".png"
                and key == row["image_sha256"] == record["image_sha256"])
        raw = sealed(inputs/row["img"], key)
        w, h, pixels = png.decode(base64.b64encode(raw).decode("ascii"))
        require(w == row["width"] == record["width"] and h == row["height"] == record["height"])
        words = [dict(text=v["text"], box=dict(bounds=v["box"])) for v in record["words"]]
        decisions[key] = (w, h, check_crop(w, h, pixels, words))
    return decisions


def place(bands, decisions):
    placed = []
    chars = area = items = 0
    for band in bands:
        width, height, readings = decisions[band["id"]]
        x0, top, x1, bottom = band["bounds"]
        require(x0 == 0 and width == x1 and bottom-top == height)
        for obs in readings:
            l, t, r, b = obs.box
            require(0 <= l < r <= width and 0 <= t < b <= height)
            placed.append(Reading(obs.text, (l, top+t, r, top+b), obs.status, obs.proposed, obs.reason))
            if obs.status != "unselected":
                items += 1
                chars += len(obs.text)
                area += (r-l)*(b-t)
    # Ensure checking unique crops separately never bypassed a page limit.
    require(items <= digits.MAX_WORDS and chars <= digits.MAX_CHARACTERS and area <= digits.MAX_PIXELS)
    return placed


def align(expected, actual):
    """Accept only mutually unique intersections at IoU >= 1/2. Never match by text."""
    pairs = [(i, j) for i, ref in enumerate(expected) for j, obs in enumerate(actual)
             if layout.overlap(ref["box"], obs.box) >= 0.5]
    left, right = Counter(i for i, _ in pairs), Counter(j for _, j in pairs)
    return {i: j for i, j in pairs if left[i] == right[j] == 1}


def value(text):
    if text and all(c in DECIMAL for c in text):
        return "".join(DECIMAL[c] for c in text)
    return None


def error_kind(target, raw):
    if value(raw) is None:
        return "non_digit_or_missing"
    if len(raw) != len(target):
        return "length"
    if value(raw) == value(target):
        return "script"
    if any(x.isascii() != y.isascii() for x, y in zip(target, raw)):
        return "value_and_script"
    return "value"


def score_page(expected, actual, distinct):
    matches = align(expected, actual)
    unused = set(range(len(actual))) - set(matches.values())
    ordered = len(matches) == len(expected) == len(actual) and all(i == j for i, j in matches.items())
    counts = Counter(pages=1, words=len(expected), missed=len(expected)-len(matches), extras=len(unused),
                     extra_suggestions=sum(actual[j].status == "differs" for j in unused))
    for i, ref in enumerate(expected):
        target = ref["text"]
        obs = actual[matches[i]] if i in matches else Reading("", (), "missing", "")
        raw, proposed = obs.text, obs.proposed
        counts["raw_words"] += raw == target
        counts["proposed_words"] += proposed == target
        if value(target) is None:
            counts["controls"] += 1
            counts["embedded_digits"] += any(c in DECIMAL for c in target)
            counts["control_suggestions"] += obs.status == "differs"
            continue
        distinct["strings"].add(target)
        counts["numbers"] += 1
        counts[obs.status] += 1
        if obs.reason:
            counts["reason_" + obs.reason] += 1
        leading = len(target) > 1 and value(target).startswith("0")
        counts["leading"] += leading
        mixed = not target.isascii() and any(c.isascii() for c in target)
        counts["mixed"] += mixed
        for name, text in (("raw", raw), ("proposed", proposed)):
            counts[name+"_exact"] += text == target
            counts[name+"_values"] += value(text) == value(target)
            counts[name+"_mixed_exact"] += mixed and text == target
            counts[name+"_leading_exact"] += leading and text == target
            if leading:
                zeroes = len(target) - len(target.lstrip("0০"))
                counts[name+"_lost_zeroes"] += len(text) - len(text.lstrip("0০")) < zeroes
            if text != target:
                counts[name+"_"+error_kind(target, text)] += 1
                distinct[name+"_errors"].add(target)
        if raw == target:
            counts["regressions"] += proposed != target
        elif proposed == target:
            counts["useful"] += 1
            distinct["useful"].add(target)
        elif obs.status == "differs":
            counts["different_wrong"] += 1
        elif obs.status == "agrees":
            counts["false_agreements"] += 1
        else:
            counts["unresolved"] += 1
    for name in ("raw", "proposed"):
        counts[name+"_pages"] = int(ordered and counts[name+"_words"] == len(expected))
    return counts


def score(pages, decisions):
    groups, distinct = defaultdict(Counter), defaultdict(set)
    used = set()
    for page in pages:
        used.update(band["id"] for band in page["bands"])
        expected = [v for row in page["gold"] for v in row["words"]]
        actual = place(page["bands"], decisions)
        counts = score_page(expected, actual, distinct)
        groups[page["format"]].update(counts)
        groups["all"].update(counts)
        distinct["source_pages"].add((page["pair"], page["member"]))
    require(used == decisions.keys())
    keys = ("source_pages", "strings", "raw_errors", "proposed_errors", "useful")
    return dict(counts=groups, distinct={k: len(distinct[k]) for k in keys})


def replay(stage, run):
    from PIL import ImageFont, __version__
    sealed(stage/"metadata.json", METADATA)
    decisions = predict(stage/"inputs", run)
    # Commit to every prediction in memory before loading any reference transcription.
    digest = sha256(json.dumps(decisions, default=vars, sort_keys=True).encode()).hexdigest()
    pages = list(map(json.loads, sealed(stage/"pages.jsonl", PAGES).splitlines()))
    result = score(pages, decisions)
    totals = result["counts"]["all"]
    require((totals["pages"], totals["words"], totals["numbers"]) == (128, 2688, 384))
    return dict(result, method=digits.VERSION, decisions_sha256=digest, unique_crops=len(decisions),
                pillow=__version__, freetype=ImageFont.core.freetype2_version)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 -B -m bench.digits.replay STAGE RUN")
    try:
        summary = replay(Path(sys.argv[1]), Path(sys.argv[2]))
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit("Cannot verify the frozen synthetic study or comparison tools.") from None
    print(json.dumps(summary, indent=2, sort_keys=True))
