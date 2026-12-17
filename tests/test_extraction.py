"""Fresh invented text, ink rectangles and rule coordinates only."""
from copy import deepcopy
import json
import unittest

from reader import png
from reader.extraction import VERSION, extract_page


class Sheet:
    def __init__(self, width=360, height=240):
        self.width, self.height = width, height
        self.ink = bytearray([255]) * (width * height)
        self.grid = dict(page=3, copy_version="copy-1", coordinates="pixels-top-left")
        self.page = dict(status="success", page=3, copy_version="copy-1", lines=[])

    def paint(self, left, top, right, bottom, value=0):
        assert 0 <= left < right <= self.width and 0 <= top < bottom <= self.height
        for y in range(top, bottom):
            self.ink[y*self.width+left:y*self.width+right] = bytes([value]) * (right-left)

    def item(self, bounds, text, confidence):
        bn = any("\u0980" <= c <= "\u09ff" for c in text)
        en = any(c.isascii() and c.isalpha() for c in text)
        script = "Mixed" if bn and en else "Bengali" if bn else "Latin"
        return dict(text=text, confidence=confidence, script=script, box=dict(self.grid, bounds=bounds))

    def line(self, y, *parts, delimiter=" "):
        words = []
        for i, (x, r, text) in enumerate(parts):
            words.append(self.item([x, y, r, y+10], text, 0 if i == 0 else 0.934562128))
            self.paint(x+1, y+1, min(x+5, r), y+8)
        left, right = min(p[0] for p in parts), max(p[1] for p in parts)
        line = self.item([left, y, right, y+10], delimiter.join(p[2] for p in parts), 0.71)
        line["words"] = words
        self.page["lines"].append(line)
        return line

    def read(self, template=None, **kwargs):
        return extract_page(self.page, self.width, self.height, bytes(self.ink),
                            template=template, **kwargs)

    def fields(self, *items):
        return self.read(dict(version="test", fields=list(items), tables=[]))["fields"]

    def fixed(self, rect, kind="id"):
        return self.fields(dict(id="code", bounds=rect, kind=kind))[0]

    def table(self, xs, ys, stroke=2):
        for x in xs:
            self.paint(x, ys[0], x+stroke, ys[-1]+stroke)
        for y in ys:
            self.paint(xs[0], y, xs[-1]+stroke, y+stroke)


