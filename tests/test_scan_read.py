"""Loopback only. Generate fresh scan bars and independent pixel coordinates."""
import base64
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from random import Random
from threading import Barrier, Event
import time
from unittest.mock import patch

from lab import ReadCase, success
from reader import engine, png, scan

W, H = 321, 110
STARTS = (20, 55, 90)
RUNS = ((10, 55), (75, 130), (150, 205), (225, 280), (300, 311))


def shift(x, rise):
    step = (x*abs(rise)+160)//320
    return step if rise >= 0 else -rise-step


def source_point(x, y, turn):
    return {0: (x, y), 90: (y, W-1-x), 180: (W-1-x, H-1-y), 270: (H-1-y, x)}[turn]


def draw(rise, turn=0):
    """Create the upload and the expected reading copy separately."""
    w, h = (H, W) if turn % 180 else (W, H)
    source = bytearray([208])*w*h
    expected = bytearray([255])*W*(H+abs(rise))
    for top in STARTS:
        for left, right in RUNS:
            for y in range(top, top+5):
                for x in range(left, right):
                    a, b = source_point(x, y-shift(x, rise), turn)
                    source[b*w+a] = 0
                    expected[y*W+x] = 25
    return png.encode(w, h, source), bytes(expected)


def original(box, rise, turn):
    left, top, right, bottom = box
    coords = [source_point(x, y-shift(x, rise), turn)
              for x in range(left, right) for y in range(top, bottom)
              if 0 <= y-shift(x, rise) < H]
    xs, ys = zip(*coords)
    return [min(xs), min(ys), max(xs)+1, max(ys)+1]


def scripted(req):
    version = req["metadata"]["copy_version"]
    words = [dict(text="দিন", script="Bengali", bounds=[10, 10, 55, 15], confidence=0.89),
             dict(text="Sky", script="Latin", bounds=[75, 10, 130, 15], confidence=0.724)]
    line = dict(text="দিন Sky", script="Mixed", bounds=[10, 10, 130, 15], confidence=0.68, words=words)
    return dict(page=1, copy_version=version, lines=[line])


def tiny(req):
    word = dict(text="A", script="Latin", bounds=[0, 0, 1, 1], confidence=1)
    return dict(page=1, copy_version=req["metadata"]["copy_version"],
                lines=[dict(word, words=[word])])


