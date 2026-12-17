"""A synthetic, uneven scan for explaining the local shift and its inverse."""
from functools import lru_cache
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageFont, features

from reader import engine, png, scan
from . import script
from .invoice import FONTS

W, H = 800, 914
SCORE = 0.92
# A missing left edge means the phrase is centred.
ROWS = (
    (132, 62, "Bold", [(None, "ছোটদের বইমেলা")]),
    (193, 37, "Regular", [(None, "Little Readers Book Fair")]),
    (318, 36, "Bold", [(None, "শনিবার ১৬ জানুয়ারি ২০২৭")]),
    (374, 30, "Regular", [(None, "School courtyard, 10 am to 4 pm")]),
    (497, 35, "Regular", [(113, "সকাল ১১টা"), (361, "গল্প শোনার আসর")]),
    (563, 35, "Regular", [(113, "দুপুর ১২টা"), (361, "ছবি আঁকার খেলা")]),
    (629, 35, "Regular", [(113, "বিকেল ৩টা"), (361, "বই বিনিময়")]),
    (759, 37, "Bold", [(None, "প্রবেশ সবার জন্য উন্মুক্ত")]),
    (819, 28, "Regular", [(None, "Bring a book to share")]),
)


@lru_cache(maxsize=16)
def face(script_name, size, weight):
    family = "NotoSansBengali" if script_name == "Bengali" else "NotoSans"
    return ImageFont.truetype(str(FONTS / f"{family}-{weight}.ttf"), size)


def sheet():
    """Rotate the ink and its word labels identically before degrading the tones."""
    if not features.check("raqm"):
        raise RuntimeError("The notice needs Pillow with RAQM for Bangla shaping")
    ink = Image.new("L", (W, H))
    labels = Image.new("L", ink.size)
    tokens = []
    for row, (y, size, weight, fields) in enumerate(ROWS):
        for x, phrase in fields:
            language = "Bengali" if any("\u0980" <= c <= "\u09ff" for c in phrase) else "Latin"
            font = face(language, size, weight)
            if x is None:
                x = (W-font.getlength(phrase))/2
            for token in phrase.split():
                layer = Image.new("L", ink.size)
                ImageDraw.Draw(layer).text((round(x), y), token, font=font, anchor="ls", fill=255)
                if ImageChops.darker(ink, layer).getbbox():
                    raise ValueError("Notice words overlap")
                tokens.append((row, token, language))
                mask = layer.point(lambda v: 255 if v else 0)
                ink.paste(layer, mask=mask)
                labels.paste(len(tokens), mask=mask)
                x += font.getlength(token+" ")
    ink, labels = (image.rotate(2.65, resample=Image.Resampling.NEAREST) for image in (ink, labels))
    points = [[] for _ in tokens]
    for n, owner in enumerate(labels.tobytes()):
        if owner:
            points[owner-1].append((n%W, n//W))
    if not all(points):
        raise ValueError("Notice word disappeared")
    # Uneven illumination and faded type are independent of the word labels.
    shade = Image.new("L", (3, 3))
    shade.putdata([233, 211, 151, 212, 184, 164, 194, 220, 230])
    paper = shade.resize((W, H), Image.Resampling.BILINEAR).tobytes()
    dark = ink.tobytes()
    levels = [55 + 61*x//W for x in range(W)]
    pixels = bytearray(paper)
    for n, v in enumerate(dark):
        if v:
            pixels[n] -= (levels[n%W]*v + 254)//255
    rng = Random(72)
    for i in rng.sample(range(W*H), 450):
        if not dark[i]:
            pixels[i] = rng.randrange(62, 137)
    return bytes(pixels), tokens, points


def bounds(points):
    xs, ys = zip(*points)
    return [min(xs), min(ys), max(xs)+1, max(ys)+1]


def replay():
    source, tokens, points = sheet()
    prep = scan.prepare(W, H, source)
    geom = prep.geometry
    if not geom.rise or len(prep.bands) != len(ROWS):
        raise ValueError("Unexpected preparation for the notice")
    reference = [[] for _ in ROWS]
    rows = [[] for _ in ROWS]
    for (row, token, language), ink in zip(tokens, points, strict=True):
        at = bounds((x, y+geom.shifts[x]) for x, y in ink)
        reference[row].append(dict(text=token, original=bounds(ink), copy=at))
        rows[row].append(dict(text=token, script=language, confidence=SCORE, bounds=at))
    lines = []
    for words in rows:
        xs, ys, rs, bs = zip(*(word["bounds"] for word in words))
        lines.append(dict(text=" ".join(word["text"] for word in words), words=words,
                          script=words[0]["script"], confidence=SCORE,
                          bounds=[min(xs), min(ys), max(rs), max(bs)]))
    copy = engine.scan_copy(prep)
    result = script.read("notice", copy, prep.pixels, prep.bands, lines, geometry=geom)
    local = [dict(copy=box, original=geom.original(box)) for box in prep.regions]
    return png.encode(W, H, source), copy, reference, result, local
