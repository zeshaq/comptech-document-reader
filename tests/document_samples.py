"""Independent, in-memory fixtures for the document lab. No real documents."""
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
import struct
import sys
import zlib

LINUX = sys.platform == "linux"
PDF = LINUX and all(Path("/usr/bin", name).is_file() for name in ("pdfinfo", "pdftoppm"))
IMAGES = LINUX and find_spec("PIL") is not None

PAPER = b"/MediaBox [0 0 200 120] /CropBox [10 8 170 92]"
LABEL = b"BT /F1 13 Tf 22 60 Td (Morning walk) Tj ET 0 g 20 25 10 10 re f"


def pdf(*pages, title=b"Invented document"):
    """Small PDF with a classic xref table and independently compressed contents."""
    kids = b" ".join(b"%d 0 R" % (5 + 2 * i) for i in range(len(pages)))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Count %d /Kids [" % len(pages) + kids + b"] >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               b"<< /Title (" + title + b") >>"]
    for index, (attrs, text) in enumerate(pages):
        objects.append(b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 3 0 R >> >> "
                       b"/Contents %d 0 R " % (6 + 2 * index) + attrs + b" >>")
        buf = zlib.compress(text)
        objects.append(b"<< /Filter /FlateDecode /Length %d >>\nstream\n" % len(buf)
                       + buf + b"\nendstream")
    doc = bytearray(b"%PDF-1.5\n%\xee\xee\xee\xee\n")
    xref = bytearray(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for index, obj in enumerate(objects, 1):
        xref.extend(b"%010d 00000 n \n" % len(doc))
        doc.extend(b"%d 0 obj\n" % index + obj + b"\nendobj\n")
    trailer = b"trailer\n<< /Size %d /Root 1 0 R /Info 4 0 R >>\n" % (len(objects) + 1)
    return bytes(doc + xref + trailer + b"startxref\n%d\n%%%%EOF\n" % len(doc))


def scan(width, height, pixels):
    """Inline greyscale image at two pixels per point. A hidden text layer is a decoy."""
    assert width % 2 == height % 2 == 0 and len(pixels) == width * height
    return (b"/MediaBox [0 0 %d %d]" % (width // 2, height // 2),
            b"q %d 0 0 %d 0 0 cm BI /W %d /H %d /BPC 8 /CS /G /F /AHx ID\n"
            % (width // 2, height // 2, width, height)
            + pixels.hex().encode("ascii") + b">\nEI Q\n"
            + b"BT /F1 13 Tf 3 Tr 6 4 Td (Never transcribe the hidden layer) Tj ET")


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


def save(image, kind, **options):
    stream = BytesIO()
    image.save(stream, kind, **options)
    return stream.getvalue()
