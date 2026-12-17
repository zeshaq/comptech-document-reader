"""A field link is an index into an intact synthetic response, never a value."""
from base64 import b64encode
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from document_samples import tiff
from lab import ReadCase
from reader import digits, engine, png
import test_digit_read as samples
from trials.digits.fields import CodeArea, inspect_code

AREA = CodeArea("attempt", "group", 1, engine.COPY, (160, 40), (20, 8, 90, 30), 3)


def response(*entries, text=None, printed="০০৭"):
    entries = entries or (("007", 20, 90),)
    words = [dict(text=s, bounds=[l, 8, r, 30], script="Latin", confidence=.9999) for s, l, r in entries]
    line = dict(words=words, text=" ".join(w["text"] for w in words) if text is None else text,
                bounds=[0, 0, *AREA.size], script="Latin", confidence=.999)
    engine.evidence(line, *AREA.size, AREA.copy_version, line=True)
    with patch.object(digits.shapes, "compare", return_value=(printed, None) if printed else (None, "ambiguous")):
        checks = digits.compare_page(*AREA.size, bytes(160*40), [line], lambda: None)
    return dict(status="success", call_id=AREA.call_id, correlation_id=AREA.correlation_id,
                page=AREA.page, copy_version=AREA.copy_version, reader_version=engine.VERSION,
                model=engine.MODEL, model_version=engine.MODEL_VERSION, lines=[line],
                digit_checks=dict(checks, page=AREA.page, copy_version=AREA.copy_version))


class CodeAreaTests(unittest.TestCase):
    def test_links_existing_comparison_only(self):
        for raw, printed in (("007", "০০৭"), ("007", "007"), ("0O7", "007")):
            page = response((raw, 20, 90), printed=printed)
            old = deepcopy(page)
            link = inspect_code(page, AREA)
            self.assertEqual((link.state, link.words, link.check_index), ("word_link", ((0, 0),), 0))
            self.assertEqual(link.area, AREA)
            self.assertEqual(page, old)
            self.assertEqual(set(vars(link)), {"area", "state", "words", "check_index"})
            self.assertNotIn(raw, repr(link))
            self.assertNotIn(printed, repr(link))

    def test_half_open_positions_and_duplicate_values(self):
        page = response(("007", 0, 20), ("007", 20, 90), ("007", 90, 160))
        link = inspect_code(page, AREA)
        self.assertEqual((link.words, link.check_index), (((0, 1),), 1))
        crossing = inspect_code(page, replace(AREA, bounds=(19, 8, 91, 30)))
        self.assertEqual(crossing.state, "crossing")
        self.assertEqual(crossing.words, ((0, 0), (0, 1), (0, 2)))
        self.assertIsNone(crossing.check_index)
        gap = inspect_code(page, replace(AREA, bounds=(20, 30, 90, 32)))
        self.assertEqual((gap.state, gap.words, gap.check_index), ("no_word", (), None))

    def test_split_high_score_agreements_and_labels(self):
        page = response(("00", 22, 40), ("00", 41, 60), printed="00")
        self.assertTrue(all(i["status"] == "agrees" for i in page["digit_checks"]["items"]))
        for reply in (page, response(("Tag", 22, 40), ("007", 42, 86))):
            link = inspect_code(reply, AREA)
            self.assertEqual(link.state, "multiple_words")
            self.assertEqual(link.words, ((0, 0), (0, 1)))
            self.assertIsNone(link.check_index)

    def test_length_line_conflict_and_unavailable(self):
        no_check = response()
        del no_check["digit_checks"]
        for reply, state in ((response(("007007", 20, 90), printed="007007"), "length_conflict"),
                             (response(("07", 20, 90), printed="07"), "length_conflict"),
                             (response(text="006"), "line_conflict"),
                             (response(text="Code 007"), "line_conflict"),
                             (response(printed=None), "inconclusive"),
                             (response(("ABC", 20, 90)), "no_check"), (no_check, "no_check")):
            link = inspect_code(reply, AREA)
            self.assertEqual((link.state, link.check_index), (state, None))

    def test_beyond_report_limits(self):
        page = response()
        page["lines"] = []
        for y in range(66):
            word = dict(text="007", bounds=[0, y, 6, y+1], script="Latin", confidence=.999)
            line = dict(word, words=[word])
            engine.evidence(line, 8, 66, engine.COPY, line=True)
            page["lines"].append(line)
        first = replace(AREA, size=(8, 66), bounds=(0, 0, 6, 1))
        last = replace(first, bounds=(0, 65, 6, 66))
        for broken in (False, True):
            if broken:
                for line in page["lines"]:
                    line["text"] = "008"
            with patch.object(digits.shapes, "compare", return_value=("007", None)):
                report = digits.compare_page(8, 66, bytes(8*66), page["lines"], lambda: None)
            page["digit_checks"] = dict(report, page=1, copy_version=engine.COPY)
            self.assertEqual(report["omitted_words"], 2)
            self.assertEqual(report["omitted_conflicts"], 2 if broken else 0)
            self.assertEqual(inspect_code(page, first).state, "line_conflict" if broken else "word_link")
            self.assertEqual(inspect_code(page, last).state, "line_conflict" if broken else "no_check")
            self.assertIsNone(inspect_code(page, last).check_index)

    def test_stale_selection_or_failed_read(self):
        page = response()
        for wrong in (dict(call_id="retry"), dict(correlation_id="other"), dict(page=True), dict(page=2),
                      dict(copy_version="prepared"), dict(size=(149, True)), dict(size=(20, 40)),
                      dict(bounds=(0, 0, 0, 1)), dict(bounds=(0, False, 1, 1)), dict(bounds=(0, 0, 161, 1)),
                      dict(length=True), dict(length=0), dict(length=25), dict(document_version="v1")):
            with self.assertRaises(ValueError):
                inspect_code(page, replace(AREA, **wrong))
        for wrong in (dict(reader_version="other"), dict(page=1.), dict(status="failure"),
                      dict(model="other"), dict(lines=[]), dict(reading_copy=None)):
            with self.assertRaises(ValueError):
                inspect_code(dict(page, **wrong), AREA)

    def test_inconsistent_check_or_box_never_links(self):
        for change in (dict(word_index=False), dict(line_index=0.), dict(observed=None),
                       dict(indices=[False, 1, 2]), dict(change="value"), dict(candidate=dict(text="007")),
                       dict(indices=[]), dict(status="agrees"), dict(status="inconclusive", reason="ambiguous")):
            page = response()
            page["digit_checks"]["items"][0].update(change)
            with self.assertRaises(ValueError):
                inspect_code(page, AREA)
        for change in (dict(coordinates="source"), dict(copy_version="old"), dict(bounds=[19, 8, 999, 30])):
            page = response()
            page["lines"][0]["words"][0]["box"].update(change)
            with self.assertRaises(ValueError):
                inspect_code(page, AREA)
        for change in (dict(method="old"), dict(page=True), dict(copy_version="old"), dict(omitted_words=1),
                       dict(line_conflicts=[0]), dict(items=[]), dict(items=response()["digit_checks"]["items"]*2)):
            page = response()
            page["digit_checks"].update(change)
            with self.assertRaises(ValueError):
                inspect_code(page, AREA)


