"""Experimental preparation of a bounded, single-column greyscale scan.

This module has no model, network or file dependencies. The temporary
detection masks are distinct from the continuous-tone reading copy.
"""
from dataclasses import dataclass
from itertools import groupby, pairwise
from random import Random

from . import layout, png
from .geometry import ScanLimit, ScanMap, max_rise, upright


@dataclass
class Preparation:
    geometry: ScanMap
    pixels: bytes
    image_base64: str
    bands: list[tuple[int, int]]
    regions: list[list[int]]


# For a measured paper level p map each grey value v to max(p-v, 0).
_DIFFERENCE = tuple(bytes(range(p, 0, -1)) + bytes(256-p) for p in range(256))


def _fill_troughs(row):
    # If brighter paper is visible on both sides of a broad stroke,
    # avoid interpreting its relatively flat interior as the background.
    for i, value in enumerate(row):
        left = row[max(0, i-4):i+1]
        right = row[i:i+5]
        paper = min(max(left), max(right))
        # A smooth valley can be an ordinary shadow. Require a distinct
        # edge on each side before filling a dark interior.
        if (paper-value >= layout.MIN_CONTRAST
                and any(a-b >= layout.MIN_CONTRAST for a, b in pairwise(left))
                and any(b-a >= layout.MIN_CONTRAST for a, b in pairwise(right))):
            yield paper
        else:
            yield value


