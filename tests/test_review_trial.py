"""Cross-check the six synthetic pages through both loopback endpoints."""
import base64
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bench.pilot import evaluate, roster_digest
from document_samples import IMAGES, PDF
from reader import engine, server
from reader.digit_shapes import FONTS, FONT_ROOT
from trials.review.__main__ import main, publish
from trials.review import audit
from trials.review.binding import bind
from trials.review.run import build
from trials.review.samples import documents
from trials.review.script import source
from trials.review.transport import Exchange
from trials.review.view import project

if IMAGES:
    from PIL import Image, features

READY = (IMAGES and PDF and features.check("raqm") and features.check("jpg")
         and all((FONT_ROOT/(name+".ttf")).is_file() for name in FONTS))


def digest(encoded):
    return sha256(base64.b64decode(encoded, validate=True)).hexdigest()


def guarded_build(**options):
    destinations = []
    connect = socket.socket.connect

    def local(sock, dest):
        if dest[0] != "127.0.0.1" or dest[1] not in server.LAB_PORTS:
            raise AssertionError("Unexpected review connection")
        destinations.append(dest)
        return connect(sock, dest)

    with patch.object(socket.socket, "connect", local), patch.object(socket.socket, "connect_ex", local):
        bundle = build(**options)
    if len(destinations) != 12 or len(set(destinations)) != 2:
        raise AssertionError("Expected one Reader and one peer connection per page")
    return bundle


