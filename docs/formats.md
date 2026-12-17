# Read a PDF, JPEG or multi-page TIFF

The offline lab can render a page without an OCR service. It can also
send a selected page or its crops to a scripted loopback gateway and
map word boxes back to the source. Use invented documents only. The
caller holds the original and owns any batch, retry and storage decisions.

## See the five sample pages

Run from the repository root. The preview command creates a new file and
refuses to overwrite an existing one.

```sh
mkdir -p preview
python3 -B -m trials.formats --preview preview/formats.html
```

Open `preview/formats.html` directly. The preview displays PNG images.
In the source **PDF**, the English programme has selectable text and the
Bangla notice is a scan. The **JPEG** shows
the stored photo and the upright result. The **TIFF** has two fax
pages with different group numbers. Toggle **Show reference boxes**
to inspect the ink. The rectangles come from the invented layouts.
The HTML is self-contained and has no upload control.

Omit `--preview` to render in memory only. The examples use Pillow with
RAQM and libtiff, Noto Sans and Noto Sans Bengali in regular and bold,
and the PDF tools below. The Reader itself needs no font-shaping
library for image input.

## Render a page or an inclusive range

```python
from time import monotonic
from reader.documents import render_page, render_pages
from trials.formats.samples import sources

media, data, labels = sources()[2]  # two-page TIFF, generated in memory
pages = render_pages(data, media, first_page=1, last_page=2,
                     max_pages=2, deadline=monotonic() + 3)
page = render_page(data, media, page=2, max_pages=2, deadline=monotonic() + 3)
assert pages[1] == page
print(page.page, page.page_count, page.width, page.height, page.conversion)
print(page.source_bounds(labels[1][1]))  # area containing ০০৮
```

Pass immutable `bytes` and an exact media type. Page numbers start at 1.
Omitting `last_page` selects through the end. A range returns an ordered
tuple or raises without returning any pages. `max_pages` limits the total
pages in the input, even if the selection contains only one. A valid
selection checks the container and decodes only its selected pages.
It cannot certify every unselected image or PDF content stream.

Each page includes its base64-encoded greyscale PNG in `image_base64`.
Use `source_bounds([left, top, right, bottom])` on a rectangle in this
image. Set `scan_clockwise` to the planned quarter turn when reserving
room for later scan straightening. This option changes the size limit.
The caller turn still occurs during preparation.

Supply a finite absolute `time.monotonic()` deadline. An optional
`cancelled` callback such as `event.is_set` can stop work. Cancellation
and time limits raise `TimeoutError`. Other supported failures raise
`reader.documents.DocumentError` with a fixed `code`.

## Read one page over loopback

The opt-in lab-5 endpoint is `POST /v1/read-document`. Use the existing
[request fields](../tests/fixtures/request.json), one JSON content type,
a single decimal content length and one `X-Test-Caller` header. Omit
transfer and content encodings. Keep `model_policy` at `offline` and
`sensitivity` at `synthetic`. The public test selectors `lab-a` and
`lab-b` simulate digidoc and DataMesh. They provide no authentication.

Set `media_type` to `application/pdf`, `image/jpeg` or `image/tiff`.
Use canonical base64 for the whole file in a literal, unescaped
`"image_base64"` string. Select `page`, set `max_pages` and send the
accepted `document_version`. Use separate call IDs on separate reads.
Only the selected greyscale PNG or its crops and the lab gateway metadata
leave the Reader. The scripted gateway sees a single image with
`page=1` and a fresh copy version. The Reader verifies both before
attaching the actual source page to the evidence.

This example sends an invented label for group 008 through the test
gateway. It exercises the exchange without recognising text.

```sh
PYTHONPATH=tests python3 -B - <<'PY'
from base64 import b64encode
from http.client import HTTPConnection
import json

from lab import fixture, gateway, running
from reader.server import make_server
from trials.formats.samples import sources

media, data, labels = sources()[2]
req = dict(fixture("request"), page=2, max_pages=2, media_type=media,
           document_version="sky-club-v1", image_base64=b64encode(data).decode())
word = dict(text="০০৮", script="Bengali", bounds=labels[1][1], confidence=0.9)

def scripted(request):
    version = request["metadata"]["copy_version"]
    return dict(page=1, copy_version=version, lines=[dict(word, words=[word])])

with running(gateway()) as fake, running(make_server(fake.server_port)) as reader:
    fake.page = scripted
    client = HTTPConnection(*reader.server_address, timeout=4)
    try:
        client.request("POST", "/v1/read-document", json.dumps(req),
                       {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})
        response = client.getresponse()
        page = json.load(response)
        assert response.status == 200 and page["page"] == 2
        print(page["lines"][0]["words"][0]["source_box"])
    finally:
        client.close()
PY
```

