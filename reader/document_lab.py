"""Wire boundaries for a single selected page in the synthetic document lab."""
import base64
import binascii
import re

from . import documents, layout

VERSION = "lab-5"
PATH = "/v1/read-document"
MAX_METADATA = 4096
MAX_BASE64 = 4 * ((documents.MAX_BYTES + 2) // 3)
MAX_BODY = MAX_BASE64 + MAX_METADATA
_IMAGE = re.compile(rb'"image_base64"[ \t\n\r]*:[ \t\n\r]*"')


def split(raw):
    """Keep the large, literal base64 string out of the JSON object decoder.

    Replacing the contents with an empty string leaves the original key and
    syntax in place for normal duplicate-field, caller and schema checks.
    """
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BODY:
        raise ValueError
    match = _IMAGE.search(raw, 0, MAX_METADATA)
    if not match:
        raise ValueError
    start = match.end()
    end = raw.find(b'"', start)
    if end < 0 or end - start > MAX_BASE64 or start + len(raw) - end > MAX_METADATA:
        raise ValueError
    return raw[:start] + raw[end:], memoryview(raw)[start:end]


def render(req, encoded, deadline, disconnected):
    data = binascii.a2b_base64(encoded, strict_mode=True)
    if len(data) > documents.MAX_BYTES or base64.b64encode(data) != encoded:
        raise documents.DocumentError()
    scan_turn = req.get("clockwise", 0) if req["operation"] == "scan-lines" else None
    return documents.render_page(data, req["media_type"], page=req["page"], scan_clockwise=scan_turn,
                                 max_pages=req["max_pages"], deadline=deadline,
                                 cancelled=disconnected)


def bind(output, page, document_version, raster_version, prepared, check):
    """Bind validated one-image evidence to the selected source page."""
    pdf = page.media_type == "application/pdf"
    # Reserving space for a later scan can change the PDF coordinate grid.
    source_version = (f"pdf-display-v1-{page.dpi}dpi-{page.width}x{page.height}"
                      if pdf else "stored-v1")
    common = dict(page=page.page, coordinates="pixels-top-left")
    source = dict(common, width=page.source_width, height=page.source_height,
                  copy_version=source_version)
    if pdf:
        source.update(dpi=page.dpi, rotation=page.rotation, crop_box=list(page.crop_box))
    else:
        source.update(orientation=page.orientation)
    raster = dict(common, width=page.width, height=page.height, conversion=page.conversion,
                  copy_version=raster_version, image_base64=page.image_base64)
    output.update(page=page.page, page_count=page.page_count, document_version=document_version,
                  media_type=page.media_type, source=source, raster=raster)
    if prepared is not None:
        prepared["page"] = page.page
    for line in output["lines"]:
        check()
        for item in [line, *line["words"]]:
            box = item["box"]
            box["page"] = page.page
            if "original_box" in item:  # The line path already undid crop, padding and turn.
                bounds = item["original_box"]["bounds"]
            elif prepared is not None:
                bounds = layout.original_bounds(box["bounds"], prepared["width"], prepared["height"],
                                                prepared["clockwise"])
            else:
                bounds = box["bounds"]
            item["original_box"] = dict(common, bounds=bounds, copy_version=raster_version)
            item["source_box"] = dict(common, bounds=page.source_bounds(bounds),
                                      copy_version=source_version, document_version=document_version)
