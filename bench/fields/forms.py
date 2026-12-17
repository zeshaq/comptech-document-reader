"""Build invented form fields independently of gap detection and recognition."""
import base64
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import itertools
import random
import time

from PIL import Image, ImageDraw, ImageFont, features
from reader import documents, png
from reader.digit_shapes import ASCII, BENGALI, FONT_ROOT, FONTS
from bench.digits.numerals import FAMILIES
from bench.digits.replay import require
from trials.formats.samples import save

SIZE = 480, 96
PAGE = 768, 1040
STYLES = tuple(itertools.product(("Sans", "Serif"), ("Regular", "Bold"), (22, 27, 32, 38)))
SCRIPTS = ("ascii", "bengali", "alternating", "complement")
CAPTURES = ("png", "jpeg")


@dataclass(frozen=True)
class Field:
    group: int
    family: str
    style: tuple
    script: str
    spacing: int
    values: tuple


def digest(data):
    return sha256(data).hexdigest()


def key(text):
    decimals = "".join(str(int(c)) for c in text if c.isdecimal())
    require(decimals)
    return digest(decimals.encode("ascii"))


def value(family, rng):
    def number(length):
        return "".join(rng.choices(ASCII, k=length))

    if family == "date":
        return (date(1980, 1, 1)+timedelta(days=rng.randrange(30_000))).strftime("%d/%m/%Y")
    if family == "time":
        return f"{rng.randrange(24):02}:{rng.randrange(60):02}:{rng.randrange(60):02}"
    if family == "amount":
        return number(2)+","+number(3)+"."+number(2)
    if family == "grouped":
        return number(2)+","+number(2)+","+number(3)
    if family == "reference":
        return rng.choice(("BK", "QF", "RT", "ML"))+"-"+number(7)
    if family == "repeated":
        return number(2)+number(1)*3+number(3)
    if family == "leading_zero":
        return "0"*rng.randint(1, 3)+number(7)
    if family == "double":
        return number(6)
    require(family == "plain")
    return number(rng.randint(6, 10))


def fresh(family, rng, seen):
    for _ in range(20_000):
        text = value(family, rng)
        fingerprint = key(text)
        if fingerprint not in seen and int(fingerprint[:2], 16) >= 192:
            seen.add(fingerprint)
            return text
    raise ValueError


def spell(text, script):
    require(script in SCRIPTS)
    result, index = [], 0
    for c in text:
        if c in ASCII:
            if (script == "bengali" or script == "alternating" and index % 2
                    or script == "complement" and not index % 2):
                c = BENGALI[int(c)]
            index += 1
        result.append(c)
    return "".join(result)


def sets(exclude):
    rng = random.Random(121743)
    seen = set(exclude)
    groups = itertools.product(FAMILIES, STYLES, range(2))
    for index, (family, style, _) in enumerate(groups):
        base = fresh(family, rng, seen)
        yield [Field(index, family, style, script, gap, (spell(base, script),))
               for script in SCRIPTS for gap in (0, 3)]
    # Bad template controls. The two tokens are independently generated values.
    for offset in range(0, 64, 4):
        rows = []
        for i in range(offset, offset+4):
            style = STYLES[i % len(STYLES)]
            first = fresh("double", rng, seen)
            second = fresh("double", rng, seen)
            texts = (first, spell(second, "bengali"))
            if i % 2:
                texts = texts[::-1]
            rows.append(Field(256+i, "double", style, "two", 0, texts))
            rows.append(Field(320+i, "blank", style, "none", 0, ()))
        yield rows


@lru_cache(maxsize=48)
def font(face, weight, size, numeric):
    require(features.check("raqm"))
    name = "Noto" + face + ("Bengali" if numeric else "") + "-" + weight
    raw = (FONT_ROOT/(name+".ttf")).read_bytes()
    require(digest(raw) == FONTS[name])
    return ImageFont.truetype(BytesIO(raw), size, layout_engine=ImageFont.Layout.RAQM)


