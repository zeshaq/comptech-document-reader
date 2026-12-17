"""A page is the unit of validation, even when each line has its own receipt."""
from base64 import b64decode
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from bench.bridge import contract as api, freeze, line_inputs
from bench.line_pages import check
from reader import layout
from reader.gateway import GatewayError


BUDGET = api.Limits(calls=5)


class LineTrialTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("PIL"), "Rebuilding the independent word ink requires Pillow")
    def test_rebuild_crop_pins_and_independent_word_layers(self):
        from PIL import features
        from bench.line_pages.generate import FONTS
        if not features.check("raqm") or not all(
                (FONTS / f"Noto{family}{lang}-{weight}.ttf").is_file()
                for family in ("Sans", "Serif") for lang in ("", "Bengali") for weight in ("Regular", "Bold")):
            self.skipTest("Rebuilding the frozen layers requires RAQM and Noto")
        rebuilt = freeze.fixtures()
        root = Path(line_inputs.__file__).parent
        for name, data in rebuilt.items():
            self.assertTrue(freeze.serialise(data) == (root/name).read_bytes())
        self.assertEqual(sum(len(row[2]) for row in rebuilt["stand_in_words.json"].values()), 110)

    def test_unapproved_manifest(self):
        raw = line_inputs.fixture(api.NORTH, "en-walk")
        with patch.object(Path, "read_bytes", return_value=b"{}"), self.assertRaisesRegex(GatewayError, "invalid_request"):
            api.prepare(raw, api.NORTH, BUDGET)

    def test_all_approved_inputs_and_exact_preflight(self):
        costs = [16874, 20691, 18560, 23089, 21869, 21315]
        for account in api.ACCOUNTS:
            for (name, ref, source), expected in zip(check.pages(), costs, strict=True):
                raw = line_inputs.fixture(account, name)
                self.assertEqual(json.loads(raw)["image_base64"], source)
                with self.assertRaisesRegex(GatewayError, "^page_limit$"):
                    api.prepare(raw, account)
                page = api.prepare(raw, account, BUDGET)
                amount = sum(p.reserved for p in page.parts)
                self.assertEqual(expected, amount)
                self.assertEqual(len(page.parts), len(ref["lines"]))
                self.assertEqual(page.clockwise, ref["clockwise"])
                prior = 0
                for index, part in enumerate(page.parts):
                    body = json.loads(part.body)
                    meta = body["metadata"]
                    self.assertEqual(meta["reader_version"], "lab-3")
                    self.assertEqual(meta["line_index"], index)
                    self.assertEqual((meta["call_id"], meta["correlation_id"]), (page.call_id, page.correlation_id))
                    self.assertEqual(meta["copy_version"], part.version)
                    self.assertRegex(part.version, "^"+page.version+"-line-v1-[0-9a-f]{32}-"+str(index)+"$")
                    self.assertEqual(part.version.rsplit("-",1)[0], page.parts[0].version.rsplit("-",1)[0])
                    image = body["messages"][0]["content"][1]["image_url"]["url"].split(",")[1]
                    approved = line_inputs.approved()[name]["crops"][index]
                    self.assertEqual([part.top, part.bottom, sha256(b64decode(image)).hexdigest()], approved)
                    self.assertTrue(prior <= part.top < part.bottom <= page.height)
                    prior = part.bottom
                api.prepare(raw, account, api.Limits(len(page.parts), amount, amount))
                for limits in (api.Limits(len(page.parts)-1), api.Limits(5, amount-1), api.Limits(5, amount, amount-1)):
                    with self.assertRaisesRegex(GatewayError, "^page_limit$"):
                        api.prepare(raw, account, limits)
        self.assertEqual(sum(costs), 122398)

    def test_all_approved_same_slot_swaps_fail_locally(self):
        buckets = {}
        for name, _, _ in check.pages():
            raw = line_inputs.fixture(api.NORTH, name)
            page = api.prepare(raw, api.NORTH, BUDGET)
            for part in page.parts:
                url = json.loads(part.body)["messages"][0]["content"][1]["image_url"]["url"]
                buckets.setdefault((page.clockwise, part.index), []).append((raw, url.split(",")[1]))
        swaps = 0
        original = layout.line_png
        for (_, slot), entries in buckets.items():
            for raw, image in entries:
                for _, other in entries:
                    if other == image:
                        continue
                    def swapped(*args):
                        correct = original(*args)
                        return other if correct == image else correct
                    with patch.object(layout, "line_png", swapped), self.assertRaisesRegex(GatewayError, "invalid_request"):
                        api.prepare(raw, api.NORTH, BUDGET)
                    swaps += 1
        self.assertEqual((len(buckets), swaps), (19, 26))

    def test_source_version_turn_and_bands_are_bound(self):
        a = json.loads(line_inputs.fixture(api.NORTH,"mixed-birds"))
        b = json.loads(line_inputs.fixture(api.NORTH,"mixed-club"))
        for changes in (dict(clockwise=0), dict(operation="printed"), dict(operation="scan-lines"),
                        dict(prepare=False), dict(image_base64=b["image_base64"]),
                        dict(document_version=b["document_version"])):
            with self.assertRaisesRegex(GatewayError, "invalid_request"):
                api.prepare(json.dumps(dict(a, **changes)).encode(), api.NORTH, BUDGET)
        for fake in (None, [], [(0, 1)]*33, [(0, 90)]*5, [(0, 1)]*4):
            with patch.object(layout, "line_bands", return_value=fake), self.assertRaises(GatewayError):
                api.prepare(json.dumps(a).encode(), api.NORTH, BUDGET)
