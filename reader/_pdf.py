"""The lab renders a visible, rotated PDF CropBox. It never reads the text layer."""
import math
import re

from . import _native, layout, png
from ._native import DocumentError, require, selection

MAX_POINTS = 4096
MAX_DPI = 144
# pdfinfo prints box edges to two decimal places. A difference of two
# rounded coordinates is uncertain by up to .01 nominal points.
_TOLERANCE = 0.011
_RECORD = re.compile(rb"Page +([0-9]{1,3}) +(rot|MediaBox|CropBox):[ \t]*(.*)")


def _envelope(data):
    require(re.match(rb"%PDF-(?:1\.[0-7]|2\.0)[ \t]*[\r\n]", data))
    tail = re.search(rb"startxref\s+([0-9]{1,10})\s+%%EOF\s*\Z", data[-1024:])
    require(tail)
    offset = int(tail[1])
    require(8 <= offset < len(data) - 16)
    xref = data[offset:offset + 4096]
    # Either a traditional table or an indirect cross-reference stream.
    require(re.match(rb"xref\s+\d+\s+\d+\s", xref)
            or (re.match(rb"\d+\s+\d+\s+obj\s*<<", xref)
                and re.search(rb"/Type\s*/XRef\b", xref)))


def _box(value):
    parts = value.split()
    require(len(parts) == 4 and all(re.fullmatch(rb"-?[0-9]{1,7}\.[0-9]{2}", x) for x in parts))
    left, bottom, right, top = map(float, parts)
    require(0 < right - left <= MAX_POINTS and 0 < top - bottom <= MAX_POINTS)
    return left, bottom, right, top


def _inspect(info, first, last, ceiling):
    # User metadata can contain line breaks. Never accept a second record
    # for any field used to authorize the render, even with identical values.
    fields = {}
    records = {}
    for line in bytes(info).splitlines():
        key, sep, value = line.partition(b":")
        if sep and key in (b"Pages", b"Encrypted", b"JavaScript", b"Form"):
            require(key not in fields)
            fields[key] = value.strip()
        match = _RECORD.fullmatch(line)
        if match:
            record = records.setdefault(int(match[1]), {})
            require(match[2] not in record)
            record[match[2]] = match[3]
    require(fields.get(b"Encrypted") == fields.get(b"JavaScript") == b"no"
            and fields.get(b"Form") == b"none"
            and re.fullmatch(rb"[1-9][0-9]{0,9}", fields.get(b"Pages", b"")))
    count = int(fields[b"Pages"])
    pages = selection(count, first, last, ceiling)
    require(records.keys() == set(range(1, count + 1)))
    boxes = {}
    for number, record in records.items():
        require(record.get(b"rot") in (b"0", b"90", b"180", b"270"))
        media = _box(record.get(b"MediaBox", b""))
        crop = _box(record.get(b"CropBox", b""))
        require(media[0] <= crop[0] and media[1] <= crop[1]
                and crop[2] <= media[2] and crop[3] <= media[3])
        boxes[number] = crop, int(record[b"rot"])
    return count, pages, boxes


def _dimensions(points, dpi, margin):
    return tuple(max(1, math.ceil((n + margin) * dpi / 72)) for n in points)


def _resolution(points, limit, scan_clockwise):
    for dpi in range(MAX_DPI, 0, -1):
        width, height = _dimensions(points, dpi, _TOLERANCE)
        if (max(width, height) <= layout.MAX_SIDE and width * height <= limit
                and _native.fits_scan(width, height, scan_clockwise)):
            return dpi, (width, height)
    raise DocumentError()


def _page(data, number, crop, rotation, check, scan_clockwise):
    points = crop[2] - crop[0], crop[3] - crop[1]
    if rotation in (90, 270):
        points = points[::-1]
    for limit in (png.MAX_PIXELS, 1_040_000):
        dpi, upper = _resolution(points, limit, scan_clockwise)
        lower = _dimensions(points, dpi, -_TOLERANCE)
        raw = _native.run(data, check, upper[0] * upper[1] + 32, "page", number, dpi)
        header = re.match(rb"P5\n([1-9][0-9]{0,3}) ([1-9][0-9]{0,3})\n255\n", raw)
        require(header)
        width, height = int(header[1]), int(header[2])
        require(lower[0] <= width <= upper[0] and lower[1] <= height <= upper[1]
                and len(raw) - header.end() == width * height)
        check()
        try:
            encoded = png.encode(width, height, memoryview(raw)[header.end():])
        except ValueError:
            if width * height <= 1_040_000:
                raise DocumentError() from None
            continue
        return width, height, dpi, encoded
    raise DocumentError()


def render(data, first, last, ceiling, check, scan_clockwise):
    _envelope(data)
    info = _native.run(data, check, 65_536, "info")
    count, pages, boxes = _inspect(info, first, last, ceiling)
    for number in pages:
        crop, rotation = boxes[number]
        width, height, dpi, encoded = _page(data, number, crop, rotation, check, scan_clockwise)
        check()
        yield number, count, width, height, encoded, dpi, rotation, crop
