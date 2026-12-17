import unittest

from bench.line_pages.word_regions import measure


class RegionMeasurementTests(unittest.TestCase):
    def test_equal_counts_can_hide_a_merge_and_a_split(self):
        words = [{(1, 1)}, {(3, 1)}, {(5, 1), (6, 1)}]
        regions = [[1, 1, 4, 2], [5, 1, 6, 2], [6, 1, 7, 2]]
        stats, overlaps = measure(words, regions)
        self.assertEqual(stats, dict(words=3, regions=3, pairs=0, missing=0, empty=0,
                                     merged=1, split=1, fewer=0, more=0))
        self.assertEqual(overlaps, [])

    def test_hollow_letters_and_excluded_edges(self):
        words = [{(0, 0), (1, 1), (2, 2)}, {(3, 2)}]
        # First box intersects the letter's bounding rectangle, but no ink.
        # The second contains only the last pixel of the first word.
        stats, overlaps = measure(words, [[0, 1, 1, 2], [2, 2, 3, 3]])
        self.assertEqual(stats["empty"], 1)
        self.assertEqual(stats["missing"], 1)
        self.assertEqual(stats["pairs"], 1)
        self.assertEqual(overlaps, [1/9])

    def test_split_and_merged_word_is_never_a_unique_pair(self):
        words = [{(0, 1), (1, 1)}, {(2, 1)}, {(3, 1)}]
        stats, overlaps = measure(words, [[0, 1, 1, 2], [1, 1, 3, 2],
                                          [3, 1, 4, 2], [4, 1, 5, 2]])
        self.assertEqual(stats["more"], 1)
        self.assertEqual(stats["split"], 1)
        self.assertEqual(stats["merged"], 1)
        self.assertEqual(stats["pairs"], 1)
        self.assertEqual(overlaps, [1])
        stats, overlaps = measure(words, [])
        self.assertEqual(stats["fewer"], 1)
        self.assertEqual(stats["missing"], 3)
        self.assertEqual(overlaps, [])
