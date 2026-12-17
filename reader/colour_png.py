"""Opt-in conversion of an invented static PNG to the offline lab's input.

This module is deliberately separate from the HTTP decoder. The caller
keeps the colour source, the conversion version and the remaining budget.
"""
from dataclasses import dataclass, field
import math
import struct
import time
import zlib

from . import layout, png

MAX_CHUNKS = 1024
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


@dataclass(frozen=True, slots=True)
class LabInput:
    width: int
    height: int
    image_base64: str = field(repr=False)
    conversion: str = field(default="png-white-v1", init=False)


def _require(ok):
    if not ok:
        raise ValueError("Unsupported or invalid PNG")


def _chunks(source, check):
    """Check the entire container, including the last CRC, before inflation."""
    _require(type(source) is bytes and len(source) <= png.MAX_BYTES and source.startswith(png.SIGNATURE))
    offset = len(png.SIGNATURE)
    header = {}
    data = []
    for i in range(MAX_CHUNKS):
        check()
        _require(offset + 12 <= len(source))
        size, tag = struct.unpack_from(">I4s", source, offset)
        start = offset + 8
        end = start + size
        _require(end + 4 <= len(source))
        _require(zlib.crc32(source[offset+4:end]) == int.from_bytes(source[end:end+4], "big"))
        offset = end + 4
        _require((tag == b"IHDR") == (i == 0))
        if tag == b"IEND":
            _require(data and size == 0 and offset == len(source))
            return header, b"".join(data)
        if tag == b"IDAT":
            data.append(source[start:end])
            continue
        _require(not data and tag not in header)
        _require(tag in (b"IHDR", b"PLTE", b"tRNS", b"pHYs", b"sRGB"))
        if tag == b"PLTE":
            _require(b"tRNS" not in header)
        if tag == b"sRGB":
            _require(b"PLTE" not in header and size == 1 and source[start] <= 3)
        if tag == b"pHYs":
            _require(size == 9)
            x, y, unit = struct.unpack_from(">IIB", source, start)
            _require(0 < x < 2**31 and 0 < y < 2**31 and unit in (0, 1))
        header[tag] = source[start:end]
    raise ValueError("Too many PNG chunks")


def _grey(r, g, b, a=255):
    # One rounding, after compositing the encoded samples on white.
    return ((299*r + 587*g + 114*b)*a + 255000*(255-a) + 127500) // 255000


