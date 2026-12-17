"""Offline projection controls for the opt-in number inspector."""
from copy import deepcopy
import json
import re
import unittest
from unittest.mock import patch

from reader import png
from reader.extraction._normalize import normalize
from ui.review import render, validate


def sample(number="০০৭.০৫", currency="৳"):
    """Two grids, one separately boxed currency and a repeated numeric spelling."""
    title = dict(en="Payment", bn="পরিশোধ")

    def region(l, t, r, b):
        return dict(box=[l, t, r, b], source_box=[t, 240-r, b, 240-l])

    def word(text, x, y):
        return dict(text=text, score=.99, script="Mixed", check=None, **region(x, y, x+48, y+20))

    words = [word(currency, 10, 10), word(number, 68, 10)] if currency else [word(number, 68, 10)]
    full = " ".join(w["text"] for w in words)
    lines = [dict(text=full, score=.8, words=words, **region(5, 5, 125, 35)),
             dict(text="০০৭.০৫", score=.9, words=[word("০০৭.০৫", 68, 52)], **region(5, 45, 125, 80))]
    field = dict(id="paid", label=title, kind="amount", status="observed", text=full, score=None,
                 normalized=normalize("amount", full)[0], **region(1, 1, 140, 40),
                 refs=[[0, j] for j in range(len(words))], issues=[],
                 amount_check=dict(line_index=0, word_index=len(words)-1, status="differs", candidate="৯.০৫"))
    cell = dict(id="cost.0.0", label=title, kind="number", status="observed", text="০০৭.০৫", score=None,
                normalized="007.05", **region(1, 43, 140, 85), refs=[[1, 0]], issues=[],
                row=0, column=0, row_span=1, column_span=1,
                amount_check=dict(line_index=1, word_index=0, status="inconclusive", reason="segmentation"))
    table = dict(id="cost", label=title, cells=[cell], rows=1, columns=1, **region(0, 42, 141, 86))
    issues = [dict(code=code, label=title, field_id=owner.get("id") if owner is field else None,
                   cell_id=owner.get("id") if owner is cell else None,
                   **{key: deepcopy(owner[key]) for key in ("refs", "box", "source_box")})
              for code, owner in [("amount_difference", field), ("amount_unconfirmed", cell)]]
    source = dict(width=100, height=240, copy_version="stored", image_base64=png.encode(100, 240, bytes(24000)))
    page = dict(id="one", number=1, width=240, height=100, copy_version="upright", source=source,
                image_base64=png.encode(240, 100, b"\xff"*24000), lines=lines, tables=[table],
                fields=[field], issues=issues, reader_version="lab", model="synthetic", model_version="trial",
                call_id="call", usage=dict(prompt_tokens=0, completion_tokens=0, total_tokens=0))
    doc = dict(id="receipt", title=title, format="JPEG", pages=[page])
    return dict(version="review-v1", amount_method="printed-amount-v1", documents=[doc]), page, field, cell


