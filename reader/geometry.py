"""Reversible integer column shifts after an explicit quarter turn."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field

from . import layout, png


class ScanLimit(ValueError):
    """Reject the whole plan when a raster, region or crop limit is exceeded."""


def check_size(width, height):
    if not all(type(d) is int and d > 0 for d in (width, height)):
        raise ValueError("Invalid dimensions")
    if max(width, height) > layout.MAX_SIDE or width*height > png.MAX_PIXELS:
        raise ScanLimit("raster")


def max_rise(width):
    """Maximum correction of seven vertical pixels per hundred horizontal."""
    return (width-1)*7//100


def upright(width, height, pixels, clockwise):
    check_size(width, height)
    if type(pixels) is not bytes or len(pixels) != width*height:
        raise ValueError("Invalid raster")
    if type(clockwise) is not int or clockwise not in (0, 90, 180, 270):
        raise ValueError("Invalid quarter turn")
    if clockwise == 180:
        pixels = pixels[::-1]
    elif clockwise in (90, 270):
        pixels = b"".join(pixels[x::width][::-1] for x in range(width))
        if clockwise == 270:
            pixels = pixels[::-1]
        width, height = height, width
    return width, height, pixels


@dataclass(frozen=True)
class ScanMap:
    """Width and height are upright dimensions before adding padding."""
    width: int
    height: int
    clockwise: int
    rise: int
    shifts: tuple[int, ...] = field(init=False, repr=False)
    _ordered: tuple[int, ...] = field(init=False, repr=False)

    def __post_init__(self):
        check_size(self.width, self.height)
        if type(self.clockwise) is not int or self.clockwise not in (0, 90, 180, 270):
            raise ValueError("Invalid quarter turn")
        if type(self.rise) is not int or abs(self.rise) > max_rise(self.width):
            raise ValueError("Invalid rise")
        check_size(self.width, self.padded_height)
        # Half steps round away from zero. All actual shifts are nonnegative.
        distance = max(self.width-1, 1)
        shifts = tuple((x*abs(self.rise) + distance//2)//distance for x in range(self.width))
        if self.rise < 0:
            shifts = tuple(abs(self.rise)-s for s in shifts)
        object.__setattr__(self, "shifts", shifts)
        object.__setattr__(self, "_ordered", shifts if self.rise >= 0 else shifts[::-1])

    @property
    def padded_height(self):
        return self.height + abs(self.rise)

    def apply(self, pixels, fill=255):
        """Move the upright raster onto a larger canvas without resampling."""
        if type(pixels) is not bytes or len(pixels) != self.width*self.height:
            raise ValueError("Invalid upright raster")
        if type(fill) is not int or not 0 <= fill <= 255:
            raise ValueError("Invalid padding")
        if not self.rise:
            return pixels
        w = self.width
        target = bytearray([fill]) * (w*self.padded_height)
        for x, shift in enumerate(self.shifts):
            start = x + w*shift
            target[start:start+len(pixels):w] = pixels[x::w]
        return bytes(target)

    def original(self, bounds):
        """Tight source envelope of non-padding pixels in a copy rectangle."""
        if (type(bounds) not in (tuple, list) or len(bounds) != 4
                or not all(type(v) is int for v in bounds)):
            raise ValueError("Invalid copy bounds")
        left, top, right, bottom = bounds
        if not (0 <= left < right <= self.width and 0 <= top < bottom <= self.padded_height):
            raise ValueError("Invalid copy bounds")
        # The columns intersecting real pixels satisfy top-height < shift
        # < bottom. Shifts are monotone, so both extremes are at the ends.
        if self.rise < 0:
            left, right = self.width-right, self.width-left
        left = bisect_right(self._ordered, top-self.height, left, right)
        right = bisect_left(self._ordered, bottom, left, right)
        if left == right:
            raise ValueError("Only padding")
        top = max(0, top-self._ordered[right-1])
        bottom = min(self.height, bottom-self._ordered[left])
        if self.rise < 0:
            left, right = self.width-right, self.width-left
        return layout.original_bounds([left, top, right, bottom],
                                      self.width, self.height, self.clockwise)
