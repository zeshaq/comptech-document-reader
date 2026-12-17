"""Rebuild the synthetic holdout from its UTF-8 typesetting originals."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from reader import png

HERE = Path(__file__).resolve().parent
FONTS = Path("/usr/share/fonts/truetype/noto")


def render(lines, family, size):
    image = Image.new("L", (920, 372), 255)
    draw = ImageDraw.Draw(image)
    for index, text in enumerate(lines):
        weight = "Regular" if index else "Bold"
        font = ImageFont.truetype(str(FONTS / f"{family}-{weight}.ttf"), size)
        origin = (36, 24 + index * 68)
        left, top, right, bottom = draw.textbbox(origin, text, font=font, anchor="lt")
        if not (0 <= left < right <= image.width and
                0 <= top < bottom <= min(image.height, origin[1] + 68)):
            raise ValueError(f"Text outside its row: {text}")
        draw.text(origin, text, font=font, fill=0, anchor="lt")
    return b64decode(png.encode(*image.size, image.tobytes()))


def main():
    if not features.check("raqm"):
        raise RuntimeError("Pillow with RAQM is required for Bangla shaping")
    pages = {}
    for lang in ("en", "bn"):
        for number, style in enumerate(("Sans", "Serif"), 1):
            page_id = f"{lang}-{number:02d}"
            family = "Noto" + style + ("Bengali" if lang == "bn" else "")
            source = (HERE / f"{page_id}.txt").read_bytes()
            image = render(source.decode().splitlines(), family, 40 if lang == "bn" else 35)
            (HERE / f"{page_id}.png").write_bytes(image)
            pages[page_id] = dict(language=lang, font=family,
                                  image_sha256=sha256(image).hexdigest(),
                                  reference_sha256=sha256(source).hexdigest())
    manifest = dict(dataset="synthetic-holdout-1", pages=pages)
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
