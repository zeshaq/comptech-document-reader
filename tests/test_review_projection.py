"""Project real field and table observations with no image add-ons or server."""
from copy import deepcopy
import unittest

from reader import engine, png
from reader.observations import review_page
from trials.review.binding import Frame
from trials.review.view import project
from ui.review import render

LABELS = dict(a=dict(en="Code", bn="কোড"), b=dict(en="Credits", bn="জমা"), c=dict(en="Debits", bn="খরচ"))


def preview(lines, field=None, tables=None, settings=None, *, amounts=False):
    w, h = 240, 144
    pixels = bytearray(b"\xff" * w * h)
    page = dict(page=1, copy_version="proof", lines=[], model="scripted", model_version="test",
                reader_version="test", call_id="synthetic", usage=dict(prompt_tokens=0, completion_tokens=0,
                                                                      total_tokens=0))
    for i, row in enumerate(lines):
        y = 10 + i*35
        words = []
        for text, l, r in row:
            for k in range(y, y+10):
                pixels[k*w+l:k*w+r] = bytes(r-l)
            words.append(dict(text=text, script="Latin", bounds=[l, y, r, y+10], confidence=.888))
        line = dict(text=" ".join(x["text"] for x in words), confidence=.999, script="Latin",
                    words=words, bounds=[0, y, w, y+10])
        engine.evidence(line, w, h, "proof", line=True)
        page["lines"].append(line)
    pixels = bytes(pixels)
    grid = dict(page=1, copy_version="proof", width=w, height=h, clockwise=0, image_base64=png.encode(w, h, pixels))
    template = dict(version="form", fields=[dict(id="a", **field)] if field else [], tables=tables or [])
    observed = review_page(page, w, h, pixels, settings=settings, template=template, check_amounts=amounts)
    view = project("sample", page, observed, LABELS, Frame(grid, grid, None))
    doc = dict(id="form", title=LABELS["a"], format="PNG", pages=[view])
    pack = dict(version="review-v1", documents=[doc])
    if amounts:
        pack["amount_method"] = observed["amount_checks"]["method"]
    render(pack)
    return pack, view, observed


class ProjectionTests(unittest.TestCase):
    def test_label_links_are_distinct_from_values(self):
        field = dict(kind="id", labels=["ID:"], bounds=[0, 0, 65, 130])
        for text in ("ID:", "ID:007"):
            pack, view, _ = preview([[(text, 15, 50)], [("Other", 15, 50)]], field)
            target = view["fields"][0]
            self.assertEqual(target["refs"], [])
            self.assertEqual(target["anchor_refs"], [[0, 0]])
            issue = view["issues"][0]
            self.assertEqual(issue["refs"], [[0, 0]])
            self.assertEqual(issue["box"], [15, 10, 50, 20])
            unrelated = view["lines"][1]["words"][0]
            issue.update(refs=[[1, 0]], box=unrelated["box"], source_box=unrelated["source_box"])
            with self.assertRaises(ValueError):
                render(pack)
        pack, view, _ = preview([[("ID:", 2, 15), ("123", 25, 50)]], field)
        self.assertEqual(view["fields"][0]["refs"], [[0, 1]])
        for bad in ([[0, 1]], [[1, 0]], [[0, 0], [0, 0]], [[False, 0]]):
            stale = deepcopy(pack)
            stale["documents"][0]["pages"][0]["fields"][0]["anchor_refs"] = bad
            with self.assertRaises(ValueError):
                render(stale)

    def test_fused_label_cannot_point_to_value_or_bare_label(self):
        pack, page, _ = preview([[("ID:007", 10, 60), ("88", 80, 110)], [("ID:", 11, 33), ("55", 78, 108)]],
                                dict(kind="id", labels=["ID:"]))
        issue = next(i for i in page["issues"] if i["code"] == "fused_label")
        self.assertEqual(issue["refs"], [[0, 0]])
        for pair in ([0, 1], [1, 1], [1, 0]):
            word = page["lines"][pair[0]]["words"][pair[1]]
            issue.update(refs=[pair], box=word["box"], source_box=word["source_box"])
            with self.assertRaises(ValueError):
                render(pack)

    def test_clipped_split_keeps_both_reasons_and_visible_bounds(self):
        _, view, observed = preview([[("12", 12, 60), ("34", 75, 128)]],
                                    dict(kind="id", bounds=[0, 5, 100, 25]), settings={"a": {"digits": 4}})
        self.assertTrue({"split", "crossing"} <= {i["code"] for i in observed["issues"]})
        self.assertEqual(view["issues"][0]["code"], "crossing")
        self.assertEqual(view["issues"][0]["refs"], [[0, 0], [0, 1]])
        self.assertEqual(view["issues"][0]["box"], [0, 5, 100, 25])
        self.assertIsNone(view["fields"][0]["normalized"])

    def test_unresolved_searches_have_distinct_bilingual_titles_and_no_cells(self):
        _, view, observed = preview([[("x", 120, 130)]], tables=[
            dict(id="b", bounds=[5, 5, 95, 140]), dict(id="c", bounds=[140, 5, 225, 140])])
        self.assertEqual([i["table_id"] for i in observed["issues"]], ["b", "c"])
        self.assertEqual(view["tables"], [])
        self.assertEqual(len(view["issues"]), 2)
        for key, issue in zip(("b", "c"), view["issues"]):
            self.assertIsNone(issue["box"])
            self.assertIn("Table not found", issue["label"]["en"])
            self.assertIn(LABELS[key]["bn"], issue["label"]["bn"])

    def test_bilingual_reasons_for_unsupported_values(self):
        for kind, text, code in (("amount", "3.005", "invalid_amount"), ("number", "1,05", "invalid_number"),
                                 ("date", "01/02/2026", "ambiguous_date"), ("date", "!", "invalid_date")):
            _, view, _ = preview([[(text, 25, 60)]], dict(kind=kind, bounds=[0, 5, 100, 25]))
            title = next(i["label"] for i in view["issues"] if i["code"] == code)
            self.assertNotIn("evidence", title["en"])
            self.assertRegex(title["bn"], r"[\u0980-\u09ff]")
