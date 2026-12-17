"""The local viewer has no live provider or user document inputs."""
import base64
from hashlib import sha256
from html.parser import HTMLParser
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from reader import colour_png, layout, png, scan

if find_spec("PIL"):
    from PIL import Image, features
    from bench import workshop
    from ui import benchmarks, build, invoice, notice


class BundleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.in_script = False
        self.external = []
        self.policy = None
        self.interface = []
        self.label = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.label = "data-ui" in attrs
        if attrs.get("id") != "language":
            self.interface.extend(attrs[k] for k in ("aria-label", "placeholder", "title") if k in attrs)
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
        if self.label:
            self.interface.append(data)
            self.label = False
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

    def test_static_labels_and_all_sample_titles_are_bilingual(self):
        catalog = build.translations()
        required = self.parser.interface.copy()
        for sample in self.examples.values():
            required.extend([sample["title"], sample["language"]])
            required.extend(trial["title"] for trial in sample.get("trials", {}).values())
        self.assertGreater(len(required), 90)
        for field in set(required):
            self.assertIn(field, catalog)
            self.assertRegex(catalog[field], r"[\u0980-\u09ff]")
        self.assertIn(build.embedded(catalog), self.parser.scripts[1])
        self.assertNotIn("/*BENGALI*/", self.parser.scripts[1])

    def test_reject_duplicate_translation_missing_value_and_changed_markers(self):
        for bad in ('{"a":"b","a":"c"}', '{"Token {0}":"শব্দ {1}"}',
                    '{"a":" "}', '{"{0} of {1}":"{1}"}', '{"a":true}'):
            with patch.object(Path, "read_text", return_value=bad), self.assertRaises(ValueError):
                build.translations()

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
            if page["run"]["kind"] not in ("printed", "scans"):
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
        self.assertEqual(count, 116)
        self.assertEqual(list(self.examples), [
            "bookshop", "notice", "workshop", "bangla", "english", "mixed", "rotated",
            "faded", "dense", "form", "mixed-birds", "mixed-club", "bn-festival",
            "bn-faded", "en-kite", "en-walk"])

    def test_workshop_previews_and_labels(self):
        page = self.examples["workshop"]
        self.assertEqual(page["conversion"], "png-white-v1")
        self.assertEqual(page["version"], "contrast-v1")
        self.assertEqual(page["run"], dict(kind="script", model="scripted-ocr", version="fake-1", reader="lab-3"))
        self.assertEqual(page["initial"], "original")
        original, labels = workshop.draw()
        source = workshop.encode(original)
        self.assertNotIn(base64.b64encode(source).decode("ascii"), self.html)
        with Image.open(BytesIO(base64.b64decode(page["original"]["image"]))) as image:
            self.assertEqual((image.mode, image.size), ("RGB", original.size))
            self.assertTrue(image.tobytes() == workshop.display(original).tobytes())
            self.assertEqual(image.getpixel((0, 400)), (255, 255, 255))
        derived = colour_png.convert(source, deadline=time.monotonic()+5)
        copy = layout.prepare(*png.decode(derived.image_base64))
        self.assertEqual(page["copy"]["image"], copy["image_base64"])
        words = [w for line in page["lines"] for w in line]
        self.assertEqual((len(page["lines"]), len(words), words[page["focus"]]["text"]), (5, 20, "নৌকা"))
        for w, label in zip(words, [v for line in labels for v in line["words"]], strict=True):
            self.assertEqual((w["text"], w["expected"], w["score"]), (label["text"], label["text"], "0.93"))
            self.assertEqual(w["box"], dict(original=label["bounds"], copy=label["bounds"]))
            self.assertEqual(w["box"], w["reference"])
        with patch.object(workshop, "draw", return_value=workshop.draw(dark_shadow=True)):
            with self.assertRaisesRegex(ValueError, "five labelled bands"):
                build.colour_notice()

    def test_rotated_image_and_known_archived_errors(self):
        page = self.examples["rotated"]
        self.assertEqual(page["original"]["size"], [480, 800])
        self.assertEqual(page["lines"][0][0]["box"]["original"], [44, 604, 84, 726])
        word = self.examples["faded"]["lines"][1][0]
        self.assertEqual((word["text"], word["expected"], word["score"]), ("রিসদ", "রসিদ", "0.95"))
        self.assertAlmostEqual(word["iou"], 0.75527, places=4)
        self.assertTrue(all(w["text"] == w["expected"] and w["iou"] < 0.5
                            for line in self.examples["mixed"]["lines"] for w in line))

    def test_notice_preserves_actual_ink_and_envelopes(self):
        page = self.examples["notice"]
        source, tokens, points = notice.sheet()
        w, h = page["original"]["size"]
        self.assertEqual((w, h), (800, 914))
        self.assertEqual(page["run"]["reader"], "lab-4")
        # A second independently measured Noto rendering changes the best
        # slope by one pixel. Bind it to that exact raster, never to a library
        # version or a tolerance on the returned geometry.
        other_rendering = sha256(source).hexdigest() == "c79a737c2bc77f252b73aa05b33b31c15498041577dabb1672d194340a008454"
        rise = 37 if other_rendering else 36
        self.assertEqual(page["copy"]["size"], [w, h+rise])
        self.assertEqual(png.decode(page["original"]["image"]), (w, h, source))
        other = scan.prepare(w, h, source)
        self.assertEqual(page["transform"]["rise"], rise)
        self.assertTrue(other.image_base64 == page["copy"]["image"])
        self.assertEqual([region["copy"] for region in page["regions"]], other.regions)
        self.assertEqual(len(page["regions"]), 42)
        for region in page["regions"]:
            self.assertEqual(region["original"], other.geometry.original(region["copy"]))
        words = [word for line in page["lines"] for word in line]
        self.assertEqual((len(page["lines"]), len(words)), (9, 40))
        self.assertEqual(words[page["focus"]]["text"], "গল্প")
        self.assertEqual(words[19]["reference"]["original"], [362, 474, 412, 501])
        self.assertEqual(words[19]["box"]["original"],
                         [362, 473, 412, 502] if other_rendering else [362, 472, 412, 503])
        self.assertAlmostEqual(words[19]["source_iou"], 27/(29 if other_rendering else 31))
        for word, (_, text, _), ink in zip(words, tokens, points, strict=True):
            self.assertEqual(word["text"], text)
            self.assertEqual(word["score"], "0.92")
            self.assertEqual(word["iou"], 1)
            for key, pixels in (("original", ink), ("copy", [(x, y+round(rise*x/799)) for x, y in ink])):
                xs, ys = zip(*pixels)
                self.assertEqual(word["reference"][key], [min(xs), min(ys), max(xs)+1, max(ys)+1])
            self.assertEqual(word["box"]["original"], other.geometry.original(word["box"]["copy"]))
        self.assertFalse("scan-line-v1-" in self.html)

    def test_shifted_geometry_requires_independent_source_bounds(self):
        copy = dict(transform=dict(upright_width=31, upright_height=8, rise=2),
                    width=31, height=10, clockwise=90)
        self.assertEqual(build.source_size(copy), [8, 31])
        with self.assertRaises(ValueError):
            build.word("a", 0.8, [0, 2, 31, 5], "a", [0, 2, 31, 5], copy)
        with self.assertRaises(ValueError):
            build.word("a", 0.8, [0, 2, 31, 5], "a", [0, 2, 31, 5], copy,
                       reported_source=[0, 0, 9, 31], reference_source=[2, 0, 3, 31])

    def test_text_only_runs_use_real_crops_and_no_word_claims(self):
        trials = [p for p in self.examples.values() if p["run"]["kind"] == "text"]
        self.assertEqual(len(trials), 6)
        self.assertEqual(sum(len(p["crops"]) for p in trials), 28)
        differences = []
        for page in trials:
            self.assertNotIn("lines", page)
            self.assertNotIn("regions", page)
            for name in ("base", "v1"):
                run = page["trials"][name]
                self.assertEqual(run["revision"], benchmarks.MODELS[name]["revision"])
                self.assertIsInstance(run["whole"], str)
                for result, crop in zip(run["outputs"], page["crops"], strict=True):
                    self.assertIsInstance(result, str)
                    self.assertEqual(set(crop), {"key", "copy", "original", "expected"})
                    self.assertEqual(crop["copy"][::2], [0, page["copy"]["size"][0]])
                    expected = layout.original_bounds(crop["copy"], *page["copy"]["size"], page["angle"])
                    self.assertEqual(crop["original"], expected)
                    if result != crop["expected"]:
                        differences.append((name, crop["key"]))
        self.assertEqual(differences, [("v1", f"mixed-birds-{i}") for i in range(1, 5)])
        birds = self.examples["mixed-birds"]
        self.assertEqual(birds["crops"][1]["original"], [156, 0, 215, 530])
        self.assertEqual(birds["crops"][1]["copy"], [0, 63, 530, 122])
        self.assertEqual(birds["trials"]["base"]["outputs"][1], "চড়ুই Sparrow ২১")
        self.assertEqual(birds["trials"]["v1"]["outputs"][1], "চড়ুই Sparrow 21")
        self.assertEqual(self.examples["mixed-club"]["trials"]["v1"]["whole"], "পাইচক্র Book club")
        self.assertIn("চিত্রাক্ষন", self.examples["bn-faded"]["trials"]["base"]["whole"])

    def test_text_only_archive_rejects_changed_content(self):
        raw = benchmarks.EXTRACT.read_bytes()
        with patch.object(Path, "read_bytes", return_value=raw+b" "):
            with self.assertRaisesRegex(ValueError, "Changed text-only extract"):
                list(benchmarks.samples())
        with patch.object(benchmarks, "inputs", return_value=({}, {})):
            with self.assertRaisesRegex(ValueError, "Benchmark images changed"):
                list(benchmarks.samples())
        with self.assertRaisesRegex(ValueError, "Unexpected predictions file"):
            benchmarks.extract(benchmarks.EXTRACT, benchmarks.EXTRACT)
