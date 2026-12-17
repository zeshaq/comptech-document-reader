"""A bilingual invoice for exercising the scripted lab-3 protocol, without I/O."""
import json
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageFont, features

from reader import engine, layout, png
from reader.gateway import Gateway

FONTS = Path("/usr/share/fonts/truetype/noto")
W, H = 880, 1060
PAPER = 238
INK = 43


def draw_invoice():
    """Measure the ink on each word layer before combining the page."""
    if not features.check("raqm"):
        raise RuntimeError("The invoice needs Pillow with RAQM for Bangla shaping")
    sheet = Image.new("L", (W, H), PAPER)
    pen = ImageDraw.Draw(sheet)
    for y in (197, 405, 487, 706, 855, 949):
        pen.line((62, y, W-62, y), fill=170 if y == 197 else 193, width=2)
    pen.rectangle((62, 406, W-62, 485), fill=224)

    lines = []

    def row(baseline, fields, *, size=32, bold=False):
        words = []
        for x, text in fields:
            runs = []
            for token in text.split():
                bengali = any("\u0980" <= ch <= "\u09ff" for ch in token)
                family = "NotoSansBengali" if bengali else "NotoSans"
                weight = "Bold" if bold else "Regular"
                face = ImageFont.truetype(str(FONTS / f"{family}-{weight}.ttf"), size)
                runs.append((token, face, "Bengali" if bengali else "Latin"))
            if x < 0:
                x = -x - sum(face.getlength(t+" ") for t, face, _ in runs)
                x += runs[-1][1].getlength(" ")
            for token, face, script in runs:
                mask = Image.new("L", sheet.size)
                ImageDraw.Draw(mask).text((round(x), baseline), token, font=face, anchor="ls", fill=255)
                bounds = list(mask.getbbox())
                if words and words[-1]["bounds"][2] > bounds[0]:
                    raise ValueError("Overlapping invoice fields")
                sheet.paste(INK, mask=mask)
                words.append(dict(text=token, bounds=bounds, script=script, confidence=0.96))
                x += face.getlength(token + " ")
        scripts = {w["script"] for w in words}
        xs, ys, xe, ye = zip(*(w["bounds"] for w in words))
        lines.append(dict(text=" ".join(w["text"] for w in words), words=words,
                          script="Mixed" if len(scripts) > 1 else scripts.pop(),
                          bounds=[min(xs), min(ys), max(xe), max(ye)], confidence=0.96))

    row(110, [(62, "পদ্মা বইঘর"), (-818, "INVOICE")], size=52, bold=True)
    row(160, [(62, "Padma Books"), (-818, "INV-0248")], size=27)
    row(268, [(62, "BILL TO"), (-818, "তারিখ")], size=24, bold=True)
    row(326, [(62, "Meghna Library"), (-818, "১৪ জুন ২০২৬")], size=33)
    row(455, [(80, "বিবরণ"), (-467, "Qty"), (-616, "Rate"), (-800, "Amount")], size=27, bold=True)
    for y, item, qty, rate, amount in [
        (550, "গল্পের বই", "৩", "২৫০", "৭৫০"),
        (610, "Notebook", "৫", "৮০", "৪০০"),
        (670, "কলম", "৪", "২৫", "১০০"),
    ]:
        row(y, [(80, item), (-467, qty), (-616, rate), (-800, amount)])
    row(765, [(405, "Subtotal"), (-800, "১,২৫০")], size=29)
    row(822, [(405, "Discount"), (-800, "৫০")], size=29)
    row(918, [(80, "সর্বমোট"), (-800, "১,২০০ টাকা")], size=39, bold=True)
    row(1010, [(62, "ধন্যবাদ"), (-818, "Thank you")], size=26)
    return sheet.tobytes(), lines


class InvoiceScript(Gateway):
    """Match each exact crop to its scripted response, with no socket."""

    def __init__(self, pixels, bands, lines):
        super().__init__(None, time.monotonic()+2, lambda: False, engine.MAX_REPLY)
        self.crops = []
        for (top, bottom), line in zip(bands, lines, strict=True):
            if not top <= line["bounds"][1] < line["bounds"][3] <= bottom:
                raise ValueError("Invoice line falls outside the crop")
            relative = json.loads(json.dumps(line))
            for item in (relative, *relative["words"]):
                item["bounds"][1] -= top
                item["bounds"][3] -= top
            self.crops.append((layout.line_png(W, pixels, top, bottom), relative))

    def post(self, body, receipt):
        request = json.loads(body)
        index = receipt["line_index"]
        version = request["metadata"]["copy_version"]
        expected, line = self.crops[index]
        image = request["messages"][0]["content"][1]["image_url"]["url"]
        if image != "data:image/png;base64," + expected or request["metadata"]["line_index"] != index:
            raise ValueError("Unexpected scripted crop")
        page = dict(page=1, copy_version=version, lines=[line])
        message = dict(role="assistant", content=json.dumps(page))
        response = dict(id=f"invoice-{index}", model=engine.MODEL, model_version=engine.MODEL_VERSION,
                        usage=dict(prompt_tokens=0, completion_tokens=0, total_tokens=0),
                        choices=[dict(finish_reason="stop", message=message)])
        result = json.dumps(response).encode()
        self.remaining_bytes -= len(result)
        if self.remaining_bytes < 0:
            raise ValueError("Scripted reply budget exceeded")
        return result


def replay():
    raw, lines = draw_invoice()
    copy, prepared = layout.prepare_with_pixels(W, H, raw)
    bands = layout.line_bands(W, H, prepared)
    request = dict(zip(engine.IDENTITY, engine.CALLERS["lab-a"]), call_id="invoice",
                   correlation_id="invoice-demo", **engine.FIXED)
    script = InvoiceScript(prepared, bands, lines)
    trace = {}
    result = engine.read_lines(request, copy, prepared, bands, script, trace)
    return png.encode(W, H, raw), copy, lines, result
