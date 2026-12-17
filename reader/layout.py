"""Geometry-preserving contrast adjustment and coarse regions for upright printed pages."""
import re

from . import png

VERSION = "contrast-v1"
MAX_REGIONS = 1024
MAX_SIDE = 4096


def spans(mask, gap):
    """Merge ink runs across small gaps within a letter or word."""
    start = end = None
    for match in re.finditer(b"\x01+", mask):
        if end is not None and match.start() - end > gap:
            yield start, end
            start = None
        if start is None:
            start = match.start()
        end = match.end()
    if start is not None:
        yield start, end


def regions(width, height, pixels):
    # Ignore long ruling lines only in the detection mask. Keep the copy intact.
    mask = bytearray(pixels.translate(bytes([1]*128 + [0]*128)))
    # Remove vertical rules first, then measure horizontal coverage.
    for x in range(width):
        column = mask[x::width]
        for rule in re.finditer(b"\x01{%d,}" % max(32, height // 2), column):
            mask[x+rule.start()*width:x+rule.end()*width:width] = bytes(len(rule[0]))
    rows = bytearray(height)
    for y in range(height):
        row = mask[y*width:(y+1)*width]
        if row.count(1) >= max(32, width * 3 // 4):
            mask[y*width:(y+1)*width] = bytes(width)
        else:
            rows[y] = int(1 in row)

    boxes = []
    for top, bottom in spans(rows, 4):
        band = mask[top*width:bottom*width]
        columns = bytes(int(1 in band[x::width]) for x in range(width))
        for left, right in spans(columns, max(2, (bottom-top)//4)):
            ink = [y for y in range(top, bottom) if 1 in mask[y*width+left:y*width+right]]
            boxes.append([left, ink[0], right, ink[-1]+1])
            if len(boxes) > MAX_REGIONS:
                return None
    return boxes


def prepare(width, height, pixels, clockwise=0):
    if max(width, height) > MAX_SIDE:
        raise ValueError
    if type(clockwise) is not int or clockwise not in (0, 90, 180, 270):
        raise ValueError
    if clockwise == 180:
        pixels = pixels[::-1]
    elif clockwise in (90, 270):
        pixels = b"".join(pixels[x::width][::-1] for x in range(width))
        if clockwise == 270:
            pixels = pixels[::-1]
        width, height = height, width
    low, high = min(pixels), max(pixels)
    if high - low >= 16:
        scale = bytes(max(0, min(255, round((i-low)*255/(high-low)))) for i in range(256))
        pixels = pixels.translate(scale)
    version = f"{VERSION}-cw{clockwise}" if clockwise else VERSION
    return dict(copy_version=version, clockwise=clockwise, page=1, width=width, height=height,
                coordinates="pixels-top-left", image_base64=png.encode(width, height, pixels, limit=png.MAX_COPY_BYTES),
                regions=regions(width, height, pixels) if high - low >= 16 else [])


def overlap(a, b):
    """Intersection over union of two validated half-open rectangles."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    common = width * height
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return common / (area_a + area_b - common)


def compare(regions, bounds):
    """Attach only unique, reciprocal matches. Zero-based indices are page-local."""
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
