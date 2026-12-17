"""Verify one full-page trial result before mapping values and word occurrences."""
from dataclasses import dataclass
from hashlib import sha256
import re

from reader import document_lab, documents, engine, layout, png
from .script import source
from .transport import USAGE, require


def subset(obj, *keys):
    return {k: obj[k] for k in keys}


def _hex(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{32}", value)


def _same(actual, expected):
    """JSON integer dimensions and indices cannot match booleans or floats."""
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return actual.keys() == expected.keys() and all(_same(actual[k], v) for k, v in expected.items())
    if type(expected) is list:
        return len(actual) == len(expected) and all(map(_same, actual, expected))
    return actual == expected


def _grid(number, version):
    return dict(page=number, copy_version=version, coordinates="pixels-top-left")


@dataclass
class Frame:
    copy: dict
    original: dict
    raster: documents.Page | None

    def positions(self, box, *, evidence=None):
        """Independently map the given outline, including empty regions."""
        if box is None:
            return dict(box=None, source_box=None)
        number, version = self.copy["page"], self.copy["copy_version"]
        bounds = box["bounds"]
        require(type(box["page"]) is int and box == dict(_grid(number, version), bounds=bounds))
        require(type(bounds) is list and len(bounds) == 4 and all(type(v) is int for v in bounds))
        w, h = self.copy["width"], self.copy["height"]
        require(0 <= bounds[0] < bounds[2] <= w and 0 <= bounds[1] < bounds[3] <= h)
        raster = layout.original_bounds(bounds, w, h, self.copy["clockwise"])
        stored = self.raster.source_bounds(raster) if self.raster else raster
        if evidence is not None:
            if self.raster:
                raw = _grid(number, self.original["raster_version"])
                src = _grid(number, self.original["copy_version"])
                require(_same(evidence["original_box"], dict(raw, bounds=raster)))
                require(_same(evidence["source_box"], dict(src, bounds=stored,
                                                          document_version=self.original["document_version"])))
            else:
                require("source_box" not in evidence and "original_box" not in evidence)
        return dict(box=bounds, source_box=stored)


def _raster(doc, number, frame, page, nonce, digest):
    pdf = doc.media == "application/pdf"
    orientation = 6 if doc.media == "image/jpeg" else 1
    w, h = doc.pages[number-1].image.size
    snapshot = documents.Page(doc.media, number, len(doc.pages), frame["width"], frame["height"],
                              orientation, w, h, frame["raster"])
    src = f"pdf-display-v1-144dpi-{w}x{h}" if pdf else "stored-v1"
    raw = f"{snapshot.conversion}-{nonce}"
    require(_same(page["page_count"], len(doc.pages)) and page["media_type"] == doc.media
            and page["document_version"] == digest)
    require(_same(page["raster"], dict(_grid(number, raw), width=w, height=h,
                                      conversion=snapshot.conversion, image_base64=frame["raster"])))
    expected = dict(_grid(number, src), width=frame["width"], height=frame["height"])
    if pdf:
        expected.update(dpi=144, rotation=0, crop_box=[0.0, 0.0, w/2, h/2])
    else:
        expected.update(orientation=orientation)
    require(_same(page["source"], expected))
    return snapshot, src, raw


def bind(doc, index, frame, exchange):
    """Return the verified frames, or None for a safe content-free failure."""
    try:
        return _bind(doc, index, frame, exchange)
    except (AttributeError, IndexError, KeyError, TypeError, RecursionError):
        raise ValueError("Malformed review trial record") from None


def _bind(doc, index, frame, exchange):
    request, page, meta = exchange.request, exchange.response, exchange.metadata
    is_png = doc.media == "image/png"
    reader = engine.VERSION if is_png else document_lab.VERSION
    digest = sha256(doc.data).hexdigest()
    require(type(index) is int and 0 <= index < len(doc.pages) and _same(frame, source(doc, index)))
    wire = dict(request, image_base64="")
    require("image_base64" not in request and wire.pop("check_digits") is True)
    engine.validate_request(wire, document=not is_png)
    require(_hex(request["idempotency_key"]) and request["timeout_ms"] == 2000
            and type(exchange.status) is int and type(page["elapsed_ms"]) is int and page["elapsed_ms"] >= 0)
    require(type(request["page"]) is int and request["page"] == index+1
            and request["max_pages"] == len(doc.pages) and request["document_version"] == digest
            and request["media_type"] == doc.media and request["operation"] == "printed"
            and request["prepare"] is True and request["check_digits"] is True
            and request["model_policy"] == "offline" and request["sensitivity"] == "synthetic"
            and tuple(request[k] for k in engine.IDENTITY) == engine.CALLERS[doc.caller]
            and _hex(request["call_id"]) and request["correlation_id"] == digest[:32])
    require(page["reader_version"] == reader and all(page[k] == request[k] for k in engine.TRACE))
    number = index + 1
    if "page" in page:
        require(type(page["page"]) is int and page["page"] == number)
    receipt = "rev-" + request["call_id"]
    if meta is not None:
        wanted = subset(request, *engine.IDENTITY, *engine.TRACE, "model_policy", "sensitivity")
        angle = request["clockwise"]
        version = layout.VERSION + (f"-cw{angle}" if angle else "")
        if not is_png:
            nonce = meta["copy_version"].rsplit("-", 1)[-1]
            require(_hex(nonce))
            version += "-" + nonce
        require(_same(meta, dict(wanted, reader_version=reader, copy_version=version)))
    if "gateway_call_id" in page:
        require(meta is not None and page["gateway_call_id"] == receipt)
    if exchange.status != 200:
        code = page["error"]["code"]
        if code in ("invalid_reply", "gateway_refused"):
            require(meta is not None and page["gateway_call_id"] == receipt)
        require(("page" in page) == (not is_png))
        require(page["status"] == "failure" and exchange.status == engine.ERRORS[code][0]
                and page["error"] == dict(code=code, message=engine.ERRORS[code][1])
                and page.keys() <= {"call_id", "correlation_id", "page", "reader_version",
                                    "gateway_call_id", "elapsed_ms", "status", "error"})
        return None
    expected = {"reader_version", "call_id", "correlation_id", "page", "gateway_call_id", "status",
                "copy_version", "lines", "model", "model_version", "usage", "reading_copy",
                "alignment", "digit_checks", "elapsed_ms"}
    if not is_png:
        expected.update(("page_count", "document_version", "media_type", "source", "raster"))
    require(page.keys() == expected and page["status"] == "success" and page["page"] == number
            and page["model"] == engine.MODEL and page["model_version"] == engine.MODEL_VERSION
            and meta is not None and page["gateway_call_id"] == receipt
            and _same(page["usage"], USAGE) and type(page["lines"]) is list and page["lines"])
    copy = layout.prepare(*png.decode(frame["raster"]), request["clockwise"])
    copy["page"] = number
    if is_png:
        require(number == 1 and not {"source", "raster", "document_version"} & page.keys())
        snapshot, src, raw = None, engine.COPY, engine.COPY
    else:
        copy["copy_version"] += "-" + nonce
        snapshot, src, raw = _raster(doc, number, frame, page, nonce, digest)
    require(_same(page["reading_copy"], copy) and page["copy_version"] == copy["copy_version"]
            and meta["copy_version"] == copy["copy_version"])
    original = dict(subset(frame, "width", "height", "image_base64", "sha256"),
                    document_version=digest, raster_version=raw, copy_version=src)
    grid = Frame(copy, original, snapshot)
    keys = {"text", "confidence", "script", "box"}
    if not is_png:
        keys.update(("original_box", "source_box"))
    boxes = []
    for line in page["lines"]:
        require(line.keys() == keys | {"words"} and type(line["words"]) is list and line["words"])
        grid.positions(line["box"], evidence=line)
        for word in line["words"]:
            require(word.keys() == keys)
            boxes.append(grid.positions(word["box"], evidence=word)["box"])
    require(_same(page["alignment"], layout.compare(copy["regions"], boxes)))
    return grid
