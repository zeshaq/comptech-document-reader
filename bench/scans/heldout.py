"""Deterministic synthetic scans with independent word, line and mark references."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from struct import pack

from PIL import Image, ImageDraw, ImageFont, features


MANIFEST = Path(__file__).with_name("heldout.json")
FONTS = Path("/usr/share/fonts/truetype/noto")
# Font family, title and body sizes in pixels, space multiplier, line gap, tilt magnitude.
STYLES = (
    ("Sans", 46, 32, 1.00, 19, 1.4),
    ("Serif", 38, 25, 0.85, 12, 2.8),
    ("Serif", 42, 35, 1.15, 16, 0.7),
    ("Sans", 33, 21, 1.05, 10, 2.1),
)
TEXTS = {
    "bn": (
        ("জোনাকির নাট্যমঞ্চ", "মঙ্গলবার সন্ধ্যায় পর্দা উঠবে।", "গল্পটি শুরু হয় এক গাঁয়ে।",
         "বাঁ দিকের দরজাটি খোলা থাকবে।", "সামনে ২৪টি আসন খালি আছে।", "ঘণ্টা বাজলে নীরব থাকুন।"),
        ("ঝিনুকের সংগ্রহশালা", "প্রদর্শনী কক্ষ ৩", "ফিকে সাদা শাঁখ কোথায়?",
         "কাচের নিচে শামুকের খোলস দেখুন।", "ছুঁয়ে দেখার অনুমতি নেই।", "বাইরে রাখা খাতায় মন্তব্য লিখুন।"),
        ("বাঁধাকপির বীজতলা", "ভেজা মাটিতে সরু দাগ টানো।", "এক আঙুল ফাঁক রেখে বীজ বসাও।",
         "একটুখানি ঝুরঝুরে মাটি ছড়িয়ে দাও।", "সাত দিন ছায়ায় ঢেকে রাখো।", "প্রথম পাতা কখন দেখা গেল?"),
        ("পাহাড়ি পথের খোঁজে", "প্রথম বাঁকে বাঁশের সাঁকো আছে।", "প্রতি দলে ৫ জন থাকবেন।",
         "ঝরনার ধারে থামুন, জলপান করুন।", "শুকনো পাতা কুড়িয়ে নেবেন না।", "সূর্য ডোবার আগেই ফিরে আসুন।"),
    ),
    "en": (
        ("Blueberry orchard", "Two jars of jam are ready.", "Pick ripe berries before lunch.",
         "Weigh each box of fruit.", "Is the newest batch too sweet?", "Label it with a silver pen."),
        ("Clockmaker's log", "The brass pendulum stopped twice.", "I fitted a brighter minute hand.",
         "Test it for 45 minutes.", "Does the tiny bell still ring?", "Oil the gears next Friday."),
        ("Aquarium shift", "Check both pumps at 8 am.", "Rinse the filter in fresh water.",
         "Quietly lower the tiny net.", "Are the little fish hiding again?", "Log the count for each tank."),
        ("A map of grey craters", "Find the narrow rim above pit 2.", "Draw a circle around it.",
         "How big is its shadow?", "Join points A, B and C.", "Keep the map flat, please!"),
    ),
    "mixed": (
        ("গানের তালিকা Song list", "প্রথম গান Morning breeze", "পরের শিল্পী Lila and friends",
         "পাঁচ মিনিট বিরতি Short break", "গান ৩ নীল আকাশ Blue sky", "শেষ মঞ্চায়ন Final chorus"),
        ("Summer fair গ্রীষ্মের মেলা", "শীতল পানীয় Cool drinks", "লেবুর শরবত Lemonade ২০ টাকা",
         "তেঁতুলের রস Tamarind juice ২৫ টাকা", "পুনর্ব্যবহারযোগ্য গ্লাস Reusable cups"),
        ("Chess club দাবা সংঘ", "বোর্ড ২ Board two", "সাদা ঘুঁটি White pieces",
         "কালো ঘুঁটি Black pieces", "সময়সীমা Time limit ১০ মিনিট", "কার চাল? Whose move is next?",
         "খেলা শেষে Please reset the board."),
        ("মাটির কর্মশালা Clay studio", "প্রথম ধাপ Mix the clay.", "পরের ধাপ Shape a bowl.",
         "নকশা Design ৫টি পাতা", "রং Off-white and green", "তলায় লেখো Date and initials"),
    ),
}


@lru_cache(maxsize=32)
def font(family, size, weight):
    return ImageFont.truetype(str(FONTS / f"Noto{family}-{weight}.ttf"), size)


def placements(rows, style):
    family, title, body, spacing, gap, _ = style
    result = []
    width, top = 0, 38
    for line, text in enumerate(rows):
        x = 38 + (line % 3) * 8
        row = []
        for token in text.split(" "):
            script = "Bengali" if any("\u0980" <= c <= "\u09ff" for c in token) else ""
            face = font(family + script, body if line else title, "Regular" if line else "Bold")
            row.append((token, face, x, face.getbbox(token, anchor="ls")))
            x += round(face.getlength(token) + face.getlength(" ") * spacing)
        y = top - min(box[1] for _, _, _, box in row)
        result.extend((line, token, face, left, y, box) for token, face, left, box in row)
        width = max(width, x + 38)
        top = y + max(box[3] for _, _, _, box in row) + gap + (10 if line == 0 else 0)
    height = top - gap + 38
    if not (width <= 950 and height <= 640 and 20 <= len(result) <= 45):
        raise ValueError((width, height, len(result)))
    return (width, height), result


def small_components(ink, size):
    """Find detached islands on clean, antialiased word layers only."""
    unseen = set(ink)
    while unseen:
        seed = min(unseen)
        unseen.remove(seed)
        stack = [seed]
        part = {seed}
        while stack:
            x, y = stack.pop()
            for u in range(x - 1, x + 2):
                for v in range(y - 1, y + 2):
                    if (u, v) in unseen:
                        unseen.remove((u, v))
                        stack.append((u, v))
                        part.add((u, v))
        xs, ys = zip(*part)
        if (len(part) * 2 < len(ink) and len(part) <= size * size / 8
                and max(xs) - min(xs) + 1 <= size / 2 and max(ys) - min(ys) + 1 <= size * 0.4
                and any(ink[p] >= 128 for p in part)):
            yield part


def original(rows, style):
    shape, positions = placements(rows, style) if rows else ((610, 315), [])
    direct = Image.new("L", shape)
    draw = ImageDraw.Draw(direct)
    width, height = shape
    opacity, owners, tags = (bytearray(width * height) for _ in range(3))
    lines, mark_owners = [], []
    for line, token, face, x, y, (left, top, right, bottom) in positions:
        draw.text((x, y), token, font=face, fill=255, anchor="ls")
        layer = Image.new("L", (right - left, bottom - top))
        ImageDraw.Draw(layer).text((-left, -top), token, font=face, fill=255, anchor="ls")
        ink = {(x + left + i % layer.width, y + top + i // layer.width): a
               for i, a in enumerate(layer.tobytes()) if a}
        if not ink:
            raise ValueError("Blank word")
        for (u, v), a in ink.items():
            # This guard exceeds the maximum displacement at three degrees.
            if not (31 <= u < width - 31 and 31 <= v < height - 31) or owners[v * width + u]:
                raise ValueError("Clipped or overlapping ink")
            owners[v * width + u] = len(lines) + 1
            opacity[v * width + u] = a
        for part in small_components(ink, face.size):
            mark_owners.append(len(lines))
            for u, v in part:
                tags[v * width + u] = len(mark_owners)
        lines.append(line)
    if direct.tobytes() != opacity:
        raise ValueError("Isolated word layers differ from direct rendering")
    # Disjoint layers can travel together under nearest-neighbour rotation.
    # Zero means no label in each of the two one-based ID channels.
    channels = [Image.frombytes("L", shape, bytes(p)) for p in (opacity, owners, tags)]
    labels = Image.merge("RGB", channels)
    return direct, labels, lines, mark_owners


def rotate(original, angle):
    if not -3 <= angle <= 3:
        raise ValueError("Rotation exceeds the margin allowance")
    direct, labels, lines, mark_owners = original
    opacity = direct.rotate(angle, resample=Image.Resampling.NEAREST).tobytes()
    ink, owners, tags = labels.rotate(angle, resample=Image.Resampling.NEAREST).split()
    if ink.tobytes() != opacity:
        raise ValueError("Transformed layers differ from transformed page")
    words = [set() for _ in lines]
    marks = [(owner, set()) for owner in mark_owners]
    for i, (value, owner, tag) in enumerate(zip(opacity, owners.tobytes(), tags.tobytes(), strict=True)):
        if bool(owner) != bool(value) or (tag and marks[tag - 1][0] != owner - 1):
            raise ValueError("Incorrect ink ownership")
        if owner:
            point = i % direct.width, i // direct.width
            words[owner - 1].add(point)
            if tag:
                marks[tag - 1][1].add(point)
    if any(not word for word in words) or any(not mark for _, mark in marks):
        raise ValueError("Rotation erased a word or mark")
    return opacity, words, marks


def field(shape, values):
    grid = Image.frombytes("L", (4, 3), bytes(values))
    return grid.resize(shape, Image.Resampling.BILINEAR).tobytes()


def scan(shape, opacity, source, condition):
    if condition in ("shaded", "combined"):
        paper = field(shape, [248, 220, 175, 209, 233, 187, 164, 195, 235, 206, 184, 225])
        contrast = field(shape, [115, 84, 56, 63, 96, 60, 70, 91, 105, 94, 86, 117])
        # Round darkening up so even the faintest edge still differs from paper.
        pixels = bytearray(p - (a * c + 254) // 255 for p, c, a in zip(paper, contrast, opacity, strict=True))
    else:
        pixels = bytearray(255 - a for a in opacity)
    if condition in ("speckled", "combined"):
        rng = Random(source)
        for i in rng.sample(range(len(pixels)), len(pixels) // 720):
            if not opacity[i]:
                pixels[i] = rng.randrange(5, 110)
    return bytes(pixels)


def build():
    if not features.check("raqm"):
        raise RuntimeError("RAQM is required to shape Bangla")
    for group, layouts in (*TEXTS.items(), ("blank", ((),))):
        for i, rows in enumerate(layouts):
            source = f"{group}-{i+1:02d}"
            clean = original(rows, STYLES[i])
            tilt = STYLES[i][-1]
            shape = clean[0].size
            conditions = (("clean", 0.0), ("shaded", 0.0), ("speckled", 0.0),
                          ("left", tilt), ("right", -tilt), ("combined", tilt if i % 2 else -tilt))
            for condition, angle in conditions:
                opacity, words, marks = rotate(clean, angle)
                yield dict(name=f"{source}-{condition}", group=group, source=source,
                           condition=condition, width=shape[0], height=shape[1],
                           pixels=scan(shape, opacity, source, condition),
                           words=words, lines=clean[2].copy(), marks=marks, angle=angle)


def fingerprint(page):
    identity = [page[key] for key in ("name", "group", "source", "condition")]
    digest = sha256(json.dumps(identity, separators=(",", ":")).encode("ascii"))
    digest.update(pack(">IId", page["width"], page["height"], page["angle"]))
    digest.update(page["pixels"])
    for pairs in (list(zip(page["lines"], page["words"], strict=True)), page["marks"]):
        digest.update(pack(">I", len(pairs)))
        for owner, points in pairs:
            digest.update(pack(">II", owner, len(points)))
            digest.update(b"".join(pack(">HH", x, y) for x, y in sorted(points)))
    return digest.hexdigest()


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("Duplicate page")
    return d


def pages():
    """Check every page before yielding. Exhaust the iterator to check the count."""
    expected = json.loads(MANIFEST.read_bytes(), object_pairs_hook=unique)
    for (name, checksum), page in zip(expected.items(), build(), strict=True):
        if name != page["name"] or checksum != fingerprint(page):
            raise ValueError(f"Unexpected, reordered or changed page {page['name']}")
        yield page


if __name__ == "__main__":
    manifest = unique([(p["name"], fingerprint(p)) for p in build()])
    with MANIFEST.open("x", encoding="utf-8") as output:
        output.write(json.dumps(manifest, indent=2) + "\n")
