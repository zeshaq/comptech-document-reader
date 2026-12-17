"""Invented transcript diagnostics with independent edit and cluster checks."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bench.pilot import evaluate, roster_digest
from bench.pilot.text import MAX_CLUSTER_CHARS, MAX_PATTERN, Transcripts


def lines(text):
    result = []
    for i, row in enumerate(text.splitlines()):
        top = 20*i
        words = [dict(text=token, box=[j*10, top, j*10+9, top+9])
                 for j, token in enumerate(row.split())]
        result.append(dict(text=row, box=[0, top, 800, top+10], words=words))
    return result


def study(*examples):
    refs, observed = [], []
    for n, (language, expected, actual) in enumerate(examples):
        identity = dict(id=f"notice-{n}", sha256=sha256(f"invented-{n}".encode()).hexdigest())
        labels = lines(expected)
        fields = [[i, j, j+1] for i, row in enumerate(labels) for j, word in enumerate(row["words"])
                  if any(c.isdigit() for c in word["text"])]
        refs.append(dict(**identity, language=language, format="png", layout="notice", width=800,
                         height=200, document=f"bundle-{n//2}", lines=labels, fields=fields))
        if actual is not None:
            observed.append(dict(**identity, lines=lines(actual), status="ok", flags=[], page_flag=False))
    roster = dict(version="pilot-v1", pages=refs)
    return roster, dict(version="pilot-v1", pages=observed, revision="sample", roster_sha256=roster_digest(roster))


def oracle(a, b):
    """Direct Levenshtein recurrence. Equal insert, delete and substitution cost."""
    prev = list(range(len(b)+1))
    for i, x in enumerate(a):
        row = [i+1]
        for j, y in enumerate(b):
            row.append(min(prev[j]+(x != y), prev[j+1]+1, row[j]+1))
        prev = row
    return prev[-1]


class TranscriptTests(unittest.TestCase):
    def test_edit_counts_vs_independent_dynamic_program(self):
        scorer = Transcripts(False)
        strings = [v for n in range(6) for v in product(("ক", "a"), repeat=n)]
        for a, b in product(strings, repeat=2):
            self.assertEqual(scorer._edits(a, b), oracle(a, b))
        rng = Random(14)
        for n in (31, 32, 33, 63, 64, 65, 127, 128, 129, 256):
            for m in (n//2, n, n+31):
                units = ["ক্ত", "ক", "A", "a", "  ", "৭", "7", ".", "!", "।"]
                a, b = rng.choices(units, k=n), rng.choices(units, k=m)
                self.assertEqual(scorer._edits(a, b), oracle(a, b))
        self.assertEqual(scorer._edits(["x"]*2048, ["y"]*2048), 2048)

    def test_raw_text_is_independent_of_geometry_flags_and_word_claims(self):
        roster, run = study(("en", "North gate", "North gate"))
        item = run["pages"][0]
        item["lines"][0]["words"][0]["text"] = "South"
        item["lines"][0]["words"][1]["box"] = [70, 0, 79, 9]
        item["page_flag"] = True
        item["status"] = "review"
        counts = evaluate(roster, run)["total"]
        self.assertEqual((counts["raw_exact_words"], counts["exact_words"], counts["raw_wer"]), (0, 0, 0))
        roster, run = study(("en", "North gate", "North gate"))
        run["pages"][0]["lines"][0]["text"] = "South gate!"
        counts = evaluate(roster, run)["total"]
        self.assertEqual((counts["raw_exact_words"], counts["raw_word_edits"], counts["raw_wer"]), (2, 2, 1))

    def test_nfc_punctuation_case_script_and_page_order(self):
        for ref, hyp, edits in (
            ("Café", "Cafe\u0301", 0), ("কো", "কো", 0), ("খাতা।", "খাতা৷", 1),
            ("A\u00a0B\nC", "A B  C", 0), ("A\nB", "B\nA", 2), ("City", "city", 1),
            ("০০৭", "007", 1), ("Gate!", "Gate", 1), ("A\nB C", "A", 2), ("A", "A\nB C", 2),
        ):
            with self.subTest(ref=ref, hyp=hyp):
                counts = evaluate(*study(("mixed", ref, hyp)))["total"]
                self.assertEqual(counts["raw_word_edits"], edits)
                self.assertEqual(counts["raw_reference_tokens"], len(ref.split()))
                self.assertEqual(counts["raw_transcript_tokens"], len(hyp.split()))
                self.assertEqual(counts["raw_wer"], edits/len(ref.split()))

    def test_pool_page_distances_and_charge_blanks_and_lost_pages(self):
        roster, run = study(("bn", "কাজ", ""), ("bn", "", "কাজ"),
                            ("en", "a b c d", "a b d"), ("mixed", "ক x", None),
                            ("mixed", "অ r", ""))
        run["pages"][-1].update(status="timeout", page_flag=True)
        report = evaluate(roster, run)
        # The first two pages would cancel out if documents were joined before scoring.
        for group in (report["by_language"]["bn"], report["by_document"]["bundle-0"]):
            self.assertEqual((group["raw_word_edits"], group["raw_blank_insertions"], group["raw_wer"]),
                             (2, 1, 2))
        blank = report["pages"]["notice-1"]["counts"]
        self.assertEqual((blank["raw_blank_insertions"], blank["raw_wer"]), (1, None))
        for k in ("notice-3", "notice-4"):
            self.assertEqual(report["pages"][k]["counts"]["raw_word_edits"], 2)
        for group in (report["total"], report["by_format"]["png"], report["by_layout"]["notice"]):
            self.assertEqual((group["raw_reference_tokens"], group["raw_transcript_tokens"]), (9, 4))
            self.assertEqual((group["raw_word_edits"], group["raw_blank_insertions"], group["raw_wer"]),
                             (7, 1, 7/9))
        blank = evaluate(*study(("en", "", "two extras"), ("mixed", "", "")))["total"]
        self.assertEqual((blank["raw_wer"], blank["raw_blank_insertions"], blank["raw_word_edits"]),
                         (None, 2, 2))

    def test_no_segmenter_on_default_or_ineligible_pages(self):
        with patch("bench.evaluate.load_gcer", side_effect=AssertionError("unexpected access")):
            basic = evaluate(*study(("bn", "এক", "দুই")))
            self.assertNotIn("bn_cluster_edits", basic["total"])
            self.assertNotIn("bn_segmenter_revision", basic)
            mixed = evaluate(*study(("mixed", "এক A", "দুই B")), bn_clusters=True)
            self.assertEqual(mixed["total"]["bn_pages"], 0)
            self.assertIsNone(mixed["total"]["bn_cluster_error_rate"])
            self.assertIsNone(mixed["bn_segmenter_revision"])

    def test_bounded_diagnostics_and_unavailable_loader(self):
        args = study(("bn", "আ", "ই"))
        for invalid in (None, 0, 1, "yes"):
            with self.assertRaises(ValueError):
                evaluate(*args, bn_clusters=invalid)
        with patch("bench.evaluate.SOURCE", Path.cwd()):
            for error in (OSError(), subprocess.CalledProcessError(1, "git"), ValueError("stale")):
                with patch("bench.evaluate.load_gcer", side_effect=error), self.assertRaises(ValueError):
                    evaluate(*args, bn_clusters=True)
        with patch("bench.pilot.text.MAX_EDIT_CELLS", 1), self.assertRaises(ValueError):
            evaluate(*study(("en", "a", "b"), ("en", "c", "d")))
        scorer = Transcripts(True)
        with self.assertRaises(ValueError):
            scorer._edits(["a"]*(MAX_PATTERN+1), ["b"]*(MAX_PATTERN+1))
        with self.assertRaises(ValueError):
            scorer._clusters(["ক"*(MAX_CLUSTER_CHARS+1)])
        # Equal ends should cost no edit grid even for very long text.
        self.assertEqual(scorer._edits(["a"]*MAX_PATTERN, ["a"]*MAX_PATTERN+["b"]), 1)

    def test_cli_without_any_sibling_or_git(self):
        with TemporaryDirectory() as root:
            roster, run = study(("bn", "কথা", "ব্যথা"))
            paths = [Path(root)/"ref.json", Path(root)/"out.json"]
            for path, data in zip(paths, (roster, run)):
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            env = dict(os.environ, HOME=root, PATH="")
            cmd = [sys.executable, "-B", "-S", "-m", "bench.pilot", *paths]
            ok = subprocess.run(cmd, env=env, capture_output=True)
            self.assertEqual((ok.returncode, ok.stderr), (0, b""))
            self.assertEqual(json.loads(ok.stdout)["total"]["raw_wer"], 1)
            self.assertNotIn(b"notice-0", ok.stdout)
            bad = subprocess.run([*cmd, "--bn-clusters"], env=env, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual((bad.stdout, bad.stderr), (b"", b"Cannot verify the pilot inputs.\n"))
            # A present but unusable sibling must not print Git diagnostics
            # with the path to the private checkout.
            (Path(root)/"comptech-bengali-ai").mkdir()
            env = dict(os.environ, HOME=root, GIT_DIR=str(Path(root)/"private-repository"))
            bad = subprocess.run([*cmd, "--bn-clusters"], env=env, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual((bad.stdout, bad.stderr), (b"", b"Cannot verify the pilot inputs.\n"))


@unittest.skipUnless((Path.home()/"comptech-bengali-ai").is_dir(), "Local pinned Bengali AI checkout required")
class BanglaTranscriptTests(unittest.TestCase):
    def test_hand_checked_conjuncts_marks_spaces_and_script(self):
        from bench.evaluate import REVISION, load_gcer
        for ref, hyp, count, observed, errors in (
            ("শিক্ষা", "শিখা", 2, 2, 1),          # শি + ক্ষা
            ("ক্ষ্ম প্রশ্ন", "ক্ষ্ম", 4, 1, 3),       # ক্ষ্ম, space, প্র + শ্ন
            ("কর্ম", "ক", 2, 1, 1),                # ক + র্ম
            ("শ্রদ্ধা।", "শ্রদ্ধা৷", 3, 3, 1),     # Preserve the two punctuation forms.
            ("অঙ্ক  ০৭।", "অঙ্ক\n07।", 6, 6, 2),
            ("কো", "কো", 1, 1, 0),
            ("ক্\u200dষ", "ক্\u200cষ", 1, 1, 1),
        ):
            report = evaluate(*study(("bn", ref, hyp)), bn_clusters=True)
            self.assertEqual(report["bn_segmenter_revision"], REVISION)
            total = report["total"]
            self.assertEqual((total["bn_reference_clusters"], total["bn_transcript_clusters"],
                              total["bn_cluster_edits"]), (count, observed, errors))
            self.assertEqual(total["bn_cluster_error_rate"], errors/count)
        self.assertEqual(load_gcer().seg("শিক্ষা প্রশ্ন"), ["শি", "ক্ষা", " ", "প্র", "শ্ন"])

    def test_segment_once_per_run_and_exclude_mixed_text(self):
        from bench.evaluate import load_gcer
        roster, run = study(("bn", "", "ক্ষ্ম"), ("bn", "কর্ম", None),
                            ("en", "one", "two"), ("mixed", "শিক্ষা gate", "কলম gate"))
        basic = evaluate(roster, run)
        before = deepcopy((roster, run))
        with patch("bench.evaluate.load_gcer", wraps=load_gcer) as loader:
            enhanced = evaluate(roster, run, bn_clusters=True)
            loader.assert_called_once_with()
        self.assertEqual((roster, run), before)
        total = enhanced["total"]
        self.assertEqual((total["bn_pages"], total["bn_reference_clusters"], total["bn_transcript_clusters"]),
                         (2, 2, 1))
        self.assertEqual((total["bn_blank_insertions"], total["bn_cluster_edits"],
                          total["bn_cluster_error_rate"]), (1, 3, 1.5))
        self.assertIsNone(enhanced["pages"]["notice-0"]["counts"]["bn_cluster_error_rate"])
        for key in ("en", "mixed"):
            self.assertIsNone(enhanced["by_language"][key]["bn_cluster_error_rate"])
        self.assertEqual({k: v for k, v in total.items() if not k.startswith("bn_")}, basic["total"])
