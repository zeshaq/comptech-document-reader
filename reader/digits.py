"""Optional lab evidence for printed identifiers. Keep the OCR intact."""
from . import digit_shapes as shapes
from .digit_shapes import ASCII, BENGALI

VERSION = "noto-digits-v1"
MAX_WORDS = 64
MAX_LENGTH = 24
MAX_CHARACTERS = 256
MAX_PIXELS = 256_000
NATIVES = ASCII + BENGALI
_TO_ASCII = str.maketrans(BENGALI, ASCII)


def describe(text):
    """Return a digit string without inferring anything about other characters."""
    if not text or any(c not in NATIVES for c in text):
        return None
    script = "ASCII" if text.isascii() else "Mixed" if any(c in ASCII for c in text) else "Bengali"
    return dict(ascii=text.translate(_TO_ASCII), script=script)


def change(raw, candidate):
    if describe(raw) is None:
        return "non_digit"
    if raw.translate(_TO_ASCII) == candidate.translate(_TO_ASCII):
        return "script"
    if any(a.isascii() != b.isascii() for a, b in zip(raw, candidate)):
        return "value_and_script"
    return "value"


def _eligible(text):
    # A single OCR letter in a longer identifier may mask a digit.
    other = [c for c in text if c not in NATIVES]
    return not other or (len(text) >= 3 and len(other) == 1 and other[0].isalpha()
                         and (other[0].isascii() or "\u0980" <= other[0] <= "\u09ff"))


def _numeric(text):
    # Detect unsupported numerals as well. Only describe() can normalise them.
    return any(c.isdigit() for c in text)


def _tokens(text):
    return [piece for piece in text.split() if _numeric(piece)]


def _assess(item, text, width, height, pixels, check):
    candidate, reason = shapes.compare(width, height, pixels, len(text), check)
    if reason:
        item["reason"] = reason
    elif candidate == text:
        item["status"] = "agrees"
    else:
        item.update(status="differs", change=change(text, candidate),
                    indices=[i for i, (a, b) in enumerate(zip(text, candidate)) if a != b],
                    candidate=dict(text=candidate, **describe(candidate)))


def compare_page(width, height, pixels, lines, check):
    """Compare validated words on their own reading copy, in reading order."""
    check()
    if width < 1 or height < 1 or width * height != len(pixels):
        raise ValueError
    items, conflicts = [], []
    report = dict(method=VERSION, items=items, omitted_words=0,
                  line_conflicts=conflicts, omitted_conflicts=0)
    remaining_chars, remaining_pixels = MAX_CHARACTERS, MAX_PIXELS
    for i, line in enumerate(lines):
        check()
        words = line["words"]
        conflict = _tokens(line["text"]) != [t for word in words for t in _tokens(word["text"])]
        if conflict:
            if len(conflicts) < MAX_WORDS:
                conflicts.append(i)
            else:
                report["omitted_conflicts"] += 1
        for j, word in enumerate(words):
            text = word["text"]
            if not _numeric(text):
                continue
            if len(items) >= MAX_WORDS:
                report["omitted_words"] += 1
                continue
            check()
            item = dict(line_index=i, word_index=j, status="inconclusive")
            items.append(item)
            if len(text) > MAX_LENGTH:
                item["reason"] = "length_limit"
                continue
            item["observed"] = describe(text)
            left, top, right, bottom = word["box"]["bounds"]
            if not (0 <= left < right <= width and 0 <= top < bottom <= height):
                raise ValueError
            w, h = right-left, bottom-top
            if conflict:
                item["reason"] = "line_conflict"
            elif not _eligible(text):
                item["reason"] = "unsupported_token"
            elif w > 1024 or h > 128 or w*h > 32_768:
                item["reason"] = "box_limit"
            elif len(text) > remaining_chars or w*h > remaining_pixels:
                item["reason"] = "page_limit"
            else:
                remaining_chars -= len(text)
                remaining_pixels -= w*h
                crop = b"".join(pixels[y*width+left:y*width+right] for y in range(top, bottom))
                _assess(item, text, w, h, crop, check)
    check()
    return report
