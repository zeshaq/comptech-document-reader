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