def rectangle(row):
    require(type(row) is int and 0 <= row < 8)
    y = 80+120*row
    return [240, y, 240+SIZE[0], y+SIZE[1]]


def lift(box, region):
    l, t, r, b = box
    x, y, end, bottom = region
    require(0 <= l < r <= end-x and 0 <= t < b <= bottom-y)
    return [x+l, y+t, x+r, y+b]


def draw_field(field, region):
    face, weight, size = field.style
    canvas = Image.new("L", SIZE, 255)
    if not field.values:
        # Unique unfilled fields with a light band of shading. No text or rule inside.
        i = field.group-320
        require(0 <= i < 64)
        ImageDraw.Draw(canvas).rectangle((13+5*i, 4, 136+5*i, 90), fill=233+i%12)
        return canvas, []
    words = []
    # Keep the same placements across both image encodings and both observer paths.
    for n, text in enumerate(field.values):
        layer = Image.new("L", SIZE)
        draw = ImageDraw.Draw(layer)
        x = 20 if n == 0 else 254
        for c in text:
            face_font = font(face, weight, size, c.isdecimal())
            draw.text((round(x), 61), c, fill=255, font=face_font, anchor="ls")
            x += face_font.getlength(c)+field.spacing
        bounds = list(layer.getbbox())
        l, t, r, b = bounds
        require(l >= 8 and t >= 8 and r <= SIZE[0]-8 and b <= SIZE[1]-8)
        require(not words or words[-1]["box"][2]+16 < l)
        canvas.paste(0, mask=layer)
        words.append(dict(text=text, box=bounds, page_box=lift(bounds, region)))
    return canvas, words


def sheet(fields):
    require(len(fields) == 8)
    source = Image.new("L", PAGE, 255)
    pen = ImageDraw.Draw(source)
    pen.text((26, 18), "MEGHNA   /   FIELD REGISTER", font=font("Sans", "Bold", 19, False), fill=40)
    records = []
    for i, field in enumerate(fields):
        region = rectangle(i)
        x, y, end, bottom = region
        pen.rectangle((x-8, y-8, end+7, bottom+7), outline=80, width=2)
        pen.text((28, y+31), "Slot " + chr(65+i), font=font("Sans", "Regular", 20, False), fill=60)
        canvas, words = draw_field(field, region)
        source.paste(canvas, region)
        records.append(dict(group=field.group, family=field.family, style=list(field.style),
                            script=field.script, spacing=field.spacing, zone=region, words=words))
    return source, records


def capture(source, kind):
    if kind == "png":
        encoded = png.encode(*PAGE, source.tobytes())
        raw = base64.b64decode(encoded)
    else:
        require(kind == "jpeg")
        raw = save(source, "JPEG", quality=76)
        page = documents.render_page(raw, "image/jpeg", deadline=time.monotonic()+5)
        require(page.orientation == 1 and (page.width, page.height) == PAGE)
        encoded = page.image_base64
    width, height, pixels = png.decode(encoded)
    require((width, height) == PAGE)
    return pixels, digest(raw)


def crops(fields):
    source, records = sheet(fields)
    for kind in CAPTURES:
        pixels, source_hash = capture(source, kind)
        for record in records:
            x, y, right, bottom = record["zone"]
            tile = b"".join(pixels[i*PAGE[0]+x:i*PAGE[0]+right] for i in range(y, bottom))
            if kind == "png":
                require(source.crop(record["zone"]).tobytes() == tile)
            require((min(tile) < 160) == bool(record["words"]))
            data = base64.b64decode(png.encode(*SIZE, tile))
            item_id = digest(data)
            meta = dict(id=item_id, image_sha256=item_id, img=item_id+".png", width=SIZE[0], height=SIZE[1])
            yield meta, dict(meta, **record, capture=kind, page_sha256=source_hash), data
