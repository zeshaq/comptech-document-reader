"""Independent fixtures for the ten-run aggregate scorer. No staged data needed."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bench.digits import numerals as study

BOX = [0, 0, 16, 18]


def example(raw, *, after=None, state="agrees", score=.99, expected="০08", box=BOX):
    return study.observe(dict(text=expected, box=BOX), [dict(text=raw, box=box, score=score)],
                         [("differs" if after else state, None, after)])


class NumeralReplayTests(unittest.TestCase):
    def test_pin_integrity_and_file_cap(self):
        for pin in (study.LOCK, study.SCORES, study.PROBE, study.INPUT, study.LABELS, study.BOXES):
            self.assertRegex(pin, "^[0-9a-f]{64}$")
        self.assertEqual(len(set(study.TAGS)), 10)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"manifest"
            blob = bytes(study.MIB + 1)
            path.write_bytes(blob)
            pin = sha256(blob).hexdigest()
            self.assertEqual(study.read(path, pin, 2*study.MIB), blob)
            with self.assertRaises(ValueError):
                study.read(path, pin)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                study.read(path, pin, 2*study.MIB)

    def test_single_box_inclusive_half_overlap_and_empty(self):
        match = example("০08", box=[0, 0, 8, 18])
        self.assertTrue(match["exact"] and match["located"] and match["high"])
        missed = example("০08", box=[0, 0, 7, 18])
        self.assertTrue(missed["misplaced"])
        self.assertFalse(missed["located"] or missed["exact"] or missed["high"])
        missing = study.observe(dict(text="৪৫৬", box=BOX), [], [])
        self.assertTrue(missing["omitted"])
        self.assertFalse(missing["located"] or missing["misplaced"] or missing["split"])
        empty = example("", state="unselected")
        self.assertTrue(empty["located"] and empty["located_unselected"] and not empty["exact"])

    def test_fragments_never_credit_a_whole_reading(self):
        ref = dict(text="018", box=BOX)
        words = [dict(text="০", box=[0, 0, 7, 18]), dict(text="18", box=[7, 0, 16, 18])]
        decisions = [("differs", None, "0"), ("agrees", None, None)]
        row = study.observe(ref, words, decisions)
        self.assertTrue(row["split"])
        for key in ("exact", "located", "high", "useful", "value", "digit_string", "located_differs"):
            self.assertFalse(row[key])
        self.assertEqual(row["fragment_words"], 2)
        self.assertEqual((row["fragment_differs"], row["fragment_with_suggestion"]), (1, 1))
        self.assertEqual(row["fragment_agrees"], 1)
        with self.assertRaises(ValueError):
            study.observe(ref, words, decisions[:1])

    def test_value_and_script_distinct_from_full_answer(self):
        script = example("008", after="০08")
        self.assertTrue(script["script_only"] and script["useful"] and script["digit_string_help"])
        self.assertTrue(script["leading"] and script["high_wrong"] and script["high_useful"])
        self.assertFalse(script["high_value_error"] or script["value_help"])
        dropped = example("08", score=0.989, state="inconclusive")
        self.assertFalse(dropped["value"] or dropped["high"] or dropped["useful"])
        self.assertTrue(dropped["located_inconclusive"])
        punct = example("০08", expected="০.08")
        self.assertTrue(punct["punctuation_or_letters"] and punct["false_agreement"])
        self.assertFalse(punct["pure"] or punct["located_pure"] or punct["exact"])
        letters = example("027", expected="A07", after="007")
        self.assertTrue(letters["formatted_suggestion"] and letters["different_wrong"])
        self.assertFalse(letters["useful"])

    def test_all_suggestion_outcomes_and_nfc(self):
        totals = Counter()
        for item in (example("০08", after="০06"), example("009", after="০08"), example("006", after="007")):
            totals.update(item)
        for key in ("useful", "regression", "different_wrong", "value_harm", "value_help"):
            self.assertEqual(totals[key], 1, key)
        self.assertEqual(totals["located_differs"], 3)
        self.assertTrue(example("A\u030100", expected="Á00")["exact"])

    def test_word_selection_including_caps_and_no_metadata(self):
        entries = [("A", BOX), ("2/3", BOX)] + [("12", BOX)]*64
        before = deepcopy(entries)
        outcomes = study.outcomes(16, 18, bytes(16*18), entries)
        self.assertEqual(before, entries)
        self.assertEqual(outcomes[0][0], "unselected")
        self.assertEqual(outcomes[1][:2], ("inconclusive", "unsupported_token"))
        self.assertEqual(outcomes[2][:2], ("inconclusive", "low_contrast"))
        self.assertEqual(outcomes[-1][0], "limited")
        self.assertEqual(study.outcomes(16, 18, bytes(16*18), ()), ())
        with patch.object(study.digits.shapes, "compare", return_value=(None, "unavailable")):
            with self.assertRaises(ValueError):
                study.outcomes(16, 18, bytes(16*18), entries)

    @unittest.skipUnless(find_spec("PIL"), "needs Pillow")
    def test_filtered_greyscale_pixels_and_colour_rejection(self):
        from PIL import Image
        from trials.formats.samples import save
        with TemporaryDirectory() as tmp:
            img = Image.frombytes("L", (16, 8), bytes(range(128)))
            for mode in ("L", "RGB"):
                blob = save(img.convert(mode), "PNG")
                key = sha256(blob).hexdigest()
                path = Path(tmp)/(key+".png")
                path.write_bytes(blob)
                meta = dict(img=path.name, id=key, image_sha256=key, width=16, height=8)
                if mode == "L":
                    self.assertEqual(study.image(path.parent, meta), bytes(range(128)))
                else:
                    with self.assertRaises(ValueError):
                        study.image(path.parent, meta)
                with self.assertRaises(ValueError):
                    study.image(path.parent, dict(meta, width=17))
