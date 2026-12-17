"""End-to-end lab-5 checks over loopback with scripted evidence only."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stderr, redirect_stdout
import http.client
from io import BytesIO, StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import time
import unittest
from unittest.mock import patch

from document_samples import IMAGES, LABEL, PAPER, PDF, pdf, save, scan, tiff
from lab import ReadCase, fixture, success
from reader import _native, document_lab, documents, engine, png, server
import test_line_read as printed
import test_scan_read as bars

if IMAGES:
    from PIL import Image, ImageDraw, ImageOps


def whole(request):
    return dict(fixture("gateway"), copy_version=request["metadata"]["copy_version"])


def sent_image(request):
    text, image = request["messages"][0]["content"]
    prefix = "data:image/png;base64,"
    uri = image["image_url"]["url"]
    if not uri.startswith(prefix) or "page=1," not in text["text"]:
        raise AssertionError("Expected one PNG and single-image evidence")
    return uri[len(prefix):]


def items(line):
    return [line, *line["words"]]


class DocumentReads(ReadCase):
    def setUp(self):
        super().setUp()
        self.fake.page = whole
        self.fixture = png.decode(self.req["image_base64"])

    def request(self, data, media="application/pdf", **changes):
        req = dict(self.req, media_type=media, image_base64=b64encode(data).decode(),
                   document_version="never-forward-this-version", page=2, max_pages=2)
        req.update(changes)
        return req

    def send(self, body, caller="lab-a", extra=None):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "X-Test-Caller": caller}
        headers.update(extra or {})
        client = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        try:
            client.request("POST", "/v1/read-document", body, headers)
            response = client.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.load(response)
        finally:
            client.close()

    def rejected(self, req, expected, code, **kwargs):
        actual, reply = self.send(req, **kwargs)
        self.assertEqual((actual, reply["error"]["code"]), (expected, code))
        self.assertEqual(reply["status"], "failure")
        self.assertTrue(reply.keys() <= {"error", "status", "call_id", "correlation_id", "reader_version",
                                        "page", "gateway_calls", "gateway_call_id", "elapsed_ms"})
        self.assertNotIn("never-forward", json.dumps(reply))
        return reply

    def check_wire(self, req, call, version, index=None):
        path, body = call
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body["model"], "scripted-ocr")
        expected = {k: req[k] for k in (*engine.IDENTITY, *engine.TRACE, "sensitivity", "model_policy")}
        expected.update(reader_version="lab-5", copy_version=version)
        if index is not None:
            expected["line_index"] = index
        self.assertEqual(body["metadata"], expected)
        self.assertNotIn(req["document_version"], json.dumps(body))
        self.assertNotIn(req["idempotency_key"], json.dumps(body))
        self.assertNotIn(req["media_type"], json.dumps(body))
        return sent_image(body)

    def check_page(self, req, reply):
        self.assertEqual((reply["status"], reply["reader_version"]), ("success", "lab-5"))
        for key in ("page", "call_id", "correlation_id", "document_version", "media_type"):
            self.assertEqual(reply[key], req[key])
        reading = reply.get("reading_copy", reply["raster"])
        self.assertEqual(reply["copy_version"], reading["copy_version"])
        for line in reply["lines"]:
            for item in items(line):
                for key, space in (("box", reading), ("original_box", reply["raster"]),
                                   ("source_box", reply["source"])):
                    box = item[key]
                    self.assertEqual((space["page"], box["page"]), (req["page"], req["page"]))
                    self.assertEqual(box["coordinates"], "pixels-top-left")
                    self.assertEqual(box["copy_version"], space["copy_version"])
                    x, y, r, b = box["bounds"]
                    self.assertTrue(0 <= x < r <= space["width"] and 0 <= y < b <= space["height"])
                self.assertEqual(item["source_box"]["document_version"], req["document_version"])

    def test_strict_metadata_and_policy_before_opening(self):
        req = self.request(b"invented")
        with patch.object(documents, "render_page") as render:
            for changes in [dict(page=0), dict(page=True), dict(page=2.0), dict(max_pages=0),
                            dict(media_type="image/png"), dict(media_type=["image/jpeg"]),
                            dict(model_policy="live"), dict(sensitivity="internal"),
                            dict(image_url="file:///invented"), dict(prepare=False, clockwise=90),
                            dict(operation="printed-lines"), dict(threshold=0.9), dict(extra="x" * 5000),
                            dict(image_base64=None), dict(image_base64=123)]:
                self.rejected(dict(req, **changes), 400, "invalid_request")
            self.rejected(req, 403, "identity_conflict", caller="lab-b")
            self.rejected(dict(req, installation="south"), 403, "identity_conflict")
            raw = json.dumps(req).encode()
            for duplicate in (b'"page":2', b'"image_base64":""', b'"image_ba\\u0073e64":""'):
                self.rejected(raw[:-1] + b"," + duplicate + b"}", 400, "invalid_request")
            for bad in ("!!", "x", "AB==", "AAAA=", "Y Q=="):
                self.rejected(dict(req, image_base64=bad), 422, "invalid_document")
            self.rejected(b"", 400, "invalid_request",
                          extra={"Content-Length": str(document_lab.MAX_BODY + 1)})
            self.rejected(b"", 400, "invalid_request", extra={"Transfer-Encoding": "chunked"})
            self.rejected(req, 400, "invalid_request", extra={"Content-Encoding": "gzip"})
            conn = http.client.HTTPConnection(*self.server.server_address, timeout=3)
            try:
                conn.putrequest("POST", document_lab.PATH)
                conn.putheader("X-Test-Caller", "lab-a")
                conn.putheader("Content-Type", "application/json")
                conn.putheader("Content-Type", "image/png")
                conn.putheader("Content-Length", str(len(raw)))
                conn.endheaders(raw)
                self.assertEqual(conn.getresponse().status, 400)
            finally:
                conn.close()
            render.assert_not_called()
        self.assertFalse(self.fake.calls)

    def test_worker_failure_and_admission(self):
        req = self.request(pdf((PAPER, LABEL)), page=1)
        for code in ("decoder_unavailable", "decoder_failure"):
            with patch.object(documents, "render_page", side_effect=documents.DocumentError(code)):
                self.rejected(req, 503, code)
        with patch.object(documents, "render_page", side_effect=TimeoutError):
            self.rejected(req, 504, "timeout")
        with server._DOCUMENT_UPLOADS, server._DOCUMENT_UPLOADS:
            self.rejected(req, 503, "reader_busy")
        self.assertFalse(self.fake.calls)

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_visible_pdf_page_only_and_unchanged_png_path(self):
        doc = pdf((PAPER, LABEL), scan(*self.fixture), title=b"private synthetic metadata")
        req = self.request(doc)
        self.assertEqual(self.post(req)[0], 400)
        self.assertFalse(self.fake.calls)
        with TemporaryDirectory() as directory, chdir(directory), redirect_stdout(StringIO()) as out, \
                redirect_stderr(StringIO()) as err:
            status, page = self.send(req)
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertEqual((status, out.getvalue(), err.getvalue()), (200, "", ""))
        self.check_page(req, page)
        self.assertEqual((page["page_count"], page["source"]["dpi"], page["source"]["rotation"]), (2, 144, 0))
        self.assertEqual(page["source"]["crop_box"], [0, 0, 160, 84])
        self.assertRegex(page["copy_version"], "^pdf-crop-v1-[a-f0-9]{32}$")
        self.assertEqual(page["usage"]["total_tokens"], 32)
        self.assertEqual(page["gateway_call_id"], "gw-first")
        self.assertEqual(len(self.fake.calls), 1)
        image = self.check_wire(req, self.fake.calls[0], page["copy_version"])
        self.assertEqual(image, page["raster"]["image_base64"])
        self.assertEqual(image, documents.render_page(doc, "application/pdf", page=2,
                                                       deadline=time.monotonic() + 2).image_base64)
        self.assertNotIn("private synthetic metadata", json.dumps(page))
        self.assertNotIn("Never transcribe", json.dumps(self.fake.calls))
        for line, reference in zip(page["lines"], fixture("gateway")["lines"], strict=True):
            for item, truth in zip(items(line), items(reference), strict=True):
                self.assertEqual(item["source_box"]["bounds"], truth["bounds"])
                self.assertEqual(item["text"], truth["text"])
                self.assertEqual(item["confidence"], truth["confidence"])

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_page_limits_and_broken_pdf_no_dispatch(self):
        doc = pdf((PAPER, LABEL), (PAPER, b"BadOperator"))
        req = self.request(doc)
        self.rejected(req, 422, "invalid_document")
        self.rejected(dict(req, page=1, max_pages=1), 422, "page_limit")
        self.rejected(dict(req, page=3), 422, "page_out_of_range")
        self.rejected(self.request(doc[:-8]), 422, "invalid_document")
        self.rejected(self.request(b"file:///invented.pdf"), 422, "invalid_document")
        self.assertFalse(self.fake.calls)

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_pdf_source_versions_identify_the_actual_grid_and_long_trace(self):
        doc = pdf((b"/MediaBox [0 0 595 842]", LABEL))
        self.fake.page = printed.tiny_line
        versions = set()
        for n, angle in ((78, None), (79, None), (80, None), (79, 0), (80, 90)):
            req = self.request(doc, page=1, call_id="a" * n)
            if angle is not None:
                req.update(prepare=True, operation="scan-lines", clockwise=angle)
            code, reply = self.send(req)
            self.assertEqual(code, 200)
            self.check_page(req, reply)
            source = reply["source"]
            version = source["copy_version"]
            self.assertIn(f'{source["dpi"]}dpi-{source["width"]}x{source["height"]}', version)
            versions.add(version)
        self.assertEqual(len(versions), 3)

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_stale_copy_and_wrong_wire_page_are_rejected(self):
        req = self.request(pdf((PAPER, LABEL), (PAPER, LABEL)), page=1)
        status, first = self.send(req)
        self.assertEqual(status, 200)
        req.update(page=2, call_id="second")
        for bad in (lambda body: dict(whole(body), copy_version=first["copy_version"]),
                    lambda body: dict(whole(body), page=2)):
            self.fake.page = bad
            reply = self.rejected(req, 502, "invalid_reply")
            self.assertEqual((reply["page"], reply["gateway_call_id"]), (2, "gw-second"))
        self.assertEqual(len({body["metadata"]["copy_version"] for _, body in self.fake.calls}), 3)

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_tiff_mirror_then_turn_on_whole_and_printed_line_calls(self):
        w, h, ink = self.fixture
        upright = Image.frombytes("L", (w, h), ink)
        for operation in ("printed", "printed-lines"):
            self.fake.page = whole if operation == "printed" else printed.scripted_crop
            for angle in (0, 90, 180, 270):
                self.fake.calls.clear()
                visual = upright.rotate(angle, expand=True)
                raw = ImageOps.mirror(visual)
                doc = tiff((3, 1, 1, b"one"), (*raw.size, 2, raw.tobytes()))
                req = self.request(doc, "image/tiff", operation=operation, prepare=True, clockwise=angle)
                status, page = self.send(req)
                self.assertEqual(status, 200)
                self.check_page(req, page)
                self.assertEqual((page["page_count"], page["source"]["orientation"]), (2, 2))
                self.assertEqual(png.decode(page["raster"]["image_base64"]), (*visual.size, visual.tobytes()))
                copy = page["reading_copy"]
                self.assertEqual(png.decode(copy["image_base64"]), self.fixture)
                self.assertEqual(copy["clockwise"], angle)
                self.assertEqual(len(page["alignment"]["words"]), 6)
                if operation == "printed":
                    self.assertEqual(len(self.fake.calls), 1)
                    self.assertEqual(self.check_wire(req, self.fake.calls[0], page["copy_version"]),
                                     copy["image_base64"])
                else:
                    self.assertEqual(page["usage"]["total_tokens"], 96)
                    for i, (call, receipt, crop, (top, bottom)) in enumerate(zip(
                            self.fake.calls, page["gateway_calls"], copy["line_crops"], printed.BANDS, strict=True)):
                        version = crop["crop_version"]
                        self.assertRegex(version, rf"^doc-line-v1-[a-f0-9]{{32}}-{i}$")
                        self.assertEqual(receipt["gateway_call_id"], "gw-" + version)
                        sent = self.check_wire(req, call, version, i)
                        self.assertEqual(png.decode(sent), (w, bottom - top, ink[top*w:bottom*w]))
                for line, expected in zip(page["lines"], fixture("gateway")["lines"], strict=True):
                    for item, truth in zip(items(line), items(expected), strict=True):
                        mask = Image.new("1", upright.size)
                        mask.paste(1, tuple(truth["bounds"]))
                        mask = mask.rotate(angle, expand=True)
                        self.assertEqual(item["box"]["bounds"], truth["bounds"])
                        self.assertEqual(item["original_box"]["bounds"], list(mask.getbbox()))
                        self.assertEqual(item["source_box"]["bounds"], list(ImageOps.mirror(mask).getbbox()))

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_jpeg_exif_and_downscale(self):
        w, h, ink = self.fixture
        raw = Image.frombytes("L", (w, h), ink).rotate(90, expand=True).convert("RGB")
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "EXIF should stay here"
        doc = save(raw, "JPEG", quality=94, progressive=True, exif=exif)
        req = self.request(doc, "image/jpeg", page=1, max_pages=1)
        status, page = self.send(req)
        self.assertEqual(status, 200)
        self.check_page(req, page)
        self.assertEqual((page["source"]["width"], page["source"]["height"]), raw.size)
        self.assertNotIn(exif[270], json.dumps(self.fake.calls))
        with Image.open(BytesIO(doc)) as im:
            expected = ImageOps.exif_transpose(im).convert("L").tobytes()
        sent = self.check_wire(req, self.fake.calls[0], page["copy_version"])
        self.assertEqual(png.decode(sent), (w, h, expected))
        for line in page["lines"]:
            for word in items(line):
                l, t, r, b = word["box"]["bounds"]
                self.assertEqual(word["source_box"]["bounds"], [t, w-r, b, w-l])
        # Force exactly a 1:2 reduction, with a corner box on the stored photo.
        self.fake.page = printed.tiny_line
        large = save(Image.new("L", (8192, 128), 205), "JPEG", exif=exif)
        status, page = self.send(self.request(large, "image/jpeg", page=1))
        self.assertEqual(status, 200)
        self.assertEqual((page["raster"]["width"], page["raster"]["height"]), (64, 4096))
        self.assertEqual(page["lines"][0]["words"][0]["source_box"]["bounds"], [0, 126, 2, 128])

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_scan_lines_inverse_turn_and_deskew_then_storage_mirror(self):
        self.fake.page = bars.scripted
        for rise, angle in ((17, 90), (-17, 270)):
            self.fake.calls.clear()
            image, expected = bars.draw(rise, angle)
            w, h, ink = png.decode(image)
            raw = ImageOps.mirror(Image.frombytes("L", (w, h), ink))
            doc = tiff((1, 1, 1, b"1"), (w, h, 2, raw.tobytes()))
            req = self.request(doc, "image/tiff", prepare=True, operation="scan-lines", clockwise=angle)
            status, page = self.send(req)
            self.assertEqual(status, 200)
            self.check_page(req, page)
            copy = page["reading_copy"]
            self.assertEqual(copy["transform"]["rise"], rise)
            self.assertEqual(png.decode(copy["image_base64"])[2], expected)
            self.assertEqual((len(page["lines"]), len(self.fake.calls)), (3, 3))
            for index, (line, call, crop) in enumerate(zip(
                    page["lines"], self.fake.calls, copy["line_crops"], strict=True)):
                sent = self.check_wire(req, call, crop["crop_version"], index)
                _, top, _, bottom = crop["bounds"]
                self.assertEqual(png.decode(sent)[2], expected[bars.W*top:bars.W*bottom])
                for item in items(line):
                    bounds = item["box"]["bounds"]
                    a, b, c, d = bars.original(bounds, rise, angle)
                    self.assertEqual(item["original_box"]["bounds"], [a, b, c, d])
                    self.assertEqual(item["source_box"]["bounds"], [w-c, b, w-a, d])

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_late_bad_crop_and_shared_reply_limit_return_receipts_only(self):
        req = self.request(tiff(self.frame(), self.frame()), "image/tiff", operation="printed-lines", prepare=True)
        for exhausted in (False, True):
            self.fake.calls.clear()

            def script(req):
                answer = printed.scripted_crop(req)
                if not exhausted and req["metadata"]["line_index"] == 1:
                    answer.update(copy_version="stale")
                return answer

            self.fake.page = script
            if exhausted:
                self.fake.script = lambda reply: success(dict(reply, extra="x" * 135000))
            reply = self.rejected(req, 502, "invalid_reply")
            self.assertEqual(reply["page"], 2)
            self.assertEqual(len(self.fake.calls), 2)
            ack, refused = reply["gateway_calls"]
            self.assertEqual(ack["usage"]["total_tokens"], 32)
            self.assertEqual(refused.keys(), {"line_index", "gateway_call_id"})

    def frame(self):
        w, h, ink = self.fixture
        return w, h, 1, ink

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_both_callers_are_isolated_on_different_pages(self):
        fence = Barrier(2, timeout=1.5)
        doc = tiff((24, 13, 1, bytes([39]) * 312), (24, 13, 1, bytes([227]) * 312))
        a = self.request(doc, "image/tiff", page=1, document_version="a-private")
        b = self.request(doc, "image/tiff", installation="south", product="DataMesh", feature="AIX-021",
                         document_version="b-private", call_id="second", correlation_id="b-correlation")

        def script(body):
            fence.wait()
            text = "dark" if png.decode(sent_image(body))[2][0] < 128 else "light"
            word = dict(text=text, script="Latin", bounds=[1, 2, 9, 12], confidence=0.85)
            return dict(page=1, copy_version=body["metadata"]["copy_version"], lines=[dict(word, words=[word])])

        self.fake.page = script
        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = [pool.submit(self.send, a), pool.submit(self.send, b, "lab-b")]
            pages = [result.result() for result in answers]
        self.assertEqual([code for code, _ in pages], [200, 200])
        self.assertEqual(len(self.fake.calls), 2)
        for (code, page), req, text, total in zip(pages, [a, b], ["dark", "light"], [32, 33], strict=True):
            self.check_page(req, page)
            self.assertEqual(page["lines"][0]["text"], text)
            self.assertEqual(page["usage"]["total_tokens"], total)
            call, = [c for c in self.fake.calls if c[1]["metadata"]["call_id"] == req["call_id"]]
            self.assertEqual(self.check_wire(req, call, page["copy_version"]), page["raster"]["image_base64"])
        self.assertNotIn("b-private", json.dumps(pages[0]))
        self.assertNotIn("a-private", json.dumps(pages[1]))

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_document_body_above_png_limit_and_no_higher_line_quota(self):
        ink = bytes([255]) * 1_200_000
        req = self.request(tiff((1200, 1000, 1, ink)), "image/tiff", page=1)
        self.assertGreater(len(json.dumps(req)), server.MAX_BODY)
        self.assertEqual(self.send(req)[0], 200)
        self.fake.calls.clear()
        self.fake.page = printed.tiny_line
        for n in (33, 32):
            rows = (bytes(30) + b"\xff" * 150) * n
            req = self.request(tiff((30, 6*n, 1, rows)), "image/tiff", page=1, operation="printed-lines",
                               prepare=True)
            if n == 33:
                self.rejected(req, 422, "too_many_lines")
                self.assertFalse(self.fake.calls)
            else:
                code, reply = self.send(req)
                self.assertEqual((code, len(reply["gateway_calls"]), len(self.fake.calls)), (200, n, n))

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_disconnect_during_decode_reaps_worker_without_gateway(self):
        entered, stopped = Event(), Event()
        transfer = _native._transfer
        workers = []

        def observe(child, data, limit, check):
            workers.append(child)
            entered.set()
            try:
                return transfer(child, data, limit, check)
            finally:
                stopped.set()

        def upload(client, data):
            client.request("POST", document_lab.PATH, json.dumps(data),
                           {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})

        req = self.request(pdf((PAPER, LABEL), (PAPER, LABEL)))
        with patch.object(_native, "_transfer", observe):
            client = http.client.HTTPConnection(*self.server.server_address, timeout=3)
            try:
                upload(client, req)
                self.assertTrue(entered.wait(1))
                client.sock.shutdown(socket.SHUT_WR)
                self.assertTrue(stopped.wait(1))
                with client.getresponse() as response:
                    self.assertEqual(response.status, 504)
                    self.assertEqual(json.load(response)["error"]["code"], "timeout")
            finally:
                client.close()
        self.assertEqual(len(workers), 1)
        self.assertIsNotNone(workers[0].returncode)
        self.assertFalse(self.fake.calls)

    @unittest.skipUnless(PDF, "Linux and Poppler required")
    def test_shared_deadline_during_decode_and_after_evidence(self):
        req = self.request(pdf((PAPER, LABEL), (PAPER, LABEL)), timeout_ms=1)
        self.rejected(req, 504, "timeout")
        self.assertFalse(self.fake.calls)
        req.update(timeout_ms=2000)
        # Simulate expiry during mapping after the gateway has acknowledged the page.
        with patch.object(documents.Page, "source_bounds", side_effect=TimeoutError):
            data = self.rejected(req, 504, "timeout")
        self.assertEqual(data["gateway_call_id"], "gw-first")
        self.assertEqual(len(self.fake.calls), 1)

    @unittest.skipUnless(IMAGES, "Linux and Pillow required")
    def test_two_megapixel_scan_reserves_room_for_straightening(self):
        original = Image.new("L", (1200, 1666), 228)
        pen = ImageDraw.Draw(original)
        for top in range(80, 1600, 80):
            for x in range(60, 1110, 130):
                y = top - x // 20
                pen.polygon([(x, y), (x + 100, y - 5), (x + 100, y + 6), (x, y + 11)], fill=22)
        self.fake.page = bars.scripted
        req = self.request(save(original, "TIFF"), "image/tiff", page=1,
                           operation="scan-lines", prepare=True)
        status, reply = self.send(req)
        self.assertEqual(status, 200)
        self.check_page(req, reply)
        self.assertEqual(len(self.fake.calls), 19)
        self.assertGreater(reply["reading_copy"]["transform"]["rise"], 45)
        w, h = reply["raster"]["width"], reply["raster"]["height"]
        self.assertLess(w, 1200)
        self.assertLess(h, 1666)
        for line in reply["lines"]:
            for item in items(line):
                a, b, c, d = item["original_box"]["bounds"]
                self.assertEqual(item["source_box"]["bounds"],
                                 [a*1200//w, b*1666//h, -(-c*1200//w), -(-d*1666//h)])
