"""Independent, in-memory fixtures for the document lab. No real documents."""
from importlib.util import find_spec
from pathlib import Path
import struct
import sys
import zlib

from trials.formats.samples import pdf, save, scan

LINUX = sys.platform == "linux"
PDF = LINUX and all(Path("/usr/bin", name).is_file() for name in ("pdfinfo", "pdftoppm"))
IMAGES = LINUX and find_spec("PIL") is not None

PAPER = b"/MediaBox [0 0 200 120] /CropBox [10 8 170 92]"
LABEL = b"BT /F1 13 Tf 22 60 Td (Morning walk) Tj ET 0 g 20 25 10 10 re f"


def tiff(*frames, order="<", bits=8, polarity=1, compress=False):
    """Classic greyscale strip TIFF. Vary the dimensions and orientation per IFD."""
    def pack(fields, *values):
        return struct.pack(order + fields, *values)

    data = bytearray((b"II" if order == "<" else b"MM") + pack("HI", 42, 8))
    for index, (w, h, turn, pixels) in enumerate(frames):
        assert len(pixels) * 8 == w * h * bits
        if compress:
            pixels = zlib.compress(pixels)
        start = len(data) + 2 + 10 * 12 + 4
        data.extend(pack("H", 10))
        for tag, val in ((256, w), (257, h), (258, bits), (259, 8 if compress else 1), (262, polarity),
                         (273, start), (274, turn), (277, 1), (278, h), (279, len(pixels))):
            short = tag in (258, 259, 262, 274, 277)
            data.extend(pack("HHI", tag, 3 if short else 4, 1))
            data.extend(pack("Hxx" if short else "I", val))
        pos = start + len(pixels) + len(pixels) % 2
        data.extend(pack("I", pos if index + 1 < len(frames) else 0))
        data.extend(pixels + bytes(len(pixels) % 2))
    return bytes(data)
