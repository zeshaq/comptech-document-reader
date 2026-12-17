"""Synthetic ASGI harness. Loaded only by the pinned local drill."""
import asyncio
from contextlib import asynccontextmanager, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

import jwt
from bench.line_pages import check
from gateway.comptech import limits, records, signin
from gateway.comptech.model_rules import ModelRules
from gateway.comptech.reader_backend import build_backend
from gateway.comptech.request_filter import RequestFilter

from . import contract as api
from .client import Client, GATEWAY, IP, identity
from .lab import Issuer, listener, response, scripted_line, success


class Keeper:
    """Observe write-ahead without persisting records. Simulate delays and outages."""
    def __init__(self):
        self.down = self.pause = False
        self.entries = []
        self.writing = asyncio.Event()

    async def write(self, rows):
        if self.down:
            raise records.KeeperError("simulated outage")
        self.entries.extend(rows)
        if self.pause and rows[0].get("phase") == "write_ahead":
            self.writing.set()
            await asyncio.Event().wait()


def _settings(issuer, directory, rpm, tpm, option, fixtures):
    account = issuer.account
    public = (Issuer(account) if option == "key" else issuer).service.public_key()
    jwk = jwt.algorithms.ECAlgorithm.to_jwk(public, as_dict=True)
    keys = directory / f"{account.label}.json"
    keys.write_text(json.dumps({"keys": [dict(jwk, kid=account.label, alg="ES256", use="sig")]}))
    if option == "fixture":
        fixtures = {"contrast-v1": [api.PAGES["contrast-v1"]]}
    if option == "bytes":
        fixtures = {"original-v1": [api.PAGES["contrast-v1-cw180"]]}
    application = dict(keep_text=False, model_kinds=[])
    if option != "revoked":
        application.update(model_kinds=["own"], models=[api.MODEL], reader=dict(account.identity, fixtures=fixtures))
    return dict(label=account.label, issuer=identity(account, GATEWAY)["iss"], audience=GATEWAY,
                jwks_file=str(keys), application_claim="azp", required_claims=dict(typ="Bearer", service_account=True),
                max_token_lifetime_seconds=300, applications=[account.application],
                default_limits=dict(requests_per_minute=rpm, tokens_per_minute=tpm, tokens_per_day=240_000),
                default_max_tokens=2048, models=[api.MODEL], default_model_kinds=[],
                application_settings={account.application: application},
                record=dict(file=f"/records/{account.label}.jsonl", key_id="k1", on_keeper_failure="refuse",
                            key_env="COMPTECH_GW_RECORD_KEY_" + account.label.upper().replace("-", "_")))


async def no_engine(scope, receive, send):
    raise AssertionError("Synthetic Reader entered the text engine")


