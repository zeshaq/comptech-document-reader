"""Synthetic scan preparation tests using no fonts, files or remote services."""
import base64
from random import Random
import unittest
from unittest.mock import patch

from reader import png, scan
from reader.geometry import ScanLimit, ScanMap, upright


def sloped(rise):
    w, h = 321, 120
    source = bytearray([236])*(w*h)
    geom = ScanMap(w, h, 0, rise)
    for y in (30, 70, 109):
        for x in range(10, w-10):
            if x%75 >= 55:
                continue
            i = (y-geom.shifts[x])*w+x
            source[i:i+5*w:w] = bytes([36])*5
    return w, h, bytes(source)


class ScanTests(unittest.TestCase):
    def test_known_slopes_and_quarter_turns(self):
        for rise in (-21, -8, 0, 10, 22):
            w, h, pixels = sloped(rise)
            for turn in (0, 90, 180, 270):
                data = upright(w, h, pixels, (-turn)%360)
                prep = scan.prepare(*data, turn)
                self.assertEqual(prep.geometry, ScanMap(w, h, turn, rise))
                self.assertEqual(len(prep.bands), 3)
                self.assertEqual(len(prep.regions), 15)
                self.assertEqual(prep.regions[0], [10, 30, 55, 35])
                self.assertEqual(png.decode(prep.image_base64), (w, h+abs(rise), prep.pixels))
                self.assertLessEqual(len(base64.b64decode(prep.image_base64)), png.MAX_COPY_BYTES)

    def test_quiet_and_noisy_blanks(self):
        w, h = 211, 119
        for raster in (bytes(w*h), bytes([134, 149])*(w*h//2) + b"\x86",
                       bytes(140+x//4+y//9 for y in range(h) for x in range(w))):
            self.assertEqual(len(raster), w*h)
            copy = scan.prepare(w, h, raster)
            self.assertEqual((copy.geometry.rise, copy.bands, copy.regions), (0, [], []))
            self.assertEqual(copy.pixels, raster)
        dots = bytearray([238])*(w*h)
        for y in range(0, h, 11):
            for x in range(0, w, 7):
                dots[y*w+x] = 0
        prep = scan.prepare(w, h, bytes(dots))
        self.assertEqual((prep.bands, prep.regions), ([], []))
        with self.assertRaisesRegex(ScanLimit, "foreground"):
            scan.prepare(w, h, Random(42).randbytes(w*h))

    def test_separate_masks_keep_the_greyscale_copy(self):
        w, h = 134, 64
        raw = bytearray([201])*(w*h)
        for y in range(21, 49):
            raw[y*w+14:y*w+42] = bytes([7])*28
            raw[y*w+83:y*w+89] = bytes([149])*6
        for y in range(15, 18):
            raw[y*w+84:y*w+87] = bytes([173])*3
        raw[5*w+121] = 1
        result = scan.prepare(w, h, bytes(raw))
        self.assertEqual(result.geometry.rise, 0)
        self.assertEqual(result.regions, [[14, 21, 42, 49], [83, 15, 89, 49]])
        self.assertEqual(len(result.bands), 1)
        self.assertLess(result.pixels[5*w+121], 30)  # speck still in copy
        self.assertLess(result.pixels[33*w+30], 80)  # solid stroke interior
        self.assertLess(result.pixels[16*w+85], 235)  # faint mark
        self.assertGreater(result.pixels[16*w+85], result.pixels[33*w+85])

    def test_faint_broad_stroke_is_not_paper(self):
        for grey in (223, 239):
            w = h = 96
            raw = bytearray([255])*(w*h)
            for y in range(24, 72):
                raw[y*w+24:y*w+72] = bytes([grey])*48
            result = scan.prepare(w, h, bytes(raw))
            self.assertEqual(result.regions, [[24, 24, 72, 72]])
            self.assertEqual(len(result.bands), 1)
            self.assertLess(result.pixels[48*w+48], grey)
        with self.assertRaisesRegex(ScanLimit, "foreground"):
            scan.prepare(2, 2, bytes([0, 0, 0, 255]))

    def test_refuse_overflows_before_encoding(self):
        for count in (32, 33):
            w, h = 72, count*12
            line = bytes([255])*6 + bytes([0])*32 + bytes([255])*(w-38)
            raw = (line*3 + bytes([255])*w*9)*count
            if count == 32:
                self.assertEqual(len(scan.prepare(w, h, raw).bands), 32)
            else:
                with self.assertRaisesRegex(ScanLimit, "lines"):
                    scan.prepare(w, h, raw)
        w = 512*8
        stroke = bytes([255]*2+[0]*3+[255]*3)*512
        gap = bytes([255])*w*10
        raw = (stroke*3 + gap)*2
        self.assertEqual(len(scan.prepare(w, 26, raw).regions), 1024)
        with self.assertRaisesRegex(ScanLimit, "regions"), patch.object(png, "encode") as encode:
            scan.prepare(w, 39, raw + stroke*3 + gap)
        encode.assert_not_called()
        with patch.object(scan, "_inclination", return_value=1), self.assertRaisesRegex(ScanLimit, "raster"):
            scan.prepare(16, 4096, b"\xff\x02"*(8*4096))

    def test_smooth_shadow_does_not_become_a_line(self):
        row = bytes(210+abs(x-96)//3 for x in range(193))
        prep = scan.prepare(193, 80, row*80)
        self.assertEqual(prep.bands, [])
        self.assertEqual(prep.regions, [])

    def test_repeated_pattern_keeps_level_lines(self):
        # The regular character spacing can coincide with the sampling step.
        w = 840
        row = (bytes(7)+bytes([255])*9)*52 + bytes([255])*8
        gap = bytes([255])*(6*w)
        for n in (19, 20, 21):
            raw = (gap + row*28 + gap)*n
            prep = scan.prepare(w, 40*n, raw)
            self.assertEqual(prep.geometry.rise, 0)
            self.assertEqual(len(prep.bands), n)

    def test_grouped_projection_matches_whole_raster(self):
        w, h = 301, 150
        rng = Random(891)
        body = bytes(rng.randrange(2) for _ in range(w*h))
        for rise in (-21, -1, 0, 1, 17, 21):
            shifted = ScanMap(w, h, 0, rise).apply(body, 0)
            counts = [shifted[i:i+w].count(1) for i in range(0, len(shifted), w)]
            actual = scan._full_projection(w, h, body, rise, lambda: None)
            self.assertEqual(actual, scan._projection(counts+[0]))

    def test_abort_at_stage_boundaries(self):
        class Cancelled(Exception):
            pass

        for threshold in (1, 4, 12, 21):
            calls = 0

            def check():
                nonlocal calls
                calls += 1
                if calls == threshold:
                    raise Cancelled

            with self.assertRaises(Cancelled), patch.object(png, "encode") as encode:
                scan.prepare(*sloped(12), check=check)
            self.assertEqual(calls, threshold)
            encode.assert_not_called()

    def test_invalid_raw_input(self):
        for args in [(0, 1, b""), (1, 1, b"XX"), (1, 2, bytearray(2)), (1, 1, b"a", 1),
                     (4097, 1, bytes(4097)), (1001, 2000, bytes(2002000))]:
            with self.assertRaises(ValueError):
                scan.prepare(*args)
