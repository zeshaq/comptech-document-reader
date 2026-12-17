"""Geometry-preserving contrast adjustment and coarse regions for upright printed pages."""
import re

from . import png

VERSION = "contrast-v1"
MAX_REGIONS = 1024
MAX_SIDE = 4096
MAX_LINES = 32
MIN_CONTRAST = 16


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
    page, _ = prepare_with_pixels(width, height, pixels, clockwise)
    return page


def prepare_with_pixels(width, height, pixels, clockwise=0):
    """Return the prepared copy and its raster, even when it exceeds the upload limit."""
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE
            and width * height == len(pixels) <= png.MAX_PIXELS):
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
    if high - low >= MIN_CONTRAST:
        scale = bytes(max(0, min(255, round((i-low)*255/(high-low)))) for i in range(256))
        pixels = pixels.translate(scale)
    version = f"{VERSION}-cw{clockwise}" if clockwise else VERSION
    page = dict(copy_version=version, clockwise=clockwise, page=1, width=width, height=height,
                coordinates="pixels-top-left", image_base64=png.encode(width, height, pixels, limit=png.MAX_COPY_BYTES),
                regions=regions(width, height, pixels) if high - low >= MIN_CONTRAST else [])
    return page, pixels


def line_bands(width, height, pixels):
    """Full-width [top, bottom) ranges in prepared pixels. None means overflow."""
    if max(pixels) - min(pixels) < MIN_CONTRAST:
        return []
    # Keep all strokes, including long Bangla headlines. This path assumes one
    # text column with clear horizontal gaps, without a table or border.
    rows = bytes(min(pixels[y*width:(y+1)*width]) < 128 for y in range(height))
    bands = list(spans(rows, 4))
    if len(bands) > MAX_LINES:
        return None
    crops = []
    for index, (top, bottom) in enumerate(bands):
        # Split narrow gutters at the midpoint so padding cannot duplicate ink.
        start = (bands[index-1][1] + top) // 2 if index else 0
        stop = (bottom + bands[index+1][0]) // 2 if index+1 < len(bands) else height
        crops.append((max(top-10, start), min(bottom+10, stop)))
    return crops


def line_png(width, pixels, top, bottom):
    """Encode a band of the prepared raster without re-reading the upload."""
    return png.encode(width, bottom-top, pixels[top*width:bottom*width], limit=png.MAX_COPY_BYTES)


def original_bounds(bounds, width, height, clockwise):
    """Undo the reading copy's turn. Width and height are those of the copy."""
    left, top, right, bottom = bounds
    if clockwise == 90:
        return [top, width-right, bottom, width-left]
    if clockwise == 180:
        return [width-right, height-bottom, width-left, height-top]
    if clockwise == 270:
        return [height-bottom, left, height-top, right]
    if clockwise == 0:
        return list(bounds)
    raise ValueError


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
    """Measure geometric overlap. Leave assignment and review policy to the caller."""
    if regions is None or len(bounds) * len(regions) > 250_000:
        return {"status": "unavailable"}
    words = []
    for index, box in enumerate(bounds):
        best = second = 0.0
        region = None
        for j, candidate in enumerate(regions):
            score = overlap(box, candidate)
            if score > best:
                second, best, region = best, score, j
            elif score > second:
                second = score
        words.append(dict(word=index, region=region if best > second else None,
                          overlap=best, runner_up=second))
    return dict(status="compared", words=words)
