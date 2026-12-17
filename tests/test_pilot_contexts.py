"""Invented crop decisions and pages only. Never open the archived study."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from bench.digits.replay import Reading
from bench.pilot import contexts, formats


def digest(obj):
    return sha256(json.dumps(obj, default=vars, sort_keys=True).encode()).hexdigest()


def decisions():
    # Half the sheets have two differences in one band and a correct unresolved
    # number in another. The other half have one wrong, unresolved number.
    result = {}
    for i in range(336):
        band, odd = i % 6, (i // 6) % 2
        items = []
        for j in range(4 if band < 3 else 3):
            text, status = "private", "unselected"
            if band == 0 and j < 2:
                text = ("007", "৪0৭")[j]
                status = "agrees" if odd else "differs"
            elif band == 1 and j == 0:
                text, status = "০২", "inconclusive"
            box = (14+45*j, 4, 40+45*j, 22)
            items.append(Reading(text, box, status, "unused" if status == "differs" else text,
                                 "low_contrast" if status == "inconclusive" else None))
        result[f"crop-{i}"] = (880, 30, tuple(items))
    return result


def ledger(crops):
    pages = []
    for i in range(128):
        kind = ("png", "pdf", "jpeg", "tiff")[i//32]
        member = i % 2
        turn = (6, 8)[member] if kind == "jpeg" else 1
        page = dict(format=kind, orientation=turn, original_sha256=digest(i),
                    pair=(i//2) % 16, member=member, bands=[], gold=[],
                    number=member+1 if kind == "tiff" else 1, total=2 if kind == "tiff" else 1)
        for j in range(6):
            top = 20+80*j
            bounds = [0, top, 880, top+30]
            key = f"crop-{(6*i+j) % 336}"
            page["bands"].append(dict(id=key, crop_version=f"v{i}-{j}", bounds=bounds,
                                      source=formats._stored(bounds, turn)))
            words = []
            for k, item in enumerate(crops[key][2]):
                l, t, r, b = item.box
                text = item.text
                if j == 0 and k < 2 and not member:
                    text = ("008", "৪0৮")[k]
                    if k == 0:
                        l -= 2  # Only the band covers this word's full printed width.
                if j == 1 and k == 0 and member:
                    text = "০১"
                words.append(dict(text=text, box=[l, top+t, r, top+b]))
            page["gold"].append(dict(text=" ".join(w["text"] for w in words), words=words,
                                     box=[12, top+4, words[-1]["box"][2], top+22]))
        pages.append(page)
    return pages


@contextmanager
def stand_in(crops, pages):
    archive = formats.archive

    def sealed(path, pin):
        if path == Path("fake/metadata.json") and pin == archive.METADATA:
            return b"{}"
        if path == Path("fake/pages.jsonl") and pin == archive.PAGES:
            return b"\n".join(json.dumps(p).encode() for p in pages)
        raise AssertionError("Unexpected archive read")

    def render(stage, page):
        return page["original_sha256"], b""

    with patch.object(archive, "sealed", side_effect=sealed) as gate, \
            patch.object(archive, "predict", return_value=crops), \
            patch.object(formats, "DECISIONS", digest(crops)), \
            patch.object(formats, "PRIOR", {k: (624, 0) for k in formats.PRIOR}), \
            patch.object(formats, "_render", side_effect=render), \
            patch.object(formats, "_verify_crops") as verified:
        yield gate, verified


class Contexts(unittest.TestCase):
    def test_decision_and_rectangle_failures_stop_before_the_ledger(self):
        crops = decisions()
        with stand_in(crops, []) as (gate, _):
            crops["crop-0"] = crops["crop-1"]
            with self.assertRaises(ValueError):
                contexts.verify(Path("fake"), Path("run"))
            self.assertEqual([c.args[0].name for c in gate.call_args_list], ["metadata.json"])
        for status, box in (("other", (1, 1, 20, 21)), ("agrees", (1, 1, 20, 31))):
            crops["crop-0"] = (880, 30, (Reading("word", box, status, "word"),))
            with stand_in(crops, []) as (gate, _), self.assertRaises(ValueError):
                contexts.verify(Path("fake"), Path("run"))
            self.assertEqual(gate.call_count, 1)

    def test_inconclusive_uses_status_only_and_plans_are_frozen(self):
        crops = decisions()
        box = (9, 3, 40, 21)
        # A mixed, unsupported token outside the archive's pure-number vocabulary.
        crops["crop-0"] = (880, 30, (Reading("A７!", box, "inconclusive", "A７!", "unsupported_token"),))
        with stand_in(crops, []):
            plans, first = contexts._freeze(crops)
            self.assertEqual(contexts._freeze(dict(reversed(crops.items())))[1], first)
            self.assertFalse(plans["crop-0"]["word_differences"])
            self.assertEqual(plans["crop-0"]["word_both"], (box,))
            self.assertEqual(plans["crop-0"]["band_both"], ((0, 0, 880, 30),))
            with self.assertRaises(TypeError):
                plans["crop-0"]["word_both"] = ()
            with patch.object(contexts, "RULES", contexts.RULES[::-1]):
                self.assertNotEqual(contexts._freeze(crops)[1], first)

    def test_repeated_crop_orientation_and_coalescing(self):
        crops = decisions()
        with stand_in(crops, []):
            plans, _ = contexts._freeze(crops)
        for turn, word, band in ((1, [14, 14, 40, 32], [0, 10, 880, 40]),
                                 (6, [14, 840, 32, 866], [10, 0, 40, 880]),
                                 (8, [592, 14, 610, 40], [584, 0, 614, 880])):
            bands = [dict(id="crop-0", bounds=[0, t, 880, t+30],
                          source=formats._stored([0, t, 880, t+30], turn)) for t in (10, 50)]
            flags = contexts._project(bands, plans, turn)
            self.assertEqual(flags["word_differences"][0], word)
            self.assertEqual(len(flags["word_differences"]), 4)
            self.assertEqual(flags["band_differences"], [band, bands[1]["source"]])
            bands[1]["source"] = band
            with self.assertRaises(ValueError):
                contexts._project(bands, plans, turn)

    def test_binding_rejects_bad_occurrences_and_limits(self):
        crops = decisions()
        pages = ledger(crops)
        for mutation in ("version", "sheet", "height", "order", "missing", "budget"):
            # Include a third valid row to ensure bad data stops at the specific
            # occurrence, before the final count check on this short roster.
            pair, data = deepcopy(pages[:3]), dict(crops)
            bands = pair[1]["bands"]
            if mutation == "version":
                bands[1]["crop_version"] = pair[0]["bands"][1]["crop_version"]
            if mutation == "sheet":
                pair[1]["member"] = pair[0]["member"]
            if mutation == "height":
                bands[0]["bounds"][3] += 1
            if mutation == "order":
                pair[1]["number"] = 2
            if mutation == "budget":
                data["crop-6"] = (880, 30, data["crop-6"][2]*34)
            with self.subTest(mutation=mutation), stand_in(data, pair) as (_, checked):
                with self.assertRaises(ValueError):
                    contexts.verify(Path("fake"), Path("run"))
                expected = dict(sheet=1, order=1, missing=3)
                self.assertEqual(checked.call_count, expected.get(mutation, 2))

    def test_every_unique_crop_must_occur(self):
        crops = decisions()
        pages = ledger(crops)
        for page in pages:
            for band in page["bands"]:
                if band["id"] == "crop-0":
                    band["id"] = "crop-12"
        with stand_in(crops, pages) as (_, checked), patch.object(contexts, "_prior") as prior, \
                self.assertRaises(ValueError):
            contexts.verify(Path("fake"), Path("run"))
        self.assertEqual(checked.call_count, 128)
        prior.assert_not_called()

    def test_complete_comparison_matches_prior_without_exporting_individuals(self):
        crops = decisions()
        pages = ledger(crops)
        before = digest(crops)
        with stand_in(crops, pages):
            prior = formats.verify(Path("fake"), Path("run"))
        expected = sha256((json.dumps(prior, indent=2, sort_keys=True)+"\n").encode()).hexdigest()
        with stand_in(crops, pages) as (gate, checked), \
                patch.object(contexts, "PRIOR_SHA256", expected), \
                patch.object(contexts, "_freeze", wraps=contexts._freeze) as freeze:
            read = gate.side_effect

            def require_freeze(path, pin):
                if path.name == "pages.jsonl":
                    freeze.assert_called_once_with(crops)
                return read(path, pin)

            gate.side_effect = require_freeze
            result = contexts.verify(Path("fake"), Path("run"))
            self.assertEqual(checked.call_count, 128)
        self.assertEqual(digest(crops), before)
        self.assertEqual(result["prior_sha256"], expected)
        for secret in ("private", "unused", "crop-", "n0-0", digest(0), "007"):
            self.assertNotIn('"'+secret, json.dumps(result))
        for report, pairs in [(result["total"], 64)]+[(v, 16) for v in result["formats"].values()]:
            self.assertEqual(report["raw"]["raw_exact_words"], 39*pairs)
            self.assertEqual(report["raw"]["numeric_errors"], 3*pairs)
            names = ["region_flags", "reviewed_pages", "withheld_words", "correct_words_held",
                     "covered_numeric_errors", "partial_numeric_errors", "untouched_numeric_errors",
                     "silent_numeric_errors", "correct_numeric_fields_held"]
            for name, values in {
                "word_differences": [2, 1, 2, 0, 1, 1, 1, 2, 0],
                "band_differences": [1, 1, 4, 2, 2, 0, 1, 1, 0],
                "word_both": [4, 2, 4, 1, 2, 1, 0, 1, 1],
                "band_both": [3, 2, 12, 9, 3, 0, 0, 0, 1],
            }.items():
                counts = report["policies"][name]
                self.assertEqual([counts[k] for k in names], [n*pairs for n in values])
                self.assertEqual(counts["reviewed_source_pages"], 16*values[1])
            wide = report["changes"]["band_both_vs_word_both"]
            self.assertEqual(wide["extra_correct_words_held"], 8*pairs)
            self.assertEqual(wide["flag_change"], -pairs)
            self.assertEqual(wide["pages_with_extra_correct_words_held"], 2*pairs)
            self.assertEqual(wide["source_pages_with_extra_correct_words_held"], 32)
            self.assertEqual(wide["extra_covered_numeric_errors"], pairs)
        with stand_in(crops, pages), patch.object(contexts, "PRIOR_SHA256", "0"*64), \
                patch.object(contexts, "_score") as scored, self.assertRaises(ValueError):
            contexts.verify(Path("fake"), Path("run"))
        scored.assert_not_called()
