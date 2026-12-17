"""Compare raw offline OCR predictions on frozen pages and on ordered crops."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import evaluate
from . import check


def inputs():
    """Rebuild the PNGs locally before accepting a prediction for any of them."""
    references = {}
    with TemporaryDirectory() as directory:
        path = Path(directory)
        for name, ref, encoded in check.pages():
            check.check_page(name, ref, encoded, path)
            references[name] = [line["text"] for line in ref["lines"]]
        hashes = {p.stem: sha256(p.read_bytes()).hexdigest() for p in path.glob("*.png")}
    return references, hashes


def compare(gcer, references, predictions, crops):
    totals = {metric: dict(edits=0, reference_units=0)
              for metric in (*evaluate.METRICS.values(), "mixed_lines")}
    exact_mixed = 0
    for name, lines in references.items():
        language = name.split("-")[0]
        if crops:
            text = "\n".join(predictions.get(f"{name}-{i}", "") for i in range(len(lines)))
        else:
            text = predictions.get(name, "")
        if language == "mixed":
            expected = [gcer.norm(line) for line in lines]
            actual = [gcer.norm(line) for line in text.splitlines() if line.strip()]
            edits, _ = gcer.levenshtein_ops(expected, actual)
            exact_mixed += int(edits == 0)
            result = dict(edits=edits, reference_units=len(expected))
            metric = "mixed_lines"
        else:
            result = evaluate.measure(gcer, language, "\n".join(lines), text)
            metric = evaluate.METRICS[language]
        for key in totals[metric]:
            totals[metric][key] += result[key]
    return dict(totals, exact_mixed_pages=exact_mixed)


def score(raw):
    refs, hashes = inputs()
    predictions = {}
    truncated = []
    identity = None
    for record in raw.splitlines():
        row = json.loads(record)
        key = row["id"]
        if key not in hashes or key in predictions or row["image_sha256"] != hashes[key]:
            raise ValueError(f"Unknown, duplicate or changed input: {key}")
        model = row["engine"], row["revision"]
        if not all(isinstance(x, str) and x for x in model) or (identity and identity != model):
            raise ValueError("Missing or inconsistent model identity")
        identity = model
        if not isinstance(row["raw_hyp"], str) or type(row["truncated"]) is not bool:
            raise ValueError("Invalid raw prediction")
        predictions[key] = row["raw_hyp"]
        if row["truncated"]:
            truncated.append(key)
    gcer = evaluate.load_gcer()
    return dict(dataset="synthetic-line-pages-1", model=identity, scorer=evaluate.REVISION,
                predictions_sha256=sha256(raw).hexdigest(), images=len(predictions),
                missing=sorted(hashes.keys() - predictions.keys()), truncated=sorted(truncated),
                blank=sorted(k for k, text in predictions.items() if not text.strip()),
                pages=compare(gcer, refs, predictions, False),
                crops=compare(gcer, refs, predictions, True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path, help="Bengali AI predictions.jsonl")
    print(json.dumps(score(parser.parse_args().predictions.read_bytes()), indent=2))
