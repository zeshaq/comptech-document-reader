"""Draw new stationery. Keep reference ink masks separate from recognition results."""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO

from reader.digit_shapes import FONT_ROOT


def label(en, bn):
    return {"en": en, "bn": bn}


def union(boxes):
    x, y, u, v = zip(*boxes)
    return [min(x), min(y), max(u), max(v)]


@lru_cache(maxsize=64)
def font(bengali, bold, size):
    from PIL import ImageFont
    face = "NotoSansBengali" if bengali else "NotoSans"
    face += "-Bold.ttf" if bold else "-Regular.ttf"
    return ImageFont.truetype(BytesIO((FONT_ROOT / face).read_bytes()), size)


@dataclass(frozen=True)
class Print:
    x: int
    text: str
    size: int = 30
    bold: bool = False
    tone: int = 24
    tag: str = ""
    right: bool = False


class Paper:
    def __init__(self, layout, *, language="mixed", width=1000, height=1280):
        from PIL import Image, ImageDraw, features
        if not features.check("raqm"):
            raise RuntimeError("Install Pillow with RAQM to print these samples.")
        self.image = Image.new("L", (width, height), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.layout = layout
        self.language = language
        self.lines = []
        self.ranges = []
        self.fields = []
        self.tables = []
        self.labels = {}
        self.settings = {}
        self.grids = {}
        self.tags = {}

    def _words(self, run, baseline):
        from PIL import Image, ImageDraw
        tokens = run.text.split()
        faces = [font(any("\u0980" <= c <= "\u09ff" for c in t), run.bold, run.size)
                 for t in tokens]
        lengths = [round(face.getlength(t)) for face, t in zip(faces, tokens)]
        gap = round(run.size * .31)
        x = run.x - (sum(lengths) + (len(tokens)-1)*gap if run.right else 0)
        words = []
        for text, face, advance in zip(tokens, faces, lengths):
            left, top, right, bottom = face.getbbox(text, anchor="ls")
            mask = Image.new("L", (right-left, bottom-top))
            ImageDraw.Draw(mask).text((-left, -top), text, anchor="ls", fill=255, font=face)
            a, b, c, d = mask.point([0]*128 + [255]*128).getbbox()
            l, t = x+left, baseline+top
            box = [l+a, t+b, l+c, t+d]
            if not (0 <= box[0] < box[2] <= self.image.width
                    and 0 <= box[1] < box[3] <= self.image.height):
                raise ValueError(f"Run outside page at {x}, {baseline}")
            self.image.paste(run.tone, (l, t, l+mask.width, t+mask.height), mask)
            words.append(dict(text=text, box=box))
            x += advance + gap
        return words

    def line(self, y, *runs):
        words = []
        for run in runs:
            chunk = self._words(run, y)
            i, j = len(self.lines), len(words)
            if run.tag:
                if len(chunk) != 1 or run.tag in self.tags:
                    raise ValueError("Each intervention needs one distinct target")
                self.tags[run.tag] = (i, j)
            digits = [k for k, word in enumerate(chunk) if any(c.isdigit() for c in word["text"])]
            if digits:
                # A run is one logical value, including any detached currency or sign.
                self.ranges.append([i, j, j+len(chunk)])
            words.extend(chunk)
        if any(a["box"][2] > b["box"][0] for a, b in zip(words, words[1:])):
            raise ValueError(f"Overlapping text at {y}")
        self.lines.append(dict(words=words, text=" ".join(w["text"] for w in words),
                               box=union([w["box"] for w in words])))

    def rule(self, y, tone=171, width=2):
        self.draw.rectangle((60, y, self.image.width-60, y+width-1), fill=tone)

    def heading(self, brand, title, sub, *, name="SHALUK", subtitle="PRESS"):
        # A little folded flower above a stalk, printed in the two inks on the page.
        draw = self.draw
        draw.polygon([(62, 64), (86, 75), (96, 96), (72, 88)], fill=55)
        draw.polygon([(97, 96), (107, 75), (131, 64), (121, 88)], fill=55)
        draw.polygon([(96, 48), (106, 66), (96, 83), (86, 66)], fill=5)
        draw.rounded_rectangle((81, 100, 112, 105), radius=2, fill=60)
        self.line(76, Print(148, name, 32, True))
        self.line(106, Print(149, subtitle, 19, True, 75))
        self.line(90, Print(self.image.width-60, brand, 23, True, 77, right=True))
        self.rule(135, 34, 3)
        self.line(217, Print(57, title, 54, True))
        self.line(267, Print(61, sub, 25, False, 82))

    def foot(self, left, right):
        h = self.image.height
        self.rule(h-100)
        self.line(h-54, Print(60, left, 21, False, 84),
                  Print(self.image.width-60, right, 21, True, 84, right=True))

    def field(self, key, kind, title, *, bounds=None, labels=None, digits=None, required=False):
        if (bounds is None and labels is None) or key in self.labels:
            raise ValueError("Choose a fixed area or a printed label under a unique ID")
        self.labels[key] = title
        spec = dict(id=key, kind=kind)
        if bounds is not None:
            spec["bounds"] = bounds
        if labels is not None:
            spec["labels"] = labels
        self.fields.append(spec)
        if required or digits is not None:
            self.settings[key] = dict(required=required, digits=digits)

    def grid(self, key, title, xs, ys, kinds, rows, spans=(), *, size=26):
        """Draw rules, then render values. The template sees only a search area and kinds."""
        nr, nc = len(ys)-1, len(xs)-1
        if len(rows) != nr or any(len(row) != nc for row in rows) or len(kinds) != nc:
            raise ValueError("Bad print grid")
        self.tables.append(dict(id=key, bounds=[xs[0]-8, ys[0]-8, xs[-1]+10, ys[-1]+10],
                                kinds=kinds, header_rows=1))
        self.labels[key] = title
        self.draw.rectangle((xs[0], ys[0], xs[-1], ys[1]), fill=237)
        joined = {(r, c): (rs, cs) for r, c, rs, cs in spans}
        cells, used = [], set()
        for i, row in enumerate(rows):
            ink = []
            for j, value in enumerate(row):
                if (i, j) in used:
                    if value is not None:
                        raise ValueError("Covered cell must be null")
                    continue
                ri, cj = joined.get((i, j), (1, 1))
                if i+ri > nr or j+cj > nc or value is None:
                    raise ValueError("Invalid span")
                for r in range(i, i+ri):
                    for c in range(j, j+cj):
                        if (r, c) in used:
                            raise ValueError("Overlapping spans")
                        used.add((r, c))
                x, y, u, v = xs[j], ys[i], xs[j+cj], ys[i+ri]
                for a in (x, u):
                    self.draw.rectangle((a, y, a+1, v+1), fill=0)
                for b in (y, v):
                    self.draw.rectangle((x, b, u+1, b+1), fill=0)
                tag = ""
                if isinstance(value, tuple):
                    value, tag = value
                cells.append(dict(row=i, column=j, row_span=ri, column_span=cj,
                                  box=[x+2, y+2, u, v], text=value))
                if value:
                    numeric = j > 0 and kinds[j] in ("amount", "number", "id") and cj == 1
                    ink.append(Print(u-17 if numeric else x+17, value, size if i else size-2,
                                     not i or cj > 1, tag=tag, right=numeric))
            if ink:
                self.line((ys[i]+ys[i+1])//2 + size*3//8, *ink)
                for word in self.lines[-1]["words"]:
                    x, y, u, v = word["box"]
                    if not any(l+3 <= x and t+3 <= y and u <= r-3 and v <= b-3
                               for l, t, r, b in (item["box"] for item in cells)):
                        raise ValueError(f"Text too close to {key} rule at row {i}, {word}")
        self.grids[key] = dict(rows=nr, columns=nc, cells=cells,
                               box=[xs[0], ys[0], xs[-1]+2, ys[-1]+2])

    def template(self):
        return dict(version="form-v1", fields=self.fields, tables=self.tables)