Choose `printed` for a whole page. Set `prepare` to true to adjust contrast
and optionally turn `clockwise` by 0, 90, 180 or 270 degrees. The operations
`printed-lines` and `scan-lines` require preparation. The latter also
straightens mildly tilted lines and reserves space for the correction
when sizing the raster. The original PNG endpoint `POST /v1/read`
keeps its [existing lab versions and limits](../README.md#reader-contract-in-the-lab).

## Which box to draw

Keep the document version, page number and copy version with every box.
All coordinates are integer pixels from the top left. Left and top are
included. Right and bottom are excluded.

| Evidence on each line and word | Draw it on |
| --- | --- |
| `box` | The optional `reading_copy`, otherwise `raster` |
| `original_box` | The unprepared greyscale `raster`, after format conversion |
| `source_box` | Stored photo or TIFF pixels before orientation, or the displayed PDF raster |

`source` gives the original grid. `raster` and the optional `reading_copy`
include the corresponding PNGs and dimensions. Crop placement, column
shifts and caller rotation are undone first. Inverse scaling rounds
edges outward, then the EXIF or TIFF orientation is undone. The result
can include extra background. A viewer that already applies EXIF
orientation should use the upright raster or apply its own display
transform to stored coordinates.

For a PDF, display the supplied raster at its reported dimensions.
The source version includes the actual resolution and pixel size.
`rotation` and `crop_box` describe the PDF page before caller preparation.
Poppler reports the crop edges to hundredths of a nominal point.
The returned boxes are in displayed pixels. Do not interpret them as
native PDF text positions, exact physical measurements or proof of OCR.

## Supported inputs and limits

| Input | Offline profile |
| --- | --- |
| PDF | Static text, images or both. Render the visible rotated crop at up to 144 nominal dpi. Bound reported MediaBox and CropBox dimensions to 4,096 points per side. Reject encryption, forms, reported JavaScript, ambiguous metadata and tool diagnostics. |
| JPEG | One 8-bit baseline, extended sequential or progressive photo. Support grey, RGB and CMYK conversion and all eight EXIF orientations. Reject concatenation, multi-picture files and trailing bytes. |
| TIFF | Classic little- or big-endian main directories in file order, with strips or tiles and a single interleaved plane. Includes raw, PackBits, LZW, Deflate and Group 3/4 fax examples. Support bilevel, palette, 8-bit colour, labelled alpha and unsigned 16-bit grey. Reject BigTIFF, subdirectories, overlapping storage and ambiguous extra channels. |

- Input is at most 16 MiB and 32 addressable pages. Select up to eight
  in Python or one per HTTP request. HTTP permits 4,096 extra bytes for
  the JSON envelope, up to 22,373,720 bytes in total. Two uploads and two
  render operations can be active per process.
- JPEG and TIFF frames are at most 8,192 pixels per side and 24 million
  pixels each. The lab image fits 4,096 per side, two million pixels and
  1 MiB of PNG bytes. If compression exceeds the limit, one smaller
  rendering targets at most 1,040,000 pixels. The prepared PNG has its
  separate 2,008,192-byte cap. Reduction can lose small marks.
- Rendering has a ten-second Python ceiling. Each worker gets up to
  512 MiB of address space and a three-second CPU budget. Large TIFF
  ranges share a worker. Select smaller ranges if the worker times out.
  HTTP has a shorter two-second total deadline including the upload,
  rendering, up to 32 crop calls and a shared 256 KiB gateway reply budget.
- Malformed requests return 400, identity conflicts 403. Invalid or
  unsupported inputs, page-count excess and absent pages return 422 with
  `invalid_document`, `page_limit` or `page_out_of_range`. Other scan and
  gateway errors follow the existing lab rules. HTTP 503 includes
  `reader_busy`, `decoder_unavailable` and `decoder_failure`. Expiry or
  cancellation returns 504 when the caller is still connected. A failed
  read can include receipts but omits partial text, images and geometry.

## Runtime and limitations

The optional workers run on Linux. The checked host already had
Python 3.12, [Pillow](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html)
10.2 and 13, and Poppler 24.02 with
[`pdfinfo`](https://manpages.debian.org/bookworm/poppler-utils/pdfinfo.1.en.html)
and [`pdftoppm`](https://manpages.debian.org/bookworm/poppler-utils/pdftoppm.1.en.html)
under `/usr/bin`. The launcher requires
[Landlock](https://docs.kernel.org/userspace-api/landlock.html) ABI 3 or
later and [libseccomp](https://man7.org/linux/man-pages/man3/seccomp_rule_add.3.html)
with `libseccomp.so.2`. It restricts readable files and system calls
before reading the document. There is no less restricted fallback.
The existing PNG lab still runs without these tools.

The checks reject detectable damage. Poppler can silently repair some
PDFs or ignore unusual unit scales. Pillow can fill missing JPEG data
with grey when the end marker and enough scan bytes survive. Colour
conversion assumes white paper and does not reproduce colour-managed
display. The lab neither authenticates arbitrary uploads nor certifies
file integrity. Production use needs separate licence, isolation,
caller, model and accuracy reviews.

See the [plan and independent results](plan-7.md) and the [remaining
printed-reading criteria](roadmap.md#1-read-printed-pages).
