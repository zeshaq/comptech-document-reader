import json
import unittest

from bench import evaluate
from bench.line_pages import score


def prediction(key, digest, text):
    return dict(id=key, image_sha256=digest, raw_hyp=text, hyp="ignored normalisation",
                engine="lab", revision="v1", truncated=False)


def encoded(rows):
    return b"\n".join(json.dumps(row).encode() for row in rows)


@unittest.skipUnless(evaluate.SOURCE.is_dir(), "Requires the local Bengali AI Git pin")
class LineScoreTests(unittest.TestCase):
    def test_missing_pages_and_exact_lines(self):
        refs, hashes = score.inputs()
        rows = [prediction(f"{key}-{i}", hashes[f"{key}-{i}"], text)
                for key, lines in refs.items() for i, text in enumerate(lines)]
        report = score.score(encoded(reversed(rows)))
        self.assertEqual(report["missing"], sorted(refs))
        for metric, total in (("english_words", 46), ("bangla_graphemes", 116), ("mixed_lines", 10)):
            self.assertEqual(report["pages"][metric], dict(edits=total, reference_units=total))
            self.assertEqual(report["crops"][metric], dict(edits=0, reference_units=total))
        self.assertEqual(report["crops"]["exact_mixed_pages"], 2)

    def test_keep_digits_order_blanks_and_extras(self):
        refs, hashes = score.inputs()
        rows = [prediction(k, hashes[k], "\n".join(lines)) for k, lines in refs.items()]
        for row in rows:
            if row["id"] == "mixed-birds":
                row["raw_hyp"] = row["raw_hyp"].replace("২১", "21")
            if row["id"] == "mixed-club":
                row["raw_hyp"] += "\nextra"
            if row["id"] == "bn-faded":
                row.update(raw_hyp="  ", truncated=True)
        report = score.score(encoded(rows))
        self.assertEqual(report["pages"]["mixed_lines"]["edits"], 2)
        self.assertEqual(report["pages"]["exact_mixed_pages"], 0)
        self.assertEqual(report["blank"], ["bn-faded"])
        self.assertEqual(report["truncated"], ["bn-faded"])
        self.assertGreater(report["pages"]["bangla_graphemes"]["edits"], 0)

    def test_reject_mixed_or_untraceable_predictions(self):
        refs, hashes = score.inputs()
        first, second = [prediction(k, hashes[k], "") for k in list(refs)[:2]]
        for bad in [first, dict(second, id="unknown"), dict(second, image_sha256="wrong"),
                    dict(second, revision="v2"), dict(second, raw_hyp=None)]:
            with self.assertRaises(ValueError):
                score.score(encoded([first, bad]))
