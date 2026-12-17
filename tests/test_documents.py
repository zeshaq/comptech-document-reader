"""Synthetic documents. No gateway, viewer, network or model is involved."""
from base64 import b64decode, b64encode
from io import BytesIO
import math
from pathlib import Path
import random
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from document_samples import IMAGES, LABEL, LINUX, PAPER, PDF, pdf, save, scan, tiff
from reader import _native, _pdf, documents, png
from reader.documents import DocumentError, Page

if IMAGES:
    from PIL import Image, ImageOps, features


def render(data, media="application/pdf", **kwargs):
    return documents.render_pages(data, media, deadline=time.monotonic() + 8, **kwargs)


def one(data, media="application/pdf", **kwargs):
    return documents.render_page(data, media, deadline=time.monotonic() + 8, **kwargs)


def pixels(page):
    w, h, data = png.decode(page.image_base64)
    if (w, h) != (page.width, page.height):
        raise AssertionError("Unexpected image size")
    return data


class Boundaries(unittest.TestCase):
    def test_reject_before_process(self):
        doc = pdf((PAPER, LABEL))
        with patch.object(_native, "run") as run:
            for body, mime in [(bytearray(doc), "application/pdf"), ("file:///fake", "application/pdf"),
                               (b"", "image/jpeg"), (b"x" * (documents.MAX_BYTES + 1), "image/tiff"),
                               (doc, "application/PDF"), (doc, "image/png"), (doc, []),
                               (b"not a pdf", "application/pdf")]:
                with self.assertRaises(DocumentError):
                    one(body, mime)
            for options in [dict(first_page=True), dict(last_page=False), dict(first_page=0),
                            dict(scan_clockwise=False), dict(scan_clockwise=45),
                            dict(first_page=3, last_page=2), dict(first_page=1, last_page=9),
                            dict(max_pages=0), dict(max_pages=1.5), dict(max_pages=True)]:
                with self.assertRaises(DocumentError):
                    render(doc, **options)
            for bad in [True, "soon", math.nan, -math.inf, math.inf, None]:
                with self.assertRaises(DocumentError):
                    documents.render_pages(doc, "application/pdf", deadline=bad)
            with self.assertRaises(TimeoutError):
                documents.render_pages(doc, "application/pdf", deadline=0)
            with self.assertRaises(TimeoutError):
                render(doc, cancelled=lambda: True)
            run.assert_not_called()

    def test_expired_waiter_leaves_slots_intact(self):
        doc = pdf((PAPER, LABEL))
        for _ in range(2):
            self.assertTrue(documents._SLOTS.acquire(blocking=False))
            self.addCleanup(documents._SLOTS.release)
        with patch.object(_native, "run") as run, self.assertRaises(TimeoutError):
            documents.render_pages(doc, "application/pdf", deadline=time.monotonic() + 0.03)
        run.assert_not_called()
        self.assertFalse(documents._SLOTS.acquire(blocking=False))

    def test_geometry_and_half_open_edges(self):
        for turn in range(1, 9):
            page = Page("image/tiff", 2, 5, 11, 7, turn, *((3, 5) if turn >= 5 else (5, 3)), "hidden")
            self.assertNotIn("hidden", repr(page))
            self.assertEqual(page.source_bounds([0, 0, page.width, page.height]), [0, 0, 11, 7])
            for bounds in (None, (), [True, 0, 1, 1], [0, 0, 1.2, 1], [-1, 0, 1, 1],
                           [1, 0, 1, 1], [1, 1, 2, 1], [0, 0, 6, 6]):
                with self.assertRaises(DocumentError):
                    page.source_bounds(bounds)
        self.assertEqual(page.source_bounds([1, 3, 3, 5]), [0, 2, 5, 7])

    def test_image_worker_output_is_rechecked(self):
        good = png.encode(3, 2, bytes(6)).encode()
        frame = (1, 1, 3, 2, 1, 3, 2, len(good))
        valid = _native.FRAME.pack(*frame) + good
        cases = [valid + b"x", valid[:-1], valid[:20], valid[:-4] + b"AAAA", b"",
                 _native.FRAME.pack(2, 1, *frame[2:]) + good]
        for index, value in enumerate((0, 2, 9000, 0, 9, 4, 0, 2**32 - 1)):
            corrupt = list(frame)
            corrupt[index] = value
            cases.append(_native.FRAME.pack(*corrupt) + good)
        for case in cases:
            with patch.object(_native, "run", return_value=case), self.assertRaises(DocumentError):
                render(b"fake", "image/tiff")

    def test_bad_pdf_report_and_bad_pixel_payloads(self):
        info = (b"Pages: 1\nEncrypted: no\nForm: none\nJavaScript: no\nPage  1 rot: 0\n"
                b"Page 1 MediaBox: 0.00 0.00 30.00 20.00\nPage 1 CropBox: 0.00 0.00 30.00 20.00\n")
        for bad in [info + b"Pages: 1\n", info.replace(b"Encrypted: no", b"Encrypted: yes"),
                    info.replace(b"JavaScript: no", b"JavaScript: yes"), info.replace(b"rot: 0", b"rot: 45"),
                    info.replace(b"0.00", b"NaN"), info.replace(b"30.00", b"4900.00"),
                    info.replace(b"CropBox: 0.00", b"CropBox: -1.00"), info.replace(b"rot:", b"roll:")]:
            with self.assertRaises(DocumentError):
                _pdf._inspect(bad, 1, 1, 1)
        good = b"P5\n60 40\n255\n" + bytes(2400)
        for raw in [good[:-1], good + b"x", good.replace(b"255", b"256"), good.replace(b"P5", b"P6"),
                    b"P5\n40 60\n255\n" + bytes(2400)]:
            with patch.object(_native, "run", side_effect=[info, raw]), self.assertRaises(DocumentError):
                one(pdf((PAPER, LABEL)))

    @unittest.skipUnless(LINUX, "Linux worker")
    def test_resource_termination_is_distinct_from_invalid_input(self):
        with self.assertRaises(TimeoutError):
            _native._status(-signal.SIGXCPU)
        for code in (-signal.SIGKILL, -signal.SIGSEGV, 70):
            with self.assertRaisesRegex(DocumentError, "^decoder_failure$"):
                _native._status(code)

    @unittest.skipUnless(LINUX, "Linux worker")
    def test_missing_worker_is_a_distinct_failure(self):
        with patch.object(_native.subprocess, "Popen", side_effect=OSError("hidden-path")):
            with self.assertRaisesRegex(DocumentError, "^decoder_unavailable$"):
                one(pdf((PAPER, LABEL)))

    @unittest.skipUnless(LINUX, "Linux worker")
    def test_interrupted_worker_is_reaped_and_pipes_closed(self):
        children = []
        launch = subprocess.Popen

        def capture(*args, **kwargs):
            children.append(launch(*args, **kwargs))
            return children[-1]

        with patch.object(_native.subprocess, "Popen", capture), self.assertRaises(TimeoutError):
            render(pdf((PAPER, LABEL)), cancelled=lambda: bool(children))
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)
        self.assertTrue(all(pipe.closed for pipe in (children[0].stdin, children[0].stdout, children[0].stderr)))

    @unittest.skipUnless(LINUX, "Linux worker")
    def test_confinement_prevents_opening_caller_files_writing_and_creating_sockets(self):
        # Run in disposable subprocesses. Do not change the test runner's rights.
        probe = """
import os, socket, sys
from reader._worker import _limits, _sandbox
_limits()
_sandbox(sys.argv[1] or None)
for action in (lambda: open(sys.argv[2], 'rb'), lambda: open(sys.argv[3], 'wb'),
               lambda: socket.socket(), lambda: socket.socket(socket.AF_UNIX)):
    try:
        action()
    except PermissionError:
        continue
    raise AssertionError
os.write(1, b'passed')
"""
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp, "caller")
            marker.write_bytes(b"invented")
            for executable in (["", "/usr/bin/pdfinfo", "/usr/bin/pdftoppm"] if PDF else [""]):
                result = subprocess.run([sys.executable, "-B", "-c", probe, executable, str(marker),
                                         str(Path(tmp, "out"))], cwd=Path(__file__).resolve().parents[1],
                                        timeout=3, capture_output=True)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"passed", b""))
                self.assertEqual(list(Path(tmp).iterdir()), [marker])

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_output_cap_and_nonzero_exit(self):
        with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
            _native.run(pdf((PAPER, LABEL)), lambda: 1, 20, "info")
        with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
            _native.run(b"bad", lambda: 1, 65536, "info")



