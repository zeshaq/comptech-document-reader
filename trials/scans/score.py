"""Replay recorded observations against the pre-rendered synthetic references."""
import base64
import hashlib
import json
from unicodedata import normalize

from reader.layout import compare, overlap
from .pages import ROOT, pages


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
