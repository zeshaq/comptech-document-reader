"""Fresh invented controls for developing the printed digit check. No files written."""
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import Path
import random
import string
import sys
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from reader import digit_shapes as shapes, digits


def render(text, font, size, quality=0):
    face = ImageFont.truetype(str(font), size)
    image = Image.new("L", (int(face.getlength(text)) + 14, size*2), 255)
    ImageDraw.Draw(image).text((7, 2), text, 0, font=face)
    if quality:
        stream = BytesIO()
        image.save(stream, format="JPEG", quality=quality)
        image = Image.open(stream)
    return image.crop(image.point([255]*128 + [0]*128).getbbox())


def samples():
    rng = random.Random(438313)
    for name in shapes.FONTS:
        font = shapes.FONT_ROOT / (name + ".ttf")
        for size in (16, 18, 21, 23, 24, 25, 27, 28, 29, 31, 32, 33, 34, 37, 40, 42, 46, 52, 60):
            sequences = ["0123456789", "001724"]
            if "Bengali" in name:
                sequences += ["০১২৩৪৫৬৭৮৯", "০০১৭২৪"]
                sequences += ["".join(rng.choices(digits.NATIVES, k=5)) for _ in range(6)]
            else:
                sequences += ["01"+c+"25" for c in "OoIlSBg"]
                sequences.append("01" + rng.choice("ACDFHKLPQTUVXYZcehiju") + "25")
            for text in sequences:
                group = "small" if size < 21 else "digits"
                if not text.isdigit():
                    group = "letter"
                for quality in (0, 84):
                    yield group, text, render(text, font, size, quality)


def stress():
    rng = random.Random(374826)
    fonts = [shapes.FONT_ROOT / (name+".ttf") for name in shapes.FONTS]
    other = sorted(Path("/usr/share/fonts/truetype/dejavu").glob("DejaVu*.ttf"))
    for font in fonts + other:
        bengali = "Bengali" in font.name
        for size in (21, 27, 35, 43):
            letters = "কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহওএঅঋউঊআইঈ" if bengali else string.ascii_letters
            for c in letters:
                text = "30" + c + "22"
                group = "letter" if font in fonts else "other_letter"
                yield group, text, render(text, font, size)
            for _ in range(12):
                text = "".join(rng.choices(digits.NATIVES if bengali else digits.ASCII, k=5))
                im = render(text, font, size)
                w, h = im.size
                if font in fonts:
                    yield "blur", text, im.filter(ImageFilter.GaussianBlur(0.85))
                    yield "reshape", text, im.resize((round(w*.9), h))
                    yield "rotate", text, ImageOps.expand(im, 4, 255).rotate(
                        2.5, Image.Resampling.BICUBIC, fillcolor=255)
                    yield "cut", text, im.crop((1, 1, w-1, h-1))
                    yield "cut_more", text, im.crop((0, 2, w, h-3))
                else:
                    yield "other_digits", text, im


def formats():
    """Same invented strings on a scan PDF, JPEG and second TIFF page."""
    from reader import documents, png
    from trials.formats.samples import pdf, save, scan
    rng = random.Random(80477123)
    for name in shapes.FONTS:
        paper = Image.new("L", (960, 720), 255)
        alphabet = digits.NATIVES if "Bengali" in name else digits.ASCII
        examples = []
        for row in range(10):
            for col in range(5):
                size = rng.choice([23, 27, 31, 33, 36, 39, 40])
                text = "".join(rng.choices(alphabet, k=5))
                image = render(text, shapes.FONT_ROOT / (name+".ttf"), size)
                x, y = col*185 + 25, row*70 + 15
                paper.paste(image, (x, y))
                examples.append((text, (x-2, y-2, x+image.width+2, y+image.height+2)))
        blank = Image.new("L", (48, 48), 255)
        for media, page, data in [
            ("image/png", 1, png.encode(*paper.size, paper.tobytes())),
            ("image/jpeg", 1, save(paper.copy(), "JPEG", quality=85)),
            ("application/pdf", 1, pdf(scan(*paper.size, paper.tobytes()))),
            ("image/tiff", 2, save(blank, "TIFF", save_all=True, append_images=[paper])),
        ]:
            if media != "image/png":
                doc = documents.render_page(data, media, page=page, deadline=time.monotonic()+2)
                data = doc.image_base64
            w, h, pixels = png.decode(data)
            if (w, h) != paper.size:
                raise ValueError
            raster = Image.frombytes("L", (w, h), pixels)
            for text, bounds in examples:
                yield media, text, raster.crop(bounds)


def exercise(cases):
    results = defaultdict(Counter)
    for i, (group, printed, image) in enumerate(cases):
        raw = printed
        if printed.isdigit() and i % 2:
            raw = ("0" if printed[0] != "0" else "১") + printed[1:]
        word = dict(text=raw, box=dict(bounds=[0, 0, *image.size]))
        line = dict(text=raw, words=[word])
        report = digits.compare_page(*image.size, image.tobytes(), [line], lambda: None)
        item = report["items"][0]
        if item["status"] == "inconclusive":
            result = item["reason"]
        else:
            suggestion = item.get("candidate", {}).get("text", raw)
            result = "right" if suggestion == printed else "wrong"
        results[group][result] += 1
    return results


if __name__ == "__main__":
    modes = {(): samples, ("--stress",): stress, ("--formats",): formats}
    if not (source := modes.get(tuple(sys.argv[1:]))):
        raise SystemExit("usage: python3 -B -m bench.digits.development [--stress | --formats]")
    print(json.dumps(exercise(source()), sort_keys=True, indent=2))
