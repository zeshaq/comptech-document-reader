"""Independent synthetic pages for the frozen printed-word comparison."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

from PIL import Image, ImageDraw, ImageFont, features


MANIFEST = Path(__file__).with_name("heldout.json")
FONTS = Path("/usr/share/fonts/truetype/noto")
# Family, ink grey, space width as a percentage of the font's space, pixel sizes.
STYLES = (
    ("Sans", 0, 100, (44, 32, 32, 32, 27)),
    ("Serif", 30, 80, (36, 26, 25, 25, 18)),
    ("Sans", 194, 120, (52, 39, 37, 39, 32)),
    ("Serif", 67, 100, (28, 22, 18, 24, 20)),
)
TEXTS = {
    "bn": (
        ("চাঁদের আলোয় ছাদবাগান", "মাটির টবে জুঁই ফুল ফুটেছে।", "বৃহস্পতিবার গাছে জল দাও।",
         "দুটি পাত্রে ১৫টি চারা আছে।", "ফুলের রং কী?"),
        ("নক্ষত্রশালার খবর", "ছয়টি দূরবীন প্রস্তুত আছে।", "হালকা মেঘ কেটে গেলে শুরু হবে।",
         "পৃথিবী থেকে শুক্র কেমন দেখায়?", "সন্ধ্যা ৬টা ৪৫ মিনিটে আসুন।"),
        ("শিশুদের বাঁশি শেখার আসর", "ধীরে ধীরে শ্বাস নিতে শেখো।", "তৃতীয় ধাপে সুর মিলিয়ে বাজাও।",
         "প্রতি শিশু ৮ মিনিট করে সময় পাবে।", "অনুশীলন শেষে হাত ধুয়ে নাও।"),
        ("রান্নাঘরের ছোট্ট পরীক্ষা", "চিঁড়া, দুধ আর পাকা আম লাগবে।", "সব কিছু ১টি বাটিতে মিশিয়ে নাও।",
         "মিষ্টি কম হলে খেজুরগুড় দাও।", "স্বাদ কেমন হলো?"),
    ),
    "en": (
        ("A pocketful of fossils", "Tiny shells sit in limestone.", "Check ridge 14, just beyond the bend.",
         "Who found the striped one?", "Sketch each fossil in pencil."),
        ("Glass studio notes", "Kiln 9 is cooling slowly.", "Do not touch the glass!",
         "Wait for the green light.", "Is the handle still warm?"),
        ("Puppets on stage", "Zip the velvet curtain.", "Place 17 chairs near the exit.",
         "Mind the fox's long tail.", "Today's final act begins at noon."),
        ("River survey team", "Mark the pool beside the mill.", "It's 2.7 m deep here.",
         "Don't slip on the wet stone!", "Write down the water level."),
    ),
    "mixed": (
        ("Sewing kit সেলাই সামগ্রী", "নীল সুতা Blue thread", "সুঁই Needles ৪টি",
         "কালো বোতাম Black buttons ৮টি", "মাপের ফিতা Tape measure"),
        ("Science corner বিজ্ঞান কোণ", "আয়না Mirror", "বিবর্ধক কাচ Magnifier",
         "দূরত্ব Distance ১৫ সেমি", "ছবিটি কোথায়? Find the image."),
        ("বর্ণের খেলা Colour hunt", "কাগজ Paper ৬ টুকরো", "বেগুনি Purple in row 5",
         "আকাশি Sky blue in row 7", "পরের রং কী? Which colour?"),
        ("রেলভ্রমণ Rail journey", "ট্রেনের নাম Shuttle ১৮", "পরের স্টেশন Next stop",
         "মেঘপুর Meghpur, ৮ মিনিট", "ফেরার সময় Return at 6 pm"),
    ),
}


@lru_cache(maxsize=32)
def font(family, size, weight):
    return ImageFont.truetype(str(FONTS / f"Noto{family}-{weight}.ttf"), size)


def render(lines, style):
    family, grey, spacing, sizes = style
    placements = []
    top = 0
    width = 0
    for i, (text, size, gap) in enumerate(zip(lines, sizes, (15, 23, 11, 7, 17), strict=True)):
        row = []
        x = 20
        for token in text.split(" "):
            script = "Bengali" if any("\u0980" <= c <= "\u09ff" for c in token) else ""
            face = font(family + script, size, "Bold" if i == 0 else "Regular")
            row.append((token, face, x, face.getbbox(token, anchor="ls")))
            x += round(face.getlength(token) + face.getlength(" ") * spacing / 100)
        baseline = top + gap - min(box[1] for _, _, _, box in row)
        placements.extend((token, face, x0, baseline, box) for token, face, x0, box in row)
        width = max(width, x + 20)
        top = baseline + max(box[3] for _, _, _, box in row)

    height = top + 15
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    plane = bytearray([255]) * (width * height)
    words = []
    for token, face, x, y, (left, upper, right, lower) in placements:
        draw.text((x, y), token, font=face, fill=grey, anchor="ls")
        layer = Image.new("L", (right-left, lower-upper), 255)
        ImageDraw.Draw(layer).text((-left, -upper), token, font=face, fill=grey, anchor="ls")
        word = set()
        for j, value in enumerate(layer.tobytes()):
            if value == 255:
                continue
            px = x + left + j % layer.width
            py = y + upper + j // layer.width
            if not (0 <= px < width and 0 <= py < height) or plane[py*width + px] != 255:
                raise ValueError("Clipped or overlapping word")
            plane[py*width + px] = value
            word.add((px, py))
        if not word:
            raise ValueError("Empty word")
        words.append(word)
    pixels = image.tobytes()
    if plane != pixels:
        raise ValueError("Full page differs from its isolated word layers")
    return width, height, pixels, words


def fingerprint(width, height, pixels, words):
    digest = sha256(pack(">III", width, height, len(words)) + pixels)
    for word in words:
        digest.update(pack(">I", len(word)))
        digest.update(b"".join(pack(">HH", x, y) for x, y in sorted(word)))
    return dict(width=width, height=height, words=len(words), sha256=digest.hexdigest())


def build():
    if not features.check("raqm"):
        raise RuntimeError("Need RAQM for glyph shaping")
    for group, pages_ in TEXTS.items():
        for i, (lines, style) in enumerate(zip(pages_, STYLES, strict=True), 1):
            yield f"{group}-{i:02d}", group, *render(lines, style)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate manifest key")
    return result


def pages():
    expected = json.loads(MANIFEST.read_bytes(), object_pairs_hook=unique)
    for page in build():
        if expected.pop(page[0], None) != fingerprint(*page[2:]):
            raise ValueError(f"Unknown, duplicate or changed page {page[0]}")
        yield page
    if expected:
        raise ValueError("Missing pages")


if __name__ == "__main__":
    manifest = unique([(p[0], fingerprint(*p[2:])) for p in build()])
    with MANIFEST.open("x", encoding="utf-8") as output:
        output.write(json.dumps(manifest, indent=2) + "\n")
