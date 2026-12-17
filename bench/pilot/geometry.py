"""Exact convex geometry and maximum-cardinality, maximum-IoU pairing."""
from dataclasses import dataclass
from fractions import Fraction
from math import lcm


def require(condition):
    if not condition:
        raise ValueError("Invalid or over-limit pilot input")


@dataclass
class Budget:
    """Shared across pages. Bound even highly overlapping or ambiguous inputs."""
    candidates: int = 64_000_000
    clips: int = 200_000
    assignment: int = 8_000_000
    events: int = 500_000
    positions: int = 2_000_000


def cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def edges(points):
    return zip(points, points[1:] + points[:1])


def area2(points):
    return sum(a[0]*b[1] - a[1]*b[0] for a, b in edges(points))


@dataclass(frozen=True)
class Shape:
    points: tuple
    bounds: tuple
    area: int  # Twice the ordinary area, integral for all input polygons.
    rectangle: bool

    def contains(self, other):
        l, t, r, b = self.bounds
        x, y, u, v = other.bounds
        return (l <= x and t <= y and u <= r and v <= b and
                (self.rectangle or all(cross(a, b, p) >= 0
                                       for a, b in edges(self.points) for p in other.points)))


def shape(box, width, height):
    require(type(box) is list and 3 <= len(box) <= 8)
    if len(box) == 4 and all(type(v) is int for v in box):
        l, t, r, b = box
        require(0 <= l < r <= width and 0 <= t < b <= height)
        return Shape(((l, t), (r, t), (r, b), (l, b)), tuple(box), 2*(r-l)*(b-t), True)
    for p in box:
        require(type(p) is list and len(p) == 2 and type(p[0]) is type(p[1]) is int
                and 0 <= p[0] <= width and 0 <= p[1] <= height)
    points = tuple(map(tuple, box))
    require(len(set(points)) == len(points))
    signed = area2(points)
    if signed < 0:
        points = points[::-1]
    # Testing every vertex against every edge also rejects self-crossing stars.
    require(all(cross(a, b, p) > 0 for a, b in edges(points) for p in points if p not in (a, b)))
    xs, ys = zip(*points)
    bounds = min(xs), min(ys), max(xs), max(ys)
    return Shape(points, bounds, abs(signed), False)


def intersection(a, b):
    """Twice the intersection area. Clip against each inside half-plane."""
    x, y, r, s = a.bounds
    u, v, w, h = b.bounds
    dx, dy = min(r, w)-max(x, u), min(s, h)-max(y, v)
    if min(dx, dy) <= 0:
        return 0
    if a.rectangle and b.rectangle:
        return 2*dx*dy
    points = a.points
    for p, q in edges(b.points):
        result = []
        prev = points[-1]
        start = cross(p, q, prev)
        for curr in points:
            end = cross(p, q, curr)
            if start*end < 0:
                t = Fraction(start, start-end)
                result.append(tuple(x + t*(y-x) for x, y in zip(prev, curr)))
            if end >= 0:
                result.append(curr)
            prev, start = curr, end
        if len(result) < 3:
            return 0
        points = result
    return area2(points)


def intersections(left, right, budget):
    """Sweep bounding boxes, closing right edges before opening touching boxes."""
    events = []
    for side, shapes in enumerate((left, right)):
        for i, item in enumerate(shapes):
            events.append((item.bounds[0], True, side, i))
            events.append((item.bounds[2], False, side, i))
    active = {}, {}
    hits = 0
    for _, opening, side, i in sorted(events):
        if not opening:
            del active[side][i]
            continue
        a = (left, right)[side][i]
        active[side][i] = a
        budget.candidates -= len(active[1-side])
        require(budget.candidates >= 0)
        for j, b in active[1-side].items():
            if a.bounds[1] >= b.bounds[3] or b.bounds[1] >= a.bounds[3]:
                continue
            hits += 1
            require(hits <= 16_384)
            if not (a.rectangle and b.rectangle):
                budget.clips -= 1
                require(budget.clips >= 0)
            area = intersection(a, b)
            if area:
                yield (j, i, area) if side else (i, j, area)


def _hungarian(cost):
    """Minimum cost, one column per row. Strict comparisons retain first ties."""
    n, m = len(cost), len(cost[0])
    u, v = [0]*(n+1), [0]*(m+1)
    owner, parent = [0]*(m+1), [0]*(m+1)
    for i in range(1, n+1):
        owner[0] = i
        seen = [False]*(m+1)
        slack = [None]*(m+1)
        col = 0
        while owner[col]:
            seen[col] = True
            row = owner[col]
            delta = None
            for j in range(1, m+1):
                if seen[j]:
                    continue
                value = cost[row-1][j-1] - u[row] - v[j]
                if slack[j] is None or value < slack[j]:
                    slack[j], parent[j] = value, col
                if delta is None or slack[j] < delta:
                    delta, next_col = slack[j], j
            for j in range(m+1):
                if seen[j]:
                    u[owner[j]] += delta
                    v[j] -= delta
                else:
                    slack[j] -= delta
            col = next_col
        while col:
            owner[col] = owner[parent[col]]
            col = parent[col]
    return [(row-1, j-1) for j, row in enumerate(owner) if j and row]


def _component(rows, cols, weights, budget):
    """Scale exact fractions to bounded integers. Any extra pair beats all IoU gains."""
    if min(len(rows), len(cols)) == 1:
        return [max(((i, j) for i in rows for j in cols), key=weights.get)]
    swap = len(rows) > len(cols)
    if swap:
        rows, cols = cols, rows
    n, m = len(rows), len(cols)
    require(n*n*m <= budget.assignment)

    def key(r, c):
        return (c, r) if swap else (r, c)

    scale = 1
    for r in rows:
        for c in cols:
            ratio = weights.get(key(r, c))
            if ratio:
                scale = lcm(scale, ratio.denominator)
                require(scale.bit_length() <= 4096)
    budget.assignment -= n*n*m*((scale.bit_length()+255)//256)
    require(budget.assignment >= 0)

    def cost(r, c):
        ratio = weights.get(key(r, c))
        if ratio is None:
            return 0
        return -(n+1)*scale - ratio.numerator*(scale//ratio.denominator)

    matrix = [[cost(r, c) for c in cols] for r in rows]
    return [key(rows[i], cols[j]) for i, j in _hungarian(matrix) if matrix[i][j]]


def assignment(weights, budget):
    """Solve disjoint components independently so typical pages need no dense matrix."""
    neighbors = {}, {}
    for i, j in weights:
        neighbors[0].setdefault(i, []).append(j)
        neighbors[1].setdefault(j, []).append(i)
    result = {}
    for root in sorted(neighbors[0]):
        if root not in neighbors[0]:
            continue
        pending = [(0, root)]
        group = [], []
        while pending:
            side, i = pending.pop()
            adjacent = neighbors[side].pop(i, None)
            if adjacent is not None:
                group[side].append(i)
                pending.extend((1-side, j) for j in adjacent)
        result.update(_component(sorted(group[0]), sorted(group[1]), weights, budget))
    return dict(sorted(result.items()))


def match(left, right, budget):
    """Keep looser area contacts separately for split and merge diagnostics only."""
    weights, contacts = {}, set()
    for i, j, area in intersections(left, right, budget):
        a, b = left[i].area, right[j].area
        if 2*area >= min(a, b):
            contacts.add((i, j))
        if 3*area >= a+b:  # IoU >= 1/2
            weights[i, j] = Fraction(area, a+b-area)
    return assignment(weights, budget), contacts
