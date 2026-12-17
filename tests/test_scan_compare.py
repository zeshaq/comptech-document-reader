"""Check reporting on toy pages. Do not load evaluation layouts in the suite."""
import unittest
from unittest.mock import patch

from bench.scans import compare
from reader.geometry import ScanLimit


def examples():
    for group in sorted(compare.GROUPS):
        raw = bytearray([255])*512
        word = {(x, y) for x in range(4, 12) for y in range(5, 12)}
        blank = group == "blank"
        if not blank:
            for x, y in word:
                raw[y*32+x] = 1
        for condition in sorted(compare.CONDITIONS):
            yield dict(group=group, condition=condition, name=group+"-"+condition,
                       source=group, width=32, height=16, angle=0.0, pixels=bytes(raw),
                       words=[] if blank else [word], lines=[] if blank else [0], marks=[])


class ScanComparisonTests(unittest.TestCase):
    def test_paired_sources_and_zero_denominators(self):
        result = compare.run(examples())
        self.assertEqual((result["pages"], result["layouts"]), (24, 4))
        for totals in result["overall"].values():
            self.assertEqual((totals["blank_pages"], totals["words"], totals["pairs"]), (6, 18, 18))
        for stats in result["paired"].values():
            self.assertEqual(stats["pairs"], dict(better=0, tied=3, worse=0))
            self.assertEqual(sum(stats["mark_both"].values()), 0)
        for method in result["group"]["blank"].values():
            self.assertIsNone(method["pair_iou"])
        for conditions in result["condition"].values():
            self.assertEqual(conditions["current"]["pages"], 4)

    def test_reject_missing_repeated_or_mismatched_variations(self):
        first, *others = examples()
        for invalid in [[], others, [first, *others, first], [first, dict(first, name="new")],
                        [dict(first, group="unknown")], [dict(first, condition="unknown")],
                        [dict(first, angle=float("nan"))], [dict(first, name="")],
                        [first, dict(others[0], lines=[1])]]:
            with self.assertRaises(ValueError):
                compare.run(invalid)

    def test_failed_plan_never_counts_as_a_partial_detection(self):
        with patch.object(compare.scan, "prepare", side_effect=ScanLimit("raster")):
            result = compare.run(examples())
        counts = result["overall"]["scan"]
        self.assertEqual(counts["overflow"], 24)
        self.assertEqual(counts["blank_overflow"], 6)
        self.assertEqual(counts["missed_words"], 18)
        self.assertEqual(counts["all_word_iou"], 0)
        self.assertEqual(result["paired"]["current"]["pairs"]["worse"], 3)
        for page in result["details"]:
            self.assertEqual(page["scan"]["reason"], "raster")
            self.assertNotIn("copy_sha256", page["scan"])

    def test_method_arguments_are_pixels_only(self):
        page = next(row for row in examples() if row["group"] == "mixed")
        with patch.object(compare, "methods", wraps=compare.methods) as called:
            detail, _ = compare.page_result(page)
        called.assert_called_once_with(32, 16, page["pixels"])
        self.assertEqual(detail["current"]["copy_sha256"], detail["dark"]["copy_sha256"])
