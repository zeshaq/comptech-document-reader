"""Deterministic large-grid stress case with one word per cell."""
from PIL import Image, ImageDraw, ImageFont
from .compare import GRID_CANDIDATE, load, coverage, cv2, np


def grid(border):
    page = Image.new("L", (1000, 900), 255)
    draw = ImageDraw.Draw(page)
    if border:
        draw.rectangle((0, 0, 999, 899), outline=0, width=28)
    font = ImageFont.truetype("NotoSansBengali-Regular.ttf", 35)
    words = []
    for i in range(8):
        for j, word in enumerate(("শিক্ষা", "বিদ্যালয়", "কাগজ", "১২৩৪")):
            x, y = 60 + 220*j, 70 + 95*i
            draw.rectangle((x, y, x+220, y+95), outline=0, width=2)
            pos = (x+28, y+26)
            draw.text(pos, word, font=font, fill=0)
            words.append([word, *draw.textbbox(pos, word, font=font)])
    return cv2.cvtColor(np.asarray(page), cv2.COLOR_GRAY2BGR), words


def main():
    for border in (False, True):
        page, words = grid(border)
        for name, fn in (("v3",load("segment").segment_lines),
                         ("v5",load("segment_v5").segment_lines_v5),
                         ("v5-fixed", load("segment_v5", GRID_CANDIDATE).segment_lines_v5)):
            lines = fn(page.copy())["lines"]
            polygons = [line["poly"] for line in lines]
            repeated = sum(sum(coverage([p], [word]) for p in polygons) > 1 for word in words)
            print("border", border, name, "lines", len(lines), "hits", coverage(polygons, words),
                  "single-word crops", sum(coverage([p], words)==1 for p in polygons),
                  "repeated centres", repeated, "cell tags", sum("cell" in line for line in lines))


if __name__ == "__main__":
    main()
