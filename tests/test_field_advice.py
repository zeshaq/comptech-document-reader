"""Small invented word sequences for the secondary comparison. No staged data."""
from collections import Counter, defaultdict
import unittest
from unittest.mock import patch

from bench.fields import advice, score

AGREE = ("agrees", None, None)
SKIP = ("unselected", None, None)
UNSURE = ("inconclusive", "geometry", None)
LIMITED = ("limited", None, None)


def suggest(text):
    return ("differs", None, text)


def word(text, left=1, end=11, probability=.99):
    return dict(text=text, box=[left, 0, end, 10], score=probability)


def record(meta, words):
    return advice.numerals.encoded(dict(meta, words=words))[:-1]


class FieldAdviceTests(unittest.TestCase):
    def test_memo_needs_the_same_image_order_text_and_boxes_only(self):
        meta = dict(id="test", width=14, height=10)
        pixels = bytes(range(140))
        rows = [record(meta, [word("7", 1, 5, p), word("2", 7, 10)]) for p in (.1, .99)]
        rows.extend((record(meta, [word("7", 1, 6), word("2", 7, 10)]),
                     record(meta, [word("2", 7, 10), word("7", 1, 5)]),
                     record(meta, [word("৭", 1, 5), word("2", 7, 10)])))
        with patch.object(advice.numerals, "outcomes", return_value=(AGREE, AGREE)) as check:
            results, count = advice.decisions(meta, pixels, rows)
            self.assertEqual((len(results), count, check.call_count), (5, 4, 4))
            self.assertEqual(check.call_args_list[0].args, (14, 10, pixels, (
                ("7", (1, 0, 5, 10)), ("2", (7, 0, 10, 10)))))
            advice.decisions(meta, pixels[::-1], [rows[0]])
            self.assertEqual(check.call_count, 5)

    def test_wrong_dimension_type_or_duplicate_key(self):
        meta = dict(id="test", width=14, height=10)
        row = record(meta, [])
        for altered in (row.replace(b'14', b'14.0'), b'{"words": [], '+row[1:]):
            with self.assertRaises(ValueError):
                advice.decisions(meta, bytes(140), [altered])

    def test_even_perfect_fragments_do_not_establish_a_field(self):
        parts = [word("০", 1, 4), word("23", 5, 11)]
        target = [word("০23")]
        for state in (AGREE, UNSURE, SKIP, LIMITED, suggest("9")):
            counts = advice.audit(target, parts, [AGREE, state])
            self.assertEqual(counts["split_all_agree"], state == AGREE)
            self.assertTrue(counts["split_any_agree"])
            self.assertEqual(counts["fragment_words"], 2)
            self.assertEqual(counts["fragment_with_suggestion"], state[0] == "differs")
            for key in ("located", "exact", "located_agrees", "useful", "regression", "value_help"):
                self.assertEqual(counts[key], 0)
        self.assertFalse(advice.all_agree([]))
        self.assertTrue(advice.audit(target, [], [])["omitted"])
        with self.assertRaises(ValueError):
            advice.audit(target, parts, [AGREE])

    def test_value_and_exact_harm_are_different(self):
        target = [word("০12")]
        both = advice.audit(target, [word("০13")], [suggest("০12")])
        self.assertTrue(both["useful"] and both["high_useful"] and both["value_help"])
        script = advice.audit(target, [word("012")], [suggest("০12")])
        self.assertTrue(script["useful"] and not script["value_help"])
        misleading = advice.audit(target, [word("013")], [AGREE])
        self.assertTrue(misleading["false_agreement"] and misleading["high_false_agreement"])
        low = advice.audit(target, [word("013", probability=.98)], [AGREE])
        self.assertTrue(low["false_agreement"] and not low["high_false_agreement"])
        harm = advice.audit(target, [word("০12")], [suggest("012")])
        self.assertTrue(harm["regression"] and not harm["value_harm"])
        other = advice.audit(target, [word("012")], [suggest("013")])
        self.assertTrue(other["different_wrong"] and other["value_harm"])

    def test_wrong_alternative_in_the_high_score_group(self):
        target = [word("০12")]
        def total(first, second):
            result = Counter()
            for p, item in ((.99, first), (.98, second)):
                result.update(advice.audit(target, [word("012", probability=p)], [item]))
            return result
        high = total(suggest("013"), UNSURE)
        low = total(UNSURE, suggest("013"))
        for key in ("different_wrong", "value_harm", "high_wrong"):
            self.assertEqual((high[key], low[key]), (1, 1))
        for key in ("high_value_harm", "high_different_wrong", "high_differs"):
            self.assertEqual((high[key], low[key]), (1, 0))
        self.assertEqual(low["high_inconclusive"], 1)
        self.assertTrue(advice.audit(target, target, [suggest("012")])["high_regression"])
        self.assertTrue(advice.audit(target, [word("013")], [suggest("০12")])["high_value_help"])

    def test_merge_double_wrong_order_extra_and_empty(self):
        target = [word("1", 1, 4), word("০", 6, 11)]
        for state in (AGREE, UNSURE, SKIP, suggest("20")):
            merged = advice.audit(target, [word("1০")], [state])
            self.assertTrue(merged["merged"] and merged["merged_"+state[0]])
            self.assertFalse(merged["word_exact"] or merged["word_useful"] or merged["both_agree"])
        pair = advice.audit(target, target, [AGREE, AGREE])
        self.assertEqual(pair["word_exact"], 2)
        self.assertTrue(pair["exact"] and pair["both_agree"])
        pair = advice.audit(target, [target[0], word("0", 6, 11)], [suggest("7"), suggest("০")])
        self.assertTrue(pair["word_regression"] and pair["word_useful"] and not pair["exact"])
        self.assertTrue(pair["any_useful"] and pair["any_regression"] and pair["help_and_regression"])
        wrong = advice.audit(target, target[::-1], [AGREE, AGREE])
        self.assertTrue(wrong["misplaced"] and not wrong["both_agree"])
        extra = advice.audit(target, target+[target[1]], [AGREE]*3)
        self.assertTrue(extra["extra"] and not extra["word_exact"])
        empty = advice.audit([], [word("")], [SKIP])
        self.assertTrue(empty["false_region"] and empty["blank_unselected"] and not empty["false_text"])
        self.assertFalse(advice.audit([], [], [])["words"])

    def test_raw_endpoints_and_control_counts_must_match(self):
        report = defaultdict(Counter)
        baseline = defaultdict(Counter)
        one = word("4")
        other = word("৪", 13, 22)
        for scope, primary, truth, words, items in (
                ("single_script", "ascii", [one], [one], [AGREE]),
                ("mixed", "complement", [word("4৪", 1, 22)], [one, other], [AGREE, SKIP]),
                ("blank", "blank", [], [], []),
                ("double", "double", [one, other], [word("44", 1, 22)], [UNSURE])):
            counted = advice.audit(truth, words, items)
            original = score.paired(truth, words, words)
            report[scope].update(counted)
            baseline[primary].update(original)
            if len(truth) == 1:
                report["all"].update(counted)
                baseline["all"].update(original)
        for mode in score.MODES:
            advice.verify(report, baseline, mode)
            for scope, key in (("all", "located"), ("mixed", "value"), ("single_script", "high"),
                               ("blank", "false_text"), ("double", "merged")):
                report[scope][key] += 1
                with self.assertRaises(ValueError):
                    advice.verify(report, baseline, mode)
                report[scope][key] -= 1