def _paper_nodes(w, h, pixels, check):
    """Sample a local paper level on a 16-pixel grid, including edge nodes."""
    nodes = []
    for y in range(0, h+16, 16):
        check()
        row = []
        for x in range(0, w+16, 16):
            x0, x1 = max(0, min(w-1, x)-10), min(w, x+11)
            y0, y1 = max(0, min(h-1, y)-10), min(h, y+11)
            sample = b"".join(pixels[j*w+x0:j*w+x1] for j in range(y0, y1))
            row.append(sorted(sample)[len(sample)*4//5])
        nodes.append(list(_fill_troughs(row)))
    for x, column in enumerate(zip(*nodes)):
        for y, value in enumerate(_fill_troughs(column)):
            nodes[y][x] = value
    # A broad stroke can cover a sample window. Paper can darken by at
    # most 16 levels per grid cell. Fill isolated troughs in both axes.
    for row in nodes:
        for i in range(1, len(row)):
            row[i] = max(row[i], row[i-1]-16)
        for i in range(len(row)-2, -1, -1):
            row[i] = max(row[i], row[i+1]-16)
    for order in (nodes, nodes[::-1]):
        for previous, row in pairwise(order):
            for i, v in enumerate(previous):
                row[i] = max(row[i], v-16)
    return nodes


def _darkness(w, h, pixels, check):
    """Interpolate background levels to avoid visible blocks on smooth paper."""
    nodes = _paper_nodes(w, h, pixels, check)
    out = bytearray(len(pixels))
    for y in range(h):
        if y % 64 == 0:
            check()
        row, dy = divmod(y, 16)
        levels = [(a*(16-dy)+b*dy+8)//16 for a, b in zip(nodes[row], nodes[row+1])]
        offset = y*w
        for i, (a, b) in enumerate(pairwise(levels)):
            start = offset + i*16
            stop = min(start+16, offset+w)
            if a == b:
                out[start:stop] = pixels[start:stop].translate(_DIFFERENCE[a])
                continue
            level = (a << 4) + 8
            for j in range(start, stop):
                out[j] = _DIFFERENCE[level >> 4][pixels[j]]
                level += b-a
    return bytes(out)


def _threshold(level):
    return bytes(level) + b"\x01"*(256-level)


def _neighbors(row):
    # One bit per pixel, at the low end of each byte. Shifting by eight
    # lets Python operate on an entire scanline without a per-pixel loop.
    return row | (row >> 8) | (row << 8)


def _masks(w, h, dark, check):
    # Reject isolated noise in the detection mask. A short stroke in
    # either axis or a corner anchors its immediate weak neighbours.
    possible = dark.translate(_threshold(layout.MIN_CONTRAST))
    rows = [0] + [int.from_bytes(possible[y*w:(y+1)*w], "little") for y in range(h)] + [0]
    cores = [0]
    for y in range(1, h+1):
        if y % 128 == 0:
            check()
        above, r, below = rows[y-1], rows[y], rows[y+1]
        left, right = r << 8, r >> 8
        support = (left & right) | (above & below) | ((left | right) & (above | below))
        cores.append(_neighbors(r & support))
    cores.append(0)
    ink = bytearray(w*h)
    for y in range(h):
        supported = rows[y+1] & (cores[y] | cores[y+1] | cores[y+2])
        ink[y*w:(y+1)*w] = supported.to_bytes(w, "little")
    total = ink.count(1)
    if total * 2 > w*h:
        raise ScanLimit("foreground")
    if total < 8:
        return bytes(w*h), bytes(w*h), 0
    # Estimate a strong ink level from foreground alone, keeping sparse
    # dark defects from defining the page contrast.
    hist = [0]*256
    for y in range(h):
        if y % 64 == 0:
            check()
        data = ink[y*w:(y+1)*w]
        if 1 in data:
            offset = y*w
            for x, active in enumerate(data):
                if active:
                    hist[dark[offset+x]] += 1
    wanted = max(1, total//8)
    for high in range(255, -1, -1):
        wanted -= hist[high]
        if wanted <= 0:
            break
    # Use stronger ink to find gaps and weak edges to tighten each box.
    strong = dark.translate(_threshold(max(layout.MIN_CONTRAST, round(high*0.48))))
    weak = dark.translate(_threshold(1 if dark.count(0)*4 >= 3*w*h else 3))
    extent = bytearray(w*h)
    body = bytearray(w*h)
    retained = [0] + [int.from_bytes(ink[y*w:(y+1)*w], "little") for y in range(h)] + [0]
    # A faint component can disappear entirely from the strong threshold.
    # Keep weaker ink when it is detached from every strong stroke.
    solid = [retained[y+1] & int.from_bytes(strong[y*w:(y+1)*w], "little") for y in range(h)]
    spread = [0, 0] + [_neighbors(_neighbors(r)) for r in solid] + [0, 0]
    for y in range(h):
        if y % 128 == 0:
            check()
        start, end = y*w, (y+1)*w
        anchors = _neighbors(retained[y] | retained[y+1] | retained[y+2])
        edges = anchors & int.from_bytes(weak[start:end], "little")
        nearby = spread[y] | spread[y+1] | spread[y+2] | spread[y+3] | spread[y+4]
        strokes = solid[y] | (retained[y+1] & ~nearby)
        extent[start:end] = edges.to_bytes(w, "little")
        body[start:end] = strokes.to_bytes(w, "little")
    return bytes(body), bytes(extent), high


def _projection(counts):
    return sum(a*(a+b) for a, b in pairwise(counts))


def _full_projection(w, h, body, rise, check):
    """Verify a proposed nonzero slope against all ink before adding padding."""
    shifts = ScanMap(w, 1, 0, rise).shifts
    counts = [0]*(h+abs(rise)+1)
    left = 0
    for shift, group in groupby(shifts):
        if shift % 32 == 0:
            check()
        right = left + sum(1 for _ in group)
        for y in range(h):
            counts[y+shift] += body.count(1, y*w+left, y*w+right)
        left = right
    return _projection(counts)


def _inclination(w, h, body, check):
    """Seek a sharp horizontal ink projection on a bounded sample."""
    limit = max_rise(w)
    amount = body.count(1)
    if limit == 0 or amount < 32:
        return 0
    stride = (amount+9999)//10000
    # One deterministic sample per stratum. A fixed stride can repeatedly
    # choose the same horizontal phase of a printed pattern.
    generator = Random(44)
    choices = iter(generator.randrange(i, min(i+stride, amount)) for i in range(0, amount, stride))
    choice = next(choices)
    points = []
    offset = 0
    for y in range(h):
        if y % 128 == 0:
            check()
        row = body[y*w:(y+1)*w]
        if 1 not in row:
            continue
        locations = [x for x, active in enumerate(row) if active]
        while choice < offset + len(locations):
            points.append((locations[choice-offset], y))
            choice = next(choices, amount)
        offset += len(locations)
    scores = {}

    def evaluate(rise):
        if rise in scores or abs(rise) > limit:
            return
        check()
        shift = ScanMap(w, 1, 0, rise).shifts
        counts = [0]*(h + abs(rise) + 1)
        for x, y in points:
            counts[y+shift[x]] += 1
        scores[rise] = _projection(counts)

    evaluate(0)
    step = max(1, limit//12)
    for n in range(0, limit+1, step):
        evaluate(n)
        evaluate(-n)
    evaluate(limit)
    evaluate(-limit)
    best = max(scores, key=scores.get)
    while step > 1:
        radius = step
        step = max(1, step//4)
        for n in range(-radius, radius+1, step):
            evaluate(best+n)
        best = max(scores, key=scores.get)
    if scores[best] <= 1.01*scores[0]:
        return 0
    if stride > 1:
        base = _full_projection(w, h, body, 0, check)
        if _full_projection(w, h, body, best, check) <= 1.01*base:
            return 0
    return best


def _bands(w, h, mask):
    # Exclude very small isolated blobs. A detached mark may join its
    # body across up to four empty rows. Never duplicate a gutter.
    mass = [mask[y*w:(y+1)*w].count(1) for y in range(h)]
    active = bytes(v > 0 for v in mass)
    bands = [(t, b) for t, b in layout.spans(active, 4) if sum(mass[t:b]) >= 8]
    if len(bands) > layout.MAX_LINES:
        raise ScanLimit("lines")
    result = []
    for i, (top, bottom) in enumerate(bands):
        lo = (bands[i-1][1]+top)//2 if i else 0
        hi = (bottom+bands[i+1][0])//2 if i+1 < len(bands) else h
        result.append((max(lo, top-10), min(hi, bottom+10)))
    return result


def _cuts(w, mask):
    """Use the clean spacing study's body and broad-run gap estimates."""
    h = len(mask)//w
    heights = []
    spans = [0]*w
    occupied = bytearray(w)
    for x in range(w):
        column = mask[x::w]
        if 1 in column:
            spans[x] = h - column.index(1) - column[::-1].index(1)
            heights.append(spans[x])
            occupied[x] = 1
    if not heights:
        return
    body = sorted(heights)[len(heights)*7//10]
    runs = list(layout.spans(occupied, 0))
    yield 0
    for (left, end), (start, right) in pairwise(runs):
        wide = max(end-left, right-start) >= 1.5*body
        # Taller neighbouring runs can be narrower characters such as
        # digits. Avoid splitting a number at an ordinary side bearing.
        local = min(max(spans[left:end]), max(spans[start:right]))
        threshold = 0.225*body if wide else 0.375*max(body, local)
        if right == runs[-1][1] and right-start <= body/4:
            threshold = 0.55*body
        if start-end > threshold:
            yield (end+start)//2
    yield w


def _regions(w, bands, body, extent, check):
    boxes = []
    for top, bottom in bands:
        check()
        mask = body[w*top:w*bottom]
        if 1 not in mask:
            mask = extent[w*top:w*bottom]
        for start, stop in pairwise(_cuts(w, mask)):
            if len(boxes) % 32 == 0:
                check()
            if len(boxes) >= layout.MAX_REGIONS:
                raise ScanLimit("regions")
            left, upper, right, lower = stop, bottom, start, top
            for y in range(top, bottom):
                row = extent[y*w+start:y*w+stop]
                x = row.find(1)
                if x != -1:
                    left, right = min(left, start+x), max(right, start+row.rfind(1)+1)
                    upper, lower = min(upper, y), y+1
            if left >= right:
                raise ValueError("Empty word partition")
            boxes.append([left, upper, right, lower])
    return boxes


def prepare(width, height, pixels, clockwise=0, *, check=lambda: None):
    """Call check() between bounded stages so a caller can abort by raising."""
    check()
    w, h, raw = upright(width, height, pixels, clockwise)
    if max(raw)-min(raw) < layout.MIN_CONTRAST:
        geom, copy, bands, boxes = ScanMap(w, h, clockwise, 0), raw, [], []
    else:
        dark = _darkness(w, h, raw, check)
        body, extent, high = _masks(w, h, dark, check)
        rise = _inclination(w, h, body, check)
        geom = ScanMap(w, h, clockwise, rise)
        check()
        if high:
            gain = min(4, max(1, 230/high))
            table = bytes(max(0, 255-round(i*gain)) for i in range(256))
            copy = geom.apply(dark.translate(table))
        else:
            copy = raw
        body, extent = geom.apply(body, 0), geom.apply(extent, 0)
        bands = _bands(w, geom.padded_height, extent)
        boxes = _regions(w, bands, body, extent, check)
    check()
    encoded = png.encode(w, geom.padded_height, copy, limit=png.MAX_COPY_BYTES)
    check()
    return Preparation(geom, copy, encoded, bands, boxes)
