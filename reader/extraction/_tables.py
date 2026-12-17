"""Relate isolated grids to declared searches and positioned words."""
from dataclasses import dataclass

from . import _grid
from ._normalize import KINDS
from ._page import contains, identifier, intersects, require


@dataclass(frozen=True)
class Table:
    id: str
    area: tuple
    kinds: tuple = ()
    header_rows: int = 0


def settings(page, items):
    require(type(items) is list and len(items) <= _grid.MAX_TABLES)
    rules = []
    for item in items:
        require(type(item) is dict and identifier(item.get("id"))
                and item.keys() <= {"id", "bounds", "kinds", "header_rows"})
        area = page.bounds(item.get("bounds"))
        kinds = item.get("kinds", [])
        require(type(kinds) is list and len(kinds) <= _grid.MAX_COLUMNS
                and all(k in KINDS for k in kinds))
        header = item.get("header_rows", 1 if kinds else 0)
        require(type(header) is int and 0 <= header <= _grid.MAX_ROWS)
        require(all(previous.id != item["id"] for previous in rules))
        rules.append(Table(item["id"], area, tuple(kinds), header))
    return rules


def _assign(page, grid, rule):
    # Only a fully contained word goes into a cell. A crossing stays at
    # table level and makes every intersected cell ambiguous, even if empty.
    groups = [[] for _ in grid.cells]
    crossing = set()
    lost = []
    for word in page.words:
        if not intersects(grid.bounds, word.bounds):
            continue
        page.check()
        hits = [j for j, cell in enumerate(grid.cells) if intersects(cell[-1], word.bounds)]
        if len(hits) == 1 and contains(grid.cells[hits[0]][-1], word.bounds):
            groups[hits[0]].append(word)
        else:
            crossing.update(hits)
            lost.append(page.evidence(word))
    cells = []
    for j, (row, column, row_span, column_span, bounds) in enumerate(grid.cells):
        kinds = set(rule.kinds[column:column + column_span])
        kind = kinds.pop() if row >= rule.header_rows and len(kinds) == 1 else "text"
        issues = ["crossing"] if j in crossing else []
        cell = page.value(kind, bounds, groups[j], issues)
        cell.update(row=row, column=column, row_span=row_span, column_span=column_span)
        cells.append(cell)
    return dict(id=rule.id, box=page.box(grid.bounds), rows=grid.rows, columns=grid.columns,
                cells=cells, issues=["crossing"] if lost else [], unassigned_words=lost)


def extract(page, rules):
    if rules == []:
        return [], [], []
    grids = _grid.detect(page)
    excluded = [g.bounds for g in grids]
    warnings = []
    if rules is None:
        warnings = [g.issue for g in grids if g.issue]
        valid = [g for g in grids if not g.issue]
        tables = [_assign(page, grid, Table(f"table-{i}", grid.bounds))
                  for i, grid in enumerate(valid, 1)]
        return tables, excluded, list(dict.fromkeys(warnings))

    matches = [[i for i, grid in enumerate(grids) if intersects(rule.area, grid.bounds)]
               for rule in rules]
    tables = []
    for rule, ids in zip(rules, matches):
        area = None
        if not ids:
            issue = "missing_table"
        elif len(ids) != 1 or sum(ids[0] in other for other in matches) != 1:
            issue = "ambiguous_table"
        else:
            grid = grids[ids[0]]
            area = grid.bounds
            if not contains(rule.area, area):
                issue = "crossing"
            elif grid.issue:
                issue = grid.issue
            elif (rule.kinds and len(rule.kinds) != grid.columns) or rule.header_rows > grid.rows:
                issue = "shape_mismatch"
            else:
                tables.append(_assign(page, grid, rule))
                continue
        tables.append(dict(id=rule.id, box=page.box(area), rows=0, columns=0,
                           cells=[], issues=[issue], unassigned_words=[]))
    return tables, excluded, warnings
