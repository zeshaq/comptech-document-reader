"""Build the synthetic review HTML with no network, external assets or providers."""
import base64
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import socket
import unittest
from unittest.mock import patch

from reader import png
from ui import review


class Bundle(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.external = []
        self.scripts = []
        self.labels = set()
        self.css = ""
        self.policy = ""
        self.tag = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tag = tag
        attrs = dict(attrs)
        self.label = "data-ui" in attrs
        self.labels.update(attrs[k] for k in ("data-name", "data-hint") if k in attrs)
        if tag == "script":
            self.scripts.append("")
        elif tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]
        for key, value in attrs.items():
            if key.startswith("on") or (key in ("href", "src", "action") and not value.startswith("#")):
                self.external.append((key, value))

    def handle_endtag(self, tag):
        self.tag = None
        self.label = False

    def handle_data(self, data):
        if self.tag == "script":
            self.scripts[-1] += data
        elif self.tag == "style":
            self.css += data
        elif self.tag and self.label:
            self.labels.add(data)


def sample():
    """A duplicate word, two image grids, a merged cell and an absent value."""
    title = {"en": "Invoice", "bn": "চালান"}
    check = dict(line_index=0, word_index=1, status="differs", indices=[2], change="script",
                 observed=dict(ascii="007", script="ASCII"),
                 candidate=dict(text="00৭", ascii="007", script="Mixed"))
    word = dict(text="007", script="Latin", score=.9991, check=check,
                box=[50, 8, 90, 30], source_box=[8, 10, 30, 50])
    first = dict(word, check=None, box=[10, 8, 45, 30], source_box=[8, 55, 30, 90])
    line = dict(text="007   ০০৭", words=[first, word], score=0,
                box=[5, 6, 95, 35], source_box=[6, 5, 35, 95])
    field = dict(id="code", label=title, kind="id", status="observed", score=None, text="007",
                 normalized="007", refs=[[0, 1]], box=word["box"], source_box=word["source_box"],
                 issues=["digit_difference"])
    missing = dict(field, id="absent", status="missing", text="", normalized=None,
                   refs=[], issues=["missing"], box=None, source_box=None)
    cells = [dict(field, id="c1", row=0, column=0, row_span=1, column_span=2)]
    for i in range(2):
        cells.append(dict(missing, id=f"empty-{i}", row=1, column=i, row_span=1, column_span=1,
                          status="empty", issues=[], box=[i*50, 40, (i+1)*50, 50],
                          source_box=[40, 50*(1-i), 50, 100-i*50]))
    table = dict(id="items", label=title, box=[0, 0, 100, 50], source_box=[0, 0, 50, 100],
                 rows=2, columns=2, cells=cells)
    issue = dict(code="digit_difference", label=dict(en="Digit difference", bn="অঙ্কে অমিল"),
                 refs=[[0, 1]], field_id="code", cell_id=None, box=word["box"], source_box=word["source_box"])
    source = dict(width=50, height=100, copy_version="stored-v1", image_base64=png.encode(50, 100, bytes(5000)))
    page = dict(id="test", number=1, width=100, height=50, copy_version="contrast-v1",
                image_base64=png.encode(100, 50, b"\xff" * 5000), source=source,
                lines=[line], fields=[field, missing], tables=[table], issues=[issue],
                model="scripted-ocr", model_version="fake-1", reader_version="lab-5", call_id="first",
                usage=dict(prompt_tokens=10, completion_tokens=4, total_tokens=14))
    return dict(version="review-v1", documents=[dict(id="test", title=title, format="TIFF", pages=[page])],
                metrics=dict(pages=7, exact_pages=6, words=123, exact_words=122,
                             numeric_errors=1, silent_numeric_errors=0))


