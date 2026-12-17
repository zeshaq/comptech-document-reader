"""A short-lived view of a caller-bound, already validated Reader page."""
from dataclasses import dataclass
import re

from .. import engine, geometry, png
from ._normalize import normalize

MAX_WORDS = 2048
MAX_LINES = 256
MAX_TEXT = 256 * 1024
_INK = bytes([1] * 128 + [0] * 128)


def require(condition):
    if not condition:
        raise ValueError("Invalid extraction input")


def identifier(value):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value)


def contains(area, bounds):
    return (area[0] <= bounds[0] and area[1] <= bounds[1]
            and bounds[2] <= area[2] and bounds[3] <= area[3])


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def envelope(words):
    if words:
        xs, ys, rights, bottoms = zip(*(word.bounds for word in words))
        return min(xs), min(ys), max(rights), max(bottoms)
    return None


@dataclass(frozen=True, slots=True)
class Word:
    line: int
    index: int
    bounds: tuple
    text: str
    script: str
    confidence: int | float
    separator: str


class Page:
    def __init__(self, page, width, height, pixels, check):
        geometry.check_size(width, height)
        require(type(pixels) is bytes and len(pixels) == width * height)
        require(type(page) is dict and page.get("status", "success") == "success")
        number, version = page.get("page"), page.get("copy_version")
        require(type(number) is int and 1 <= number < 2**31 and identifier(version))
        self.grid = dict(page=number, copy_version=version, coordinates="pixels-top-left")
        self.width, self.height = width, height
        self.check = check
        if "reading_copy" in page or "raster" in page:
            frame = page.get("reading_copy", page.get("raster"))
            self._grid(frame)
            require(type(frame.get("width")) is int and type(frame.get("height")) is int
                    and (frame["width"], frame["height"]) == (width, height))
            # Every lab copy uses the same bounded encoder, including prepared
            # copies which can exceed the original upload limit.
            require(frame.get("image_base64") == png.encode(width, height, pixels,
                                                          limit=png.MAX_COPY_BYTES))
        self.ink = pixels.translate(_INK)
        self.unassigned = bytearray(self.ink)
        self.lines, self.words, self.scores = [], [], []
        self.problems = {}
        self._text_left = MAX_TEXT
        self._read(page.get("lines"))
        self._overlaps()

    def _grid(self, frame):
        require(type(frame) is dict and type(frame.get("page")) is int
                and all(frame.get(k) == v for k, v in self.grid.items()))

    def bounds(self, rect):
        require(type(rect) is list and len(rect) == 4 and all(type(n) is int for n in rect))
        x, y, r, b = rect
        require(0 <= x < r <= self.width and 0 <= y < b <= self.height)
        return tuple(rect)

    def box(self, rect):
        return dict(self.grid, bounds=list(rect)) if rect is not None else None

    def _evidence(self, item):
        require(type(item) is dict)
        text = item.get("text")
        require(type(text) is str and 0 < len(text) <= self._text_left and text.strip()
                and text.splitlines() == [text])
        self._text_left -= len(text.encode("utf-8"))
        require(self._text_left >= 0)
        engine.check_script(text, item.get("script"))
        engine.score(item.get("confidence"))
        box = item.get("box")
        self._grid(box)
        return self.bounds(box.get("bounds"))

    def _read(self, lines):
        require(type(lines) is list and len(lines) <= MAX_LINES)
        area_left = 4 * self.width * self.height
        for i, line in enumerate(lines):
            self.check()
            area = self._evidence(line)
            items = line.get("words")
            require(type(items) is list and 0 < len(items) <= MAX_WORDS - len(self.words))
            self.scores.append(line["confidence"])
            tokens = list(re.finditer(r"\S+", line["text"]))
            words = []
            pieces = []
            for j, item in enumerate(items):
                if j % 16 == 0:
                    self.check()
                bounds = self._evidence(item)
                require(contains(area, bounds))
                x, y, r, b = bounds
                area_left -= (r - x) * (b - y)
                require(area_left >= 0)
                separator = " "
                if 0 < len(pieces) < len(tokens):
                    separator = line["text"][tokens[len(pieces)-1].end():tokens[len(pieces)].start()]
                word = Word(i, j, bounds, item["text"], item["script"], item["confidence"], separator)
                words.append(word)
                pieces.extend(word.text.split())
                self.problems[i, j] = []
                if not self.has_ink(self.ink, bounds):
                    self.problems[i, j].append("word_without_ink")
                clear = bytes(r - x)
                for row in range(y, b):
                    self.unassigned[row*self.width+x:row*self.width+r] = clear
            if pieces != [token[0] for token in tokens]:
                for word in words:
                    self.problems[i, word.index].append("line_conflict")
            self.lines.append(words)
            self.words.extend(words)

    def _overlaps(self):
        # Check overlaps even when one of the words is outside a selection.
        active = []
        for i, word in enumerate(sorted(self.words, key=lambda w: w.bounds[0])):
            if i % 32 == 0:
                self.check()
            active = [w for w in active if w.bounds[2] > word.bounds[0]]
            for other in active:
                if intersects(word.bounds, other.bounds):
                    for w in (other, word):
                        issues = self.problems[w.line, w.index]
                        if "overlapping_words" not in issues:
                            issues.append("overlapping_words")
            active.append(word)

    def has_ink(self, mask, bounds):
        left, top, right, bottom = bounds
        return any(mask.find(b"\1", y*self.width+left, y*self.width+right) >= 0
                   for y in range(top, bottom))

    def evidence(self, word):
        return dict(line_index=word.line, word_index=word.index, box=self.box(word.bounds),
                    text=word.text, script=word.script, confidence=word.confidence,
                    line_confidence=self.scores[word.line])

    @staticmethod
    def _text(words):
        parts = []
        previous = None
        for word in words:
            if previous is not None:
                if word.line != previous.line:
                    parts.append("\n")
                else:
                    parts.append(word.separator if word.index == previous.index + 1 else " ")
            parts.append(word.text)
            previous = word
        return "".join(parts)

    def value(self, kind, bounds, words, issues=(), anchors=(), inspect=None):
        """Propose a conversion only when the supplied region is unambiguous."""
        self.check()
        reasons = list(issues)
        for word in (*anchors, *words):
            reasons.extend(self.problems[word.line, word.index])
        for a, b in zip(words, words[1:]):
            if a.line == b.line and (a.index + 1 != b.index or a.bounds[2] > b.bounds[0]):
                reasons.append("word_order")
        inspect = inspect or bounds
        if inspect is not None and self.has_ink(self.unassigned, inspect):
            reasons.append("unread_ink")
        text = self._text(words)
        normalized = None
        if not words and all(i in ("missing_label", "missing_value", "unread_ink") for i in reasons):
            status = "missing" if reasons else "empty"
        elif reasons:
            status = "ambiguous"
        else:
            normalized, issue = normalize(kind, text)
            if issue:
                reasons.append(issue)
            status = ("observed" if issue is None else
                      "ambiguous" if issue == "ambiguous_date" else "invalid")
        return dict(kind=kind, box=self.box(bounds), text=text, normalized=normalized,
                    status=status, issues=list(dict.fromkeys(reasons)),
                    words=[self.evidence(word) for word in words])
