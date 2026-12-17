"""Direct invented grids. No renderer, recognizer, server or saved results."""
from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from trials.review import audit, run


def example(key="letter-2", tables=("ledger",)):
    """One spanning title, a blank and a printed amount per grid."""
    frame = dict(page=2, copy_version="upright-2", coordinates="pixels-top-left")
    paper = SimpleNamespace(layout="fixture", grids={}, lines=[], tables=[], fields=[])
    page = dict(frame, status="success", lines=[])
    extraction = dict(frame, fields=[], tables=[])

    def box(bounds):
        return dict(frame, bounds=list(bounds))

    for n, name in enumerate(tables):
        y = n * 130
        outer = [0, y, 202, y+102]
        title = [2, y+2, 200, y+50]
        blank = [2, y+52, 100, y+100]
        amount = [102, y+52, 200, y+100]
        cells = [
            dict(row=0, column=0, row_span=1, column_span=2, box=title, text="Balance"),
            dict(row=1, column=0, row_span=1, column_span=1, box=blank, text=""),
            dict(row=1, column=1, row_span=1, column_span=1, box=amount, text="১,০৫০.০০"),
        ]
        paper.grids[name] = dict(rows=2, columns=2, box=outer, cells=cells)
        paper.tables.append(dict(id=name, kinds=["text", "amount"], header_rows=1))
        values = []
        for i, (printed, normalized) in enumerate(zip(cells, ("Balance", None, "1050.00"))):
            text = printed["text"]
            words = []
            if text:
                bounds = [8, y+8, 66, y+23] if i == 0 else [120, y+65, 180, y+87]
                paper.lines.append(dict(words=[dict(box=bounds, text=text)]))
                raw = dict(text=text, box=box(bounds), confidence=0.57,
                           script="Latin" if i == 0 else "Bengali")
                words.append(dict(deepcopy(raw), line_index=len(page["lines"]), word_index=0,
                                  line_confidence=0.88))
                page["lines"].append(dict(words=[raw], confidence=0.88))
            values.append(dict(printed, box=box(printed["box"]), normalized=normalized,
                               status="observed" if text else "empty", words=words,
                               kind="amount" if i == 2 else "text"))
        extraction["tables"].append(dict(id=name, rows=2, columns=2, box=box(outer), cells=values))
    return key, paper, dict(extraction=extraction), page


def detected(case):
    return case[2]["extraction"]["tables"]


def total(*rows):
    return audit.metrics(rows)["total"]


def inspect(case, fields=None):
    with patch.dict(audit._EXPECTED, {"fixture": fields or {}}):
        return audit.inspect(*case[1:])


