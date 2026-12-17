"""From in-memory source to one audit and review bundle, with no external calls."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json

from bench.pilot import evaluate, roster_digest
from reader import amounts, png
from reader.observations import review_page
from . import audit
from .binding import bind, subset
from .samples import documents
from .script import reference, scripted, source
from .transport import laboratory, require
from .view import project


@dataclass
class Bundle:
    roster: dict
    run: dict
    report: dict
    evidence: dict
    structure: dict
    review: dict | None


def _read(doc, index, frame, response, grid, check_amounts):
    """Inspect only completed evidence, form settings, and actual copy pixels."""
    paper = doc.pages[index]
    observed = review_page(response, *png.decode(grid.copy["image_base64"]),
                           template=paper.template(), settings=paper.settings, check_amounts=check_amounts)
    key = f"{doc.id}-{index+1}"
    view = project(key, response, observed, paper.labels, grid)
    lines = [dict(text=line["text"], box=line["source_box"],
                  words=[dict(text=w["text"], box=w["source_box"]) for w in line["words"]])
             for line in view["lines"]]
    # Use exactly the projected areas, including any opted-in full field
    # or cell. No additional enlargement at scoring time. Keep the raw OCR.
    flags = dict.fromkeys(tuple(x["source_box"]) for x in view["issues"] if x["source_box"])
    result = dict(id=key, sha256=frame["sha256"], status="ok", page_flag=False,
                  flags=list(map(list, flags)), lines=lines)
    return result, observed, view


def _mapped(obj, grid):
    """Enrich the JSON export. Include outlines with no words, and label anchors."""
    if type(obj) is list:
        return [_mapped(v, grid) for v in obj]
    if type(obj) is not dict:
        return obj
    row = {k: _mapped(v, grid) for k, v in obj.items()}
    if "box" in row:
        bounds = grid.positions(row["box"])["source_box"]
        row["source_box"] = None if bounds is None else dict(
            page=grid.copy["page"], copy_version=grid.original["copy_version"],
            document_version=grid.original["document_version"], coordinates="pixels-top-left",
            bounds=bounds)
    return row


def _evidence(key, frame, exchange, grid, paper, observed):
    row = dict(id=key, sha256=frame["sha256"], request=exchange.request,
               metadata=exchange.metadata, http_status=exchange.status, response=exchange.response)
    if grid is not None:
        row.update(source=grid.original, template=paper.template(), settings=paper.settings,
                   observations=_mapped(observed, grid))
    return row


def _failure(key, frame, page):
    code = page["error"]["code"]
    status = {"timeout": "timeout", "invalid_reply": "rejected", "gateway_refused": "rejected",
              "invalid_document": "unsupported", "page_limit": "overflow"}.get(code, "failed")
    return dict(id=key, sha256=frame["sha256"], status=status, page_flag=True, flags=[], lines=[])


def _revision(rows, check_amounts):
    """Pin exactly the observations and flags evaluated, independent of receipt nonces."""
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    method = amounts.METHOD if check_amounts else "scripted-v1"
    return method + "-" + sha256(encoded).hexdigest()


def _structure(assessments, layout_metrics):
    checks = {key: audit.inspect(paper, observed, page) for key, paper, observed, page in assessments}
    require(len(checks) == len(assessments))
    combined = Counter()
    for row in checks.values():
        combined.update(row)
    structure = dict(version="layout-audit-v1", total=dict(combined), pages=checks)
    if layout_metrics:
        structure["metrics"] = audit.metrics(assessments)
    return structure


def build(*, faults=True, actions=None, layout_metrics=True, check_amounts=False):
    """Run six new pages. Tests may explicitly refuse or corrupt a peer response."""
    require(type(layout_metrics) is bool and type(check_amounts) is bool)
    actions = {} if actions is None else dict(actions)
    # Freeze all labels in source coordinates before any observation.
    sources = list(documents())
    frames = {(d.id, i): source(d, i) for d in sources for i in range(len(d.pages))}
    roster = dict(version="pilot-v1", pages=[reference(d, i, frames[d.id, i])
                                            for d in sources for i in range(len(d.pages))])
    digest = roster_digest(roster)
    views, results, records, assessments = [], [], [], []
    receipts, calls = set(), set()
    with laboratory() as read:
        for doc in sources:
            view = dict(id=doc.id, title=doc.title, format=doc.media.split("/")[1].upper(), pages=[])
            views.append(view)
            for i, paper in enumerate(doc.pages):
                key = f"{doc.id}-{i+1}"
                frame = frames[doc.id, i]
                exchange = read(doc, i, frame, scripted(paper, faults=faults),
                                action=actions.pop(key, "read"))
                page = exchange.response
                grid = bind(doc, i, frame, exchange)
                require(page["call_id"] not in calls)
                calls.add(page["call_id"])
                if "gateway_call_id" in page:
                    require(page["gateway_call_id"] not in receipts)
                    receipts.add(page["gateway_call_id"])
                if grid is not None:
                    row, observed, display = _read(doc, i, frame, page, grid, check_amounts)
                    view["pages"].append(display)
                else:
                    row, observed = _failure(key, frame, page), None
                results.append(row)
                records.append(_evidence(key, frame, exchange, grid, paper, observed))
                assessments.append((key, paper, observed, page))
    require(not actions and digest == roster_digest(roster))
    run = dict(version="pilot-v1", roster_sha256=digest, revision=_revision(results, check_amounts), pages=results)
    report = evaluate(roster, run)
    counts = report["total"]
    structure = _structure(assessments, layout_metrics)
    evidence = dict(version="review-trial-v1", synthetic=True, pages=records)
    pack = None
    if not counts["failed_pages"]:
        metrics = subset(counts, "pages", "exact_pages", "words", "exact_words",
                         "numeric_errors", "silent_numeric_errors")
        pack = dict(version="review-v1", documents=views, metrics=metrics)
        if check_amounts:
            pack["amount_method"] = amounts.METHOD
    return Bundle(roster, run, report, evidence, structure, pack)
