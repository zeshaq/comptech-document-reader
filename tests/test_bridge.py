"""Reader trial contract. No network or model dependencies."""
from base64 import b64decode
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from bench.bridge import contract as api
from reader import engine, png
from reader.gateway import GatewayError

FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures"
READING = json.loads((FIXTURES / "gateway.json").read_bytes())
USAGE = dict(prompt_tokens=8, completion_tokens=4, total_tokens=12)
ID = "ab" * 16
HEADERS = [("X-Comptech-Call-ID", ID), ("x-comptech-model-revision", api.REVISION)]


def selected(**changes):
    return json.dumps(dict(json.loads(api.fixture(api.NORTH)), **changes)).encode()


def answer(content=None):
    if content is None:
        content = json.dumps(READING, ensure_ascii=False)
    return dict(id="chatcmpl-" + "cd"*16, model=api.MODEL, object="chat.completion", created=1,
                choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=content))],
                usage=USAGE.copy())


class PageTests(unittest.TestCase):
    def test_both_identities_and_exact_versions(self):
        traces = set()
        for account in api.ACCOUNTS:
            for turn in (None, 0, 90, 180, 270):
                raw = api.fixture(account, turn)
                page = api.prepare(raw, account)
                part, = page.parts
                req = json.loads(raw)
                expected = "original-v1" if turn is None else "contrast-v1" + (f"-cw{turn}" if turn else "")
                self.assertEqual(page.version, expected)
                self.assertEqual(part.version, expected)
                self.assertEqual(page.timeout_ms, 2000)
                self.assertEqual(page.width, 168 if turn in (90, 270) else 320)
                self.assertEqual(page.height, 320 if turn in (90, 270) else 168)
                for trace in (page.call_id, page.correlation_id):
                    self.assertRegex(trace, r"^[0-9a-f]{32}$")
                    self.assertNotIn(trace, traces)
                    traces.add(trace)
                model = json.loads(part.body)
                self.assertEqual(model["model"], api.MODEL)
                url = model["messages"][0]["content"][1]["image_url"]["url"]
                self.assertTrue(url.startswith("data:image/png;base64,"))
                req["image_base64"] = url.split(",")[1]
                self.assertEqual(png.validate(req["image_base64"]), (page.width, page.height))
                self.assertNotIn(req["image_base64"], repr(page))
                wire = json.loads(engine.payload(req, expected))
                wire["model"] = api.MODEL
                self.assertEqual(part.body, json.dumps(wire).encode())
                self.assertEqual(part.reserved, (len(part.body)+1)//2 + 2048)
                if turn is None:
                    self.assertEqual(len(part.body), 5727 if account == api.NORTH else 5728)
                    self.assertEqual(part.reserved, 4912)
                    self.assertEqual(len(b64decode(req["image_base64"])), 3603)

    def test_identity_trace_unsupported_and_controls(self):
        for changed in ({"installation":"south"}, {"product":"DataMesh"}, {"feature":"AIX-021"},
                        {"call_id":"f"*31}, {"call_id":"A"*32}, {"correlation_id":True},
                        {"call_id":"a"*32, "correlation_id":"a"*32}, {"model":api.MODEL},
                        {"operation":"scan-lines","prepare":True}, {"timeout_ms":0},
                        {"sensitivity":"real"}, {"threshold":0.2}, {"image_base64":png.encode(1,1,b"x")},
                        {"image_base64":png.encode(4097,1,b"x"*4097)}):
            with self.subTest(fields=list(changed)), self.assertRaises(GatewayError):
                api.prepare(selected(**changed), api.NORTH)
        for raw in (b'{}', b'{"a":1,"a":2}', b'\xff', b' ' * 3_000_001, api.fixture(api.SOUTH)):
            with self.assertRaises(GatewayError):
                api.prepare(raw, api.NORTH)
        self.assertEqual(api.prepare(selected(timeout_ms=30001), api.NORTH).timeout_ms, 2000)
        self.assertEqual(api.prepare(selected(timeout_ms=2), api.NORTH).timeout_ms, 2)

    def test_outgoing_instruction_and_image_pins(self):
        original = engine.payload
        for old, new in (("Preserve uncertain spellings.", "guess"), ("data:image/png", "file:"),
                         ("iVBORw0KGgo", "ABCD"), ("offline", "other"), ("json_object","text")):
            with patch.object(engine, "payload", lambda *a, **k: original(*a, **k).replace(old,new)):
                with self.assertRaises(GatewayError):
                    api.prepare(api.fixture(api.NORTH), api.NORTH)

    def test_exact_fresh_window_allowance(self):
        req = api.fixture(api.SOUTH)
        self.assertEqual(api.prepare(req, api.SOUTH, api.Limits(1,4912,4912)).parts[0].reserved,4912)
        for limits in [api.Limits(0,80000,240000), api.Limits(1,4911,240000), api.Limits(1,80000,4911)]:
            with self.assertRaisesRegex(GatewayError, "^page_limit$"):
                api.prepare(req, api.SOUTH, limits)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.page = api.prepare(api.fixture(api.NORTH), api.NORTH)
        self.receipt = {}
        self.ids = set()

    def headers(self, headers=HEADERS, status=200):
        api.accept_headers(status, headers, self.receipt, self.ids)

    def read(self, reply, page=None):
        page = page or self.page
        raw = reply if isinstance(reply, bytes) else json.dumps(reply).encode()
        return api.reading(raw, page, page.parts[0], self.receipt)

    def test_exact_receipt_must_be_unique(self):
        self.headers()
        self.assertEqual(self.receipt, {"gateway_call_id":ID, "model_version":api.REVISION})
        lines = self.read(answer())
        self.assertEqual(self.receipt["usage"], USAGE)
        self.assertEqual([x["text"] for x in lines], [x["text"] for x in READING["lines"]])
        self.assertEqual(lines[1]["words"][0]["confidence"], 0.87)
        self.assertEqual(lines[1]["words"][1]["box"]["bounds"], [112,67,160,87])
        self.receipt = {}
        with self.assertRaisesRegex(GatewayError,"invalid_reply"):
            self.headers()
        self.assertEqual(self.receipt, {})

    def test_failure_and_ambiguous_headers(self):
        for status in (401, 403, 408, 429, 500, 502, 503, 307):
            for hdr in ([], HEADERS[:1]):
                self.receipt, self.ids = {}, set()
                with self.assertRaisesRegex(GatewayError,"gateway_refused"):
                    self.headers(hdr,status)
                self.assertEqual(self.receipt, {"gateway_call_id":ID} if hdr else {})
        call, rev = HEADERS
        for hdr in ([],[call],[rev],[call,call,rev],[call,rev,rev],[call,(rev[0],"f"*40)],
                    [(call[0],ID.upper()),rev],[(call[0],"a"*33),rev],
                    [("x-request-id",ID),rev],[call,rev,("X-Comptech-Other", "unsafe")]):
            self.receipt, self.ids = {}, set()
            with self.assertRaisesRegex(GatewayError,"invalid_reply"):
                self.headers(hdr)
        self.receipt, self.ids = {}, set()
        with self.assertRaisesRegex(GatewayError, "invalid_reply"):
            self.headers(HEADERS, 502)
        self.assertEqual(self.receipt, {"gateway_call_id":ID})

    def test_bad_envelope_or_usage(self):
        self.headers()
        choice = answer()["choices"][0]
        for mutation in (dict(model="scripted-ocr"), dict(model_version=api.REVISION),
                         dict(id=ID), dict(error="bad"), dict(created=True), dict(object="text"),
                         dict(choices=[choice,choice]),dict(choices=[dict(choice, index=False)]),
                         dict(choices=[dict(choice, finish_reason="length")]),
                         dict(usage=dict(USAGE,total_tokens=13)),dict(usage=dict(USAGE,other=1)),
                         dict(usage=dict(prompt_tokens=True,completion_tokens=11,total_tokens=12)),
                         dict(usage=dict(prompt_tokens=2**31,completion_tokens=0,total_tokens=2**31))):
            with self.assertRaisesRegex(GatewayError,"^invalid_reply$"):
                self.read(dict(answer(), **mutation))
        for raw in (b'{"id":"a","id":"a"}', b"\xff", b"[" * 6000, b"0"*280000):
            with self.assertRaisesRegex(GatewayError,"invalid_reply"):
                self.read(raw)
        self.assertNotIn("usage",self.receipt)

    def test_bad_readings_keep_real_usage_only(self):
        self.headers()
        bare = json.dumps(READING)
        for content in ("secret", "~~~"+bare, bare.replace("0.96","0.96000000000000000001"),
                        bare.replace('"page": 1', '"page": 1, "page": 1'),
                        bare.replace("original-v1","contrast-v1"), bare.replace("0.97","-1"),
                        bare.replace("14, 12","0, 0"), bare.replace("Latin","Bengali"),
                        bare.replace('"confidence": 0.97, ', ''),bare.replace("Blue", "  ")):
            self.receipt.pop("usage",None)
            with self.assertRaisesRegex(GatewayError,"^invalid_reply$"):
                self.read(answer(content))
            self.assertEqual(self.receipt, {"gateway_call_id":ID, "model_version":api.REVISION, "usage":USAGE})

    def test_rotated_bounds_in_both_images(self):
        self.headers()
        for turn in (0,90,180,270):
            page = api.prepare(api.fixture(api.NORTH,turn), api.NORTH)
            example = deepcopy(READING)
            example["copy_version"] = page.version
            for line in example["lines"]:
                for item in [line,*line["words"]]:
                    x,y,r,b = item["bounds"]
                    for _ in range(turn//90):
                        height = 168 if _%2 == 0 else 320
                        x,y,r,b = height-b,x,height-y,r
                    item["bounds"] = [x,y,r,b]
            lines = self.read(answer(json.dumps(example)), page)
            for source, placed in zip(READING["lines"],lines,strict=True):
                for a,b in zip([source,*source["words"]],[placed,*placed["words"]],strict=True):
                    self.assertEqual(a["bounds"], b["original_box"]["bounds"])
                    self.assertEqual(b["box"]["copy_version"], page.version)

    def test_different_page_part_cannot_supply_geometry(self):
        self.headers()
        for turn in (None, 90):
            other = api.prepare(api.fixture(api.SOUTH, turn), api.SOUTH)
            with self.assertRaisesRegex(GatewayError, "^invalid_reply$"):
                api.reading(json.dumps(answer()).encode(), other, self.page.parts[0], self.receipt)
        self.assertNotIn("usage", self.receipt)

    def test_malformed_response_types_and_line_breaks(self):
        for pairs in ([("x-comptech-call-id", 123)], [(b"a", b"b")], [("one",)], None):
            with self.assertRaisesRegex(GatewayError, "^invalid_reply$"):
                api.accept_headers(200, pairs, {}, set())
        self.headers()
        for raw in (None, "text", {}, 7):
            with self.assertRaisesRegex(GatewayError, "^invalid_reply$"):
                api.reading(raw, self.page, self.page.parts[0], self.receipt)
        for break_at in ("Blue", "Blue sky"):
            content = json.dumps(READING).replace('"'+break_at+'"', json.dumps(break_at+"\n"))
            with self.assertRaisesRegex(GatewayError, "^invalid_reply$"):
                self.read(answer(content))
