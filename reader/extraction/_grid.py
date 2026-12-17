"""Discover isolated, solid, axis-aligned rules on the greyscale copy."""
from collections import deque
from dataclasses import dataclass
from itertools import pairwise
import re

from ._page import intersects, require

MAX_TABLES = 16
MAX_ROWS = 64
MAX_COLUMNS = 32
MAX_CELLS = 1024
_PITCH = 24
_THICKNESS = 4
_SEED = re.compile(b"\x01{48,}")
_STROKE = re.compile(b"\x02{20,}")
_CLEAR = bytes.maketrans(b"\x02", b"\x00")


@dataclass
class Grid:
    bounds: tuple
    rows: int = 0
    columns: int = 0
    cells: tuple = ()
    issue: str | None = None


def _components(page):
    # Pad all sides. Only visit connected ink with a run long enough for
    # two columns. A Bangla headline inside a cell stays off the grid.
    stride = page.width + 2
    work = bytearray(stride * (page.height + 2))
    for y in range(page.height):
        start = (y + 1)*stride + 1
        work[start:start+page.width] = page.ink[y*page.width:(y+1)*page.width]
    budget = 4 * page.width * page.height
    for seed in _SEED.finditer(work):
        page.check()
        origin = seed.start()
        work[origin] = 2
        queue = deque([origin])
        top, left = divmod(origin, stride)
        right, bottom = left, top
        count = 0
        while queue:
            index = queue.popleft()
            y, x = divmod(index, stride)
            left, top = min(left, x), min(top, y)
            right, bottom = max(right, x), max(bottom, y)
            for neighbor in (index-1, index+1, index-stride, index+stride):
                if work[neighbor] == 1:
                    work[neighbor] = 2
                    queue.append(neighbor)
            count += 1
            if count % 4096 == 0:
                page.check()
        width, height = right - left + 1, bottom - top + 1
        budget -= width * height
        require(budget >= 0)
        rows = []
        for y in range(top, bottom + 1):
            start = y * stride + left
            row = work[start:start+width]
            rows.append(row)
            work[start:start+width] = row.translate(_CLEAR)
        if min(width, height) >= 2 * _PITCH:
            yield (left - 1, top - 1, right, bottom), b"".join(rows)


def _bands(lines):
    mask = bytes(bool(_STROKE.search(line)) for line in lines)
    return [m.span() for m in re.finditer(b"\1+", mask)]


class _Irregular(Exception):
    pass


def _expect(condition):
    if not condition:
        raise _Irregular


def _check_axis(bands, length):
    _expect(bands[0][0] == 0 and bands[-1][1] == length)
    _expect(all(b-a <= _THICKNESS for a, b in bands))
    _expect(all(b[0] - a[0] >= _PITCH for a, b in pairwise(bands)))


def _fragment(page, bounds):
    """A detached stroke wholly inside a missing wall could be a broken rule.

    Ignore ink crossing that strip into the cell interior. This decision is
    based only on pixels, so dropping a word never changes the subdivision.
    """
    left, top, right, bottom = bounds
    if not page.has_ink(page.ink, bounds):
        return False
    length, thickness = right-left, bottom-top
    along, across = 1, page.width
    if length < thickness:
        length, thickness = thickness, length
        along, across = across, along
        _expect(left > 0 and right < page.width)
    else:
        _expect(top > 0 and bottom < page.height)
    start = top * page.width + left
    active = touches = False
    for p in range(start, start + length * along, along):
        end = p + thickness * across
        if any(page.ink[p:end:across]):
            active = True
            touches |= bool(page.ink[p-across] or page.ink[end])
        else:
            if active and not touches:
                return True
            active = touches = False
    return active and not touches