@unittest.skipUnless(READY, "The lab needs Linux, Poppler, Pillow, RAQM, JPEG and Noto fonts")
class ReviewTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = guarded_build()
        cls.records = cls.bundle.evidence["pages"]
        cls.views = [p for d in cls.bundle.review["documents"] for p in d["pages"]]

    def test_bound_sources_distinct_receipts_and_caller_pairs(self):
        records = self.records
        self.assertEqual([e["id"] for e in records],
                         ["press-1", "press-2", "bank-1", "shop-1", "savings-1", "savings-2"])
        self.assertEqual(len({e["sha256"] for e in records}), 6)
        self.assertEqual(len({e["response"]["gateway_call_id"] for e in records}), 6)
        self.assertEqual(len({e["response"]["correlation_id"] for e in records}), 4)
        for evidence, view in zip(records, self.views, strict=True):
            req, res = evidence["request"], evidence["response"]
            identity = "lab-a" if view["id"].split("-")[0] in ("press", "shop") else "lab-b"
            self.assertEqual(tuple(evidence["metadata"][k] for k in engine.IDENTITY), engine.CALLERS[identity])
            self.assertEqual(evidence["sha256"], digest(view["source"]["image_base64"]))
            self.assertEqual(res["usage"]["total_tokens"], 0)
            self.assertEqual(req["call_id"], view["call_id"])
            self.assertEqual(evidence["metadata"]["copy_version"], view["copy_version"])
            self.assertEqual(res["page"], view["number"])
            for view_line, observed in zip(view["lines"], res["lines"], strict=True):
                self.assertEqual(view_line["text"], observed["text"])
                for word, evidence_word in zip(view_line["words"], observed["words"], strict=True):
                    self.assertEqual(word["text"], evidence_word["text"])
                    self.assertEqual(word["score"], evidence_word["confidence"])

    def test_geometry_of_every_word_field_and_cell(self):
        for record, view in zip(self.records, self.views, strict=True):
            original = Image.open(BytesIO(base64.b64decode(view["source"]["image_base64"])))
            upright = Image.open(BytesIO(base64.b64decode(view["image_base64"])))
            # Lab preparation stretches contrast over the entire page. Match
            # those tones once, before independently cutting each stored region.
            lo, hi = original.getextrema()
            self.assertGreaterEqual(hi-lo, 16)
            original = original.point([round(255*(n-lo)/(hi-lo)) for n in range(256)])
            areas = [obj for line in view["lines"] for obj in [line, *line["words"]]]
            areas.extend(view["fields"])
            for table in view["tables"]:
                areas.extend([table, *table["cells"]])
            for area in [*areas, *view["issues"]]:
                observed = upright.crop(area["box"])
                region = original.crop(area["source_box"])
                if record["id"] == "shop-1":
                    region = region.transpose(Image.Transpose.ROTATE_270)
                self.assertEqual(region.size, observed.size)
                self.assertEqual(region.tobytes(), observed.tobytes())
            extraction = record["observations"]["extraction"]
            for f, shown in zip(extraction["fields"], view["fields"], strict=True):
                self.assertIsNone(shown["score"])
                self.assertEqual(f["source_box"]["bounds"], shown["source_box"])
                self.assertEqual(f["source_box"]["page"], view["number"])
                for word in f["words"] + f["anchors"]:
                    item = view["lines"][word["line_index"]]["words"][word["word_index"]]
                    self.assertEqual(item["source_box"], word["source_box"]["bounds"])
                    self.assertEqual(item["score"], word["confidence"])

    def test_reference_free_ui_and_one_silent_misread(self):
        bundle = self.bundle
        self.assertEqual(roster_digest(bundle.roster), bundle.run["roster_sha256"])
        self.assertEqual(evaluate(bundle.roster, bundle.run), bundle.report)
        self.assertEqual(bundle.review["metrics"], dict(pages=6, exact_pages=2, words=227, exact_words=219,
                                                       numeric_errors=8, silent_numeric_errors=1))
        expected = dict(lines=86, raw_exact_lines=81, numeric_fields=41, numeric_omitted=1,
                        numeric_split=1, numeric_reassigned=2, numeric_merged=2,
                        covered_numeric_errors=7, silent_numeric_errors=1)
        for key, value in expected.items():
            self.assertEqual(bundle.report["total"][key], value)
        silent = [key for key, row in bundle.report["pages"].items() if row["counts"]["silent_numeric_errors"]]
        self.assertEqual(silent, ["shop-1"])
        self.assertIn("২৩০.০০", json.dumps(bundle.roster, ensure_ascii=False))
        for data in (bundle.review, bundle.run, bundle.evidence):
            self.assertNotIn("২৩০.০০", json.dumps(data, ensure_ascii=False))
        receipt = self.views[3]
        self.assertEqual(receipt["issues"], [])
        self.assertEqual(receipt["fields"][-1]["normalized"], "280.00")
        self.assertEqual(receipt["lines"][9]["words"][1]["score"], .999)
        # An unrelated warning or the absence of a region must not cover the invoice.
        unseen = deepcopy(bundle.run)
        unseen["pages"][0]["flags"] = [self.views[0]["fields"][-1]["box"]]
        self.assertEqual(evaluate(bundle.roster, unseen)["total"]["silent_numeric_errors"], 2)

    def test_each_intervention_and_truthful_position_links(self):
        invoice, _, bank, _, statement, transfers = self.views
        self.assertEqual(invoice["fields"][0]["normalized"], "00872")
        check = invoice["lines"][6]["words"][0]["check"]
        self.assertEqual((check["status"], check["candidate"]["text"]), ("differs", "০০৪৭২"))
        self.assertEqual([issue["code"] for issue in bank["issues"]], ["split", "unread_ink"])
        self.assertEqual(bank["fields"][3]["refs"], [[9, 0], [9, 1]])
        self.assertIsNone(bank["fields"][3]["normalized"])
        self.assertEqual(bank["fields"][4]["refs"], [])
        self.assertEqual(bank["fields"][5]["normalized"], "125400.50")
        self.assertEqual([f["normalized"] for f in transfers["fields"][1:5]],
                         ["0632", "0471", None, None])
        self.assertEqual([issue["field_id"] for issue in transfers["issues"]
                          if issue["code"] == "possible_swap"], ["origin", "destination"])
        self.assertEqual([t["rows"] for t in statement["tables"]], [4, 2])
        self.assertEqual(statement["fields"][0]["normalized"], "00172384")
        self.assertEqual(self.bundle.structure["total"], dict(fields=25, exact_fields=17,
                         tables=4, exact_tables=4, cells=49, exact_cells=49, located_cells=49,
                         empty_cells=3, spanning_cells=2, extra_fields=0, extra_tables=0, extra_cells=0))

    def test_clean_control_is_identical_input_and_no_warnings(self):
        other = guarded_build(faults=False)
        self.assertEqual(other.roster, self.bundle.roster)
        self.assertNotEqual(other.run["revision"], self.bundle.run["revision"])
        counts = other.report["total"]
        self.assertEqual((counts["words"], counts["exact_words"]), (227, 227))
        self.assertEqual((counts["exact_pages"], counts["exact_numeric_fields"]), (6, 41))
        self.assertEqual((counts["region_flags"], counts["numeric_errors"]), (0, 0))
        self.assertEqual(other.structure["total"]["exact_fields"], 25)
        self.assertEqual(other.structure["total"]["exact_cells"], 49)

    def test_opt_in_trial_supplies_evidence_without_changing_a_reading(self):
        with self.assertRaises(ValueError):
            build(check_amounts=1)
        checked = guarded_build(check_amounts=True)
        self.assertEqual(checked.roster, self.bundle.roster)
        self.assertEqual(checked.structure, self.bundle.structure)
        self.assertEqual(evaluate(checked.roster, checked.run), checked.report)
        self.assertNotIn("amount_method", self.bundle.review)
        self.assertEqual(checked.review["amount_method"], "printed-amount-v1")
        self.assertTrue(checked.run["revision"].startswith("printed-amount-v1-"))
        for old, new in zip(self.bundle.run["pages"], checked.run["pages"], strict=True):
            self.assertEqual(new, dict(old, flags=new["flags"]))
        expected = dict(region_flags=9, reviewed_pages=4, withheld_words=7, delivered_words=219,
                        raw_exact_words=219, exact_words=219, numeric_errors=8, covered_numeric_errors=8,
                        silent_numeric_errors=0, raw_exact_numeric_fields=33)
        for key, value in expected.items():
            self.assertEqual(checked.report["total"][key], value)

        views = [p for d in checked.review["documents"] for p in d["pages"]]
        for record, view, old in zip(checked.evidence["pages"], views, self.views, strict=True):
            self.assertEqual(view["lines"], old["lines"])
            for part in ("request", "metadata", "response"):
                self.assertNotIn("amount_checks", record[part])
                self.assertNotIn("check_amounts", record[part])
            checks = record["observations"]["amount_checks"]
            self.assertEqual((checks["page"], checks["copy_version"]), (view["number"], view["copy_version"]))
            owners = {(x["id"], None): x for x in view["fields"]}
            owners.update({(None, c["id"]): c for t in view["tables"] for c in t["cells"]})
            for item in checks["items"]:
                owner = owners.pop((item["field_id"], item["cell_id"]))
                self.assertEqual(owner["amount_check"],
                                 {k: v for k, v in item.items() if k not in ("field_id", "cell_id")})
                self.assertIn([item["line_index"], item["word_index"]], owner["refs"])
            self.assertFalse(any("amount_check" in v for v in owners.values()))

        receipt = views[3]
        amount = receipt["fields"][-1]
        self.assertEqual(amount["amount_check"], dict(line_index=9, word_index=1,
                                                       status="differs", candidate="২৩০.০০"))
        self.assertEqual((amount["text"], amount["normalized"], amount["score"]), ("২৮০.০০", "280.00", None))
        issue, = receipt["issues"]
        self.assertEqual((issue["code"], issue["field_id"], issue["refs"]), ("amount_difference", "paid", [[9, 1]]))
        self.assertEqual(issue["box"], amount["box"])
        l, t, r, b = amount["box"]
        self.assertEqual(issue["source_box"], [t, receipt["width"]-r, b, receipt["width"]-l])
        self.assertEqual(checked.run["pages"][3]["flags"], [issue["source_box"]])
        with patch("trials.review.__main__.build", return_value=checked) as run, redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["--check-amounts"]), 0)
        run.assert_called_once_with(faults=True, check_amounts=True)
        self.assertEqual(json.loads(out.getvalue())["amount_checks"], dict(agrees=21, differs=1, inconclusive=0))

    def test_opt_in_clean_control_and_new_cli(self):
        control = guarded_build(faults=False, check_amounts=True)
        self.assertEqual(control.roster, self.bundle.roster)
        self.assertEqual(control.report["total"]["exact_words"], 227)
        self.assertEqual(control.report["total"]["region_flags"], 0)
        with patch("trials.review.__main__.build", return_value=control) as run, redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["--check-amounts", "--clean"]), 0)
        run.assert_called_once_with(faults=False, check_amounts=True)
        self.assertEqual(json.loads(out.getvalue())["amount_checks"], dict(agrees=22, differs=0, inconclusive=0))

    def test_failed_calls_retain_denominators_and_no_partial_results(self):
        bundle = guarded_build(faults=False, actions={"press-2": "stale", "bank-1": "refused"})
        docs = list(documents())
        self.assertIsNone(bundle.review)
        for index, expected in [(1, "invalid_reply"), (2, "gateway_refused")]:
            row = bundle.run["pages"][index]
            self.assertEqual(row["status"], "rejected")
            self.assertTrue(row["page_flag"])
            self.assertEqual(row["lines"], [])
            evidence = bundle.evidence["pages"][index]
            self.assertNotIn("observations", evidence)
            self.assertIn("gateway_call_id", evidence["response"])
            self.assertEqual(evidence["response"]["error"]["code"], expected)
            doc = docs[0 if index == 1 else 1]
            n = evidence["request"]["page"]-1
            frame = source(doc, n)
            original = Exchange(evidence["http_status"], evidence["request"],
                                evidence["response"], evidence["metadata"])
            for bad in ("receipt", "stale", "peer", "page", "partial"):
                altered = deepcopy(original)
                if bad == "receipt":
                    del altered.response["gateway_call_id"]
                elif bad == "stale":
                    altered.metadata["copy_version"] = "old"
                elif bad == "peer":
                    del altered.response["gateway_call_id"]
                    altered.metadata = None
                elif bad == "page":
                    if n:
                        del altered.response["page"]
                    else:
                        altered.response["page"] = 1
                else:
                    altered.response["lines"] = []
                with self.subTest(case=bad, index=index), self.assertRaises(ValueError):
                    bind(doc, n, frame, altered)
        counts = bundle.report["total"]
        self.assertEqual((counts["pages"], counts["failed_pages"], counts["words"]), (6, 2, 227))
        self.assertEqual(counts["covered_numeric_errors"], 8)
        self.assertEqual(counts["silent_numeric_errors"], 0)
        with TemporaryDirectory() as folder:
            preview, data = Path(folder)/"no.html", Path(folder)/"failed"
            with patch("trials.review.__main__.build", return_value=bundle), \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(["--preview", str(preview), "--export", str(data)])
            self.assertEqual(code, 1)
            self.assertTrue((data/"report.json").exists())
            self.assertFalse((data/"review.json").exists() or preview.exists())

    def test_different_page_caller_receipt_version_usage_and_source_are_rejected(self):
        doc = next(documents())
        evidence = self.records[1]
        frame = source(doc, 1)
        clean = Exchange(200, evidence["request"], evidence["response"], evidence["metadata"])
        self.assertIsNotNone(bind(doc, 1, frame, clean))
        with self.assertRaises(ValueError):
            bind(doc, 0, source(doc, 0), clean)
        with self.assertRaises(ValueError):
            bind(doc, 1, dict(frame, sha256="0"*64), clean)
        for path, wrong in [
                (("request", "product"), "DataMesh"), (("metadata", "copy_version"), "old"),
                (("request", "idempotency_key"), ""), (("response", "private"), True),
                (("response", "elapsed_ms"), "0"), (("response", "page_count"), 2.0),
                (("response", "raster", "page"), 2.0), (("response", "source", "height"), 1280.0),
                (("response", "model_version"), "new"), (("response", "gateway_call_id"), "gw"),
                (("response", "usage", "total_tokens"), 1), (("response", "correlation_id"), "bad"),
                (("response", "source", "width"), 1), (("response", "document_version"), "old"),
                (("response", "lines", 0, "source_box", "page"), 1),
                (("response", "lines", 0, "words", 0, "source_box", "bounds", 0), 1),
                (("response", "lines", 0, "source_box", "bounds", 0),
                 float(clean.response["lines"][0]["source_box"]["bounds"][0])),
                (("response", "alignment", "status"), "unknown"),
                (("response", "lines", 0, "words", 0, "metadata"), "extra")]:
            copy = deepcopy(clean)
            obj = vars(copy)
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = wrong
            with self.subTest(path=path), self.assertRaises(ValueError):
                bind(doc, 1, frame, copy)

    def test_unboxed_issues_keep_distinct_line_numbers_without_assigning_coordinates(self):
        doc = next(documents())
        record = self.records[0]
        x = Exchange(200, record["request"], record["response"], record["metadata"])
        grid = bind(doc, 0, source(doc, 0), x)
        observed = dict(record["observations"], issues=[
            dict(code="line_conflict", refs=[], field_id=None, cell_id=None, box=None, line_index=i)
            for i in (0, 1)])
        view = project("press-1", x.response, observed, doc.pages[0].labels, grid)
        for i, issue in enumerate(view["issues"], 1):
            for name in issue["label"].values():
                self.assertIn(str(i), name)
            self.assertIsNone(issue["box"])
            self.assertIsNone(issue["source_box"])
        self.assertEqual(len(view["issues"]), 2)

    def test_layout_credit_requires_actual_assignments_and_conversions(self):
        paper = next(documents()).pages[0]
        record = self.records[0]
        observations = record["observations"]
        extraction = observations["extraction"]
        field = extraction["fields"][1]
        cell = extraction["tables"][0]["cells"][7]
        for target, change, count in (
                (field, {"kind": "text"}, "exact_fields"),
                (field["words"][0], {"word_index": 0}, "exact_fields"),
                (field["box"], {"bounds": [0, 0, 1000, 1280]}, "exact_fields"),
                (cell, {"kind": "text"}, "exact_cells"),
                (cell, {"normalized": "999.99"}, "exact_cells"),
                (cell["words"][0], {"line_index": 0}, "exact_cells")):
            with patch.dict(target, change):
                measured = audit.inspect(paper, observations, record["response"])
                self.assertEqual(measured[count], self.bundle.structure["pages"]["press-1"][count]-1)
                self.assertEqual((measured["exact_tables"], measured["located_cells"]), (1, 18))
        with patch.dict(extraction, {"fields": extraction["fields"] + [field]}):
            with self.assertRaises(ValueError):
                audit.inspect(paper, observations, record["response"])

    def test_failed_writes_do_not_replace_racing_targets_or_leave_partial_exports(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            data, html = root/"data", root/"view.html"
            link = os.link
            def interrupt(src, dest):
                if dest.name == "report.json":
                    raise OSError("full")
                link(src, dest)
            with patch("os.link", side_effect=interrupt), self.assertRaises(OSError):
                publish(self.bundle, preview=html, export=data)
            self.assertEqual(list(root.iterdir()), [])
            def race(src, dest):
                if dest == html:
                    dest.write_text("Existing preview")
                link(src, dest)
            with patch("os.link", side_effect=race), self.assertRaises(FileExistsError):
                publish(self.bundle, preview=html, export=data)
            self.assertEqual(html.read_text(), "Existing preview")
            self.assertFalse(data.exists())

    def test_export_hashes_safe_creation_and_repeatable_score(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path, data = root/"sample.html", root/"examples"
            publish(self.bundle, preview=path, export=data)
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            self.assertIn("Comptech", path.read_text())
            self.assertNotIn("২৩০.০০", path.read_text())
            hashes = json.loads((data/"sha256.json").read_bytes())
            self.assertEqual(set(hashes), {name+".json" for name in vars(self.bundle)})
            for key, item in vars(self.bundle).items():
                name = key+".json"
                raw = (data/name).read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), hashes[name])
                self.assertEqual(json.loads(raw), item)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                publish(self.bundle, preview=path, export=root/"unused")
            self.assertFalse((root/"unused").exists())
            with self.assertRaises(FileExistsError):
                publish(self.bundle, export=data)
            self.assertEqual(path.read_bytes(), original)
            (root/"link").symlink_to(root/"absent")
            with self.assertRaises(FileExistsError):
                publish(self.bundle, preview=root/"link")
            self.assertFalse((root/"absent").exists())
            with self.assertRaises(ValueError):
                publish(self.bundle, preview=root/"new", export=root/"new")
