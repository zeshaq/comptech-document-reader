"""Opt-in rendering of synthetic document bytes for the offline Reader."""
from dataclasses import dataclass, field
import math
import threading
import time

from . import _native, _pdf, layout, png
from ._native import (DocumentError, FRAME, MAX_BYTES, MAX_PAGES, MAX_SELECTED,
                      check_source_size, require, selection)

FORMATS = {"image/jpeg": "JPEG", "image/tiff": "TIFF", "application/pdf": "PDF"}
MAX_SECONDS = 10
_SLOTS = threading.BoundedSemaphore(2)


@dataclass(frozen=True, slots=True)
class Page:
    """One unprepared lab image and its mapping to the caller's source."""
    media_type: str
    page: int
    page_count: int
    source_width: int
    source_height: int
    orientation: int
    width: int
    height: int
    image_base64: str = field(repr=False)
    dpi: int | None = None
    rotation: int | None = None
    crop_box: tuple[float, ...] | None = None

    @property
    def conversion(self):
        return {"image/jpeg": "jpeg-white-v1", "image/tiff": "tiff-white-v1",
                "application/pdf": "pdf-crop-v1"}[self.media_type]

    def source_bounds(self, bounds):
        """Enclose a lab rectangle in stored pixels, or in the displayed PDF raster."""
        require(type(bounds) in (tuple, list) and len(bounds) == 4
                and all(type(n) is int for n in bounds))
        left, top, right, bottom = bounds
        require(0 <= left < right <= self.width and 0 <= top < bottom <= self.height)
        w, h = self.source_width, self.source_height
        if self.orientation >= 5:
            w, h = h, w
        left, top = left * w // self.width, top * h // self.height
        right = (right * w + self.width - 1) // self.width
        bottom = (bottom * h + self.height - 1) // self.height
        if self.orientation >= 5:
            left, top, right, bottom = top, left, bottom, right
        if self.orientation in (2, 3, 7, 8):
            left, right = self.source_width - right, self.source_width - left
        if self.orientation in (3, 4, 6, 7):
            top, bottom = self.source_height - bottom, self.source_height - top
        return [left, top, right, bottom]


def _images(data, media_type, first, last, ceiling, check, scan_clockwise):
    maximum = 4 * ((png.MAX_BYTES + 2) // 3)
    limit = (FRAME.size + maximum) * (MAX_SELECTED if last is None else last - first + 1)
    angle = -1 if scan_clockwise is None else scan_clockwise
    raw = _native.run(data, check, limit, "image", FORMATS[media_type], first, last or 0, ceiling, angle)
    require(len(raw) >= FRAME.size)
    count = FRAME.unpack_from(raw)[0]
    pos = 0
    for page in selection(count, first, last, ceiling):
        check()
        require(len(raw) >= pos + FRAME.size)
        total, number, w, h, orientation, width, height, length = FRAME.unpack_from(raw, pos)
        pos += FRAME.size
        check_source_size(w, h)
        require(total == count and page == number and 1 <= orientation <= 8)
        limit_w, limit_h = (h, w) if orientation >= 5 else (w, h)
        require(0 < width <= min(layout.MAX_SIDE, limit_w)
                and 0 < height <= min(layout.MAX_SIDE, limit_h)
                and _native.fits_scan(width, height, scan_clockwise)
                and abs(width * limit_h - height * limit_w) <= max(limit_w, limit_h)
                and 0 < length <= maximum and pos + length <= len(raw))
        try:
            encoded = raw[pos:pos + length].decode("ascii")
            require(png.validate(encoded) == (width, height))
        except ValueError:
            raise DocumentError() from None
        pos += length
        yield Page(media_type, page, count, w, h, orientation, width, height, encoded)
    require(pos == len(raw))


def render_pages(data, media_type, *, first_page=1, last_page=None, max_pages=MAX_PAGES,
                 deadline, cancelled=lambda: False, scan_clockwise=None):
    """Render an inclusive range, through the last page if omitted, or raise.

    The absolute deadline uses time.monotonic(). max_pages limits the whole
    document. At most eight pages can be returned in a single selection.
    Set scan_clockwise to reserve space for later scan preparation. The
    renderer itself does not apply this additional quarter turn.
    """
    require(type(deadline) in (int, float) and (type(deadline) is int or math.isfinite(deadline))
            and callable(cancelled))
    if deadline <= 0:
        raise TimeoutError("Document rendering stopped")
    stop = min(deadline, time.monotonic() + MAX_SECONDS)

    def check():
        if cancelled() or (remaining := stop - time.monotonic()) <= 0:
            raise TimeoutError("Document rendering stopped")
        return remaining

    check()
    require(type(data) is bytes and 0 < len(data) <= MAX_BYTES
            and type(media_type) is str and media_type in FORMATS)
    require(type(max_pages) is int and 1 <= max_pages <= 2**31 - 1)
    require(scan_clockwise is None or (type(scan_clockwise) is int
                                      and scan_clockwise in (0, 90, 180, 270)))
    if (type(first_page) is not int or first_page < 1
            or (last_page is not None and (type(last_page) is not int or last_page < first_page))):
        raise DocumentError("page_out_of_range")
    if first_page > MAX_PAGES or (last_page is not None and last_page > MAX_PAGES):
        raise DocumentError("page_out_of_range")
    if last_page is not None and last_page - first_page >= MAX_SELECTED:
        raise DocumentError("page_limit")
    while not _SLOTS.acquire(timeout=min(0.02, check())):
        pass
    try:
        check()
        args = (data, first_page, last_page, min(max_pages, MAX_PAGES), check, scan_clockwise)
        if media_type == "application/pdf":
            pages = tuple(Page(media_type, n, count, w, h, 1, w, h, image, dpi, turn, crop)
                          for n, count, w, h, image, dpi, turn, crop in _pdf.render(*args))
        else:
            pages = tuple(_images(data, media_type, *args[1:]))
        check()
        return pages
    finally:
        _SLOTS.release()


def render_page(data, media_type, *, page=1, max_pages=MAX_PAGES,
                deadline, cancelled=lambda: False, scan_clockwise=None):
    """Select a single one-based source page, subject to the document ceiling."""
    return render_pages(data, media_type, first_page=page, last_page=page,
                        max_pages=max_pages, deadline=deadline, cancelled=cancelled,
                        scan_clockwise=scan_clockwise)[0]
