"""Synthetic, in-memory controls for the offline pilot evaluator."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from bench.pilot import evaluate, roster_digest


def line(*tokens, y=5):
    words = [dict(text=t, box=[5+40*i, y, 41+40*i, y+15]) for i, t in enumerate(tokens)]
    return dict(text=" ".join(tokens), box=[0, y, 256, y+15], words=words)


def reference(n, lines, fields):
    return dict(id=f"p{n}", document=f"form{n//2}", sha256=sha256(f"source-{n}".encode()).hexdigest(),
                width=256, height=120, language="mixed", format="png", layout="invoice",
                lines=lines, fields=fields)


def answer(ref, **changes):
    row = dict(id=ref["id"], sha256=ref["sha256"], status="ok", page_flag=False,
               flags=[], lines=deepcopy(ref["lines"]))
    row.update(changes)
    return row


def inputs(refs, rows):
    roster = dict(version="pilot-v1", pages=refs)
    run = dict(version="pilot-v1", revision="scripted-v1", roster_sha256=roster_digest(roster), pages=rows)
    return roster, run


def score(ref, **changes):
    return evaluate(*inputs([ref], [answer(ref, **changes)]))


class PilotTests(unittest.TestCase):
    def test_document_resampling_keeps_dependent_pages_together(self):
        refs = [reference(i, [line("ticket")], []) for i in range(4)]
        # Each two-page document has one exact observation and one missing.
        rows = [answer(refs[0]), answer(refs[2])]
        result = evaluate(*inputs(refs, rows), resamples=100)["bootstrap"]
        self.assertEqual(result["documents"], 2)
        self.assertEqual(result["word_accuracy"], dict(defined=100, p025=.5, p975=.5))
        self.assertEqual(result["word_accuracy"], result["page_accuracy"])
        first = evaluate(*inputs(refs, rows[:1]), resamples=100)
        second = evaluate(*inputs(refs[::-1], rows[:1]), resamples=100)
        self.assertEqual(first["bootstrap"], second["bootstrap"])
        self.assertEqual(first["bootstrap"]["page_accuracy"], dict(defined=100, p025=0, p975=.5))
        blank = reference(2, [], [])
        mixed = evaluate(*inputs([refs[0], blank], rows[:1]), resamples=100)["bootstrap"]
        self.assertLess(mixed["word_accuracy"]["defined"], 100)
        self.assertIsNone(mixed["word_accuracy"]["p025"])
        for invalid in (False, 1, 99, 10001):
            with self.assertRaises(ValueError):
                evaluate(*inputs(refs, rows), resamples=invalid)
        with self.assertRaises(ValueError):
            evaluate(*inputs(refs[:2], []), resamples=100)

    def test_five_hundred_sources_and_all_denominators(self):
        refs, rows = [], []
        for n in range(500):
            lang = ("bn", "en", "mixed")[n % 3]
            number = str(n).zfill(4)
            if lang != "en":
                number = number.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
            label = "নম্বর" if lang == "bn" else "Reference"
            ref = reference(n, [line(label, number)], [[0, 1, 2]])
            ref.update(language=lang, layout=("invoice", "receipt")[n % 2],
                       format=("png", "jpeg", "pdf-text", "tiff", "pdf-scan")[n % 5])
            refs.append(ref)
            if n < 475:
                rows.append(answer(ref))
            elif n < 490:
                rows.append(answer(ref, status="timeout", lines=[], page_flag=True))
        roster, run = inputs(refs, list(reversed(rows)))
        frozen = deepcopy((roster, run))
        report = evaluate(roster, run)
        self.assertEqual((roster, run), frozen)
        counts = report["total"]
        self.assertEqual([counts[k] for k in ("pages", "words", "lines", "numeric_fields")],
                         [500, 1000, 500, 500])
        self.assertEqual([counts[k] for k in ("exact_pages", "exact_words", "exact_lines",
                                              "exact_numeric_fields")], [475, 950, 475, 475])
        self.assertEqual((counts["word_accuracy"], counts["page_accuracy"], counts["word_precision"]),
                         (.95, .95, 1))
        self.assertEqual([counts[k] for k in ("status_missing", "status_timeout", "failed_pages",
                                              "silent_numeric_errors", "numeric_omitted")], [10, 15, 25, 10, 25])
        self.assertEqual(report["pages"]["p499"]["status"], "missing")
        self.assertEqual(report["by_format"]["tiff"]["missing_words"], 10)
        self.assertEqual(report["by_language"]["mixed"]["pages"], 166)
        self.assertEqual(report["by_layout"]["receipt"]["pages"], 250)
        self.assertEqual(len(report["by_document"]), 250)
        for group in ("by_format", "by_language", "by_layout", "by_document"):
            self.assertEqual(sum(c["exact_words"] for c in report[group].values()), 950)

    def test_nfc_is_exact_but_case_spacing_and_punctuation_matter(self):
        ref = reference(0, [line("café", "বই।")], [])
        self.assertEqual(score(ref, lines=[line("cafe\u0301", "বই।")])["total"]["exact_pages"], 1)
        for first, second in [("Café", "বই।"), ("café", "বই.")]:
            c = score(ref, lines=[line(first, second)])["total"]
            self.assertEqual((c["located_words"], c["exact_words"], c["exact_pages"]), (2, 1, 0))
        obs = line("café", "বই।")
        obs["text"] = "café  বই।"
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["exact_words"], c["exact_lines"], c["exact_pages"]), (2, 0, 0))

    def test_match_uses_neither_text_nor_order_to_improve_score(self):
        row = line("Alpha", "Bravo")
        row["words"][1]["box"] = list(row["words"][0]["box"])
        ref = reference(0, [row], [])
        obs = deepcopy(row)
        obs["text"] = "Bravo Alpha"
        obs["words"].reverse()
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["located_words"], c["exact_words"]), (2, 0))
        row = line("repeat", "repeat")
        ref = reference(0, [row], [])
        obs = deepcopy(row)
        obs["words"].reverse()
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["exact_words"], c["unordered_words"], c["exact_lines"]), (2, 2, 0))

    def test_line_order_membership_and_extra_emission(self):
        ref = reference(0, [line("A"), line("A", y=30)], [])
        c = score(ref, lines=list(reversed(ref["lines"])))["total"]
        self.assertEqual((c["unordered_lines"], c["exact_lines"], c["exact_pages"]), (2, 2, 0))
        obs = line("A", "A")
        obs["box"][3] = 45
        obs["words"][1]["box"] = [5, 30, 41, 45]
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["exact_words"], c["wrong_line_words"], c["exact_pages"]), (2, 2, 0))
        c = score(ref, lines=[*ref["lines"], line("A", y=60)])["total"]
        self.assertEqual((c["extra_lines"], c["extra_words"], c["word_precision"], c["exact_pages"]),
                         (1, 1, 2/3, 0))

    def test_blank_controls_and_empty_predictions(self):
        blank = reference(0, [], [])
        c = score(blank)["total"]
        self.assertEqual((c["exact_pages"], c["word_accuracy"], c["word_precision"]), (1, None, None))
        c = score(blank, status="unsupported")["total"]
        self.assertEqual((c["exact_pages"], c["raw_exact_pages"], c["failed_pages"]), (0, 0, 1))
        c = score(blank, lines=[line("৭", "007")])["total"]
        self.assertEqual((c["numeric_extra"], c["silent_numeric_errors"], c["extra_words"]), (2, 2, 2))
        ref = reference(0, [line("ক", "42")], [[0, 1, 2]])
        c = evaluate(*inputs([ref], []))["total"]
        self.assertEqual((c["missing_words"], c["numeric_omitted"], c["silent_numeric_errors"]), (2, 1, 1))

    def test_all_failure_types_and_whole_page_referral(self):
        ref = reference(0, [line("ঠিক", "42")], [[0, 1, 2]])
        for status in ("timeout", "failed", "rejected", "cancelled", "unsupported", "overflow"):
            for flagged in (True, False):
                c = score(ref, status=status, page_flag=flagged, lines=[])["total"]
                self.assertEqual((c["missing_words"], c["numeric_omitted"], c["raw_exact_pages"]), (2, 1, 0))
                self.assertEqual(c["covered_numeric_errors"], int(flagged))
                self.assertEqual(c["silent_numeric_errors"], int(not flagged))
        for status in ("ok", "review"):
            c = score(ref, status=status, page_flag=True)["total"]
            self.assertEqual((c["raw_exact_words"], c["raw_exact_pages"], c["raw_exact_numeric_fields"]),
                             (2, 1, 1))
            self.assertEqual((c["exact_words"], c["exact_pages"], c["exact_numeric_fields"]), (0, 0, 0))
            self.assertIsNone(c["word_precision"])


class PilotNumericTests(unittest.TestCase):
    def test_changed_number_annotations(self):
        for want, got, kinds in (("০০৭", "007", {"script"}), ("+12", "−12", {"sign"}),
                                 ("০০৭", "৭", {"leading_zero"}), ("0৪3", "০4৩", {"script"}),
                                 ("12.34", "1.234", {"separator"}), ("−০০৭.১১", "+7,11",
                                                                     {"script", "sign", "separator", "leading_zero"}),
                                 ("A3", "A৪", {"script"}), ("12", "1²", {"script"}),
                                 ("2026-12-17", "20261217", {"separator"})):
            with self.subTest(expected=want, actual=got):
                ref = reference(0, [line(want)], [[0, 0, 1]])
                result = score(ref, lines=[line(got)])
                event, = result["pages"]["p0"]["events"]
                self.assertTrue(kinds <= set(event["kinds"]))
                self.assertEqual((event["field"], event["observed"], event["covered"]),
                                 ([0, 0, 1], [[0, 0]], False))
                self.assertEqual(result["total"]["exact_numeric_fields"], 0)

    def test_split_merged_misplaced_and_duplicate(self):
        one = reference(0, [line("৩৪৫৬")], [[0, 0, 1]])
        split = line("৩৪", "৫৬")
        split["words"][0]["box"] = [5, 5, 23, 20]
        split["words"][1]["box"] = [23, 5, 41, 20]
        report = score(one, lines=[split])
        c = report["total"]
        self.assertEqual((c["numeric_split"], c["numeric_errors"], c["exact_numeric_fields"]), (1, 1, 0))
        self.assertEqual(report["pages"]["p0"]["events"][0]["observed"], [[0, 0], [0, 1]])
        two = reference(0, [line("৩৪", "৫৬")], [[0, 0, 1], [0, 1, 2]])
        merged = line("৩৪৫৬")
        merged["words"][0]["box"] = [5, 5, 81, 20]
        c = score(two, lines=[merged])["total"]
        self.assertEqual((c["numeric_merged"], c["numeric_errors"], c["numeric_extra"]), (2, 2, 0))
        self.assertEqual(c["numeric_misread"], 0)
        duplicate = line("৩৪৫৬", "৩৪৫৬")
        duplicate["words"][1]["box"] = [5, 5, 41, 20]
        c = score(one, lines=[duplicate])["total"]
        self.assertEqual((c["numeric_extra"], c["numeric_errors"], c["numeric_split"]), (1, 1, 0))
        shifted = line("৩৪৫৬")
        shifted["words"][0]["box"] = [23, 5, 59, 20]
        c = score(one, lines=[shifted])["total"]
        self.assertEqual((c["numeric_misplaced"], c["located_words"], c["numeric_errors"]), (1, 0, 1))
        shifted["words"][0]["box"] = [105, 5, 141, 20]
        c = score(one, lines=[shifted])["total"]
        self.assertEqual((c["numeric_omitted"], c["numeric_extra"], c["numeric_reassigned"]), (1, 1, 1))

    def test_swapped_positions_review_and_partial_warning(self):
        ref = reference(0, [line("এক", "01", "02")], [[0, 1, 2], [0, 2, 3]])
        obs = line("এক", "02", "01")
        c = score(ref, lines=[obs], flags=[[45, 5, 81, 20]])["total"]
        self.assertEqual((c["numeric_reassigned"], c["numeric_errors"], c["covered_numeric_errors"],
                          c["silent_numeric_errors"], c["numeric_flag_coverage"]), (2, 2, 1, 1, .5))
        c = score(ref, lines=[obs], flags=[[45, 5, 80, 20], [121, 5, 140, 20]])["total"]
        self.assertEqual((c["covered_numeric_errors"], c["silent_numeric_errors"]), (0, 2))
        c = score(ref, flags=[[45, 5, 81, 20]])["total"]
        self.assertEqual((c["exact_words"], c["exact_numeric_fields"], c["exact_pages"],
                          c["raw_exact_words"], c["raw_exact_pages"]), (2, 1, 0, 3, 1))

    def test_declared_multiword_span_and_separate_sign(self):
        ref = reference(0, [line("Due", "−", "০০১", ".", "৫০")], [[0, 1, 5]])
        c = score(ref, flags=[[45, 5, 81, 20]])["total"]
        self.assertEqual((c["raw_exact_numeric_fields"], c["exact_numeric_fields"],
                          c["delivered_words"], c["reviewed_numeric_fields"]), (1, 0, 1, 1))
        obs = line("Due", "+", "০০১", ".", "৫০")
        c = score(ref, lines=[obs], flags=[[45, 5, 81, 20]])["total"]
        self.assertEqual((c["numeric_sign"], c["silent_numeric_errors"]), (1, 1))
        c = score(ref, lines=[obs], flags=[[45, 5, 201, 20]])["total"]
        self.assertEqual((c["numeric_sign"], c["covered_numeric_errors"]), (1, 1))
        obs["text"] = "Due ০০১ . ৫০"
        del obs["words"][1]
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["numeric_omitted"], c["numeric_sign"], c["numeric_errors"]), (1, 1, 1))

    def test_added_sign_before_an_intact_number(self):
        ref = reference(0, [line("Due", "42")], [[0, 1, 2]])
        obs = line("Due", "−", "42")
        obs["words"][1]["box"] = [41, 5, 45, 20]
        obs["words"][2]["box"] = [45, 5, 81, 20]
        report = score(ref, lines=[obs], flags=[[45, 5, 81, 20]])
        event, = report["pages"]["p0"]["events"]
        self.assertEqual((event["kinds"], event["covered"]), (["misread", "sign"], False))
        self.assertEqual(event["observed"], [[0, 1], [0, 2]])
        self.assertEqual(report["total"]["raw_exact_numeric_fields"], 0)

    def test_conflicting_line_and_unboxed_number(self):
        ref = reference(0, [line("Total", "007")], [[0, 1, 2]])
        obs = deepcopy(ref["lines"][0])
        obs["text"] = "Total ০০৭"
        c = score(ref, lines=[obs], flags=[[45, 5, 81, 20]])["total"]
        self.assertEqual((c["numeric_line_conflict"], c["numeric_script"], c["covered_numeric_errors"]),
                         (1, 1, 1))
        obs["text"] = "Total 007 008"
        result = score(ref, lines=[obs], flags=[obs["box"]])
        event, = result["pages"]["p0"]["events"]
        self.assertEqual((event["field"], event["observed"], event["conflict_lines"]), (None, [], [0]))
        self.assertTrue(event["covered"])
        self.assertEqual(result["total"]["numeric_extra"], 1)
        obs["text"] = "Total 007"
        obs["words"][1]["text"] = "OOI"
        c = score(ref, lines=[obs])["total"]
        self.assertEqual((c["numeric_line_conflict"], c["numeric_errors"], c["numeric_extra"]), (1, 1, 0))

    def test_insertions_inside_a_labelled_value_need_their_own_coverage(self):
        ref = reference(0, [line("1", "000")], [[0, 0, 2]])
        boxes = [w["box"] for w in ref["lines"][0]["words"]]
        for mark in (".", ","):
            obs = line("1", "000")
            obs["text"] = f"1 {mark} 000"
            counts = score(ref, lines=[obs], flags=boxes)["total"]
            self.assertEqual((counts["numeric_line_conflict"], counts["numeric_separator"],
                              counts["raw_exact_numeric_fields"], counts["silent_numeric_errors"]),
                             (1, 1, 0, 1))
            c = score(ref, lines=[obs], flags=[obs["box"]])["total"]
            self.assertEqual(c["covered_numeric_errors"], 1)
            obs = line("1", mark, "000")
            obs["words"][1]["box"] = [41, 5, 45, 20]
            obs["words"][2]["box"] = boxes[1]
            report = score(ref, lines=[obs], flags=boxes)
            event, = report["pages"]["p0"]["events"]
            self.assertFalse(event["covered"])
            self.assertEqual(event["observed"], [[0, 0], [0, 1], [0, 2]])
            self.assertEqual(report["total"]["delivered_words"], 0)
            c = score(ref, lines=[obs], flags=boxes+[obs["words"][1]["box"]])["total"]
            self.assertEqual(c["covered_numeric_errors"], 1)

    def test_disputed_prefix_is_not_covered_by_the_following_number(self):
        ref = reference(0, [line("Due", "42")], [[0, 1, 2]])
        obs = line("Due", "42")
        obs["text"] = "− 42"
        flag = [obs["words"][1]["box"]]
        result = score(ref, lines=[obs], flags=flag)
        event, = result["pages"]["p0"]["events"]
        self.assertFalse(event["covered"])
        self.assertIn("sign", event["kinds"])
        self.assertEqual(event["observed"], [[0, 0], [0, 1]])
        obs["text"] = "-77 42"
        c = score(ref, lines=[obs], flags=flag)["total"]
        self.assertEqual((c["covered_numeric_errors"], c["numeric_extra"],
                          c["silent_numeric_errors"]), (0, 1, 1))

    def test_ambiguous_extra_on_an_empty_source_needs_the_whole_line(self):
        ref = reference(0, [], [])
        obs = line("999")
        obs["text"] = "X 123"
        c = score(ref, lines=[obs], flags=[obs["words"][0]["box"]])["total"]
        self.assertEqual((c["numeric_extra"], c["silent_numeric_errors"]), (1, 1))
        self.assertEqual(score(ref, lines=[obs], flags=[obs["box"]])["total"]["covered_numeric_errors"], 1)


class PilotValidationTests(unittest.TestCase):
    def setUp(self):
        self.ref = reference(0, [line("ক", "৭")], [[0, 1, 2]])
        self.obs = answer(self.ref)

    def test_canonical_pin_and_identity(self):
        roster, run = inputs([self.ref], [self.obs])
        data = json.dumps(roster, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.assertEqual(sha256(data).hexdigest(), run["roster_sha256"])
        for change in (dict(version="other"), dict(revision=""), dict(roster_sha256="e"*64),
                       dict(pages=[dict(self.obs, id="foreign")]), dict(pages=[self.obs]*2),
                       dict(pages=[dict(self.obs, sha256="b"*64)]), dict(pages=[dict(self.obs, revision="bad")])):
            with self.assertRaises(ValueError):
                evaluate(roster, dict(run, **change))
        self.ref["layout"] = "changed"
        with self.assertRaises(ValueError):
            evaluate(roster, run)
        for row in (dict(self.ref, id="p2"), dict(self.ref, sha256="c"*64)):
            with self.assertRaises(ValueError):
                evaluate(*inputs([self.ref, row], [self.obs]))
        with self.assertRaises(ValueError):
            evaluate(*inputs([], []))

    def test_invalid_labels_and_limits(self):
        for fields in (None, [], [[True, 1, 2]], [[0, 1, 1]], [[0, 0, 1]], [[0, 1, 3]],
                       [[0, -1, 2]], [[0, 1, 2], [0, 1, 2]], [[0, 0, 2], [0, 1, 2]]):
            with self.assertRaises(ValueError):
                evaluate(*inputs([dict(self.ref, fields=fields)], []))
        for change in (dict(width=0), dict(height=True), dict(width=16385), dict(document=None),
                       dict(format="pdf"), dict(language="other"), dict(layout=""),
                       dict(sha256="A"*64), dict(lines=[dict(line("ক", "৭"), text="ক ৭ ৪")]),
                       dict(lines=[line("ক", "৭")]*257), dict(lines=[dict(line("A"), words=[])])):
            with self.assertRaises(ValueError):
                evaluate(*inputs([dict(self.ref, **change)], []))
        with self.assertRaises(ValueError):
            inputs([self.ref]*10_001, [])

    def test_malformed_success_and_partial_failure_fail_closed(self):
        for change in (dict(lines=None), dict(status="review"), dict(status="timeout"),
                       dict(status="bad"), dict(page_flag=1), dict(flags=[[1, 2, 500, 4]]),
                       dict(lines=[line("A")]*257), dict(lines=[line("x"*513)]),
                       dict(lines=[line("A\nB")]), dict(lines=[line("  ")]),
                       dict(lines=[dict(line("A"), box=[[0, 0], [60, 20], [0, 20]])]),
                       dict(lines=[dict(line("A"), words=[line("A")["words"][0]]*2049)]),
                       dict(lines=[dict(line("A"), words=[dict(text="a", box=[0, 0, 20, 30])])])):
            with self.assertRaises(ValueError):
                score(self.ref, **change)

    def test_cli_counts_only_strict_json_and_pins(self):
        roster, run = inputs([self.ref], [self.obs])
        with tempfile.TemporaryDirectory() as folder:
            src, obs = Path(folder)/"roster.json", Path(folder)/"run.json"
            src.write_text(json.dumps(roster), encoding="utf-8")
            command = [sys.executable, "-B", "-S", "-m", "bench.pilot", str(src), str(obs)]

            def invoke(data, *args):
                obs.write_bytes(data)
                return subprocess.run(command + list(args), capture_output=True, check=False)

            data = json.dumps(run).encode("utf-8")
            good = invoke(data, "--revision", run["revision"], "--roster-sha256", run["roster_sha256"])
            self.assertEqual(good.returncode, 0)
            output = json.loads(good.stdout)
            self.assertEqual(output["total"]["exact_pages"], 1)
            self.assertFalse({"roster_sha256", "by_document", "pages"} & output.keys())
            private = json.loads(invoke(data, "--details").stdout)
            self.assertEqual(private, evaluate(roster, run))
            for bad in (b"\xff", data+b"{}", data.replace(b'"ok"', b'NaN'),
                        data.replace(b'"ok"', b'Infinity'), data.replace(b'"ok"', b'1.0'),
                        data.replace(b'"ok"', b'123456789'),
                        data.replace(b'"status":', b'"status": "failed", "status":'),
                        data.replace(b'"text":', b'"text": "leak", "text":')):
                result = invoke(bad)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(result.stderr, b"Cannot verify the pilot inputs.\n")
            self.assertNotEqual(invoke(data, "--revision", "stale").returncode, 0)
            self.assertNotEqual(invoke(data, "--roster-sha256", "a"*64).returncode, 0)
