"""One-shot, synthetic-only Reader client. No listener, resolver or environment credentials."""
import asyncio
from dataclasses import dataclass, field
from hashlib import sha256
import re
import socket
import ssl
import time

from cryptography.hazmat.primitives.asymmetric import ec
import h11
import jwt

from reader import engine
from reader.engine import require
from reader.gateway import GatewayError
from . import contract as api

IP = "127.0.0.1"
PATH = "/v1/chat/completions"
HEAD_LIMIT = 16 * 1024
READER = "comptech-reader"
GATEWAY = "comptech-gateway"


@dataclass(frozen=True)
class Binding:
    account: api.Account
    caller_key: ec.EllipticCurvePublicKey = field(repr=False)
    service_key: ec.EllipticCurvePublicKey = field(repr=False)
    token: str = field(repr=False)


@dataclass(frozen=True)
class Peer:
    port: int
    trust: str = field(repr=False)
    pin: str = field(repr=False)

    def context(self):
        require(type(self.port) is int and 0 < self.port < 65536 and re.fullmatch("[0-9a-f]{64}", self.pin))
        # No system trust, proxy configuration, key logging or TLS downgrade.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cadata=self.trust)
        return context


def identity(account, audience):
    application = account.application if audience == GATEWAY else account.product
    return dict(iss=f"https://{account.label}.example.invalid/{audience}", aud=audience,
                azp=application, sub="service-" + application, service_account=True, typ="Bearer",
                **account.identity)


def _valid(token, key, account, audience):
    """Verify against a configured key. Never use claims to fetch keys or choose a credential."""
    try:
        require(type(token) is str and 0 < len(token) <= 8192 and token.isascii())
        header, payload, signature = token.encode().split(b".")
        # PyJWT uses the last value of a repeated member. Require unique JSON first.
        decoded = []
        for segment in (header, payload, signature):
            raw = jwt.utils.base64url_decode(segment)
            require(jwt.utils.base64url_encode(raw) == segment)
            decoded.append(raw)
        require(engine.parse(decoded[0].decode()) == {"alg": "ES256", "typ": "JWT", "kid": account.label})
        claims = engine.parse(decoded[1].decode())
        expected = identity(account, audience)
        require(claims.keys() == expected.keys() | {"iat", "nbf", "exp"})
        require(all(type(claims[k]) is int for k in ("iat", "nbf", "exp")))
        start, active, end = claims["iat"], claims["nbf"], claims["exp"]
        require(0 <= start <= active < end and end-start <= 300)
        verified = jwt.decode(token, key, algorithms=["ES256"], audience=audience, issuer=expected["iss"],
                              options={"require": list(claims), "strict_aud": True})
        return all(type(verified[k]) is type(v) and verified[k] == v for k, v in expected.items())
    except (jwt.InvalidTokenError, *api.DATA_ERRORS):
        return False


def _check(deadline, expires):
    if asyncio.get_running_loop().time() >= deadline or time.time_ns()//1_000_000 >= expires:
        raise GatewayError("timeout")


async def _reply(reader, http, receipt, ids, remaining):
    """This private endpoint produces one uncompressed, known-length JSON reply."""
    try:
        head = await reader.readuntil(b"\r\n\r\n")
        require(len(head) <= HEAD_LIMIT)
        lines = head[:-4].split(b"\r\n")
        require(all(b"\r" not in line and b"\n" not in line for line in lines))
        require(not any(line.startswith((b" ", b"\t")) for line in lines[1:]))
        http.receive_data(head)
        response = http.next_event()
        require(isinstance(response, h11.Response) and response.http_version == b"1.1")
        headers = [(k.decode("ascii"), v.decode("ascii")) for k, v in response.headers]
        # h11 may combine repeated equal Content-Length values. Fail closed on the wire.
        require(len(lines) - 1 == len(headers) and not any(k == "transfer-encoding" for k, v in headers))
        require(all(b"," not in line for line in lines[1:] if line.lower().startswith(b"content-length:")))
        api.accept_headers(response.status_code, headers, receipt, ids)
        values = dict(headers)
        require(len(headers) == len(values))
        require(values.get("content-encoding", "identity").lower() == "identity")
        require(re.fullmatch(r'application/json(?:\s*;\s*charset\s*=\s*(?:utf-8|"utf-8"))?',
                             values["content-type"].lower(), re.ASCII))
        length = values["content-length"]
        require(re.fullmatch(r"[1-9][0-9]{0,5}", length) and int(length) <= remaining)
        body = await reader.readexactly(int(length))
        # Single use, with Connection: close. Do not accept trailing bytes.
        require(not await reader.read(1))
        return body
    except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, h11.ProtocolError, *api.DATA_ERRORS):
        raise GatewayError("invalid_reply") from None