@unittest.skipUnless(PDF, "Linux and Poppler required")
class PdfTests(unittest.TestCase):
    def test_crop_rotation_and_page_order(self):
        doc = pdf(*((PAPER + b" /Rotate %d" % t, LABEL) for t in (0, 90, 180, 270)))
        markers = [(20, 114), (34, 20), (280, 34), (114, 280)]
        pages = render(doc)
        self.assertEqual([p.page for p in pages], [1, 2, 3, 4])
        for i, p in enumerate(pages):
            self.assertEqual((p.page_count, p.rotation, p.dpi, p.crop_box),
                             (4, i * 90, 144, (10, 8, 170, 92)))
            self.assertEqual((p.width, p.height), (168, 320) if i % 2 else (320, 168))
            data = pixels(p)
            x, y = markers[i]
            self.assertTrue(all(data[(y + j) * p.width + x + k] == 0
                                for j in range(20) for k in range(20)))
            self.assertGreater(sum(v < 128 for v in data), 900)  # text as well as the square
            self.assertEqual(p.source_bounds([x, y, x + 20, y + 20]), [x, y, x + 20, y + 20])
        self.assertEqual(render(doc, first_page=2, last_page=3), pages[1:3])
        self.assertEqual(one(doc, page=4), pages[-1])

    def test_scan_and_hidden_text(self):
        source = (Path(__file__).parent / "fixtures/printed.png").read_bytes()
        w, h, ink = png.decode(b64encode(source).decode())
        blank = bytes([255]) * (w * h)
        doc = pdf((PAPER, LABEL), scan(w, h, ink), scan(w, h, blank))
        pages = render(doc, first_page=2)
        self.assertEqual([p.page for p in pages], [2, 3])
        self.assertEqual(pixels(pages[1]), blank)
        actual = pixels(pages[0])
        # Poppler resamples this inline image, so compare its position and ink.
        self.assertLess(sum(abs(a - b) for a, b in zip(actual, ink)), 4 * w * h)
        for l, t, r, b in [(14, 12, 73, 34), (11, 60, 72, 87), (112, 67, 160, 87), (87, 118, 142, 139)]:
            self.assertGreater(sum(actual[y*w+x] < 128 for y in range(t, b) for x in range(l, r)), 60)

    def test_page_range_and_full_document_limits(self):
        for count in (8, 9, 32, 33):
            doc = pdf(*[(PAPER, LABEL)] * count)
            if count <= 32:
                self.assertEqual(one(doc, page=count, max_pages=count).page, count)
            if count > 8:
                with self.assertRaisesRegex(DocumentError, "^page_limit$"):
                    render(doc)
            with self.assertRaisesRegex(DocumentError, "^page_limit$"):
                one(doc, max_pages=count - 1)
        with self.assertRaisesRegex(DocumentError, "^page_out_of_range$"):
            one(pdf((PAPER, LABEL)), page=2)

    def test_fractional_points_and_large_pages(self):
        data = pdf(*[(b"/MediaBox [0 0 " + size + b"]", LABEL)
                     for size in (b"70.001 80.001", b"595.276 841.89", b"4096 4096")])
        small, a4, large = render(data)
        self.assertEqual((small.width, small.height), (141, 161))
        for p in (a4, large):
            self.assertLess(p.dpi, 144)
            self.assertLessEqual(p.width * p.height, png.MAX_PIXELS)
        with self.assertRaises(DocumentError):
            one(pdf((b"/MediaBox [0 0 4097 20]", LABEL)))

    def test_scan_reserves_padding_after_rotation_without_applying_the_turn(self):
        data = pdf((b"/MediaBox [0 0 595 842]", LABEL))
        for angle in (0, 90, 180, 270):
            page = one(data, scan_clockwise=angle)
            self.assertLess(page.width, page.height)
            self.assertLess(page.dpi, 143)
            w, h = (page.height, page.width) if angle % 180 else (page.width, page.height)
            self.assertLessEqual(w * (h + (w - 1) * 7 // 100), png.MAX_PIXELS)

    def test_damaged_document_and_metadata_collisions(self):
        good = pdf((PAPER, LABEL))
        bad = [good[:-6], good + b"junk", good.replace(b"startxref", b"startxxxx"),
               re.sub(rb"startxref\n\d+", b"startxref\n1", good),
               pdf((PAPER + b" /Rotate 33", LABEL)), pdf((PAPER, b"UnknownOperator")),
               pdf((PAPER, LABEL), title=b"sample\\nPages: 1"),
               pdf((PAPER, LABEL), title=b"sample\\nPage    1 rot: 0")]
        for body in bad:
            with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
                one(body)

    @unittest.skipUnless(shutil.which("gs"), "Optional synthetic PDF encryption with Ghostscript")
    def test_encrypted_even_if_no_open_password_is_required(self):
        doc = pdf((PAPER, LABEL))
        for password in ("fiction", ""):
            protected = subprocess.run(
                ["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-sOutputFile=-",
                 "-sOwnerPassword=synthetic", "-sUserPassword=" + password,
                 "-dEncryptionR=3", "-dKeyLength=128", "-"], input=doc, capture_output=True,
                check=True, timeout=5).stdout
            self.assertIn(b"/Encrypt ", protected)
            with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
                one(protected)

    def test_bad_later_page_does_not_return_a_partial_range(self):
        doc = pdf((PAPER, LABEL), (PAPER, b"InvalidPageOperator"))
        self.assertEqual(one(doc).page, 1)
        with self.assertRaises(DocumentError):
            render(doc)


@unittest.skipUnless(IMAGES, "Linux and Pillow required")
class ImageTests(unittest.TestCase):
    def test_each_stored_pixel_for_both_tiff_byte_orders_and_all_orientations(self):
        frames = [(6 + i, 5, i, bytes(range((6 + i) * 5))) for i in range(1, 9)]
        for order in ("<", ">"):
            data = tiff(*frames, order=order)
            pages = render(data, "image/tiff")
            self.assertEqual(data, tiff(*frames, order=order))
            self.assertEqual([p.page for p in pages], list(range(1, 9)))
            for p, (w, h, turn, source) in zip(pages, frames):
                self.assertEqual((p.source_width, p.source_height, p.orientation), (w, h, turn))
                self.assertEqual((p.width, p.height), (h, w) if turn > 4 else (w, h))
                self.assertEqual(p.page_count, 8)
                self.assertEqual(p.source_bounds([0, 0, p.width, p.height]), [0, 0, w, h])
                seen = []
                for index, value in enumerate(pixels(p)):
                    y, x = divmod(index, p.width)
                    sx, sy, r, b = p.source_bounds([x, y, x + 1, y + 1])
                    self.assertEqual((r, b), (sx + 1, sy + 1))
                    self.assertEqual(value, source[sy * w + sx])
                    seen.append(value)
                self.assertEqual(sorted(seen), list(source))
            self.assertEqual(render(data, "image/tiff", first_page=3, last_page=6), pages[2:6])
            self.assertEqual(one(data, "image/tiff", page=7), pages[6])

    def test_tiff_frame_limit_and_caller_ceiling(self):
        frame = 3, 2, 1, b"sample"
        for count in (9, 32, 33):
            doc = tiff(*([frame] * count))
            if count <= 32:
                self.assertEqual(one(doc, "image/tiff", page=count).page_count, count)
            with self.assertRaisesRegex(DocumentError, "^page_limit$"):
                render(doc, "image/tiff")
            with self.assertRaisesRegex(DocumentError, "^page_limit$"):
                one(doc, "image/tiff", max_pages=count - 1)
        with self.assertRaisesRegex(DocumentError, "^page_out_of_range$"):
            one(tiff(frame), "image/tiff", page=2)

    def test_tiff_bad_directories_pixels_and_late_damage(self):
        frame = 5, 3, 1, bytes(range(15))
        doc = tiff(frame, frame)

        def changed(pos, val, field="I"):
            copy = bytearray(doc)
            struct.pack_into("<" + field, copy, pos, val)
            return bytes(copy)

        # First entry at byte 10, values start at 18, next IFD offset at 130.
        cases = [doc[:-2], doc[:12], b"II+\0" + doc[4:], changed(4, 1),
                 changed(8, 600, "H"), changed(130, 8), changed(130, len(doc)),
                 changed(18, 8193), changed(18, 8192), changed(30, 0),
                 changed(18 + 6 * 12, 9, "H"), changed(18 + 5 * 12, 10),
                 changed(18 + 9 * 12, 14), changed(10 + 12, 256, "H"),
                 changed(18 + 5 * 12, len(doc) - 3), changed(14 + 9 * 12, 0xfffffff0)]
        for body in cases:
            with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
                one(body, "image/tiff", page=1)

    def test_lzw_deflate_packbits_and_bilevel_fax(self):
        if not features.check("libtiff"):
            self.skipTest("The optional compressed TIFF codecs need libtiff")
        page = Image.frombytes("L", (93, 52), random.Random(19).randbytes(93 * 52))
        for codec in ("packbits", "tiff_lzw", "tiff_adobe_deflate", "group3", "group4"):
            first = page.convert("1") if codec.startswith("group") else page.convert("RGB")
            second = first.crop((20, 13, 79, 42))
            data = save(first, "TIFF", save_all=True, append_images=[second], compression=codec)
            actual = render(data, "image/tiff")
            self.assertEqual([pixels(p) for p in actual],
                             [image.convert("L").tobytes() for image in (first, second)])

    def test_white_alpha_palette_and_sixteen_bit_grey(self):
        for mode, ink in (("RGBA", (0, 0, 0, 128)), ("LA", (0, 128))):
            image = Image.new(mode, (12, 7), ink)
            image.putpixel((0, 0), (0,) * len(ink))
            self.assertEqual(pixels(one(save(image, "TIFF"), "image/tiff")),
                             b"\xff" + bytes([127]) * 83)
        pal = Image.new("P", (10, 5))
        pal.putpalette([255, 0, 0] + [0] * 765)
        self.assertEqual(pixels(one(save(pal, "TIFF"), "image/tiff")), bytes([76]) * 50)
        image = Image.frombytes("I;16", (4, 1), struct.pack("<4H", 0, 257, 32768, 65535))
        self.assertEqual(pixels(one(save(image, "TIFF"), "image/tiff")), bytes([0, 1, 128, 255]))

    def test_tiff_sixteen_bit_polarity(self):
        for order in ("<", ">"):
            frame = (4, 1, 1, struct.pack(order + "4H", 0, 257, 65535, 32768))
            for compressed in (False, True):
                for kind, expected in ((0, [255, 254, 0, 127]), (1, [0, 1, 255, 128])):
                    doc = tiff(frame, order=order, bits=16, polarity=kind, compress=compressed)
                    self.assertEqual(pixels(one(doc, "image/tiff")), bytes(expected))

    def test_unknown_fourth_channel_cannot_hide_ink(self):
        source = save(Image.new("RGBA", (18, 5), (0, 0, 0, 0)), "TIFF")
        tag = struct.pack("<HHI", 338, 3, 1)
        self.assertEqual(source.count(tag), 1)
        for tag_id, value in ((338, 0), (65000, 2)):
            ambiguous = source.replace(tag + struct.pack("<H", 2), struct.pack("<HHIH", tag_id, 3, 1, value))
            with self.assertRaises(DocumentError):
                one(ambiguous, "image/tiff")

    def test_jpeg_impossibly_short_dc_scan(self):
        image = Image.frombytes("L", (120, 140), random.Random(74).randbytes(120 * 140))
        for progressive in (False, True):
            data = save(image, "JPEG", quality=95, progressive=progressive)
            sos = data.index(b"\xff\xda") + 2
            start = sos + int.from_bytes(data[sos:sos + 2], "big")
            for count in (1, 16):
                bad = data[:start + count] + data[-2:]
                with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
                    one(bad, "image/jpeg")

    def test_jpeg_exif_all_turns_baseline_progressive_and_cmyk(self):
        original = Image.frombytes("RGB", (31, 17), random.Random(931).randbytes(31 * 17 * 3))
        for i in range(1, 9):
            exif = Image.Exif()
            exif[274] = i
            exif[270] = "Hidden filename"
            mode = ("RGB", "CMYK", "L")[i % 3]
            data = save(original.convert(mode), "JPEG", quality=94, exif=exif, progressive=i % 2 == 0)
            p = one(data, "image/jpeg")
            self.assertEqual((p.page, p.page_count, p.orientation), (1, 1, i))
            self.assertNotIn(b"Hidden", b64decode(p.image_base64))
            with Image.open(BytesIO(data)) as image:
                expected = image.convert("L")
                positioned = ImageOps.exif_transpose(image).convert("L")
                self.assertEqual(pixels(p), positioned.tobytes())
                for x, y in ((0, 0), (p.width - 1, p.height - 1), (3, 5)):
                    sx, sy, _, _ = p.source_bounds([x, y, x + 1, y + 1])
                    self.assertEqual(expected.getpixel((sx, sy)), positioned.getpixel((x, y)))

    def test_jpeg_envelope_type_and_dimensions(self):
        image = Image.new("RGB", (40, 80))
        data = save(image, "JPEG")
        exif = Image.Exif()
        exif[274] = 0
        sof = data.index(b"\xff\xc0")
        for body in (data[:-1], data + b"trailing", data + data, data[:25] + b"\xff\xd9",
                     data[:sof + 5] + struct.pack(">HH", 4001, 6000) + data[sof + 9:],
                     save(image, "JPEG", exif=exif), save(image, "PNG"), save(image, "TIFF")):
            with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
                one(body, "image/jpeg")
        with self.assertRaisesRegex(DocumentError, "^invalid_document$"):
            one(data, "image/tiff")
        with self.assertRaisesRegex(DocumentError, "^page_out_of_range$"):
            one(data, "image/jpeg", page=2)

    def test_downsample_and_one_mib_fallback(self):
        raw = random.Random(902).randbytes(1600 * 1250)
        image = Image.frombytes("L", (1600, 1250), raw)
        exif = Image.Exif()
        exif[274] = 6
        noisy = save(image, "JPEG", exif=exif, quality=95)
        p = one(noisy, "image/jpeg")
        self.assertLessEqual(len(b64decode(p.image_base64)), png.MAX_BYTES)
        self.assertLessEqual(p.width * p.height, 1_040_000)
        self.assertGreater(p.width * p.height, 1_030_000)
        self.assertEqual(p.source_bounds([0, 0, p.width, p.height]), [0, 0, 1600, 1250])
        self.assertEqual(p.source_bounds([0, 0, 1, 1]), [0, 1248, 2, 1250])
        data = save(Image.new("L", (8192, 28), "white"), "JPEG")
        p = one(data, "image/jpeg")
        self.assertEqual((p.width, p.height), (4096, 14))
        self.assertEqual(p.source_bounds([4000, 3, 4096, 14]), [8000, 6, 8192, 28])
