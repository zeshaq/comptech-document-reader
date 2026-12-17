import unittest

from reader import layout, png


class LayoutTests(unittest.TestCase):
    def test_uniform_and_nearly_uniform(self):
        for data in (bytes(400), bytes([255])*400, bytes([110, 115])*200):
            page = layout.prepare(20, 20, data)
            self.assertEqual(page["regions"], [])
            self.assertEqual(png.decode(page["image_base64"])[2], data)

    def test_grid_and_detached_mark(self):
        data = bytearray([255])*10000
        for y in (0, 50, 99):
            data[100*y:100*y+100] = bytes(100)
        for x in (0, 50, 99):
            data[x::100] = bytes(100)
        data[1011] = 0
        for y in range(14, 25):
            for x in (10, 65):
                data[100*y+x:100*y+x+9] = bytes(9)
        page = layout.prepare(100, 100, bytes(data))
        self.assertEqual(page["regions"], [[10, 10, 19, 25], [65, 14, 74, 25]])
        self.assertEqual(png.decode(page["image_base64"])[2], data)

    def test_region_overflow_is_explicit(self):
        stripes = (bytes([0, 255, 255, 255])*600 + bytes([255])*2400*5)*2
        self.assertIsNone(layout.prepare(2400, 12, stripes)["regions"])

    def test_turns_preserve_every_pixel(self):
        pixels = bytes([0, 51, 102, 153, 204, 255])
        for angle, order in [(90, [3, 0, 4, 1, 5, 2]), (180, [5, 4, 3, 2, 1, 0]),
                             (270, [2, 5, 1, 4, 0, 3])]:
            page = layout.prepare(3, 2, pixels, angle)
            w, h, actual = png.decode(page["image_base64"])
            self.assertEqual((w, h), (3, 2) if angle == 180 else (2, 3))
            self.assertEqual(actual, bytes(pixels[i] for i in order))

    def test_overlap_keeps_low_scores_and_input_order(self):
        a, b = [0, 0, 8, 8], [8, 0, 16, 8]
        result = layout.compare([a, b], [b, [0, 0, 2, 8], a])
        self.assertEqual(result["words"], [
            dict(word=0, region=1, overlap=1, runner_up=0),
            dict(word=1, region=0, overlap=0.25, runner_up=0),
            dict(word=2, region=0, overlap=1, runner_up=0)])

    def test_equal_candidates_and_absent_regions(self):
        a, b, both = [0, 0, 8, 8], [8, 0, 16, 8], [0, 0, 16, 8]
        self.assertEqual(layout.compare([a, b], [both])["words"],
                         [dict(word=0, region=None, overlap=0.5, runner_up=0.5)])
        for regions in ([], [b]):
            self.assertEqual(layout.compare(regions, [a])["words"],
                             [dict(word=0, region=None, overlap=0, runner_up=0)])

    def test_unavailable_comparison_is_distinct_from_zero_overlap(self):
        a = [0, 0, 8, 8]
        self.assertEqual(layout.compare(None, [a]), {"status": "unavailable"})
        self.assertEqual(layout.compare([a]*501, [a]*500), {"status": "unavailable"})
