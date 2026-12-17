"""Aggregate-only comparison on ten hash-locked, synthetic printed-numeral runs."""
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import unicodedata

from reader import digits, png
from .replay import require

LOCK = "b730c7a0629f5ae465eb6f127e06169a93857160bab4411b267a9634a592f487"
SCORES = "850bed543857801bf0e7953cda02d12e7ccde681cd1ffd27dbb2ad807712e5ee"
PROBE = "8686b23a8b51e06511b45da3a8c4e4bb4e67be19ae62ee2677ae5eacff3f7bb2"
INPUT = "06c9efc2a47257f5f1cae98fba0edf00bf95f6b67d4407ed33d4b978ccf69214"
LABELS = "f5d515f3f44620aaa77e6618621024abe5016d7bb0cb54df3d2114f80bd67aa3"
BOXES = "b57560d62b0f63428fd53c45079702f2e6b4717614a0ca6c9db64e8f3dee74a2"
TAGS = ["syllable-27"] + [f"numbers42-{arm}-{s}" for arm in ("replay", "homogeneous", "mixed")
                          for s in (1217, 1218, 1219)]
FAMILIES = ("plain", "leading_zero", "repeated", "grouped", "amount", "date", "time", "reference")
SCRIPTS = ("ascii", "bengali", "ascii_flip", "bengali_flip")
# Independent raw endpoints which must reproduce the study in every scope.
ENDPOINTS = ("n", "located", "omitted", "split", "misplaced", "exact", "digit_string", "value",
             "script_only", "punctuation_or_letters", "leading", "leading_exact", "high",
             "high_wrong", "high_value_error")
MIB = 1 << 20


def read(path, pin, limit=MIB):
    require(not path.is_symlink() and path.is_file())
    with path.open("rb") as stream:
        data = stream.read(limit+1)
    require(len(data) <= limit and sha256(data).hexdigest() == pin)
    return data


