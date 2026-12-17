"""Experimental word boxes on clean, upright print. No text or font input."""
from itertools import pairwise

from reader import layout, png


def _boundaries(width, band):
    """Cut a line between adjacent runs of dark columns."""
    dark = band.translate(bytes([1]*128 + [0]*128))
    height = len(band) // width
    heights = []
    active = bytearray(width)
    for x in range(width):
        col = dark[x::width]
        if 1 in col:
            active[x] = 1
            heights.append(height - col.index(1) - col[::-1].index(1))

    # A few high marks or deep descenders can inflate a line's full height.
    # Estimate the body from the 70th percentile of occupied column heights.
    body = sorted(heights)[len(heights)*7//10]
    runs = list(layout.spans(active, 0))
    yield 0
    for (left, end), (start, right) in pairwise(runs):
        gap = start - end
        # A connected headline often joins much of a Bangla word. A smaller
        # gap can separate two words here than between individual letters.
        wide = max(end-left, right-start) >= 1.5*body
        limit = (0.225 if wide else 0.375)*body
        if right == runs[-1][1] and right-start <= body/4:
            # Keep thin trailing punctuation, including a danda, nearby.
            limit = 0.55*body
        if gap > limit:
            yield (end+start)//2
    yield width


def regions(width, height, pixels):
    """Use a prepared raster. Return None for any overflow, never a prefix."""
    if not (0 < width <= layout.MAX_SIDE and 0 < height <= layout.MAX_SIDE
            and width*height == len(pixels) <= png.MAX_PIXELS):
        raise ValueError("Invalid prepared raster")
    bands = layout.line_bands(width, height, pixels)
    if bands is None:
        return None
    boxes = []
    for top, bottom in bands:
        band = pixels[top*width:bottom*width]
        # Keep light antialiasing within each partition. The experiment
        # assumes uniform paper mapped to 255 by contrast adjustment.
        for start, stop in pairwise(_boundaries(width, band)):
            left, y0, right, y1 = stop, bottom, start, top
            for y in range(top, bottom):
                row = pixels[y*width+start:y*width+stop]
                ink = row.strip(b"\xff")
                if ink:
                    x = start + len(row) - len(row.lstrip(b"\xff"))
                    left = min(left, x)
                    right = max(right, x + len(ink))
                    y0 = min(y0, y)
                    y1 = y+1
            boxes.append([left, y0, right, y1])
            if len(boxes) > layout.MAX_REGIONS:
                return None
    return boxes
