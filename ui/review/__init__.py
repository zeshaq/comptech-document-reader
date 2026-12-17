"""Build the self-contained viewer for a fixed, synthetic review pack."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

from .schema import validate

_HERE = Path(__file__).parent


def _read(name):
    return (_HERE / name).read_text(encoding="utf-8")


def _digest(text):
    return b64encode(sha256(text.encode()).digest()).decode("ascii")


def _embed(value):
    # HTML recognises closing script tags even within an inert JSON block.
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def _translations():
    def unique(pairs):
        catalog = dict(pairs)
        if len(catalog) != len(pairs):
            raise ValueError("Duplicate review label")
        return catalog

    labels = json.loads(_read("bn.json"), object_pairs_hook=unique)
    for key, value in labels.items():
        if (type(value) is not str or not value.strip()
                or sorted(re.findall(r"\{\d+\}", key)) != sorted(re.findall(r"\{\d+\}", value))):
            raise ValueError("Invalid review label")
    return labels


def render(pack):
    """Render a validated review-v1 pack. No browser or file output needed."""
    validate(pack)
    css = _read("review.css")
    script = _read("review.js").replace("/*BENGALI*/{}", _embed(_translations()))
    return (_read("index.html")
            .replace("{{STYLE_HASH}}", _digest(css)).replace("{{SCRIPT_HASH}}", _digest(script))
            .replace("{{STYLE}}", css).replace("{{SCRIPT}}", script)
            .replace("{{PACK}}", _embed(pack)))
