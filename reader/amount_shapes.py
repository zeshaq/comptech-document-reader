"""Read the ink in one printed number without its transcript or character count."""
from functools import lru_cache
from io import BytesIO
from threading import Lock
from typing import NamedTuple

from . import digit_shapes as shapes

ALPHABET = shapes.ASCII + shapes.BENGALI + ".,+-−"
MAX_GLYPHS = 24
_SIZES = range(16, 57)
_SAMPLES = Lock()
_BINARY = bytes([0]*128 + [255]*128)


class Glyph(NamedTuple):
    char: str
    bits: int
    width: int
    height: int
    left: int
    top: int
    step: float


@lru_cache(maxsize=len(shapes.FONTS) * len(_SIZES))
def _samples(name, size):
    """Only fixed, pinned font samples are cached. Keep the original bearings."""
    from PIL import Image, ImageFont
    font = ImageFont.truetype(BytesIO(shapes._font_bytes(name)), size, layout_engine=ImageFont.Layout.BASIC)
    # Distinct dashes and lookalike letters can veto a numeric interpretation.
    # Use only glyphs present in each pinned face. U+2010 is pixel-identical
    # to ASCII hyphen-minus in these fonts and cannot be distinguished.
    chars = shapes.ASCII + ".,+-–—"
    if "Bengali" in name:
        chars += shapes.BENGALI + "−ঠডঢতবচ"
    else:
        chars += "‒oOQSZBDIlqg"
    samples = []
    for char in chars:
        mask, (x, y) = font.getmask2(char, mode="L", anchor="ls")
        pixels = bytes(mask)
        box = Image.frombytes("L", mask.size, pixels.translate(_BINARY)).getbbox()
        if box is not None:
            l, t, r, b = box
            ink = Image.frombytes("L", mask.size, pixels)
            bits, _, _ = shapes._signature(ink, box)
            samples.append(Glyph(char, bits, r-l, b-t, x+l, y+t, font.getlength(char)))
    return tuple(samples)


def _face(name, size, check):
    # Limit a cache miss to one face and size. Propagate the caller's
    # cancellation exception, even when it is a ValueError or OSError.
    check()
    while not _SAMPLES.acquire(timeout=.01):
        check()
    try:
        try:
            return _samples(name, size)
        except (ImportError, OSError, AttributeError, ValueError):
            return None
    finally:
        _SAMPLES.release()


def _fit(parts, face, size):
    """Require every isolated component to have the same font, size and baseline."""
    peak = total = 0.
    positions, result = [], []
    gap = 0
    pen = None
    uncertain = False
    for x, y, w, h, bits in parts:
        best, second, chosen = 1., 1., None
        for sample in face:
            dw, dh = abs(w-sample.width), abs(h-sample.height)
            if dw > 2 or dh > 2:
                continue
            cost = (bits ^ sample.bits).bit_count() / shapes._AREA + (dw+dh)/size
            if cost < best:
                second, best, chosen = best, cost, sample
            elif cost < second:
                second = cost
        if best > .16:
            return None
        uncertain |= second - best < .025
        peak, total = max(peak, best), total + best
        result.append(chosen.char)
        positions.append(y-chosen.top)
        origin = x - chosen.left
        if pen is not None:
            gap = max(gap, abs(origin-pen))
        pen = origin + chosen.step

    spread = max(positions) - min(positions)
    if spread > 2 or gap > max(2, size*.1):
        return None
    score = total/len(parts) + .3*peak + .02*spread + .01*gap
    return score, "".join(result), uncertain or peak > .13


def _parts(ink, check):
    """A punctuation mark is a component in its own right, never discarded noise."""
    try:
        from PIL import ImageChops, ImageFilter, ImageOps
    except (ImportError, OSError):
        return None
    boxes = None
    # Look well below the main stroke threshold too. A faint sign or
    # comma tail can have no pixels at all at the stronger thresholds.
    for threshold in (128, 104, 152, 48):
        check()
        mask = ink.point([0]*threshold + [255]*(256-threshold))
        found = shapes._components(mask, MAX_GLYPHS)
        if not found:
            return []
        if boxes is None:
            boxes = found
        elif (len(boxes) != len(found)
              or any(abs(x-y) > 1 for a, b in zip(boxes, found) for x, y in zip(a, b))):
            return []
    # A pale detached mark may never reach 48. Ignore the usual one-pixel
    # halo of strong strokes. Outside it, three weak pixels in a 3x3
    # neighbourhood suffice for review, including at the edge of the crop.
    check()
    if ink.size[0] < 3 or ink.size[1] < 3:
        return []
    near = ink.filter(ImageFilter.MaxFilter(3)).point([0]*104 + [255]*152)
    pale = ImageChops.subtract(ink, near).point([0]*16 + [1]*240)
    if pale.getbbox():
        counts = ImageOps.expand(pale, 1).filter(ImageFilter.Kernel((3, 3), [1]*9, scale=1))
        if counts.getextrema()[1] >= 3:
            return []
    return [(l, t, r-l, b-t, shapes._signature(ink, (l, t, r, b))[0]) for l, t, r, b in boxes]


def read(width, height, pixels, check):
    """Inspect an already bounded greyscale word. No proposed spelling enters the search."""
    check()
    if (type(width) is not int or type(height) is not int or type(pixels) is not bytes
            or not 0 < width <= 1024 or not 0 < height <= 128
            or not width * height == len(pixels) <= 32_768):
        raise ValueError("Expected one bounded number crop")
    low, high = min(pixels), max(pixels)
    if high-low < 100 or high < 180 or low > 130:
        return None, "low_contrast"
    try:
        from PIL import Image
    except (ImportError, OSError):
        return None, "unavailable"
    ink = Image.frombytes("L", (width, height), pixels)
    ink = ink.point([round((high-i)*255/(high-low)) for i in range(256)])
    parts = _parts(ink, check)
    if parts is None:
        return None, "unavailable"
    if not parts:
        return None, "segmentation"
    tallest = max(p[3] for p in parts)
    if not 10 <= tallest <= 46 or any(min(w, h) < 2 for _, _, w, h, _ in parts):
        return None, "geometry"
    # Keep the best placement for each *spelling*. Another size or face
    # supporting the same spelling does not count as a competing reading.
    choices = {}
    for name in shapes.FONTS:
        for size in _SIZES:
            if not tallest*1.15 - 3 <= size <= tallest*2.5 + 3:
                continue
            face = _face(name, size, check)
            if not face:
                return None, "unavailable"
            result = _fit(parts, face, size)
            if result is not None:
                score, raw, uncertain = result
                choices[raw] = min(choices.get(raw, (1., True)), (score, uncertain))
    check()
    if not choices:
        return None, "ambiguous"
    (cost, unsure), token = min((value, raw) for raw, value in choices.items())
    if (unsure or cost > .105 or any(c not in ALPHABET for c in token)
            or any(raw != token and value[0] < cost + .028 for raw, value in choices.items())):
        return None, "ambiguous"
    return token, None