class ScanReadTests(ReadCase):
    def setUp(self):
        super().setUp()
        self.req.update(operation="scan-lines", prepare=True, image_base64=draw(17)[0])
        self.fake.page = scripted

    def assert_private_failure(self, response):
        self.assertEqual(response["reader_version"], "lab-4")
        self.assertEqual(response["status"], "failure")
        self.assertTrue(response.keys() <= {"reader_version", "call_id", "correlation_id",
                                           "status", "error", "gateway_calls", "elapsed_ms"})
        for call in response.get("gateway_calls", []):
            self.assertTrue(call.keys() <= {"line_index", "gateway_call_id", "usage"})
            self.assertNotIn("cw", call["gateway_call_id"])
        self.assertNotIn("দিন", json.dumps(response, ensure_ascii=False))

    def test_exact_preparation_crops_and_inverse_both_signs_all_turns(self):
        ids = set()
        for rise in (17, -17, 0):
            for turn in (0, 90, 180, 270):
                self.fake.calls.clear()
                image, expected = draw(rise, turn)
                req = dict(self.req, image_base64=image, clockwise=turn)
                status, page = self.post(req)
                self.assertEqual(status, 200)
                self.assertEqual(page["reader_version"], "lab-4")
                self.assertEqual(page["usage"], dict(prompt_tokens=60, completion_tokens=36, total_tokens=96))
                self.assertEqual(page["copy_version"], f"scan-v1-cw{turn}-r{rise}")
                copy = page["reading_copy"]
                self.assertEqual(copy["copy_version"], page["copy_version"])
                self.assertEqual(copy["transform"], dict(kind="column-shift-v1", upright_width=W,
                                                         upright_height=H, rise=rise))
                self.assertEqual((copy["width"], copy["height"], copy["clockwise"]), (W, H+abs(rise), turn))
                self.assertEqual(png.decode(copy["image_base64"]), (W, H+abs(rise), expected))
                self.assertEqual(copy["regions"], [[x, y, r, y+5] for y in STARTS for x, r in RUNS])
                first_version = copy["line_crops"][0]["crop_version"]
                prefix = first_version.rsplit("-", 1)[0]
                self.assertRegex(prefix, r"^scan-line-v1-[0-9a-f]{32}$")
                for i, (top, line, call, receipt, crop) in enumerate(zip(
                        STARTS, page["lines"], self.fake.calls, page["gateway_calls"],
                        copy["line_crops"], strict=True)):
                    self.assertEqual(call[0], "/v1/chat/completions")
                    version = f"{prefix}-{i}"
                    self.assertNotIn(version, ids)
                    ids.add(version)
                    self.assertEqual(crop, dict(bounds=[0, top-10, W, top+15], crop_version=version))
                    meta = {key: req[key] for key in (*engine.IDENTITY, *engine.TRACE, "model_policy", "sensitivity")}
                    self.assertEqual(call[1]["metadata"], dict(meta, reader_version="lab-4",
                                                              line_index=i, copy_version=version))
                    prompt, sent = call[1]["messages"][0]["content"]
                    self.assertIn(version, prompt["text"])
                    self.assertNotIn("দিন", prompt["text"])
                    self.assertNotIn(req["idempotency_key"], prompt["text"])
                    b64 = sent["image_url"]["url"].removeprefix("data:image/png;base64,")
                    self.assertEqual(png.decode(b64), (W, 25, expected[(top-10)*W:(top+15)*W]))
                    self.assertEqual(receipt, dict(line_index=i, gateway_call_id="gw-"+version,
                                                   usage=dict(prompt_tokens=20, completion_tokens=12, total_tokens=32)))
                    self.assertEqual(line["text"], "দিন Sky")
                    for item, bounds, confidence in zip([line, *line["words"]],
                            [[10, top, 130, top+5], [10, top, 55, top+5], [75, top, 130, top+5]],
                            [0.68, 0.89, 0.724], strict=True):
                        self.assertEqual(item["box"], dict(bounds=bounds, copy_version=copy["copy_version"],
                                                           page=1, coordinates="pixels-top-left"))
                        self.assertEqual(item["original_box"], dict(bounds=original(bounds, rise, turn),
                                         copy_version="original-v1", page=1, coordinates="pixels-top-left"))
                        self.assertEqual(item["confidence"], confidence)
                self.assertEqual([v["region"] for v in page["alignment"]["words"]], [0, 1, 5, 6, 10, 11])
                self.assertTrue(all(v["overlap"] == 1 for v in page["alignment"]["words"]))

    def test_clip_one_pixel_reject_only_padding(self):
        # On the first row of the crop one of two adjacent columns is padding.
        x = next(i for i in range(W-1) if shift(i, 17) == 10 and shift(i+1, 17) == 11)

        def clip(req):
            if req["metadata"]["line_index"] > 0:
                return scripted(req)
            packet = tiny(req)
            line = packet["lines"][0]
            line["bounds"] = [x+int(case == "line"), 0, x+2, 1]
            line["words"][0]["bounds"] = [x+int(case != "partial"), 0, x+2, 1]
            return packet

        self.fake.page = clip
        for case in ("partial", "line", "word"):
            self.fake.calls.clear()
            if case == "partial":
                status, result = self.post()
                self.assertEqual(status, 200)
                line = result["lines"][0]
                for item in (line, line["words"][0]):
                    self.assertEqual(item["original_box"]["bounds"], [x, 0, x+1, 1])
            else:
                failure = self.invalid_reply()
                self.assert_private_failure(failure)
                self.assertEqual(len(self.fake.calls), 1)
                self.assertNotIn("usage", failure["gateway_calls"][0])

    def test_preflight(self):
        for invalid in (dict(prepare=False), dict(prepare=1), dict(clockwise=45),
                        dict(geometry={}), dict(transform={}), dict(rise=1), dict(line_index=0)):
            status, failure = self.post(dict(self.req, **invalid))
            self.assertEqual(status, 400)
            self.assert_private_failure(failure)
        for w, h, data, code in [
            (160, 100, bytes(16000), "no_lines"), (4097, 1, bytes(4097), "invalid_image"),
            (2, 2, bytes([0, 0, 0, 255]), "unsupported_scan"),
            (48, 396, ((bytes(13)+bytes([255])*35)*3 + bytes([255])*48*9)*33, "too_many_lines"),
            (4096, 39, ((bytes([255]*2+[0]*3+[255]*3)*512)*3 + bytes([255])*40960)*3,
             "too_many_regions"),
        ]:
            status, failure = self.post(dict(self.req, image_base64=png.encode(w, h, data)))
            self.assertEqual((status, failure["error"]["code"]), (422, code))
            self.assert_private_failure(failure)
        status, failure = self.post(caller="lab-b")
        self.assertEqual(status, 403)
        self.assert_private_failure(failure)
        self.assertFalse(self.fake.calls)

    def test_padded_overflow_and_region_boundary(self):
        w, h, source = png.decode(draw(17)[0])
        padded = source + bytes([208])*w*(4080-h)
        status, data = self.post(dict(self.req, image_base64=png.encode(w, 4080, padded)))
        self.assertEqual((status, data["error"]["code"]), (422, "invalid_image"))
        self.assert_private_failure(data)
        self.assertFalse(self.fake.calls)
        self.fake.page = tiny
        raw = ((bytes([255]*2+[0]*3+[255]*3)*512)*3 + bytes([255])*40960)*2
        status, data = self.post(dict(self.req, image_base64=png.encode(4096, 26, raw)))
        self.assertEqual(status, 200)
        self.assertEqual(len(data["reading_copy"]["regions"]), 1024)
        self.assertEqual(len(data["lines"]), 2)

    def test_last_line_and_exact_reply_budget(self):
        raw = ((bytes(13)+bytes([255])*35)*3 + bytes([255])*48*9)*32
        self.fake.page = tiny
        self.req["image_base64"] = png.encode(48, 384, raw)

        def padded(reply):
            size = engine.MAX_REPLY//32 + int(len(self.fake.calls) == 32 and over)
            return 200, json.dumps(reply).encode().ljust(size, b" ")

        self.fake.script = padded
        for over in (False, True):
            self.fake.calls.clear()
            status, data = self.post()
            self.assertEqual(len(self.fake.calls), 32)
            if over:
                self.assertEqual((status, data["error"]["code"]), (502, "invalid_reply"))
                self.assert_private_failure(data)
                self.assertEqual(sum("usage" in item for item in data["gateway_calls"]), 31)
            else:
                self.assertEqual((status, len(data["lines"])), (200, 32))
                self.assertEqual(data["usage"]["total_tokens"], 32*32)
                self.assertEqual(data["gateway_calls"][-1]["line_index"], 31)

    def test_late_failure_keeps_only_available_call_records(self):
        def gateway_page(req):
            data = scripted(req)
            if req["metadata"]["line_index"] == 1:
                line = data["lines"][0]
                if mode == "version":
                    data["copy_version"] = "stale"
                if mode == "word":
                    line["words"][0]["bounds"] = [0, 0, W, 25]
                if mode == "field":
                    line["words"][0]["original_box"] = [1, 2, 3, 4]
                if mode == "lines":
                    line["text"] += "\n"
            return data

        def gateway_reply(reply):
            if mode == "refusal" and len(self.fake.calls) == 2:
                return 429, b"not for the caller"
            return success(reply)

        self.fake.page, self.fake.script = gateway_page, gateway_reply
        for mode in ("refusal", "version", "word", "field", "lines"):
            self.fake.calls.clear()
            status, failure = self.post()
            self.assertEqual(status, 502)
            self.assert_private_failure(failure)
            self.assertEqual(failure["error"]["code"], "gateway_refused" if mode == "refusal" else "invalid_reply")
            self.assertEqual(len(self.fake.calls), 2)
            first, second = failure["gateway_calls"]
            self.assertEqual(first["usage"]["total_tokens"], 32)
            self.assertNotIn("usage", second)
            self.assertNotIn("not for the caller", str(failure))

    def test_simultaneous_identities_and_swapped_crop(self):
        other = dict(self.req, installation="south", product="DataMesh", feature="AIX-021",
                     call_id="second", correlation_id="south-group", image_base64=draw(-17, 270)[0],
                     clockwise=270)
        barrier = Barrier(2, timeout=1)
        versions = {}

        def parallel(req):
            meta = req["metadata"]
            packet = scripted(req)
            item = packet["lines"][0]
            if meta["installation"] == "south":
                item["text"] = "দিন Star"
                item["words"][1]["text"] = "Star"
            if meta["line_index"] == 0:
                versions[meta["call_id"]] = packet["copy_version"]
                barrier.wait()
                if swap and meta["call_id"] == "second":
                    packet["copy_version"] = versions["first"]
            return packet

        self.fake.page = parallel
        for swap in (False, True):
            self.fake.calls.clear()
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.post)
                second = pool.submit(self.post, other, "lab-b")
                status, a = first.result(timeout=3)
                code, b = second.result(timeout=3)
            self.assertEqual(status, 200)
            self.assertEqual(a["reading_copy"]["transform"]["rise"], 17)
            self.assertEqual(a["usage"]["total_tokens"], 96)
            self.assertNotIn("Star", json.dumps(a["lines"]))
            self.assertEqual(b["correlation_id"], "south-group")
            self.assertNotEqual(versions["first"], versions["second"])
            if swap:
                self.assertEqual((code, b["error"]["code"]), (502, "invalid_reply"))
                self.assert_private_failure(b)
                self.assertEqual(len(b["gateway_calls"]), 1)
                self.assertNotIn(versions["first"], str(b))
            else:
                self.assertEqual(code, 200)
                self.assertEqual(b["reading_copy"]["transform"]["rise"], -17)
                self.assertEqual(b["usage"]["total_tokens"], 99)
                self.assertEqual(b["lines"][0]["text"], "দিন Star")
            for req, result in [(self.req, a), (other, b)]:
                sent = [call["metadata"] for _, call in self.fake.calls
                        if call["metadata"]["call_id"] == req["call_id"]]
                for meta, receipt in zip(sent, result["gateway_calls"], strict=True):
                    for k in (*engine.IDENTITY, *engine.TRACE):
                        self.assertEqual(meta[k], req[k])
                    self.assertEqual(receipt["gateway_call_id"], "gw-"+meta["copy_version"])

    def test_deadline_and_disconnect_during_preparation(self):
        entered, release, stopped = Event(), Event(), Event()

        def delayed(width, height, raw, check):
            entered.set()
            release.wait(0.15)
            try:
                check()
            except engine.GatewayError as exc:
                if exc.code == "timeout":
                    stopped.set()
                raise
            raise AssertionError("Preparation continued after cancellation")

        with patch.object(scan, "_darkness", delayed):
            status, failure = self.post(dict(self.req, timeout_ms=75))
            self.assertTrue(entered.is_set())
            self.assertTrue(stopped.is_set())
            self.assertEqual((status, failure["error"]["code"]), (504, "timeout"))
            self.assert_private_failure(failure)
            entered.clear()
            stopped.clear()
            client = http.client.HTTPConnection(*self.server.server_address, timeout=2)
            try:
                client.request("POST", "/v1/read", json.dumps(self.req),
                               {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})
                self.assertTrue(entered.wait(1))
            finally:
                client.close()
                release.set()
            self.assertTrue(stopped.wait(1))
        self.assertFalse(self.fake.calls)

    def test_disconnect_after_first_response(self):
        def wait_on_second(reply):
            self.fake.wait_for_close = True
            return success(reply)

        self.fake.script = wait_on_second
        client = http.client.HTTPConnection(*self.server.server_address, timeout=2)
        try:
            client.request("POST", "/v1/read", json.dumps(self.req),
                           {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})
            self.assertTrue(self.fake.waiting_for_close.wait(1))
        finally:
            client.close()
        self.assertTrue(self.fake.disconnected.wait(1))
        self.assertEqual(len(self.fake.calls), 2)

    def test_timeout_does_not_restart_for_second_crop(self):
        def delay(reply):
            time.sleep(0.2)
            return success(reply)

        self.fake.script = delay
        status, failure = self.post(dict(self.req, timeout_ms=325))
        self.assertEqual((status, failure["error"]["code"]), (504, "timeout"))
        self.assert_private_failure(failure)
        self.assertEqual(len(failure["gateway_calls"]), 1)
        self.assertEqual(len(self.fake.calls), 2)

    def test_full_height_crop_reuses_copy_at_prepared_size_limit(self):
        rng = Random(314)
        table = bytes(255 if x < 140 else x-140 for x in range(256))
        data = b"".join(rng.randbytes(1000)*2 for _ in range(1000)).translate(table)
        self.fake.page = tiny
        req = dict(self.req, clockwise=90, image_base64=png.encode(2000, 1000, data))
        with patch.object(engine.layout, "line_png", side_effect=AssertionError("Unexpected re-encode")):
            status, result = self.post(req)
        self.assertEqual(status, 200)
        self.assertEqual(len(self.fake.calls), 1)
        url = self.fake.calls[0][1]["messages"][0]["content"][1]["image_url"]["url"]
        encoded = url.removeprefix("data:image/png;base64,")
        self.assertEqual(encoded, result["reading_copy"]["image_base64"])
        size = len(base64.b64decode(encoded, validate=True))
        self.assertGreater(size, png.MAX_BYTES)
        self.assertLessEqual(size, png.MAX_COPY_BYTES)
