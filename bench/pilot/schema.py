"""Validate two independent inputs, joining only on exact roster and source identity."""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from unicodedata import category, normalize

from .geometry import Shape, require, shape

VERSION = "pilot-v1"
MAX_PAGES = 10_000
MAX_BYTES = 64 << 20
MAX_WORDS = 2_048
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
STATUSES = ("ok", "review", "failed", "timeout", "unsupported", "overflow", "rejected", "cancelled")


def _keys(item, *keys):
    require(type(item) is dict and item.keys() == set(keys))


def _items(rows, limit):
    require(type(rows) is list and len(rows) <= limit)


def _id(value):
    require(type(value) is str and _IDENTIFIER.fullmatch(value))


def _identity(row, *extra):
    _keys(row, "id", "sha256", "lines", *extra)
    _id(row["id"])
    require(type(row["sha256"]) is str and _DIGEST.fullmatch(row["sha256"]))


def _encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def roster_digest(roster):
    """Canonical UTF-8 JSON, with the original array order and exact label spellings."""
    _keys(roster, "version", "pages")
    require(roster["version"] == VERSION)
    _items(roster["pages"], MAX_PAGES)
    require(roster["pages"])
    # Encode one row at a time so hashing doesn't double the entire file in memory.
    digest = sha256(b'{"pages":[')
    size = 0
    for i, row in enumerate(roster["pages"]):
        data = _encoded(row)
        size += len(data)
        require(size <= MAX_BYTES)
        if i:
            digest.update(b",")
        digest.update(data)
    digest.update(b'],"version":' + _encoded(VERSION) + b"}")
    return digest.hexdigest()


def join(roster, run):
    """Check the whole index before yielding even the first page."""
    _keys(run, "version", "roster_sha256", "revision", "pages")
    require(run["version"] == VERSION and run["roster_sha256"] == roster_digest(roster))
    _id(run["revision"])
    _items(run["pages"], MAX_PAGES)
    references, sources = {}, set()
    for row in roster["pages"]:
        _identity(row, "document", "language", "format", "layout", "width", "height", "fields")
        _id(row["document"])
        _id(row["layout"])
        require(row["language"] in ("bn", "en", "mixed"))
        require(row["format"] in ("png", "jpeg", "tiff", "pdf-scan", "pdf-text"))
        require(all(type(row[k]) is int and 0 < row[k] <= 16_384 for k in ("width", "height")))
        require(row["id"] not in references and row["sha256"] not in sources)
        references[row["id"]] = row
        sources.add(row["sha256"])
    observations = {}
    size = 0
    for row in run["pages"]:
        _identity(row, "status", "page_flag", "flags")
        key = row["id"]
        require(key in references and key not in observations and row["sha256"] == references[key]["sha256"])
        status = row["status"]
        require(status in STATUSES and type(row["page_flag"]) is bool)
        require(status != "review" or row["page_flag"])
        require(status in ("ok", "review") or row["lines"] == [])
        _items(row["flags"], MAX_WORDS)
        size += len(_encoded(row))
        require(size <= MAX_BYTES)
        observations[key] = row
    absent = dict(status="missing", lines=[], flags=[], page_flag=False)
    for key, row in references.items():
        yield row, observations.get(key, absent)


@dataclass(frozen=True)
class Word:
    text: str
    box: Shape
    line: int
    index: int


@dataclass(frozen=True)
class Line:
    text: str
    box: Shape
    first: int
    stop: int


@dataclass(frozen=True)
class Reading:
    lines: tuple
    words: tuple


def _text(value, limit):
    require(type(value) is str and 0 < len(value) <= limit and value.strip())
    require(all(category(c) not in ("Cc", "Cs", "Zl", "Zp") for c in value))
    return normalize("NFC", value)


def reading(rows, width, height, *, reference=False):
    _items(rows, 256)
    lines, words = [], []
    for i, line in enumerate(rows):
        _keys(line, "text", "box", "words")
        text = _text(line["text"], 4096)
        box = shape(line["box"], width, height)
        first = len(words)
        _items(line["words"], MAX_WORDS-first)
        require(line["words"])
        for j, word in enumerate(line["words"]):
            _keys(word, "text", "box")
            item = shape(word["box"], width, height)
            require(box.contains(item))
            words.append(Word(_text(word["text"], 512), item, i, j))
        if reference:
            require(text.split() == [word.text for word in words[first:]])
        lines.append(Line(text, box, first, len(words)))
    return Reading(tuple(lines), tuple(words))


def numeric(text):
    return any(c.isdigit() for c in text)


def field_ranges(fields, ref):
    """Return global word ranges. Every numeric reference token needs one owner."""
    _items(fields, MAX_WORDS)
    spans, covered = [], set()
    digits = {i for i, word in enumerate(ref.words) if numeric(word.text)}
    end = 0
    for field in fields:
        require(type(field) is list and len(field) == 3 and all(type(v) is int for v in field))
        row, first, stop = field
        require(0 <= row < len(ref.lines))
        line = ref.lines[row]
        start, end_here = line.first+first, line.first+stop
        require(max(line.first, end) <= start < end_here <= line.stop)
        indices = range(start, end_here)
        require(not digits.isdisjoint(indices))
        covered.update(indices)
        spans.append(indices)
        end = end_here
    require(digits <= covered)
    return spans
