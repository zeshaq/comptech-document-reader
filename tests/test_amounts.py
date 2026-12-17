"""Opt-in local evidence on invented fields. No model, network or labels in the recognizer."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
import sys
import unittest
from unittest.mock import Mock, patch

from document_samples import IMAGES
from reader import amount_shapes as ink, digit_shapes, digits
from reader.observations import review_page
from test_extraction import Sheet

if IMAGES:
    from PIL import Image, ImageDraw, ImageFont, ImageOps, features

FONTS = IMAGES and all((digit_shapes.FONT_ROOT/(name+".ttf")).is_file() for name in digit_shapes.FONTS)


def form(kind="amount", left=4, right=310):
    return dict(version="demo", fields=[dict(id="net", kind=kind, bounds=[left, 5, right, 80])], tables=[])


def paper(*words):
    s = Sheet()
    s.line(20, *((22+96*k, 94+96*k, word) for k, word in enumerate(words)))
    return s


def inspect(s, template=None, **options):
    return review_page(s.page, s.width, s.height, bytes(s.ink),
                       template=template if template is not None else form(),
                       check_amounts=True, **options)


def only(out):
    item, = out["amount_checks"]["items"]
    return item


class AmountEvidence(unittest.TestCase):
    def test_enabled_only_locally_and_bound_to_the_copy(self):
        s = paper("০২.০০")
        before = deepcopy(s.page)
        args = s.page, s.width, s.height, bytes(s.ink)
        with patch.object(ink, "read", return_value=("০২.০০", None)) as run:
            for invalid in (0, 1, None, "false", {}):
                with self.assertRaises(ValueError):
                    review_page(*args, template=form(), check_amounts=invalid)
            default = review_page(*args, template=form())
            self.assertEqual(default, review_page(*args, template=form(), check_amounts=False))
            self.assertNotIn("amount_checks", default)
            run.assert_not_called()
            out = inspect(s)
            self.assertEqual(out, dict(default, amount_checks=dict(
                method="printed-amount-v1", page=3, copy_version="copy-1",
                items=[dict(status="agrees", field_id="net", cell_id=None, line_index=0, word_index=0)])))
            self.assertEqual(s.page, before)
            s.page["amount_checks"] = deepcopy(out["amount_checks"])
            self.assertEqual(inspect(s), out)
            for change in (dict(method="other"), dict(page=True), dict(copy_version="previous"),
                           dict(items=[dict(only(out), word_index=False)])):
                s.page["amount_checks"] = dict(out["amount_checks"], **change)
                with self.assertRaises(ValueError):
                    inspect(s)
            self.assertEqual(run.call_count, 6)

    def test_one_numeric_crop_full_assigned_area_unchanged_scores_and_currency(self):
        for parts, index in [(("৳", "২৮০.০০"), 1), (("২৮০.০০", "টাকা"), 0),
                             (("BDT", "002.00"), 1), (("01.20", "Tk."), 0)]:
            with self.subTest(parts=parts), patch.object(ink, "read", return_value=("−০২.০০", None)) as run:
                s = paper(*parts)
                page = deepcopy(s.page)
                out = inspect(s)
                self.assertEqual(s.page, page)
                value, = out["extraction"]["fields"]
                self.assertEqual(value["text"], " ".join(parts))
                self.assertEqual(value["words"][index]["confidence"], page["lines"][0]["words"][index]["confidence"])
                self.assertEqual(only(out), dict(status="differs", candidate="−০২.০০", field_id="net",
                                                 cell_id=None, line_index=0, word_index=index))
                event, = out["issues"]
                self.assertEqual((event["code"], event["refs"], event["field_id"]),
                                 ("amount_difference", [[0, 0], [0, 1]], "net"))
                self.assertEqual(event["box"], value["box"])
                event["box"]["bounds"][0] = 0
                self.assertEqual(value["box"]["bounds"], [4, 5, 310, 80])
                self.assertEqual(run.call_args.args[:2], (72, 10))
                self.assertEqual(len(run.call_args.args[2]), 720)
                self.assertEqual(len(run.call_args.args), 4)
                self.assertTrue(callable(run.call_args.args[3]))

    def test_currency_attached_and_sign_outside_the_crop_stay_unresolved(self):
        with patch.object(ink, "read") as run:
            for parts in (("৳৫.০০",), ("3.20BDT",), ("−৳", "৫.০০"), ("+BDT", "013.00"),
                          ("-Tk.", "3.00"), ("৳ ৩.০০",), ("1.75 টাকা",)):
                with self.subTest(parts=parts):
                    out = inspect(paper(*parts))
                    self.assertEqual(only(out)["status"], "inconclusive")
                    self.assertEqual(only(out)["reason"], "unsupported_token")
                    self.assertNotIn("candidate", only(out))
                    self.assertIn("amount_unconfirmed", [x["code"] for x in out["issues"]])
            run.assert_not_called()

    def test_no_guess_for_missing_invalid_conflicting_or_split_values(self):
        with patch.object(ink, "read") as run:
            conflict = paper("007.00")
            conflict.page["lines"][0]["text"] = "−007.00"
            for s in (Sheet(), conflict, paper("1.201"), paper("1", "20.99"), paper("3..0"), paper("O0.0")):
                out = inspect(s)
                self.assertNotEqual(out["extraction"]["fields"][0]["status"], "observed")
                self.assertFalse(out["amount_checks"]["items"])
            run.assert_not_called()

    def test_illegal_spelling_or_incompatible_digit_check_vetoes_proposal(self):
        for candidate in ("0.099", "00,", ".50", "51,01", "O3.01"):
            with patch.object(ink, "read", return_value=(candidate, None)):
                self.assertEqual(only(inspect(paper("00.99")))["reason"], "ambiguous")
        with patch.object(ink, "read", return_value=("0.099", None)):
            self.assertEqual(only(inspect(paper("0.09"), form("number")))["candidate"], "0.099")
        for prior in ("010", "011"):
            with patch.object(digit_shapes, "compare", return_value=(prior, None)), \
                    patch.object(ink, "read", return_value=("012", None)):
                out = inspect(paper("010"), form("number"))
                self.assertEqual(only(out)["reason"], "ambiguous")
                self.assertNotIn("candidate", only(out))
                self.assertEqual(out["checks"]["items"][0]["status"], "agrees" if prior == "010" else "differs")
                if prior != "010":
                    self.assertEqual(out["issues"][0]["box"]["bounds"], [4, 5, 310, 80])

    def test_unique_identifier_uses_its_owner_only_when_enabled(self):
        s = paper("099")
        with patch.object(digit_shapes, "compare", return_value=("009", None)):
            normal = review_page(s.page, s.width, s.height, bytes(s.ink), template=form("id"))
            local = inspect(s, form("id"))
            self.assertFalse(local["amount_checks"]["items"])
            self.assertEqual(normal["issues"][0]["box"]["bounds"], [22, 20, 94, 30])
            self.assertEqual(local["issues"][0]["box"]["bounds"], [4, 5, 310, 80])
            shared = form("id")
            shared["fields"].append(dict(id="also", kind="amount", bounds=[10, 6, 112, 35]))
            out = inspect(s, shared)
            self.assertFalse(out["amount_checks"]["items"])
            issue, = [x for x in out["issues"] if x["code"] == "digit_difference"]
            self.assertEqual((issue["field_id"], issue["box"]["bounds"]), (None, [22, 20, 94, 30]))

    def test_cell_link_uses_table_anchor_not_text_identity(self):
        s = Sheet()
        s.table([12, 115, 285], [10, 50, 90])
        s.line(21, (25, 87, "4.50"), (140, 185, "4.50"))
        s.line(62, (25, 87, "4.50"), (140, 185, "4.50"))
        table = dict(id="totals", bounds=[5, 4, 305, 100], kinds=["text", "amount"], header_rows=0)
        with patch.object(ink, "read", side_effect=[("4.50", None), (None, "ambiguous")]):
            out = inspect(s, dict(version="demo", fields=[], tables=[table]))
        a, b = out["amount_checks"]["items"]
        self.assertEqual((a["cell_id"], b["cell_id"]), ("totals.0.1", "totals.1.1"))
        self.assertEqual((a["status"], b["status"]), ("agrees", "inconclusive"))
        issue, = out["issues"]
        self.assertEqual(issue["refs"], [[1, 1]])
        self.assertEqual(issue["cell_id"], "totals.1.1")
        self.assertEqual(issue["box"], out["extraction"]["tables"][0]["cells"][3]["box"])

    def test_clipped_marks_at_a_boundary_and_page_edge(self):
        with patch.object(ink, "read") as run:
            for x, tint in ((21, 0), (20, 190), (94, 145), (95, 200), (97, 216)):
                s = paper("2.08")
                s.paint(x, 25, x+1, 27, tint)
                out = inspect(s, form(left=22, right=94))
                self.assertEqual(only(out)["reason"], "geometry")
            s = Sheet()
            s.line(21, (0, 86, "005.01"))
            self.assertEqual(only(inspect(s, form(left=0)))["reason"], "geometry")
            run.assert_not_called()

    def test_separate_currency_still_needs_clear_separation(self):
        with patch.object(ink, "read", return_value=("1.00", None)) as run:
            for gap in (0, 3):
                s = Sheet()
                s.line(20, (12, 40, "৳"), (40+gap, 90, "1.00"))
                item = only(inspect(s))
                self.assertEqual(item["status"], "agrees" if gap else "inconclusive")
            run.assert_called_once()

    def test_budget_exhaustion_still_explains_each_owner(self):
        with patch.object(ink, "read", return_value=("3.14", None)) as run:
            for name, maximum in (("MAX_WORDS", 1), ("MAX_CHARACTERS", 4), ("MAX_PIXELS", 720)):
                spec = form(right=100)
                spec["fields"].append(dict(id="tail", bounds=[105, 5, 240, 80], kind="number"))
                with patch.object(digits, name, maximum):
                    out = inspect(paper("3.14", "3.14"), spec)
                a, b = out["amount_checks"]["items"]
                self.assertEqual((a["status"], b["reason"]), ("agrees", "page_limit"))
                self.assertEqual(out["issues"][-1]["field_id"], "tail")
            self.assertEqual(only(inspect(paper("1"*25)))["reason"], "length_limit")
            s = Sheet(width=1300)
            s.line(20, (25, 1200, "20.00"))
            self.assertEqual(only(inspect(s, form(right=1220)))["reason"], "box_limit")
            self.assertEqual(run.call_count, 3)

    def test_longer_suggestions_share_the_character_budget(self):
        spec = form(right=100)
        spec["fields"].append(dict(id="tail", bounds=[105, 5, 240, 80], kind="number"))
        with patch.object(ink, "read", return_value=("137.50", None)), patch.object(digits, "MAX_CHARACTERS", 11):
            out = inspect(paper("1.50", "1.50"), spec)
        a, b = out["amount_checks"]["items"]
        self.assertEqual((a["candidate"], b["status"], b["reason"]), ("137.50", "inconclusive", "page_limit"))
        self.assertNotIn("candidate", b)

    def test_no_optional_renderer_still_keeps_the_reading(self):
        with patch.dict(sys.modules, {"PIL": None}):
            result = inspect(paper("4.00"))
        self.assertEqual(only(result)["reason"], "unavailable")
        self.assertEqual(result["extraction"]["fields"][0]["text"], "4.00")

    def test_invalid_lengths_and_cancellation_during_cache_wait(self):
        for args in ((True, 1, b"x"), (1, 1, b""), (1, 1, bytearray([0])),
                     (1025, 1, bytes(1025)), (1, 129, bytes(129)), (257, 128, bytes(257*128))):
            with self.assertRaises(ValueError):
                ink.read(*args, lambda: None)
        for tint in (0, 110, 255):
            self.assertEqual(ink.read(4, 4, bytes([tint])*16, lambda: None), (None, "low_contrast"))
        with patch.object(ink, "_samples", side_effect=OSError):
            self.assertIsNone(ink._face("demo", 32, lambda: None))
        with ink._SAMPLES, patch.object(ink, "_samples") as run:
            with self.assertRaises(TimeoutError):
                ink._face("demo", 32, Mock(side_effect=[None, TimeoutError]))
            run.assert_not_called()


@unittest.skipUnless(FONTS, "Optional Noto fonts and Pillow")
class PrintedAmounts(unittest.TestCase):
    @staticmethod
    def raster(text, name="NotoSansBengali-Regular", size=32):
        f = ImageFont.truetype(BytesIO(digit_shapes._font_bytes(name)), size, layout_engine=ImageFont.Layout.BASIC)
        image = Image.new("L", (512, 100), 255)
        ImageDraw.Draw(image).text((12, 8), text, font=f, fill=0)
        return image.crop(ImageOps.invert(image).getbbox())

    @staticmethod
    def read(image):
        return ink.read(*image.size, image.tobytes(), lambda: None)

    def test_independent_reading_preserves_signs_digits_script_grouping_and_leading_zeros(self):
        for text in ("২৩০.০০", "-01,532.30", "−৯২.৪১", "০৮৭", "+4২0.0৬", "৭", "0", "1,00,000"):
            with self.subTest(text=text):
                self.assertEqual(self.read(self.raster(text)), (text, None))
        for text in ("O08", "l23", "1 2", "I", "oO"):
            with self.subTest(text=text):
                self.assertIsNone(self.read(self.raster(text, "NotoSans-Regular"))[0])

    def test_distinct_figure_and_en_dashes_are_not_minus_signs(self):
        self.assertIsNone(self.read(self.raster("–61.20", size=25))[0])
        self.assertIsNone(self.read(self.raster("‒61.20", "NotoSerif-Regular", 40))[0])
        self.assertEqual(self.read(self.raster("−61.20", size=25)), ("−61.20", None))

    @unittest.skipUnless(IMAGES and features.check("jpg"), "Optional JPEG")
    def test_lossy_crop_uses_the_same_literal_marks(self):
        image = self.raster("25.99", "NotoSerif-Regular")
        buf = BytesIO()
        image.save(buf, format="JPEG", quality=87)
        with Image.open(buf) as copy:
            self.assertEqual(self.read(copy), ("25.99", None))

    def test_explains_faint_sign_stroke_and_unavailable_reference(self):
        image = self.raster("24.80")
        signed = Image.new("L", (image.width+17, image.height), 255)
        signed.paste(image, (17, 0))
        for shade in (200, 208, 212, 235):
            ImageDraw.Draw(signed).rectangle((0, 10, 9, 13), shade)
            self.assertEqual(self.read(signed), (None, "segmentation"))
        pale = image.point(lambda i: 195 + i*60/255)
        self.assertEqual(self.read(pale), (None, "low_contrast"))
        with patch.object(ink, "_samples", side_effect=OSError):
            self.assertEqual(self.read(image), (None, "unavailable"))
        self.assertFalse(ink._SAMPLES.locked())

    def test_real_minus_at_a_distance_and_detached_fringe(self):
        number = self.raster("643.17")
        sign = self.raster("−")
        for shade, gap in ((0, 8), (212, 5), (235, 5), (145, 0)):
            s = Sheet()
            image = Image.new("L", (s.width, s.height), 255)
            image.paste(number, (64, 20))
            if gap:
                image.paste(shade, (64-sign.width-gap, 30, 64-gap, 30+sign.height), mask=ImageOps.invert(sign))
            else:
                ImageDraw.Draw(image).line((64+number.width, 22, 64+number.width, 26), fill=shade)
            s.ink[:] = image.tobytes()
            box = [64, 20, 64+number.width, 20+number.height]
            s.page["lines"] = [dict(s.item(box, "643.17", .999), words=[s.item(box, "643.17", .999)])]
            result = inspect(s, form(left=box[0], right=box[2]))
            self.assertEqual(only(result)["reason"], "geometry")
            self.assertEqual(result["issues"][0]["code"], "amount_unconfirmed")

    def test_same_pixels_with_different_readings_return_the_same_printed_form(self):
        image = self.raster("−৯২.৪১")
        for token in ("−৯২.৪১", "৯২.৪১", "৯২.৪", "09.00", "−৯২.৪০"):
            s = Sheet()
            rect = [29, 18, 29+image.width, 18+image.height]
            for y in range(image.height):
                start = s.width*(18+y)+29
                s.ink[start:start+image.width] = image.crop((0, y, image.width, y+1)).tobytes()
            line = s.item(rect, token, .999)
            line["words"] = [s.item(rect, token, .999)]
            s.page["lines"] = [line]
            out = inspect(s)
            item = only(out)
            self.assertEqual(item["status"], "agrees" if token == "−৯২.৪১" else "differs")
            self.assertEqual(item.get("candidate", token), "−৯২.৪১")
            self.assertEqual(out["extraction"]["fields"][0]["text"], token)
            self.assertNotIn("confidence", item)

    def test_concurrent_misses_and_cancellation_do_not_reuse_input(self):
        images = [self.raster(text) for text in ("6.50", "৮০.০১")]
        ink._samples.cache_clear()
        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(list(workers.map(self.read, images)), [("6.50", None), ("৮০.০১", None)])
        self.assertLessEqual(ink._samples.cache_info().currsize, len(digit_shapes.FONTS)*len(ink._SIZES))

        def stop():
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            ink.read(*images[0].size, images[0].tobytes(), stop)


if __name__ == "__main__":
    unittest.main()
