"""Draw one new sheet per pair. Keep the visual target out of the caller's metadata."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from .design import Case, VERSION, cases

WIDTH, HEIGHT = 640, 144
FONTS = Path("/usr/share/fonts/truetype/noto")
HASHES = {
    "NotoSans-Regular": "89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d",
    "NotoSansBengali-Regular": "9bb35b3547829ecc42041b6017e87fd4c5f1da1edcd00f59171777050f346018",
    "NotoSansBengali-Bold": "22c9ff99baca4d31c531ce450a1369beed889467e1ad964f4b8a6f810aa46955",
    "NotoSerifBengali-Regular": "32b4aeb731e3819d7a31216c885208a96e402ceeebb30fc39723b99220708fef",
    "NotoSerifBengali-Bold": "96cc17640329810e2ac1b53d61ec4f429ba9bf729d4f37623a296581d79a5133",
}


@lru_cache(maxsize=32)
def _font(name, size):
    from PIL import ImageFont, features
    data = (FONTS / (name + ".ttf")).read_bytes()
    if not features.check("raqm") or sha256(data).hexdigest() != HASHES[name]:
        raise ValueError("Expected the pinned typeface and a RAQM build of Pillow")
    return ImageFont.truetype(BytesIO(data), size, layout_engine=ImageFont.Layout.RAQM)


def _bounds(boxes):
    left, top, right, bottom = zip(*boxes)
    return [min(left), min(top), max(right), max(bottom)]


def _evidence(text, bounds):
    bangla = any("\u0980" <= ch <= "\u09ff" for ch in text)
    latin = any(ch.isascii() and ch.isalpha() for ch in text)
    script = ("Mixed" if latin else "Bengali") if bangla else "Latin"
    # Fixed demonstration scores are the same in both arms.
    box = dict(page=1, copy_version=VERSION, coordinates="pixels-top-left", bounds=list(bounds))
    return dict(text=text, script=script, confidence=0.8, box=box)


@dataclass(frozen=True)
class Sheet:
    case: Case
    pixels: bytes
    template: dict
    lines: tuple
    area: tuple

    @property
    def target(self):
        return 1, 1 + len(self.case.prefix)

    @property
    def owner(self):
        return (None, "charges.1.1") if self.case.layout == "cell" else ("charge", None)

    def page(self, changed):
        lines = []
        for i, data in enumerate(self.lines):
            words = [_evidence(self.case.altered if changed and (i, j) == self.target else text, box)
                     for j, (text, box) in enumerate(data)]
            text = " ".join(w["text"] for w in words)
            line = _evidence(text, _bounds([box for _, box in data]))
            lines.append(dict(line, words=words))
        return dict(status="success", page=1, copy_version=VERSION, lines=lines)


def render(case):
    from PIL import Image, ImageDraw
    image = Image.new("L", (WIDTH, HEIGHT), 255)
    draw = ImageDraw.Draw(image)

    def print_word(text, font, x, y, *, right=False, tone=24):
        left, top, r, bottom = font.getbbox(text, anchor="ls")
        if right:
            x -= r
        mask = Image.new("L", (r-left, bottom-top))
        ImageDraw.Draw(mask).text((-left, -top), text, anchor="ls", font=font, fill=255)
        a, b, c, d = mask.getbbox()
        image.paste(tone, (x+left, y+top), mask)
        # Positions come from the issued mask, independent of recognition,
        # compression and subsequent damage. Leave a two-pixel margin.
        return text, (x+left+a-2, y+top+b-2, x+left+c+2, y+top+d+2)

    label = _font("NotoSans-Regular", 20)
    unit = "Amount" if case.kind == "amount" else "Rate"
    fields, tables = [], []
    if case.layout == "cell":
        for x in (16, 168, 624):
            draw.rectangle((x, 8, x+1, 129), fill=18)
        for y in (8, 56, 128):
            draw.rectangle((16, y, 625, y+1), fill=18)
        header = (print_word("Item", label, 32, 39), print_word(unit, label, 188, 39))
        title = "Courier"
        area = (170, 58, 624, 128)
        tables.append(dict(id="charges", bounds=[8, 2, 634, 138], header_rows=1,
                           kinds=["text", case.kind]))
    else:
        header = (print_word("Account", label, 30, 39), print_word("credit", label, 126, 39))
        draw.line((18, 54, 622, 54), fill=120)
        title = unit + ":"
        area = (168, 58, 624, 128)
        rule = dict(id="charge", kind=case.kind, bounds=list(area))
        if case.layout == "label":
            rule.update(labels=[title], bounds=[16, 58, 624, 128])
        fields.append(rule)
    template = dict(version=VERSION, fields=fields, tables=tables)

    data = []
    x = 606
    face = "Noto" + case.face.replace("-", "Bengali-")
    for token in reversed((*case.prefix, case.printed, *case.suffix)):
        font = _font("NotoSans-Regular" if token in ("BDT", "Tk.") else face, case.size)
        tone = 166 if case.condition == "faint" and token == case.printed else 24
        item = print_word(token, font, x, 102, right=True, tone=tone)
        data.insert(0, item)
        x = item[1][0] - 12
    left, top, r, bottom = _bounds([box for _, box in data])
    if not (area[0]+10 <= left and area[1] <= top < bottom <= area[3] and r <= area[2]):
        raise ValueError("Printed evidence escaped the form")
    if case.layout == "label":
        area = left, top, r, bottom

    a, b, c, d = data[len(case.prefix)][1]
    if case.condition == "occluded":
        middle = (a+c)//2
        draw.rectangle((middle-4, b, middle+4, d), fill=255)
    elif case.condition == "stray":
        draw.rectangle((left-9, 88, left-5, 98), fill=4)
    row = (print_word(title, label, 30, 102), *data)
    if case.capture == "jpeg78":
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=78, optimize=False)
        with Image.open(buffer) as jpeg:
            pixels = jpeg.convert("L").tobytes()
    else:
        pixels = image.tobytes()
    return Sheet(case, pixels, template, (header, row), area)


def digest():
    return sha256((VERSION + "\n").encode())


def bind(digest, sheet):
    record = dict(case=asdict(sheet.case), raster=sha256(sheet.pixels).hexdigest(),
                  size=[WIDTH, HEIGHT], template=sheet.template, area=sheet.area, owner=sheet.owner,
                  target=sheet.target, arms=[sheet.page(False), sheet.page(True)])
    digest.update(json.dumps(record, ensure_ascii=False, allow_nan=False,
                             sort_keys=True, separators=(",", ":")).encode() + b"\n")


def manifest():
    fingerprint = digest()
    counts = {}
    for case in cases():
        bind(fingerprint, render(case))
        counts[case.group] = counts.get(case.group, 0) + 1
    return dict(version=VERSION, design_sha256=fingerprint.hexdigest(), pairs=counts)
