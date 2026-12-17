"""Offline observations from positioned words. No reference texts enter the checks."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from reader import engine, png
from reader.observations import review_page


def sheet(entries, transcript=None):
    """One row of flat marks. No font dependency or usable visual hint."""
    pixels = bytearray(b"\xff" * 240 * 50)
    words = []
    for text, x, right in entries:
        for y in range(14, 32):
            pixels[y*240+x:y*240+right] = bytes(right-x)
        words.append(dict(text=text, script="Bengali" if any("\u0980" <= c <= "\u09ff" for c in text)
                          else "Latin", bounds=[x, 14, right, 32], confidence=.997))
    line = dict(text=transcript or " ".join(w["text"] for w in words), script="Latin",
                bounds=[0, 10, 239, 40], words=words, confidence=.998)
    if any(w["script"] == "Bengali" for w in words):
        line["script"] = "Bengali"
    engine.evidence(line, 240, 50, "proof", line=True)
    page = dict(page=1, copy_version="proof", lines=[line])
    return page, 240, 50, bytes(pixels)


def area(name="a", left=3, right=110, kind="id"):
    return dict(id=name, bounds=[left, 4, right, 44], kind=kind)


def form(*fields):
    return dict(version="declared", fields=list(fields), tables=[])


def codes(output):
    return [x["code"] for x in output["issues"]]


class Observations(unittest.TestCase):
    def test_split_and_two_full_values_stay_separate(self):
        for a, b, expected in [("০০", "৭৬", "split"), ("০০৭৬", "০০১৯", "multiple"),
                               ("1234", "56", "unexpected"), ("123", "456", "unexpected")]:
            data = sheet([(a, 6, 35), (b, 55, 97)])
            before = deepcopy(data[0])
            out = review_page(*data, template=form(area()), settings={"a": {"digits": 4}})
            self.assertIn(expected, codes(out))
            self.assertIsNone(out["extraction"]["fields"][0]["normalized"])
            event = next(e for e in out["issues"] if e["code"] == expected)
            self.assertEqual(event["refs"], [[0, 0], [0, 1]])
            self.assertEqual(event["field_id"], "a")
            self.assertEqual(data[0], before)

    def test_fused_identifier_links_only_to_its_actual_word(self):
        data = sheet([("ID:007", 13, 71)])
        spec = form(dict(id="code", kind="id", labels=["ID"]))
        out = review_page(*data, template=spec)
        issue = next(item for item in out["issues"] if item["code"] == "fused_label")
        self.assertEqual(issue["refs"], [[0, 0]])
        self.assertEqual(issue["box"]["bounds"], [13, 14, 71, 32])
        self.assertEqual(out["extraction"]["fields"][0]["words"], [])
        self.assertIsNone(out["extraction"]["fields"][0]["normalized"])

    def test_duplicate_label_warning_skips_intervening_amount(self):
        data = sheet([("ID:", 2, 18), ("123", 25, 50), ("Amount:", 54, 109),
                      ("89", 115, 130), ("ID:", 135, 160), ("456", 171, 203)])
        spec = form(dict(id="code", kind="id", labels=["ID:"]),
                    dict(id="sum", kind="amount", labels=["Amount:"]))
        out = review_page(*data, template=spec, settings={"code": {"digits": 3}})
        self.assertIn("duplicate_label", codes(out))
        self.assertEqual(out["extraction"]["fields"][1]["normalized"], "89")
        for issue in out["issues"]:
            l, _, r, _ = issue["box"]["bounds"]
            self.assertTrue(r <= 115 or l >= 130)

    def test_mixed_insertions_are_also_marked_at_line_level(self):
        data = sheet([("007", 12, 50), ("441", 123, 151)], "007 111 222 441 333")
        out = review_page(*data, template=form())
        self.assertEqual([(x.get("line_index"), x["refs"]) for x in out["issues"]],
                         [(0, []), (None, [[0, 1]])])

    def test_edits_to_issues_cannot_change_observed_or_extracted_bounds(self):
        data = sheet([("007", 13, 71)], "009")
        out = review_page(*data, template=form(area()))
        out["issues"][0]["box"]["bounds"][0] = -1
        self.assertEqual(data[0]["lines"][0]["words"][0]["box"]["bounds"][0], 13)
        self.assertEqual(out["extraction"]["fields"][0]["words"][0]["box"]["bounds"][0], 13)

    def test_empty_required_and_unread_have_their_own_box(self):
        page, w, h, pixels = sheet([("0071", 130, 166)])
        spec = form(area(), area("b", 121, 183))
        settings = {"a": {"required": True}, "b": {"digits": 4}}
        out = review_page(page, w, h, pixels, template=spec, settings=settings)
        self.assertEqual(codes(out), ["required"])
        self.assertEqual(out["issues"][0]["box"]["bounds"], [3, 4, 110, 44])
        self.assertEqual(out["issues"][0]["refs"], [])
        self.assertEqual(out["extraction"]["fields"][1]["normalized"], "0071")
        ink = bytearray(pixels)
        ink[15*w+17] = 0
        out = review_page(page, w, h, bytes(ink), template=spec, settings=settings)
        self.assertEqual(codes(out), ["unread_ink"])
        self.assertEqual(out["extraction"]["fields"][0]["status"], "missing")

    def test_expected_digits_are_a_constraint_not_a_repair(self):
        for word, reason in [("713", "length"), ("O713", "unexpected"), ("০৭১৩", None)]:
            out = review_page(*sheet([(word, 20, 66)]), template=form(area()),
                              settings={"a": {"digits": 4}})
            self.assertEqual(codes(out), [] if not reason else [reason])
            self.assertEqual(out["extraction"]["fields"][0]["text"], word)

    def test_merged_boundary_shared_zones_and_edges(self):
        data = sheet([("00170016", 30, 171)])
        zones = form(area(), area("b", 117, 182))
        out = review_page(*data, template=zones)
        self.assertEqual(codes(out).count("merged"), 1)
        merged = next(x for x in out["issues"] if x["code"] == "merged")
        self.assertEqual(merged["box"]["bounds"], [30, 14, 171, 32])
        self.assertTrue(all(f["normalized"] is None for f in out["extraction"]["fields"]))
        overlap = review_page(*data, template=form(area(), area("b", 45, 188)))
        self.assertIn("shared_word", codes(overlap))
        self.assertNotIn("merged", codes(overlap))
        edge = review_page(*sheet([("0017", 30, 110), ("0016", 110, 171)]),
                           template=form(area(), area("b", 110, 182)))
        self.assertFalse(edge["issues"])

    def test_disputed_line_and_adjacent_mark_are_not_blanket_flags(self):
        data = sheet([("0001", 8, 44), ("0002", 131, 170)], "0009 0002")
        out = review_page(*data, template=form(area(), area("b", 125, 180)))
        self.assertEqual(codes(out), ["line_conflict"])
        self.assertEqual(out["issues"][0]["refs"], [[0, 0]])
        self.assertEqual(out["issues"][0]["box"]["bounds"], [8, 14, 44, 32])
        for mark in ("−", "+", "-", ",", "."):
            data = sheet([("০০৭", 12, 50)], mark+" ০০৭")
            out = review_page(*data, template=form(area()))
            self.assertEqual(codes(out), ["line_conflict"])
            event = out["issues"][0]
            self.assertIsNone(event["box"])
            self.assertEqual((event["line_index"], event["refs"]), (0, []))
            self.assertIsNone(out["extraction"]["fields"][0]["normalized"])

    def test_reciprocal_candidates_preserve_every_observed_position_and_score(self):
        data = sheet([("0001", 10, 50), ("0002", 123, 173)])
        zones = form(area(), area("b", 119, 190))
        with patch("reader.digits.shapes.compare", side_effect=[("0002", None), ("0001", None)]):
            out = review_page(*data, template=zones)
        self.assertEqual(codes(out), ["possible_swap"]*2)
        self.assertEqual([x["refs"] for x in out["issues"]], [[[0, 0]], [[0, 1]]])
        self.assertEqual([v["normalized"] for v in out["extraction"]["fields"]], ["0001", "0002"])
        self.assertEqual(out["extraction"]["fields"][0]["words"][0]["confidence"], .997)
        with patch("reader.digits.shapes.compare", side_effect=[("0002", None), ("0001", None)]):
            same = review_page(*data, template=form(area(right=190)))
        self.assertNotIn("possible_swap", codes(same))

    def test_missing_settings_cancellation_and_report_mismatch(self):
        page, w, h, pixels = sheet([("007", 30, 66)])
        spec = form(area())
        for rule in ({"a": {"digits": True}}, {"a": {"required": 1}}, {"a": {"digits": 0}},
                     {"unknown": {}}, {"a": {"truth": "007"}}, {"a": {"digits": 25}}):
            with self.assertRaises(ValueError):
                review_page(page, w, h, pixels, template=spec, settings=rule)
        with self.assertRaises(ValueError):
            review_page(page, w, h, pixels, template=form(area(kind="date")),
                        settings={"a": {"digits": 3}})
        page["digit_checks"] = review_page(page, w, h, pixels, template=spec)["checks"]
        page["digit_checks"]["items"][0]["status"] = "agrees"
        with self.assertRaises(ValueError):
            review_page(page, w, h, pixels, template=spec)
        with self.assertRaises(TimeoutError):
            review_page(page, w, h, pixels, template=spec, check=lambda: self._cancel())

    @staticmethod
    def _cancel():
        raise TimeoutError

    def test_stale_image_or_version(self):
        page, w, h, pixels = sheet([("007", 30, 66)])
        copy = dict(page=1, width=w, height=h, coordinates="pixels-top-left", copy_version="proof",
                    image_base64=png.encode(w, h, pixels))
        page["reading_copy"] = copy
        review_page(page, w, h, pixels)
        with self.assertRaises(ValueError):
            review_page(page, w, h, pixels[::-1])
        copy["copy_version"] = "older"
        with self.assertRaises(ValueError):
            review_page(page, w, h, pixels)
