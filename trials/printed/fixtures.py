"""Typeset three invented pages and record actual ink bounds. Requires Pillow with RAQM."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
PAGES = {
    "english": ["Sample order", "Reference QZ708", "Blue pencils", "Total 482"],
    "bangla": ["নমুনা রসিদ", "ক্রমিক ১২৩৪", "শিক্ষা উপকরণ", "মোট ৪৮২"],
    "mixed": ["Invoice নমুনা", "Code এবি৭২", "Item পরিমাণ", "Books ১২", "কলম 25"],
}


def build(name, lines):
    image = Image.new("RGB", (800, 540), "white")
    draw = ImageDraw.Draw(image)
    reference = []
    for i, line in enumerate(lines):
        y = 35 + i * 100
        if name == "mixed" and i >= 2:
            for x in (40, 400):
                draw.rectangle((x, y-10, x+360, y+90), outline="black", width=2)
        for x, word in zip((65, 425), line.split(), strict=True):
            family = "NotoSansBengali" if any("ঀ" <= ch <= "৿" for ch in word) else "NotoSans"
            font = ImageFont.truetype(f"{family}-Regular.ttf", 44)
            mask = Image.new("L", image.size)
            ImageDraw.Draw(mask).text((x, y), word, fill=255, font=font)
            image.paste("black", mask=mask)
            reference.append([word, *mask.getbbox()])
    image.save(ROOT / f"{name}.png")
    return reference


if __name__ == "__main__":
    data = {name: build(name, lines) for name, lines in PAGES.items()}
    (ROOT / "reference.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n")
