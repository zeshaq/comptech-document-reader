"""Build a local comparison from an invented register and scripted readings."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

from reader import digit_shapes, digits, engine, png

HERE = Path(__file__).parent
SIZE = 920, 848
# English label, Bangla label, printed ink, simulated OCR, simulated score.
EXAMPLES = (
    ("Entry pass", "প্রবেশপত্র", "00৪72", "00872", 0.9991),
    ("Book number", "বইয়ের নম্বর", "০০৭", "007", 0.993),
    ("Reading circle", "পাঠচক্র", "০3৭8", "০3৭8", 0.982),
    ("Workshop", "কর্মশালা", "015৬৫", "01S৬৫", 0.967),
    ("Stall code", "স্টলের কোড", "30O22", "30O22", 0.961),
    ("Ticket", "টিকিট", "০৫৩২", "০৫৩২", 0.845),
    ("Book order", "বইয়ের অর্ডার", "৭৭০৯", "৭০৯", 0.956),
)
# Every explanation in the fixed bilingual demonstration refers to one
# of these exact outcomes. Fail before publication if rendering drifts.
EXPECTED = (
    ("differs", "value_and_script", [2]),
    ("differs", "script", [0, 1, 2]),
    ("agrees", None, None),
    ("differs", "non_digit", [2]),
    ("inconclusive", "ambiguous", None),
    ("inconclusive", "low_contrast", None),
    ("inconclusive", "segmentation", None),
)


def validate(data):
    for index, (item, example, expected) in enumerate(zip(data["items"], EXAMPLES, EXPECTED, strict=True)):
        check = item["check"]
        actual = (check["status"], check.get("change", check.get("reason")), check.get("indices"))
        printed, raw = example[2:4]
        candidate = dict(text=printed, **digits.describe(printed)) if expected[0] == "differs" else None
        if (actual != expected or check.get("candidate") != candidate or item["word"]["text"] != raw
                or check["line_index"] != index or check["word_index"] != 0
                or check.get("observed") != digits.describe(raw)):
            raise ValueError("The example no longer matches its explanation.")


def example():
    """Only box coordinates and scripted OCR go into the comparison alongside pixels."""
    from PIL import Image, ImageDraw, ImageFont, features
    if not features.check("raqm"):
        raise RuntimeError("The sample needs Bengali shaping.")
    sheet = Image.new("L", SIZE, 255)
    draw = ImageDraw.Draw(sheet)

    def label(x, y, text, size, *, bn=False, bold=False, ink=36, anchor="ls"):
        name = ("NotoSansBengali" if bn else "NotoSans") + ("-Bold.ttf" if bold else "-Regular.ttf")
        font = ImageFont.truetype(str(digit_shapes.FONT_ROOT / name), size)
        draw.text((x, y), text, font=font, fill=ink, anchor=anchor)

    # Small open-book mark on the printed sheet.
    for direction in (-1, 1):
        draw.line([(84, 93), (84, 51), (84+direction*12, 44), (84+direction*29, 44),
                   (84+direction*29, 84), (84+direction*12, 84), (84, 93)], fill=30, width=4)
        draw.line([(84+direction*37, 53), (84+direction*37, 93), (84+direction*15, 94),
                   (84, 101)], fill=30, width=3)
    label(140, 71, "মেঘনা পাঠাগার", 37, bn=True, bold=True)
    label(140, 100, "MEGHNA READING ROOM", 17, bold=True, ink=90)
    label(868, 68, "বইমেলা", 30, bn=True, bold=True, anchor="rs")
    label(868, 100, "Book fair register", 22, anchor="rs")
    draw.line((48, 128, 872, 128), 42, 3)
    draw.rectangle((48, 131, 872, 183), fill=241)
    label(68, 165, "SECTION", 18, bold=True)
    label(360, 165, "বিভাগ", 22, bn=True, bold=True)
    label(690, 165, "CODE", 18, bold=True)
    label(763, 165, "নম্বর", 22, bn=True, bold=True)

    lines = []
    for index, (en, bn, printed, raw, score) in enumerate(EXAMPLES):
        base = 239 + 82*index
        label(68, base, en, 26)
        label(360, base, bn, 28, bn=True)
        label(745, base, printed, 38, bn=not printed.isascii(),
              ink=194 if en == "Ticket" else 28, anchor="ms")
        area = sheet.crop((610, base-42, 870, base+12))
        l, t, r, b = area.point([255]*245+[0]*11).getbbox()
        bounds = [610+l, base-42+t, 610+r, base-42+b]
        draw.line((48, base+26, 872, base+26), 203, 1)
        bengali = any(c in digits.BENGALI for c in raw)
        latin = any(c.isalpha() for c in raw)
        script = "Mixed" if bengali and latin else "Bengali" if bengali else "Latin"
        word = dict(text=raw, script=script, confidence=score, bounds=bounds)
        line = dict(word, words=[word])
        engine.evidence(line, *sheet.size, engine.COPY, line=True)
        lines.append(line)
    label(49, 806, "SAMPLE REGISTER", 16, bold=True, ink=104)
    label(870, 806, "নমুনা তালিকা", 20, bn=True, ink=104, anchor="rs")

    pixels = sheet.tobytes()
    report = digits.compare_page(*sheet.size, pixels, lines, lambda: None)
    items = []
    for example, line, check in zip(EXAMPLES, lines, report["items"], strict=True):
        word, = line["words"]
        left, top, right, bottom = word["box"]["bounds"]
        area = sheet.crop((left-9, top-9, right+9, bottom+9))
        items.append(dict(title=example[:2], word=word, check=check,
                          crop=png.encode(*area.size, area.tobytes()), size=area.size))
    data = dict(method=report["method"], page=png.encode(*sheet.size, pixels), size=sheet.size, items=items)
    validate(data)
    return data


def build(data):
    validate(data)
    script = (HERE/"viewer.js").read_text(encoding="utf-8")
    source = (HERE/"preview.html").read_text(encoding="utf-8")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    digest = b64encode(sha256(script.encode()).digest()).decode()
    return source.replace("{{HASH}}", digest).replace("{{SCRIPT}}", script).replace("{{DATA}}", encoded)