def _evidence(body):
    """Rotate known bounding boxes directly from the source labels. No model interpretation."""
    prompt = body["messages"][0]["content"][0]["text"]
    version = prompt.split("copy_version=")[1].split(" ")[0]
    if "-line-v1-" in version:
        return json.dumps(scripted_line(body, version), ensure_ascii=False)
    data = json.loads((api.FIXTURES / "gateway.json").read_bytes())
    data["copy_version"] = version
    turn = int(version.partition("-cw")[2] or 0)
    for line in data["lines"]:
        for item in [line, *line["words"]]:
            x, y, r, b = item["bounds"]
            for step in range(turn//90):
                h = 168 if step%2 == 0 else 320
                x, y, r, b = h-b, x, h-y, r
            item["bounds"] = [x, y, r, b]
    return json.dumps(data, ensure_ascii=False)


class Lab:
    def __init__(self):
        self.issuers = {a: Issuer(a) for a in api.ACCOUNTS}
        self.bindings = tuple(i.binding() for i in self.issuers.values())
        self.platforms = {a.label: records.PlatformRecords(a.label, Keeper(), secrets.token_bytes(32),
                          "k1", frozenset(), True, "test") for a in api.ACCOUNTS}
        self.model_key = secrets.token_hex(32)
        self.statuses, self.model_calls, self.requests = [], [], []
        self.answer, self.malformed, self.pause_model = None, False, False
        self.pause_after, self.paused = 0, asyncio.Event()
        self.dispatched, self.resume, self.aborted, self.finished = (asyncio.Event() for _ in range(4))

    async def configure(self, peer, rpm, tpm, disable_north, fixtures):
        host = f"{IP}:{peer.port}"
        profile = dict(revision=api.REVISION, certificate_pem=peer.trust, certificate_sha256=peer.pin)
        models = {api.MODEL: dict(kind="own", host=host, reader=profile)}
        with TemporaryDirectory() as folder:
            issuers = [_settings(issuer, Path(folder), rpm, tpm, disable_north if a == api.NORTH else None, fixtures)
                       for a, issuer in self.issuers.items()]
            rules = dict(models=models, issuers=issuers)
            problems = signin.settings_problems(rules, lambda _: None)
            if problems:
                raise ValueError(problems)
            auth = signin.SignIn(signin.build_issuers(rules), master_key=secrets.token_hex(32))
        backend = build_backend(host=host, model=api.MODEL, api_key=self.model_key,
                                certificate=peer.trust.encode("ascii"), certificate_sha256=peer.pin)
        assert backend and await backend.ready()
        self.app = RequestFilter(no_engine, rules=ModelRules(rules), signin=auth, limiter=limits.Limiter(auth.limits_for),
                                 ledger=records.Ledger(self.platforms), reader_backend=backend, max_body_bytes=api.WIRE_CAP)
        self.app.ready = True  # Isolated trial only. No normal startup or persistent file keeper.

    def keeper(self, account):
        return self.platforms[account.label].keeper

    def rows(self, account):
        return [r for r in self.keeper(account).entries if "call" in r]

    def receipts(self):
        return {r["gateway_call_id"] for a in api.ACCOUNTS for r in self.rows(a) if r["phase"] == "final"}

    async def drain(self):
        for platform in self.platforms.values():
            if not platform.keeper.down:
                while platform.waiting():
                    assert await platform.drain_once() is not False

    async def read(self, account, raw=None):
        caller = self.issuers[account].token()
        result = await self.client.read(raw if raw is not None else api.fixture(account), caller)
        await self.drain()
        return result

    async def model(self, req, reader, writer):
        assert req.headers.get("authorization") == "Bearer " + self.model_key
        assert not any(k.startswith("x-") for k in req.headers)
        if (req.method, req.path) == ("GET", "/v1/models"):
            data = json.dumps(dict(object="list", data=[dict(object="model", id=api.MODEL)])).encode()
        else:
            assert (req.method, req.path) == ("POST", "/v1/chat/completions")
            message = json.loads(req.body)
            assert message.keys() == {"model","messages","response_format","max_tokens"}
            assert message["model"] == api.MODEL and message["max_tokens"] == 2048
            self.model_calls.append(message)
            self.dispatched.set()
            if self.pause_model and len(self.model_calls) > self.pause_after:
                self.paused.set()
                async def watch():
                    await reader.read(1)
                    self.aborted.set()
                observer = asyncio.create_task(watch())
                resume = asyncio.create_task(self.resume.wait())
                try:
                    await asyncio.wait((observer, resume), return_when=asyncio.FIRST_COMPLETED)
                    if observer.done():
                        return
                finally:
                    observer.cancel()
                    resume.cancel()
                    await asyncio.gather(observer, resume, return_exceptions=True)
            data = success(self.answer if self.answer is not None else _evidence(message))
            if self.malformed:
                data = b'{"error":"private-reading-marker"}'
        writer.write(response(data, extra=[]))
        await writer.drain()

    async def gateway(self, req, reader, writer):
        """Pass the actual TLS request into RequestFilter, propagating peer disconnect."""
        headers = [(k.encode("ascii"), v.encode("ascii")) for k, v in req.headers.items()]
        scope = dict(type="http", scheme="https", path=req.path, method=req.method, headers=headers)
        self.requests.append(req)
        pending = True

        async def receive():
            nonlocal pending
            if pending:
                pending = False
                return {"type":"http.request", "body":req.body, "more_body":False}
            await reader.read(1)
            return {"type":"http.disconnect"}

        async def send(event):
            if event["type"] == "http.response.start":
                self.statuses.append(event["status"])
                writer.write(f"HTTP/1.1 {event['status']} Test\r\n".encode())
                for k,v in event["headers"]:
                    writer.write(k + b": " + v + b"\r\n")
                writer.write(b"Connection: close\r\n\r\n")
            else:
                assert event["type"] == "http.response.body" and not event.get("more_body")
                writer.write(event["body"])
            await writer.drain()

        try:
            await self.app(scope, receive, send)
        finally:
            self.finished.set()

    def match(self, account, raw, result):
        expected = api.prepare(raw, account, self.client.limits)
        count = len(expected.parts)
        requests = self.requests[-count:]
        assert len({req.headers["x-comptech-deadline-ms"] for req in requests}) == 1
        for part, receipt, req, delivered in zip(expected.parts, result["gateway_calls"], requests,
                                                  self.model_calls[-count:], strict=True):
            body = part.body
            if part.index is not None:
                crop = result["line_crops"][part.index]
                assert crop["bounds"] == [0, part.top, expected.width, part.bottom]
                # Rebuilding the request makes a fresh nonce. Only that version may differ.
                body = body.replace(part.version.encode(), crop["crop_version"].encode())
            assert req.body == body
            self._match_call(account, receipt, part.reserved, json.loads(body), delivered)

    def _match_call(self, account, receipt, reserved, wire, delivered):
        gateway_id = receipt["gateway_call_id"]
        start, final = [r for r in self.rows(account) if r["gateway_call_id"] == gateway_id]
        assert (start["phase"], final["phase"]) == ("write_ahead", "final")
        assert start["call"] == final["call"] and start["id"] != final["id"]
        assert start["reserved_tokens"] == reserved
        assert start["expected_model_revision"] == final["model_revision"] == receipt["model_version"]
        assert final["total_tokens"] == final["charged_day_tokens"] == final["charged_minute_tokens"] == 12
        metadata = wire.pop("metadata")
        for row in (start, final):
            assert row["caller"] == f"{account.label}/{account.application}"
            assert row["model_kind"] == "own" and row["model"] == api.MODEL
            assert all(row[k] == v for k, v in metadata.items())
        assert delivered == dict(wire, max_tokens=2048)

    def check_privacy(self, logs):
        def strings(obj):
            if isinstance(obj, str):
                yield obj
            elif isinstance(obj, dict):
                for k, v in obj.items():
                    yield from strings(k)
                    yield from strings(v)
            elif isinstance(obj, (list, tuple)):
                for item in obj:
                    yield from strings(item)

        # Serialising a second time would obscure already escaped Unicode in keeper fields.
        stored = "\n".join(strings([logs, *(self.keeper(a).entries for a in api.ACCOUNTS)]))
        for marker in ("Transcribe printed", "Blue sky", "private-reading-marker", "iVBORw0", "base64",
                       "Bearer ", self.model_key, *(b.token for b in self.bindings)):
            assert marker not in stored
        for _, ref, _ in check.pages():
            for line in ref["lines"]:
                assert line["text"] not in stored and json.dumps(line["text"])[1:-1] not in stored
        assert self.app.limiter.open_count() == 0


@asynccontextmanager
async def trial(*, rpm=3, tpm=80_000, disable_north=None, fixtures=None, allowance=api.Limits()):
    lab, logs = Lab(), StringIO()
    fixtures = fixtures or {k:[v] for k,v in api.PAGES.items()}
    with redirect_stderr(logs):
        async with listener(lab.model) as model:
            await lab.configure(model, rpm, tpm, disable_north, fixtures)
            async with listener(lab.gateway) as gateway:
                lab.client = Client(gateway, lab.bindings, allowance)
                try:
                    yield lab
                finally:
                    lab.resume.set()
            await lab.drain()
            lab.check_privacy(logs.getvalue())
