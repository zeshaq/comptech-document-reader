"""Recreate the approved input list and separate stand-in word labels from frozen pixels."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys

from bench.line_pages import check, word_regions
from reader import layout, png


def digest(encoded):
    return sha256(b64decode(encoded, validate=True)).hexdigest()


def fixtures():
    inputs, labels = {}, {}
    for name, ref, source in check.pages():
        check.check_page(name, ref, source)
        decoded = png.decode(source)
        layers = word_regions.word_ink(name, ref, decoded)
        copy, raster = layout.prepare_with_pixels(*decoded, ref["clockwise"])
        width, height = copy["width"], copy["height"]
        bands = layout.line_bands(width, height, raster)
        crops = []
        for i, ((top, bottom), words, line) in enumerate(zip(bands, layers, ref["lines"], strict=True)):
            key = digest(layout.line_png(width, raster, top, bottom))
            if key in labels or len(words) != len(line["text"].split()):
                raise ValueError("Ambiguous crop label")
            crops.append([top, bottom, key])
            boxes = []
            for ink in words:
                xs, ys = zip(*ink)
                boxes.append([min(xs), min(ys), max(xs)+1, max(ys)+1])
            labels[key] = [name, i, boxes]
        inputs[name] = dict(source=ref["image_sha256"], turn=ref["clockwise"],
                            prepared=digest(copy["image_base64"]), crops=crops)
    return {"line_inputs.json": inputs, "stand_in_words.json": labels}


def serialise(data):
    return ("{\n" + ",\n".join(f'  "{name}": {json.dumps(row)}' for name, row in data.items()) + "\n}\n").encode()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir()
    for name, fixture in fixtures().items():
        raw = serialise(fixture)
        with (root/name).open("xb") as f:
            f.write(raw)
        print(name, sha256(raw).hexdigest())
