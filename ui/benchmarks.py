"""Reproduce a minimal, pinned text-only archive from two synthetic OCR runs."""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

from bench.line_pages import check
from reader import layout, png


LABELS = {
    "mixed-birds": ("Bird count", "Bangla + English"),
    "mixed-club": ("Reading club", "Bangla + English"),
    "bn-festival": ("Boat festival", "Bangla"),
    "bn-faded": ("Drawing contest", "Bangla"),
    "en-kite": ("Kite workshop", "English"),
    "en-walk": ("Garden walk", "English"),
}
MODELS = {
    "base": dict(title="Printed base", model="hasanmdsadadul/PaddleOCR-VL-1.6-Bangla",
                 revision="1429249a4aff1455812af052e58701cf2462684c",
                 digest="c5191c5c293a8323c729d7b110f6b43e722cb82d2562632755105e309b3f459b"),
    "v1": dict(title="Handwriting v1", model="zeshaq/comptech-paddleocr-bangla",
               revision="89dff80b34cb7c70e914d75deb67d3ab414a3c02",
               digest="6f0bb69100474e4a94b514498c1f8d07e368c89da96b40ed1980f3820d66ee83"),
}
EXTRACT = Path(__file__).with_name("predictions.json")
DIGEST = "58615d6408042bbe654c8f6d4603d03292c38cbeda14e6941a12f4e1e587f0a3"


def inputs():
    """Reconstruct the exact submitted PNGs and the extent of each input crop."""
    pages, hashes = {}, {}
    for name, ref, raw in check.pages():
        check.check_page(name, ref, raw)
        title, language = LABELS[name]
        w, h, pixels = png.decode(raw)
        turn = ref["clockwise"]
        copy, data = layout.prepare_with_pixels(w, h, pixels, turn)
        cw, ch = copy["width"], copy["height"]
        hashes[name] = sha256(b64decode(copy["image_base64"])).hexdigest()
        crops = []
        bands = layout.line_bands(cw, ch, data)
        for index, ((top, bottom), line) in enumerate(zip(bands, ref["lines"], strict=True)):
            key = f"{name}-{index}"
            image = layout.line_png(cw, data, top, bottom)
            hashes[key] = sha256(b64decode(image)).hexdigest()
            rect = [0, top, cw, bottom]
            crops.append(dict(key=key, expected=line["text"], copy=rect,
                              original=layout.original_bounds(rect, cw, ch, turn)))
        pages[name] = dict(key=name, title=title, language=language, crops=crops,
                           angle=turn, version=copy["copy_version"],
                           original=dict(image=raw, size=[w, h]),
                           copy=dict(image=copy["image_base64"], size=[cw, ch]))
    if pages.keys() != LABELS.keys() or len(hashes) != 34:
        raise ValueError("Unexpected synthetic line dataset")
    return pages, hashes


def extract(base, v1):
    _, hashes = inputs()
    archive = {"images": hashes}
    for name, path in [("base", base), ("v1", v1)]:
        records = path.read_bytes()
        meta = MODELS[name]
        if sha256(records).hexdigest() != meta["digest"]:
            raise ValueError("Unexpected predictions file")
        outputs = {}
        for line in records.splitlines():
            row = json.loads(line)
            key = row["id"]
            if (key in outputs or key not in hashes or row["image_sha256"] != hashes[key]
                    or row["engine"] != meta["model"] or row["revision"] != meta["revision"]
                    or row["truncated"] is not False or not isinstance(row["raw_hyp"], str)
                    or not row["raw_hyp"].strip()):
                raise ValueError("Invalid benchmark record")
            outputs[key] = row["raw_hyp"]
        if outputs.keys() != hashes.keys():
            raise ValueError("Incomplete OCR results")
        archive[name] = outputs
    return json.dumps(archive, ensure_ascii=False, sort_keys=True, indent=2)+"\n"


def samples():
    raw = EXTRACT.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Changed text-only extract")
    archive = json.loads(raw)
    pages, hashes = inputs()
    if archive["images"] != hashes:
        raise ValueError("Benchmark images changed")
    for name in LABELS:
        page = pages[name]
        runs = {}
        for variant, model in MODELS.items():
            data = archive[variant]
            runs[variant] = dict(title=model["title"], model=model["model"], revision=model["revision"],
                                 whole=data[name], outputs=[data[c["key"]] for c in page["crops"]])
        page.update(run=dict(kind="text"), trials=runs, focus=1 if name == "mixed-birds" else 0)
        yield page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("v1", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    content = extract(args.base, args.v1)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(content)
