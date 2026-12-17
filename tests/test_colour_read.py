"""Synthetic colour notice through the unchanged loopback lab-3 operation."""
from base64 import b64decode, b64encode
from copy import deepcopy
from fractions import Fraction
from importlib.util import find_spec
from io import BytesIO
import json
import struct
import time
import unittest
from unittest.mock import patch

from colour_samples import paper
from lab import ReadCase, fixture
from reader import colour_png, layout, png

if find_spec("PIL"):
    from PIL import Image, ImageChops, features
    from bench import workshop


def grey(page):
    # Reference from the unencoded samples, without the Reader decoder.
    table = {key: paper(*key) for _, key in page.getcolors(4096)}
    pixels = bytes(map(table.__getitem__, struct.iter_unpack("4B", page.tobytes())))
    return Image.frombytes("L", page.size, pixels)


def decode(encoded):
    with Image.open(BytesIO(b64decode(encoded, validate=True)), formats=["PNG"]) as im:
        if im.mode != "L" or im.info or im.n_frames != 1:
            raise AssertionError("Unexpected lab image")
        return im.copy()


def turned(image, clockwise):
    # The input needs a counterclockwise turn so the Reader restores it.
    return image.rotate(clockwise, expand=True)


def source_box(rect, angle):
    mask = Image.new("1", workshop.SIZE)
    mask.paste(1, tuple(rect))
    return list(turned(mask, angle).getbbox())


def script(lines):
    def reply(request):
        meta = request["metadata"]
        i = meta["line_index"]
        top, _ = workshop.BANDS[i]
        line = deepcopy(lines[i])
        for item in (line, *line["words"]):
            x, y, xx, yy = item["bounds"]
            item["bounds"] = [x, y-top, xx, yy-top]
        return dict(page=1, copy_version=meta["copy_version"], lines=[line])
    return reply


