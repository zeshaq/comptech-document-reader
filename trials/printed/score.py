"""Replay a fixed synthetic trial offline. Deliberately reject unknown Bangla spellings."""
import json
from pathlib import Path
from unicodedata import normalize

ROOT = Path(__file__).parent
SEGMENTS = ["ন মু না", "র সি দ", "রি স দ", "ক্র মি ক", "ক্রি ম ক", "১ ২ ৩ ৪",
            "শি ক্ষা", "উ প ক র ণ", "মো ট", "৪ ৮ ২", "এ বি ৭ ২", "প রি মা ণ", "১ ২", "ক ল ম"]
CLUSTERS = {s.replace(" ", ""): s.split() for s in SEGMENTS}
FIELDS = {"english": {"Reference": "QZ708", "Total": "482"},
          "bangla": {"ক্রমিক": "১২৩৪", "মোট": "৪৮২"}, "mixed": {"Code": "এবি৭২"}}
TABLE = [["Item", "পরিমাণ"], ["Books", "১২"], ["কলম", "25"]]


def overlap(a, b):
    def area(box):
        x, y, r, d = box
        return max(0, r-x) * max(0, d-y)
    common = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return common / (area(a) + area(b) - common)


def read(name):
    return json.loads((ROOT / name).read_text())


def main():
    for name, refs in read("reference.json").items():
        result = read(name + ".result.json")
        answer = json.loads(result["answer"].removeprefix("```json").removesuffix("```"))
        pairs = list(zip(refs, answer["words"], strict=True))
        scores = [overlap(a[1:], b[1:5]) for a, b in pairs]
        errors = en = bn = en_errors = 0
        for a, b in pairs:
            x, y = [normalize("NFC", row[0]) for row in (a, b)]
            if x.isascii():
                en += 1
                en_errors += x != y
            else:
                bn += len(CLUSTERS[x])
                errors += sum(i != j for i, j in zip(CLUSTERS[x], CLUSTERS[y], strict=True))
        usage = result["usage"]
        cost = (3 * usage["input_tokens"] + 15 * usage["output_tokens"]) / 1e6
        correct = len(set(FIELDS[name].items()) & set(answer["fields"].items()))
        print(name, "exact", sum(a[0] == b[0] for a,b in pairs), "/", len(pairs),
              "English errors", en_errors, "/", en, "Bangla substitutions", errors, "/", bn,
              "mean IoU", round(sum(scores)/len(scores), 3), "IoU>=0.5", sum(s >= .5 for s in scores),
              "fields matched/returned", correct, len(answer["fields"]), "USD", cost)
        assert answer["table"] == (TABLE if name == "mixed" else [])


if __name__ == "__main__":
    main()