class AmountViewerTests(unittest.TestCase):
    def test_inert_projection_preserves_raw_currency_candidate_length_and_unresolved_cell(self):
        for prefix in ("৳", "BDT", "টাকা", "Tk.", ""):
            pack, page, field, cell = sample(currency=prefix)
            original = deepcopy(pack)
            html = render(pack)
            data = re.search(r'<script id="pack" type="application/json">(.*?)</script>', html, re.S)
            self.assertEqual(json.loads(data[1]), original)
            self.assertEqual(pack, original)
            self.assertIn("connect-src 'none'", html)
            self.assertIn("Enlarge number", html)
            self.assertIn("সংখ্যা বড় করে দেখুন", html)

    def test_sign_on_currency_and_disagreeing_digit_checks_cannot_claim_a_match(self):
        for prefix in ("−BDT", "-৳", "+Tk."):
            pack, page, field, _ = sample(currency=prefix)
            with self.assertRaises(ValueError):
                validate(pack)
            page["issues"][0]["code"] = "amount_unconfirmed"
            field["amount_check"] = dict(line_index=0, word_index=1, status="inconclusive",
                                         reason="unsupported_token")
            validate(pack)
        pack, page, field, _ = sample(number="007")
        check = field["amount_check"]
        check["candidate"] = "009"
        prior = dict(line_index=0, word_index=1, status="agrees", observed=dict(ascii="007", script="ASCII"))
        page["lines"][0]["words"][1]["check"] = prior
        with self.assertRaises(ValueError):
            validate(pack)
        prior.update(status="differs", candidate=dict(text="009", ascii="009", script="ASCII"),
                     indices=[2], change="value")
        validate(pack)
        with patch.dict(check, candidate="008"), self.assertRaises(ValueError):
            validate(pack)

    def test_only_opted_in_observed_amounts_and_numbers_are_checked(self):
        pack, page, field, cell = sample()
        for change in (dict(amount_method=None), dict(amount_method="printed-amount-v2")):
            with patch.dict(pack, change), self.assertRaises(ValueError):
                validate(pack)
        for value in (field, cell):
            with patch.dict(value):
                del value["amount_check"]
                with self.assertRaises(ValueError):
                    validate(pack)
            for change in (dict(kind="text", normalized=value["text"]),
                           dict(status="ambiguous", normalized=None), dict(status="invalid", normalized=None)):
                with patch.dict(value, change), self.assertRaises(ValueError):
                    validate(pack)
        del pack["amount_method"]
        with self.assertRaises(ValueError):
            validate(pack)
        del field["amount_check"], cell["amount_check"]
        with self.assertRaises(ValueError):
            validate(pack)
        page["issues"].clear()
        validate(pack)

    def test_word_identity_candidate_grammar_and_no_assigned_score(self):
        pack, page, field, cell = sample()
        check = field["amount_check"]
        for change in (dict(word_index=0), dict(line_index=1, word_index=0), dict(word_index=True),
                       dict(line_index=0.0), dict(status="agrees"), dict(status="unsupported"),
                       dict(reason="ambiguous"), dict(field_id="paid"), dict(score=.99), dict(indices=[2])):
            with self.subTest(change=change), patch.dict(check, change), self.assertRaises(ValueError):
                validate(pack)
        for value in ("০০৭.০৫", "৳ ৩", "৳৩", "1.234", "1,23.01", "1 2", "-.1", "--2", "３",
                      "", "7"*25, "1\n", "</script>", 9, None):
            with self.subTest(candidate=value), patch.dict(check, candidate=value), self.assertRaises(ValueError):
                validate(pack)
        for value in ("১", "+০,০০১.00", "−1,23,456.০৫", "007.05", "7"*24):
            with self.subTest(candidate=value), patch.dict(check, candidate=value):
                validate(pack)
        field["amount_check"] = dict(line_index=0, word_index=1, status="agrees")
        page["issues"].pop(0)
        validate(pack)
        with patch.dict(field["amount_check"], reason="unavailable"), self.assertRaises(ValueError):
            validate(pack)

    def test_unconfirmed_only_accepts_known_reasons_and_no_candidate(self):
        for token in ("৭"*25, "৳৩.০২", "৯.০৫৳"):
            pack, page, field, _ = sample(number=token, currency="")
            with self.assertRaises(ValueError):
                validate(pack)
            page["issues"][0]["code"] = "amount_unconfirmed"
            check = field["amount_check"] = dict(line_index=0, word_index=0, status="inconclusive")
            with self.assertRaises(ValueError):
                validate(pack)
            for reason in ("unsupported_token", "length_limit", "box_limit", "page_limit", "low_contrast",
                           "segmentation", "geometry", "ambiguous", "unavailable", "line_conflict"):
                check["reason"] = reason
                validate(pack)
            for change in (dict(reason="guess"), dict(reason=True), dict(candidate="19")):
                with patch.dict(check, change), self.assertRaises(ValueError):
                    validate(pack)

    def test_every_warning_must_have_one_owner_and_the_entire_area_in_both_frames(self):
        pack, page, field, cell = sample()
        issues = page["issues"]
        for selected in (issues[:1], issues[1:], issues*2, [], [issues[0], issues[0]]):
            with patch.dict(page, issues=selected), self.assertRaises(ValueError):
                validate(pack)
        for issue in issues:
            for change in (dict(field_id=None, cell_id=None), dict(field_id="paid", cell_id=cell["id"]),
                           dict(refs=[]), dict(refs=[[0, 1]]), dict(box=[0, 0, 240, 100]),
                           dict(source_box=[0, 0, 100, 240]), dict(code="digit_difference")):
                with self.subTest(change=change), patch.dict(issue, change), self.assertRaises(ValueError):
                    validate(pack)
        first = issues[0]
        for key in ("box", "source_box"):
            with patch.dict(first, {key:page["lines"][0]["words"][1][key]}), self.assertRaises(ValueError):
                validate(pack)
        duplicate = dict(deepcopy(field), id="same-word")
        page["fields"].append(duplicate)
        issues.append(dict(first, field_id=duplicate["id"]))
        with self.assertRaises(ValueError):
            validate(pack)

    def test_opted_in_identifier_warning_follows_the_full_observed_field(self):
        pack, page, field, cell = sample()
        del field["amount_check"]
        field.update(kind="id", text="007", normalized="007", refs=[[0, 1]])
        word = page["lines"][0]["words"][1]
        word.update(text="007", script="ASCII")
        page["lines"][0]["text"] = "৳ 007"
        issue = page["issues"][0]
        for code in ("possible_swap", "digit_difference"):
            issue.update(code=code, refs=[[0, 1]])
            validate(pack)
            for key in ("box", "source_box"):
                with patch.dict(issue, {key:word[key]}), self.assertRaises(ValueError):
                    validate(pack)
