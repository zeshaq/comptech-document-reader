"""Check the five public synthetic examples independently of the web preview."""
import base64
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from document_samples import IMAGES, PDF
from reader import documents, png

if IMAGES:
    from PIL import Image, features
    from trials.formats import __main__ as trial
    from trials.formats.samples import poster, sources

FONTS = Path("/usr/share/fonts/truetype/noto")


@unittest.skipUnless(IMAGES and PDF and features.check("raqm") and features.check("libtiff")
                     and all((FONTS / f"{family}-{style}.ttf").is_file()
                             for family in ("NotoSans", "NotoSansBengali") for style in ("Regular", "Bold")),
                     "The illustrated trial requires Pillow, RAQM, libtiff, Noto Sans and Poppler")
class FormatExamples(unittest.TestCase):
    def check_overlays(self, html):
        figures = re.findall("<figure>(.*?)</figure>", html, re.S)
        self.assertEqual(len(figures), 6)
        for index, figure in enumerate(figures):
            encoded = re.search('src="data:image/png;base64,([^"]+)"', figure)[1]
            with Image.open(BytesIO(base64.b64decode(encoded, validate=True)), formats=["PNG"]) as image:
                w, h = image.size
                ink = image.convert("L").point(lambda v: 255 if v < 128 else 0)
            styles = re.findall('<i aria-hidden="true" style="([^"]+)"', figure)
            self.assertEqual(len(styles), 2)
            for style in styles:
                x, y, width, height = map(float, re.findall(r"([0-9.]+)%", style))
                left, top = round(x*w/100), round(y*h/100)
                right, bottom = round((x+width)*w/100), round((y+height)*h/100)
                # Inspect beyond each edge so partial overlap alone cannot pass.
                window = ink.crop((left-12, top-12, right+12, bottom+12))
                bounds = window.getbbox()
                self.assertIsNotNone(bounds)
                l, t, r, b = bounds
                gaps = (l-12, t-12, window.width-12-r, window.height-12-b)
                # The vector PDF labels have additional hand-marked margins.
                self.assertGreaterEqual(min(gaps), -1)
                self.assertLessEqual(max(gaps), 12 if index == 0 else 3)

    def test_reference_ink_and_distinct_fax_pages(self):
        def mark(data):
            # The chandrabindu in চাঁদ above the headline, measured on the notice.
            return {(x, y) for y in range(119, 142) for x in range(55, 106) if data[y * 840 + x] < 128}

        art = [poster(value)[0] for value in (False, True)]
        reference = mark(art[0].convert("L").tobytes())
        self.assertGreater(len(reference), 200)
        matched = 0
        for media, src, _ in sources():
            before = sha256(src).digest()
            pages = documents.render_pages(src, media, deadline=time.monotonic() + 4)
            self.assertEqual(before, sha256(src).digest())
            self.assertEqual([p.page for p in pages], [1] if media == "image/jpeg" else [1, 2])
            if media == "image/tiff":
                for page, expected in zip(pages, art, strict=True):
                    fax = expected.convert("1", dither=Image.Dither.NONE).convert("L")
                    self.assertEqual(png.decode(page.image_base64)[2], fax.tobytes())
                self.assertNotEqual(pages[0].image_base64, pages[1].image_base64)
            notice = pages[1] if media == "application/pdf" else pages[0]
            actual = mark(png.decode(notice.image_base64)[2])
            self.assertGreater(len(reference & actual) / len(reference | actual), 0.90)
            matched += 1
        self.assertEqual(matched, 3)

    def test_comparison_is_self_contained_and_wont_overwrite(self):
        with TemporaryDirectory() as directory:
            target = Path(directory, "examples.html")
            with patch.object(sys, "argv", ["formats", "--preview", str(target)]), redirect_stdout(StringIO()):
                trial.main()
                data = target.read_text(encoding="utf-8")
                self.assertNotIn("<script", data)
                self.assertIn("default-src 'none'", data)
                self.assertNotIn("Never transcribe", data)
                self.check_overlays(data)
                self.assertEqual(data.count('type="radio"'), 3)
                with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit) as raised:
                    trial.main()
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("already exists", err.getvalue())
                self.assertNotIn("Traceback", err.getvalue())
                with patch.object(Path, "exists", side_effect=OSError), redirect_stderr(StringIO()) as err, \
                        self.assertRaises(SystemExit) as raised:
                    trial.main()
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("Cannot access the preview path", err.getvalue())
                self.assertEqual(target.read_text(encoding="utf-8"), data)
                self.assertEqual(list(Path(directory).iterdir()), [target])
