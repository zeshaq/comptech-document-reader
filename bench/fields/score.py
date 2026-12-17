"""Paired whole-field counts. No models, labels or individual predictions in the output."""
import base64
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import sys
from unicodedata import normalize

from reader import png
from bench.digits.numerals import LOCK, MIB, TAGS, digit_string, located, read, values
from bench.digits.replay import require
from .stage import COUNT, STAGE, STUDY, private

SCRIPTS = {
    "read_fields.py": "e2eee4279e89cbc42db1ce6e595ba8cc4abc9a4cb6c4bbe1c7881f46b81ce686",
    "read_scratch.py": "08ba37f09c1fe3034ddf391d9b74f0c96bae639a26c1f2c361f7edb4baa18737",
    "scratch_net.py": "cb7b878c036c4cd407e60c594684d551213c8ea8a7a3c78fac44c5075799d1cd",
    "ink.py": "bcea3c1b5c6acabea6e82aeeaed614d453a53ada20fe34fd128f6eebb30ce172",
}
MODES = ("standard", "field")
PAIRS = list(product(MODES, TAGS))


def runs(root, inputs, receipt):
    models = json.loads(read(root/"numbers42"/"models.lock", LOCK))["models"]
    folder = root/(STAGE+"-runs")
    private(folder)
    index = json.loads(read(folder/"index.json", receipt))
    require(index["version"] == "reader-fields43-v1" and index["input_sha256"] == inputs
            and index["script_sha256"] == SCRIPTS["read_fields.py"] and index["lock_sha256"] == LOCK)
    files, summaries = {}, {}
    for entry in index["runs"]:
        pair = mode, tag = entry["mode"], entry["tag"]
        require(pair in PAIRS and pair not in files)
        path = folder/mode/tag
        private(path)
        summary = json.loads(read(path/"summary.json", entry["summary_sha256"]))
        expected = dict(mode=mode, tag=tag, score_kind="ctc", model_sha256=models[tag]["model_sha256"],
                        input_sha256=inputs, predictions_sha256=entry["predictions_sha256"],
                        script_sha256=SCRIPTS["read_fields.py"], scripts=SCRIPTS, n=COUNT,
                        training_scripts=models[tag]["training_scripts"], stage=models[tag]["stage"],
                        rgb=0, batch=32, seed=1217, matmul_tf32=False, cudnn_tf32=True, cudnn_benchmark=False,
                        torch="2.8.0+cu128", cuda="12.8", gpu_name="NVIDIA L40S")
        require(all(type(summary[k]) is type(v) and summary[k] == v for k, v in expected.items()))
        files[pair] = read(path/"predictions.jsonl", entry["predictions_sha256"], 8*MIB).splitlines()
        summaries[pair] = summary
    require(files.keys() == set(PAIRS))
    return files, summaries


