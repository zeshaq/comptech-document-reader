"""Bounded, metadata-free, 8-bit greyscale PNGs for the lab."""
import base64
import struct
import zlib

MAX_BYTES = 1_048_576
MAX_PIXELS = 2_000_000
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def validate(encoded):
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
        raise ValueError
    data = base64.b64decode(encoded, validate=True)
    if len(data) > MAX_BYTES or not data.startswith(SIGNATURE):
        raise ValueError
    offset = len(SIGNATURE)

    def chunk(tag):
        nonlocal offset
        length = int.from_bytes(data[offset:offset + 4], "big")
        start = offset + 4
        end = start + 4 + length
        offset = end + 4
        if offset > len(data) or data[start:start+4] != tag:
            raise ValueError
        if zlib.crc32(data[start:end]) != int.from_bytes(data[end:offset], "big"):
            raise ValueError
        return data[start+4:end]

    header = chunk(b"IHDR")
    if header[8:] != bytes([8, 0, 0, 0, 0]):
        raise ValueError
    width, height = struct.unpack(">II", header[:8])
    if not 0 < width * height <= MAX_PIXELS:
        raise ValueError
    compressed = chunk(b"IDAT")
    if chunk(b"IEND") or offset != len(data):
        raise ValueError
    size = (width + 1) * height
    stream = zlib.decompressobj()
    try:
        rows = stream.decompress(compressed, size + 1)
    except zlib.error:
        raise ValueError from None
    if len(rows) != size or not stream.eof or stream.unused_data:
        raise ValueError
    if any(rows[::width+1]):  # Only unfiltered rows.
        raise ValueError
    return width, height
