"""Build one self-contained offline HTML preview from fixed synthetic data."""
import argparse
from base64 import b64encode, b64decode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import time

from PIL import Image

from bench import workshop
from reader import colour_png, engine, layout, png
from . import benchmarks, invoice, notice, script

HERE = Path(__file__).resolve().parent
TRIALS = HERE.parent / "trials"
PRINTED = {
    "bangla": ("Bangla receipt", "Bangla"),
    "english": ("Order summary", "English"),
    "mixed": ("Bilingual invoice", "Bangla + English"),
}
SCANS = {
    "rotated": ("Rotated receipt", "Bangla + English"),
    "faded": ("Faded receipt", "Bangla + English"),
    "dense": ("Library notice", "Bangla"),
    "form": ("Supplies form", "Bangla + English"),
}


def source_size(copy):
    transform = copy.get("transform")
    size = ([transform["upright_width"], transform["upright_height"]] if transform
            else [copy["width"], copy["height"]])
    return size[::-1] if copy["clockwise"] in (90, 270) else size


def word(text, score, bounds, expected, ink, copy, *, reported_source=None, reference_source=None):
    def locations(box, original):
        if original is None:
            if "transform" in copy:
                raise ValueError("Shifted scans need explicit source positions")
            original = layout.original_bounds(box, copy["width"], copy["height"], copy["clockwise"])
        for rect, (w, h) in ((box, (copy["width"], copy["height"])), (original, source_size(copy))):
            x0, y0, x1, y1 = rect
            if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
                raise ValueError("Invalid word coordinates")
        return dict(original=original, copy=box)

    engine.score(score)
    reported = locations(bounds, reported_source)
    reference = locations(ink, reference_source)
    return dict(text=text, score=str(score), box=reported, expected=expected, reference=reference,
                iou=layout.overlap(bounds, ink), source_iou=layout.overlap(reported["original"], reference["original"]))


def sample(key, title, language, original, copy, lines, run):
    size = [copy["width"], copy["height"]]
    angle = copy["clockwise"]
    return dict(key=key, title=title, language=language, lines=lines, run=run,
                angle=angle, version=copy["copy_version"],
                original=dict(image=original, size=source_size(copy)),
                copy=dict(image=copy["image_base64"], size=size))


def scripted_page(key, title, original, copy, reference, result):
    lines = []
    for line, ref in zip(result["lines"], reference, strict=True):
        lines.append([word(item["text"], item["confidence"], item["box"]["bounds"],
                           label["text"], label["bounds"], copy)
                      for item, label in zip(line["words"], ref["words"], strict=True)])
    run = dict(kind="script", model=result["model"], version=result["model_version"],
               reader=engine.LINE_VERSION)
    return sample(key, title, "Bangla + English", original, copy, lines, run)


def scripted():
    page = scripted_page("bookshop", "Bookshop invoice", *invoice.replay())
    page["focus"] = 18
    return page


def colour_notice():
    source, labels = workshop.draw()
    derived = colour_png.convert(workshop.encode(source), deadline=time.monotonic()+5)
    copy, pixels = layout.prepare_with_pixels(*png.decode(derived.image_base64))
    bands = layout.line_bands(copy["width"], copy["height"], pixels)
    if bands != workshop.BANDS:
        raise ValueError("Workshop lines differ from the five labelled bands")
    result = script.read("workshop", copy, pixels, bands, labels)
    preview = b64encode(workshop.encode(workshop.display(source))).decode("ascii")
    page = scripted_page("workshop", "Paper boat workshop", preview, copy, labels, result)
    page.update(focus=5, initial="original", conversion=derived.conversion)
    return page


def tilted():
    original, copy, reference, result, local = notice.replay()
    lines = []
    for line, refs in zip(result["lines"], reference, strict=True):
        lines.append([word(item["text"], item["confidence"], item["box"]["bounds"],
                           label["text"], label["copy"], copy,
                           reported_source=item["original_box"]["bounds"], reference_source=label["original"])
                      for item, label in zip(line["words"], refs, strict=True)])
    run = dict(kind="script", model=result["model"], version=result["model_version"],
               reader=engine.SCAN_VERSION)
    page = sample("notice", "Tilted book fair notice", "Bangla + English", original, copy, lines, run)
    page.update(focus=19, initial="original", transform=copy["transform"], regions=local)
    return page


def archived(folder, names):
    # Read only the fixed trial paths. No user input or runtime file access.
    digests = json.loads((HERE / "archive.json").read_bytes())

    def read(filename):
        data = (TRIALS / folder / filename).read_bytes()
        if sha256(data).hexdigest() != digests[folder][filename]:
            raise ValueError(f"Unexpected archive contents for {filename}")
        return data

    refs = json.loads(read("reference.json"))
    for name, (title, language) in names.items():
        image = read(name + ".png")
        data = json.loads(read(name + ".result.json"))
        answer = json.loads(data["answer"].removeprefix("```json").removesuffix("```"))
        is_scan = folder == "scans"
        reference = refs[name]["words"] if is_scan else refs[name]
        angle = refs[name]["clockwise"] if is_scan else 0
        with Image.open(BytesIO(image)) as source:
            copy = layout.prepare(*source.size, source.convert("L").tobytes(), angle)
        if is_scan and sha256(b64decode(copy["image_base64"])).hexdigest() != data["sha256"]:
            raise ValueError("Prepared scan does not match the archived submission")

        # The trial returned ordered words only. Start a visual row when
        # the next fixture word returns to the left. Never reorder answers.
        lines = []
        last = None
        for record, ref in zip(answer["words"], reference, strict=True):
            if last is None or ref[1] < last:
                lines.append([])
            last = ref[1]
            lines[-1].append(word(record[0], record[5], record[1:5], ref[0], ref[1:], copy))
        run = dict(kind=folder, model=data["model"], seconds=data["seconds"], usage=data["usage"])
        yield sample(name, title, language, b64encode(image).decode("ascii"), copy, lines, run)


def examples():
    return [scripted(), tilted(), colour_notice(), *archived("printed", PRINTED), *archived("scans", SCANS),
            *benchmarks.samples()]


def embedded(data):
    # The JSON is inert. Escaping '<' also prevents an HTML end-tag breakout.
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def translations():
    def unique(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError("Duplicate translation")
        return values

    catalog = json.loads((HERE / "bn.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    for source, label in catalog.items():
        if (not isinstance(label, str) or not label.strip()
                or sorted(re.findall(r"\{\d+\}", source)) != sorted(re.findall(r"\{\d+\}", label))):
            raise ValueError("Invalid interface translation")
    return catalog


def render():
    template = (HERE / "index.html").read_text(encoding="utf-8")
    styles = (HERE / "reader.css").read_text(encoding="utf-8")
    script = (HERE / "viewer.js").read_text(encoding="utf-8").replace("/*BENGALI*/{}", embedded(translations()))
    digest = b64encode(sha256(script.encode()).digest()).decode("ascii")
    return (template.replace("{{HASH}}", digest).replace("{{CSS}}", styles)
            .replace("{{SCRIPT}}", script).replace("{{EXAMPLES}}", embedded(examples())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new .html file")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Choose a new .html file")
    html = render()
    try:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(html)
    except OSError as exc:
        parser.error(str(exc))
    print(args.output.resolve())


if __name__ == "__main__":
    main()