def _colours(header, kind, depth):
    """Return a grey lookup table or an optional RGB transparency key."""
    palette = header.get(b"PLTE")
    alpha = header.get(b"tRNS")
    if palette is not None:
        _require(kind in (2, 3, 6) and 3 <= len(palette) <= 768 and len(palette) % 3 == 0)
    if kind == 3:
        _require(palette is not None and len(palette) // 3 <= 1 << depth)
        n = len(palette) // 3
        _require(alpha is None or 1 <= len(alpha) <= n)
        opacity = (alpha or b"").ljust(n, b"\xff")
        return bytes(_grey(*palette[3*i:3*i+3], opacity[i]) for i in range(n)), None

    key = None
    if alpha is not None:
        _require(kind in (0, 2) and len(alpha) == 2 * _CHANNELS[kind])
        key = tuple(v & ((1 << depth) - 1) for v in alpha[1::2])
    if kind == 0:
        levels = 1 << depth
        return bytes(255 if key == (v,) else v*255 // (levels-1) for v in range(levels)), None
    return None, key


def _inflate(data, size):
    stream = zlib.decompressobj()
    try:
        rows = stream.decompress(data, size + 1)
    except zlib.error:
        raise ValueError("Invalid PNG compression") from None
    _require(len(rows) == size and stream.eof and not stream.unused_data and not stream.unconsumed_tail)
    return rows


def _unfilter(mode, row, previous, step):
    """Reconstruct bytes, before unpacking any low-bit samples."""
    if mode == 0:
        return
    if mode == 1:
        for i in range(step, len(row)):
            row[i] = (row[i] + row[i-step]) & 255
    elif mode == 2:
        for i, up in enumerate(previous):
            row[i] = (row[i] + up) & 255
    elif mode == 3:
        for i, up in enumerate(previous):
            left = row[i-step] if i >= step else 0
            row[i] = (row[i] + (left + up)//2) & 255
    elif mode == 4:
        for i in range(step):
            row[i] = (row[i] + previous[i]) & 255
        for i in range(step, len(row)):
            left, up, corner = row[i-step], previous[i], previous[i-step]
            # Paeth chooses the sample nearest left + up - corner.
            # Compare it to the two midpoints around corner. E.g. when
            # left < up, 2*(left + up - corner) >= up + corner selects
            # up, equivalently 3*corner - left - up <= left. An exact
            # midpoint always favours a side over corner.
            t = 3*corner - left - up
            if left < up:
                prediction = up if t <= left else left if t >= up else corner
            else:
                prediction = left if t <= up else up if t >= left else corner
            row[i] = (row[i] + prediction) & 255
    else:
        raise ValueError("Invalid PNG filter")


def _render(row, width, depth, kind, table, key):
    if table is not None:
        if depth < 8:
            mask = (1 << depth) - 1
            row = bytes((row[i//8] >> (8-depth-i%8)) & mask for i in range(0, width*depth, depth))
        if len(table) < 256:
            _require(max(row) < len(table))
            table = table.ljust(256, b"\0")
        return row.translate(table)
    if kind == 4:
        return bytes(255 - ((255-v)*a + 127)//255 for v, a in zip(row[::2], row[1::2]))
    if kind == 2:
        rgb = zip(row[::3], row[1::3], row[2::3])
        return bytes(255 if sample == key else _grey(*sample) for sample in rgb)
    return bytes(_grey(*sample) for sample in zip(row[::4], row[1::4], row[2::4], row[3::4]))


def convert(source, *, deadline, cancelled=lambda: False):
    """Return one derived lab input, or raise without returning partial data.

    Supply an absolute time.monotonic() deadline. Cancellation is cooperative
    between bounded operations. The caller must check again before dispatch.
    """
    if type(deadline) not in (int, float) or not -math.inf < deadline < math.inf:
        raise ValueError("Invalid conversion deadline")

    def check():
        if cancelled():
            raise InterruptedError("Conversion cancelled")
        if time.monotonic() >= deadline:
            raise TimeoutError("Conversion expired")

    check()
    header, data = _chunks(source, check)
    _require(len(header[b"IHDR"]) == 13)
    w, h, depth, kind, codec, filters, interlace = struct.unpack(">IIBBBBB", header[b"IHDR"])
    _require(0 < w <= layout.MAX_SIDE and 0 < h <= layout.MAX_SIDE and w*h <= png.MAX_PIXELS)
    _require(kind in _CHANNELS and codec == filters == interlace == 0)
    _require(depth == 8 or kind in (0, 3) and depth in (1, 2, 4))
    table, key = _colours(header, kind, depth)
    step = _CHANNELS[kind]
    stride = 1 + (w*depth*step + 7)//8
    check()
    rows = _inflate(data, stride*h)
    check()
    pixels = bytearray()
    previous = bytes(stride-1)
    for start in range(0, len(rows), stride):
        check()
        row = bytearray(rows[start+1:start+stride])
        mode = rows[start]
        # Up and Paeth with zero residuals repeat the previous row.
        # In Paeth each reconstructed left byte then equals its corner.
        if start and mode in (2, 4) and row.count(0) == len(row):
            pixels.extend(pixels[-w:])
            continue
        _unfilter(mode, row, previous, step)
        pixels.extend(_render(row, w, depth, kind, table, key))
        previous = row
    del rows
    check()
    try:
        image = png.encode(w, h, pixels)
    except ValueError:
        raise ValueError("Derived PNG exceeds the lab input limit") from None
    check()
    return LabInput(w, h, image)
