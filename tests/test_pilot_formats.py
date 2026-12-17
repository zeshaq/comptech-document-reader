"""Generated stand-ins only. Do not open the retrospective panel in this suite."""
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bench.digits.replay import Reading
from bench.pilot import formats
from document_samples import IMAGES
from reader import layout, png
from trials.formats.samples import save


def digest(data):
    return sha256(data).hexdigest()


def zone():
    w, h = formats.W, formats.H
    return bytes(21 if (17 <= x < 65 and 19 <= y < 37) or (122 <= x < 177 and 208 <= y < 229)
                 else 253 for y in range(h) for x in range(w))


class FormatAudit(unittest.TestCase):
    def test_a_corrupted_decision_stops_before_access_to_labels(self):
        with patch.object(formats.archive, "sealed") as gate, \
                patch.object(formats.archive, "predict", return_value={}), self.assertRaises(ValueError):
            formats.verify(Path("fake"), Path("fake"))
        self.assertEqual(gate.call_count, 1)
        self.assertEqual(gate.call_args.args[0].name, "metadata.json")

    def test_each_occurrence_uses_its_offset_without_inventing_text_or_locations(self):
        reading = Reading("007", (3, 2, 18, 19), "differs", "০০৭")
        def band(key, top):
            return {"id": key, "bounds": [0, top, 880, top+30]}
        bands = [band("A", 10), band("A", 56), band("B", 140)]
        readings = dict(A=(880, 30, [reading]), B=(880, 30, []))
        identity = dict(id="sheet-1", sha256=digest(b"test"))
        for turn, box in ((1, [3, 12, 18, 29]), (6, [12, 862, 29, 877]), (8, [595, 3, 612, 18])):
            out = formats._observed(bands, readings, turn, identity)
            self.assertEqual(len(out["lines"]), 2)
            self.assertEqual(out["flags"][0], box)
            self.assertNotEqual(out["flags"][1], box)
            self.assertEqual(out["lines"][0], dict(text="007", box=box, words=[dict(text="007", box=box)]))
            self.assertNotIn("০০৭", json.dumps(out, ensure_ascii=False))
        with self.assertRaises(ValueError):
            formats._observed(bands, dict(readings, B=(876, 30, [])), 1, identity)

    def test_prepare_reconstruct_and_reject_modified_joins(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"originals").mkdir()
            (root/"copies").mkdir()
            w, h = formats.W, formats.H
            pixels = zone()
            image = base64.b64decode(png.encode(w, h, pixels))
            key = digest(image)
            (root/"originals"/(key+".png")).write_bytes(image)
            copy, prepared = layout.prepare_with_pixels(w, h, pixels)
            raw = base64.b64decode(copy.pop("image_base64"))
            (root/"copies"/(digest(raw)+".png")).write_bytes(raw)
            page = dict(format="png", orientation=1, clockwise=0, nonce="a"*32, error=None,
                        copy=copy, original_sha256=key, raster_sha256=key, prepared_sha256=digest(raw), bands=[])
            for i, (t, b) in enumerate([(9, 47), (198, 239)]):
                bounds = [0, t, w, b]
                row = base64.b64decode(png.encode(w, b-t, prepared[t*w:b*w]))
                version = "contrast-v1-line-v1-"+"a"*32+f"-{i}"
                page["bands"].append(dict(id=digest(row), crop_version=version,
                                          bounds=bounds, source=bounds, original=bounds))
            self.assertEqual(formats._render(root, page), (key, pixels))
            formats._verify_crops(root, page, pixels)
            for name in ("id", "crop_version", "original", "bounds", "source"):
                broken = deepcopy(page)
                broken["bands"][1][name] = page["bands"][0][name]
                with self.subTest(name=name), self.assertRaises(ValueError):
                    formats._verify_crops(root, broken, pixels)
            (root/"copies"/(digest(raw)+".png")).write_bytes(raw[:-1])
            with self.assertRaises(ValueError):
                formats._verify_crops(root, page, pixels)
            (root/"originals"/(key+".png")).write_bytes(image+b"\0")
            with self.assertRaises(ValueError):
                formats._render(root, page)

    @unittest.skipUnless(IMAGES, "The orientation check requires Pillow and Linux")
    def test_both_jpeg_orientations_verify_stored_bytes(self):
        from PIL import Image
        w, h = formats.W, formats.H
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"originals").mkdir()
            for turn, rotate in ((6, Image.Transpose.ROTATE_90), (8, Image.Transpose.ROTATE_270)):
                image = Image.frombytes("L", (w, h), zone()).transpose(rotate)
                exif = Image.Exif()
                exif[274] = turn
                raw = save(image, "JPEG", exif=exif, quality=88)
                dst = root/"originals"/(digest(raw)+".jpeg")
                dst.write_bytes(raw)
                with Image.open(dst) as photo:
                    source = base64.b64decode(png.encode(h, w, photo.tobytes()))
                    upright = photo.transpose(rotate).transpose(Image.Transpose.ROTATE_180).tobytes()
                raster = base64.b64decode(png.encode(w, h, upright))
                page = dict(format="jpeg", orientation=turn, number=1, total=1,
                            original_sha256=digest(raw), raster_sha256=digest(raster))
                self.assertEqual(formats._render(root, page), (digest(source), upright))
                with self.assertRaises(ValueError):
                    formats._render(root, dict(page, orientation=14-turn))

    def test_two_runs_on_the_same_readings_return_aggregates_only(self):
        rows = []
        for i in range(32):
            ident = dict(id=f"sheet-{i}", sha256=digest(str(i).encode()))
            strings = [str(i), "11", "০৩"] + ["word"] * 18
            words = [dict(text=t, box=[30*j, 3, 30*j+19, 28]) for j, t in enumerate(strings)]
            line = dict(text=" ".join(strings), words=words, box=[0, 3, 619, 28])
            page = dict(format="png", orientation=1, gold=[line], original_sha256=ident["sha256"])
            ref = formats._reference(page, ident)
            actual = deepcopy(line)
            flags = []
            if i < 3:
                actual["words"][0]["text"] = "x"
                actual["text"] = " ".join(w["text"] for w in actual["words"])
                if i:
                    flags.append(words[0]["box"])
            obs = dict(ident, status="ok", lines=[actual], page_flag=False, flags=flags)
            rows.append((ref, obs))
        report = formats._compare("png", rows)
        self.assertTrue(report["prior_counts_match"])
        self.assertEqual(report["raw"]["silent_numeric_errors"], 3)
        self.assertEqual(report["marked"]["silent_numeric_errors"], 1)
        self.assertNotIn("sheet-", json.dumps(report))
        self.assertNotIn("word word", json.dumps(report))
        with self.assertRaises(ValueError):
            formats._compare("png", rows[:-1])
