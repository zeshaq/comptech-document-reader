"""Build or reproduce the private synthetic field study. No model or service calls."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from bench.digits import numerals, replay
from bench.digits.numerals import encoded, read
from bench.digits.replay import require

TRAIN = "d7b766e8b9c24588d4dbb5f0dc072d4d0901db7026cf4e6bf861aa26edf84d37"
PRIOR = "228b7afe3c90f9a0ed53da419ca8422277949a8113c23dc499fa35bd87a53b2d"
STAGE = "reader-fields43"
COUNT = 4352
STUDY = "d00d6041cc8aed6533d30bf50f53f7a242a9ef82548e37aa73461d889e4fe14f"


def private(path):
    stat = path.stat()
    require(not path.is_symlink() and path.is_dir() and not stat.st_mode & 0o077 and stat.st_uid == os.getuid())


def keys(data, count):
    fingerprints = data.decode("ascii").splitlines()
    require(len(fingerprints) == count and sorted(set(fingerprints)) == fingerprints
            and all(re.fullmatch("[0-9a-f]{64}", item) for item in fingerprints))
    return set(fingerprints)


def exclude(root):
    """Past labels contribute exclusion hashes only, never layouts, images or scores."""
    from .forms import key
    seen = keys(read(root/"printed-train-values46.sha256", TRAIN, 4 << 20), 36467)
    seen |= keys(read(root/"prior42-values.sha256", PRIOR, 2 << 20), 25701)
    records = read(root/"numprobe42"/"manifest.jsonl", numerals.LABELS, 4 << 20)
    prior = {key(item["label"]) for item in map(json.loads, records.splitlines())}
    require(len(prior) == 1024)
    seen |= prior
    pages = read(root/"reader-formats38b"/"pages.jsonl", replay.PAGES)
    for page in map(json.loads, pages.splitlines()):
        for row in page["gold"]:
            seen.update(key(w["text"]) for w in row["words"] if w["text"].isdecimal())
    seen.add(key("09,83,216"))  # Generator smoke test.
    return seen


def build(root):
    import PIL
    from PIL import ImageFont
    from . import forms
    require(PIL.__version__ == "10.2.0" and ImageFont.core.freetype2_version == "2.13.2")
    excluded = exclude(root)
    records, files, identities = {}, {}, {}
    seen, sources = set(), set()
    totals = Counter()
    for fields in forms.sets(excluded):
        for meta, info, data in forms.crops(fields):
            name = meta["id"]
            require(name not in records)
            records[name], identities[name] = encoded(info), encoded(meta)
            files["inputs/"+meta["img"]] = data
            sources.add(info["page_sha256"])
            seen.update(forms.key(v["text"]) for v in info["words"])
            totals[len(info["words"])] += 1
    require(len(records) == COUNT and len(sources) == 544 and totals == {0: 128, 1: 4096, 2: 128})
    require(len(seen) == 384 and seen.isdisjoint(excluded))
    files["inputs/manifest.jsonl"] = blind = b"".join(identities[k] for k in sorted(records))
    files["manifest.jsonl"] = labels = b"".join(records[k] for k in sorted(records))
    files["summary.json"] = encoded(dict(
        protocol="reader-fields-1", inputs_sha256=forms.digest(blind), labels_sha256=forms.digest(labels),
        n=COUNT, pages=len(sources), train_sha256=TRAIN, prior_sha256=PRIOR,
        prior_studies=[numerals.LABELS, replay.PAGES], exclusions=len(excluded), new_values=len(seen),
        pillow=PIL.__version__, freetype=ImageFont.core.freetype2_version, fonts=forms.FONTS))
    return files


def publish(path, files):
    private(path.parent)
    path.mkdir(mode=0o700)
    (path/"inputs").mkdir(mode=0o700)
    for name, data in files.items():
        with (path/name).open("xb") as stream:
            stream.write(data)


def verify(path, files):
    private(path)
    private(path/"inputs")
    require({x.name for x in path.iterdir()} == {"summary.json", "manifest.jsonl", "inputs"})
    require({"inputs/"+x.name for x in (path/"inputs").iterdir()} == {k for k in files if k.startswith("inputs/")})
    for name, original in files.items():
        item = path/name
        require(not item.is_symlink() and item.is_file() and not item.stat().st_mode & 0o077)
        require(item.stat().st_size == len(original) and item.read_bytes() == original)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["build", "verify"])
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    path = args.root/STAGE
    try:
        private(args.root)
        if args.mode == "build":
            require(not path.exists() and not path.is_symlink())
        files = build(args.root)
        require(sha256(files["summary.json"]).hexdigest() == STUDY)
        if args.mode == "build":
            publish(path, files)
        verify(path, files)
    except (ImportError, ValueError, KeyError, TypeError, OSError, RuntimeError):
        cli.error("Check private paths, source hashes, pinned software and output state.")
    for key in ("summary.json", "inputs/manifest.jsonl", "manifest.jsonl"):
        print(key, sha256(files[key]).hexdigest())
    print("Verified 4,352 synthetic fields in digest order.")


if __name__ == "__main__":
    main()
