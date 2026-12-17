"""Controlled PNG checks independent of the Reader's single-chunk decoder."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from random import Random
import socket
import struct
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
import zlib

from colour_samples import SIGNATURE, chunk, filtered, header, image, pack, paper
from reader import colour_png, png


def convert(source, **kwargs):
    return colour_png.convert(source, deadline=time.monotonic()+20, **kwargs)


def examples():
    """All 11 permitted kind/depth pairs with filters on packed data."""
    for kind, channels in ((0, 1), (2, 3), (3, 1), (4, 2), (6, 4)):
        for depth in ([1, 2, 4, 8] if kind in (0, 3) else [8]):
            for w in (1, 9, 18):
                h = 7
                limit = 1 << depth
                rng = Random(kind*10000 + depth*100 + w)
                samples = [rng.randrange(limit) for _ in range(w*h*channels)]
                samples[:2] = [0, 1]
                extra = chunk(b"sRGB", b"\x02") + chunk(b"pHYs", bytes.fromhex("000012750000127501"))
                expected = bytearray()
                if kind == 0:
                    extra += chunk(b"tRNS", b"\0\x01")
                    expected.extend(255 if v == 1 else v*(255//(limit-1)) for v in samples)
                elif kind == 3:
                    palette = [(i, 255-i, (i*73) % 256) for i in range(limit)]
                    alphas = bytes(83*i % 256 for i in range(limit-1))
                    extra += chunk(b"PLTE", bytes(v for rgb in palette for v in rgb)) + chunk(b"tRNS", alphas)
                    expected.extend(paper(*palette[v], (alphas+b"\xff")[v]) for v in samples)
                else:
                    if kind != 4:
                        extra += chunk(b"PLTE", b"\0\0\0")
                    if kind == 2:
                        key = samples[:3]
                        extra += chunk(b"tRNS", bytes(v for c in key for v in (0, c)))
                    for i in range(0, len(samples), channels):
                        pixel = samples[i:i+channels]
                        if kind == 4:
                            pixel = [pixel[0]]*3 + [pixel[1]]
                        elif kind == 2:
                            pixel.append(0 if pixel == key else 255)
                        expected.append(paper(*pixel))
                rows = [pack(samples[i:i+w*channels], depth)
                        for i in range(0, len(samples), w*channels)]
                for mode in (0, 1, 2, 3, 4, None):
                    data = image(header(w, h, depth, kind), filtered(rows, channels, mode), extra, split=True)
                    yield (kind, depth, w, mode), data, (w, h, bytes(expected))


class ColourTests(unittest.TestCase):
    def test_exact_samples_all_depths_filters_and_interleaved_filters(self):
        count = 0
        for case, data, expected in examples():
            with self.subTest(case=case):
                before = bytes(bytearray(data))
                page = convert(data)
                self.assertEqual((page.width, page.height), expected[:2])
                self.assertEqual(page.conversion, "png-white-v1")
                self.assertEqual(png.decode(page.image_base64), expected)
                self.assertEqual(data, before)
                self.assertNotIn(page.image_base64, repr(page))
                count += 1
        self.assertEqual(count, 198)

    def test_agreement_with_installed_decoder(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional comparison with Pillow")
        for case, data, expected in examples():
            kind, depth, _, _ = case
            with self.subTest(case=case), Image.open(BytesIO(data), formats=["PNG"]) as reference:
                rgba = struct.iter_unpack("4B", reference.convert("RGBA").tobytes())
                if kind == 0 and depth < 8:
                    # Some Pillow versions lose low-bit grey tRNS. Derive
                    # transparency from the uncomposited sample independently.
                    key = 255//(2**depth - 1)
                    grey = bytes(255 if r == key else r for r, g, b, a in rgba)
                else:
                    grey = bytes(paper(*pixel) for pixel in rgba)
                self.assertEqual(grey, expected[2])
                self.assertEqual(png.decode(convert(data).image_base64)[2], grey)

    def test_ties_hidden_colours_and_masked_transparency(self):
        def check(w, h, depth, kind, rows, expected, extra=b""):
            data = image(header(w, h, depth, kind), bytes(rows), extra)
            self.assertEqual(png.decode(convert(data).image_base64), (w, h, bytes(expected)))

        check(4, 1, 8, 6, [0, 0, 12, 4, 51, 0, 0, 250, 255, 0, 0, 5, 128, 0, 0, 0, 0],
              [206, 29, 127, 255])
        check(3, 1, 8, 0, [0, 7, 8, 9], [7, 255, 9], chunk(b"tRNS", b"\xff\x08"))
        check(2, 1, 8, 2, [0, 7, 8, 9, 9, 9, 9], [255, 9],
              chunk(b"tRNS", bytes.fromhex("ff07ff08ff09")))
        check(3, 1, 2, 0, [0, 0b00011011], [0, 255, 170], chunk(b"tRNS", b"\xff\xfd"))
        # The second pixel of row two has Paeth neighbours (0,3,2)
        # or (0,3,1). Left and above respectively win the tie with corner.
        check(2, 2, 8, 0, [0, 2, 3, 4, 254, 99], [2, 3, 0, 99])
        check(2, 2, 8, 0, [0, 1, 3, 4, 255, 99], [1, 3, 0, 102])
        check(2, 2, 8, 0, [0, 255, 255, 3, 128, 1], [255, 255, 255, 0])

    def test_repeated_rows_keep_packed_and_uncomposited_neighbours(self):
        for mode in (2, 4):
            grey = [pack(line, 2) for line in [[3, 0, 1]]*3 + [[0, 1, 2]]*2 + [[0, 2, 0]]]
            page = image(header(3, 6, 2, 0), filtered(grey, 1, mode))
            pixels = [255, 0, 85]*3 + [0, 85, 170]*2 + [0, 170, 0]
            self.assertEqual(png.decode(convert(page).image_base64), (3, 6, bytes(pixels)))
            rgba = [bytes([234, 97, 3, alpha, 15, 111, 20, 255]) for alpha in (0, 0, 0, 193, 193, 255)]
            page = image(header(2, 6, 8, 6), filtered(rgba, 4, mode))
            expected = bytes(paper(*v) for v in struct.iter_unpack("4B", b"".join(rgba)))
            self.assertEqual(png.decode(convert(page).image_base64), (2, 6, expected))

    def test_single_input_types_and_container_errors_before_inflation(self):
        head = header(1, 1, 8, 0)
        body = chunk(b"IDAT", zlib.compress(b"\x00\xff"))
        end = chunk(b"IEND", b"")
        good = SIGNATURE + head + body + end
        bad = [None, bytearray(good), memoryview(good), good.hex(), True, b"not a png",
               good+b"x", good+good, good[:-12]+chunk(b"IEND", b"x"), SIGNATURE+head+end,
               SIGNATURE+body+head+end, SIGNATURE+head+head+body+end,
               SIGNATURE+head+body+chunk(b"pHYs", bytes(9))+body+end,
               SIGNATURE+head+body+chunk(b"sRGB", b"\0")+end,
               SIGNATURE+chunk(b"IHDR", bytes(12))+body+end,
               SIGNATURE+chunk(b"IHDR", bytes(14))+body+end,
               SIGNATURE+b"\xff"*4+b"IHDR"+bytes(12)]
        bad.extend(good[:i] for i in range(len(good)))
        bad.extend(good[:i]+bytes([value ^ 1])+good[i+1:] for i, value in enumerate(good))
        for name in [b"acTL", b"fcTL", b"fdAT", b"iTXt", b"zTXt", b"tEXt", b"iCCP", b"eXIf",
                     b"gAMA", b"tIME", b"ABCD", b"abcd"]:
            bad.append(image(head, b"\0\1", chunk(name, b"sample")))
        for parts in [(0, 1, 8, 0), (1, 0, 8, 0), (4097, 1, 8, 0), (1, 4097, 8, 0),
                      (2**32-1, 1, 8, 0), (1001, 2000, 8, 0), (1, 1, 8, 5), (1, 1, 8, 1),
                      (1, 1, 3, 0), (1, 1, 16, 0), (1, 1, 4, 2), (1, 1, 2, 4), (1, 1, 4, 6),
                      (1, 1, 8, 0, 1), (1, 1, 8, 0, 0, 1), (1, 1, 8, 0, 0, 0, 1)]:
            bad.append(image(header(*parts), b"\0\1"))
        with patch.object(colour_png, "_inflate", side_effect=AssertionError("unexpected inflation")):
            for index, case in enumerate(bad):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    convert(case)

    def test_palette_transparency_and_chunk_order(self):
        palette = chunk(b"PLTE", b"\x11\x22\x33")
        opacity = chunk(b"tRNS", b"\x80")
        profile = chunk(b"sRGB", b"\1")
        density = chunk(b"pHYs", bytes.fromhex("000001000000010000"))
        bad = [(0, palette), (4, palette), (3, b""), (3, palette*2),
               (3, chunk(b"PLTE", bytes(2))), (3, chunk(b"PLTE", bytes(771))),
               (3, chunk(b"PLTE", b"")), (3, opacity+palette), (3, palette+opacity*2),
               (3, palette+chunk(b"tRNS", bytes(2))), (3, palette+profile),
               (2, chunk(b"tRNS", bytes(6))+palette), (2, opacity), (0, opacity),
               (4, chunk(b"tRNS", bytes(4))), (6, chunk(b"tRNS", bytes(8))),
               (0, density*2), (0, profile*2), (0, chunk(b"sRGB", bytes(2))),
               (0, chunk(b"sRGB", b"\4")), (0, chunk(b"pHYs", bytes(8))),
               (0, chunk(b"pHYs", bytes(9))), (0, chunk(b"pHYs", bytes.fromhex("800000000000000101"))),
               (0, chunk(b"pHYs", bytes.fromhex("000000010000000102")))]
        with patch.object(colour_png, "_inflate", side_effect=AssertionError("unexpected inflation")):
            for i, (kind, extra) in enumerate(bad):
                with self.subTest(index=i), self.assertRaises(ValueError):
                    convert(image(header(1, 1, 8, kind), b"\0\0", extra))
            with self.assertRaises(ValueError):
                convert(image(header(1, 1, 1, 3), b"\0\0", chunk(b"PLTE", bytes(9))))
        with self.assertRaises(ValueError):
            convert(image(header(1, 1, 8, 3), b"\0\1", palette))
        with self.assertRaises(ValueError):
            convert(image(header(1, 1, 2, 3), b"\0\x40", palette))

    def test_compression_and_invalid_filter(self):
        raw = b"\0\x11"
        stream = zlib.compress(raw)
        for data in (b"", b"not compressed", stream[:-1], stream+b"\x00", stream+stream,
                     zlib.compress(raw[:-1]), zlib.compress(raw+b"X"), zlib.compress(bytes(2_000_000)),
                     zlib.compress(b"\5\0"), zlib.compress(b"\xff\0")):
            source = SIGNATURE+header(1, 1, 8, 0)+chunk(b"IDAT", data)+chunk(b"IEND", b"")
            with self.assertRaises(ValueError):
                convert(source)

    def test_chunk_and_raster_limits(self):
        start = SIGNATURE + header(1, 1, 8, 0)
        end = chunk(b"IDAT", zlib.compress(b"\x00\xa2")) + chunk(b"IEND", b"")
        for count in (1023, 1024, 1025):
            source = start + chunk(b"IDAT", b"")*(count-3) + end
            if count <= 1024:
                self.assertEqual(png.decode(convert(source).image_base64), (1, 1, b"\xa2"))
            else:
                with self.assertRaises(ValueError):
                    convert(source)
        for w, h in ((1, 4096), (4096, 1), (2000, 1000)):
            source = image(header(w, h, 8, 0), bytes((w+1)*h))
            self.assertEqual(png.decode(convert(source).image_base64), (w, h, bytes(w*h)))
        # Largest permissible filtered RGBA length. Each zero residual
        # under Paeth repeats the previous row, initially transparent.
        source = image(header(500, 4000, 8, 6), (b"\4"+bytes(2000))*4000)
        self.assertEqual(png.decode(convert(source).image_base64), (500, 4000, b"\xff"*2_000_000))

    def test_artificial_input_at_byte_boundary_and_expanding_output(self):
        w, h = 1000, 1046
        start = SIGNATURE + header(w, h, 8, 3) + chunk(b"PLTE", bytes(768))
        body = chunk(b"IDAT", zlib.compress(bytes((w+1)*h), 0)) + chunk(b"IEND", b"")
        # Pad with valid empty data chunks and a short partial alpha table.
        count, extra = divmod(1_048_576 - len(start) - len(body) - 24, 12)
        body = chunk(b"IDAT", b"")*count + body
        for delta in (-1, 0, 1):
            source = start + chunk(b"tRNS", b"\xff"*(12+extra+delta)) + body
            self.assertEqual(len(source), 1_048_576+delta)
            if delta == 1:
                with patch.object(colour_png, "_inflate", side_effect=AssertionError), self.assertRaises(ValueError):
                    convert(source)
            else:
                self.assertEqual(png.decode(convert(source).image_base64), (w, h, bytes(w*h)))
        rng = Random(6)
        source = image(header(2000, 1000, 4, 0), b"".join(b"\0"+rng.randbytes(1000) for _ in range(1000)))
        self.assertLess(len(source), 1_048_576)
        with self.assertRaisesRegex(ValueError, "Derived PNG exceeds"):
            convert(source)

    def test_expiry_and_cancellation_at_every_checkpoint(self):
        source = image(header(1, 4, 8, 0), bytes(8), split=True)
        for deadline in (None, True, "5", float("nan"), float("inf"), -float("inf")):
            with self.assertRaises(ValueError):
                colour_png.convert(source, deadline=deadline)
        with patch.object(colour_png.time, "monotonic", return_value=0) as now:
            colour_png.convert(source, deadline=1)
            count = now.call_count
        self.assertGreaterEqual(count, 6+4+5)
        for prior in range(count):
            with patch.object(colour_png.time, "monotonic", side_effect=[0]*prior+[1]), self.assertRaises(TimeoutError):
                colour_png.convert(source, deadline=1)
            flags = iter([False]*prior+[True])
            with self.assertRaises(InterruptedError):
                convert(source, cancelled=lambda: next(flags))
        # Cancellation or expiry during the final bounded encoding must
        # discard the result even though it is already byte-complete.
        completed = False
        encode = png.encode

        def finish(*args):
            nonlocal completed
            output = encode(*args)
            completed = True
            return output

        with patch.object(png, "encode", side_effect=finish), self.assertRaises(InterruptedError):
            convert(source, cancelled=lambda: completed)
        self.assertTrue(completed)

    def test_isolation_and_no_output(self):
        secret = b"INVENTED-MARKER-29"
        bad = image(header(1, 1, 8, 0), b"\0\0", chunk(b"tEXt", secret))
        cases = list(examples())[::13]
        logs = StringIO()
        with TemporaryDirectory() as temp, chdir(temp), redirect_stdout(logs), redirect_stderr(logs), \
                patch.object(socket.socket, "connect", side_effect=AssertionError("network")), \
                patch.object(socket.socket, "connect_ex", side_effect=AssertionError("network")):
            with ThreadPoolExecutor(max_workers=4) as pool:
                pending = [pool.submit(convert, data) for _, data, _ in cases]
                with self.assertRaises(ValueError) as error:
                    convert(bad)
                self.assertNotIn(secret.decode(), str(error.exception))
                for future, (_, _, expected) in zip(pending, cases, strict=True):
                    self.assertEqual(png.decode(future.result().image_base64), expected)
            self.assertEqual(list(Path.cwd().iterdir()), [])
        self.assertEqual(logs.getvalue(), "")