class ReviewTests(unittest.TestCase):
    def test_deterministic_and_offline(self):
        pack = sample()
        old = deepcopy(pack)
        with patch.object(socket.socket, "connect", side_effect=AssertionError("Network attempt")):
            html = review.render(pack)
            self.assertEqual(html, review.render(pack))
        self.assertEqual(old, pack)
        bundle = Bundle(html)
        self.assertEqual(len(bundle.scripts), 2)
        self.assertEqual(json.loads(bundle.scripts[0]), pack)
        self.assertEqual(bundle.external, [])
        for rule in ("default-src 'none'", "connect-src 'none'", "base-uri 'none'",
                     "img-src data:", "form-action 'none'"):
            self.assertIn(rule, bundle.policy)
        for kind, text in (("script", bundle.scripts[1]), ("style", bundle.css)):
            digest = base64.b64encode(sha256(text.encode()).digest()).decode()
            self.assertIn(kind + "-src 'sha256-" + digest + "'", bundle.policy)
        self.assertNotIn("unsafe-", bundle.policy)
        for action in ("innerHTML", "localStorage", "sessionStorage", "fetch(", "XMLHttpRequest",
                       "WebSocket", "indexedDB", "document.cookie", "sendBeacon", "eval("):
            self.assertNotIn(action, bundle.scripts[1])

    def test_inert_json_preserves_literal_readings_and_labels(self):
        pack = sample()
        value = '</script><script>bad()</script><!-- {{STYLE}} ক\u09bf  ০০৪৭২'
        doc = pack["documents"][0]
        doc["title"]["bn"] = value
        doc["pages"][0]["lines"][0]["text"] = value
        doc["pages"][0]["lines"][0]["words"][0].update(text=value, script="Mixed")
        first = doc["pages"][0]["lines"][0]["words"][0]
        extra = dict(doc["pages"][0]["fields"][0], id="notes", text=value, normalized=value,
                     kind="text", issues=[], box=first["box"], source_box=first["source_box"],
                     refs=[[0, 0]])
        doc["pages"][0]["fields"].append(extra)
        del pack["metrics"]
        bundle = Bundle(review.render(pack))
        self.assertEqual(len(bundle.scripts), 2)
        self.assertNotIn("<", bundle.scripts[0])
        self.assertEqual(json.loads(bundle.scripts[0]), pack)
        self.assertNotIn(value, bundle.scripts[1])

    def test_reject_stale_but_existing_occurrences_and_contradictory_values(self):
        pack = sample()
        page = pack["documents"][0]["pages"][0]
        field, issue = page["fields"][0], page["issues"][0]
        cell, empty = page["tables"][0]["cells"][:2]
        other = page["lines"][0]["words"][0]
        for item, changes in (
                (field, dict(refs=[[0, 0]])), (field, dict(source_box=other["source_box"])),
                (field, dict(text="008", normalized="008")), (field, dict(normalized="0007")),
                (issue, dict(refs=[[0, 0]], box=other["box"], source_box=other["source_box"])),
                (issue, dict(field_id="absent")), (issue, dict(cell_id=cell["id"])),
                (cell, dict(refs=[[0, 0]])), (empty, dict(text="42", normalized="42")),
                (empty, dict(normalized="42")), (empty, dict(status="observed"))):
            with self.subTest(item=item.get("id"), changes=changes), patch.dict(item, changes):
                with self.assertRaises(ValueError):
                    review.render(pack)

    def test_bilingual_labels(self):
        bundle = Bundle(review.render(sample()))
        catalog = review._translations()
        script = review._read("review.js")
        labels = bundle.labels | set(re.findall(r'\bt\("([^"]+)"', script))
        issues = script.split("const otherIssues = {", 1)[1].split("};", 1)[0]
        labels.update(re.findall(r':"([^"]+)"', issues))
        self.assertGreater(len(labels), 75)
        self.assertEqual(labels - catalog.keys(), set())
        for key in labels:
            self.assertRegex(catalog[key], r"[\u0980-\u09ff]")
        for bad in ('{"x":"a","x":"b"}', '{"x":true}', '{"{0}":"{1}"}', '{"y":"  "}'):
            with patch.object(review, "_read", return_value=bad), self.assertRaises(ValueError):
                review._translations()

    def test_reject_extra_metadata_and_bad_binding(self):
        pack = sample()
        doc = pack["documents"][0]
        page = doc["pages"][0]
        for obj, key, value in [
            (pack, "version", "review-v0"), (pack, "documents", []),
            (pack, "documents", [doc, doc]), (doc, "pages", [page, page]),
            (doc, "title", {"en": "Missing"}), (page, "reference", "secret"),
            (page, "width", 99), (page["source"], "width", 100), (page, "image_base64", "url"),
            (page, "image_base64", page["image_base64"][:-4]), (page, "number", True),
            (page["usage"], "total_tokens", 20), (page["lines"][0], "score", float("nan")),
            (page["lines"][0]["words"][0], "score", True),
            (page["lines"][0]["words"][0], "box", [10, 6, 98, 30]),
            (page["lines"][0]["words"][0], "source_box", [8, 55, 30, 99]),
            (pack["metrics"], "silent_numeric_errors", 2),
        ]:
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                review.render(pack)

    def test_reject_unknown_occurrences_stale_candidates_and_holes(self):
        pack = sample()
        page = pack["documents"][0]["pages"][0]
        field, table = page["fields"][0], page["tables"][0]
        item = page["issues"][0]
        check = page["lines"][0]["words"][1]["check"]
        cell = table["cells"][0]
        for obj, key, value in [
            (field, "refs", [[0, 2]]), (field, "refs", [[True, 0]]), (field, "refs", [[0, 1], [0, 1]]),
            (field, "score", .99), (field, "normalized", 7), (item, "cell_id", "code"),
            (item, "field_id", "other"), (check, "word_index", 0), (check, "indices", [1]),
            (check, "indices", [2.0]), (check, "change", "value"), (check["observed"], "ascii", "7"),
            (check["candidate"], "text", "007"), (cell, "row_span", 2), (cell, "column_span", 1),
            (cell, "row", False), (cell, "id", "empty-0"), (table, "columns", 3),
            (table, "cells", [cell]), (table, "rows", 10**9), (table, "box", [0, 0, 98, 50])
        ]:
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                review.render(pack)