@unittest.skipUnless(samples.FONTS, "needs the lab image libraries and Noto files")
class CodeAreaReadTests(ReadCase):
    def test_real_scripted_route_links_are_local(self):
        self.fake.page = samples.DigitReads.script
        sheet = samples.DigitReads.canvas()
        side = sheet.rotate(90, expand=True)
        data = tiff((10, 10, 1, b"\xff"*100), (*side.size, 6, side.tobytes()))
        for caller, base in (("lab-a", self.req), ("lab-b", samples.south(self.req))):
            for document in (False, True):
                for prepared in (False, True):
                    req = dict(base, check_digits=True, prepare=prepared,
                               operation="printed-lines" if prepared else "printed")
                    if document:
                        req.update(media_type="image/tiff", page=2, max_pages=2, image_base64=b64encode(data).decode())
                    else:
                        source = side if prepared else sheet
                        req.update(image_base64=png.encode(*source.size, source.tobytes()))
                        if prepared:
                            req.update(clockwise=90)
                    code, reply = samples.DigitReads.send(self, req, caller, document=document)
                    self.assertEqual(code, 200)
                    area = CodeArea(req["call_id"], req["correlation_id"], req["page"], reply["copy_version"],
                                    sheet.size, (65, 24, 201, 90), 3, req["document_version"] if document else None)
                    requests = len(self.fake.calls)
                    before = deepcopy(reply)
                    link = inspect_code(reply, area)
                    self.assertEqual((link.state, link.words, link.check_index), ("word_link", ((0, 0),), 0))
                    item = reply["digit_checks"]["items"][link.check_index]
                    self.assertEqual(item["candidate"]["text"], "০0৩")
                    self.assertEqual((reply, len(self.fake.calls)), (before, requests))
                    if document or prepared:
                        with self.assertRaises(ValueError):
                            inspect_code(reply, replace(area, size=(270, 116)))
                    if document:
                        with self.assertRaises(ValueError):
                            inspect_code(reply, replace(area, document_version="stale"))
                        with self.assertRaises(ValueError):
                            inspect_code(reply, replace(area, document_version=None))
        self.assertEqual(len(self.fake.calls), 8)
