"""Small, hand-segmented fixtures only. No model evaluation or automatic segmentation."""
from dataclasses import asdict, dataclass
import json
import unicodedata
import unittest


@dataclass
class Counts:
    insertions: int = 0
    deletions: int = 0
    substitutions: int = 0

    @property
    def errors(self):
        return self.insertions + self.deletions + self.substitutions

    def __add__(self, other):
        return Counts(self.insertions + other.insertions, self.deletions + other.deletions,
                      self.substitutions + other.substitutions)


def distance(reference, predicted):
    """Levenshtein counts. Prefer a diagonal step on ties."""
    row = [Counts(insertions=i) for i in range(len(predicted) + 1)]
    for i, expected in enumerate(reference, 1):
        previous = row
        row = [Counts(deletions=i)]
        for j, actual in enumerate(predicted, 1):
            diagonal = previous[j - 1] + Counts(substitutions=int(expected != actual))
            delete = previous[j] + Counts(deletions=1)
            insert = row[-1] + Counts(insertions=1)
            row.append(min(diagonal, delete, insert, key=lambda step: step.errors))
    return row[-1]


def score(samples):
    counts = Counts()
    units = extras = 0
    for ref, got in samples:
        if not ref:
            extras += len(got)
            continue
        units += len(ref)
        counts += distance([unicodedata.normalize("NFC", x) for x in ref],
                           [unicodedata.normalize("NFC", x) for x in got])
    return dict(asdict(counts), reference_units=units, extra_on_empty=extras,
                error_rate=counts.errors / units if units else None)


def report():
    english = [("Blue sky".split(), "Blue new sky".split()),
               ("City".split(), []), ("Map.".split(), "map.".split()),
               ([], ["Extra"])]
    bangla = [(["শি", "ক্ষা"], ["শি", "ক্ষা", "ক"]),
              (["১", "২", "৩"], ["১", "৩"]),
              (["ঢা", "কা"], ["ঢা", "কি"])]
    return dict(source="scripted", fixture="hand-labelled-1", scorer="edits-1",
                model="scripted-ocr", model_version="fake-1", reader_version="lab-2",
                english_words=score(english), bangla_graphemes=score(bangla),
                tables="unmeasured", live_model_accuracy="unmeasured")


class ScoringTests(unittest.TestCase):
    def test_counts_and_denominators(self):
        output = report()
        for key, units, extras in [("english_words", 4, 1), ("bangla_graphemes", 7, 0)]:
            self.assertEqual(output[key], dict(insertions=1, deletions=1, substitutions=1,
                                               reference_units=units, extra_on_empty=extras,
                                               error_rate=3 / units))
        self.assertEqual(output["source"], "scripted")
        self.assertEqual(output["model_version"], "fake-1")
        self.assertEqual(output["tables"], "unmeasured")
        self.assertEqual(output["live_model_accuracy"], "unmeasured")

    def test_combining_marks_and_empty_references(self):
        self.assertEqual(score([(["কো"], ["কো"])])["error_rate"], 0)
        self.assertIsNone(score([([], ["extra"])])["error_rate"])


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
