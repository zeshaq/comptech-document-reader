"""Paired training-free experiments on previously published development phrases."""
from functools import lru_cache
from math import cos, sin
from random import Random

from PIL import Image

from bench.word_spacing.development import TEXT, render

CONDITIONS = {"clean": 0, "shaded": 0, "speckled": 0, "left": 1.6,
              "right": -2.7, "combined": 3.2}


def components(points):
    pending = set(points)
    while pending:
        todo = [pending.pop()]
        component = set()
        while todo:
            x, y = todo.pop()
            component.add((x, y))
            for a in (x-1, x, x+1):
                for b in (y-1, y, y+1):
                    if (a, b) in pending:
                        todo.append((a, b))
                        pending.remove((a, b))
        yield component


def source(group, size, family, weight, spacing):
    cache = [render(text, size, family, weight, spacing) for text in TEXT.get(group, ())]
    width = max((row[0] for row in cache), default=360) + 2*size
    gap = round(size*1.65)
    height = 4*size + gap*max(len(cache)-1, 2)
    image = Image.new("L", (width, height), 255)
    labels = Image.new("I", image.size)
    lines, parents = [], []
    for i, (w, h, raster, words) in enumerate(cache):
        x, y = size + (i*11)%size, size//2+i*gap
        row = Image.frombytes("L", (w, h), raster)
        image.paste(row, (x, y), row.point(lambda v: 255 if v < 255 else 0))
        for word in words:
            index = len(lines)
            lines.append(i)
            pieces = sorted(components(word), key=len, reverse=True)
            for j, piece in enumerate(pieces):
                label = index+1
                if j and len(piece) <= size*size*0.08:
                    parents.append(index)
                    label = -len(parents)
                for a, b in piece:
                    if labels.getpixel((x+a, y+b)):
                        raise ValueError("Development lines overlap")
                    labels.putpixel((x+a, y+b), label)
    return image, labels, lines, parents


@lru_cache(maxsize=4)
def shade(w, h):
    pattern = Image.new("L", (w, h))
    row = [round(32*cos(x/85)+15*x/w) for x in range(w)]
    column = [round(14*sin(y/76)) for y in range(h)]
    pattern.putdata([min(255, 194+a+b) for b in column for a in row])
    return pattern.tobytes()


def variants(key, group, image, labels, lines, parents):
    w, h = image.size
    for condition, angle in CONDITIONS.items():
        raw = image.rotate(angle, fillcolor=255)
        shifted = labels.rotate(angle, fillcolor=0)
        words = [set() for _ in lines]
        marks = [set() for _ in parents]
        marked = bytearray(w*h)
        for n, label in enumerate(shifted.getdata()):
            if not label:
                continue
            pos = (n%w, n//w)
            if label < 0:
                marks[-label-1].add(pos)
                marked[n] = 1
            word = label-1 if label > 0 else parents[-label-1]
            words[word].add(pos)
        pixels = raw.tobytes()
        if condition in ("shaded", "combined"):
            # A dim strip, a soft horizontal shadow, and paler detached marks.
            paper = shade(w, h)
            levels = [round(62+43*x/w) for x in range(w)]
            faded = bytearray(paper)
            for n, v in enumerate(pixels):
                if v < 255:
                    delta = 32 if marked[n] else levels[n%w]
                    faded[n] -= max(1, (255-v)*delta//255)
            pixels = bytes(faded)
        if condition in ("speckled", "combined"):
            gen = Random(key+condition)
            noisy = bytearray(pixels)
            for _ in range(w*h//320):
                n = gen.randrange(w*h-1)
                noisy[n] = gen.randrange(5, 101)
                if gen.random() < 0.12 and n%w != w-1:
                    noisy[n+1] = noisy[n]
            pixels = bytes(noisy)
        if not all(words) or not all(marks):
            raise ValueError("A development label vanished during rotation")
        yield dict(name=key+"-"+condition, source=key, group=group, condition=condition,
                   angle=angle, width=w, height=h, pixels=pixels, words=words, lines=lines,
                   marks=[(parent, mark) for parent, mark in zip(parents, marks, strict=True)])


def pages():
    for group in ("bn", "en", "mixed"):
        for size, family, weight, spacing in [(19, "Sans", "Regular", 0.9),
                                              (32, "Serif", "Bold", 1.1),
                                              (42, "Sans", "Regular", 1.0)]:
            key = f"dev-{group}-{size}"
            yield from variants(key, group, *source(group, size, family, weight, spacing))
    yield from variants("dev-blank", "blank", *source("blank", 22, "Sans", "Regular", 1))
