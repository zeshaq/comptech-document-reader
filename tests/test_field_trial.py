"""Small invented controls only. No reader-fields43 files or prediction calls."""
import base64
from collections import Counter
from hashlib import sha256
from importlib.util import find_spec
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bench.fields import score, stage
from reader import png

IMAGES = find_spec("PIL") and os.name == "posix" and Path("/usr/share/fonts/truetype/noto").is_dir()
if IMAGES:
    from PIL import features
    IMAGES = features.check("raqm")
    from bench.fields import forms


def prediction(text, l=0, r=10, probability=.99):
    return dict(text=text, score=probability, box=[l, 0, r, 10])


class FieldScoreTests(unittest.TestCase):
    def test_ink_segments_and_dark_edges(self):
        data = bytes([0, 255, 255, 255, 255, 255, 255,
                      255, 128, 255, 255, 255, 16, 0])
        cols = score.measured(7, data)
        self.assertEqual(cols, [(0, 0, 1), (5, 1, 2), (6, 1, 2)])
        full = [[0, 0, 7, 2]]
        two = [[0, 0, 1, 1], [5, 1, 7, 2]]
        score.check_positions(cols, full, "field")
        score.check_positions(cols, full, "standard")
        score.check_positions(cols, two, "standard")
        for mode, boxes in (("field", two), ("standard", []), ("standard", two[:1]),
                            ("standard", two[::-1]), ("field", [[0, 0, 6, 2]]),
                            ("standard", [[0, 0, 6, 2], [6, 1, 7, 2]])):
            with self.assertRaises(ValueError):
                score.check_positions(cols, boxes, mode)
        self.assertFalse(score.measured(2, bytes([233, 249, 233, 250])))
        for mode in score.MODES:
            score.check_positions([], [], mode)
            with self.assertRaises(ValueError):
                score.check_positions([], full, mode)

    def test_positive_gain_and_same_box_harm(self):
        target = [prediction("0৪13")]
        split = [prediction("0", 0, 2), prediction("৪13", 3, 10)]
        result = score.paired(target, split, target)
        for key in ("standard_split", "field_located", "field_exact", "field_value", "gains", "recovered_splits"):
            self.assertEqual(result[key], 1, key)
        self.assertFalse(result["standard_exact"] or result["standard_high"] or result["losses"])
        result = score.paired(target, target, [prediction("0413", probability=1.)])
        for key in ("losses", "identical_box", "text_changed", "score_changed", "field_value", "field_high_wrong"):
            self.assertEqual(result[key], 1, key)
        self.assertFalse(result["field_digit_string"] or result["field_exact"])

    def test_missing_wrong_position_non_digit_and_unicode(self):
        truth = prediction("০০7")
        self.assertTrue(score.whole(truth, [])["omitted"])
        self.assertTrue(score.whole(truth, [prediction("", 0, 5)])["wrong_text"])
        self.assertTrue(score.whole(truth, [prediction("০০7", 0, 4)])["misplaced"])
        self.assertFalse(score.whole(truth, [prediction("07")])["value"])
        val = score.whole(prediction("01.31"), [prediction("0131")])
        self.assertFalse(val["exact"])
        self.assertTrue(val["value"] and val["digit_string"])
        self.assertTrue(score.whole(prediction("Ą32"), [prediction("A\u032832")])["exact"])

    def test_wrong_zone_and_empty_controls(self):
        both = [prediction("81", 0, 4), prediction("০৩", 6, 10)]
        counts = score.paired(both, both, [prediction("81০৩")])
        self.assertTrue(counts["standard_exact"] and counts["field_merged"])
        self.assertFalse(counts["field_exact"] or counts["field_located"] or counts["gains"])
        self.assertFalse(score.observation(both, both[::-1])["exact"])
        blank = score.paired([], [prediction("")], [])
        self.assertTrue(blank["standard_false_region"])
        self.assertFalse(blank["standard_false_text"] or blank["field_false_region"])

    def test_width_limit_and_ctc_repeats(self):
        self.assertEqual(score.frames([0, 0, 248, 28]), (False, 64))
        self.assertEqual(score.frames([0, 0, 249, 28]), (True, 64))
        self.assertEqual(score.frames([0, 0, 245, 28]), (False, 64))
        self.assertEqual(score.frames([0, 0, 244, 28]), (False, 63))
        narrow = prediction("8888", r=3)
        self.assertTrue(score.whole(narrow, [narrow])["frames_short"])

    def test_malformed_observer_row_and_binding(self):
        meta = dict(id="fixture", width=10, height=10)
        for changes in (dict(box=[0, 0, 11, 10]), dict(box=[0, 0, True, 10]), dict(score=True),
                        dict(score=1.01), dict(extra=1), dict(text=3)):
            row = dict(meta, words=[dict(prediction("17"), **changes)])
            with self.assertRaises(ValueError):
                score.tally(meta, json.dumps(row), Counter())
        row = dict(meta, words=[prediction("17")])
        with self.assertRaises(ValueError):
            score.tally(meta, json.dumps(dict(row, id="other")), Counter())
        self.assertEqual(score.tally(meta, json.dumps(row), Counter()), row["words"])

    def test_private_stage_no_overwrite_or_silent_edits(self):
        files = {"summary.json": b"test", "manifest.jsonl": b"example", "inputs/manifest.jsonl": b"anonymous"}
        with TemporaryDirectory() as tmp:
            stage_path = Path(tmp)/"test"
            original = os.umask(0o077)
            try:
                stage.publish(stage_path, files)
            finally:
                os.umask(original)
            stage.verify(stage_path, files)
            with self.assertRaises(FileExistsError):
                stage.publish(stage_path, files)
            (stage_path/"inputs"/"extra").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                stage.verify(stage_path, files)
            (stage_path/"inputs"/"extra").unlink()
            (stage_path/"manifest.jsonl").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                stage.verify(stage_path, files)


