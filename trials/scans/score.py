"""Replay recorded observations against the pre-rendered synthetic references."""
import base64
import hashlib
import json
from unicodedata import normalize

from reader.layout import overlap
from .pages import ROOT, pages


def compare(regions, bounds):
    """Frozen decision rule for the original scan trial only."""
    if regions is None or len(bounds) * len(regions) > 250_000:
        return {"status": "unavailable"}
    candidates = [[] for _ in bounds]
    claims = [0] * len(regions)
    for i, box in enumerate(bounds):
        for j, region in enumerate(regions):
            score = overlap(box, region)
            if score >= 0.5:
                candidates[i].append((j, score))
                claims[j] += 1
    matches = []
    warnings = []
    used = set()
    for i, options in enumerate(candidates):
        if not options:
            warnings.append(dict(word=i, reason="no_overlap_match"))
        elif len(options) != 1 or claims[options[0][0]] != 1:
            warnings.append(dict(word=i, reason="ambiguous_match"))
        else:
            j, score = options[0]
            # A simple row-order alignment can skip the excess on one side.
            # Anything beyond that would require both omissions and additions.
            delta = len(regions) - len(bounds)
            if not min(0, delta) <= j - i <= max(0, delta):
                warnings.append(dict(word=i, reason="order_conflict", candidate=j))
                continue
            used.add(j)
            matches.append(dict(word=i, region=j, overlap=round(score, 4)))
    return dict(status="compared", matches=matches, warnings=warnings,
                unmatched_regions=[i for i in range(len(regions)) if i not in used])


def table(words):
    slots = [(row, col, 1, 3 if row in (0, 5) and col == 0 else 1)
             for row in range(6) for col in ((0, 3) if row in (0, 5) else range(4))]
    return [[*slot, word[0]] for slot, word in zip(slots, words[4:], strict=True)]


def main():
    for name, words, page in pages():
        record = json.loads((ROOT / f"{name}.result.json").read_text())
        if hashlib.sha256(base64.b64decode(page["image_base64"])).hexdigest() != record["sha256"]:
            raise ValueError("Prepared PNG differs from submitted bytes")
        data = json.loads(record["answer"].removeprefix("```json").removesuffix("```"))
        pairs = list(zip(words, data["words"], strict=True))
        boxes = [w[1:5] for w in data["words"]]
        local = page["regions"]
        result = compare(local, boxes)
        truth = [w[1:] for w in words]
        correct = sum(normalize("NFC", a[0]) == normalize("NFC", b[0]) for a,b in pairs)
        model_good = {i for i, box in enumerate(boxes) if overlap(box, truth[i]) >= 0.5}
        accepted = {m["word"] for m in result["matches"]}
        grounded = sum(overlap(local[m["region"]], truth[m["word"]]) >= 0.5
                       for m in result["matches"])
        expected = table(words) if name == "form" else []
        if data["cells"] != expected:
            raise ValueError("Unexpected cell structure or content")
        print(name, "words", len(words), "correct", correct, "cells", len(expected),
              "local", len(local), "model good", len(model_good),
              "flagged", len(result["warnings"]), "bad missed", len(accepted - model_good),
              "good flagged", len(model_good - accepted), "grounded", grounded)


if __name__ == "__main__":
    main()
