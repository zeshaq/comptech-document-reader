"""Render invented scans. References use the upright copy's coordinates."""
from pathlib import Path
import json
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).parent
SIZE = (800, 480)


def page(name):
    image = Image.new("L", SIZE, 255)
    words = []

    def line(text, x, y, size=32):
        for word in text.split():
            family = "NotoSans" if word.isascii() else "NotoSansBengali"
            font = ImageFont.truetype(f"{family}-Regular.ttf", size)
            mask = Image.new("L", SIZE)
            ImageDraw.Draw(mask).text((x, y), word, fill=255, font=font)
            box = mask.getbbox()
            assert box and box[2] < 790 and box[3] < 470, word
            image.paste(0, mask=mask)
            words.append([word, *box])
            x += round(font.getlength(word) + size * 0.34)

    if name == "dense":
        for i, text in enumerate([
            "আজ সকালে বিদ্যালয়ের নতুন পাঠাগার খুলেছে।",
            "শিক্ষার্থীরা প্রথম দিনে গল্পের বই সংগ্রহ করেছে।",
            "প্রত্যেক সদস্য দুটি করে বই নিতে পারবে।",
            "সাত দিনের মধ্যে বই ফেরত দিতে হবে।",
            "বৃহস্পতিবার বিকেলে পাঠচক্রের আয়োজন হবে।",
            "শিশুদের জন্য বিশেষ গল্পের আসর থাকবে।",
            "প্রবেশের সময় পরিচয়পত্র সঙ্গে রাখতে হবে।",
            "বিস্তারিত তথ্য জানতে অফিসে যোগাযোগ করুন।",
        ]):
            line(text, 38, 30 + i*53, 33)
    elif name == "form":
        draw = ImageDraw.Draw(image)
        line("Order QX84", 48, 15)
        line("তারিখ ১২৩৪", 490, 15)
        draw.rectangle((26, 88, 774, 448), outline=0, width=2)
        for y in (148, 208, 268, 328, 388):
            draw.line((26, y, 774, y), fill=0, width=2)
        for x in (305, 450, 610):
            draw.line((x, 148 if x < 610 else 88, x, 388 if x < 610 else 448), fill=0, width=2)
        line("Supplies", 48, 96)
        line("BDT", 630, 96)
        for i, row in enumerate([["Item","Qty","Rate","Amount"],["বই","১২","৫০","৬০০"],
                                 ["Pens","8","15","120"],["খাতা","৫","২০","১০০"]]):
            for x, word in zip((48, 326, 468, 630), row):
                line(word, x, 156+60*i, 30)
        line("Total", 48, 396)
        line("820", 630, 396)
    else:
        for i, text in enumerate(["Sample receipt", "রসিদ ৪৯২", "Reference AZ08", "মোট ৬২৫"]):
            line(text, 70, 32+i*105, 44)
    rotation = 90 if name == "rotated" else 0
    if name in ("rotated", "faded"):
        image = image.filter(ImageFilter.GaussianBlur(1.1))
    if name == "faded":
        rng = random.Random(42)
        image.putdata([round(145 + x*0.29) + rng.randint(-19, 19) for x in image.getdata()])
    if rotation:
        image = image.transpose(Image.Transpose.ROTATE_90)
    image.save(ROOT / f"{name}.png")
    return dict(clockwise=rotation, words=words)


if __name__ == "__main__":
    data = {name: page(name) for name in ("rotated", "faded", "dense", "form")}
    (ROOT / "reference.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n")
