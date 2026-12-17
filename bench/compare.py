"""Offline comparison. Only committed synthetic pages and archived answers are read."""
import subprocess
from types import ModuleType
import json
from pathlib import Path

import cv2
import numpy as np

from reader import layout, png

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path.home() / "comptech-bengali-ai"
REVISION = "b48b05717be286a73813240686cd9fa42e9aea4d"


GRID_CANDIDATE = "2dc76852b2d9b5a062b51fd4908d0db2b3b6b590"


def load(name, revision=REVISION):
    if revision not in (REVISION, GRID_CANDIDATE):
        raise ValueError("Unreviewed benchmark revision")
    path = {"segment": "scan-service/app/segment.py",
            "segment_v5": "scan-service/app/segment_v5.py",
            "gcer": "eval/gcer.py"}[name]
    blob = f"{revision}:{path}"
    source = subprocess.check_output(["git", "--no-replace-objects", "-C", str(SOURCE),
                                      "cat-file", "blob", blob])
    module = ModuleType(name)
    exec(compile(source, blob, "exec"), module.__dict__)
    return module


def coverage(regions, references):
    # Count reference centres contained in at least one predicted polygon.
    polygons = [np.asarray(poly, dtype=np.float32) for poly in regions]
    return sum(any(cv2.pointPolygonTest(p, ((l+r)/2, (t+b)/2), False) >= 0
                   for p in polygons) for _, l, t, r, b in references)


def main():
    v3 = load("segment").segment_lines
    v5 = load("segment_v5").segment_lines_v5
    scorer = load("gcer")
    pairs = []
    print("page words | local regions/hits | v3 lines/hits | v5 lines/hits")
    for suite in ("printed", "scans"):
        folder = ROOT / "trials" / suite
        for name, item in json.loads((folder / "reference.json").read_text()).items():
            source = cv2.imread(str(folder / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
            ref = item if suite == "printed" else item["words"]
            angle = 0 if suite == "printed" else item["clockwise"]
            copy = layout.prepare(*source.shape[::-1], source.tobytes(), angle)
            w, h, pixels = png.decode(copy["image_base64"])
            image = cv2.cvtColor(np.frombuffer(pixels, np.uint8).reshape(h,w), cv2.COLOR_GRAY2BGR)
            local = [[[l,t],[r,t],[r,b],[l,b]] for l,t,r,b in copy["regions"]]
            groups = [local] + [[line["poly"] for line in fn(image.copy())["lines"]] for fn in (v3,v5)]
            print(name, len(ref), *(f"{len(g)}/{coverage(g, ref)}" for g in groups))
            raw = json.loads((folder / f"{name}.result.json").read_text())["answer"]
            predicted = json.loads(raw.removeprefix("```json").removesuffix("```"))["words"]
            for truth, guess in zip(ref, predicted, strict=True):
                if any("ঀ" <= c <= "৿" for c in truth[0]):
                    pairs.append((truth[0], guess[0]))
    scores = scorer.evaluate(pairs)
    print("Archived Bangla tokens", len(pairs), {k:round(scores[k], 3) for k in
          ("GER_%", "WER_%", "conjunct_recall_all_%")}, "conjuncts",sum(scores["conjunct_n"].values()))


if __name__ == "__main__":
    main()
