"""The local viewer has no live provider or user document inputs."""
import base64
from hashlib import sha256
from html.parser import HTMLParser
from importlib.util import find_spec
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from reader import layout, png

if find_spec("PIL"):
    from PIL import features
    from ui import build, invoice


class BundleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.in_script = False
        self.external = []
        self.policy = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            self.scripts.append("")
            self.in_script = True
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]
        for key, value in attrs.items():
            if key.startswith("on") or (key in ("href", "src") and not value.startswith("#")):
                self.external.append((key, value))

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            self.scripts[-1] += data


@unittest.skipUnless(
    find_spec("PIL") and features.check("raqm") and all(
        (invoice.FONTS / f"{family}-{weight}.ttf").is_file()
        for family in ("NotoSans", "NotoSansBengali") for weight in ("Bold", "Regular")
    ), "Requires Pillow with RAQM and Noto Sans and Noto Sans Bengali"
)
class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(socket.socket, "connect", side_effect=AssertionError("Network attempt")):
            cls.html = build.render()
        cls.parser = BundleParser()
        cls.parser.feed(cls.html)
        cls.examples = {page["key"]: page for page in json.loads(cls.parser.scripts[0])}

    def test_offline_policy_and_reproducible_build(self):
        self.assertEqual(sha256(self.html.encode()).digest(), sha256(build.render().encode()).digest())
        self.assertEqual(len(self.parser.scripts), 2)
        self.assertEqual(self.parser.external, [])
        script_hash = sha256(self.parser.scripts[1].encode()).digest()
        digest = base64.b64encode(script_hash).decode()
        for rule in ("default-src 'none'", "connect-src 'none'", "img-src data:",
                     "script-src 'sha256-" + digest + "'"):
            self.assertIn(rule, self.parser.policy)
        self.assertFalse("{{" in self.html)
        self.assertFalse("idempotency_key" in self.html)

    def test_inert_data_and_no_overwrite(self):
        value = ["</script><script>bad()</script>", "<!--", "বাংলা ১২৩"]
        encoded = build.embedded(value)
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded), value)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "preview.html"
            path.write_text("keep this")
            with patch("sys.argv", ["build", str(path)]), patch("sys.stderr"), self.assertRaises(SystemExit):
                build.main()
            self.assertEqual(path.read_text(), "keep this")

    def test_fail_closed_on_changed_archive_or_missing_shaper(self):
        with TemporaryDirectory() as directory, patch.object(build, "TRIALS", Path(directory)):
            path = Path(directory, "printed")
            path.mkdir()
            (path / "reference.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Unexpected archive"):
                list(build.archived("printed", build.PRINTED))
        with patch.object(features, "check", return_value=False), self.assertRaisesRegex(RuntimeError, "RAQM"):
            invoice.draw_invoice()

    def test_scripted_and_archived_sources_stay_distinct(self):
        demo = self.examples["bookshop"]
        self.assertEqual(demo["run"], dict(kind="script", model="scripted-ocr",
                                            version="fake-1", reader="lab-3"))
        w, h, data = png.decode(demo["original"]["image"])
        copy = layout.prepare(w, h, data)
        self.assertEqual(demo["copy"]["image"], copy["image_base64"])
        tokens = [t for line in demo["lines"] for t in line]
        self.assertEqual((len(demo["lines"]), len(tokens)), (12, 41))
        self.assertTrue(all(w["score"] == "0.96" and w["iou"] == 1 for w in tokens))
        self.assertEqual(tokens[18]["text"], "গল্পের")
        count = 0
        for key, page in self.examples.items():
            if key == "bookshop":
                continue
            directory = build.TRIALS / page["run"]["kind"]
            record = json.loads((directory / (key + ".result.json")).read_bytes())
            raw = json.loads(record["answer"].removeprefix("```json").removesuffix("```"))
            words = [w for line in page["lines"] for w in line]
            self.assertEqual(len(words), len(raw["words"]))
            self.assertEqual(page["run"]["usage"], record["usage"])
            self.assertEqual(page["run"]["model"], record["model"])
            self.assertEqual(base64.b64decode(page["original"]["image"]),
                             (directory / (key + ".png")).read_bytes())
            for word, expected in zip(words, raw["words"], strict=True):
                self.assertEqual([word["text"], *word["box"]["copy"], float(word["score"])], expected)
            count += len(words)
        self.assertEqual((len(self.examples), count), (8, 116))

    def test_rotated_image_and_known_archived_errors(self):
        page = self.examples["rotated"]
        self.assertEqual(page["original"]["size"], [480, 800])
        self.assertEqual(page["lines"][0][0]["box"]["original"], [44, 604, 84, 726])
        word = self.examples["faded"]["lines"][1][0]
        self.assertEqual((word["text"], word["expected"], word["score"]), ("রিসদ", "রসিদ", "0.95"))
        self.assertAlmostEqual(word["iou"], 0.75527, places=4)
        self.assertTrue(all(w["text"] == w["expected"] and w["iou"] < 0.5
                            for line in self.examples["mixed"]["lines"] for w in line))