def _edges(page, area, component, xs, ys):
    x0, y0, right, _ = area
    width = right - x0

    def count(left, top, right, bottom):
        return sum(component.count(b"\2", y*width+left, y*width+right)
                   for y in range(top, bottom))

    def edge(left, top, right, bottom):
        ink = count(left, top, right, bottom)
        if ink:
            _expect(ink == (right-left) * (bottom-top))
        else:
            bounds = x0+left, y0+top, x0+right, y0+bottom
            _expect(not _fragment(page, bounds))
        return bool(ink)

    horizontal = [[edge(a[1], y, b[0], bottom) for a, b in pairwise(xs)]
                  for y, bottom in ys]
    vertical = [[edge(x, a[1], right, b[0]) for x, right in xs]
                for a, b in pairwise(ys)]
    _expect(all(horizontal[0]) and all(horizontal[-1]))
    _expect(all(row[0] and row[-1] for row in vertical))
    for i, (y, bottom) in enumerate(ys):
        page.check()
        for j, (x, right) in enumerate(xs):
            incident = ((j and horizontal[i][j-1]) or (j < len(xs)-1 and horizontal[i][j])
                        or (i and vertical[i-1][j]) or (i < len(ys)-1 and vertical[i][j]))
            junction = (right-x)*(bottom-y) if incident else 0
            _expect(count(x, y, right, bottom) == junction)
            if i < len(ys)-1 and j < len(xs)-1:
                # Ink attached to a rule but protruding into a cell can be
                # text touching the border or the stub of a failed divider.
                _expect(not count(right, bottom, xs[j+1][0], ys[i+1][0]))
    return horizontal, vertical


def _cells(area, xs, ys, horizontal, vertical):
    """Join across absent walls and require a rectangle with no internal slit."""
    x, y = area[:2]
    seen = set()
    for row in range(len(ys) - 1):
        for col in range(len(xs) - 1):
            if (row, col) in seen:
                continue
            group = set()
            pending = [(row, col)]
            while pending:
                i, j = pending.pop()
                if (i, j) in group:
                    continue
                group.add((i, j))
                if not horizontal[i][j]:
                    pending.append((i-1, j))
                if not horizontal[i+1][j]:
                    pending.append((i+1, j))
                if not vertical[i][j]:
                    pending.append((i, j-1))
                if not vertical[i][j+1]:
                    pending.append((i, j+1))
            seen.update(group)
            bottom = max(i for i, j in group) + 1
            right = max(j for i, j in group) + 1
            _expect(len(group) == (bottom - row) * (right - col))
            _expect(all(not any(vertical[i][col+1:right]) for i in range(row, bottom)))
            _expect(all(not any(horizontal[i][col:right]) for i in range(row+1, bottom)))
            bounds = x+xs[col][1], y+ys[row][1], x+xs[right][0], y+ys[bottom][0]
            yield row, col, bottom - row, right - col, bounds


def _grid(page, area, component):
    width, height = area[2] - area[0], area[3] - area[1]
    xs = _bands(component[x::width] for x in range(width))
    ys = _bands(component[y*width:(y+1)*width] for y in range(height))
    if len(xs) < 3 or len(ys) < 3:
        return None
    rows, columns = len(ys) - 1, len(xs) - 1
    require(rows <= MAX_ROWS and columns <= MAX_COLUMNS and rows * columns <= MAX_CELLS)
    try:
        _check_axis(xs, width)
        _check_axis(ys, height)
        walls = _edges(page, area, component, xs, ys)
        return Grid(area, rows, columns, tuple(_cells(area, xs, ys, *walls)))
    except _Irregular:
        return Grid(area, issue="irregular_grid")


def detect(page):
    grids = []
    total = 0
    for area, component in _components(page):
        grid = _grid(page, area, component)
        if grid is not None:
            for prior in grids:
                if intersects(prior.bounds, area):
                    prior.issue = grid.issue = "overlapping_tables"
            grids.append(grid)
            total += grid.rows * grid.columns
            require(len(grids) <= MAX_TABLES and total <= MAX_CELLS)
    return sorted(grids, key=lambda g: (g.bounds[1], g.bounds[0]))