class ExtractionTests(unittest.TestCase):
    def test_bilingual_labels_and_original_evidence(self):
        s = Sheet()
        s.line(5, (4, 40, "নামঃ"), (49, 72, "মোঃ"), (80, 140, "করিম"), delimiter="   ")
        s.line(30, (4, 60, "ID"), (65, 72, ":"), (80, 120, "০0৩৯"))
        s.line(55, (4, 50, "Date:"), (56, 80, "১৮"), (88, 126, "জুন"), (133, 190, "২০২৬"))
        s.line(80, (4, 50, "ঠিকানা:"), (56, 80, "রোড"), (88, 126, "১"), (133, 190, "Dhaka"))
        s.line(105, (4, 50, "মোট"), (58, 90, "টাকা:"), (98, 110, "৳"), (120, 260, "১,২৩,৪৫৬.৭৮"))
        before = deepcopy(s.page)
        result = s.read()
        self.assertEqual(result["version"], VERSION)
        self.assertEqual((result["page"], result["copy_version"]), (3, "copy-1"))
        self.assertEqual(json.loads(json.dumps(result)), result)
        fields = {f["id"]: f for f in result["fields"]}
        self.assertEqual({key: f["normalized"] for key, f in fields.items()},
                         dict(id="0039", amount="123456.78", name="মোঃ   করিম",
                              address="রোড ১ Dhaka", date="2026-06-18"))
        self.assertTrue(all(f["status"] == "observed" for f in fields.values()))
        self.assertEqual(fields["name"]["text"], "মোঃ   করিম")
        self.assertEqual(fields["id"]["box"], dict(s.grid, bounds=[80, 30, 120, 40]))
        self.assertEqual(fields["id"]["words"][0],
                         dict(s.page["lines"][1]["words"][2], line_index=1, word_index=2,
                              line_confidence=0.71))
        self.assertEqual([a["text"] for a in fields["id"]["anchors"]], ["ID", ":"])
        self.assertEqual(fields["id"]["anchors"][0]["confidence"], 0)
        self.assertNotIn("confidence", fields["id"])
        fields["id"]["words"][0]["box"]["bounds"][0] = -1
        self.assertEqual(s.page, before)

    def test_unrecognised_inline_label_is_not_part_of_the_name(self):
        for token in ("Alt:123", "Alt：note", "অন্যঃ১", "Alt:", "Alt1:123", "A1:23X"):
            sheet = Sheet()
            sheet.line(5, (4, 42, "Name:"), (49, 90, "Mira"), (100, 175, token))
            name = sheet.read()["fields"][0]
            self.assertIn("unexpected_label", name["issues"])
            self.assertIsNone(name["normalized"])
        for token in ("09:18", "দুঃখ", "মোঃ"):
            sheet = Sheet()
            sheet.line(5, (4, 42, "Name:"), (49, 90, token))
            self.assertEqual(sheet.read()["fields"][0]["status"], "observed")

    def test_fixed_and_label_rules_keep_only_requested_data(self):
        s = Sheet()
        s.line(5, (4, 42, "Owner:"), (49, 90, "Mina"), (130, 173, "Date:"), (190, 275, "2000-02-29"))
        s.line(40, (4, 45, "Lake"), (50, 75, "Road"))
        s.line(60, (4, 45, "ঢাকা"))
        owner, location, missing = s.fields(
            dict(id="client", kind="name", labels=["OWNER", "নাম"]),
            dict(id="where", kind="address", bounds=[1, 38, 76, 72]),
            dict(id="amount", kind="amount", labels=["Amount:"]))
        self.assertEqual(owner["text"], "Mina")
        self.assertEqual(location["text"], "Lake Road\nঢাকা")
        self.assertEqual(location["box"]["bounds"], [1, 38, 76, 72])
        self.assertEqual((missing["status"], missing["issues"]), ("missing", ["missing_label"]))
        self.assertIsNone(missing["box"])
        self.assertEqual(s.fields(), [])
        self.assertEqual(s.read()["fields"][0]["normalized"], "2000-02-29")

    def test_require_separator_or_constrain_label_by_area(self):
        s = Sheet()
        s.line(4, (8, 73, "Account"), (80, 167, "statement"))
        s.line(30, (8, 80, "Account:"), (92, 134, "০০৭"))
        rule = dict(id="account", kind="id", labels=["Account"])
        field = s.fields(rule)[0]
        self.assertEqual(field["status"], "ambiguous")
        self.assertIn("duplicate_label", field["issues"])
        self.assertIsNone(field["normalized"])
        for narrowed in (dict(rule, labels=["Account:"]), dict(rule, bounds=[7, 27, 200, 41])):
            self.assertEqual(s.fields(narrowed)[0]["normalized"], "007")
        self.assertEqual(s.read()["fields"][0]["normalized"], "007")
        s.line(71, (8, 73, "Account"), (80, 85, ":"), (91, 146, "০১৯"))
        self.assertIn("duplicate_label", s.fields(dict(rule, labels=["Account:"]))[0]["issues"])
        bounded = dict(rule, labels=["Account:"], bounds=[0, 70, 134, 90])
        self.assertIn("crossing", s.fields(bounded)[0]["issues"])
        first, second = s.fields(dict(rule, bounds=[0, 22, 147, 42]),
                                 dict(rule, id="other", bounds=[0, 68, 147, 90]))
        self.assertEqual([first["text"], second["text"]], ["০০৭", "০১৯"])

    def test_empty_label_never_steals_from_next_line_or_slices_words(self):
        s = Sheet()
        s.line(5, (4, 40, "ID:"))
        s.line(25, (50, 90, "০০৭"))
        field = s.read()["fields"][0]
        self.assertEqual((field["words"], field["status"], field["issues"]),
                         ([], "missing", ["missing_value"]))
        s.line(60, (4, 96, "Name:Fred"))
        entry = s.fields(dict(id="who", kind="name", labels=["Name:"]))[0]
        self.assertIn("fused_label", entry["issues"])
        self.assertEqual(entry["anchors"][0]["text"], "Name:Fred")
        self.assertIsNone(entry["normalized"])

    def test_unexplained_gap_and_out_of_area_fragments(self):
        s = Sheet()
        s.line(5, (8, 60, "Amount:"), (100, 165, "245"))
        s.paint(80, 9, 88, 10)  # A possible sign missed by OCR.
        field, = s.read()["fields"]
        self.assertIn("unread_ink", field["issues"])
        self.assertIsNone(field["normalized"])
        s.line(36, (4, 35, "ID:"), (40, 70, "003"), (88, 102, "৯"))
        clipped, = s.fields(dict(id="key", kind="id", labels=["ID:"], bounds=[0, 32, 77, 49]))
        self.assertIn("value_outside_area", clipped["issues"])
        self.assertIsNone(clipped["normalized"])
        s.line(36, (72, 85, "৭"))
        field, = s.fields(dict(id="key", kind="id", labels=["ID:"]))
        self.assertIn("unlinked_word", field["issues"])

    def test_partial_split_overlapping_and_shared_evidence(self):
        s = Sheet()
        s.line(10, (5, 30, "০০"), (30, 40, "৭"), (55, 76, "ab"))
        self.assertEqual(s.fixed([5, 10, 30, 20])["normalized"], "00")
        split = s.fixed([0, 5, 49, 21])
        self.assertEqual((split["text"], split["normalized"]), ("০০ ৭", None))
        self.assertEqual(split["issues"], ["invalid_id"])
        clipped = s.fixed([6, 6, 39, 20])
        self.assertIn("crossing", clipped["issues"])
        self.assertEqual(len(clipped["words"]), 2)
        fields = s.fields(*[dict(id=key, kind="id", bounds=[5, 10, 30, 20]) for key in ("a", "b")])
        self.assertTrue(all("shared_word" in f["issues"] and f["normalized"] is None for f in fields))
        s.line(10, (34, 44, "৫"))
        self.assertIn("overlapping_words", s.fixed([29, 9, 44, 21])["issues"])

    def test_blank_conflict_and_unassigned_ink(self):
        s = Sheet()
        self.assertEqual(s.fixed([10, 10, 100, 30])["status"], "empty")
        s.paint(50, 11, 52, 16)
        missed = s.fixed([10, 10, 100, 30])
        self.assertEqual((missed["status"], missed["issues"]), ("missing", ["unread_ink"]))
        line = s.line(10, (18, 36, "77"))
        self.assertIn("unread_ink", s.fixed([10, 10, 100, 30])["issues"])
        line["text"] = "33"
        self.assertIn("line_conflict", s.fixed([10, 10, 40, 30])["issues"])
        line["text"] = "77"
        s.paint(10, 10, 40, 30, 255)
        self.assertIn("word_without_ink", s.fixed([10, 10, 40, 30])["issues"])

    def test_normalizations_preserve_precision_and_fail_closed(self):
        accepted = (
            ("amount", "৳ ১,২৩,৪৫,৬৭৮.০৬", "12345678.06"),
            ("amount", "-BDT 1,234,567.80", "-1234567.80"),
            ("amount", "৫০০ টাকা", "500"), ("amount", "Tk. ২.৫", "2.5"),
            ("amount", "−০১০.০০", "-010.00"), ("number", "+২,৩৪৫.৭০০", "+2345.700"),
            ("id", "INV-0৭", "INV-07"), ("id", "০০১2০", "00120"),
            ("date", "17/০২/২০২৪", "2024-02-17"), ("date", "2024-02-29", "2024-02-29"),
            ("date", "12/31/2026", "2026-12-31"), ("date", "৩১ জানুয়ারি ২০২৪", "2024-01-31"),
            ("date", "March 7, 2026", "2026-03-07"), ("date", "11.11.2025", "2025-11-11"),
        )
        invalid = (
            ("date", "০১/০২/২০২৬"), ("date", "৩১ ফেব্রুয়ারি ২০২৪"),
            ("date", "1900-02-29"), ("date", "30.04-2000"), ("date", "১ বৈশাখ ১৪৩৩"),
            ("id", "০০ ৭"), ("id", "০- ৭"), ("number", "১ ২০০"), ("number", "1.0e3"),
            ("number", "১,২৩,৪৫"), ("amount", "BDT 1.234"), ("amount", "1,23,4567.00"),
            ("amount", "৳ ১,২৩৪ টাকা"), ("amount", "১.০০ ২.০০"), ("amount", "৳ O০৭"),
            ("amount", "BDT -+1"), ("amount", "१२३"), ("id", "1"*129),
        )
        for kind, text, expected in (*accepted, *((k, t, None) for k, t in invalid)):
            with self.subTest(text=text):
                s = Sheet()
                s.line(12, *[(5+40*i, 38+40*i, piece) for i, piece in enumerate(text.split())])
                f = s.fixed([0, 0, 360, 100], kind)
                self.assertEqual(f["text"], text)
                self.assertEqual(f["normalized"], expected)
                self.assertEqual(f["status"] == "observed", expected is not None)
                if text == "০১/০২/২০২৬":
                    self.assertEqual(f["issues"], ["ambiguous_date"])

    def test_bound_page_rejects_stale_frames_and_malformed_evidence(self):
        s = Sheet()
        s.line(10, (2, 32, "নাম:"), (38, 68, "Ada"))
        frame = dict(s.grid, width=s.width, height=s.height,
                     image_base64=png.encode(s.width, s.height, bytes(s.ink)))
        for key in ("reading_copy", "raster"):
            s.page[key] = frame
            self.assertEqual(s.read()["fields"][0]["text"], "Ada")
            bad = [("copy_version", "other"), ("page", True), ("page", 2), ("width", s.height),
                   ("coordinates", "mm"), ("image_base64", "invalid")]
            for attr, value in bad:
                s.page[key] = dict(frame, **{attr: value})
                with self.assertRaises(ValueError):
                    s.read()
            del s.page[key]
        s.page["reading_copy"] = frame
        s.paint(2, 180, 6, 188)
        with self.assertRaises(ValueError):
            s.read()
        del s.page["reading_copy"]
        line = s.page["lines"][0]
        word = line["words"][0]
        for obj, key, bad in (
                (line, "confidence", True), (word, "confidence", float("nan")),
                (word, "confidence", 1.01), (word, "script", "Latin"),
                (word["box"], "bounds", [1, 10, 32, 20]), (word["box"], "page", True),
                (word["box"], "copy_version", "stale"), (line["box"], "bounds", [2, 10, 68, False]),
                (s.page, "page", True), (s.page, "status", "failure"), (s.page, "copy_version", "")):
            old, obj[key] = obj[key], bad
            with self.assertRaises(ValueError):
                s.read()
            obj[key] = old

    def test_strict_limits_settings_and_cancellation(self):
        s = Sheet()
        f = dict(id="a", kind="id", bounds=[0, 0, 10, 15])
        invalid = (dict(fields=[f, f]), dict(fields=[dict(f, kind="unknown")]),
                   dict(fields=[dict(f, labels=[])]), dict(fields=[dict(f, labels=["ID", "id:"])]),
                   dict(fields=[dict(f, bounds=[0, 0, True, 12])]),
                   dict(fields=[dict(f, bounds=[0, 0, 361, 25])]), dict(fields=[dict(f, threshold=.5)]),
                   dict(tables=[dict(id="t", bounds=[0, 0, 24, 24], header_rows=True)]),
                   dict(tables=[dict(id="t", bounds=[0, 0, 24, 24], kinds=["money"])]),
                   dict(fields=None), dict(extra=True), dict(version="bad/version"))
        for settings in invalid:
            with self.assertRaises(ValueError):
                s.read(dict({"version": "t"}, **settings))
        for width, height, ink in ((4097, 1, b""), (2001, 1000, b""), (True, 1, b"x"),
                                  (10, 10, bytes(99)), (10, 10, bytearray(100))):
            with self.assertRaises(ValueError):
                extract_page(s.page, width, height, ink)
        s.table([0, 150, 330], [0, 110, 225], 4)
        checkpoints = []
        def check():
            checkpoints.append(1)
            if len(checkpoints) == 4:
                raise TimeoutError
        with self.assertRaises(TimeoutError):
            s.read(check=check)
        self.assertEqual(len(s.read()["tables"]), 1)


