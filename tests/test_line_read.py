"""Exercise the opt-in lab operation over real loopback HTTP."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stderr, redirect_stdout
import http.client
import io
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from threading import Barrier, Event

from lab import ReadCase, fixture, success
from reader import engine, png


# Independently measured crop intervals for tests/fixtures/printed.png.
BANDS = ((2, 50), (50, 97), (106, 154))


def scripted_crop(request):
    metadata = request["metadata"]
    index = metadata["line_index"]
    top, _ = BANDS[index]
    line = fixture("gateway")["lines"][index]
    for item in [line, *line["words"]]:
        item["bounds"][1] -= top
        item["bounds"][3] -= top
    return dict(page=1, copy_version=metadata["copy_version"], lines=[line])


def tiny_line(request):
    # For exercising limits without requiring a particular text layout.
    token = dict(text="A", script="Latin", bounds=[0, 0, 1, 1], confidence=0.6)
    return dict(page=1, copy_version=request["metadata"]["copy_version"],
                lines=[dict(token, words=[token])])


class LineReadTests(ReadCase):
    def setUp(self):
        super().setUp()
        self.req.update(operation="printed-lines", prepare=True)
        self.fake.page = scripted_crop

    def test_three_crops_one_page(self):
        self.req["call_id"] = "a"*80
        status, page = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(page["reader_version"], "lab-3")
        self.assertNotIn("gateway_call_id", page)
        self.assertEqual(page["usage"], dict(prompt_tokens=60, completion_tokens=36, total_tokens=96))
        self.assertEqual(len(page["alignment"]["words"]), 6)
        copy = page["reading_copy"]
        w, h, pixels = png.decode(copy["image_base64"])
        self.assertEqual((w, h, pixels), png.decode(self.req["image_base64"]))
        ids = set()
        expected = fixture("response")["lines"]
        for i, ((top, bottom), (path, request), crop, call, line, reference) in enumerate(zip(
                BANDS, self.fake.calls, copy["line_crops"], page["gateway_calls"],
                page["lines"], expected, strict=True)):
            self.assertEqual(path, "/v1/chat/completions")
            self.assertEqual(crop["bounds"], [0, top, w, bottom])
            meta = {k: self.req[k] for k in (*engine.IDENTITY, *engine.TRACE, "model_policy", "sensitivity")}
            self.assertEqual(request["metadata"], dict(meta, line_index=i,
                             reader_version="lab-3", copy_version=crop["crop_version"]))
            prompt, image = request["messages"][0]["content"]
            self.assertIn(crop["crop_version"], prompt["text"])
            self.assertNotIn(self.req["call_id"], prompt["text"])
            self.assertNotIn(reference["text"], prompt["text"])
            url = image["image_url"]["url"]
            prefix = "data:image/png;base64,"
            self.assertTrue(url.startswith(prefix))
            self.assertEqual(png.decode(url[len(prefix):]), (w, bottom-top, pixels[top*w:bottom*w]))
            self.assertEqual(call, dict(line_index=i, gateway_call_id="gw-"+crop["crop_version"],
                             usage=dict(prompt_tokens=20, completion_tokens=12, total_tokens=32)))
            ids.add(call["gateway_call_id"])
            for item in [reference, *reference["words"]]:
                item["original_box"] = item["box"]
                item["box"] = dict(item["box"], copy_version="contrast-v1")
            self.assertEqual(line, reference)
        self.assertEqual(len(ids), 3)
        self.assertEqual(self.destinations, [self.server.server_address] + [self.fake.server_address]*3)

    def test_rotated_boxes_and_agreement_use_the_correct_space(self):
        w, h, data = png.decode(self.req["image_base64"])
        # Store the same page turned left. The reader corrects it clockwise.
        source = bytes(data[x + y*w] for x in reversed(range(w)) for y in range(h))
        self.req.update(clockwise=90, image_base64=png.encode(h, w, source))
        status, page = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(page["copy_version"], "contrast-v1-cw90")
        self.assertEqual(png.decode(page["reading_copy"]["image_base64"]), (w, h, data))
        self.assertEqual(png.decode(self.req["image_base64"])[2], source)
        self.assertEqual([x["region"] for x in page["alignment"]["words"]], list(range(6)))
        for line, ref in zip(page["lines"], fixture("gateway")["lines"], strict=True):
            for item, expected in zip([line, *line["words"]], [ref, *ref["words"]], strict=True):
                x0, y0, x1, y1 = expected["bounds"]
                self.assertEqual(item["box"]["bounds"], expected["bounds"])
                self.assertEqual(item["box"]["copy_version"], page["copy_version"])
                self.assertEqual(item["original_box"], dict(page=1, coordinates="pixels-top-left",
                                 copy_version="original-v1", bounds=[y0, w-x1, y1, w-x0]))

    def test_large_rotated_crop_never_reenters_upload_decoder(self):
        rng = random.Random(314)
        src = b"".join(row*2 for row in (rng.randbytes(1000) for _ in range(1000)))
        self.req.update(clockwise=90, image_base64=png.encode(2000, 1000, src))
        self.fake.page = tiny_line
        status, page = self.post()
        self.assertEqual(status, 200)
        _, call = self.fake.calls[0]
        image = call["messages"][0]["content"][1]["image_url"]["url"].split(",")[1]
        self.assertEqual(image, page["reading_copy"]["image_base64"])
        self.assertGreater(len(base64.b64decode(image)), png.MAX_BYTES)
        self.assertEqual(page["lines"][0]["original_box"]["bounds"], [0, 999, 1, 1000])

    def test_preflight_limits(self):
        for change in (dict(prepare=False), dict(operation="lines"), dict(prepare=1),
                       dict(line_index=1), dict(max_lines=40)):
            self.assertEqual(self.post(dict(self.req, **change))[0], 400)
        for pixel in (0, 255, 120):
            self.req["image_base64"] = png.encode(30, 20, bytes([pixel])*600)
            self.check_error(422, "no_lines", "No printed line crops were found.")
        block = bytes([0] + [255]*59)
        self.req["image_base64"] = png.encode(10, 198, block*33)
        self.check_error(422, "too_many_lines", "The printed line limit was exceeded.")
        self.assertFalse(self.fake.calls)
        self.req["image_base64"] = png.encode(10, 192, block*32)
        self.fake.page = tiny_line
        status, page = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(len(self.fake.calls), 32)
        self.assertEqual(len(page["gateway_calls"]), 32)

    def test_reject_missing_or_wrong_crop_evidence(self):
        def bad_page(req):
            result = scripted_crop(req)
            line = result["lines"][0]
            if case == "wrong version":
                result["copy_version"] = "contrast-v1"
            elif case == "extra line":
                result["lines"].append(line)
            elif case == "whole page coordinates":
                line["bounds"][3] = 49  # Inside the page but outside this 48-row crop.
            elif case == "no words":
                del line["words"]
            elif case == "no confidence":
                del line["words"][0]["confidence"]
            elif case == "wrong page":
                result["page"] = 2
            elif case == "plain text":
                return line["text"]
            return result

        self.fake.page = bad_page
        for case in ("wrong version", "extra line", "whole page coordinates", "no words",
                     "no confidence", "wrong page", "plain text"):
            with self.subTest(case=case):
                self.fake.calls.clear()
                failure = self.invalid_reply()
                self.assertEqual(len(self.fake.calls), 1)
                self.assertNotIn("reading_copy", failure)
                self.assertNotIn("usage", failure["gateway_calls"][0])

    def test_reject_line_breaks_in_line_and_word_text(self):
        def broken(req):
            page = scripted_crop(req)
            if req["metadata"]["line_index"] == 1:
                line = page["lines"][0]
                item = line["words"][0] if word else line
                item["text"] = "নীল" + separator + suffix
            return page

        self.fake.page = broken
        for word in (False, True):
            for separator, suffix in (("\n", "আকাশ"), ("\r", ""), ("\r\n", "আকাশ"),
                                      ("\x85", ""), ("\u2028", "আকাশ"), ("\u2029", "")):
                with self.subTest(word=word, separator=separator, suffix=suffix):
                    self.fake.calls.clear()
                    failure = self.invalid_reply()
                    self.assertEqual(len(self.fake.calls), 2)
                    first, second = failure["gateway_calls"]
                    self.assertEqual(first["usage"]["total_tokens"], 32)
                    self.assertNotIn("usage", second)
                    self.assertNotIn("usage", failure)
                    self.assertNotIn("reading_copy", failure)

    def test_preserve_spacing_within_a_line(self):
        text = "  Blue\t sky "

        def spaced(req):
            page = scripted_crop(req)
            if req["metadata"]["line_index"] == 0:
                page["lines"][0]["text"] = text
            return page

        self.fake.page = spaced
        status, page = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(page["lines"][0]["text"], text)

    def test_reject_unaccountable_usage_and_duplicate_ids(self):
        def script(reply):
            if duplicate:
                reply["id"] = "repeated"
            else:
                reply["usage"].update(prompt_tokens=2**31, completion_tokens=0, total_tokens=2**31)
            return success(reply)

        self.fake.script = script
        for duplicate in (True, False):
            self.fake.calls.clear()
            failure = self.invalid_reply()
            self.assertEqual(len(self.fake.calls), 2 if duplicate else 1)
            self.assertEqual(len(failure["gateway_calls"]), 1)
            self.assertEqual("usage" in failure["gateway_calls"][0], duplicate)
            self.assertNotIn("usage", failure)

    def test_total_gateway_reply_budget(self):
        def script(reply):
            raw = json.dumps(reply).encode()
            return 200, raw.ljust(length, b" ")

        self.fake.script = script
        for length, attempted in ((engine.MAX_REPLY, 1), (engine.MAX_REPLY//2+1, 2)):
            self.fake.calls.clear()
            self.invalid_reply()
            self.assertEqual(len(self.fake.calls), attempted)

    def test_mismatched_gateway_receipt_aborts_the_page(self):
        def script(reply):
            return success(dict(reply, id="wrong-call"))

        self.fake.script = script
        failure = self.invalid_reply()
        self.assertEqual(len(self.fake.calls), 1)
        receipt, = failure["gateway_calls"]
        self.assertEqual(receipt["gateway_call_id"],
                         "gw-" + self.fake.calls[0][1]["metadata"]["copy_version"])
        self.assertNotIn("usage", receipt)

    def test_overlapping_installations_and_foreign_crop(self):
        second = dict(self.req, installation="south", product="DataMesh", feature="AIX-021",
                      call_id="second", correlation_id="other-group")
        barrier = Barrier(2, timeout=1)
        versions = {}

        def page(request):
            metadata = request["metadata"]
            item = scripted_crop(request)
            if metadata["line_index"] == 0:
                versions[metadata["call_id"]] = item["copy_version"]
                barrier.wait()
                if swap and metadata["call_id"] == "second":
                    item["copy_version"] = versions["first"]
            return item

        self.fake.page = page
        for swap in (False, True):
            self.fake.calls.clear()
            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(self.post)
                b = pool.submit(self.post, second, "lab-b")
                for req, result in ((self.req, a), (second, b)):
                    status, data = result.result(timeout=3)
                    sent = [c["metadata"] for _, c in self.fake.calls
                            if c["metadata"]["call_id"] == req["call_id"]]
                    self.assertEqual(data["correlation_id"], req["correlation_id"])
                    for meta in sent:
                        for key in (*engine.IDENTITY, *engine.TRACE):
                            self.assertEqual(meta[key], req[key])
                    if swap and req == second:
                        self.assertEqual(status, 502)
                        self.assertEqual(data["error"]["code"], "invalid_reply")
                        self.assertEqual(len(sent), 1)
                        self.assertNotIn("lines", data)
                    else:
                        self.assertEqual(status, 200)
                        self.assertEqual(data["usage"]["total_tokens"], 99 if req == second else 96)
                        self.assertEqual([x["gateway_call_id"] for x in data["gateway_calls"]],
                                         ["gw-"+meta["copy_version"] for meta in sent])
            self.assertNotEqual(versions["first"], versions["second"])

    def test_later_refusal_discards_content_without_retry(self):
        marker = "private-word-LQ"

        def script(reply):
            if len(self.fake.calls) == 2:
                return 307, marker.encode()
            msg = reply["choices"][0]["message"]
            msg["content"] = msg["content"].replace("Blue", marker)
            return success(reply)

        self.fake.script = script
        captured = io.StringIO()
        with TemporaryDirectory() as path, chdir(path), redirect_stdout(captured), redirect_stderr(captured):
            failed = self.check_error(502, "gateway_refused", "The test gateway refused the request.")
            self.assertEqual(len(self.fake.calls), 2)
            first, second = failed["gateway_calls"]
            self.assertEqual(first["usage"]["total_tokens"], 32)
            self.assertEqual(set(second), {"line_index", "gateway_call_id"})
            self.assertNotIn("reading_copy", failed)
            self.assertNotIn("usage", failed)
            self.fake.script = success
            status, clean = self.post()
            self.assertEqual(status, 200)
            for value in (failed, clean, captured.getvalue(), vars(self.server)):
                self.assertNotIn(marker, str(value))
            self.assertEqual(list(Path(".").iterdir()), [])

    def wait_on_second(self, reply):
        self.fake.wait_for_close = True
        return success(reply)

    def test_full_page_shares_one_deadline(self):
        # Both replies fit separately but exceed the caller budget together.
        second_done = Event()

        def delayed(reply):
            second_done.wait(0.25)
            if len(self.fake.calls) == 2:
                second_done.set()
            return success(reply)

        self.fake.script = delayed
        status, error = self.post(dict(self.req, timeout_ms=400))
        self.assertEqual(status, 504)
        self.assertTrue(second_done.wait(1))
        self.assertEqual(len(self.fake.calls), 2)
        self.assertEqual(len(error["gateway_calls"]), 1)
        self.assertNotIn("lines", error)

    def test_timeout_closes_second_crop(self):
        self.fake.script = self.wait_on_second
        status, error = self.post(dict(self.req, timeout_ms=200))
        self.assertEqual(status, 504)
        self.assertNotIn("lines", error)
        self.assertEqual(len(error["gateway_calls"]), 1)
        self.assertTrue(self.fake.disconnected.wait(1))
        self.assertEqual(len(self.fake.calls), 2)

    def test_disconnect_closes_second_crop(self):
        self.fake.script = self.wait_on_second
        client = http.client.HTTPConnection(*self.server.server_address, timeout=2)
        try:
            client.request("POST", "/v1/read", json.dumps(self.req),
                           {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})
            self.assertTrue(self.fake.waiting_for_close.wait(1))
        finally:
            client.close()
        self.assertTrue(self.fake.disconnected.wait(1))
        self.assertEqual(len(self.fake.calls), 2)
