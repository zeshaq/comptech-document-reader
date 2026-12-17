"""Prepare the exact images used for the isolated synthetic experiment."""
import json
from pathlib import Path
from PIL import Image
from reader import layout

ROOT = Path(__file__).parent


def pages():
    for name, reference in json.loads((ROOT / "reference.json").read_text()).items():
        with Image.open(ROOT / f"{name}.png") as image:
            copy = layout.prepare(*image.size, image.tobytes(), reference["clockwise"])
        yield name, reference["words"], copy


if __name__ == "__main__":
    for name, words, copy in pages():
        print(name, len(words), len(copy["regions"]))
