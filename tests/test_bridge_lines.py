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
from reader import layout, png
from reader.gateway import GatewayError


BUDGET = api.Limits(calls=5)


class LineTrialTests(unittest.TestCase):
    def check_page_ink(self, width, pixels, bands):
        """Account for each ink pixel on the prepared page exactly once."""
        unclaimed = {i for i, shade in enumerate(pixels) if shade != 255}
        count = len(unclaimed)
        previous = 0
        for top, bottom, boxes in bands:
            self.assertTrue(previous <= top < bottom <= len(pixels)//width)
            previous = bottom
            edge = 0
            for box in boxes:
                self.assertTrue(all(type(v) is int for v in box))
                left, first, right, last = box
                self.assertTrue(edge <= left < right <= width and top <= first < last <= bottom)
                edge = right
                ink = {y*width+x for y in range(first, last) for x in range(left, right)
                       if pixels[y*width+x] != 255}
                self.assertTrue(ink and ink <= unclaimed)
                unclaimed.difference_update(ink)
                xs = [i % width for i in ink]
                self.assertEqual(box, [min(xs), min(ink)//width, max(xs)+1, max(ink)//width+1])
        self.assertEqual(len(unclaimed), 0, "Ink outside the labelled words")
        return count

    def test_frozen_word_boxes_account_for_every_ink_pixel_without_fonts(self):
        raw = Path(line_inputs.__file__).with_name("stand_in_words.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), "49191fc77d5657e05b8ed6469e47c819648799207d5a154c7b2612f242960e14")
        labels = json.loads(raw)
        inputs = line_inputs.approved()
        words = ink = 0
        for name, ref, original in check.pages():
            self.assertEqual(check.check_page(name, ref, original), len(ref["lines"]))
            page = inputs.pop(name)
            self.assertEqual((page["turn"], page["source"]), (ref["clockwise"], ref["image_sha256"]))
            copy, pixels = layout.prepare_with_pixels(*png.decode(original), page["turn"])
            self.assertEqual(freeze.digest(copy["image_base64"]), page["prepared"])
            width = copy["width"]
            bands = []
            for i, (crop, line) in enumerate(zip(page["crops"], ref["lines"], strict=True)):
                top, bottom, key = crop
                self.assertEqual(freeze.digest(layout.line_png(width, pixels, top, bottom)), key)
                src, index, boxes = labels.pop(key)
                self.assertEqual((src, index, len(boxes)), (name, i, len(line["text"].split())))
                self.assertEqual([boxes[0][0], min(b[1] for b in boxes),
                                  boxes[-1][2], max(b[3] for b in boxes)], line["bounds"])
                bands.append((top, bottom, boxes))
                words += len(boxes)
            ink += self.check_page_ink(width, pixels, bands)
            if name == "mixed-birds":
                # Losing the right edge of this word removes only one
                # antialiased pixel, still almost as light as the paper.
                box = bands[3][2][1]
                self.assertEqual(box, [151, 160, 314, 194])
                edge = [(y, pixels[y*width+313]) for y in range(160, 194) if pixels[y*width+313] != 255]
                self.assertEqual(edge, [(170, 253)])
                box[2] -= 1
                with self.assertRaisesRegex(AssertionError, "Ink outside"):
                    self.check_page_ink(width, pixels, bands)
        self.assertEqual((inputs, labels, words, ink), ({}, {}, 110, 99648))

    def test_word_coverage_detects_a_missing_edge_and_loose_or_duplicate_bounds(self):
        row = bytes([254, 0, 255])
        self.assertEqual(self.check_page_ink(3, row, [(0, 1, [[0, 0, 2, 1]])]), 2)
        with self.assertRaisesRegex(AssertionError, "Ink outside"):
            self.check_page_ink(3, row, [(0, 1, [[1, 0, 2, 1]])])
        for boxes in ([[0, 0, 3, 1]], [[0, 0, 2, 1], [1, 0, 2, 1]]):
            with self.assertRaises(AssertionError):
                self.check_page_ink(3, row, [(0, 1, boxes)])

    @unittest.skipUnless(find_spec("PIL"), "Rebuilding the independent word ink requires Pillow")
    def test_rebuild_crop_pins_and_independent_word_layers(self):
        from PIL import __version__, features
        from bench.line_pages.generate import FONTS
        if not features.check("raqm") or not all(
                (FONTS / f"Noto{family}{lang}-{weight}.ttf").is_file()
                for family in ("Sans", "Serif") for lang in ("", "Bengali") for weight in ("Regular", "Bold")):
            self.skipTest("Rebuilding the frozen layers requires RAQM and Noto")
        # Only the original rendering toolchain can serve as a byte-for-byte
        # reproduction check. Every environment checks the stored pixels above.
        renderer = (__version__, features.version("raqm"), features.version("freetype2"))
        if renderer != ("10.2.0", "0.10.1", "2.13.2"):
            self.skipTest("Exact regeneration requires Pillow 10.2.0, RAQM 0.10.1 and FreeType 2.13.2")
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