def encoded(x):
    return (json.dumps(x, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()


def verify(root):
    """Extract integrity pins only. Raw score comparisons happen after prediction."""
    folder = root/"numbers42"
    models = json.loads(read(folder/"models.lock", LOCK))
    runs = json.loads(read(root/"scores/numbers42.json", SCORES))
    require(runs["lock"] == LOCK and runs["test"] == models["probe"] == PROBE)
    require(set(runs["models"]) == set(models["models"]) == set(TAGS))
    read(root/"numprobe42"/"summary.json", PROBE)
    rows, box_pins = [], set()
    for tag in TAGS:
        path = folder/("probe-"+tag)
        info = runs["models"][tag]["probe"]
        box_pins.add(info["box_sha256"])
        summary = json.loads(read(path/"summary.json", info["summary_sha256"]))
        require(summary["input_sha256"] == INPUT and summary["predictions_sha256"] == info["predictions_sha256"]
                and summary["model_sha256"] == models["models"][tag]["model_sha256"]
                and summary["tag"] == tag and summary["n"] == 4096 and summary["batch"] == 32)
        rows.append(read(path/"predictions.jsonl", info["predictions_sha256"], 4*MIB).splitlines())
    require(box_pins == {BOXES})
    return rows, box_pins.pop()


def image(folder, meta):
    from PIL import Image
    key = meta["id"]
    require(meta["img"] == key+".png" and key == meta["image_sha256"])
    raw = read(folder/meta["img"], key)
    with Image.open(BytesIO(raw), formats=["PNG"]) as im:
        require(im.mode == "L" and im.n_frames == 1 and im.size == (meta["width"], meta["height"])
                and 0 < im.width*im.height <= png.MAX_PIXELS)
        return im.tobytes()


def outcomes(width, height, pixels, observed):
    """Use the actual Reader selector, including nonnumeric words and split fragments."""
    words = [dict(text=text, box=dict(bounds=bounds)) for text, bounds in observed]
    line = dict(text=" ".join(w["text"] for w in words), words=words)
    report = digits.compare_page(width, height, pixels, [line], lambda: None)
    require(not report["line_conflicts"])
    items = {v["word_index"]: v for v in report["items"]}
    result = []
    for j, word in enumerate(words):
        item = items.get(j)
        if item is None:
            state = "limited" if any(c.isdigit() for c in word["text"]) else "unselected"
            result.append((state, None, None))
        else:
            require(item.get("reason") != "unavailable")
            result.append((item["status"], item.get("reason"), item.get("candidate", {}).get("text")))
    require(sum(state == "limited" for state, _, _ in result) == report["omitted_words"])
    return tuple(result)


def predict(root):
    files, box_pin = verify(root)
    folder = root/"numprobe42"/"inputs"
    manifest = read(folder/"manifest.jsonl", INPUT, 2*MIB).splitlines()
    require(len(manifest) == 4096)
    digest = sha256()
    all_boxes, records, seen = [], [], set()
    for row, *results in zip(manifest, *files, strict=True):
        meta = json.loads(row)
        require(meta["id"] not in seen)
        seen.add(meta["id"])
        pixels = image(folder, meta)
        w, h = meta["width"], meta["height"]
        by_input, per_run = {}, []
        fixed = None
        for result in results:
            record = json.loads(result)
            words = record.pop("words")
            require(record == meta)
            boxes = [v["box"] for v in words]
            if fixed is None:
                fixed = boxes
            require(fixed == boxes and all(0 <= l < r <= w and 0 <= t < b <= h for l, t, r, b in boxes))
            # The memo is local to this image. No identifier, score or model enters outcomes().
            observed = tuple((v["text"], tuple(v["box"])) for v in words)
            if observed not in by_input:
                by_input[observed] = outcomes(w, h, pixels, observed)
            decided = by_input[observed]
            digest.update(encoded(decided))
            per_run.append((words, decided))
        all_boxes.append(fixed)
        records.append((meta, per_run))
    require(sha256(encoded(all_boxes)).hexdigest() == box_pin)
    return records, digest.hexdigest()


def located(a, b):
    def area(box):
        x, y, r, d = box
        return (r-x)*(d-y)
    intersection = (max(0, min(a[2], b[2]) - max(a[0], b[0])) *
                    max(0, min(a[3], b[3]) - max(a[1], b[1])))
    return 3*intersection >= area(a)+area(b)


def digit_string(text):
    return "".join(c for c in text if c.isdecimal())


def values(text):
    return tuple(unicodedata.decimal(c) for c in text)


def observe(ref, words, decisions):
    """One image contributes once, including when no complete word can be credited."""
    require(len(words) == len(decisions))
    one = len(words) == 1
    found = one and located(ref["box"], words[0]["box"])
    target = unicodedata.normalize("NFC", ref["text"])
    raw = unicodedata.normalize("NFC", words[0]["text"]) if found else ""
    want, got = digit_string(target), digit_string(raw)
    exact = raw == target
    same = values(want) == values(got)
    leading = values(want)[0] == 0
    high = found and words[0]["score"] >= 0.99
    out = Counter(n=1, located=found, omitted=not words, split=len(words)>1, misplaced=one and not found,
                  exact=exact, digit_string=want == got, value=same,
                  script_only=same and want != got, punctuation_or_letters=not exact and want == got,
                  leading=leading, leading_exact=leading and exact,
                  high=high, high_wrong=high and not exact, high_value_error=high and not same,
                  pure=target == want, located_pure=found and target == want)
    if not found:
        prefix = "misplaced_" if one else "fragment_"
        for status, reason, suggestion in decisions:
            out[prefix+"words"] += 1
            out[prefix+status] += 1
            if reason:
                out[prefix+"reason_"+reason] += 1
        out[prefix+"with_suggestion"] += any(v[2] is not None for v in decisions)
        return out
    state, reason, suggestion = decisions[0]
    out["located_"+state] += 1
    if reason:
        out["reason_"+reason] += 1
    if state == "agrees":
        out["false_agreement"] += not exact
    if state == "differs":
        require(suggestion is not None and suggestion != raw)
        out["useful"] += suggestion == target
        out["high_useful"] += high and suggestion == target
        out["regression"] += exact
        out["different_wrong"] += not exact and suggestion != target
        out["digit_string_help"] += got != want and suggestion == want
        out["value_help"] += not same and values(suggestion) == values(want)
        out["value_harm"] += same and values(suggestion) != values(want)
        out["formatted_suggestion"] += target != want
    return out


def score(root, records):
    references = read(root/"numprobe42"/"manifest.jsonl", LABELS, 4*MIB).splitlines()
    baseline = json.loads(read(root/"scores/numbers42.json", SCORES))["models"]
    groups, reports = defaultdict(set), {tag: defaultdict(Counter) for tag in TAGS}
    helped = {tag: set() for tag in TAGS}
    for data, (identity, runs) in zip(references, records, strict=True):
        ref = json.loads(data)
        require(all(ref[k] == v for k, v in identity.items()) and len(ref["words"]) == 1
                and ref["label"] == ref["words"][0]["text"] and ref["family"] in FAMILIES)
        groups[ref["group"]].add(ref["variant"])
        scope = "mixed" if ref["script"].endswith("_flip") else "homogeneous"
        for tag, (words, decisions) in zip(TAGS, runs, strict=True):
            row = observe(ref["words"][0], words, decisions)
            if row["useful"]:
                helped[tag].add(ref["group"])
            for key in ("all", scope, ref["family"], ref["face"]+"-"+ref["weight"]):
                reports[tag][key].update(row)
    require(len(groups) == 512 and all(group == {a+"_"+s for a in "ab" for s in SCRIPTS}
                                       for group in groups.values()))
    for tag, report in reports.items():
        for scope, counts in report.items():
            rows = (4096 if scope == "all" else 512 if scope in FAMILIES
                    else 2048 if scope in ("mixed", "homogeneous") else 1024)
            original = baseline[tag]["probe"]["scores"]["scopes"][scope]
            require(counts["n"] == rows and all(counts[k] == original[k] for k in ENDPOINTS))
            require(counts["located_differs"] == counts["useful"]+counts["regression"]+counts["different_wrong"])
        report["all"]["groups_with_help"] = len(helped[tag])
    return reports


def evaluate(root):
    from PIL import ImageFont, __version__
    records, digest = predict(root)
    return dict(method=digits.VERSION, decisions_sha256=digest, reports=score(root, records),
                pillow=__version__, freetype=ImageFont.core.freetype2_version)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -B -m bench.digits.numerals LAB_DIRECTORY")
    try:
        result = evaluate(Path(sys.argv[1]))
    except (OSError, ImportError, ValueError, TypeError, AttributeError, IndexError, KeyError):
        raise SystemExit("Cannot verify the frozen numeral study or comparison tools.") from None
    print(json.dumps(result, sort_keys=True, indent=2))