@unittest.skipUnless(
    find_spec("PIL") and features.check("raqm") and all(
        (workshop.FONTS / name).is_file()
        for name in ("NotoSans-Bold.ttf", "NotoSans-Regular.ttf", "NotoSansBengali-Bold.ttf")
    ), "The colour notice needs Pillow, RAQM and Noto Sans"
)
class WorkshopTests(ReadCase):
    @classmethod
    def setUpClass(cls):
        cls.page, cls.lines = workshop.draw()
        cls.input_grey = grey(cls.page)
        low, high = cls.input_grey.getextrema()
        cls.scale = [max(0, min(255, round(Fraction((v-low)*255, high-low)))) for v in range(256)]
        cls.prepared = cls.input_grey.point(cls.scale)

    def setUp(self):
        super().setUp()
        self.fake.page = script(self.lines)

    def submit(self, source, caller, angle, *, cancelled=lambda: False, deadline=None):
        # Test caller. Keep source identity and settings with the caller.
        if deadline is None:
            deadline = time.monotonic()+2
        lab_input = colour_png.convert(source, deadline=deadline, cancelled=cancelled)
        suffix = f"{caller}-{angle}"
        request = dict(self.req, operation="printed-lines", prepare=True, clockwise=angle,
                       image_base64=lab_input.image_base64, document_version=f"workshop-{angle}-{lab_input.conversion}",
                       call_id="read-"+suffix, correlation_id="job-"+suffix, idempotency_key="submit-"+suffix)
        if caller == "lab-b":
            request.update(installation="south", product="DataMesh", feature="AIX-021")
        if cancelled():
            raise InterruptedError
        remaining = int((deadline-time.monotonic())*1000)
        if remaining < 1:
            raise TimeoutError
        request.update(timeout_ms=min(2000, remaining))
        return request, self.post(request, caller)

    def test_profile_turns_crops_and_evidence(self):
        self.assertEqual([line["text"] for line in self.lines],
                         ["নদীর পাঠশালা Riverside School", "কাগজের নৌকা বানাই", "Paper Boat Workshop",
                          "শনিবার ১২ জুন ২০২৭ 10 AM", "নীল কক্ষ Blue Room"])
        versions = set()
        for caller in ("lab-a", "lab-b"):
            for angle in (0, 90, 180, 270):
                with self.subTest(caller=caller, angle=angle):
                    source = workshop.encode(turned(self.page, angle))
                    before = len(self.fake.calls)
                    req, (status, page) = self.submit(source, caller, angle)
                    self.assertEqual(status, 200)
                    self.assertEqual(page["status"], "success")
                    self.assertEqual(page["reader_version"], "lab-3")
                    self.assertLess(req["timeout_ms"], 2000)
                    self.assertEqual((page["call_id"], page["correlation_id"]),
                                     (req["call_id"], req["correlation_id"]))
                    self.assertEqual(decode(req["image_base64"]), turned(self.input_grey, angle))
                    self.assertNotIn(req["document_version"], json.dumps(page))
                    copy = page["reading_copy"]
                    version = f"contrast-v1-cw{angle}" if angle else "contrast-v1"
                    self.assertEqual((copy["copy_version"], page["copy_version"]), (version, version))
                    self.assertEqual(decode(copy["image_base64"]), self.prepared)
                    calls = self.fake.calls[before:]
                    self.assertEqual(len(calls), 5)
                    self.assertEqual(page["usage"]["total_tokens"], 160)
                    groups = zip(workshop.BANDS, self.lines, page["lines"], calls, copy["line_crops"],
                                 page["gateway_calls"], strict=True)
                    for i, ((y, stop), label, line, (path, sent), crop, receipt) in enumerate(groups):
                        self.assertEqual(path, "/v1/chat/completions")
                        meta = sent["metadata"]
                        for field in ("installation", "product", "feature", "call_id", "correlation_id"):
                            self.assertEqual(meta[field], req[field])
                        self.assertEqual((meta["reader_version"], meta["line_index"]), ("lab-3", i))
                        key = meta["copy_version"]
                        self.assertRegex(key, rf"^{version}-line-v1-[0-9a-f]{{32}}-{i}$")
                        self.assertNotIn(key, versions)
                        versions.add(key)
                        rect = [0, y, self.page.width, stop]
                        self.assertEqual(crop, dict(bounds=rect, crop_version=key))
                        self.assertEqual(receipt["gateway_call_id"], "gw-"+key)
                        self.assertEqual(receipt["line_index"], i)
                        content = sent["messages"][0]["content"]
                        url = content[1]["image_url"]["url"]
                        self.assertEqual(decode(url.removeprefix("data:image/png;base64,")), self.prepared.crop(rect))
                        pairs = zip([line, *line["words"]], [label, *label["words"]], strict=True)
                        for actual, expected in pairs:
                            for field in ("text", "script", "confidence"):
                                self.assertEqual(actual[field], expected[field])
                            self.assertEqual(actual["box"], dict(page=1, copy_version=version,
                                             coordinates="pixels-top-left", bounds=expected["bounds"]))
                            self.assertEqual(actual["original_box"], dict(page=1, copy_version="original-v1",
                                             coordinates="pixels-top-left", bounds=source_box(expected["bounds"], angle)))
        self.assertEqual(len(versions), 40)
        self.assertEqual(self.destinations, ([self.server.server_address]+[self.fake.server_address]*5)*8)
        # A fresh, unrelated default page must have only its own evidence.
        self.fake.page = fixture("gateway")
        status, unrelated = self.post()
        self.assertEqual(status, 200)
        unrelated.pop("elapsed_ms")
        reference = fixture("response")
        reference.pop("elapsed_ms")
        self.assertEqual(unrelated, reference)

    def test_visible_ink_and_detached_marks(self):
        base = workshop.backdrop()
        source = ImageChops.difference(workshop.display(self.page), workshop.display(base))
        raw = grey(base)
        input_diff = ImageChops.difference(self.input_grey, raw)
        copy = ImageChops.difference(self.prepared, raw.point(self.scale))
        ink = copy.point([255 if x >= 100 else 0 for x in range(256)])
        # Exact word masks must also enclose all changed visible pixels.
        for diff in (source, input_diff, copy):
            for line in self.lines:
                for word in line["words"]:
                    bounds = word["bounds"]
                    x, y, r, b = bounds
                    self.assertEqual(diff.crop(bounds).getbbox(), (0, 0, r-x, b-y))
                    diff.paste(0, tuple(bounds))
            self.assertIsNone(diff.getbbox())
        # Two dots above the i's and the separate stroke in শনিবার.
        for bounds, count in [((522, 47, 526, 51), 14), ((582, 47, 586, 51), 14), ((184, 677, 189, 682), 21)]:
            x, y, r, b = bounds
            self.assertEqual(ink.crop(bounds).histogram()[255], count)
            self.assertEqual(ink.crop((x-1, y-1, r+1, b+1)).histogram()[255], count)
        self.assertEqual(self.page.getpixel((0, 400)), (23, 51, 68, 0))
        self.assertEqual(self.input_grey.getpixel((0, 400)), 255)

    def test_darker_shadow_creates_an_unlabelled_band(self):
        source, lines = workshop.draw(dark_shadow=True)
        lab = colour_png.convert(workshop.encode(source), deadline=time.monotonic()+2)
        w, h, data = png.decode(lab.image_base64)
        _, pixels = layout.prepare_with_pixels(w, h, data)
        bands = layout.line_bands(w, h, pixels)
        self.assertEqual(bands, workshop.BANDS[:1]+[(300, 343)]+workshop.BANDS[1:])
        self.assertEqual(len(lines), 5)
        self.assertEqual(self.destinations, [])

    def test_direct_colour_and_aborted_preflights(self):
        for angle in (0, 90, 180, 270):
            rgba = workshop.encode(turned(self.page, angle))
            self.check_error(422, "invalid_image", "A supported single PNG page is required.",
                             req=dict(self.req, image_base64=b64encode(rgba).decode("ascii"),
                                      operation="printed-lines", prepare=True, clockwise=angle))
        self.assertEqual(self.fake.calls, [])
        count = len(self.destinations)
        with self.assertRaises(ValueError):
            self.submit(rgba[:-1], "lab-a", 270)
        with self.assertRaises(TimeoutError):
            self.submit(rgba, "lab-a", 270, deadline=time.monotonic()-1)
        with self.assertRaises(InterruptedError):
            self.submit(rgba, "lab-b", 270, cancelled=lambda: True)
        finished = False
        convert = colour_png.convert

        def then_cancel(*args, **kwargs):
            nonlocal finished
            result = convert(*args, **kwargs)
            finished = True
            return result

        with patch.object(colour_png, "convert", side_effect=then_cancel), self.assertRaises(InterruptedError):
            self.submit(rgba, "lab-a", 270, cancelled=lambda: finished)
        self.assertTrue(finished)
        self.assertEqual(len(self.destinations), count)
        self.assertEqual(self.fake.calls, [])
        self.fake.page = fixture("gateway")
        status, reply = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(reply["lines"], fixture("response")["lines"])
        self.assertNotIn("workshop", json.dumps(reply))
