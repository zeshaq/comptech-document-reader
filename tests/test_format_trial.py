"""Check the five public synthetic examples independently of the web preview."""
import base64
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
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
                images = re.findall('src="data:image/png;base64,([^"]+)"', data)
                self.assertEqual(len(images), 6)
                self.assertTrue(all(base64.b64decode(img, validate=True).startswith(png.SIGNATURE)
                                    for img in images))
                self.assertEqual(data.count('type="radio"'), 3)
                with self.assertRaises(FileExistsError):
                    trial.main()
                self.assertEqual(target.read_text(encoding="utf-8"), data)
                self.assertEqual(list(Path(directory).iterdir()), [target])
