"""Render five made-up pages. Optionally save their self-contained visual comparison."""
import argparse
from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path
from string import Template
import time

from reader import documents, png
from .samples import save, sources

CAPTIONS = {
    "pdf": [("Text page", "Evening programme for groups 007 and 008"),
            ("Scanned page", "Moon watch, সন্ধ্যা ৭টা, দল ০০৭")],
    "jpeg": [("Stored pixels", "Sideways colour photo of the Moon watch notice"),
             ("Upright page", "Moon watch, সন্ধ্যা ৭টা, দল ০০৭")],
    "tiff": [("First scan", "Moon watch, সন্ধ্যা ৭টা, দল ০০৭"),
             ("Second scan", "Star count, রাত ৮টা, দল ০০৮")],
}


def frame(encoded, size, boxes, caption, detail):
    title, alt = caption
    width, height = size
    marks = []
    for left, top, right, bottom in boxes:
        marks.append(f'<i aria-hidden="true" style="left:{100*left/width:.3f}%;top:{100*top/height:.3f}%;'
                     f'width:{100*(right-left)/width:.3f}%;height:{100*(bottom-top)/height:.3f}%"></i>')
    return f"""
    <figure>
      <figcaption><strong>{escape(title)}</strong><span>{escape(detail)}</span></figcaption>
      <div class="mat"><div class="sheet {'side' if width < height else ''}">
        <img src="data:image/png;base64,{encoded}" width="{width}" height="{height}" alt="{escape(alt)}">
        {''.join(marks)}
      </div></div>
      <footer>{width} × {height} px</footer>
    </figure>"""


def render_samples():
    """No OCR evidence. The reference areas are known from the fixture generator."""
    from PIL import Image

    figures = {}
    for media, source, labels in sources():
        name = media.split("/")[1]
        pages = documents.render_pages(source, media, max_pages=2, deadline=time.monotonic() + 5)
        cards = []
        for number, (page, boxes) in enumerate(zip(pages, labels, strict=True), 1):
            width, height, pixels = png.decode(page.image_base64)
            if (page.page, page.page_count, width, height) != (number, len(labels), 840, 480):
                raise ValueError("Wrong sample page or dimensions")
            if name == "jpeg":
                with Image.open(BytesIO(source)) as original:
                    # Strip EXIF from the comparison PNG so the browser cannot turn it again.
                    stored = Image.frombytes("RGB", original.size, original.convert("RGB").tobytes())
                mapped = [page.source_bounds(box) for box in boxes]
                expected = [[t, width-r, b, width-l] for l, t, r, b in boxes]
                if mapped != expected:
                    raise ValueError("Photo references missed the original")
                cards.append(frame(b64encode(save(stored, "PNG")).decode(), stored.size, mapped,
                                   CAPTIONS[name][0], "Before rotation"))
            detail = f"Page {number} of {page.page_count}" if name != "jpeg" else "90° clockwise"
            if name == "pdf" and number == 1:
                # Hand-marked references for the vector title and first group number.
                boxes = ((50, 122, 690, 196), (708, 261, 764, 291))
            for l, t, r, b in boxes:
                if not any(min(pixels[y * width + l:y * width + r]) < 128 for y in range(t, b)):
                    raise ValueError("Missing reference ink")
            cards.append(frame(page.image_base64, (width, height), boxes, CAPTIONS[name][len(cards)], detail))
            print(f"{name.upper():4}  {number}/{page.page_count}  {width} × {height}  {page.conversion}")
        figures[name] = "".join(cards)
    return figures


def main():
    cli = argparse.ArgumentParser(prog="python3 -m trials.formats", description=__doc__)
    cli.add_argument("--preview", type=Path, help="new .html file for the five synthetic pages")
    args = cli.parse_args()
    if args.preview is not None:
        if args.preview.suffix.lower() != ".html":
            cli.error("Choose an .html file.")
        try:
            if args.preview.exists():
                cli.error("The preview already exists. Choose a new file.")
            if not args.preview.parent.is_dir():
                cli.error("Create the preview directory first.")
        except OSError:
            cli.error("Cannot access the preview path. Choose a different file.")
    try:
        figures = render_samples()
    except (ImportError, OSError, RuntimeError, documents.DocumentError):
        cli.error("Cannot render the sample pages. Check the Linux tools and fonts in docs/formats.md.")
    if args.preview is not None:
        template = Template(Path(__file__).with_name("preview.html").read_text(encoding="utf-8"))
        html = template.substitute(figures)
        try:
            with args.preview.open("x", encoding="utf-8") as target:
                target.write(html)
        except OSError:
            cli.error("Cannot write the preview. Choose a new file in a writable directory.")
    print("Five synthetic pages rendered. No OCR or model calls.")


if __name__ == "__main__":
    main()
