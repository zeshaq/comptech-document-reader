"""Measure candidate regions against the ink of separately rendered words."""
from collections import Counter
from statistics import mean

from reader import layout, png
from . import check


def word_ink(name, ref, source):
    """Rebuild the frozen page without using any detected lines or boxes."""
    from PIL import Image, ImageDraw
    from .generate import PAGES, placements

    width, angle, family, paper, colour, bottom, rows = PAGES[name]
    height = ref["width"] if angle in (90, 270) else ref["height"]
    canvas = Image.new("L", (width, height), paper)
    lines = []
    y = 0
    for (gap, left, size, text), line in zip(rows, ref["lines"], strict=True):
        if text != line["text"]:
            raise ValueError(f"Changed reference text on {name}")
        layers = []
        weight = "Regular" if lines else "Bold"
        for word, point, font, _ in placements(text, width, family, size, weight):
            layer = Image.new("L", (width + 2*size, 4*size), paper)
            ImageDraw.Draw(layer).text(point, word, font=font, anchor="ls", fill=colour)
            # Include all antialiasing, including on the faded page.
            layers.append({(j % layer.width, j // layer.width): v
                           for j, v in enumerate(layer.tobytes()) if v != paper})
        x0 = min(x for layer in layers for x, _ in layer)
        y0 = min(t for layer in layers for _, t in layer)
        y += gap
        words = []
        for layer in layers:
            ink = {(left+x-x0, y+t-y0): v for (x, t), v in layer.items()}
            for point, grey in ink.items():
                canvas.putpixel(point, grey)
            words.append(ink.keys())
        lines.append(words)
        y = 1 + max(t for word in words for _, t in word)
    stored = canvas.rotate(angle, expand=True)
    if y + bottom != height or (*stored.size, stored.tobytes()) != source:
        raise ValueError(f"Word layers do not reproduce the frozen pixels on {name}")
    return lines


def measure(words, regions):
    """A hit requires actual ink. A unique pair has one hit on each side."""
    hits = []
    counts = Counter()
    for x0, y0, x1, y1 in regions:
        touched = [i for i, ink in enumerate(words)
                   if any(x0 <= x < x1 and y0 <= y < y1 for x, y in ink)]
        hits.append(touched)
        counts.update(touched)
    overlaps = []
    for box, touched in zip(regions, hits, strict=True):
        if len(touched) == 1 and counts[touched[0]] == 1:
            xs, ys = zip(*words[touched[0]])
            bounds = [min(xs), min(ys), max(xs)+1, max(ys)+1]
            overlaps.append(layout.overlap(box, bounds))
    stats = Counter(words=len(words), regions=len(regions), pairs=len(overlaps),
                    missing=len(words)-len(counts), empty=hits.count([]),
                    merged=sum(len(hit) > 1 for hit in hits),
                    split=sum(n > 1 for n in counts.values()),
                    fewer=int(len(regions) < len(words)), more=int(len(regions) > len(words)))
    return stats, overlaps


def main():
    totals = Counter()
    overlaps = []
    for name, ref, encoded in check.pages():
        check.check_page(name, ref, encoded)
        source = png.decode(encoded)
        lines = word_ink(name, ref, source)
        regions = layout.prepare(*source, ref["clockwise"])["regions"]
        if regions is None:
            raise ValueError(f"Region overflow on {name}")
        page = Counter()
        for words, line in zip(lines, ref["lines"], strict=True):
            _, top, _, bottom = line["bounds"]
            boxes = [box for box in regions if top <= box[1] < box[3] <= bottom]
            stats, scores = measure(words, boxes)
            page.update(stats)
            overlaps.extend(scores)
        if page["regions"] != len(regions):
            raise ValueError(f"Region outside a single reference line on {name}")
        totals.update(page)
        print(name, dict(page))
    print("Total", dict(totals))
    if overlaps:
        print(f"One-to-one IoU mean {mean(overlaps):.4f}, minimum {min(overlaps):.4f}, "
              f"{overlaps.count(1)} exact boxes")


if __name__ == "__main__":
    main()
