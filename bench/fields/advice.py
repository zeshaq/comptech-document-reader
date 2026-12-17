"""Secondary audit of the existing visual check on the frozen paired predictions."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from bench.digits import numerals
from bench.digits.replay import require
from . import score

ENDPOINTS = ("n", "omitted", "split", "misplaced", "located", "exact", "digit_string", "value",
             "leading", "leading_exact", "high", "high_wrong")
STATES = ("agrees", "differs", "inconclusive", "unselected", "limited")


def decisions(meta, pixels, rows):
    """No references, model identity or scores enter the comparison."""
    memo, decided = {}, []
    for row in rows:
        words = score.tally(meta, row, Counter())
        # The pinned observer writes one sorted UTF-8 dictionary per line.
        # Reject duplicate keys or changed integer types even if Python
        # would otherwise treat the parsed identity as equivalent.
        require(row == numerals.encoded(dict(meta, words=words))[:-1])
        inputs = tuple((w["text"], tuple(w["box"])) for w in words)
        if inputs not in memo:
            memo[inputs] = numerals.outcomes(meta["width"], meta["height"], pixels, inputs)
        decided.append(memo[inputs])
    return decided, len(memo)


def freeze(root, receipt):
    score.private(root)
    folder = root/score.STAGE
    inputs = folder/"inputs"
    score.private(folder)
    score.private(inputs)
    info = json.loads(score.read(folder/"summary.json", score.STUDY))
    blind = score.read(inputs/"manifest.jsonl", info["inputs_sha256"], 2*score.MIB).splitlines()
    require(len(blind) == score.COUNT)
    files, _ = score.runs(root, info["inputs_sha256"], receipt)
    digest = sha256(numerals.encoded([score.STUDY, receipt, score.PAIRS]))
    records, distinct = [], 0
    for item, *rows in zip(blind, *(files[pair] for pair in score.PAIRS), strict=True):
        meta = json.loads(item)
        pixels = numerals.image(inputs, meta)
        result, count = decisions(meta, pixels, rows)
        digest.update(numerals.encoded([meta["id"], result]))
        distinct += count
        records.append((meta, rows, result))
    return digest.hexdigest(), distinct, records, info["labels_sha256"]


def all_agree(items):
    return bool(items) and all(state == "agrees" for state, _, _ in items)


def audit(truth, words, items):
    require(len(words) == len(items))
    if len(truth) == 1:
        counts = numerals.observe(truth[0], words, items)
        for key in ("false_agreement", "different_wrong", "regression", "value_help", "value_harm"):
            counts["high_"+key] = int(counts["high"] and counts[key])
        for state in STATES:
            counts["high_"+state] = int(counts["high"] and counts["located_"+state])
        if counts["split"]:
            counts.update(split_all_agree=all_agree(items),
                          split_any_agree=any(s == "agrees" for s, _, _ in items))
        return counts

    counts = score.observation(truth, words)
    counts.update(words=len(words))
    if not truth:
        prefix = "blank_"
    elif counts["located"]:
        prefix = "located_"
        counts.update(both_agree=all_agree(items))
        for ref, word, item in zip(truth, words, items, strict=True):
            result = numerals.observe(ref, [word], [item])
            for key in ("exact", "false_agreement", "useful", "regression", "different_wrong"):
                counts["word_"+key] += result[key]
        counts.update(any_useful=counts["word_useful"] > 0,
                      any_regression=counts["word_regression"] > 0,
                      help_and_regression=counts["word_useful"] > 0 and counts["word_regression"] > 0)
    elif counts["merged"]:
        prefix = "merged_"
    else:
        prefix = "other_"
        counts.update(misplaced=len(words) == 2)
    for state, _, _ in items:
        counts[prefix+state] += 1
    return counts


def verify(report, baseline, mode):
    """Reconcile every positive denominator and both controls to the primary trial."""
    for scope, group in (("all", ["all"]), ("single_script", ["ascii", "bengali"]),
                         ("mixed", ["alternating", "complement"])):
        counts = report[scope]
        for key in ENDPOINTS:
            require(counts[key] == sum(baseline[s][mode+"_"+key] for s in group))
        require(counts["located"] == sum(counts["located_"+k] for k in STATES))
        require(counts["located_differs"] == counts["useful"]+counts["regression"]+counts["different_wrong"])
        require(counts["high"] == sum(counts["high_"+k] for k in STATES))
        require(counts["high_differs"] == sum(counts["high_"+k] for k in ("useful", "regression", "different_wrong")))
        require(counts["fragment_words"] == sum(counts["fragment_"+k] for k in STATES))
        require(counts["split_all_agree"] <= counts["split_any_agree"] <= counts["split"])
    for scope in ("blank", "double"):
        counts = report[scope]
        for key, value in baseline[scope].items():
            if key.startswith(mode+"_"):
                require(counts[key.removeprefix(mode+"_")] == value)
        require(counts["words"] == sum(counts[p+k] for p in ("blank_", "merged_", "located_", "other_")
                                         for k in STATES))
    double = report["double"]
    require(double["merged"] == sum(double["merged_"+k] for k in STATES))
    require(double["n"] == sum(double[k] for k in ("located", "merged", "omitted", "extra", "misplaced")))
    require(2*double["located"] == sum(double["located_"+k] for k in STATES))
    require(double["located_differs"] == sum(double["word_"+k] for k in ("useful", "regression", "different_wrong")))


def evaluate(root, receipt):
    from PIL import ImageFont, __version__
    digest, distinct, records, pin = freeze(root, receipt)
    baseline = score.evaluate(root, receipt)
    labels = score.read(root/score.STAGE/"manifest.jsonl", pin, 6*score.MIB).splitlines()
    reports = {mode: {tag: defaultdict(Counter) for tag in score.TAGS} for mode in score.MODES}
    helped = defaultdict(set)
    for label, (meta, rows, results) in zip(labels, records, strict=True):
        ref = json.loads(label)
        require(all(ref[k] == v for k, v in meta.items()))
        truth = ref["words"]
        for pair, row, items in zip(score.PAIRS, rows, results, strict=True):
            mode, tag = pair
            counts = audit(truth, json.loads(row)["words"], items)
            report = reports[mode][tag]
            if len(truth) == 1:
                require(ref["script"] in ("ascii", "bengali", "alternating", "complement"))
                if counts["useful"]:
                    helped[pair].add(ref["group"])
                report["all"].update(counts)
                report["mixed" if ref["script"] in ("alternating", "complement") else "single_script"].update(counts)
            else:
                report[ref["family"]].update(counts)
    for mode, tag in score.PAIRS:
        report = reports[mode][tag]
        report["all"]["groups_with_help"] = len(helped[mode, tag])
        verify(report, baseline["reports"][tag], mode)
    return dict(study=score.STUDY, receipt=receipt, method=numerals.digits.VERSION,
                decisions_sha256=digest, distinct=distinct, reports=reports,
                pillow=__version__, freetype=ImageFont.core.freetype2_version)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 -B -m bench.fields.advice LAB_DIRECTORY INDEX_SHA256")
    try:
        result = evaluate(Path(sys.argv[1]), sys.argv[2])
    except (AttributeError, ImportError, IndexError, KeyError, OSError, RecursionError, TypeError, ValueError):
        raise SystemExit("Cannot verify the secondary field comparison.") from None
    print(json.dumps(result, indent=2, sort_keys=True))