class EvidenceTests(unittest.TestCase):
    def test_word_identity_scores_and_indices_in_both_audits(self):
        case = example()
        line = case[3]["lines"][0]
        raw = line["words"][0]
        link = detected(case)[0]["cells"][0]["words"][0]
        line["confidence"] = link["line_confidence"] = 0
        raw["confidence"] = link["confidence"] = 1
        for audit_page in (inspect, total):
            self.assertEqual(audit_page(case)["exact_cells"], 3)
            for item, change in (
                    (link, dict(confidence=True)), (link, dict(confidence=1.0)),
                    (link, dict(line_confidence=False)), (link, dict(line_confidence=0.0)),
                    (link, dict(word_index=False)), (link, dict(line_index=0.0)),
                    (link["box"], dict(bounds=[8.0, 8, 66, 23])),
                    (raw["box"], dict(bounds=[8, 8, 66, 23.0]))):
                with self.subTest(change=change), patch.dict(item, change):
                    row = audit_page(case)
                    self.assertEqual((row["located_cells"], row["exact_cells"]), (3, 2))

    def test_invalid_evidence_even_when_faithfully_copied(self):
        case = example()
        raw = case[3]["lines"][0]["words"][0]
        link = detected(case)[0]["cells"][0]["words"][0]
        for change in (dict(page=99), dict(page=2.0), dict(copy_version="old"),
                       dict(coordinates="mm"), dict(bounds=[8.0, 8, 66, 23])):
            with self.subTest(change=change), patch.dict(raw["box"], change), patch.dict(link["box"], change):
                self.assertEqual((inspect(case)["exact_cells"], total(case)["exact_cells"]), (2, 2))
        for change in (dict(confidence=True), dict(confidence=-0.1), dict(confidence=float("inf")),
                       dict(confidence=None), dict(script="Bengali"), dict(script=None)):
            with self.subTest(change=change), patch.dict(raw, change), patch.dict(link, change):
                self.assertEqual((inspect(case)["exact_cells"], total(case)["exact_cells"]), (2, 2))

    def test_invalid_page_identity_shared_by_every_level(self):
        for key, bad in (("page", True), ("page", 0), ("page", -1), ("copy_version", None),
                         ("copy_version", ""), ("copy_version", "  "), ("copy_version", 1)):
            case = example()
            extraction, page = case[2]["extraction"], case[3]
            table, = detected(case)
            page[key] = extraction[key] = table["box"][key] = bad
            for cell in table["cells"]:
                cell["box"][key] = bad
                for link in cell["words"]:
                    link["box"][key] = bad
                    page["lines"][link["line_index"]]["words"][0]["box"][key] = bad
            for audit_page in (inspect, total):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    audit_page(case)

    def test_unresolved_outlines_and_cell_types_checked_by_both_audits(self):
        case = example()
        table, = detected(case)
        cell = table["cells"][0]
        for item, change in ((cell, dict(row=False)), (cell, dict(column_span=2.0)),
                             (cell["box"], dict(bounds=[2.0, 2, 200, 50])), (table, dict(rows=2.0))):
            for audit_page in (inspect, total):
                with self.subTest(change=change), patch.dict(item, change), self.assertRaises(ValueError):
                    audit_page(case)
        table.update(cells=[], rows=0, columns=0)
        self.assertEqual((inspect(case)["exact_tables"], total(case)["unresolved_tables"]), (0, 1))
        for change in (dict(page=9), dict(copy_version="old"), dict(bounds=[0.0, 0, 202, 102])):
            for audit_page in (inspect, total):
                with self.subTest(change=change), patch.dict(table["box"], change), self.assertRaises(ValueError):
                    audit_page(case)

    def test_field_and_label_must_retain_typed_evidence(self):
        case = example(tables=())
        paper, observed, page = case[1:]
        paper.fields.append(dict(id="applicant", kind="name", labels=["Name"]))
        words = [dict(text="Name:", box=[2, 2, 20, 14]), dict(text="Ava", box=[28, 2, 53, 14])]
        paper.lines.append(dict(words=words))
        raw = [dict(text=w["text"], script="Latin", confidence=1,
                    box=dict(page=2, copy_version="upright-2", coordinates="pixels-top-left",
                             bounds=list(w["box"]))) for w in words]
        page["lines"].append(dict(words=raw, confidence=1))
        anchor, value = [dict(deepcopy(w), line_index=0, word_index=i, line_confidence=1)
                         for i, w in enumerate(raw)]
        field = dict(id="applicant", kind="name", status="observed", text="Ava", normalized="Ava",
                     box=deepcopy(value["box"]), words=[value], anchors=[anchor])
        observed["extraction"]["fields"].append(field)
        expected = {"applicant": (0, 1, 2, None)}
        self.assertEqual(inspect(case, expected)["exact_fields"], 1)
        for i, link in enumerate((anchor, value)):
            for change in (dict(confidence=True), dict(line_confidence=1.0), dict(word_index=bool(i))):
                with self.subTest(i=i, change=change), patch.dict(link, change):
                    self.assertEqual(inspect(case, expected)["exact_fields"], 0)
            with patch.dict(link["box"], page=99), patch.dict(raw[i]["box"], page=99):
                self.assertEqual(inspect(case, expected)["exact_fields"], 0)
        with patch.dict(field["box"], bounds=[20, 2, 53, 14]):
            self.assertEqual(inspect(case, expected)["exact_fields"], 0)
        with patch.dict(field["box"], bounds=[28.0, 2, 53, 14]), self.assertRaises(ValueError):
            inspect(case, expected)


