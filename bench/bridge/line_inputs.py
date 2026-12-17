"""Bind each approved crop to its page, transform and index before any gateway call."""
from hashlib import sha256
import json
from pathlib import Path

from bench.line_pages import check


def approved():
    data = Path(__file__).with_suffix(".json").read_bytes()
    if sha256(data).hexdigest() != "973de8385ba199df977fa62c077d069354b16143843c734d219ae73ee21cda8a":
        raise ValueError("Changed line input manifest")
    return json.loads(data)


def fixture(account, name):
    from . import contract
    record = approved()[name]
    image = next(src for key, ref, src in check.pages() if key == name)
    req = json.loads(contract.fixture(account, record["turn"]))
    req.update(operation="printed-lines", document_version=name, image_base64=image)
    return json.dumps(req).encode()


def grants():
    """The gateway checks the rotation and ordinal. The Reader also checks the source page."""
    grants = {}
    for page in approved().values():
        turn = page["turn"]
        version = "contrast-v1" + (f"-cw{turn}" if turn else "")
        for i, (_, _, digest) in enumerate(page["crops"]):
            grants.setdefault(f"{version}-line-v1-{i}", []).append(digest)
    return grants
