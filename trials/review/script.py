"""Scripted observations and independent source-frame references for the offline lab."""
import base64
from hashlib import sha256
from io import BytesIO

from reader import png
from .paper import union


def _mark(text, box, score):
    bengali = any("\u0980" <= c <= "\u09ff" for c in text)
    latin = any(c.isascii() and c.isalpha() for c in text)
    script = "Mixed" if latin and bengali else "Bengali" if bengali else "Latin"
    return dict(text=text, bounds=list(box), confidence=score, script=script)


def scripted(paper, *, faults=True):
    """Control the peer only. No intervention labels travel on the wire."""
    tags = {pair: key for key, pair in paper.tags.items()} if faults else {}
    changes = {"changed": "০০৮৭২", "plausible": "২৮০.০০", "left": "0632", "right": "0471"}
    lines = []
    for i, line in enumerate(paper.lines):
        words = []
        for j, word in enumerate(line["words"]):
            tag = tags.get((i, j))
            text, box = word["text"], word["box"]
            if tag in ("omitted", "end"):
                continue
            if tag == "split":
                l, t, r, b = box
                middle = (l+r)//2
                words.append(_mark(text[:4], [l, t, middle, b], .96))
                words.append(_mark(text[4:], [middle, t, r, b], .92))
            elif tag == "start":
                second = line["words"][j+1]
                words.append(_mark(text+second["text"], union([box, second["box"]]), .89))
            else:
                score = .999 if tag == "plausible" else .97 if tag else .98
                words.append(_mark(changes.get(tag, text), box, score))
        if words:
            line = _mark(" ".join(w["text"] for w in words),
                         union([w["bounds"] for w in words]), .96)
            lines.append(dict(line, words=words))
    return lines


def source(doc, index):
    """Build a reference frame without seeing any Reader response."""
    from PIL import Image
    paper = doc.pages[index]
    upright = paper.image
    if doc.media == "image/jpeg":
        with Image.open(BytesIO(doc.data)) as photo:
            if photo.getexif()[274] != 6 or photo.mode != "L":
                raise ValueError("Expected the rotated receipt")
            stored = photo.copy()
        upright = stored.transpose(Image.Transpose.ROTATE_270)
    else:
        stored = upright
    if upright.size != paper.image.size:
        raise ValueError("Unexpected dimensions for the printed form")
    original = png.encode(*stored.size, stored.tobytes())
    raster = png.encode(*upright.size, upright.tobytes())
    return dict(width=stored.width, height=stored.height, image_base64=original,
                sha256=sha256(base64.b64decode(original)).hexdigest(), raster=raster)


def reference(doc, index, frame):
    """Place each printed mask directly in the stored grid for the evaluator."""
    paper = doc.pages[index]

    def placed(item):
        l, t, r, b = item["box"]
        if doc.media == "image/jpeg":
            box = [t, paper.image.width-r, b, paper.image.width-l]
        else:
            box = [l, t, r, b]
        return dict(text=item["text"], box=box)

    lines = [dict(placed(line), words=[placed(w) for w in line["words"]]) for line in paper.lines]
    return dict(id=f"{doc.id}-{index+1}", document=doc.id, language=paper.language,
                format="pdf-scan" if doc.media == "application/pdf" else doc.media.split("/")[1],
                layout=paper.layout, width=frame["width"], height=frame["height"],
                lines=lines, fields=paper.ranges, sha256=frame["sha256"])
