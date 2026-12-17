from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench.digits import replay as audit


def ref(i, text):
    return dict(text=text, box=[20*i, 0, 20*i+10, 12])


def obs(i, before, after=None, status="agrees"):
    return audit.Reading(before, tuple(ref(i, before)["box"]), status if after is None else "differs",
                         before if after is None else after)


class DigitScoringTests(unittest.TestCase):
    def test_pins_and_mutation(self):
        for pin in (audit.MANIFEST, audit.METADATA, audit.PAGES, audit.OBSERVATIONS, audit.SUMMARY):
            self.assertRegex(pin, r"^[0-9a-f]{64}$")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"synthetic"
            path.write_bytes(b"invented")
            pin = sha256(b"invented").hexdigest()
            self.assertEqual(audit.sealed(path, pin), b"invented")
            path.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                audit.sealed(path, pin)

    def test_errors_cannot_disappear_from_denominator(self):
        targets = ("০২", "৩0", "৮৯", "12", "003", "৪০", "5", "ABC", "৪০")
        expected = [ref(i, text) for i, text in enumerate(targets)]
        readings = [obs(0, "০২", "০৩"), obs(1, "30", "৩0"), obs(2, "৮৮"), obs(3, "৯2", "22"),
                    obs(4, "0X3", status="inconclusive"), obs(5, "৪", status="unselected"),
                    obs(7, "ABC", "123"), obs(8, "৪০"), obs(9, "90", "91")]
        distinct = defaultdict(set)
        n = audit.score_page(expected, readings, distinct)
        for key, total in dict(words=9, controls=1, numbers=8, missed=1, extras=1,
                               raw_exact=2, proposed_exact=2, raw_values=3, raw_script=1,
                               raw_value=1, raw_value_and_script=1, raw_length=1,
                               raw_non_digit_or_missing=2, leading=2, raw_pages=0, proposed_pages=0,
                               useful=1, regressions=1, different_wrong=1, false_agreements=1,
                               unresolved=3, extra_suggestions=1, control_suggestions=1).items():
            self.assertEqual(n[key], total, key)
        self.assertEqual(len(distinct["strings"]), 7)

    def test_position_only_order_and_non_unique_matches(self):
        expected = [ref(0, "02"), ref(1, "03")]
        reversed_order = [obs(1, "03"), obs(0, "02")]
        self.assertEqual(audit.align(expected, reversed_order), {0: 1, 1: 0})
        self.assertEqual(audit.score_page(expected, reversed_order, defaultdict(set))["raw_pages"], 0)
        self.assertEqual(audit.align(expected, [obs(0, "03"), obs(1, "02")]), {0: 0, 1: 1})
        self.assertEqual(audit.align(expected, [obs(0, "02"), obs(0, "03")]), {})
        self.assertEqual(audit.align(expected*2, reversed_order), {})
        half = audit.Reading("02", (0, 0, 5, 12), "agrees", "02")
        self.assertEqual(audit.align(expected, [half]), {0: 0})

    def test_reused_crops_and_identifiers(self):
        decisions = {"a": (20, 12, [obs(0, "৪2", "৪৩")])}
        page = dict(pair=1, member=1, gold=[dict(words=[dict(text="৪৩", box=[0, 10, 10, 22])])],
                    bands=[dict(id="a", bounds=[0, 10, 20, 22])])
        result = audit.score([dict(page, format=f) for f in ("png", "tiff")], decisions)
        self.assertEqual(result["counts"]["all"]["useful"], 2)
        self.assertEqual(result["counts"]["all"]["proposed_pages"], 2)
        self.assertEqual(result["distinct"]["useful"], 1)
        self.assertEqual(result["distinct"]["source_pages"], 1)
        with self.assertRaises(ValueError):
            audit.place(page["bands"] * 65, decisions)
        with self.assertRaises(ValueError):
            audit.score([], decisions)

    def test_excludes_labels_and_fails_closed_without_references(self):
        word = dict(text="1", box=dict(bounds=[0, 0, 1, 1]))
        result = dict(omitted_words=0, line_conflicts=[],
                      items=[dict(word_index=0, status="inconclusive", reason="unavailable")])
        with patch.object(audit.digits, "compare_page", return_value=result) as check:
            with self.assertRaises(ValueError):
                audit.check_crop(1, 1, b"\0", [word])
            self.assertEqual(check.call_args.args[:-1], (1, 1, b"\0", [dict(text="1", words=[word])]))
