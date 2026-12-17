from copy import deepcopy
from importlib.util import find_spec
import sys
import unittest
from unittest.mock import patch

from reader import digit_shapes as shapes, digits

FONTS = find_spec("PIL") and all((shapes.FONT_ROOT / (name+".ttf")).is_file() for name in shapes.FONTS)


def word(text, bounds):
    return dict(text=text, box=dict(bounds=bounds), confidence=0.999, script="Bengali")


def compare(w, h, data, words, *, check=lambda: None, line_text=None):
    text = " ".join(w["text"] for w in words) if line_text is None else line_text
    line = dict(text=text, words=words, confidence=0.999, script="Bengali")
    return digits.compare_page(w, h, data, [line], check)


class DigitTests(unittest.TestCase):
    def test_exact_ranges_only(self):
        for text, script in (("007", "ASCII"), ("০০৭", "Bengali"), ("0০7", "Mixed")):
            self.assertEqual(digits.describe(text), dict(ascii="007", script=script))
        self.assertEqual(digits.describe("০১২৩৪৫৬৭৮৯")["ascii"], "0123456789")
        for text in ("", " ০", "+21", "২.১", "১,০০০", "০-৭", "2৩\n", "0\u200c৭", "۰۱۲", "²", "３４", "O12"):
            self.assertIsNone(digits.describe(text))

    def test_word_index_and_exact_crop_without_mutation_or_script_hint(self):
        words = [word("abc", [0, 0, 1, 1]), word("007", [1, 1, 4, 3])]
        before = deepcopy(words)
        with patch.object(shapes, "compare", return_value=("০৮৭", None)) as match:
            report = compare(5, 4, bytes(range(20)), words)
        self.assertEqual(words, before)
        self.assertEqual(match.call_args.args[:-1], (3, 2, bytes([6, 7, 8, 11, 12, 13]), 3))
        self.assertEqual(report["items"], [dict(
            line_index=0, word_index=1, status="differs", change="value_and_script",
            observed=dict(ascii="007", script="ASCII"), indices=[0, 1, 2],
            candidate=dict(text="০৮৭", ascii="087", script="Bengali"))])

    def test_conflict_in_either_direction(self):
        for line, raw in (("00", "০0"), ("17", "word"), ("B", "8"), ("5 2", "52")):
            report = compare(1, 1, b"\0", [word(raw, [0, 0, 1, 1])], line_text=line)
            self.assertEqual(report["line_conflicts"], [0])
            for item in report["items"]:
                self.assertEqual(item["reason"], "line_conflict")
        lines = [dict(text="9", words=[word("a", [0, 0, 1, 1])])]*80
        report = digits.compare_page(1, 1, b"\0", lines, lambda: None)
        self.assertEqual(report["line_conflicts"], list(range(64)))
        self.assertEqual(report["omitted_conflicts"], 16)

    def test_non_identifiers_and_blank(self):
        readings = ("3A", "AA32", "০.১", "1-2", "2 3", "²", "٢٥٦", "４７", "+55", "2\u200c7")
        words = [word(t, [0, 0, 1, 1]) for t in readings]
        with patch.object(shapes, "compare") as match:
            report = compare(1, 1, b"\0", words)
            match.assert_not_called()
        self.assertEqual([e["reason"] for e in report["items"]], ["unsupported_token"] * len(words))
        for data in (b"\xff\xff", b"\x80\x81", b"\0\x10"):
            result = compare(2, 1, data, [word("০১", [0, 0, 2, 1])])
            self.assertEqual(result["items"][0]["reason"], "low_contrast")

    def test_bound_text_boxes_pixels_and_overlapping_words(self):
        for text, w, h, visits, reason in (
            ("0"*25, 1, 1, 0, "length_limit"), ("5", 1025, 1, 0, "box_limit"),
            ("5", 1, 129, 0, "box_limit"), ("5", 257, 128, 0, "box_limit"),
            ("5", 256, 128, 7, "page_limit"), ("0"*24, 10, 1, 10, "page_limit"),
        ):
            words = [word(text, [0, 0, w, h])]*1600
            with patch.object(shapes, "compare", return_value=(text, None)) as match:
                report = compare(w, h, bytes(w*h), words)
            self.assertEqual(match.call_count, visits)
            self.assertEqual(report["omitted_words"], 1536)
            self.assertEqual([v.get("reason") for v in report["items"]],
                             [None] * visits + [reason] * (64-visits))

    def test_missing_pillow_and_bad_geometry(self):
        with patch.dict(sys.modules, {"PIL": None}):
            report = compare(2, 1, b"\xff\0", [word("02", [0, 0, 2, 1])])
        self.assertEqual(report["items"][0]["reason"], "unavailable")
        for data, box in ((b"\xff", [0, 0, 1, 1]), (b"\xff\0", [0, 0, 3, 1])):
            with self.assertRaises(ValueError):
                compare(2, 1, data, [word("9", box)])

    def test_font_hash_precedes_rendering(self):
        with patch.object(shapes, "FONTS", {"test": "f"*64}), patch.object(
            shapes.Path, "open", unittest.mock.mock_open(read_data=b"wrong")
        ):
            with self.assertRaises(OSError):
                shapes._font_bytes("test")

    def test_cancel_while_waiting_for_another_callers_reference(self):
        checks = 0

        def cancel():
            nonlocal checks
            checks += 1
            if checks == 2:
                raise TimeoutError

        with shapes._BUILD, patch.object(shapes, "_samples") as samples:
            with self.assertRaises(TimeoutError):
                shapes._get_samples("NotoSans-Regular", 20, cancel)
            self.assertTrue(shapes._BUILD.locked())
            samples.assert_not_called()
        self.assertFalse(shapes._BUILD.locked())