class TableMetricsTests(unittest.TestCase):
    def test_spans_blanks_multiple_tables_and_input_order(self):
        case = example(tables=("incoming", "outgoing"))
        detected(case).reverse()
        for table in detected(case):
            table["cells"].reverse()
        before = deepcopy(case)
        report = audit.metrics([case])
        self.assertEqual(case, before)
        self.assertEqual(report["version"], "table-metrics-v1")
        self.assertEqual(report["total"], report["pages"]["letter-2"])
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))
        t = report["total"]
        for k in ("cells", "detected_cells", "located_cells", "raw_text_cells",
                  "located_text_cells", "exact_cells"):
            self.assertEqual(t[k], 6)
        self.assertEqual((t["tables"], t["detected_tables"], t["exact_tables"]), (2, 2, 2))
        for k, v in t.items():
            if k.endswith(("_precision", "_recall")):
                self.assertEqual(v, 1)
            elif k.startswith(("missing_", "extra_", "unresolved_")):
                self.assertEqual(v, 0)

    def test_damaged_cell_boundary_or_span_does_not_move_the_text(self):
        for change in (dict(column_span=1), dict(row_span=2)):
            case = example()
            detected(case)[0]["cells"][0].update(change)
            self._check_damaged(total(case))
        case = example()
        detected(case)[0]["cells"][2]["box"]["bounds"][0] += 1
        self._check_damaged(total(case))

    def _check_damaged(self, t):
        self.assertEqual((t["table_precision"], t["grid_precision"]), (1, 0))
        self.assertEqual((t["located_cells"], t["missing_cells"], t["extra_cells"]), (2, 1, 1))
        self.assertEqual((t["structure_precision"], t["structure_recall"]), (2/3, 2/3))
        self.assertEqual((t["raw_text_precision"], t["raw_text_recall"]), (1, 1))
        self.assertEqual((t["located_text_cells"], t["exact_cells"]), (2, 2))

    def test_wrong_conversion_kind_or_word_assignment_keeps_structure_and_text(self):
        for change in ("conversion", "kind", "line", "score"):
            with self.subTest(change=change):
                case = example()
                value = detected(case)[0]["cells"][2]
                if change == "conversion":
                    value["normalized"] = "1500.00"
                elif change == "kind":
                    value["kind"] = "number"
                elif change == "line":
                    value["words"][0]["line_index"] = 0
                else:
                    value["words"][0]["confidence"] = 0.99
                t = total(case)
                self.assertEqual((t["grid_recall"], t["structure_recall"], t["located_text_recall"]),
                                 (1, 1, 1))
                self.assertEqual((t["value_precision"], t["value_recall"]), (2/3, 2/3))

    def test_changed_script_cannot_earn_credit_with_a_correct_conversion(self):
        case = example()
        value = detected(case)[0]["cells"][2]
        value["text"] = "1,050.00"
        for word in (value["words"][0], case[3]["lines"][1]["words"][0]):
            word.update(text=value["text"], script="Latin")
        t = total(case)
        self.assertEqual((t["exact_tables"], t["located_cells"]), (1, 3))
        self.assertEqual((t["raw_text_cells"], t["located_text_cells"], t["exact_cells"]), (2, 2, 2))

    def test_unresolved_blank_and_unresolved_value_are_detected_positions(self):
        for position, status in ((1, "missing"), (1, "ambiguous"), (2, "invalid")):
            case = example()
            detected(case)[0]["cells"][position].update(status=status, normalized=None)
            t = total(case)
            self.assertEqual((t["detected_cells"], t["located_cells"], t["unresolved_cells"]), (3, 3, 1))
            self.assertEqual((t["raw_text_cells"], t["exact_cells"]), (3, 2))

    def test_declared_table_id_and_exact_outer_region_both_matter(self):
        for changes in ("id", "bounds"):
            case = example()
            table, = detected(case)
            if changes == "id":
                table["id"] = "foreign"
            else:
                table["box"]["bounds"][2] += 1
            t = total(case)
            self.assertEqual((t["located_tables"], t["missing_tables"], t["extra_tables"]), (0, 1, 1))
            self.assertEqual((t["located_cells"], t["missing_cells"], t["extra_cells"]), (0, 3, 3))
            self.assertEqual((t["raw_text_cells"], t["exact_cells"]), (0, 0))

    def test_wrong_grid_dimensions_and_extra_cell(self):
        case = example()
        table, = detected(case)
        table["rows"] = 3
        t = total(case)
        self.assertEqual((t["located_tables"], t["exact_tables"], t["located_cells"]), (1, 0, 3))
        table["cells"].append(dict(deepcopy(table["cells"][1]), row=2))
        t = total(case)
        self.assertEqual((t["extra_cells"], t["missing_cells"]), (1, 0))
        self.assertEqual((t["structure_precision"], t["structure_recall"]), (3/4, 1))
        self.assertEqual((t["raw_text_precision"], t["value_precision"]), (3/4, 3/4))

    def test_unresolved_search_missing_and_failed_page(self):
        for state in ("ambiguous", "missing", "outline", "absent", "failed"):
            case = example()
            table, = detected(case)
            if state in ("ambiguous", "missing", "outline"):
                table.update(cells=[], rows=0, columns=0, issues=[state])
                if state != "outline":
                    table["box"] = None
            elif state == "absent":
                detected(case).clear()
            else:
                case = case[0], case[1], None, dict(status="failure")
            t = total(case)
            self.assertEqual(t["failed_pages"], int(state == "failed"))
            self.assertEqual(t["unresolved_tables"], int(state in ("ambiguous", "missing", "outline")))
            self.assertEqual((t["missing_tables"], t["missing_cells"], t["extra_tables"]), (1, 3, 0))
            self.assertEqual((t["detected_cells"], t["unresolved_cells"]), (0, 0))
            for k, v in t.items():
                if k.endswith("_precision"):
                    self.assertIsNone(v)
                elif k.endswith("_recall"):
                    self.assertEqual(v, 0)

    def test_no_tables_and_spurious_table(self):
        case = example(tables=())
        t = total(case)
        for k, v in t.items():
            if k.endswith(("_precision", "_recall")):
                self.assertIsNone(v)
        detected(case).extend(detected(example()))
        t = total(case)
        self.assertEqual((t["extra_tables"], t["extra_cells"]), (1, 3))
        self.assertIsNone(t["structure_recall"])
        self.assertEqual(t["structure_precision"], 0)

    def test_pool_before_division_and_isolate_identical_ids_on_different_pages(self):
        a = example("a", tables=("ledger", "second"))
        b = example("b")
        detected(a).pop()
        report = audit.metrics([a, b])
        self.assertEqual(report["pages"]["a"]["structure_recall"], .5)
        self.assertEqual(report["pages"]["b"]["structure_recall"], 1)
        t = report["total"]
        self.assertEqual((t["structure_precision"], t["structure_recall"]), (1, 2/3))
        self.assertEqual((t["pages"], t["cells"], t["missing_cells"]), (2, 9, 3))
        self.assertEqual(report, audit.metrics([b, a]))

    def test_duplicate_keys_and_malformed_or_stale_positions_fail_closed(self):
        case = example()
        paper, result, page = case[1:]
        fields = result["extraction"]
        tables = detected(case)
        table, = tables
        cell = table["cells"][0]
        printed = paper.grids["ledger"]
        for obj, change in (
                (fields, dict(tables=tables * 2)), (table, dict(cells=table["cells"] * 2)),
                (printed, dict(cells=printed["cells"] * 2)), (page, dict(status="failure")),
                (fields, dict(page=1)), (fields, dict(copy_version="old")),
                (cell, dict(row=True)), (cell, dict(column=-1)), (cell, dict(row_span=0)),
                (cell, dict(status="unknown")), (table, dict(rows=False)), (table, dict(box=None)),
                (table["box"], dict(page=True)), (cell["box"], dict(copy_version="stale")),
                (cell["box"], dict(bounds=[2, 2, 2, 3])), (cell["box"], dict(coordinates="mm"))):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(ValueError):
                total(case)
        with self.assertRaises(ValueError):
            total(case, case)
        with self.assertRaises(ValueError):
            total()
        paper.tables *= 2
        with self.assertRaises(ValueError):
            total(case)

    def test_existing_structure_is_unchanged_and_report_is_optional(self):
        case = example()
        with patch.dict(audit._EXPECTED, {"fixture": {}}):
            old = run._structure([case], False)
            new = run._structure([case], True)
        self.assertEqual(new.pop("metrics"), audit.metrics([case]))
        self.assertEqual(new, old)
        self.assertEqual(old["total"], dict(fields=0, tables=1, cells=3, empty_cells=1,
                         spanning_cells=1, exact_fields=0, exact_tables=1, located_cells=3,
                         exact_cells=3, extra_fields=0, extra_tables=0, extra_cells=0))
