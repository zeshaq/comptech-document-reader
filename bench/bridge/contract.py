"""Bound and check Reader's one-page trial, independently of its HTTPS transport."""
from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets

from reader import engine, layout, png
from reader.engine import require
from reader.gateway import GatewayError
from . import line_inputs

FIXTURES = Path(__file__).resolve().parents[2] / "tests/fixtures"
REVISION = "a" * 40  # Synthetic release in Gateway de75435d, never a weight ID.
MODEL = "reader-synthetic-" + REVISION
WIRE_CAP = 3_000_000
ANSWER_CAP = 2048
MAX_MS = 2000
TRACE = re.compile("[0-9a-f]{32}")
PAGES = {
    "original-v1": "456de1b93f162084838953e4524d6fcf924a31630078d75bb763eb9465aee5c7",
    "contrast-v1": "456de1b93f162084838953e4524d6fcf924a31630078d75bb763eb9465aee5c7",
    "contrast-v1-cw90": "8882f261be09487058c788a6508144eb5d1162aceefc7f2dfd223c2df2566f31",
    "contrast-v1-cw180": "bf6d8c4112d92380e6cf80e7c670db57383465f40dd6fbe65eb0e1781f183982",
    "contrast-v1-cw270": "3dc3eb6b9fb02262043993fd48344ed3a2b1e047c7d2b64868c0fa316494c329",
}
INSTRUCTION = "762f7c9224c190820fb1d754435cc8e4a2090046c1af6d0ee1e14e9297a3afc4"
LINE_INSTRUCTION = "43bd26a83df273df0ac0175dfaa4f49c7fad6706763d97c280a41a344bc46ed9"
DATA_ERRORS = (ValueError, TypeError, KeyError, IndexError, RecursionError, OverflowError)


@dataclass(frozen=True)
class Account:
    installation: str
    product: str
    feature: str
    label: str
    application: str

    @property
    def identity(self):
        return {name: getattr(self, name) for name in engine.IDENTITY}


NORTH = Account("north", "digidoc", "AIX-020", "digidoc-north", "reader-aix-020")
SOUTH = Account("south", "DataMesh", "AIX-021", "datamesh-south", "reader-aix-021")
ACCOUNTS = (NORTH, SOUTH)


@dataclass(frozen=True)
class Limits:
    calls: int = 3
    minute: int = 80_000
    day: int = 240_000

    def __post_init__(self):
        require(all(type(n) is int and n >= 0 for n in (self.calls, self.minute, self.day)))

    def check(self, parts):
        total = sum(part.reserved for part in parts)
        if len(parts) > self.calls or total > min(self.minute, self.day):
            raise GatewayError("page_limit")


@dataclass(frozen=True)
class Part:
    version: str
    body: bytes = field(repr=False)
    index: int | None = None
    top: int = 0
    bottom: int | None = None

    @property
    def reserved(self):
        return (len(self.body) + 1) // 2 + ANSWER_CAP


@dataclass(frozen=True)
class Page:
    call_id: str
    correlation_id: str
    timeout_ms: int
    version: str
    width: int
    height: int
    clockwise: int
    parts: tuple[Part, ...]


def fixture(account, turn=None):
    """Simulate a product constructing its own request. This does not authenticate it."""
    data = json.loads((FIXTURES / "request.json").read_bytes())
    data.update(account.identity, call_id=secrets.token_hex(16), correlation_id=secrets.token_hex(16))
    if turn is not None:
        data.update(prepare=True, clockwise=turn)
    return json.dumps(data).encode()


