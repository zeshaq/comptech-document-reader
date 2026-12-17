"""JPEG and classic TIFF worker. Imported only in the disposable child."""
from io import BytesIO
import math
import re
import struct
import sys

from PIL import Image, ImageFile, JpegImagePlugin, TiffImagePlugin  # register before confinement

from . import layout, png
from ._native import (DocumentError, FRAME, MAX_BYTES, MAX_PAGES, MAX_SOURCE_PIXELS,
                      STATUS, check_source_size, fits_scan, require, selection)

Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS
ImageFile.LOAD_TRUNCATED_IMAGES = False

# TIFF 6.0 field types 1 through 12, then the IFD pointer type.
_TYPE_BYTES = (0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8, 4, 8, 4)
_TURNS = (None, None, Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_180,
          Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.TRANSPOSE,
          Image.Transpose.ROTATE_270, Image.Transpose.TRANSVERSE, Image.Transpose.ROTATE_90)


def _header(data):
    require(data[:4] in (b"II*\0", b"MM\0*"))
    order = "<" if data[0] == 73 else ">"
    return order, struct.unpack_from(order + "I", data, 4)[0]


class _Directory:
    """Bound the directory and tag data before letting Pillow follow pointers."""

    def __init__(self, data, order, start):
        self.data, self.order = data, order
        require(8 <= start <= len(data) - 6)
        count, = struct.unpack_from(order + "H", data, start)
        end = start + 2 + count * 12
        require(0 < count <= 512 and end + 4 <= len(data))
        self.next, = struct.unpack_from(order + "I", data, end)
        self.tags = {}
        self.storage = [(start, end + 4)]
        for offset in range(start + 2, end, 12):
            tag, kind, number, pointer = struct.unpack_from(order + "HHII", data, offset)
            require(tag not in self.tags and 0 < kind < len(_TYPE_BYTES))
            size = number * _TYPE_BYTES[kind]
            if size > 4:
                require(8 <= pointer <= len(data) - size)
                self.storage.append((pointer, pointer + size))
            self.tags[tag] = (kind, number, pointer if size > 4 else offset + 8)

    def values(self, tag, limit=1):
        kind, count, pos = self.tags[tag]
        require(kind in (3, 4) and 0 < count <= limit)
        return struct.unpack_from(self.order + str(count) + ("H" if kind == 3 else "I"),
                                  self.data, pos)

    def value(self, tag, default=None):
        return self.values(tag)[0] if tag in self.tags else default

    def orientation(self):
        orientation = self.value(274, 1)
        require(1 <= orientation <= 8 and (274 not in self.tags or self.tags[274][0] == 3))
        return orientation

    def check_pixels(self):
        w, h = self.value(256), self.value(257)
        check_source_size(w, h)
        # Main pages only, one plane, no subdirectories, masks or reduced images.
        require(330 not in self.tags and self.value(254, 0) in (0, 2)
                and self.value(284, 1) == 1)
        samples = self.value(277, 1)
        bits = self.values(258, 4) if 258 in self.tags else (1,)
        require(samples == len(bits) and len(set(bits)) == 1
                and (bits[0] == 8 or (samples == 1 and bits[0] in (1, 2, 4, 16))))
        if 339 in self.tags:
            require(self.values(339, samples) == (1,) * samples)  # unsigned integer
        photo = self.value(262)
        # An unspecified fourth RGB sample must never hide ink as alpha.
        if (photo, samples) in ((1, 2), (2, 4)):
            require(self.value(338) in (1, 2))
        else:
            require(338 not in self.tags and (photo, samples) in
                    ((0, 1), (1, 1), (2, 3), (3, 1), (5, 4), (6, 3)))
        if bits[0] == 16:
            require(photo in (0, 1) and self.tags[262][0] == 3)
        compression = self.value(259, 1)
        require(compression in (1, 2, 3, 4, 5, 7, 8, 32773, 32946))
        tiled = 324 in self.tags or 325 in self.tags
        if tiled:
            require(273 not in self.tags and 279 not in self.tags)
            tw, th = self.value(322), self.value(323)
            check_source_size(tw, th)
            pieces = ((w + tw - 1) // tw) * ((h + th - 1) // th)
            offset_tag, count_tag = 324, 325
        else:
            tw, th = w, self.value(278, h)
            require(th > 0)
            pieces = (h + th - 1) // th
            offset_tag, count_tag = 273, 279
        require(pieces <= 16_384)
        offsets, lengths = self.values(offset_tag, pieces), self.values(count_tag, pieces)
        require(len(offsets) == len(lengths) == pieces)
        stride = (tw * samples * bits[0] + 7) // 8
        for index, (start, size) in enumerate(zip(offsets, lengths)):
            require(size > 0 and 8 <= start <= len(self.data) - size)
            if compression == 1:
                require(size == stride * (th if tiled else min(th, h - index * th)))
            self.storage.append((start, start + size))
        return w, h, self.orientation(), bits[0] == 16 and photo == 0


def _tiff(data, ceiling):
    order, pointer = _header(data)
    frames, visited, storage, normalize = [], set(), [], []
    while pointer:
        require(pointer not in visited)
        if len(frames) >= min(ceiling, MAX_PAGES):
            raise DocumentError("page_limit")
        visited.add(pointer)
        directory = _Directory(data, order, pointer)
        frames.append(directory.check_pixels())
        storage.extend(directory.storage)
        require(len(storage) <= 65_536)
        if 274 in directory.tags:
            normalize.append(directory.tags[274][2])
        if frames[-1][3]:
            normalize.append(directory.tags[262][2])
        pointer = directory.next
    # A patch to one orientation must never modify other tags or image data.
    end = 8
    for start, stop in sorted(storage):
        require(start >= end)
        end = stop
    if normalize:
        # Pillow versions disagree on when orientation changes the image size.
        # Also decode 16-bit WhiteIsZero as BlackIsZero and invert explicitly.
        data = bytearray(data)
        for pos in normalize:
            struct.pack_into(order + "H", data, pos, 1)
    return data, frames


# Ignore byte-stuffed FF, fill and restart markers within an entropy-coded scan.
_NEXT_MARKER = re.compile(b"\xff[^\x00\xff\xd0-\xd7]")


def _jpeg(data):
    require(data.startswith(b"\xff\xd8"))
    pos = 2
    size = turn = None
    components = {}
    dc_seen = set()
    for _ in range(2048):
        require(data[pos] == 255)
        pos += 1
        while data[pos] == 255:
            pos += 1
        marker = data[pos]
        pos += 1
        if marker == 0xd9:
            require(pos == len(data) and size and dc_seen == components.keys())
            return [(*size, turn or 1, False)]
        require(marker in (0xc0, 0xc1, 0xc2, 0xc4, 0xda, 0xdb, 0xdd, 0xfe)
                or 0xe0 <= marker <= 0xef)
        length, = struct.unpack_from(">H", data, pos)
        require(2 <= length <= len(data) - pos)
        start = pos + 2
        pos += length
        if marker in (0xc0, 0xc1, 0xc2):
            depth, h, w, channels = struct.unpack_from(">BHHB", data, start)
            require(not size and depth == 8 and channels in (1, 3, 4)
                    and length == 8 + 3 * channels)
            check_source_size(w, h)
            size = w, h
            progressive = marker == 0xc2
            for i in range(start + 6, pos, 3):
                x, y = divmod(data[i + 1], 16)
                require(data[i] not in components and 1 <= x <= 4 and 1 <= y <= 4)
                components[data[i]] = x, y
            max_x, max_y = map(max, zip(*components.values()))
        elif marker == 0xe1 and data.startswith(b"Exif\0\0", start, pos):
            require(turn is None)
            exif = data[start + 6:pos]
            turn = _Directory(exif, *_header(exif)).orientation()
        elif marker == 0xe2:
            require(not data.startswith(b"MPF\0", start, pos))
        elif marker == 0xda:
            require(size and length >= 8 and length == 6 + 2 * data[start])
            ids = data[start + 1:pos - 3:2]
            require(len(set(ids)) == len(ids) and set(ids) <= components.keys())
            match = _NEXT_MARKER.search(data, pos)
            require(match and match.start() > pos)
            if data[pos - 3] == 0:  # A DC scan must carry at least one bit per block.
                dc_seen.update(ids)
                blocks = sum(math.ceil(w * components[i][0] / (8 * max_x))
                             * math.ceil(h * components[i][1] / (8 * max_y)) for i in ids)
                require(8 * (match.start() - pos) >= blocks * (1 if progressive else 2))
            else:
                require(progressive and len(ids) == 1 and ids[0] in dc_seen)
            pos = match.start()
    raise DocumentError()


def _grey(image):
    if image.mode in ("I;16", "I;16B", "I;16L"):
        return image.convert("I").point(lambda x: x * (1 / 257) + 0.5).convert("L")
    require(image.mode in ("1", "L", "LA", "P", "RGB", "RGBA", "CMYK"))
    if image.mode in ("LA", "RGBA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        paper = Image.new("L", image.size, 255)
        paper.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
        return paper
    return image.convert("L")


def _fit(image, scan_clockwise):
    w, h = image.size
    # The second limit leaves room for the PNG row filters and zlib framing
    # even for photo noise. Both attempts sample the original greyscale page.
    for limit in (png.MAX_PIXELS, 1_040_000):
        factor = min(1, layout.MAX_SIDE / max(w, h), math.sqrt(limit / (w * h)))
        size = max(1, int(w * factor)), max(1, int(h * factor))
        if not fits_scan(*size, scan_clockwise):
            # Find the longest side that still leaves room for straightening.
            lo, hi = 1, max(size)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                trial = max(1, w * mid // max(w, h)), max(1, h * mid // max(w, h))
                if fits_scan(*trial, scan_clockwise):
                    lo = mid
                else:
                    hi = mid - 1
            size = max(1, w * lo // max(w, h)), max(1, h * lo // max(w, h))
        page = image if size == image.size else image.resize(size, Image.Resampling.LANCZOS)
        try:
            return *size, png.encode(*size, page.tobytes()).encode("ascii")
        except ValueError:
            if size[0] * size[1] <= 1_040_000:
                raise
    raise DocumentError()


def render(kind, first, last, ceiling, angle):
    scan_clockwise = None if angle == "-1" else int(angle)
    source = sys.stdin.buffer.read(MAX_BYTES + 1)
    require(0 < len(source) <= MAX_BYTES and kind in ("TIFF", "JPEG"))
    try:
        if kind == "TIFF":
            source, frames = _tiff(source, int(ceiling))
        else:
            frames = _jpeg(source)
        pages = selection(len(frames), int(first), int(last) or None, int(ceiling))
        with Image.open(BytesIO(source), formats=[kind]) as image:
            require(image.format == kind)
            for number in pages:
                raw_w, raw_h, orientation, invert = frames[number - 1]
                image.seek(number - 1)
                require(image.size == (raw_w, raw_h))
                image.load()
                require(image.size == (raw_w, raw_h))
                grey = _grey(image)
                if invert:
                    grey = grey.point(list(reversed(range(256))))
                if orientation != 1:
                    grey = grey.transpose(_TURNS[orientation])
                width, height, encoded = _fit(grey, scan_clockwise)
                del grey
                sys.stdout.buffer.write(FRAME.pack(len(frames), number, raw_w, raw_h, orientation,
                                                   width, height, len(encoded)))
                sys.stdout.buffer.write(encoded)
    except DocumentError as exc:
        return next(code for code, reason in STATUS.items() if exc.code == reason)
    return 0
