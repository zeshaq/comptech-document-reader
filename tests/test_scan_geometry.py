"""Exhaustive tiny rasters and source envelopes, independent of the detector."""
from itertools import combinations
import unittest

from reader.geometry import ScanLimit, ScanMap, upright


class GeometryTests(unittest.TestCase):
    def test_every_rectangle(self):
        for turn in (0, 90, 180, 270):
            for rise in (-1, 0, 1):
                w, h = 17, 2
                sw, sh = (h, w) if turn % 180 else (w, h)
                source = bytes(range(w*h))
                copy = ScanMap(w, h, turn, rise)
                ow, oh, raw = upright(sw, sh, source, turn)
                self.assertEqual((ow, oh), (w, h))
                moved = copy.apply(raw)
                self.assertEqual(sorted(v for v in moved if v != 255), list(source))
                coords = {}
                for i in source:
                    x, y = i%sw, i//sw
                    a, b, side = x, y, sh
                    for j in range(turn//90):
                        a, b = side-1-b, a
                        side = sw if j%2 == 0 else sh
                    # The midpoint is the half-step tie for either sign.
                    shift = int(a >= 8) if rise > 0 else int(a < 8) if rise < 0 else 0
                    coords[a, b+shift] = (x, y)
                    self.assertEqual(moved[(b+shift)*w+a], i)
                for x0, x1 in combinations(range(w+1), 2):
                    for y0, y1 in combinations(range(copy.padded_height+1), 2):
                        rect = [x0, y0, x1, y1]
                        points = [p for (x, y), p in coords.items() if x0 <= x < x1 and y0 <= y < y1]
                        if not points:
                            with self.assertRaisesRegex(ValueError, "Only padding"):
                                copy.original(rect)
                            continue
                        xs, ys = zip(*points)
                        self.assertEqual(copy.original(rect), [min(xs), min(ys), max(xs)+1, max(ys)+1])

    def test_limits_and_invalid_values(self):
        for args in [(1, 1, False, 0), (1, 1, 0.0, 0), (1, 1, 0, False), (0, 12, 0, 0),
                     (1, 2, 0, 1), (15, 2, 0, -1), (16, 2, 0, 2), (False, 1, 0, 0), (16, 2, 45, 0)]:
            with self.assertRaises(ValueError):
                ScanMap(*args)
        for args in [(1, 4097, 0, 0), (16, 4096, 0, 1), (2000, 1000, 90, -1)]:
            with self.assertRaises(ScanLimit):
                ScanMap(*args)
        for args in [(True, 1, b"a", 0), (1, 1, b"a", False), (1, 2, b"a", 0), (1, 1, "a", 0)]:
            with self.assertRaises(ValueError):
                upright(*args)
        single = ScanMap(1, 1, 0, 0)
        self.assertEqual(single.original([0, 0, 1, 1]), [0, 0, 1, 1])
        self.assertEqual(single.apply(b"z"), b"z")
        for invalid in [None, [0, 1, 1], [0, 0, 1, 2], [0, 0, 1, True], [-1, 0, 1, 1], [0, 0, 0, 1]]:
            with self.assertRaises(ValueError):
                single.original(invalid)
        for raster, fill in [(b"", 255), (b"A", -1), ("A", 0), (b"A", True)]:
            with self.assertRaises(ValueError):
                single.apply(raster, fill)

    def test_extreme_slopes_and_multi_pixel_padding(self):
        for rise in (-70, 70):
            page = ScanMap(1001, 3, 0, rise)
            self.assertEqual(max(page.shifts), 70)
            self.assertEqual(min(page.shifts), 0)
            for x, dy in enumerate(page.shifts):
                self.assertEqual(page.original([x, dy, x+1, dy+1]), [x, 0, x+1, 1])
            self.assertEqual(page.original([0, 0, 1001, 73]), [0, 0, 1001, 3])
            self.assertEqual(page.apply(bytes([1])*3003, fill=0).count(1), 3003)