@unittest.skipUnless(FONTS, "needs the lab's Pillow and Noto fonts")
class PrintedDigitTests(unittest.TestCase):
    @staticmethod
    def read(printed, raw, name="NotoSansBengali-Regular", size=32, quality=0, check=lambda: None):
        from bench.digits.development import render
        im = render(printed, shapes.FONT_ROOT / (name+".ttf"), size, quality)
        report = compare(*im.size, im.tobytes(), [word(raw, [0, 0, *im.size])], check=check)
        return report["items"][0]

    def test_all_twenty_digits_and_mixed_values(self):
        for name in shapes.FONTS:
            for text in ("0123456789", "০১২৩৪৫৬৭৮৯", "08৪৪8"):
                if not text.isascii() and "Bengali" not in name:
                    continue
                with self.subTest(name=name, text=text):
                    item = self.read(text, text, name)
                    self.assertEqual(item["status"], "agrees", item)
                    self.assertNotIn("candidate", item)

    def test_changes_letters_and_leading_zeroes(self):
        for raw, kind, changes in (
            ("০0৭", "value", [2]), ("003", "script", [0, 2]),
            ("004", "value_and_script", [0, 2]), ("০X৩", "non_digit", [1]),
        ):
            result = self.read("০0৩", raw, quality=85)
            self.assertEqual(result["change"], kind)
            self.assertEqual(result["indices"], changes)
            self.assertEqual(result["candidate"], dict(text="০0৩", ascii="003", script="Mixed"))
            self.assertEqual(result["observed"], digits.describe(raw))

    def test_true_letters_small_and_wrong_lengths_do_not_supply_a_number(self):
        for printed, text, name, size in (
            ("07O21", "07O21", "NotoSans-Bold", 32), ("01S42", "01542", "NotoSerif-Regular", 28),
            ("০০২", "০০২", "NotoSansBengali-Regular", 10),
            ("০1৩৪", "013", "NotoSerifBengali-Regular", 32),
            ("123", "1234", "NotoSerif-Regular", 28),
        ):
            item = self.read(printed, text, name, size)
            self.assertEqual(item["status"], "inconclusive")
            self.assertNotIn("candidate", item)

    def test_overlap_letters_and_ties(self):
        from PIL import Image
        mask = Image.new("L", (12, 20))
        for y in range(20):
            mask.putpixel((y//3, y), 255)
            mask.putpixel((y//3+4, y), 255)
        self.assertEqual(shapes._components(mask, 2), [(0, 0, 7, 20), (4, 0, 11, 20)])
        with patch.object(shapes, "_nearest", return_value=("3", 0.001, 0)):
            self.assertEqual(self.read("3", "3")["reason"], "ambiguous")

    def test_dependency_failure_is_distinct_from_cancelled_work(self):
        with patch.object(shapes, "_samples", side_effect=OSError("private")):
            self.assertEqual(self.read("003", "003")["reason"], "unavailable")
        calls = 0

        def cancel():
            nonlocal calls
            calls += 1
            if calls == 10:
                raise TimeoutError

        with self.assertRaises(TimeoutError):
            self.read("037", "037", check=cancel)
