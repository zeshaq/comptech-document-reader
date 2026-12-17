"""Matched capture design and bookkeeping. Use stand-ins only for readings."""
from collections import Counter
from dataclasses import replace
from decimal import Decimal
import json
import unittest
from unittest.mock import patch

from bench.amounts import captures, design, render
from test_amount_panel import example, reviewer


def trial(grey, jpeg, *, jpeg_first=False, changed_first=False):
    base = example()
    case = replace(base.case, changed_first=changed_first)
    original = replace(base, case=case)
    copy = replace(original, case=replace(case, capture="jpeg78"), pixels=b"\xfe"+base.pixels[1:])
    pair = (copy, original) if jpeg_first else (original, copy)
    calls = []

    def compare(page, width, height, pixels, **kwargs):
        changed = page["lines"][1]["words"][2]["text"] == case.altered
        is_jpeg = pixels == copy.pixels
        calls.append((is_jpeg, changed))
        fn = (jpeg if is_jpeg else grey)[int(changed)]
        return fn(page, width, height, pixels, **kwargs)

    with patch.object(captures, "sources", return_value=[(case, jpeg_first)]), \
         patch.object(captures, "copies", return_value=pair):
        return captures.measure(compare), calls


class MatchedCaptureTests(unittest.TestCase):
    def test_new_magnitudes_and_balanced_order(self):
        def keys(c):
            return {abs(Decimal(t.removeprefix("৳").replace(",", "").replace("−", "-")))
                    for t in (c.printed, c.altered)}

        old = set().union(*(keys(c) for c in design.cases()))
        self.assertEqual(len(old), 2587)
        seen, factors, order = set(), Counter(), Counter()
        for case, first in captures.sources():
            current = keys(case)
            self.assertTrue(current.isdisjoint(old) and current.isdisjoint(seen))
            self.assertNotEqual(case.printed, case.altered)
            seen.update(current)
            factors[case.layout, case.script, case.face, case.kind, case.edit] += 1
            order[case.edit, first] += 1
        self.assertEqual((len(factors), set(factors.values()), len(seen)), (576, {1}, 862))
        self.assertEqual(order, {(edit, first): 36 for edit in design.EDITS for first in (False, True)})

    def test_grey_rendered_once_before_compression(self):
        try:
            from PIL import features
        except ImportError:
            self.skipTest("Requires Pillow")
        if not features.check("raqm") or not all((render.FONTS / (font+".ttf")).exists()
                                                 for font in render.HASHES):
            self.skipTest("Requires RAQM and Noto")
        case, _ = next(captures.sources())
        with patch.object(render, "render", wraps=render.render) as draw:
            jpeg, original = captures.copies(case, True)
            draw.assert_called_once_with(case)
        self.assertNotEqual(original.pixels, jpeg.pixels)
        self.assertEqual(jpeg, render.render(replace(case, capture="jpeg78")))
        for changed in (False, True):
            self.assertEqual(original.page(changed), jpeg.page(changed))
        self.assertEqual(original.template, jpeg.template)

    def test_execution_order_bound_and_independent_of_transition_direction(self):
        good = reviewer("agrees"), reviewer("differs", example().case.printed)
        unsure = reviewer(), reviewer()
        digests = set()
        for first in (True, False):
            for changed in (True, False):
                result, calls = trial(good, unsure, jpeg_first=first, changed_first=changed)
                digests.add(result["design_sha256"])
                self.assertEqual(calls, [(j, c) for j in (first, not first) for c in (changed, not changed)])
                groups = (result["all"], result["by_script"]["bangla"],
                          result["by_size"]["27"], result["by_layout"]["fixed"])
                for group in groups:
                    self.assertEqual(group["correct_warning"]["jpeg78_only"], 1)
                    self.assertEqual(group["discriminated"]["lossless_only"], 1)
                    self.assertEqual(group["new_warning_reasons"], {"other": 1})
                exported = json.dumps(result, ensure_ascii=False)
                for text in ("private", example().case.printed, example().case.altered):
                    self.assertNotIn(text, exported)
        self.assertEqual(len(digests), 4)
        for before, after, warn, success in ((unsure, good, "lossless_only", "jpeg78_only"),
                                             (good, good, "neither", "both"),
                                             (unsure, unsure, "both", "neither")):
            row = trial(before, after)[0]["all"]
            self.assertEqual((row["correct_warning"][warn], row["discriminated"][success]), (1, 1))

    def test_only_correct_arm_reason_and_checked_links(self):
        def unsure(reason):
            return reviewer(change=lambda r: r["amount_checks"]["items"][0].update(reason=reason))
        good = reviewer("agrees"), reviewer("differs", example().case.printed)
        for reason in captures.REASONS:
            row = trial(good, (unsure(reason), unsure("raw")), changed_first=True)[0]["all"]
            self.assertEqual(row["new_warning_reasons"], {reason: 1})
        wrong = reviewer("differs", "private")
        result, _ = trial(good, (wrong, reviewer("agrees")))
        self.assertEqual(result["all"]["new_warning_reasons"], {"different_spelling": 1})
        self.assertEqual(result["all"]["discriminated"]["lossless_only"], 1)
        self.assertEqual(result["captures"]["jpeg78"]["correct"]["wrong_suggestions"], 1)
        self.assertEqual(result["captures"]["jpeg78"]["changed"]["false_agreements"], 1)
        self.assertNotIn("private", json.dumps(result))
        bad = reviewer("differs", example().case.printed, lambda r: r["issues"][0].update(refs=[]))
        result, _ = trial(good, (good[0], bad))
        self.assertEqual(result["all"]["discriminated"]["lossless_only"], 1)
        arm = result["captures"]["jpeg78"]["changed"]
        self.assertEqual((arm["amount_full"], arm["linked_warnings"], arm["link_faults"]), (1, 0, 1))

    def test_failures_never_count_as_saved_warnings(self):
        def fail(*args, **kwargs):
            raise RuntimeError("private")
        unsure = reviewer(), reviewer()
        for fn, key in ((fail, "call_failed"), (lambda *a, **kw: None, "invalid_reply"),
                        (reviewer(change=lambda r: r["amount_checks"]["items"].clear()), "missing_check"),
                        (reviewer(change=lambda r: r["issues"].clear()), "link_faults")):
            result, calls = trial(unsure, (fn, fn))
            self.assertEqual(len(calls), 4)
            row = result["all"]["correct_warning"]
            self.assertEqual((row["unusable"], row["lossless_only"], sum(row.values())), (1, 0, 1))
            for arm in result["captures"]["jpeg78"].values():
                self.assertEqual((arm["attempts"], arm[key]), (1, 1))
            self.assertNotIn("private", json.dumps(result))

    def test_verify_before_any_call_and_again_before_release(self):
        preflight = dict(version=captures.VERSION, sources=576, design_sha256="a"*64)
        with patch.object(captures, "measure", return_value=preflight) as run:
            with self.assertRaises(ValueError):
                captures.evaluate("b"*64)
            run.assert_called_once_with()
        for change in (dict(sources=575), dict(design_sha256="b"*64)):
            with patch.object(captures, "measure", side_effect=[preflight, preflight | change]):
                with self.assertRaises(ValueError):
                    captures.evaluate("a"*64)
