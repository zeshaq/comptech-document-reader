"""Check layout against frozen synthetic line layers. No model or network."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

from reader import layout, png

HERE = Path(__file__).resolve().parent
MANIFEST_SHA256 = "a38f6f52201c3852b5a11af3bd911da8576d6bf01f8ef9391dd1bb4e5e7cf875"


def pages():
    raw = (HERE / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Line reference manifest changed")
    for name, ref in json.loads(raw)["pages"].items():
        data = (HERE / f"{name}.png").read_bytes()
        if hashlib.sha256(data).hexdigest() != ref["image_sha256"]:
            raise ValueError(f"Image changed for {name}")
        yield name, ref, base64.b64encode(data).decode("ascii")


def ink_box(width, pixels, top):
    # Include antialiasing. The darkest-row detector cannot supply this oracle.
    xs, ys = zip(*((j % width, top + j // width) for j, v in enumerate(pixels) if v != 255))
    return [min(xs), min(ys), max(xs)+1, max(ys)+1]


def check_page(name, ref, encoded, export=None):
    w, h, source = png.decode(encoded)
    if (w, h) != (ref["width"], ref["height"]):
        raise ValueError(f"Wrong dimensions for {name}")
    angle = ref["clockwise"]
    page, pixels = layout.prepare_with_pixels(w, h, source, angle)
    width, height = page["width"], page["height"]
    bands = layout.line_bands(width, height, pixels)
    if not bands or len(bands) != len(ref["lines"]):
        raise ValueError(f"Wrong line count for {name}")
    previous = 0
    for index, ((top, bottom), line) in enumerate(zip(bands, ref["lines"], strict=True)):
        if not previous <= top < bottom <= height:
            raise ValueError(f"Overlapping or reversed crops for {name}")
        data = layout.line_png(width, pixels, top, bottom)
        cw, ch, crop = png.decode(data)
        if (cw, ch) != (width, bottom-top) or crop != pixels[top*width:bottom*width]:
            raise ValueError(f"Crop changed on {name} line {index}")
        box = ink_box(width, crop, top)
        original = layout.original_bounds(box, width, height, angle)
        if box != line["bounds"] or original != line["original_bounds"]:
            raise ValueError(f"Incomplete, misplaced or merged line {index} on {name}")
        previous = bottom
        if export:
            (export / f"{name}-{index}.png").write_bytes(base64.b64decode(data))
    if export:
        (export / f"{name}.png").write_bytes(base64.b64decode(page["image_base64"]))
    return len(bands)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="new directory for synthetic PNGs only")
    directory = parser.parse_args().export
    if directory:
        directory.mkdir()
    for key, reference, image in pages():
        count = check_page(key, reference, image, directory)
        print(f"{key}: {count} lines, copy and original bounds verified")
