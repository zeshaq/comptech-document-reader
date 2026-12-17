"""Bind summaries to their exact owners before removing response identifiers."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from reader import amount_shapes, digits
from trials.review.view import _amounts


class AmountLink(unittest.TestCase):
    def setUp(self):
        self.page = dict(page=1, copy_version="v2", lines=[dict(words=[
            dict(text="৳"), dict(text="7"), dict(text="9"), dict(text="9")])])
        self.a = dict(id="first", kind="amount", status="observed", refs=[[0, 0], [0, 1]])
        self.b = dict(id="net.0.1", kind="number", status="observed", refs=[[0, 3]])
        self.fields = [self.a, dict(self.a, id="absent", status="missing")]
        self.tables = [dict(cells=[dict(self.a, id="code", kind="id"), self.b])]
        self.first = dict(field_id="first", cell_id=None, line_index=0, word_index=1, status="agrees")
        self.last = dict(field_id=None, cell_id="net.0.1", line_index=0, word_index=3,
                         status="differs", candidate="৯")
        self.report = dict(method="printed-amount-v1", page=1, copy_version="v2", items=[self.first, self.last])

    def test_attach_only_to_expected_owners_in_order(self):
        _amounts(self.report, self.fields, self.tables, self.page)
        self.assertEqual(self.a["amount_check"], dict(line_index=0, word_index=1, status="agrees"))
        self.assertEqual(self.b["amount_check"], dict(line_index=0, word_index=3, status="differs", candidate="৯"))
        self.assertNotIn("amount_check", self.fields[1])
        self.assertNotIn("amount_check", self.tables[0]["cells"][0])

    def test_reject_stale_header_incomplete_duplicate_or_unrelated_links(self):
        changes = [dict(method="x"), dict(page=2), dict(page=True), dict(copy_version="v1"),
                   dict(extra=True), dict(items=None), dict(items=[self.first]),
                   dict(items=[self.last, self.first]), dict(items=[self.first, self.first]),
                   dict(items=[self.first, self.last, self.last])]
        for bad in (dict(word_index=0), dict(word_index=True), dict(line_index=False), dict(word_index=3),
                    dict(field_id="absent"), dict(cell_id="code")):
            changes.append(dict(items=[dict(self.first, **bad), self.last]))
        changes.append(dict(items=[self.first, dict(self.last, word_index=2)]))
        for delta in changes:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                _amounts(dict(self.report, **delta), deepcopy(self.fields), deepcopy(self.tables), self.page)

    def test_exact_area_warning_retains_both_raw_comparisons(self):
        from test_review_projection import preview
        with patch.object(digits.shapes, "compare", return_value=("024", None)), \
                patch.object(amount_shapes, "read", return_value=("024", None)):
            pack, view, observed = preview([[("094", 40, 80)]],
                                           dict(kind="number", bounds=[5, 4, 150, 45]), amounts=True)
        self.assertEqual(pack["amount_method"], "printed-amount-v1")
        self.assertEqual([i["code"] for i in observed["issues"]], ["digit_difference", "amount_difference"])
        self.assertEqual([i["code"] for i in view["issues"]], ["amount_difference"])
        self.assertEqual(view["fields"][0]["amount_check"]["candidate"], "024")
        self.assertEqual(view["lines"][0]["words"][0]["check"]["candidate"]["text"], "024")
        self.assertEqual(view["issues"][0]["box"], [5, 4, 150, 45])
        self.assertEqual(view["lines"][0]["words"][0]["text"], "094")
