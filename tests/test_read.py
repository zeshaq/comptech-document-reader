import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stderr, redirect_stdout
import http.client
import io
import json
import logging
import random
from pathlib import Path
import socket
import struct
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import unittest
from unittest.mock import patch
import zlib

from reader import png
from reader.server import make_server
from lab import FIXTURES, fixture, gateway, running, success


def encode(data):
    return base64.b64encode(data).decode()


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.fake = self.enterContext(running(gateway()))
        self.server = self.enterContext(running(make_server(self.fake.server_port)))
        self.req = fixture("request")
        self.destinations = []
        self.denied = []
        connect = socket.socket.connect
        allowed = {self.server.server_address, self.fake.server_address}

        def guarded(sock, address):
            if address not in allowed:
                self.denied.append(address)
                raise OSError("Unexpected connection")
            self.destinations.append(address)
            return connect(sock, address)

        self.enterContext(patch.object(socket.socket, "connect", guarded))
        self.enterContext(patch.object(socket.socket, "connect_ex", guarded))
        self.enterContext(patch.dict("os.environ", {
            "HTTP_PROXY": "http://127.0.0.1:1", "NO_PROXY": "",
            "http_proxy": "http://127.0.0.1:1", "no_proxy": "",
        }))

    def tearDown(self):
        self.assertEqual(self.denied, [])

    def post(self, req=None, caller="lab-a", disconnect=False):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        try:
            data = json.dumps(self.req if req is None else req)
            conn.request("POST", "/v1/read", data,
                         {"Content-Type": "application/json", "X-Test-Caller": caller})
            if disconnect:
                self.assertTrue(self.fake.received.wait(1))
                return
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def check_error(self, status, code, message, **kwargs):
        actual, reply = self.post(**kwargs)
        self.assertEqual(actual, status)
        self.assertEqual(reply["status"], "failure")
        self.assertEqual(reply["error"], {"code": code, "message": message})
        self.assertNotIn("lines", reply)
        return reply

    def invalid_reply(self):
        return self.check_error(502, "invalid_reply", "The test gateway returned invalid evidence.")

    def check_image(self, index, name):
        path, outgoing = self.fake.calls[index]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(outgoing["model"], "scripted-ocr")
        instructions, image = outgoing["messages"][0]["content"]
        self.assertIn("Bangla", instructions["text"])
        self.assertEqual(image, {"type": "image_url", "image_url": {
            "url": "data:image/png;base64," + encode((FIXTURES / name).read_bytes())}})

    def test_positioned_bangla_english_and_mixed(self):
        status, reply = self.post()
        self.assertEqual(status, 200)
        expected = fixture("response")
        self.assertGreaterEqual(reply["elapsed_ms"], 0)
        expected["elapsed_ms"] = reply["elapsed_ms"]
        self.assertEqual(reply, expected)
        self.assertTrue(self.fake.received.wait(1))
        self.assertEqual(len(self.fake.calls), 1)
        self.check_image(0, "printed.png")

    def test_boxes_cover_printed_ink(self):
        status, reply = self.post()
        self.assertEqual(status, 200)
        width, height, pixels = png.decode(self.req["image_base64"])
        # Independent labelled windows, measured against ink rather than scripted coordinates.
        for line, (top, bottom, split, labels) in zip(reply["lines"], [
                (0, 50, 82, ["Blue", "sky"]), (50, 100, 94, ["শিক্ষা", "১২৩"]),
                (100, height, 76, ["City", "ঢাকা"])], strict=True):
            for word, text, (a, b) in zip(line["words"], labels, [(0, split), (split, width)], strict=True):
                points = [(x, y) for y in range(top, bottom) for x in range(a, b)
                          if pixels[y * width + x] != 255]
                xs, ys = zip(*points)
                self.assertEqual(word["text"], text)
                self.assertEqual(word["box"]["bounds"], [min(xs), min(ys), max(xs)+1, max(ys)+1])

    def test_empty_page_script_and_line_containment(self):
        self.fake.page["lines"] = []
        self.invalid_reply()
        for change in ({"script": "Bengali"}, {"script": "Mixed"}, {"bounds": [0, 0, 30, 20]}):
            self.fake.page = fixture("gateway")
            self.fake.page["lines"][0]["words"][0].update(change)
            self.invalid_reply()
        self.fake.page = fixture("gateway")
        self.fake.page["lines"][2]["script"] = "Latin"
        self.invalid_reply()

    def test_prepared_copy(self):
        width, height, original = png.decode(self.req["image_base64"])
        faded = bytes(130 + value // 4 for value in original)
        source = png.encode(width, height, faded)
        self.req.update(prepare=True, image_base64=source)
        self.invalid_reply()  # Gateway still reports original-v1.
        self.fake.page["copy_version"] = "contrast-v1"
        status, reply = self.post()
        self.assertEqual(status, 200)
        copy = reply["reading_copy"]
        self.assertEqual(copy["copy_version"], "contrast-v1")
        self.assertTrue(copy["regions"])
        self.assertEqual(set(reply["alignment"]), {"status", "words"})
        self.assertEqual(len(reply["alignment"]["words"]), 6)
        self.assertTrue(all(0 <= item["runner_up"] <= item["overlap"] <= 1
                            for item in reply["alignment"]["words"]))
        self.assertEqual(reply["lines"][0]["words"][0]["box"]["copy_version"], "contrast-v1")
        sent = self.fake.calls[-1][1]
        self.assertEqual(sent["metadata"]["copy_version"], "contrast-v1")
        url = sent["messages"][0]["content"][1]["image_url"]["url"]
        self.assertEqual(url, "data:image/png;base64," + copy["image_base64"])
        w, h, adjusted = png.decode(copy["image_base64"])
        self.assertEqual((w, h, min(adjusted), max(adjusted)), (width, height, 0, 255))
        self.assertEqual(png.decode(source)[2], faded)
        self.assertNotIn("verdict", reply)

    def test_rotated_prepared_evidence(self):
        request = dict(self.req, prepare=True, clockwise=90)
        self.fake.page["copy_version"] = "contrast-v1-cw90"
        self.fake.page["lines"] = self.fake.page["lines"][:1]
        status, reply = self.post(request)
        self.assertEqual(status, 200)
        copy = reply["reading_copy"]
        self.assertEqual((copy["width"], copy["height"]), (168, 320))
        self.assertEqual(copy["clockwise"], 90)
        self.assertEqual(reply["alignment"]["status"], "compared")
        self.assertEqual(reply["lines"][0]["words"][0]["text"], "Blue")
        self.assertEqual(reply["lines"][0]["words"][0]["box"]["copy_version"], "contrast-v1-cw90")
        self.fake.page["lines"][0]["bounds"] = [0, 0, 169, 10]
        self.assertEqual(self.post(request)[0], 502)

    def test_rotated_copy_can_exceed_upload_limit(self):
        rng = random.Random(222)
        pixels = b"".join(row + row for row in (rng.randbytes(1000) for _ in range(1000)))
        source = png.encode(2000, 1000, pixels)
        self.fake.page["copy_version"] = "contrast-v1-cw90"
        status, reply = self.post(dict(self.req, prepare=True, clockwise=90, image_base64=source))
        self.assertEqual(status, 200)
        copy = reply["reading_copy"]
        data = base64.b64decode(copy["image_base64"], validate=True)
        self.assertGreater(len(data), png.MAX_BYTES)
        self.assertLessEqual(len(data), png.MAX_COPY_BYTES)
        self.assertEqual((copy["width"], copy["height"]), (1000, 2000))
        self.assertEqual(zlib.decompress(data[41:-16]),
                         b"".join(b"\0" + pixels[x::2000][::-1] for x in range(2000)))
        with self.assertRaises(ValueError):
            png.decode(copy["image_base64"])

    def test_rotation_requires_explicit_preparation(self):
        for change in [dict(clockwise=90), dict(prepare=True, clockwise=True),
                       dict(prepare=True, clockwise=45)]:
            self.assertEqual(self.post(dict(self.req, **change))[0], 400)
        self.assertFalse(self.fake.calls)

    def test_invalid_preparation(self):
        self.assertEqual(self.post(dict(self.req, prepare="true"))[0], 400)
        wide = png.encode(4097, 1, bytes(4097))
        self.assertEqual(self.post(dict(self.req, prepare=True, image_base64=wide))[0], 422)
        self.assertEqual(self.fake.calls, [])

    def test_preserves_uncertain_readings_without_decisions(self):
        lines = self.fake.page["lines"]
        lines[0]["text"] = "Bleu sky"
        lines[0]["words"][0]["text"] = "Bleu"
        scores = [.59, .60, .61, 0, 1, 1]
        for word, value in zip([w for line in lines for w in line["words"]], scores):
            word["confidence"] = value
        status, reply = self.post()
        self.assertEqual(status, 200)
        words = [w for line in reply["lines"] for w in line["words"]]
        self.assertEqual([w["confidence"] for w in words], scores)
        self.assertEqual(words[0]["text"], "Bleu")
        for item in words + reply["lines"]:
            self.assertNotIn("warning", item)
        self.assertEqual([line["confidence"] for line in reply["lines"]],
                         [line["confidence"] for line in lines])
        self.assertEqual(self.post(dict(self.req, threshold=0.6))[0], 400)
        self.assertEqual(len(self.fake.calls), 1)
        self.assertEqual(reply.keys(), fixture("response").keys())

    def test_unchanged_cropped_and_blurred(self):
        for index, name in enumerate(("cropped.png", "blurred.png")):
            self.fake.page["lines"] = fixture("gateway")["lines"][:1]
            req = dict(self.req, image_base64=encode((FIXTURES / name).read_bytes()))
            status, reply = self.post(req)
            self.assertEqual(status, 200)
            self.assertEqual(reply.keys(), fixture("response").keys())
            self.assertEqual(reply["lines"], fixture("response")["lines"][:1])
            self.check_image(index, name)

    def test_simultaneous_identities(self):
        overlap = Barrier(2, timeout=1)

        def both(reply):
            overlap.wait()
            return success(reply)

        self.fake.script = both
        second = dict(self.req, image_base64=encode((FIXTURES / "blurred.png").read_bytes()),
                      call_id="second", correlation_id="group-2", installation="south",
                      product="DataMesh", feature="AIX-021", idempotency_key="submission-2")
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(self.post), pool.submit(self.post, second, "lab-b")]
            for i, req in enumerate([self.req, second]):
                status, reply = futures[i].result(timeout=3)
                self.assertEqual(status, 200)
                self.assertEqual(reply["gateway_call_id"], "gw-" + req["call_id"])
                self.assertEqual(reply["correlation_id"], req["correlation_id"])
                self.assertEqual(reply["usage"]["total_tokens"], 32 + i)
                expected = {k: req[k] for k in ("installation", "product", "feature", "call_id",
                                                "correlation_id", "model_policy", "sensitivity")}
                expected.update(reader_version="lab-2", copy_version="original-v1")
                outgoing, = [call for _, call in self.fake.calls if call["metadata"] == expected]
                image = outgoing["messages"][0]["content"][1]["image_url"]["url"]
                self.assertEqual(image, "data:image/png;base64," + req["image_base64"])
                headers = self.fake.headers[req["call_id"]]
                self.assertEqual(set(headers), {"Host", "Content-Length", "Accept-Encoding", "Content-Type"})
                self.assertEqual(headers["Host"], f"127.0.0.1:{self.fake.server_port}")
                self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(len(self.fake.calls), 2)

    def test_unknown_and_conflicting_identities(self):
        for change in [{"installation": "south"}, {"feature": "AIX-021"}, {"product": "DataMesh"}, {}]:
            self.check_error(403, "identity_conflict", "Caller identity does not match.",
                             req=dict(self.req, **change), caller="lab-a" if change else "unknown")
        self.assertEqual(self.fake.calls, [])

    def test_unavailable_and_redirect(self):
        self.fake.script = lambda _: (307, b"")
        reply = self.check_error(502, "gateway_refused", "The test gateway refused the request.")
        self.assertEqual(reply["gateway_call_id"], "gw-first")
        self.fake.shutdown()
        self.fake.server_close()
        self.check_error(502, "gateway_unavailable", "The test gateway is unavailable.")
        self.assertEqual(self.destinations, [self.server.server_address, self.fake.server_address] * 2)

    def test_invalid_request(self):
        for change in ({"page": 2}, {"media_type": "image/jpeg"}, {"threshold": True},
                       {"max_pages": 0}, {"threshold": float("nan")}, {"image_url": "file:///tmp"},
                       {"threshold": 1.1}, {"timeout_ms": False}, {"model_policy": "external"}):
            self.check_error(400, "invalid_request", "Invalid reading request.", req=dict(self.req, **change))
        self.assertEqual(self.fake.calls, [])

    def test_invalid_png(self):
        data = (FIXTURES / "printed.png").read_bytes()
        for bad in [b"", data[:-1], data + b"x", data[:50] + b"!" + data[51:],
                    data[:8] + chunk(b"IHDR", struct.pack(">II", 2001, 1000) + data[24:29]) + data[33:],
                    data[:33] + chunk(b"tEXt", b"hidden") + data[33:],
                    data[:33] + chunk(b"IDAT", b"broken") + data[-12:],
                    data[:33] + chunk(b"IDAT", zlib.compress(b"\0"*10_000_000)) + data[-12:],
                    data[:33] + chunk(b"IDAT", zlib.compress(b"\xff"*53928)) + data[-12:],
                    data + bytes(1_048_576)]:
            reply = self.check_error(422, "invalid_image", "A supported single PNG page is required.",
                                     req=dict(self.req, image_base64=encode(bad)))
            expected = fixture("error")
            expected["elapsed_ms"] = reply["elapsed_ms"]
            self.assertEqual(reply, expected)
        self.assertEqual(self.fake.calls, [])

    def test_confidence_decimal_round_trip(self):
        def substitute(reply):
            message = reply["choices"][0]["message"]
            self.assertIn(original, message["content"])
            message["content"] = message["content"].replace(original, token, 1)
            return success(reply)

        self.fake.script = substitute
        for original in ("0.96", "0.97"):  # Line and word.
            for token in ("1.00000000000000001", "-1e-999", "0.59999999999999999",
                          "1e999999999999999999999999"):
                with self.subTest(original=original, token=token):
                    self.invalid_reply()
            token = "6.00e-1"
            status, result = self.post()
            self.assertEqual(status, 200)
            line = result["lines"][0]
            item = line if original == "0.96" else line["words"][0]
            self.assertEqual(item["confidence"], 0.6)

    def test_invalid_evidence(self):
        for bad in [True, "1", None, float("nan"), float("inf"), -0.1, 1.1, "missing"]:
            word = self.fake.page["lines"][0]["words"][0]
            word["confidence"] = bad
            if bad == "missing":
                del word["confidence"]
            self.invalid_reply()
        for bounds in [[5, 0, 3, 9], [0, 0, 321, 10], [0, 0, 5, 169], [-1, 0, 3, 4],
                       [False, 0, 1, 1], [0, 7, 1, 7], [0, 1, 2], [1.0, 1, 3, 3]]:
            self.fake.page = fixture("gateway")
            self.fake.page["lines"][0]["bounds"] = bounds
            self.invalid_reply()
        for change in [{"page": 2}, {"page": True}, {"copy_version": "other"}, {"lines": [None]}]:
            self.fake.page = dict(fixture("gateway"), **change)
            self.invalid_reply()

    def test_malformed_envelope(self):
        for raw in [b"{}", b"bad", b"null", b"x"*262145,
                    b'{"choices":[{"finish_reason":"stop","message":null}],"id":"gw-first",'
                    b'"model":"scripted-ocr","model_version":"fake-1",'
                    b'"usage":{"prompt_tokens":20,"completion_tokens":12,"total_tokens":32}}']:
            self.fake.script = lambda reply: (200, raw)
            self.invalid_reply()

    def test_no_retained_content(self):
        marker = "private-F3xQ"
        # Put the input marker in actual pixels, and check both raw and encoded forms.
        width, height, pixels = png.decode(self.req["image_base64"])
        stamp = (marker + "-input").encode()
        self.req["image_base64"] = png.encode(width, height, stamp + pixels[len(stamp):])
        fragment = self.req["image_base64"][60:120]
        self.fake.page["lines"][0]["words"][0]["text"] = marker + "-output"
        captured = io.StringIO()
        handler = logging.StreamHandler(captured)
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        with TemporaryDirectory() as directory, chdir(directory), redirect_stdout(captured), redirect_stderr(captured):
            self.assertIn(marker + "-output", str(self.post()))
            self.assertIn(fragment, str(self.fake.calls))
            for status in [403, 200, 0]:
                self.fake.script = lambda _: (status, (marker + "-error").encode())
                result, reply = self.post()
                self.assertEqual(result, 502)
                self.assertNotIn(marker, str(reply))
            for disconnect in (False, True):
                done = Event()
                release = Event()
                self.fake.received.clear()

                def slow(reply):
                    release.wait(2)
                    done.set()
                    return success(reply)

                self.fake.script = slow
                result = self.post(dict(self.req, timeout_ms=75), disconnect=disconnect)
                self.assertTrue(self.fake.received.wait(1))
                if not disconnect:
                    self.assertEqual(result[0], 504)
                    self.assertNotIn(marker, str(result))
                release.set()
                self.assertTrue(done.wait(1))
            self.fake.page = fixture("gateway")
            self.fake.script = success
            status, clean = self.post(fixture("request"))
            self.assertEqual(status, 200)
            self.assertNotIn(marker, str(clean))
            self.assertNotIn(marker, str(vars(self.server)))
            self.assertNotIn(marker, captured.getvalue())
            for target in (clean, vars(self.server), captured.getvalue()):
                self.assertNotIn(fragment, str(target))
            self.assertEqual(list(Path(".").rglob("*")), [])
