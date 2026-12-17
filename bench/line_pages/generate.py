"""Render synthetic printed lines and measure each layer before composition."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, features

from reader import png

HERE = Path(__file__).resolve().parent
FONTS = Path("/usr/share/fonts/truetype/noto")
# Width, clockwise correction, family, paper, ink, bottom margin.
# Each line specifies the gap above its ink, left margin, pixel size and text.
PAGES = {
    "en-walk": (590, 0, "Sans", 255, 0, 7, [
        (6, 37, 39, "Night garden walk"),
        (24, 22, 29, "Meet by the silver gate at 7:15 pm."),
        (8, 22, 29, "Bring a torch and a jacket."),
        (19, 63, 24, "Rain? We will meet inside."),
    ]),
    "en-kite": (550, 180, "Serif", 255, 0, 30, [
        (32, 77, 34, "Paper kite workshop"),
        (17, 21, 28, "Fold the blue strip in half."),
        (12, 21, 28, "Tie two knots near the tail."),
        (9, 21, 28, "Leave 15 cm of string."),
        (34, 98, 25, "Check the wind first!"),
    ]),
    "bn-festival": (570, 90, "Sans", 255, 0, 11, [
        (14, 116, 49, "নৌকা উৎসব"),
        (30, 42, 41, "শুক্রবার সকাল ৯টায়"),
        (6, 42, 41, "দক্ষিণ ঘাটে দেখা হবে।"),
        (24, 29, 36, "সঙ্গে পানির বোতল আনুন।"),
    ]),
    "bn-faded": (680, 0, "Serif", 237, 176, 27, [
        (21, 29, 52, "চিত্রাঙ্কন প্রতিযোগিতা"),
        (14, 32, 38, "স্থানীয় শিল্পকেন্দ্র"),
        (35, 64, 40, "প্রথম পর্ব শুরু সকাল ১০টায়।"),
        (11, 64, 40, "কাগজ ও রং আমরা দেব।"),
        (18, 64, 40, "বৃষ্টির দৃশ্য আঁকো।"),
    ]),
    "mixed-birds": (530, 270, "Serif", 255, 0, 17, [
        (12, 12, 39, "Bird count পাখি গণনা"),
        (23, 47, 33, "চড়ুই Sparrow ২১"),
        (8, 47, 33, "বক Heron ১২"),
        (8, 47, 33, "মাছরাঙা Kingfisher ৩"),
        (32, 92, 36, "মোট Total ৩৬"),
    ]),
    "mixed-club": (620, 0, "Sans", 255, 0, 0, [
        (0, 28, 46, "পাঠচক্র Book club"),
        (31, 75, 34, "শুরু Start 4 pm"),
        (15, 75, 34, "নীল ঘর Blue room"),
        (29, 18, 31, "Bring a poem."),
        (10, 18, 37, "প্রিয় কবিতা নিয়ে এসো।"),
    ]),
}


def ink(layer, paper):
    return ImageChops.difference(layer, Image.new("L", layer.size, paper)).getbbox()


def placements(text, width, family, size, weight):
    x = size
    for word in text.split():
        bengali = any("\u0980" <= c <= "\u09ff" for c in word)
        name = f"Noto{family}{'Bengali' if bengali else ''}-{weight}.ttf"
        font = ImageFont.truetype(str(FONTS / name), size)
        yield word, (x, 2 * size), font, "Bengali" if bengali else "Latin"
        x += font.getlength(word + " ")
    if x > width + 2 * size:
        raise ValueError(text)


def render(text, width, family, size, weight, paper, colour):
    layer = Image.new("L", (width + 2 * size, 4 * size), paper)
    draw = ImageDraw.Draw(layer)
    scripts = set()
    for word, point, font, script in placements(text, width, family, size, weight):
        scripts.add(script)
        draw.text(point, word, font=font, anchor="ls", fill=colour)
    bounds = ink(layer, paper)
    if not bounds or bounds[1] == 0 or bounds[3] == layer.height:
        raise ValueError(text)
    return layer.crop(bounds), scripts.pop() if len(scripts) == 1 else "Mixed"


def page(width, clockwise, family, paper, colour, bottom, rows):
    strips = []
    y = 0
    for gap, left, size, text in rows:
        weight = "Regular" if strips else "Bold"
        strip, script = render(text, width, family, size, weight, paper, colour)
        if (strips and gap < 6) or left + strip.width > width:
            raise ValueError(text)
        y += gap
        strips.append((strip, left, y, text, script))
        y += strip.height

    upright = Image.new("L", (width, y + bottom), paper)
    lines = []
    for strip, left, top, text, script in strips:
        layer = Image.new("L", upright.size, paper)
        layer.paste(strip, (left, top))
        source_layer = layer.rotate(clockwise, expand=True)
        lines.append(dict(text=text, script=script, bounds=ink(layer, paper),
                          original_bounds=ink(source_layer, paper)))
        upright.paste(strip, (left, top))
    source = upright.rotate(clockwise, expand=True)
    data = b64decode(png.encode(*source.size, source.tobytes()))
    return data, dict(image_sha256=sha256(data).hexdigest(), width=source.width,
                      height=source.height, clockwise=clockwise, background=paper, lines=lines)


def main():
    if not features.check("raqm"):
        raise RuntimeError("Bangla shaping requires RAQM")
    pages = {}
    for stem, spec in PAGES.items():
        data, pages[stem] = page(*spec)
        (HERE / f"{stem}.png").write_bytes(data)
    manifest = dict(dataset="synthetic-line-pages-1", pages=pages)
    (HERE / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
