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


def prepare(width, height, pixels):
    if max(width, height) > MAX_SIDE:
        raise ValueError
    low, high = min(pixels), max(pixels)
    if high - low >= 16:
        scale = bytes(max(0, min(255, round((i-low)*255/(high-low)))) for i in range(256))
        pixels = pixels.translate(scale)
    return dict(copy_version=VERSION, page=1, width=width, height=height,
                coordinates="pixels-top-left", image_base64=png.encode(width, height, pixels),
                regions=regions(width, height, pixels) if high - low >= 16 else [])
