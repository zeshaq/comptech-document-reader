"""Offline TLS and identity tests. See README for the optional test environment."""
import asyncio
from dataclasses import replace
import json
import time
import unittest

from . import contract as api
from .client import Client
from .lab import Issuer, certificate, listener, response, success


def request(account=api.NORTH, **changes):
    return json.dumps(dict(json.loads(api.fixture(account)), **changes)).encode()


class TransportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.north, self.south = [Issuer(account) for account in api.ACCOUNTS]
        self.first, self.second = self.north.binding(), self.south.binding()
        self.caller = self.north.token()
        self.calls = []
        self.reply = response(success())

    def client(self, peer):
        return Client(peer, (self.first, self.second))

    async def record(self, req, reader, writer):
        self.calls.append(req)
        writer.write(self.reply)
        await writer.drain()

    def failed(self, result, code, receipts=0):
        self.assertEqual(result.get("status"), "failure")
        self.assertEqual(result["code"], code)
        self.assertEqual(len(result["gateway_calls"]), receipts)
        self.assertFalse({"lines", "image_base64", "usage", "copy_version"} & result.keys())
        for value in (self.caller, self.first.token, self.second.token, "secret", "Blue", "iVBORw0"):
            self.assertNotIn(value, json.dumps(result))

    async def test_only_verified_service_token_sent(self):
        async with listener(self.record) as peer:
            client = self.client(peer)
            start = time.time_ns()//1_000_000
            results = await asyncio.gather(client.read(request(), self.caller),
                                           client.read(request(api.SOUTH), self.south.token()))
            self.assertNotIn(self.first.token, repr(client))
            self.assertNotIn(self.first.token, repr(self.first))
            self.assertEqual(len(self.calls), 2)
            for req in self.calls:
                self.assertEqual((req.method,req.path), ("POST","/v1/chat/completions"))
                meta = json.loads(req.body)["metadata"]
                binding = self.first if meta["installation"] == "north" else self.second
                self.assertEqual(req.headers["authorization"], "Bearer " + binding.token)
                self.assertEqual([k for k in req.headers if k.startswith("x-")], ["x-comptech-deadline-ms"])
                self.assertLessEqual(abs(int(req.headers["x-comptech-deadline-ms"]) - start - 2000), 150)
                self.assertNotIn(self.caller.encode(), req.body)
                self.assertNotIn(binding.token.encode(), req.body)
                result, = (r for r in results if r["call_id"] == meta["call_id"])
                self.assertEqual(result["status"], "success")
                self.assertEqual(result["model_version"], api.REVISION)
                self.assertEqual(result["lines"][2]["text"], "City ঢাকা")
                self.assertEqual(result["usage"]["total_tokens"], 12)
                self.assertEqual(result["gateway_calls"][0]["gateway_call_id"], "b"*32)

    async def test_bad_caller_never_contacts_gateway(self):
        async with listener(self.record) as peer:
            client = self.client(peer)
            now = int(time.time())
            for token in (None, "", "a.b.c", "z"*8200, self.first.token, Issuer(api.NORTH).token(),
                          self.north.token(claims={"exp":now-1,"iat":now-50,"nbf":now-50}),
                          self.north.token(claims={"iat":True}),
                          self.north.token(claims={"exp":now+600}),
                          self.north.token(claims={"service_account":1}),
                          self.north.token(claims={"client_id":"other"}),
                          self.north.token(claims={"azp":"other"}),
                          self.north.token(claims={"aud":["comptech-reader","comptech-gateway"]}),
                          self.north.token(claims={"feature":"AIX-021"}),
                          self.north.token(claims={"nbf":now+30})):
                self.failed(await client.read(request(), token), "unauthorized")
            self.failed(await client.read(request(api.SOUTH), self.caller), "identity_conflict")
            self.failed(await client.read(request(), self.south.token()), "identity_conflict")
            self.failed(await client.read(request(image_base64="changed"), self.caller), "invalid_request")
            self.assertFalse(self.calls)

    async def test_credential_mixups(self):
        async with listener(self.record) as peer:
            for creds in ((self.first,), (self.first,self.first),
                          (self.first,replace(self.second, caller_key=self.first.caller_key)),
                          (replace(self.first, caller_key=self.first.service_key),self.second)):
                with self.assertRaises(ValueError):
                    Client(peer, creds)
            for token in (self.second.token, self.caller, self.north.token(service=True, claims={"azp":"other"})):
                client = Client(peer, (replace(self.first, token=token), self.second))
                self.failed(await client.read(request(), self.caller), "service_identity")
            self.assertFalse(self.calls)

    async def test_distinct_leaf_same_key_blocked_before_http(self):
        first = certificate()
        second = certificate(first.key)
        self.assertNotEqual(first.digest, second.digest)
        received = []
        async with listener(self.record, leaf=second, observed=received) as peer:
            bad = replace(peer, pin=first.digest)
            self.failed(await self.client(bad).read(request(), self.caller), "gateway_unavailable")
        self.assertFalse(self.calls)
        self.assertEqual(received, [])

    async def test_refusals_no_retry_and_no_error_echo(self):
        async with listener(self.record) as peer:
            client = self.client(peer)
            for i, status in enumerate([401, 403, 429, 502, 503, 307], 1):
                acknowledged = int(status == 502)
                extra = [("Location", "https://example.invalid/secret")] if status == 307 else []
                if acknowledged:
                    extra.append(("X-Comptech-Call-ID","a"*32))
                self.reply = response(b"secret", status, extra)
                result = await client.read(request(), self.caller)
                self.failed(result, "gateway_refused", acknowledged)
                self.assertEqual(len(self.calls), i)

    async def test_invalid_frames_and_evidence(self):
        body = success()
        base = response(body)
        cases = [
            (base.replace(b"application/json", b"text/plain"), 1),
            (base.replace(b"application/json", b"application/json\r\nContent-Encoding: gzip"), 1),
            (base.replace(b"Content-Length:", b"Transfer-Encoding: chunked\r\nContent-Length:"), 0),
            (base.replace(b"Content-Length:", f"Content-Length: {len(body)}\r\nContent-Length:".encode()), 0),
            (base.replace(b"X-Comptech-Call-ID", b"x-request-id"), 0),
            (base.replace(b"X-Comptech-Model-Revision", b"x-request-id"), 1),
            (base[:-10], 1), (base+b"junk", 1), (response(success("secret")), 1),
            (response(b" " + body.ljust(262144)), 1),
            (base.replace(b"Content-Length:", b"X-Other: " + b"x"*18000 + b"\r\nContent-Length:"), 0),
        ]
        async with listener(self.record) as peer:
            client = self.client(peer)
            for self.reply, acknowledged in cases:
                with self.subTest(size=len(self.reply)):
                    result = await client.read(request(), self.caller)
                    self.failed(result, "invalid_reply", acknowledged)
                    if b"secret" in self.reply:
                        self.assertEqual(result["gateway_calls"][0]["usage"]["total_tokens"], 12)
            self.reply = response(body.ljust(262144))
            self.assertEqual((await client.read(request(), self.caller))["status"], "success")

    async def test_timeout_and_cancellation_close_the_connection(self):
        for interrupted in (False,True):
            started, closed = asyncio.Event(), asyncio.Event()

            async def wait(req, reader, writer):
                writer.write(response(success())[:-20])
                await writer.drain()
                started.set()
                await reader.read()
                closed.set()

            async with listener(wait) as peer:
                client = self.client(peer)
                task = asyncio.create_task(client.read(request(timeout_ms=2000 if interrupted else 220), self.caller))
                await asyncio.wait_for(started.wait(), 1)
                if interrupted:
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                else:
                    self.failed(await asyncio.wait_for(task, 1), "timeout", 1)
                await asyncio.wait_for(closed.wait(), 1)


class LineTransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from . import line_inputs
        self.north = Issuer(api.NORTH)
        self.bindings = (self.north.binding(), Issuer(api.SOUTH).binding())
        self.raw = line_inputs.fixture(api.NORTH, "en-walk")
        self.requests = []
        self.mutation = None

    async def gateway(self, req, reader, writer):
        from .lab import scripted_line
        self.requests.append(req)
        wire = json.loads(req.body)
        meta = wire["metadata"]
        i = meta["line_index"]
        data = scripted_line(wire, meta["copy_version"])
        call_id = f"{i:032x}"
        if self.mutation == "repeat":
            call_id = "a"*32
        if i == 1:
            if self.mutation == "swap":
                data["copy_version"] = json.loads(self.requests[0].body)["metadata"]["copy_version"]
            if self.mutation == "two":
                data["lines"] *= 2
            if self.mutation == "break":
                data["lines"][0]["words"][0]["text"] += "\n"
            if self.mutation == "bounds":
                data["lines"][0]["bounds"][3] = 1000
        size = 65536 + int(i == 3 and self.mutation == "oversize")
        body = success(json.dumps(data, ensure_ascii=False)).ljust(size)
        writer.write(response(body, extra=[("X-Comptech-Call-ID",call_id),
                                           ("X-Comptech-Model-Revision",api.REVISION)]))
        await writer.drain()

    async def test_refuse_before_connect_and_exact_total(self):
        observed = []
        async with listener(self.gateway, observed=observed) as peer:
            denied = await Client(peer,self.bindings).read(self.raw, self.north.token())
            self.assertEqual(denied["code"], "page_limit")
            self.assertFalse(observed or self.requests or denied["gateway_calls"])
            client = Client(peer, self.bindings, api.Limits(5))
            result = await client.read(self.raw, self.north.token())
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["usage"], dict(prompt_tokens=32,completion_tokens=16,total_tokens=48))
            self.assertEqual(result["reader_version"], "lab-3")
            self.assertEqual([r["line_index"] for r in result["gateway_calls"]], list(range(4)))
            self.assertEqual(len({r.headers["x-comptech-deadline-ms"] for r in self.requests}), 1)
            self.assertEqual(len(self.requests), 4)

    async def test_no_partial_output_and_no_retry(self):
        async with listener(self.gateway) as peer:
            client = Client(peer, self.bindings, api.Limits(5))
            for self.mutation in ("repeat", "swap", "two", "break", "bounds", "oversize"):
                with self.subTest(case=self.mutation):
                    self.requests.clear()
                    result = await client.read(self.raw, self.north.token())
                    self.assertEqual(result["code"], "invalid_reply")
                    self.assertFalse({"lines","image_base64","copy_version","line_crops","usage"} & result.keys())
                    expected = 4 if self.mutation == "oversize" else 2
                    self.assertEqual(len(self.requests), expected)
                    self.assertEqual(len(result["gateway_calls"]), 1 if self.mutation == "repeat" else expected)
                    if self.mutation == "oversize":
                        self.assertNotIn("usage", result["gateway_calls"][-1])
