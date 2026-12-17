"""Invented typesetting exercises for detector development only."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = Path("/usr/share/fonts/truetype/noto")
TEXT = {
    "bn": (
        "নীল খামে ছোট্ট ঠিকানা",
        "২৩টি লাল ফুল ৫ টাকা",
        "আষাঢ়ের বৃষ্টি কখন থামবে?",
        "আজ এই পথে হাঁটি।",
        "একটি দীর্ঘ প্রতীক্ষা",
        "১৫ ১৮ ১২ ৬০ ৯০",
    ),
    "en": (
        "Sharp pencils in a tin.",
        "Look! A tiny cloud",
        "WIDTH 14.25 in",
        "An old bridge, 1937",
        "I will fill it now",
        "Violet ribbons (12)",
    ),
    "mixed": (
        "পুকুর Pond ৭টি মাছ",
        "পাত্র ৩টি Item no. 45",
        "আজ 9 am ছুটি",
        "Tea চায়ের দাম ১২",
        "রাত Night 10:05",
        "টিকিট B-27 মোট ৫০০",
    ),
}


def render(text, size, family, weight, spacing):
    latin, bengali = [ImageFont.truetype(str(FONTS / f"Noto{family}{language}-{weight}.ttf"), size)
                      for language in ("", "Bengali")]
    x = size
    layers = []
    for word in text.split():
        font = bengali if any("\u0980" <= c <= "\u09ff" for c in word) else latin
        layer = Image.new("L", (int(font.getlength(word)) + 2*size, 3*size), 255)
        ImageDraw.Draw(layer).text((size, 2*size), word, font=font, anchor="ls", fill=0)
        layers.append((round(x)-size, layer))
        x += font.getlength(word) + spacing*font.getlength(" ")
    image = Image.new("L", (round(x)+size, 3*size), 255)
    words = []
    for dx, layer in layers:
        ink = set()
        for j, grey in enumerate(layer.tobytes()):
            if grey == 255:
                continue
            point = dx+j % layer.width, j // layer.width
            if image.getpixel(point) != 255:
                raise ValueError("Overlapping development layers")
            image.putpixel(point, grey)
            ink.add(point)
        words.append(ink)
    return *image.size, image.tobytes(), words


def pages():
    for language, samples in TEXT.items():
        for index, text in enumerate(samples):
            for family in ("Sans", "Serif"):
                for size, weight in ((19, "Regular"), (31, "Bold"), (44, "Regular")):
                    for spacing in (0.8, 1, 1.2):
                        name = f"{language}-{index}-{family}-{size}-{spacing}"
                        yield name, language, *render(text, size, family, weight, spacing)
