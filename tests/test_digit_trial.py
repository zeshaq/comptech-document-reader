"""Check the seven illustrated examples against their actual reading pixels."""
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from reader import digit_shapes, digits, png
from trials import digits as trial

ENABLED = importlib.util.find_spec("PIL") and all(
    (digit_shapes.FONT_ROOT / (name+".ttf")).is_file() for name in digit_shapes.FONTS)
if ENABLED:
    from PIL import features
    ENABLED = features.check("raqm")


@unittest.skipUnless(ENABLED, "requires local Noto fonts, Pillow and RAQM")
class DigitPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = trial.example()

    def test_exact_ink_and_evidence(self):
        w, h, pixels = png.decode(self.data["page"])
        self.assertEqual((w, h), trial.SIZE)
        lines, results = [], []
        self.assertEqual(len(self.data["items"]), 7)
        for i, (item, example) in enumerate(zip(self.data["items"], trial.EXAMPLES, strict=True)):
            en, bn, printed, raw, score = example
            self.assertEqual(item["title"], (en, bn))
            word, check = item["word"], item["check"]
            self.assertEqual((word["text"], word["confidence"]), (raw, score))
            self.assertEqual((check["line_index"], check["word_index"]), (i, 0))
            self.assertEqual(check["observed"], digits.describe(raw))
            if "candidate" in check:
                self.assertEqual(check["candidate"]["text"], printed)
            else:
                self.assertNotIn("indices", check)
            results.append(check.get("change", check.get("reason", check["status"])))
            lines.append(dict(text=raw, words=[word]))
            l, t, r, b = word["box"]["bounds"]
            x, y, sample = png.decode(item["crop"])
            self.assertEqual((x, y), (r-l+18, b-t+18))
            self.assertEqual(sample, b"".join(pixels[j*w+l-9:j*w+r+9] for j in range(t-9, b+9)))
            for edge in (pixels[t*w+l:t*w+r], pixels[(b-1)*w+l:(b-1)*w+r],
                         pixels[t*w+l:b*w+l:w], pixels[t*w+r-1:b*w+r-1:w]):
                self.assertLess(min(edge), 245)
        self.assertEqual(results, ["value_and_script", "script", "agrees", "non_digit",
                                   "ambiguous", "low_contrast", "segmentation"])
        measured = digits.compare_page(w, h, pixels, lines, lambda: None)
        self.assertEqual([item["check"] for item in self.data["items"]], measured["items"])

    def test_browser_payload_matches_check_and_local_script_hash(self):
        html = trial.build(self.data)
        src, = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
        digest = b64encode(sha256(src.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        self.assertIn("connect-src 'none'", html)
        raw, = re.findall(r'application/json">(.*?)</script>', html, re.DOTALL)
        self.assertEqual(json.loads(raw), json.loads(json.dumps(self.data)))
        self.assertNotIn("</script><script>bad", trial.build(dict(self.data, x="</script><script>bad")))

    def test_explanations_cannot_drift_from_generated_results(self):
        for i, changes in [(1, dict(status="inconclusive", reason="geometry")),
                           (1, dict(indices=[1])), (0, dict(change="script")),
                           (2, dict(line_index=1)), (3, dict(candidate={"text": "111"})),
                           (4, dict(reason="segmentation")), (5, dict(reason="unavailable"))]:
            data = deepcopy(self.data)
            data["items"][i]["check"].update(changes)
            with self.assertRaises(ValueError):
                trial.build(data)

    def test_cli_refuses_overwrite_and_bad_paths(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"exists.html"
            path.write_text("private")
            for invalid in (path, path.with_suffix(".pdf"), path/"missing.html",
                            Path(tmp)/("x"*260+".html")):
                outcome = subprocess.run([sys.executable, "-B", "-m", "trials.digits", "--preview", str(invalid)],
                                         capture_output=True, timeout=15)
                self.assertEqual(outcome.returncode, 2)
                self.assertNotIn(b"Traceback", outcome.stderr)
            self.assertEqual(path.read_text(), "private")
            self.assertEqual(list(Path(tmp).iterdir()), [path])
