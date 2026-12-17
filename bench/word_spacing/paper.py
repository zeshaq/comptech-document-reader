"""Stress box edges with near-white specks on development inputs only."""
from collections import Counter, defaultdict
import json

from reader import layout
from . import candidate, compare


def speckle(pixels):
    changed = bytearray(pixels)
    for index in range(0, len(pixels), 101):
        if pixels[index] == 255:
            changed[index] = 254
    return bytes(changed)


def dark_bounds(width, pixels, boxes):
    """Hold every partition fixed and tighten only to its dark pixels."""
    if boxes is None:
        return None
    result = []
    for x0, y0, x1, y1 in boxes:
        left, top, right, bottom = x1, y1, x0, y0
        for y in range(y0, y1):
            for x in range(x0, x1):
                if pixels[y*width+x] < 128:
                    left, top = min(left, x), min(top, y)
                    right, bottom = max(right, x+1), y+1
        if left >= right:
            raise ValueError("Candidate box lacks dark ink")
        result.append([left, top, right, bottom])
    return result


def run(samples):
    totals = defaultdict(Counter)
    mask = bytes([1]*128 + [0]*128)
    for _, _, width, height, pixels, words in samples:
        for paper, raw in (("clean", pixels), ("speckled", speckle(pixels))):
            page, prepared = layout.prepare_with_pixels(width, height, raw)
            boxes = candidate.regions(width, height, prepared)
            dark = dark_bounds(width, prepared, boxes)
            if paper == "clean":
                reference = prepared.translate(mask), dark
            elif reference != (prepared.translate(mask), dark):
                raise ValueError("Paper change affected the dark mask or its boxes")
            for arm, regions in (("current", page["regions"]), ("candidate", boxes), ("dark", dark)):
                totals[paper, arm].update(compare.scores(words, regions, width, height))
    return {f"{paper}_{arm}": compare.report(data) for (paper, arm), data in totals.items()}


if __name__ == "__main__":
    from . import development

    print(json.dumps(run(development.pages()), indent=2))
