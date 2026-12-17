"""Compare isolated printed glyphs against fixed font samples. No OCR text input."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from threading import Lock

ASCII = "0123456789"
BENGALI = "০১২৩৪৫৬৭৮৯"
FONT_ROOT = Path("/usr/share/fonts/truetype/noto")
FONTS = {
    "NotoSans-Regular": "89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d",
    "NotoSans-Bold": "e83493c945848ecd4a9ad0f6d19164541a0d3e23a9c952304a00a46e00272ac5",
    "NotoSerif-Regular": "9d7583b7dc9e812afd32a14280c5cac3160012efe50c8d08938f4fea266ff67f",
    "NotoSerif-Bold": "0af0ff2be8f84910fb21ec5fe1b6b7395e3073250502a334baf6ca2f860c88fe",
    "NotoSansBengali-Regular": "9bb35b3547829ecc42041b6017e87fd4c5f1da1edcd00f59171777050f346018",
    "NotoSansBengali-Bold": "22c9ff99baca4d31c531ce450a1369beed889467e1ad964f4b8a6f810aa46955",
    "NotoSerifBengali-Regular": "32b4aeb731e3819d7a31216c885208a96e402ceeebb30fc39723b99220708fef",
    "NotoSerifBengali-Bold": "96cc17640329810e2ac1b53d61ec4f429ba9bf729d4f37623a296581d79a5133",
}
SIZES = (*range(16, 43), 44, 46, 48, 52, 56)
_GRID = (16, 24)
# Unary quantisation lets one XOR count the absolute difference in eight
# levels of ink across the entire tile.
_LEVELS = bytes((1 << ((i+16)//32))-1 for i in range(256))
_AREA = _GRID[0] * _GRID[1] * 8
_BUILD = Lock()


def _signature(ink, box):
    from PIL import Image
    tile = ink.crop(box)
    sample = tile.resize(_GRID, Image.Resampling.BILINEAR)
    bits = int.from_bytes(sample.tobytes().translate(_LEVELS))
    return bits, tile.width / tile.height, tile.height


@lru_cache(maxsize=len(FONTS))
def _font_bytes(name):
    with (FONT_ROOT / (name + ".ttf")).open("rb") as source:
        data = source.read(1_048_576)
    if sha256(data).hexdigest() != FONTS[name]:
        raise OSError
    return data


@lru_cache(maxsize=len(FONTS) * len(SIZES))
def _samples(name, size):
    from PIL import Image, ImageFont
    font = ImageFont.truetype(BytesIO(_font_bytes(name)), size, layout_engine=ImageFont.Layout.BASIC)
    bengali = "Bengali" in name
    digits = ASCII + BENGALI if bengali else ASCII
    # Lookalike letters can veto a match. They can never be suggested.
    letters = "ঠডঢতবচ" if bengali else "oOQSZBDIlqg"
    samples, tiles = [], {}
    for c in digits + letters:
        ink = font.getmask(c, "L")
        reference = Image.frombytes("L", ink.size, bytes(ink))
        box = reference.point([0]*128 + [255]*128).getbbox()
        samples.append((c if c in digits else None, *_signature(reference, box)))
        if c in digits:
            tiles[c] = _window(reference, box)
    return tuple(samples), tiles


def _get_samples(name, size, check):
    # lru_cache permits duplicate work on simultaneous misses. Hold the
    # lock for one fixed sample set only. A waiting request can still stop.
    check()
    waited = not _BUILD.acquire(blocking=False)
    if waited:
        while not _BUILD.acquire(timeout=0.01):
            check()
    try:
        if waited:
            check()
        try:
            return _samples(name, size)
        except (ImportError, OSError, AttributeError, ValueError):
            return None
    finally:
        _BUILD.release()


def _references(check, height):
    refs, faces = [], []
    for name in FONTS:
        for size in SIZES:
            if min(50, height*5//4 - 2) <= size <= 2*height + 4:
                group = _get_samples(name, size, check)
                if group is None:
                    return [], []
                samples, tiles = group
                refs.extend(samples)
                faces.append(tiles)
    return refs, faces


def _components(mask, count):
    """Fallback for sloping strokes which share columns but do not touch."""
    w, h = mask.size
    stride = w + 2
    data = bytearray((h+2) * stride)
    raw = mask.tobytes()
    for y in range(h):
        start = (y+1)*stride + 1
        data[start:start+w] = raw[y*w:y*w+w]
    steps = (-stride-1, -stride, -stride+1, -1, 1, stride-1, stride, stride+1)
    boxes = []
    cursor = 0
    while (cursor := data.find(b"\xff", cursor)) >= 0:
        if len(boxes) == count:
            return []
        top, left = divmod(cursor, stride)
        bottom, right = top, left
        todo = [cursor]
        data[cursor] = 0
        while todo:
            pos = todo.pop()
            y, x = divmod(pos, stride)
            left, right = min(left, x), max(right, x)
            bottom = max(bottom, y)
            for step in steps:
                other = pos + step
                if data[other]:
                    data[other] = 0
                    todo.append(other)
        boxes.append((left-1, top-1, right, bottom))
    return sorted(boxes)


def _separate(ink, count, check):
    for level in (128, 164, 96):
        check()
        mask = ink.point([0]*level + [255]*(256-level))
        spans = list(re.finditer(b"\x01+", bytes(mask.getprojection()[0])))
        if len(spans) == count:
            boxes = []
            for span in spans:
                x0, x1 = span.span()
                _, y0, _, y1 = mask.crop((x0, 0, x1, ink.height)).getbbox()
                boxes.append((x0, y0, x1, y1))
        elif len(spans) < count:
            boxes = _components(mask, count)
        else:
            continue
        if len(boxes) == count:
            return boxes
    return []


def _plausible(boxes):
    heights = [b-t for l, t, r, b in boxes]
    centres = [b+t for l, t, r, b in boxes]
    height = max(heights)
    return (min(heights) >= 10 and height <= 1.8 * min(heights)
            and max(centres) - min(centres) <= 0.85 * height
            and all(4 <= r-l <= 1.2*(b-t) for l, t, r, b in boxes)
            and all(-0.15*height <= j[0]-i[2] <= 0.85*height for i, j in zip(boxes, boxes[1:])))


def _nearest(signature, refs):
    bits, ratio, height = signature
    best = {c: 1 for c in ASCII + BENGALI}
    tolerance = max(2, height//6)
    for c, sample, aspect, rows in refs:
        if abs(height - rows) > tolerance or abs(ratio - aspect) > 0.42:
            continue
        distance = (bits ^ sample).bit_count() / _AREA + 0.32 * abs(ratio - aspect)
        if distance < best.get(c, 1):
            best[c] = distance
    first, second = sorted(best, key=best.get)[:2]
    return first, best[first], best[second] - best[first]


def _window(ink, box):
    # One-pixel rim for the antialiased edges. Crop pads outside the image with zero.
    left, top, right, bottom = box
    return ink.crop((left-1, top-1, right+1, bottom+1))


def _centre(tile):
    data = tile.tobytes()
    total = sum(data)
    w = tile.width
    x = sum(i * sum(data[i::w]) for i in range(w))
    y = sum(i * sum(data[i*w:i*w+w]) for i in range(tile.height))
    return x/total, y/total, total


def _residual(tile, centre, reference):
    """Compare native pixels after translating a reference to the same ink centre."""
    from PIL import Image, ImageChops
    if abs(tile.width-reference.width) > 1 or abs(tile.height-reference.height) > 1:
        return 1
    x, y, weight = centre
    u, v, reference_weight = _centre(reference)
    if abs(weight-reference_weight) > 0.22 * reference_weight:
        return 1
    shifted = reference.transform(tile.size, Image.Transform.AFFINE, (1, 0, u-x, 0, 1, v-y),
                                  Image.Resampling.BILINEAR)
    delta = ImageChops.difference(tile, shifted).crop((1, 1, tile.width-1, tile.height-1))
    return sum(delta.tobytes()) / (delta.width * delta.height * 255)


def _consistent(ink, boxes, result, faces, check):
    """Resampling can soften the edges. Require one font and size to fit every digit."""
    tiles = [_window(ink, box) for box in boxes]
    observed = [(c, tile, _centre(tile)) for c, tile in zip(result, tiles)]
    for face in faces:
        check()
        total = 0
        for c, tile, centre in observed:
            if c not in face:
                break
            error = _residual(tile, centre, face[c])
            total += error
            if error > 0.075 or total > 0.04 * len(boxes):
                break
        else:
            return True
    return False


def compare(width, height, pixels, count, check):
    """Receive only a bounded greyscale word crop and the expected character count."""
    check()
    low, high = min(pixels), max(pixels)
    if high - low < 80 or high < 160 or low > 150:
        return None, "low_contrast"
    try:
        from PIL import Image
    except (ImportError, OSError):
        return None, "unavailable"
    ink = Image.frombytes("L", (width, height), pixels)
    ink = ink.point([round((high-i)*255/(high-low)) for i in range(256)])
    boxes = _separate(ink, count, check)
    if not boxes:
        return None, "segmentation"
    if not _plausible(boxes):
        return None, "geometry"
    refs, faces = _references(check, max(b-t for l, t, r, b in boxes))
    if not refs:
        return None, "unavailable"
    result, total, close = [], 0, True
    for box in boxes:
        check()
        c, distance, gap = _nearest(_signature(ink, box), refs)
        if c is None or distance > 0.15 or gap < 0.018:
            return None, "ambiguous"
        if distance > 0.105 or gap < max(0.025, 0.75 * distance):
            close = False
        result.append(c)
        total += distance
    if not close or total > 0.045 * count:
        if count == 1 or not _consistent(ink, boxes, result, faces, check):
            return None, "ambiguous"
    return "".join(result), None
