"""Independent PNG writer for invented, byte-exact conversion fixtures."""
from binascii import crc32
from fractions import Fraction
import struct
import zlib

SIGNATURE = bytes.fromhex("89504e470d0a1a0a")


def chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", crc32(name + data))


def header(width, height, depth, kind, codec=0, filters=0, interlace=0):
    return chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, kind, codec, filters, interlace))


def image(head, rows, extra=b"", *, split=False):
    stream = zlib.compress(rows)
    parts = (stream[:1], b"", stream[1:-2], stream[-2:]) if split else (stream,)
    return SIGNATURE + head + extra + b"".join(chunk(b"IDAT", p) for p in parts) + chunk(b"IEND", b"")


def filtered(rows, step, mode):
    """Predict from the original bytes. Set mode to None to cycle by row."""
    previous = bytes(len(rows[0]))
    result = bytearray()
    for y, row in enumerate(rows):
        rule = y % 5 if mode is None else mode
        result.append(rule)
        if rule == 0:
            result.extend(row)
        else:
            for i, value in enumerate(row):
                above = previous[i]
                left = row[i-step] if i >= step else 0
                corner = previous[i-step] if i >= step else 0
                estimate = left + above - corner
                paeth = min((left, above, corner), key=lambda n: abs(estimate - n))
                result.append((value - [0, left, above, (left+above)//2, paeth][rule]) % 256)
        previous = row
    return bytes(result)


def pack(samples, depth):
    bits = "".join(format(v, f"0{depth}b") for v in samples)
    # Padding deliberately contains ones, even on a black row.
    bits += "1" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits)//8, "big")


def paper(r, g, b, alpha):
    """Exact reference. Subtract the ink's weighted darkness from white."""
    dark = 299*(255-r) + 587*(255-g) + 114*(255-b)
    return int(Fraction(511, 2) - Fraction(alpha, 255) * Fraction(dark, 1000))
