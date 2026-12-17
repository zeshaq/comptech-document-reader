"""Fresh controls and stand-ins only. Never run an amount method on the panel here."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from io import StringIO
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bench.amounts import __main__, design, render, score
from reader.extraction import extract_page


def example():
    case = design.Case("fixed", "bangla", "Sans-Regular", "lossless", "amount", "digit",
                       "clear", 27, "BDT", ("BDT",), (), "০১,২৩,০০৭.৯০", "০১,২৩,০০৮.৯০", False)
    area = (148, 60, 588, 130)
    template = dict(version="fixture", fields=[dict(id="charge", kind="amount", bounds=list(area))],
                    tables=[])
    lines = ((("Payment", (15, 20, 82, 42)),),
             (("Amount:", (20, 76, 89, 99)), ("BDT", (220, 76, 262, 100)),
              (case.printed, (275, 74, 434, 103))))
    pixels = bytearray([255]) * (render.WIDTH*render.HEIGHT)
    for line in lines:
        for _, (x, y, _, _) in line:
            pixels[y*render.WIDTH+x] = 0
    return render.Sheet(case, bytes(pixels), template, lines, area)


def reviewer(status="inconclusive", candidate=None, change=lambda _: None):
    def review(page, width, height, pixels, *, template, check_amounts):
        if check_amounts is not True:
            raise AssertionError("Missing opt-in")
        result = extract_page(page, width, height, pixels, template=template)
        checks = dict(method="printed-amount-v1", page=1, copy_version=design.VERSION, items=[])
        reply = dict(extraction=result, amount_checks=checks, issues=[])
        if result["fields"]:
            value = result["fields"][0]
            ids = dict(field_id=value["id"], cell_id=None)
        else:
            value = result["tables"][0]["cells"][-1]
            ids = dict(field_id=None, cell_id="charges.1.1")
        if value["status"] == "observed":
            word, = [w for w in value["words"] if any(c.isdigit() for c in w["text"])]
            item = dict(ids, status=status, line_index=word["line_index"], word_index=word["word_index"])
            checks["items"].append(item)
            if status != "agrees":
                code = "amount_unconfirmed"
                if status == "differs":
                    code = "amount_difference"
                    item["candidate"] = candidate
                else:
                    item["reason"] = "private stand-in reason"
                refs = [[w["line_index"], w["word_index"]] for w in value["words"]]
                reply["issues"].append(dict(ids, code=code, box=deepcopy(value["box"]), refs=refs))
        change(reply)
        return reply
    return review


class PanelTests(unittest.TestCase):
    def test_distinct_magnitudes_and_balanced_cells(self):
        rows = list(design.cases())
        self.assertEqual(rows, list(design.cases()))
        self.assertEqual(Counter(c.group for c in rows), dict(clear=1152, damaged=216, unsupported=216))
        seen = set()
        axes = Counter()
        for c in rows:
            self.assertNotEqual(c.printed, c.altered)
            keys = {abs(Decimal(t.removeprefix("৳").replace(",", "").replace("−", "-")))
                    for t in (c.printed, c.altered)}
            self.assertTrue(seen.isdisjoint(keys))
            seen.update(keys)
            if c.group == "clear":
                axes[c.layout, c.kind, c.script, c.face, c.capture, c.edit] += 1
                self.assertEqual(any(ch in design.BANGLA for ch in c.printed), c.script != "ascii")
                self.assertEqual(any(ch in design.ASCII for ch in c.printed), c.script != "bangla")
                if c.edit in ("script", "grouping", "leading_zero"):
                    self.assertEqual(len(keys), 1)
        self.assertEqual((len(axes), set(axes.values())), (1152, {1}))
        self.assertEqual(len(seen), 2587)

    def test_shared_raster_and_geometry_without_exposing_the_answer(self):
        sheet = example()
        original = deepcopy(sheet)
        seen = []
        def scripted(page, w, h, pixels, **kw):
            self.assertIs(pixels, sheet.pixels)
            self.assertEqual(set(kw), {"template", "check_amounts"})
            seen.append(deepcopy(page))
            token = page["lines"][1]["words"][2]["text"]
            run = (reviewer("agrees") if token == sheet.case.printed
                   else reviewer("differs", sheet.case.printed))
            return run(page, w, h, pixels, **kw)
        summary = score.summarize([sheet], scripted)
        self.assertEqual(original, sheet)
        self.assertEqual(len(seen), 2)
        self.assertNotIn(sheet.case.printed, json.dumps(seen[1], ensure_ascii=False))
        self.assertEqual([p["lines"][1]["words"][2]["box"] for p in seen],
                         [seen[0]["lines"][1]["words"][2]["box"]]*2)
        row = summary["groups"]["clear"]
        self.assertEqual(row["paired"], dict(pairs=1, both_decisive=1, conflicting_proposals=0,
                                              discriminated=1))
        self.assertEqual((row["changed"]["exact_suggestions"], row["changed"]["linked_warnings"]), (1, 1))
        self.assertEqual(row["correct"]["correct_amount_warnings"], 0)
        self.assertNotIn(sheet.case.printed, json.dumps(summary, ensure_ascii=False))

    def test_wrong_suggestion_normalized_spelling_and_false_agreement(self):
        sheet = example()
        for candidate in ("0123007.90", "01,23,007.90", "private-candidate"):
            report = score.summarize([sheet], reviewer("differs", candidate))
            self.assertNotIn(candidate, json.dumps(report, ensure_ascii=False))
            row = report["groups"]["clear"]
            self.assertEqual(row["changed"]["wrong_suggestions"], 1)
            self.assertEqual(row["changed"]["exact_suggestions"], 0)
            self.assertEqual(row["correct"]["correct_amount_warnings"], 1)
        row = score.summarize([sheet], reviewer("agrees"))["groups"]["clear"]
        self.assertEqual(row["paired"]["conflicting_proposals"], 1)
        self.assertEqual(row["changed"]["false_agreements"], 1)
        self.assertEqual(row["changed"]["changed_without_link"], 1)
        self.assertEqual(row["changed"]["combined_none"], 1)

    def test_warning_coverage_is_separate_from_link_and_suggestion(self):
        sheet = example()
        def partial(reply):
            word = reply["extraction"]["fields"][0]["words"][1]
            reply["issues"][0]["box"] = word["box"]
        result = score.observe(sheet, True, reviewer("differs", sheet.case.printed, partial))
        self.assertEqual((result.state, result.proposal), ("differs", sheet.case.printed))
        self.assertEqual((result.link_fault, result.linked, result.amount), (True, False, "partial"))
        def other(reply):
            reply["issues"][0]["refs"] = [[1, 2]]
            reply["issues"].append(dict(code="unconfirmed", box=reply["issues"][0]["box"]))
        row = score.summarize([sheet], reviewer(change=other))["groups"]["clear"]["correct"]
        self.assertEqual((row["amount_full"], row["link_faults"], row["linked_warnings"]), (1, 1, 0))
        self.assertEqual((row["newly_marked"], row["newly_full"]), (0, 0))
        result = score.observe(sheet, True, reviewer(change=lambda r: r["issues"].clear()))
        self.assertEqual((result.state, result.link_fault, result.combined), ("inconclusive", True, "none"))

    def test_malformed_replies_and_reader_failures_keep_both_denominators(self):
        sheet = example()
        def broken(*args, **kwargs):
            raise RuntimeError("private exception")
        for change in (lambda r: r["amount_checks"].update(page=True),
                       lambda r: r["amount_checks"]["items"][0].update(line_index=True),
                       lambda r: r["amount_checks"]["items"][0].update(field_id="wrong"),
                       lambda r: r["amount_checks"]["items"][0].update(word_index=1),
                       lambda r: r["amount_checks"]["items"][0].update(candidate="wrong"),
                       lambda r: r["amount_checks"]["items"].extend(r["amount_checks"]["items"]),
                       lambda r: r["extraction"]["fields"][0]["words"][1].update(word_index=2.0)):
            self.assertEqual(score.observe(sheet, True, reviewer(change=change)).state, "invalid_reply")
        missing = reviewer(change=lambda r: r["amount_checks"]["items"].clear())
        self.assertEqual(score.observe(sheet, False, missing).state, "missing_check")
        report = score.summarize([sheet], broken)
        self.assertNotIn("private", json.dumps(report))
        for key in ("correct", "changed"):
            arm = report["groups"]["clear"][key]
            self.assertEqual((arm["attempts"], arm["call_failed"], arm["combined_none"]), (1, 1, 1))

    def test_unassigned_and_stale_evidence_cannot_claim_coverage(self):
        sheet = example()
        def omit(reply):
            reply["extraction"]["fields"].clear()
            reply["amount_checks"]["items"].clear()
            reply["issues"].clear()
        self.assertEqual(score.observe(sheet, True, reviewer(change=omit)).state, "unassigned")
        for change in (dict(page=True), dict(copy_version="stale"), dict(coordinates="mm"),
                       dict(bounds=[148.0, 60, 588, 130])):
            with self.subTest(change=change):
                def tamper(reply):
                    reply["issues"][0]["box"].update(change)
                result = score.observe(sheet, True, reviewer(change=tamper))
                self.assertEqual((result.amount, result.linked, result.link_fault), ("none", False, True))
        def mutate(page, *args, **kwargs):
            reply = reviewer()(page, *args, **kwargs)
            page["page"] = True
            return reply
        self.assertEqual(score.observe(sheet, True, mutate).state, "invalid_reply")

    def test_preflight_and_second_digest_before_releasing_the_report(self):
        sheet = example()
        actual = score.summarize([sheet], reviewer())["design_sha256"]
        def never(*args, **kwargs):
            self.fail("An unverified input reached the reader")
        module = SimpleNamespace(review_page=never)
        with patch.dict(sys.modules, {"reader.observations": module}), \
             patch.object(score, "manifest", return_value={"design_sha256": actual}), \
             patch.object(score, "cases", return_value=[sheet.case]), \
             patch.object(score, "render", return_value=sheet) as renderer:
            with self.assertRaises(ValueError):
                score.evaluate("0"*64)
            renderer.assert_not_called()
            module.review_page = reviewer()
            self.assertEqual(score.evaluate(actual)["groups"]["clear"]["correct"]["linked_warnings"], 1)
            renderer.return_value = replace(sheet, pixels=bytes(len(sheet.pixels)))
            with self.assertRaises(ValueError):
                score.evaluate(actual)

    def test_design_cli_cannot_observe_an_amount(self):
        data = dict(version=design.VERSION, design_sha256="1"*64, pairs={"clear": 1})
        output = StringIO()
        with patch.object(sys, "argv", ["bench.amounts", "--design"]), redirect_stdout(output), \
             patch.object(__main__, "manifest", return_value=data), \
             patch.object(__main__, "evaluate") as run:
            __main__.main()
        run.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), data)

    def test_captures_and_ruled_owners_with_existing_extraction_only(self):
        try:
            from PIL import features
        except ImportError:
            self.skipTest("Requires Pillow")
        if not features.check("raqm") or not all((render.FONTS / (font+".ttf")).exists()
                                                 for font in render.HASHES):
            self.skipTest("Requires RAQM and Noto")
        controls = {}
        for source in design.cases():
            key = source.layout, source.capture, source.condition
            controls.setdefault(key, source)
        result = score.summarize(map(render.render, controls.values()), reviewer())
        self.assertEqual(len(controls), 42)
        self.assertNotIn("private", json.dumps(result))
        for arm in ("correct", "changed"):
            clear = result["groups"]["clear"][arm]
            self.assertEqual((clear["attempts"], clear["inconclusive"], clear["linked_warnings"]), (6, 6, 6))
            for name, pair in result["controls"].items():
                state = "inconclusive" if name in ("occluded", "attached_currency") else "not_observed"
                self.assertEqual(pair[arm][state], 6)
