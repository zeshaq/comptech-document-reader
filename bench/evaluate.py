"""Score saved single-page reader responses against the synthetic holdout."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from types import ModuleType

HOLDOUT = Path(__file__).resolve().parent / "holdout"
SOURCE = Path.home() / "comptech-bengali-ai"
REVISION = "b48b05717be286a73813240686cd9fa42e9aea4d"
METRICS = {"en": "english_words", "bn": "bangla_graphemes"}


def load_gcer():
    # Same pin as compare.py, without importing the vision stack.
    blob = f"{REVISION}:eval/gcer.py"
    source = subprocess.check_output(["git", "--no-replace-objects", "-C", str(SOURCE),
                                      "cat-file", "blob", blob], stderr=subprocess.DEVNULL)
    if sha256(source).hexdigest() != "f66f744e2987b738f0628bdec4e56ad9d571787872e162253626c025e039933e":
        raise ValueError("Unexpected gcer.py contents")
    module = ModuleType("gcer")
    exec(compile(source, blob, "exec"), module.__dict__)
    return module


def references():
    manifest = json.loads((HOLDOUT / "manifest.json").read_bytes())
    pages = {}
    for name, item in manifest["pages"].items():
        image = (HOLDOUT / f"{name}.png").read_bytes()
        text = (HOLDOUT / f"{name}.txt").read_bytes()
        if (sha256(image).hexdigest() != item["image_sha256"] or
                sha256(text).hexdigest() != item["reference_sha256"]):
            raise ValueError(f"Holdout checksum mismatch for {name}")
        pages[name] = item["language"], text.decode()
    return manifest["dataset"], pages


def measure(gcer, language, truth, prediction):
    def units(text):
        text = gcer.norm(text)
        return text.split() if language == "en" else gcer.seg(text)

    expected = units(truth)
    actual = units(prediction)
    edits, _ = gcer.levenshtein_ops(expected, actual)
    return dict(reference_units=len(expected), predicted_units=len(actual), edits=edits)


def evaluate(directory):
    if not directory.is_dir():
        raise ValueError("Expected a directory of reader JSON responses")
    dataset, refs = references()
    gcer = load_gcer()
    responses = {path.stem: path for path in directory.glob("*.json")}
    totals = {metric: dict(reference_units=0, predicted_units=0, edits=0)
              for metric in METRICS.values()}
    versions = {}
    pages = {}
    for name in sorted(refs.keys() | responses.keys()):
        if not re.fullmatch(r"(en|bn)-[0-9]+", name):
            raise ValueError(f"Unknown result filename: {name}.json")
        language, truth = refs.get(name, (name[:2], ""))
        status = "missing"
        prediction = ""
        if name in responses:
            reply = json.loads(responses[name].read_bytes())
            status = reply["status"]
            keys = ["reader_version"]
            if status == "success":
                if reply["page"] != 1 or not isinstance(reply["lines"], list):
                    raise ValueError(f"Invalid single-page result for {name}")
                prediction = "\n".join(line["text"] for line in reply["lines"])
                keys.extend(("model", "model_version", "copy_version"))
            elif status != "failure":
                raise ValueError(f"Unsupported reader status for {name}")
            for key in keys:
                value = reply[key]
                if not isinstance(value, str) or not value or versions.setdefault(key, value) != value:
                    raise ValueError(f"Missing or inconsistent {key} for {name}")
        counts = measure(gcer, language, truth, prediction)
        pages[name] = dict(status=status, extra=name not in refs, **counts)
        total = totals[METRICS[language]]
        for key, value in counts.items():
            total[key] += value
    for total in totals.values():
        total["error_rate"] = total["edits"] / total["reference_units"]
    source = "scripted" if versions.get("model") == "scripted-ocr" else "saved_responses"
    return dict(dataset=dataset, source=source, scorer_revision=REVISION, **versions,
                pages=pages, **totals, tables="unmeasured", live_model_accuracy="unmeasured")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate(args.directory), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
