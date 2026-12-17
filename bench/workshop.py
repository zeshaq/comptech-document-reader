"""Invented colour page for the conversion lab. No Reader dependencies."""
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

FONTS = Path("/usr/share/fonts/truetype/noto")
SIZE = (760, 880)
INK = "#123648"
TEAL = "#00675c"
# Expected padded line extents for the light illustration at this size.
BANDS = [(28, 76), (405, 488), (494, 552), (640, 700), (737, 788)]


def backdrop(*, dark_shadow=False):
    """Light ink illustration, separate from the labelled printed words."""
    # Transparent paper has a dark stored colour. Ignoring alpha visibly
    # changes the page. The viewer and reader each composite it on white.
    page = Image.new("RGBA", SIZE, (23, 51, 68, 0))
    pen = ImageDraw.Draw(page)
    pen.rectangle((0, 0, 759, 376), "#dcf6fa")
    pen.ellipse((506, 96, 634, 224), "#ffcf77")
    for x, y in ((96, 140), (304, 102), (587, 171)):
        pen.rounded_rectangle((x, y, x+90, y+18), 9, "white")
        pen.ellipse((x+21, y-18, x+52, y+13), "white")
        pen.ellipse((x+40, y-9, x+68, y+17), "white")
    pen.polygon(((0, 260), (120, 231), (360, 275), (560, 260), (760, 210), (760, 377), (0, 377)),
                fill="#a6e3dc")
    pen.polygon(((0, 300), (200, 281), (500, 303), (760, 258), (760, 377), (0, 377)), fill="#69c6d5")
    pen.ellipse((180, 307, 539, 332), "#50b0c3" if dark_shadow else "#60b5c7")
    # Separate folds are intentionally visible in both colour and greyscale.
    pen.polygon(((235, 272), (367, 111), (475, 268)), fill="#ffffff")
    pen.polygon(((367, 111), (355, 287), (475, 268)), fill="#ffe5b7")
    pen.polygon(((129, 203), (355, 277), (575, 203), (463, 313), (237, 313)), fill="#ff9d77")
    pen.polygon(((129, 203), (355, 277), (237, 313)), fill="#ffc592")
    pen.polygon(((237, 313), (575, 203), (463, 313)), fill="#fff6e6")
    for x, y, length in ((23, 330, 112), (120, 355, 190), (436, 343, 117), (618, 287, 90),
                         (603, 360, 110), (52, 275, 53)):
        pen.rounded_rectangle((x, y, x+length, y+5), 3, fill="#d3f5f1")
    pen.line((66, 574, 694, 574), "#d6e6e9", 2)
    pen.rounded_rectangle((60, 614, 700, 814), 24, "#e5f6f1")
    pen.line((95, 714, 665, 714), "#b5ded6", 2)
    return page


def draw(*, dark_shadow=False):
    """Return an RGBA page and independent per-word ink labels in reading order."""
    if not features.check("raqm"):
        raise RuntimeError("The workshop notice needs RAQM for Bangla shaping")
    page = backdrop(dark_shadow=dark_shadow)
    lines = []

    def line(baseline, fields):
        words = []
        for x, phrase, size, weight, colour in fields:
            family = "NotoSansBengali" if ord(phrase[0]) >= 0x0980 else "NotoSans"
            face = ImageFont.truetype(str(FONTS / f"{family}-{weight}.ttf"), size)
            script = "Bengali" if family == "NotoSansBengali" else "Latin"
            if x < 0:
                x = -x - face.getlength(phrase)
            for text in phrase.split():
                mask = Image.new("L", SIZE)
                ImageDraw.Draw(mask).text((round(x), baseline), text, font=face, fill=255, anchor="ls")
                bounds = list(mask.getbbox())
                if words and words[-1]["bounds"][2] >= bounds[0]:
                    raise ValueError("Overlapping workshop words")
                layer = Image.new("RGBA", SIZE, colour)
                layer.putalpha(mask)
                page.alpha_composite(layer)
                words.append(dict(text=text, script=script, bounds=bounds, confidence=0.93))
                x += face.getlength(text + " ")
        left, top, right, bottom = zip(*(word["bounds"] for word in words))
        scripts = {word["script"] for word in words}
        lines.append(dict(text=" ".join(word["text"] for word in words),
                          script="Mixed" if len(scripts) > 1 else scripts.pop(), confidence=0.93,
                          bounds=[min(left), min(top), max(right), max(bottom)], words=words))

    line(66, [(54, "নদীর পাঠশালা", 30, "Bold", TEAL), (-706, "Riverside School", 25, "Bold", TEAL)])
    line(474, [(65, "কাগজের নৌকা বানাই", 64, "Bold", INK)])
    line(533, [(66, "Paper Boat Workshop", 39, "Regular", TEAL)])
    line(681, [(96, "শনিবার ১২ জুন ২০২৭", 33, "Bold", INK), (-664, "10 AM", 32, "Bold", INK)])
    line(778, [(96, "নীল কক্ষ", 33, "Bold", TEAL), (-664, "Blue Room", 32, "Bold", TEAL)])
    return page, lines


def encode(image):
    stream = BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def display(page):
    """The browser gets only opaque colour pixels. Conversion uses the original."""
    return Image.alpha_composite(Image.new("RGBA", page.size, "white"), page).convert("RGB")
