"""Ephemeral issuers and loopback-only TLS fixtures. Used by the offline tests."""
import asyncio
from base64 import b64decode
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from ipaddress import ip_address
import json
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
import h11
import jwt

from . import contract as api
from . import line_inputs
from .client import Binding, GATEWAY, IP, Peer, READER, identity


class Issuer:
    def __init__(self, account):
        self.account = account
        self.caller = ec.generate_private_key(ec.SECP256R1())
        self.service = ec.generate_private_key(ec.SECP256R1())

    def token(self, *, service=False, claims=None):
        now = int(time.time())
        payload = identity(self.account, GATEWAY if service else READER)
        payload.update(iat=now, nbf=now, exp=now+120)
        payload.update(claims or {})
        return jwt.encode(payload, self.service if service else self.caller, algorithm="ES256",
                          headers={"kid": self.account.label})

    def binding(self):
        return Binding(self.account, self.caller.public_key(), self.service.public_key(), self.token(service=True))


@dataclass(frozen=True, repr=False)
class Leaf:
    pem: str
    digest: str
    context: ssl.SSLContext
    key: ec.EllipticCurvePrivateKey


def certificate(key=None):
    key = key or ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "loopback-fixture")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1))
            .not_valid_after(now+timedelta(minutes=15))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address(IP))]), critical=False)
            .sign(key, hashes.SHA256()))
    pem = cert.public_bytes(serialization.Encoding.PEM)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "pair.pem"
        path.touch(mode=0o600)
        path.write_bytes(pem + key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                serialization.NoEncryption()))
        context.load_cert_chain(path)
    return Leaf(pem.decode(), cert.fingerprint(hashes.SHA256()).hex(), context, key)


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    headers: dict = field(repr=False)
    body: bytes = field(repr=False)


async def _request(reader, observed):
    http = h11.Connection(h11.SERVER)
    data = bytearray()
    while True:
        event = http.next_event()
        if event is h11.NEED_DATA:
            stream = await reader.read(16384)
            if not stream:
                return None
            if observed is not None:
                observed.append(len(stream))
            http.receive_data(stream)
        elif isinstance(event, h11.Request):
            request = event
        elif isinstance(event, h11.Data):
            data.extend(event.data)
            if len(data) > api.WIRE_CAP:
                raise ValueError("oversize lab request")
        elif isinstance(event, h11.EndOfMessage):
            headers = {k.decode("ascii"): v.decode("ascii") for k,v in request.headers}
            if len(headers) != len(request.headers):
                raise ValueError("duplicate lab request header")
            return Request(request.method.decode(), request.target.decode(), headers, bytes(data))
        else:
            raise ValueError("unexpected lab request")


@asynccontextmanager
async def listener(handler, *, leaf=None, observed=None):
    """Wait for all handlers on exit and surface their errors to the test."""
    leaf = leaf or certificate()
    active, errors = set(), []

    async def serve(reader, writer):
        task = asyncio.current_task()
        active.add(task)
        try:
            async with asyncio.timeout(6):
                req = await _request(reader, observed)
                if req is not None:
                    await handler(req, reader, writer)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as exc:
            errors.append(exc)
        finally:
            writer.close()
            with suppress(OSError, TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), .5)
            active.discard(task)

    server = await asyncio.start_server(serve, IP, 0, ssl=leaf.context)
    try:
        async with server:
            yield Peer(server.sockets[0].getsockname()[1], leaf.pem, leaf.digest)
    finally:
        if active:
            await asyncio.gather(*active)
        if errors:
            raise errors[0]


def response(body, status=200, extra=None):
    if extra is None:
        extra = [("X-Comptech-Call-ID", "b"*32), ("X-Comptech-Model-Revision", api.REVISION)]
    fields = [("Content-Length", str(len(body))), ("Content-Type", "application/json"),
              ("Connection","close"), *extra]
    head = f"HTTP/1.1 {status} Test\r\n" + "".join(f"{k}: {v}\r\n" for k,v in fields)
    return head.encode("ascii") + b"\r\n" + body


def success(content=None):
    if content is None:
        content = (api.FIXTURES / "gateway.json").read_text(encoding="utf-8")
    return json.dumps(dict(model=api.MODEL, object="chat.completion", id="chatcmpl-" + "d"*32, created=1,
                           choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=content))],
                           usage=dict(prompt_tokens=8, completion_tokens=4, total_tokens=12))).encode()


def scripted_line(message, version):
    """Construct a stand-in reply only from independent synthetic labels, never from saved OCR."""
    from bench.line_pages import check
    raw = Path(__file__).with_name("stand_in_words.json").read_bytes()
    if sha256(raw).hexdigest() != "49191fc77d5657e05b8ed6469e47c819648799207d5a154c7b2612f242960e14":
        raise ValueError("Changed stand-in labels")
    url = message["messages"][0]["content"][1]["image_url"]["url"]
    digest = sha256(b64decode(url.split(",", 1)[1], validate=True)).hexdigest()
    name, index, boxes = json.loads(raw)[digest]
    page = line_inputs.approved()[name]
    top, bottom, expected = page["crops"][index]
    if digest != expected or not version.endswith(f"-{index}"):
        raise ValueError("Stand-in crop mismatch")
    source = next(ref for key, ref, _ in check.pages() if key == name)["lines"][index]

    def item(text, script, bounds):
        left, y, right, end = bounds
        if not top <= y < end <= bottom:
            raise ValueError("Ink outside the approved crop")
        return dict(text=text, script=script, bounds=[left, y-top, right, end-top], confidence=0.5)

    line = item(source["text"], source["script"], source["bounds"])
    line["words"] = []
    for word, box in zip(line["text"].split(), boxes, strict=True):
        script = "Bengali" if any("\u0980" <= c <= "\u09ff" for c in word) else "Latin"
        line["words"].append(item(word, script, box))
    return dict(page=1, copy_version=version, lines=[line])