def measured(w, pixels):
    """Independent integer implementation of the observer's dark-column test."""
    lo, hi = min(pixels), max(pixels)
    cutoff = min(155, hi-60, (hi+lo)//2)
    mask = pixels.translate(bytes(int(v <= cutoff) for v in range(256)))
    columns = []
    for x in range(w):
        col = mask[x::w]
        y = col.find(b"\x01")
        if y >= 0:
            columns.append((x, y, col.rfind(b"\x01")+1))
    return columns


def check_positions(columns, boxes, mode):
    """Every dark column belongs to one tight region, in order, with a gap at every cut."""
    if mode == "field":
        require(len(boxes) == int(bool(columns)))
    start = 0
    for l, t, r, b in boxes:
        stop = start
        while stop < len(columns) and columns[stop][0] < r:
            stop += 1
        block = columns[start:stop]
        require(block and block[0][0] == l and block[-1][0]+1 == r
                and min(y for _, y, _ in block) == t and max(y for _, _, y in block) == b)
        require(stop == len(columns) or columns[stop][0] > r)
        start = stop
    require(start == len(columns))


def frames(box):
    l, t, r, b = box
    width = round((r-l)*28/(b-t))
    return width > 248, (min(248, max(16, width))+11)//4


def tally(metadata, record, widths):
    result = json.loads(record)
    words = result.pop("words")
    require(result == metadata and type(words) is list and len(words) <= 256)
    wide = 0
    for v in words:
        require(v.keys() == {"box", "text", "score"} and type(v["text"]) is str and len(v["text"]) <= 256
                and type(v["score"]) in (int, float) and 0 <= v["score"] <= 1
                and type(v["box"]) is list and all(type(i) is int for i in v["box"]))
        l, t, r, b = v["box"]
        require(0 <= l < r <= metadata["width"] and 0 <= t < b <= metadata["height"])
        compressed, steps = frames(v["box"])
        wide += compressed
        widths["max_frame_regions"] += steps == 64
    widths.update(regions=len(words), wide_regions=wide, wide_fields=int(wide > 0))
    return words


def whole(target, words):
    one = len(words) == 1
    present = one and located(target["box"], words[0]["box"])
    raw = normalize("NFC", words[0]["text"]) if present else ""
    truth = normalize("NFC", target["text"])
    want, got = digit_string(truth), digit_string(raw)
    high = present and words[0]["score"] >= 0.99
    exact = raw == truth
    leading = values(want)[0] == 0
    result = Counter(n=1, located=present, omitted=not words, split=len(words)>1,
                     misplaced=one and not present, wrong_text=present and not exact, exact=exact,
                     digit_string=want == got, value=values(want) == values(got),
                     leading=leading, leading_exact=leading and exact, high=high, high_wrong=high and not exact)
    if one:
        compressed, available = frames(words[0]["box"])
        needed = len(truth)+sum(a == b for a, b in zip(truth, truth[1:]))
        result.update(compressed=compressed, frames_short=available < needed, full_frames=available == 64)
    return result


def observation(truth, words):
    if not truth:
        return Counter(n=1, false_region=bool(words), false_text=any(v["text"] for v in words))
    if len(truth) == 2:
        positioned = len(words) == 2 and all(located(t["box"], w["box"]) for t, w in zip(truth, words))
        exact = positioned and all(normalize("NFC", w["text"]) == t["text"] for t, w in zip(truth, words))
        return Counter(n=1, merged=len(words) == 1, omitted=not words, extra=len(words)>2,
                       located=positioned, exact=exact)
    target, = truth
    return whole(target, words)


def paired(truth, standard, field):
    a, b = observation(truth, standard), observation(truth, field)
    counts = Counter({"standard_"+k: int(v) for k, v in a.items()})
    counts.update({"field_"+k: int(v) for k, v in b.items()})
    if len(truth) == 1:
        shared = len(standard) == len(field) == 1 and standard[0]["box"] == field[0]["box"]
        counts.update(gains=not a["exact"] and b["exact"], losses=a["exact"] and not b["exact"],
                      recovered_splits=a["split"] and b["exact"], identical_box=shared,
                      text_changed=shared and standard[0]["text"] != field[0]["text"],
                      score_changed=shared and standard[0]["score"] != field[0]["score"])
    return counts


def scopes(ref):
    if len(ref["words"]) != 1:
        return [ref["family"]]
    face, weight, size = ref["style"]
    return ["all", ref["family"], ref["capture"], ref["script"], face+"-"+weight,
            "tracked" if ref["spacing"] else "ordinary", "size_"+str(size)]


def evaluate(root, receipt):
    private(root)
    folder = root/STAGE
    private(folder)
    inputs = folder/"inputs"
    private(inputs)
    info = json.loads(read(folder/"summary.json", STUDY))
    blind = read(inputs/"manifest.jsonl", info["inputs_sha256"], 2*MIB).splitlines()
    labels = read(folder/"manifest.jsonl", info["labels_sha256"], 6*MIB).splitlines()
    require(len(blind) == len(labels) == info["n"] == COUNT)
    files, summaries = runs(root, info["inputs_sha256"], receipt)
    widths = defaultdict(Counter)
    reports = {tag: defaultdict(Counter) for tag in TAGS}
    bases = {tag: defaultdict(Counter) for tag in TAGS}
    for metadata, label, *rows in zip(blind, labels, *(files[p] for p in PAIRS), strict=True):
        meta, ref = json.loads(metadata), json.loads(label)
        require(all(ref[k] == v for k, v in meta.items()) and meta["id"] == meta["image_sha256"]
                and meta["img"] == meta["id"]+".png")
        raw = read(inputs/meta["img"], meta["id"])
        w, h, pixels = png.decode(base64.b64encode(raw).decode())
        require((w, h) == (meta["width"], meta["height"]) == (480, 96))
        x, y, right, bottom = ref["zone"]
        require((right-x, bottom-y) == (w, h))
        for word in ref["words"]:
            l, t, r, b = word["box"]
            require(word["page_box"] == [x+l, y+t, x+r, y+b])
        columns = measured(w, pixels)
        by_pair, positions = {}, {}
        for pair, row in zip(PAIRS, rows, strict=True):
            mode, tag = pair
            words = tally(meta, row, widths[pair])
            boxes = [v["box"] for v in words]
            if mode not in positions:
                check_positions(columns, boxes, mode)
                positions[mode] = boxes
            require(boxes == positions[mode])
            by_pair[pair] = words
        for tag in TAGS:
            metrics = paired(ref["words"], by_pair["standard", tag], by_pair["field", tag])
            for scope in scopes(ref):
                reports[tag][scope].update(metrics)
            if len(ref["words"]) == 1:
                bases[tag][ref["group"]].update(metrics)
    for pair, summary in summaries.items():
        for k in ("regions", "wide_regions", "wide_fields", "max_frame_regions"):
            require(widths[pair][k] == summary[k])
    for tag, report in reports.items():
        require(len(bases[tag]) == 256 and report["all"]["standard_n"] == 4096
                and report["blank"]["standard_n"] == report["double"]["standard_n"] == 128)
        for stats in bases[tag].values():
            require(stats["standard_n"] == stats["field_n"] == 16)
            report["groups"].update(n=1, improved=stats["gains"] > stats["losses"],
                                    worsened=stats["gains"] < stats["losses"],
                                    standard_complete=stats["standard_exact"] == 16,
                                    field_complete=stats["field_exact"] == 16)
    return dict(study=STUDY, receipt=receipt, reports=reports)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 -B -m bench.fields.score LAB_DIRECTORY INDEX_SHA256")
    try:
        result = evaluate(Path(sys.argv[1]), sys.argv[2])
    except (AttributeError, IndexError, KeyError, OSError, RecursionError, TypeError, ValueError):
        raise SystemExit("Cannot verify the sealed paired field predictions.") from None
    print(json.dumps(result, indent=2, sort_keys=True))