def partitions(free):
    """Enumerate disjoint rectangular covers of a three-by-three board."""
    if not free:
        yield ()
        return
    row, col = min(free)
    for end_row in range(row + 1, 4):
        for end_col in range(col + 1, 4):
            rectangle = {(i, j) for i in range(row, end_row) for j in range(col, end_col)}
            if rectangle <= free:
                for other in partitions(free - rectangle):
                    yield ((row, col, end_row, end_col), *other)


class ExtractionTableTests(unittest.TestCase):
    def test_a_field_and_a_cell_claiming_one_word_withhold_both_conversions(self):
        for text in ("০০২৪", "Mira"):
            s = Sheet()
            s.table([10, 100, 200], [10, 50, 90])
            s.line(18, (25, 78, text))
            field = dict(id="copy", kind="text", bounds=[20, 12, 86, 38])
            result = s.read(dict(version="v1", fields=[field]))
            for item in (result["fields"][0], result["tables"][0]["cells"][0]):
                self.assertEqual(item["status"], "ambiguous")
                self.assertEqual(item["text"], text)
                self.assertIsNone(item["normalized"])
                self.assertIn("shared_word", item["issues"])
            projected = s.read(dict(version="v1", fields=[field], tables=[]))
            self.assertEqual(projected["fields"][0]["normalized"], text)

    def test_partial_rule_intersections_cannot_establish_spans(self):
        for stroke in (2, 3, 4):
            s = Sheet()
            s.table([10, 100, 200], [10, 50, 90], stroke)
            s.paint(100, 50, 100+stroke, 50+stroke, 255)
            s.paint(100, 50, 101, 51)
            report = s.read()
            self.assertEqual((report["tables"], report["warnings"]), ([], ["irregular_grid"]))

    def test_all_recoverable_three_by_three_partitions(self):
        # Draw only each expected cell's border. Skip covers which leave
        # an entire axis invisible to anyone looking at the image.
        xs, ys = [0, 24, 70, 140], [3, 38, 62, 90]
        tested = 0
        for cells in partitions({(i, j) for i in range(3) for j in range(3)}):
            if len({r for r, c, b, e in cells}) < 3 or len({c for r, c, b, e in cells}) < 3:
                continue
            stroke = 1 + tested % 4
            s = Sheet(xs[-1] + stroke, ys[-1] + stroke)
            wanted = []
            for row, col, bottom, right in cells:
                l, t, r, b = xs[col], ys[row], xs[right], ys[bottom]
                s.table([l, r], [t, b], stroke)
                wanted.append((row, col, bottom-row, right-col, [l+stroke, t+stroke, r, b]))
            result = s.read()
            self.assertEqual(result["warnings"], [], cells)
            table, = result["tables"]
            actual = [(c["row"], c["column"], c["row_span"], c["column_span"], c["box"]["bounds"])
                      for c in table["cells"]]
            self.assertEqual(actual, wanted)
            self.assertTrue(all(c["status"] == "empty" for c in table["cells"]))
            tested += 1
        self.assertEqual(tested, 219)

    def test_multiple_grids_merged_headers_blank_cells_and_kinds(self):
        s = Sheet()
        s.table([8, 120, 210, 330], [5, 35, 65, 96, 135])
        s.paint(120, 7, 122, 35, 255)
        s.paint(210, 7, 212, 35, 255)
        s.paint(10, 65, 120, 67, 255)
        s.line(12, (15, 133, "Amount:"), (140, 300, "Summary"))
        s.paint(15, 15, 264, 17)  # Headline across both absent rules.
        s.line(43, (15, 80, "Rice"), (130, 150, "২"), (220, 235, "৳"), (248, 310, "৫৬.০৮"))
        s.line(75, (130, 148, "৫"))
        s.line(110, (15, 77, "Totals"), (214, 280, "???"))
        s.table([8, 100, 210], [153, 185, 225])
        s.line(160, (15, 77, "Date"), (106, 200, "2020-07-05"))
        s.line(201, (15, 77, "Ref"), (106, 200, "০০৭"))
        report = s.read()
        self.assertEqual(report["fields"], [])  # A table header is not a field.
        self.assertEqual([t["id"] for t in report["tables"]], ["table-1", "table-2"])
        first = dict(id="invoice", bounds=[2, 0, 345, 146], kinds=["text", "number", "amount"])
        last = dict(id="ref", bounds=[8, 153, 212, 227], kinds=["text", "id"], header_rows=0)
        report = s.read(dict(version="forms", tables=[last, first]))
        ref, invoice = report["tables"]
        self.assertEqual(ref["cells"][-1]["normalized"], "007")
        self.assertEqual((invoice["rows"], invoice["columns"]), (4, 3))
        self.assertEqual(invoice["box"], dict(s.grid, bounds=[8, 5, 332, 137]))
        self.assertEqual(invoice["issues"], [])
        cells = {(c["row"], c["column"]): c for c in invoice["cells"]}
        self.assertEqual(len(cells), 9)
        self.assertEqual(cells[0, 0]["column_span"], 3)
        self.assertEqual(cells[0, 0]["text"], "Amount: Summary")
        self.assertEqual(cells[1, 0]["row_span"], 2)
        self.assertEqual(cells[1, 0]["box"]["bounds"], [10, 37, 120, 96])
        self.assertEqual(cells[1, 1]["normalized"], "2")
        self.assertEqual(cells[1, 2]["normalized"], "56.08")
        self.assertEqual(cells[1, 2]["words"][1]["line_index"], 1)
        self.assertEqual(cells[1, 2]["words"][1]["word_index"], 3)
        self.assertEqual(cells[2, 2]["status"], "empty")
        self.assertEqual(cells[3, 2]["status"], "invalid")
        self.assertEqual(cells[3, 2]["text"], "???")
        self.assertIsNone(cells[3, 2]["normalized"])

    def test_crossing_never_copied_to_two_cells(self):
        s = Sheet()
        s.table([10, 100, 200], [10, 50, 90])
        s.line(18, (75, 121, "০১২"))
        s.line(60, (20, 100, "edge"))
        s.paint(110, 60, 123, 64)
        table, = s.read()["tables"]
        self.assertEqual(table["issues"], ["crossing"])
        self.assertEqual([w["text"] for w in table["unassigned_words"]], ["০১২"])
        a, b, c, d = table["cells"]
        for entry in (a, b):
            self.assertEqual((entry["status"], entry["words"]), ("ambiguous", []))
            self.assertIsNone(entry["normalized"])
        self.assertEqual((c["text"], c["status"]), ("edge", "observed"))
        self.assertEqual((d["status"], d["issues"]), ("missing", ["unread_ink"]))

    def test_structure_independent_of_text_and_reading_order(self):
        s = Sheet()
        s.table([12, 108, 230], [10, 45, 80])
        s.paint(108, 12, 110, 45, 255)
        s.line(20, (28, 200, "সামগ্রী"))
        s.paint(32, 21, 185, 23)
        s.line(58, (75, 92, "৳"), (28, 70, "১০০"))
        rule = dict(version="test", tables=[
            dict(id="grid", bounds=[8, 6, 244, 100], kinds=["amount", "number"])])
        with_words, = s.read(rule)["tables"]
        self.assertEqual(with_words["cells"][0]["status"], "observed")
        self.assertIn("word_order", with_words["cells"][1]["issues"])
        self.assertIsNone(with_words["cells"][1]["normalized"])
        s.page["lines"] = []
        without_words, = s.read(rule)["tables"]
        def layout(t):
            return [(c["row"], c["column"], c["row_span"], c["column_span"], c["box"])
                    for c in t["cells"]]
        self.assertEqual(layout(with_words), layout(without_words))
        self.assertEqual(without_words["cells"][0]["status"], "missing")

    def test_partial_hidden_and_nonrectangular_rules_refused(self):
        cases = (
            [(82, 19, 84, 20)],  # Broken vertical.
            [(82, 12, 84, 18), (82, 31, 84, 40)],  # Isolated piece.
            [(20, 10, 50, 12)],  # Missing outer border segment.
            [(82, 12, 84, 40), (12, 40, 82, 42)],  # L-shaped.
            [(82, 12, 84, 40), (12, 40, 82, 42), (82, 42, 84, 72)],  # Slit.
        )
        for cuts in cases:
            with self.subTest(cuts=cuts):
                s = Sheet()
                s.table([10, 82, 155, 232], [10, 40, 72, 105])
                for cut in cuts:
                    s.paint(*cut, 255)
                report = s.read()
                self.assertEqual((report["tables"], report["warnings"]), ([], ["irregular_grid"]))
                rule = dict(id="items", bounds=[0, 0, 330, 200])
                t, = s.read(dict(version="x", tables=[rule]))["tables"]
                self.assertEqual((t["cells"], t["issues"]), ([], ["irregular_grid"]))

    def test_no_grid_header_mismatch_ambiguous_and_clipped_search(self):
        s = Sheet()
        s.table([10, 80, 160], [10, 40, 70])
        s.table([10, 80, 160], [90, 140, 190])
        top = dict(id="t", bounds=[5, 4, 180, 76])
        for rule, code in ((dict(top, bounds=[245, 0, 275, 75]), "missing_table"),
                           (dict(top, bounds=[0, 0, 200, 220]), "ambiguous_table"),
                           (dict(top, bounds=[11, 10, 180, 80]), "crossing"),
                           (dict(top, kinds=["text"]), "shape_mismatch"),
                           (dict(top, header_rows=3), "shape_mismatch")):
            t, = s.read(dict(version="test", tables=[rule]))["tables"]
            self.assertEqual((t["issues"], t["cells"]), ([code], []))
        double = s.read(dict(version="test", tables=[top, dict(top, id="other")]))
        self.assertTrue(all(t["issues"] == ["ambiguous_table"] for t in double["tables"]))
        self.assertEqual(s.read(dict(version="test", tables=[]))["tables"], [])

    def test_nested_limits_and_non_grid_controls(self):
        s = Sheet()
        s.table([0, 220, 320], [0, 140, 200])
        s.table([10, 85, 165], [10, 45, 110])
        self.assertEqual(s.read()["warnings"], ["overlapping_tables"])
        s = Sheet()
        s.paint(5, 10, 300, 12)
        s.paint(5, 50, 300, 52)
        s.table([5, 290], [70, 110, 150])  # Only one column.
        self.assertEqual(s.read()["tables"], [])
        s = Sheet(850, 80)
        s.table(list(range(5, 815, 24)), [10, 40, 70])
        with self.assertRaises(ValueError):
            s.read()