def _pinned(encoded, limit, digest):
    require(type(encoded) is str and len(encoded) <= 4 * ((limit+2)//3))
    raw = b64decode(encoded, validate=True)
    require(len(raw) <= limit and sha256(raw).hexdigest() == digest)
    require(b64encode(raw).decode("ascii") == encoded)


def _part(req, version, digest, index=None, top=0, bottom=None):
    """Pin both PNG and instruction. Even an approved copy cannot replace another version."""
    encoded = req["image_base64"]
    _pinned(encoded, png.MAX_BYTES if version == engine.COPY else png.MAX_COPY_BYTES, digest)
    data = engine.parse(engine.payload(req, version, line_index=index))
    metadata = {key: req[key] for key in (*engine.IDENTITY, *engine.TRACE)}
    metadata.update(model_policy="offline", sensitivity="synthetic", reader_version="lab-2", copy_version=version)
    if index is not None:
        metadata.update(reader_version="lab-3", line_index=index)
        require(type(data["metadata"]["line_index"]) is int)
    instruction = data["messages"][0]["content"][0]["text"]
    marker = f"copy_version={version}"
    require(isinstance(instruction, str) and instruction.count(marker) == 1)
    template = instruction.replace(marker, "copy_version=COPY")
    require(sha256(template.encode()).hexdigest() == (INSTRUCTION if index is None else LINE_INSTRUCTION))
    parts = [dict(type="text", text=instruction),
             dict(type="image_url", image_url={"url": "data:image/png;base64," + encoded})]
    require(data == dict(model=engine.MODEL, metadata=metadata, response_format={"type": "json_object"},
                         messages=[dict(role="user", content=parts)]))
    data["model"] = MODEL
    body = json.dumps(data).encode()
    require(len(body) <= WIRE_CAP)
    return Part(version, body, index, top, bottom)


def _line_parts(req, version, width, height, pixels, source):
    _pinned(req["image_base64"], png.MAX_COPY_BYTES, source["prepared"])
    bands = layout.line_bands(width, height, pixels)
    require(bands and len(bands) == len(source["crops"]) <= layout.MAX_LINES)
    prefix = f"{version}-line-v1-{secrets.token_hex(16)}"
    parts = []
    previous = 0
    for index, (top, bottom) in enumerate(bands):
        expected_top, expected_bottom, digest = source["crops"][index]
        require(type(top) is int and type(bottom) is int and previous <= top < bottom <= height)
        require((top, bottom) == (expected_top, expected_bottom))
        crop = dict(req, image_base64=layout.line_png(width, pixels, top, bottom))
        parts.append(_part(crop, f"{prefix}-{index}", digest, index, top, bottom))
        previous = bottom
    return tuple(parts)


def prepare(raw, account, limits=Limits()):
    """Accept only pinned demo pages and a separately verified caller tuple."""
    try:
        require(type(raw) is bytes and len(raw) <= WIRE_CAP)
        req = engine.parse(raw.decode("utf-8"))
        if account not in ACCOUNTS or any(req.get(k) != v for k, v in account.identity.items()):
            raise GatewayError("identity_conflict")
        engine.validate_request(req)
        require(req["operation"] in ("printed", "printed-lines"))
        require(all(TRACE.fullmatch(req[k]) for k in engine.TRACE))
        require(req["call_id"] != req["correlation_id"])
        version, turn = engine.COPY, req.get("clockwise", 0)
        source = None
        if req["operation"] == "printed-lines":
            source = line_inputs.approved()[req["document_version"]]
            require(turn == source["turn"])
        else:
            require(req["document_version"] == "v1")
        _pinned(req["image_base64"], png.MAX_BYTES, source["source"] if source else PAGES[engine.COPY])
        width, height, pixels = png.decode(req["image_base64"])
        require(max(width, height) <= layout.MAX_SIDE)
        if req.get("prepare"):
            copy, pixels = layout.prepare_with_pixels(width, height, pixels, turn)
            expected = (height, width) if turn in (90, 270) else (width, height)
            require((copy["width"], copy["height"]) == expected)
            require(copy["copy_version"] == "contrast-v1" + (f"-cw{turn}" if turn else ""))
            version, width, height = copy["copy_version"], copy["width"], copy["height"]
            req["image_base64"] = copy["image_base64"]
        if source:
            parts = _line_parts(req, version, width, height, pixels, source)
        else:
            parts = (_part(req, version, PAGES[version]),)
        limits.check(parts)
        return Page(req["call_id"], req["correlation_id"], min(req["timeout_ms"], MAX_MS),
                    version, width, height, turn, parts)
    except DATA_ERRORS:
        raise GatewayError("invalid_request") from None


def accept_headers(status, headers, receipt, seen):
    """Only gateway-owned headers can acknowledge a call. An early refusal may have no ID."""
    if type(status) is not int or receipt.keys() - {"line_index"}:
        raise GatewayError("invalid_reply")
    if not isinstance(headers, (list, tuple)) or not all(
        isinstance(pair, (tuple, list)) and len(pair) == 2 and all(type(i) is str for i in pair)
        for pair in headers
    ):
        raise GatewayError("invalid_reply")
    call, rev = "x-comptech-call-id", "x-comptech-model-revision"
    items = [(k.lower(), v) for k, v in headers if k.lower().startswith("x-comptech-")]
    calls = [v for k, v in items if k == call]
    if calls:
        if len(calls) != 1 or not TRACE.fullmatch(calls[0]) or calls[0] in seen:
            raise GatewayError("invalid_reply")
        receipt["gateway_call_id"] = calls[0]
        seen.add(calls[0])
    if status != 200:
        if len(items) != len(calls):
            raise GatewayError("invalid_reply")
        raise GatewayError("gateway_refused")
    if len(items) != 2 or not calls or (rev, REVISION) not in items:
        raise GatewayError("invalid_reply")
    receipt["model_version"] = REVISION


def _content(data, receipt):
    """Validate the gateway envelope separately from the untrusted transcription."""
    require(receipt["model_version"] == REVISION and TRACE.fullmatch(receipt["gateway_call_id"]))
    require(data.keys() == {"id", "object", "created", "model", "choices", "usage"})
    require(re.fullmatch("chatcmpl-[0-9a-f]{32}", data["id"]))
    require(data["object"] == "chat.completion" and data["model"] == MODEL)
    require(type(data["created"]) is int and data["created"] >= 0)
    choices = data["choices"]
    require(type(choices) is list and len(choices) == 1)
    choice = choices[0]
    require(type(choice) is dict and choice.keys() == {"index", "finish_reason", "message"})
    require(type(choice["index"]) is int and choice["index"] == 0 and choice["finish_reason"] == "stop")
    message = choice["message"]
    require(type(message) is dict and message.keys() == {"role", "content"})
    require(message["role"] == "assistant" and type(message["content"]) is str)
    usage = data["usage"]
    require(type(usage) is dict and usage.keys() == {"prompt_tokens", "completion_tokens", "total_tokens"})
    require(all(type(v) is int and 0 <= v < 2**31 for v in usage.values()))
    require(usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"])
    receipt["usage"] = usage
    return message["content"]


def reading(raw, page, part, receipt):
    try:
        height = page.height
        if part.index is None:
            require(len(page.parts) == 1 and page.parts[0] is part and part.version == page.version)
        else:
            require(page.parts[part.index] is part and receipt["line_index"] == part.index)
            height = part.bottom - part.top
        require(type(raw) is bytes and len(raw) <= engine.MAX_REPLY)
        content = _content(engine.parse(raw.decode("utf-8")), receipt)
        result = engine.parse(content)
        require(result.keys() == {"page", "copy_version", "lines"})
        require(type(result["page"]) is int and result["page"] == 1 and result["copy_version"] == part.version)
        lines = result["lines"]
        require(type(lines) is list and lines and (part.index is None or len(lines) == 1))
        copy = dict(width=page.width, height=page.height, clockwise=page.clockwise, copy_version=page.version)
        for line in lines:
            engine.evidence(line, page.width, height, part.version, line=True)
            engine.place_line(line, part.top, copy)
        return lines
    except DATA_ERRORS:
        raise GatewayError("invalid_reply") from None
