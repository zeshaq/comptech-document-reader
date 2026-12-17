import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from bench import evaluate
from lab import fixture, gateway, running
from reader import engine, png


def image(name):
    return base64.b64encode((evaluate.HOLDOUT / f"{name}.png").read_bytes()).decode()


class HoldoutTests(unittest.TestCase):
    def test_images_and_reference_checksums(self):
        _, refs = evaluate.references()
        self.assertEqual(set(refs), {"en-01", "en-02", "bn-01", "bn-02"})
        for name, (language, text) in refs.items():
            self.assertEqual(png.validate(image(name)), (920, 372))
            self.assertEqual(len(text.splitlines()), 5)
            self.assertEqual(language, name[:2])


@unittest.skipUnless(evaluate.SOURCE.is_dir(), "Requires the local Bengali AI Git pin")
class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))

    def save(self, name, result):
        (self.directory / f"{name}.json").write_text(json.dumps(result))

    def test_reader_response_omitted_lines_and_pages(self):
        fake = self.enterContext(running(gateway()))
        # The stand-in returns only the title. No references enter the request.
        def token(text, left, right):
            return dict(text=text, script="Latin", bounds=[left, 24, right, 61], confidence=0.9)

        fake.page["lines"] = [dict(token("Seed library notice", 37, 365), words=[
            token("Seed", 37, 118), token("library", 129, 246), token("notice", 257, 365)])]
        request = dict(fixture("request"), image_base64=image("en-01"), call_id="en-01")
        start = time.monotonic()
        status, result = engine.read(json.dumps(request), "lab-a", fake.server_port, start + 2, start)
        self.assertEqual(status, 200)
        self.assertNotIn("Seed library", json.dumps(fake.calls))
        self.save("en-01", result)
        self.save("bn-01", engine.failure("timeout", reader_version=engine.VERSION)[1])
        report = evaluate.evaluate(self.directory)
        self.assertEqual(report["source"], "scripted")
        self.assertEqual(report["model_version"], "fake-1")
        self.assertEqual(report["live_model_accuracy"], "unmeasured")
        self.assertEqual(report["pages"]["en-01"]["edits"], 29)
        self.assertEqual(report["pages"]["en-02"]["status"], "missing")
        self.assertEqual(report["pages"]["bn-01"]["status"], "failure")
        self.assertEqual(report["english_words"]["error_rate"], 58 / 61)
        self.assertEqual(report["bangla_graphemes"]["error_rate"], 1.0)

    def test_extras_and_versions(self):
        response = fixture("response")
        _, refs = evaluate.references()
        for name, (_, text) in refs.items():
            lines = [dict(text=line) for line in text.splitlines()]
            self.save(name, dict(response, lines=lines))
        self.assertEqual(evaluate.evaluate(self.directory)["bangla_graphemes"]["edits"], 0)
        self.save("bn-03", dict(response, lines=[dict(text="শিক্ষা")]))
        self.save("en-02", dict(response, lines=[dict(text=refs["en-02"][1]), dict(text="extra")]))
        report = evaluate.evaluate(self.directory)
        self.assertTrue(report["pages"]["bn-03"]["extra"])
        self.assertEqual(report["bangla_graphemes"]["error_rate"], 2 / 197)
        self.assertEqual(report["english_words"]["error_rate"], 1 / 61)
        self.save("bn-03", dict(response, model_version="different"))
        with self.assertRaisesRegex(ValueError, "model_version"):
            evaluate.evaluate(self.directory)

    def test_order_and_normalization(self):
        gcer = evaluate.load_gcer()
        self.assertEqual(evaluate.measure(gcer, "en", "A B", "B A")["edits"], 2)
        self.assertEqual(evaluate.measure(gcer, "bn", "কো\nশিক্ষা।", "কো  শিক্ষা৷")["edits"], 0)
        self.assertEqual(evaluate.measure(gcer, "bn", "শিক্ষা", "শি")["edits"], 1)
