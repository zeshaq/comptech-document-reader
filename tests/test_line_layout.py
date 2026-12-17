import unittest

from bench.line_pages import check
from reader import layout, png


class LineLayoutTests(unittest.TestCase):
    def test_frozen_pages(self):
        counts = {name: check.check_page(name, ref, data) for name, ref, data in check.pages()}
        self.assertEqual(len(counts), 6)
        self.assertEqual(sum(counts.values()), 28)

    def test_padding_clipped_at_edges_and_midpoint(self):
        # A detached mark with four blank rows, then separate lines with
        # five and 29 blank rows. First and last pixels touch the page edge.
        rows = bytes(0 if y in (0, 5, 6, 12, 13, 43) else 255 for y in range(44))
        bands = layout.line_bands(1, 44, rows)
        self.assertEqual(bands, [(0, 9), (9, 24), (33, 44)])
        for top, bottom in bands:
            encoded = layout.line_png(1, rows, top, bottom)
            self.assertEqual(png.decode(encoded), (1, bottom-top, rows[top:bottom]))

    def test_blank_and_low_contrast(self):
        for pixels in (bytes(320), bytes([255])*320, bytes([111, 126])*160):
            self.assertEqual(layout.line_bands(16, 20, pixels), [])

    def test_line_limit_and_word_overflow_are_independent(self):
        row = bytes([0, 255, 255, 255])*600
        block = row + bytes([255])*2400*5
        for count in (32, 33):
            page, pixels = layout.prepare_with_pixels(2400, count*6, block*count)
            self.assertIsNone(page["regions"])
            bands = layout.line_bands(2400, count*6, pixels)
            if count == 32:
                self.assertEqual(len(bands), 32)
            else:
                self.assertIsNone(bands)

    def test_every_rectangle_round_trips(self):
        # Read unique pixel labels rather than repeating the transform formulas.
        src = bytes(range(15))
        for angle in (0, 90, 180, 270):
            page, pixels = layout.prepare_with_pixels(5, 3, src, angle)
            w, h = page["width"], page["height"]
            for top in range(h):
                for bottom in range(top+1, h+1):
                    for left in range(w):
                        for right in range(left+1, w+1):
                            box = [left, top, right, bottom]
                            x0, y0, x1, y1 = layout.original_bounds(box, w, h, angle)
                            actual = sorted(src[y*5+x] for y in range(y0,y1) for x in range(x0,x1))
                            expected = sorted(pixels[y*w+x] for y in range(top,bottom) for x in range(left,right))
                            self.assertEqual(actual, expected, (box, angle))