class Client:
    def __init__(self, peer, bindings, limits=api.Limits()):
        self.peer = peer
        self.tls = peer.context()
        self.bindings = tuple(bindings)
        self.limits = limits
        require(len(self.bindings) == 2 and {b.account for b in self.bindings} == set(api.ACCOUNTS))
        keys = [k for b in self.bindings for k in (b.caller_key, b.service_key)]
        require(all(isinstance(k, ec.EllipticCurvePublicKey) and isinstance(k.curve, ec.SECP256R1)
                    for k in keys))
        require(len({k.public_numbers() for k in keys}) == len(keys))

    async def _post(self, binding, part, receipt, seen, left, deadline, expires):
        _check(deadline, expires)
        if left <= 0:
            raise GatewayError("invalid_reply")
        if not _valid(binding.token, binding.service_key, binding.account, GATEWAY):
            raise GatewayError("service_identity")
        reader, writer = await asyncio.open_connection(
            IP, self.peer.port, family=socket.AF_INET, ssl=self.tls, server_hostname=IP, limit=HEAD_LIMIT)
        try:
            leaf = writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
            if not leaf or sha256(leaf).hexdigest() != self.peer.pin:
                raise GatewayError("gateway_unavailable")
            if not _valid(binding.token, binding.service_key, binding.account, GATEWAY):
                raise GatewayError("service_identity")
            _check(deadline, expires)
            http = h11.Connection(h11.CLIENT, max_incomplete_event_size=HEAD_LIMIT)
            headers = [("Host", f"{IP}:{self.peer.port}"), ("Content-Type", "application/json"),
                       ("Content-Length", str(len(part.body))), ("Connection", "close"),
                       ("Authorization", "Bearer " + binding.token), ("X-Comptech-Deadline-Ms", str(expires))]
            for event in (h11.Request(method="POST", target=PATH, headers=headers),
                          h11.Data(data=part.body), h11.EndOfMessage()):
                writer.write(http.send(event))
            await writer.drain()
            return await _reply(reader, http, receipt, seen, left)
        finally:
            writer.transport.abort()

    async def read(self, raw, caller):
        loop = asyncio.get_running_loop()
        started, wall = loop.time(), time.time_ns()//1_000_000
        trace = {"gateway_calls": []}
        try:
            binding = next((b for b in self.bindings if _valid(caller, b.caller_key, b.account, READER)), None)
            if binding is None:
                raise GatewayError("unauthorized")
            page = api.prepare(raw, binding.account, self.limits)
            by_line = page.parts[0].index is not None
            trace.update(call_id=page.call_id, correlation_id=page.correlation_id,
                         reader_version=engine.LINE_VERSION if by_line else engine.VERSION)
            deadline, expires = started + page.timeout_ms/1000, wall + page.timeout_ms
            async with asyncio.timeout_at(deadline):
                lines, seen, remaining = [], set(), engine.MAX_REPLY
                usage = dict(prompt_tokens=0, completion_tokens=0, total_tokens=0)
                for part in page.parts:
                    receipt = dict(line_index=part.index) if by_line else {}
                    try:
                        body = await self._post(binding, part, receipt, seen, remaining, deadline, expires)
                    finally:
                        if "gateway_call_id" in receipt:
                            trace["gateway_calls"].append(receipt)
                    remaining -= len(body)
                    _check(deadline, expires)
                    lines.extend(api.reading(body, page, part, receipt))
                    for key, amount in receipt["usage"].items():
                        usage[key] += amount
                    _check(deadline, expires)
                result = dict(trace, status="success", page=1, copy_version=page.version, lines=lines,
                              model=api.MODEL, model_version=receipt["model_version"], usage=usage)
                if by_line:
                    result["line_crops"] = [dict(crop_version=p.version, bounds=[0, p.top, page.width, p.bottom])
                                            for p in page.parts]
                return result
        except GatewayError as exc:
            code = exc.code
        except TimeoutError:
            code = "timeout"
        except (OSError, h11.ProtocolError):
            code = "gateway_unavailable"
        return dict(trace, status="failure", code=code)
