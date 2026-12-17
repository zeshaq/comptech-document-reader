import unittest

from bench.word_spacing import candidate, compare
from reader import layout


class WordSpacingTests(unittest.TestCase):
    def test_detached_mark_faint_edges_and_reading_order(self):
        width, height = 40, 20
        pixels = bytearray([255])*width*height
        for x0, y0, x1, y1 in ((3, 3, 10, 8), (24, 2, 30, 8), (0, 14, 7, 20)):
            for y in range(y0, y1):
                pixels[y*width+x0:y*width+x1] = bytes(x1-x0)
        pixels[6] = 0
        pixels[4*width+10] = 250
        before = bytes(pixels)
        self.assertEqual(candidate.regions(width, height, pixels),
                         [[3, 0, 11, 8], [24, 2, 30, 8], [0, 14, 7, 20]])
        self.assertEqual(pixels, before)

    def test_gap_beside_connected_ink(self):
        # Three equal gaps. Only the first has narrow strokes on both sides.
        row = b"\x00"*3 + b"\xff"*3
        wide = b"\x00"*18 + b"\xff"*3
        pixels = (row*2 + wide + row)*10
        self.assertEqual(candidate.regions(39, 10, pixels),
                         [[0, 0, 9, 10], [12, 0, 30, 10], [33, 0, 36, 10]])

    def test_uniform_low_contrast_and_size_limits(self):
        for width, height, pixels in ((4096, 488, bytes(4096*488)), (4, 1, bytes([115, 130])*2)):
            self.assertEqual(candidate.regions(width, height, pixels), [])
        for w, h in ((0, 1), (4097, 1), (1, 4097), (4096, 489)):
            with self.assertRaises(ValueError):
                candidate.regions(w, h, bytes(w*h))
        with self.assertRaises(ValueError):
            candidate.regions(3, 2, bytes(5))

    def test_no_partial_results_at_limits(self):
        column = (b"\0" + b"\xff"*5)*layout.MAX_LINES
        self.assertEqual(len(candidate.regions(1, len(column), column)), layout.MAX_LINES)
        self.assertIsNone(candidate.regions(1, len(column)+1, column+b"\0"))
        row = b"\0\xff"*layout.MAX_REGIONS
        self.assertEqual(len(candidate.regions(len(row), 1, row)), layout.MAX_REGIONS)
        self.assertIsNone(candidate.regions(len(row)+1, 1, row+b"\0"))


class SpacingScoreTests(unittest.TestCase):
    def test_word_merge_across_lines_and_distinct_words(self):
        words = [{(0, 0), (1, 0)}, {(0, 4)}, {(1, 4)}, {(5, 4)}]
        boxes = [[0, 0, 1, 5], [1, 0, 2, 5], [5, 4, 6, 5]]
        data = compare.report(compare.scores(words, boxes, 6, 5))
        self.assertEqual((data["merged"], data["merged_words"], data["split"]), (2, 3, 1))
        self.assertEqual((data["pairs"], data["pair_iou"], data["all_word_iou"]), (1, 1, 0.25))

    def test_order_overflow_and_empty_denominators(self):
        words = [{(1, 0)}, {(2, 0)}]
        reversed_boxes = [[2, 0, 3, 1], [1, 0, 2, 1]]
        self.assertEqual(compare.scores(words, reversed_boxes, 3, 1)["unordered"], 1)
        data = compare.report(compare.scores(words, None, 3, 1))
        self.assertEqual((data["overflow"], data["missing"], data["all_word_iou"]), (1, 2, 0))
        self.assertIsNone(data["pair_iou"])
        empty = compare.report(compare.scores([], [], 1, 1))
        self.assertIsNone(empty["all_word_iou"])

    def test_invalid_boxes_or_reference(self):
        for box in ([0, 0, 1, 2], [False, 0, 1, 1], [0, 0, 0, 1], [-1, 0, 1, 1]):
            with self.assertRaises(ValueError):
                compare.scores([], [box], 1, 1)
        for bad in ([set()], [{(1, 1)}, {(1, 1)}], [{(2, 0)}]):
            with self.assertRaises(ValueError):
                compare.scores(bad, [], 2, 2)

    def test_pool_by_word_count_and_keep_misses(self):
        samples = [(g, g, 4, 1, bytes([0, 255, 255, 255]), [{(0, 0)}])
                   for g in ("en", "bn", "mixed")]
        # All three words on this page lack usable contrast.
        faint = ("faint", "bn", 4, 1, bytes([250, 250, 250, 255]),
                 [{(0, 0)}, {(1, 0)}, {(2, 0)}])
        result = compare.compare([*samples, faint])
        for arm in ("current", "candidate"):
            self.assertEqual(result["summary"]["bn"][arm]["all_word_iou"], 0.25)
            self.assertEqual(result["summary"]["all"][arm]["all_word_iou"], 0.5)
            self.assertEqual(result["pages"]["faint"][arm]["missing"], 3)
        for bad in (samples[:2], samples+[samples[0]]):
            with self.assertRaises(ValueError):
                compare.compare(bad)
