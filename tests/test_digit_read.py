"""Opt-in comparison on the synthetic routes. Only local scripted peers."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stderr, redirect_stdout
import http.client
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import time
import unittest
from unittest.mock import patch

from bench.bridge import contract
from document_samples import IMAGES, PDF, pdf, save, scan, tiff
from lab import ReadCase, fixture
from reader import digit_shapes, digits, engine, png
from reader.gateway import GatewayError
import test_scan_read as bars

if IMAGES:
    from PIL import Image

FONTS = IMAGES and all((digit_shapes.FONT_ROOT / (name+".ttf")).is_file() for name in digit_shapes.FONTS)


def south(req):
    return dict(req, installation="south", product="DataMesh", feature="AIX-021",
                call_id="second", correlation_id="group-2")


class DigitReads(ReadCase):
    def send(self, req, caller="lab-a", *, document=False):
        body = json.dumps(req).encode() if isinstance(req, dict) else req
        client = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        try:
            path = "/v1/read-document" if document else "/v1/read"
            client.request("POST", path, body, {"Content-Type": "application/json", "X-Test-Caller": caller})
            response = client.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.load(response)
        finally:
            client.close()

    def test_only_strict_lab_option_never_in_signed_trial(self):
        for document in (False, True):
            req = dict(self.req, media_type="image/tiff") if document else self.req
            for value in (None, 0, 1, "true", {}, []):
                status, out = self.send(dict(req, check_digits=value), document=document)
                self.assertEqual((status, out["error"]["code"]), (400, "invalid_request"))
            raw = b'{"check_digits":true,"check_digits":true,' + json.dumps(req).encode()[1:]
            self.assertEqual(self.send(raw, document=document)[0], 400)
            self.assertEqual(self.send(dict(req, check_digits=True), "lab-b", document=document)[0], 403)
        self.assertEqual(self.fake.calls, [])
        for account in contract.ACCOUNTS:
            raw = json.loads(contract.fixture(account))
            for enabled in (False, True):
                with self.assertRaisesRegex(GatewayError, "invalid_request"):
                    contract.prepare(json.dumps(dict(raw, check_digits=enabled)).encode(), account)

    def test_identical_off_wire_and_unchanged_evidence(self):
        with patch.object(digits, "compare_page", wraps=digits.compare_page) as compare:
            replies = []
            for req in (self.req, dict(self.req, check_digits=False), dict(self.req, check_digits=True)):
                code, obj = self.post(req)
                self.assertEqual(code, 200)
                obj.pop("elapsed_ms")
                replies.append(obj)
            self.assertEqual(compare.call_count, 1)
        checks = replies[-1].pop("digit_checks")
        self.assertEqual((checks["page"], checks["copy_version"]), (1, "original-v1"))
        item, = checks["items"]
        self.assertEqual((item["line_index"], item["word_index"], item["observed"]["ascii"]), (1, 1, "123"))
        self.assertEqual(replies[1:], replies[:1]*2)
        self.assertEqual(len(self.fake.calls), 3)
        self.assertEqual(self.fake.calls[1:], self.fake.calls[:1]*2)
        self.assertNotIn("check_digits", json.dumps(self.fake.calls))

    def test_invalid_evidence_stops_before_comparison(self):
        self.fake.page["lines"][-1]["words"][0]["bounds"] = [0, 0, 0, 0]
        with patch.object(digits, "compare_page") as compare:
            status, reply = self.post(dict(self.req, check_digits=True))
            compare.assert_not_called()
        self.assertEqual(status, 502)
        self.assertNotIn("digit_checks", reply)
        self.assertNotIn("lines", reply)
        self.assertEqual(reply["gateway_call_id"], "gw-first")

    def test_cancellation_after_dispatch_preserves_receipts_and_no_partial_text(self):
        for whole in (True, False):
            req = dict(self.req, check_digits=True)
            if not whole:
                req.update(operation="scan-lines", image_base64=bars.draw(17)[0], prepare=True)
                self.fake.page = bars.scripted
            gone = Event()

            def cancel(w, h, pixels, lines, check):
                gone.set()
                check()

            start = time.monotonic()
            with patch.object(digits, "compare_page", side_effect=cancel):
                status, reply = engine.read(json.dumps(req).encode(), "lab-a", self.fake.server_port,
                                            start+2, start, gone.is_set)
            self.assertTrue(gone.is_set())
            self.assertEqual((status, reply["error"]["code"]), (504, "timeout"))
            for key in ("lines", "reading_copy", "digit_checks", "alignment"):
                self.assertNotIn(key, reply)
            if whole:
                self.assertEqual(reply["gateway_call_id"], "gw-first")
            else:
                self.assertEqual([r["usage"]["total_tokens"] for r in reply["gateway_calls"]], [32]*3)

    def test_scan_uses_corrected_raster_and_placed_positions(self):
        image, expected = bars.draw(17, 90)

        def script(req):
            page = bars.scripted(req)
            line, = page["lines"]
            line["text"] = "১২ Sky"
            line["words"][0]["text"] = "১২"
            return page

        self.fake.page = script
        with patch.object(digits, "compare_page", wraps=digits.compare_page) as compare:
            status, reply = self.post(dict(self.req, check_digits=True, operation="scan-lines",
                                           prepare=True, clockwise=90, image_base64=image))
        self.assertEqual(status, 200)
        self.assertEqual(compare.call_args.args[:3], (bars.W, bars.H+17, expected))
        self.assertEqual(compare.call_args.args[3], reply["lines"])
        self.assertEqual([item["line_index"] for item in reply["digit_checks"]["items"]], [0, 1, 2])
        self.assertEqual(len(reply["gateway_calls"]), 3)
        for item in reply["digit_checks"]["items"]:
            self.assertEqual(item["status"], "inconclusive")
            self.assertNotIn("candidate", item)

    @staticmethod
    def canvas(text="০0৩"):
        from bench.digits.development import render
        area = render(text, digit_shapes.FONT_ROOT / "NotoSansBengali-Regular.ttf", 32)
        page = Image.new("L", (260, 116), 255)
        page.paste(area, (83, 43))
        return page

    @staticmethod
    def script(request):
        metadata = request["metadata"]
        uri = request["messages"][0]["content"][1]["image_url"]["url"]
        w, h, pixels = png.decode(uri.split(",")[1])
        image = Image.frombytes("L", (w, h), pixels)
        box = image.point([255]*128 + [0]*128).getbbox()
        item = dict(text="004", script="Latin", bounds=list(box), confidence=0.9991)
        return dict(page=1, copy_version=metadata["copy_version"],
                    lines=[dict(item, words=[item], confidence=0.9992)])

    def verify(self, reply, number, printed="০0৩"):
        self.assertEqual(reply["page"], number)
        line, = reply["lines"]
        word, = line["words"]
        self.assertEqual((line["text"], line["confidence"]), ("004", 0.9992))
        self.assertEqual((word["text"], word["confidence"], word["script"]), ("004", 0.9991, "Latin"))
        checks = reply["digit_checks"]
        self.assertEqual((checks["page"], checks["copy_version"]), (number, word["box"]["copy_version"]))
        item, = checks["items"]
        self.assertEqual((item["line_index"], item["word_index"]), (0, 0))
        self.assertEqual(item["observed"], dict(ascii="004", script="ASCII"))
        if printed is None:
            self.assertEqual((item["status"], item["reason"]), ("inconclusive", "ambiguous"))
            self.assertNotIn("candidate", item)
        else:
            self.assertEqual(item["status"], "differs")
            self.assertEqual(item["candidate"]["text"], printed)
            self.assertEqual(item["candidate"]["ascii"], digits.describe(printed)["ascii"])
        return word

    @unittest.skipUnless(FONTS, "needs local Pillow and pinned Noto files")
    def test_deadline_during_first_font_render_discards_evidence(self):
        page = self.canvas()
        self.fake.page = self.script
        req = dict(self.req, check_digits=True, image_base64=png.encode(*page.size, page.tobytes()))
        original = digit_shapes._samples
        original.cache_clear()
        start = time.monotonic()
        with patch("reader.gateway.time") as clock:
            clock.monotonic.side_effect = time.monotonic

            def expire(name, size):
                samples = original(name, size)
                clock.monotonic.side_effect = lambda: start+3
                return samples

            with patch.object(digit_shapes, "_samples", side_effect=expire) as samples:
                code, out = engine.read(json.dumps(req).encode(), "lab-a", self.fake.server_port,
                                        start+2, start)
            self.assertEqual(samples.call_count, 1)
            self.assertEqual((code, out["error"]["code"]), (504, "timeout"))
            self.assertEqual(out["gateway_call_id"], "gw-first")
            self.assertNotIn("lines", out)
            self.assertNotIn("digit_checks", out)

    @unittest.skipUnless(FONTS, "needs local Pillow and pinned Noto files")
    def test_png_whole_and_line_preparation_at_every_turn(self):
        page = self.canvas()
        self.fake.page = self.script
        for angle in (0, 90, 180, 270):
            source = page.rotate(angle, expand=True)
            for operation in ("printed", "printed-lines"):
                status, reply = self.post(dict(self.req, check_digits=True, operation=operation, prepare=True,
                                               clockwise=angle, image_base64=png.encode(*source.size, source.tobytes())))
                self.assertEqual(status, 200)
                word = self.verify(reply, 1)
                if operation == "printed-lines":
                    self.assertEqual(word["original_box"]["bounds"],
                                     list(source.point([255]*128 + [0]*128).getbbox()))
        self.assertEqual(len(self.fake.calls), 8)

    @unittest.skipUnless(FONTS, "needs local Pillow and pinned Noto files")
    def test_document_page_copy_and_source_on_both_callers(self):
        self.fake.page = self.script
        page = self.canvas()
        side = page.transpose(Image.Transpose.ROTATE_90)
        exif = Image.Exif()
        exif[274] = 6
        sources = [
            ("image/jpeg", 1, save(side, "JPEG", exif=exif, quality=85), "০0৩"),
            ("image/tiff", 2, tiff((10, 10, 1, b"\xff"*100), (*side.size, 6, side.tobytes())), "০0৩"),
        ]
        if PDF:
            # The same three glyphs as the TIFF are ambiguous on the second
            # rendered PDF page. Keep that case alongside a clear first page.
            first = self.canvas("0৭4")
            data = pdf(scan(*first.size, first.tobytes()), scan(*page.size, page.tobytes()))
            sources.extend([("application/pdf", 1, data, "0৭4"), ("application/pdf", 2, data, None)])
        for media, number, data, expected_text in sources:
            for caller, req, operation in (("lab-a", self.req, "printed"), ("lab-b", south(self.req), "printed-lines")):
                with self.subTest(media=media, caller=caller):
                    request = dict(req, check_digits=True, operation=operation, prepare=True, media_type=media,
                                   page=number, max_pages=2, image_base64=b64encode(data).decode())
                    status, reply = self.send(request, caller, document=True)
                    self.assertEqual(status, 200)
                    word = self.verify(reply, number, expected_text)
                    self.assertEqual(word["source_box"]["page"], number)
                    x, y, r, b = word["original_box"]["bounds"]
                    expected = [x, y, r, b] if media == "application/pdf" else [y, page.width-r, b, page.width-x]
                    self.assertEqual(word["source_box"]["bounds"], expected)
                    self.assertEqual(reply["usage"]["total_tokens"], 32 if caller == "lab-a" else 33)
        self.assertEqual(len(self.fake.calls), 2*len(sources))
        self.assertNotIn("check_digits", json.dumps(self.fake.calls))

    @unittest.skipUnless(FONTS, "needs local Pillow and pinned Noto files")
    def test_simultaneous_cold_requests_build_each_sample_once(self):
        ready = Barrier(2, timeout=1.5)

        def together(request):
            ready.wait()
            return self.script(request)

        self.fake.page = together
        page = self.canvas()
        req = dict(self.req, check_digits=True, image_base64=png.encode(*page.size, page.tobytes()))
        digit_shapes._samples.cache_clear()
        digit_shapes._font_bytes.cache_clear()
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(self.post, q, caller) for q, caller in ((req, "lab-a"), (south(req), "lab-b"))]
            for task, receipt in zip(tasks, ("gw-first", "gw-second")):
                code, out = task.result()
                self.assertEqual(code, 200)
                self.assertEqual(out["gateway_call_id"], receipt)
                self.verify(out, 1)
        info = digit_shapes._samples.cache_info()
        self.assertGreater(info.currsize, 0)
        self.assertEqual(info.misses, info.currsize)
        self.assertEqual(info.hits, info.currsize)

    @unittest.skipUnless(FONTS, "needs local Pillow and pinned Noto files")
    def test_private_parallel_replies_and_missing_samples(self):
        self.fake.page = self.script

        def request(text):
            page = self.canvas(text)
            return dict(self.req, check_digits=True, image_base64=png.encode(*page.size, page.tobytes()))

        a, b = request("০0৩"), south(request("০৮৬"))
        logs = StringIO()
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(logs), redirect_stderr(logs):
            with patch.object(digit_shapes, "_samples", side_effect=OSError("private")):
                status, missing = self.post(a)
                self.assertEqual(status, 200)
                self.assertEqual(missing["digit_checks"]["items"][0]["reason"], "unavailable")
                self.assertNotIn("private", json.dumps(missing))
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = [pool.submit(self.post, q, caller) for q, caller in ((a, "lab-a"), (b, "lab-b"))]
                for task, text in zip(tasks, ("০0৩", "০৮৬")):
                    status, result = task.result()
                    self.assertEqual(status, 200)
                    self.verify(result, 1, text)
            plain = self.post(fixture("request"))[1]
            self.assertNotIn("digit_checks", plain)
            self.assertEqual(list(Path(tmp).iterdir()), [])
        self.assertEqual(logs.getvalue(), "")
