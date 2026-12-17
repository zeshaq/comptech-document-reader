"""Hand-counted examples for ink pairing, crop order and detached marks."""
from collections import Counter
import unittest

from bench.scans import score
from reader.geometry import ScanMap


def example(words, lines, marks=()):
    return dict(width=31, height=8, pixels=bytes(248), group="en" if words else "blank",
                words=words, lines=lines, marks=marks)


class ScanScoreTests(unittest.TestCase):
    def setUp(self):
        self.geom = ScanMap(31, 8, 0, 0)
        self.page = example([{(1, 0), (1, 2), (2, 2)}, {(11, 1)}, {(1, 7)}], [0, 0, 1],
                            [(0, {(1, 0)}), (1, {(11, 1)})])
        self.boxes = [[1, 0, 3, 3], [11, 1, 12, 2], [1, 7, 2, 8]]
        self.bands = [(0, 3), (7, 8)]

    def test_blank_crop_and_inverted_lines(self):
        bands = [(0, 3), (3, 5), (7, 8)]
        counts = score.measure(self.page, self.geom, self.boxes, bands)
        self.assertEqual((counts["complete_lines"], counts["mark_both"]), (2, 2))
        self.assertEqual((counts["empty_crops"], counts["extra_crops"]), (1, 1))
        self.assertEqual(score.report(counts)["all_word_iou"], 1)
        counts = score.measure(self.page, self.geom, self.boxes[::-1], bands[::-1])
        self.assertEqual((counts["complete_lines"], counts["mark_both"]), (0, 0))
        self.assertEqual((counts["unordered_word_pages"], counts["unordered_line_pages"]), (1, 1))
        self.assertEqual((counts["pairs"], counts["mark_word"]), (3, 2))

    def test_inversion_also_counts_when_a_line_is_incomplete(self):
        page = example([{(1, 0), (1, 1)}, {(1, 7)}], [0, 1], [(1, {(1, 7)})])
        counts = score.measure(page, self.geom, [], [(7, 8), (0, 1)])
        self.assertEqual(counts["unordered_line_pages"], 1)
        self.assertEqual(counts["complete_lines"], 0)
        self.assertEqual(counts["mark_line"], 0)

    def test_partial_word_and_missing_mark(self):
        self.boxes[0][1] = 2
        counts = score.measure(self.page, self.geom, self.boxes, self.bands)
        self.assertEqual(counts["pairs"], 3)
        self.assertEqual(counts["complete_words"], 2)
        self.assertEqual(counts["mark_word"], 1)
        self.assertEqual(counts["mark_line"], 2)
        self.assertEqual(counts["mark_both"], 1)
        self.assertAlmostEqual(counts["iou_sum"], 2+1/3)
        counts = score.measure(self.page, self.geom, self.boxes, [(1, 4), (5, 8)])
        self.assertEqual((counts["complete_lines"], counts["mark_line"]), (1, 0))
        self.assertEqual(score.report(counts)["mark_both_rate"], 0)

    def test_splits_merges_whole_and_partial_misses(self):
        regions = [[1, 0, 2, 1], [1, 1, 14, 4], [19, 0, 24, 1]]
        counts = score.measure(self.page, self.geom, regions, [(0, 1), (1, 8)])
        for name, value in [("pairs", 0), ("missed_words", 1), ("split_words", 1),
                            ("merged_words", 2), ("merged_regions", 1), ("empty_regions", 1),
                            ("merged_lines", 2), ("split_lines", 1), ("merged_crops", 1),
                            ("mark_both", 0), ("complete_lines", 0)]:
            self.assertEqual(counts[name], value, name)
        self.assertIsNone(score.report(counts)["pair_iou"])
        self.assertEqual(score.report(counts)["all_word_iou"], 0)

    def test_inverse_envelope_is_not_membership(self):
        # The two words lie within one inverse envelope. Only one hits
        # the region on the reading copy, the other is below its last row.
        page = example([{(0, 2)}, {(30, 2)}], [0, 0], [(1, {(30, 2)})])
        for rise in (-2, 2):
            geom = ScanMap(31, 8, 0, rise)
            rect = [0, 2, 31, 3]
            self.assertEqual(geom.original(rect), [0, 0, 31, 3])
            counts = score.measure(page, geom, [rect], [(2, 5)])
            self.assertEqual((counts["pairs"], counts["merged_regions"]), (1, 0))
            self.assertEqual(counts["mark_both"], int(rise == -2))
            self.assertAlmostEqual(counts["iou_sum"], 1/93)

    def test_blanks_overflow_and_weighted_totals(self):
        blank = score.measure(example([], []), self.geom, self.boxes, [])
        self.assertEqual((blank["blank_pages"], blank["blank_detected"]), (1, 1))
        self.assertIsNone(score.report(blank)["mark_both_rate"])
        refused = score.measure(example([], []), self.geom, None, self.bands)
        self.assertEqual((refused["blank_detected"], refused["blank_overflow"]), (0, 1))
        for boxes, bands in [(None, self.bands), (self.boxes, None)]:
            counts = score.measure(self.page, self.geom, boxes, bands)
            self.assertEqual((counts["overflow"], counts["missed_words"], counts["marks"]), (1, 3, 2))
            self.assertEqual((counts["crops"], counts["regions"]), (0, 0))
        pooled = Counter()
        pooled.update(counts)
        pooled.update(blank)
        pooled.update(score.measure(example([{(2, 3)}], [0]), self.geom, [[2, 3, 3, 4]], [(0, 8)]))
        report = score.report(pooled)
        self.assertEqual((report["all_word_iou"], report["pair_iou"]), (0.25, 1))
        self.assertEqual(report["line_rate"], 0.333333)

    def test_invalid_inputs(self):
        for page in [example([set()], [0]), example([{(0, 1)}, {(0, 1)}], [0, 1]),
                     example([{(1, 0)}], [0], [(0, {(True, False)})]),
                     example([{(0, 1)}], [1]), example([{(-1, 0)}], [0]),
                     example([{(1, 2)}], [0], [(0, {(1, 3)})]),
                     example([{(1, 2)}], [0], [(0, {(1, 2)}), (0, {(1, 2)})])]:
            with self.assertRaises(ValueError):
                score.validate(page)
        for boxes, bands in [(self.boxes*2, []), ([], self.bands*2), ([], [(False, 8)]),
                             (self.boxes*342, []), ([], self.bands*17)]:
            with self.assertRaises(ValueError):
                score.measure(self.page, self.geom, boxes, bands)
        with self.assertRaisesRegex(ValueError, "Only padding"):
            score.measure(self.page, ScanMap(31, 8, 0, 1), [[29, 0, 31, 1]], [(0, 2)])
