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
                require(evidence["original_box"] == dict(raw, bounds=raster))
                require(evidence["source_box"] == dict(src, bounds=stored,
                                                       document_version=self.original["document_version"]))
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
    require(page["page_count"] == len(doc.pages) and page["media_type"] == doc.media
            and page["document_version"] == digest)
    require(page["raster"] == dict(_grid(number, raw), width=w, height=h,
                                   conversion=snapshot.conversion, image_base64=frame["raster"]))
    expected = dict(_grid(number, src), width=frame["width"], height=frame["height"])
    if pdf:
        expected.update(dpi=144, rotation=0, crop_box=[0, 0, w/2, h/2])
    else:
        expected.update(orientation=orientation)
    require(page["source"] == expected)
    return snapshot, src, raw


def bind(doc, index, frame, exchange):
    """Return the verified frames, or None for a safe content-free failure."""
    request, page, meta = exchange.request, exchange.response, exchange.metadata
    is_png = doc.media == "image/png"
    reader = engine.VERSION if is_png else document_lab.VERSION
    digest = sha256(doc.data).hexdigest()
    require(type(index) is int and 0 <= index < len(doc.pages) and frame == source(doc, index))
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
        require(meta == dict(wanted, reader_version=reader, copy_version=meta["copy_version"]))
    if "gateway_call_id" in page:
        require(meta is not None and page["gateway_call_id"] == receipt)
    if exchange.status != 200:
        code = page["error"]["code"]
        require(page["status"] == "failure" and exchange.status == engine.ERRORS[code][0]
                and page["error"] == dict(code=code, message=engine.ERRORS[code][1])
                and page.keys() <= {"call_id", "correlation_id", "page", "reader_version",
                                    "gateway_call_id", "elapsed_ms", "status", "error"})
        return None
    require(page["status"] == "success" and page["page"] == number
            and page["model"] == engine.MODEL and page["model_version"] == engine.MODEL_VERSION
            and meta is not None and page["gateway_call_id"] == receipt
            and page["usage"] == USAGE and all(type(n) is int for n in page["usage"].values())
            and "digit_checks" in page and page["lines"])
    copy = layout.prepare(*png.decode(frame["raster"]), request["clockwise"])
    copy["page"] = number
    if is_png:
        require(number == 1 and not {"source", "raster", "document_version"} & page.keys())
        snapshot, src, raw = None, engine.COPY, engine.COPY
    else:
        nonce = meta["copy_version"].rsplit("-", 1)[-1]
        require(_hex(nonce))
        copy["copy_version"] += "-" + nonce
        snapshot, src, raw = _raster(doc, number, frame, page, nonce, digest)
    require(page["reading_copy"] == copy and page["copy_version"] == copy["copy_version"]
            and meta["copy_version"] == copy["copy_version"])
    original = dict(subset(frame, "width", "height", "image_base64", "sha256"),
                    document_version=digest, raster_version=raw, copy_version=src)
    grid = Frame(copy, original, snapshot)
    for line in page["lines"]:
        for item in [line, *line["words"]]:
            grid.positions(item["box"], evidence=item)
    return grid
