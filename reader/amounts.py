"""Compare the one numeric word in an observed amount or number with its own ink."""
from . import amount_shapes, digits
from .extraction._normalize import normalize

METHOD = "printed-amount-v1"
KINDS = ("number", "amount")


def _clear_margin(width, height, pixels, word, words):
    """A clipped sign, digit or decimal mark just outside the word needs inspection."""
    l, t, r, b = word["box"]["bounds"]
    if l == 0 or t == 0 or r == width or b == height:
        return False
    pad = max(3, min(24, (b-t+1)//2))
    left, right = max(0, l-pad), min(width, r+pad)
    # A separately boxed unsigned currency is outside the comparison.
    # There must still be a gap between its box and the numeric word.
    for other in words:
        if other is not word:
            x, _, end, _ = other["box"]["bounds"]
            if end < l:
                left = max(left, end)
            elif x > r:
                right = min(right, x)
            else:
                return False
    pale = set()
    for y in range(max(0, t-2), min(height, b+2)):
        start = y*width
        spans = ((left, l), (r, right)) if t <= y < b else ((left, right),)
        for a, z in spans:
            for x in range(a, z):
                v = pixels[start+x]
                if v >= 240:
                    continue
                if v < 128:
                    return False
                # Only allow antialiasing next to actual ink in the word.
                if any(pixels[j*width+i] < 128 for j in range(max(t, y-1), min(b, y+2))
                       for i in range(max(l, x-1), min(r, x+2))):
                    continue
                if v < 208 or (x-1, y) in pale or (x, y-1) in pale:
                    return False
                pale.add((x, y))
    return True


def _token(value):
    # Successful extraction has already validated the spelling and any
    # currency placement. A signed currency token is outside the crop.
    numbers = [w for w in value["words"] if any(c in digits.NATIVES for c in w["text"])]
    if len(numbers) != 1:
        raise ValueError("Missing or ambiguous numeric occurrence")
    word = numbers[0]
    other = [w["text"] for w in value["words"] if w is not word]
    supported = (all(c in amount_shapes.ALPHABET for c in word["text"])
                 and not any(c in "+-−" for text in other for c in text))
    return word, supported


def _compare(item, previous, value, word, width, height, pixels, check):
    l, t, r, b = word["box"]["bounds"]
    if not _clear_margin(width, height, pixels, word, value["words"]):
        item["reason"] = "geometry"
        return
    crop = b"".join(pixels[y*width+l:y*width+r] for y in range(t, b))
    result, reason = amount_shapes.read(r-l, b-t, crop, check)
    if reason:
        item["reason"] = reason
        return
    # Syntax can veto an independently observed spelling. It must never
    # select among alternatives or convert one punctuation mark to another.
    _, problem = normalize(value["kind"], result)
    prior = None
    if previous["status"] == "agrees":
        prior = word["text"]
    elif previous["status"] == "differs":
        prior = previous["candidate"]["text"]
    if problem or (prior is not None and prior != result):
        item["reason"] = "ambiguous"
    elif word["text"] == result:
        item["status"] = "agrees"
    else:
        item.update(status="differs", candidate=result)


def compare_values(targets, width, height, pixels, checks, check):
    """Only for the already validated page, extraction and freshly computed checks."""
    items = []
    previous = {(c["line_index"], c["word_index"]): c for c in checks["items"]}
    chars, area = digits.MAX_CHARACTERS, digits.MAX_PIXELS
    for field, cell, value in targets:
        check()
        if value["kind"] not in KINDS or value["status"] != "observed":
            continue
        word, supported = _token(value)
        i, j = word["line_index"], word["word_index"]
        prior = previous.get((i, j))
        token = word["text"]
        item = dict(field_id=field, cell_id=cell, line_index=i, word_index=j, status="inconclusive")
        l, t, r, b = word["box"]["bounds"]
        w, h = r-l, b-t
        if len(items) >= digits.MAX_WORDS or prior is None:
            item["reason"] = "page_limit"
        elif len(token) > amount_shapes.MAX_GLYPHS:
            item["reason"] = "length_limit"
        elif not supported:
            item["reason"] = "unsupported_token"
        elif prior.get("reason") == "line_conflict":
            item["reason"] = "line_conflict"
        elif w > 1024 or h > 128 or w*h > 32_768:
            item["reason"] = "box_limit"
        elif len(token) > chars or w*h > area:
            item["reason"] = "page_limit"
        else:
            area -= w*h
            _compare(item, prior, value, word, width, height, pixels, check)
            # A length error can yield many more observed glyphs than OCR
            # characters. Charge the longer spelling before publishing it.
            chars -= max(len(token), len(item.get("candidate", "")))
            if chars < 0:
                del item["candidate"]
                item.update(status="inconclusive", reason="page_limit")
        items.append(item)
    check()
    return dict(method=METHOD, page=checks["page"], copy_version=checks["copy_version"], items=items)