@unittest.skipUnless(IMAGES, "needs Linux lab fonts, Pillow and RAQM")
class FieldLayoutTests(unittest.TestCase):
    def test_pairing_keeps_punctuation_and_values(self):
        self.assertEqual([forms.spell("B-01,57", s) for s in forms.SCRIPTS],
                         ["B-01,57", "B-০১,৫৭", "B-0১,5৭", "B-০1,৫7"])
        self.assertEqual(len({forms.key(forms.spell("B-01,57", s)) for s in forms.SCRIPTS}), 1)
        self.assertNotEqual(forms.key("01"), forms.key("1"))
        for i in (-1, 8, True):
            with self.assertRaises(ValueError):
                forms.rectangle(i)
        with self.assertRaises(ValueError):
            forms.lift([0, 0, 481, 96], forms.rectangle(1))

    def test_fresh_crops_hide_truth_and_map_ink(self):
        fields = [forms.Field(900+i, "pilot", forms.STYLES[3*i], script, gap,
                              (forms.spell("09,83,216", script),))
                  for i, script in enumerate(forms.SCRIPTS) for gap in (0, 3)]
        sheet, _ = forms.sheet(fields)
        rows = list(forms.crops(fields))
        self.assertEqual(len({row[0]["id"] for row in rows}), 16)
        for i, (meta, record, data) in enumerate(rows):
            self.assertEqual(meta.keys(), {"id", "img", "width", "height", "image_sha256"})
            self.assertEqual(meta["id"], sha256(data).hexdigest())
            self.assertEqual(record["zone"], forms.rectangle(i%8))
            w, h, pixels = png.decode(base64.b64encode(data).decode())
            self.assertEqual((w, h), (480, 96))
            if i < 8:
                self.assertEqual(pixels, sheet.crop(record["zone"]).tobytes())
            x, y = 240, 80+120*(i%8)
            ref, = record["words"]
            l, t, r, b = ref["box"]
            self.assertEqual(ref["page_box"], [l+x, t+y, r+x, b+y])
            foreground = score.measured(w, pixels)
            extent = [foreground[0][0], min(c[1] for c in foreground),
                      foreground[-1][0]+1, max(c[2] for c in foreground)]
            self.assertTrue(score.located(ref["box"], extent))
