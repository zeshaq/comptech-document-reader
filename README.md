# Comptech Document Reader

A shared Bangla and English reading engine for digidoc and DataMesh.
The offline Reader can select a page from a text or scanned PDF, a JPEG
photo or a multi-page TIFF. It also accepts a single greyscale PNG. The
HTTP lab sends only a derived page or individual line crops to a simulated
gateway and checks the returned word evidence. Live OCR remains separate.

## Review a document

Open a bilingual [reviewer](docs/review-ui.md) with a sales invoice,
bank application, payment receipt and account statement. Select a field
or table cell to highlight the printed area. Follow a word back to the
original, including on a rotated scan. Try **Issues** on the second
statement page to see a possible swap and a reading across two fields.

On the Linux lab machine, use the installed Poppler, Pillow with JPEG
and RAQM, and Noto Sans and Noto Sans Bengali fonts. Use new paths.

```sh
mkdir -p preview
python3 -B -m trials.review --preview preview/review.html --export preview/review-data
python3 -B -m trials.review --clean --export preview/review-clean
python3 -B -S -m bench.pilot preview/review-data/roster.json preview/review-data/run.json
```

Open `preview/review.html` locally. The six pages and OCR responses
are scripted. Seven of eight deliberately wrong numeric fields received
a complete warning. The payment receipt shows the one that escaped.

Try the [optional printed amount check](docs/amounts.md) on the same
receipt. It flagged the missed payment, bringing combined coverage
to eight of eight numeric errors. It keeps the original **২৮০.০০**
beside the ink and the proposed **২৩০.০০**.
The [independent comparison](bench/amounts/results.md) also measures
how often a correct reading needs inspection.

```sh
python3 -B -m trials.review --check-amounts --preview preview/amounts.html
```

Open `preview/amounts.html` and select the small image of the number
to enlarge it. Press **I** or choose [**All issues**](docs/review-ui.md#find-an-issue-across-documents)
to jump to any of the nine warnings on four pages.

- [Read the results and find the JSON files](docs/review-trial.md)
- [Extract fixed and labelled fields and ruled tables](docs/extraction.md)
- [Measure complete readings and numeric errors](bench/pilot/)
- [Compare saved model output across four encodings](bench/pilot/formats.md)
- [Compare word and line warning areas](bench/pilot/contexts.md)

## Compare printed digits

Try the [offline digit check](docs/digits.md). Choose a code on the
invented book fair register to see its printed detail, scripted reading
and any separate suggestion in English or Bangla. The first code shows
why Bengali `৪` and English `8` can change an identifier's value.

```sh
mkdir -p preview
python3 -B -m trials.digits --preview preview/digits.html
```

Open `preview/digits.html` locally. Building it requires the lab's
Pillow, RAQM and Noto fonts. On either loopback route, the optional
boolean `check_digits` requests the same comparison on a completed page.
It leaves the OCR text, boxes and scores intact.

For a fixed-length code, [check the selected area](docs/digits.md#link-one-fixed-length-code)
against a completed reading. The local example keeps split words
separate and withholds the link when a box crosses the boundary.

See the [paired field experiment](bench/fields/) for the effect of
supplying a known single-value rectangle. It improved exact readings
of complete fields on invented forms but merged every two-code control.
The experiment is separate from the scripted lab.

## Try PDF, JPEG and TIFF

On the Linux lab machine, build the [five-page format comparison](docs/formats.md)
with the installed Pillow, fonts and Poppler tools.

```sh
mkdir -p preview
python3 -B -m trials.formats --preview preview/formats.html
```

Open `preview/formats.html` in a browser. Choose **JPEG** to compare the
stored and upright positions of `০০৭`. Choose **PDF** or **TIFF** to see
both pages in order. Use a new output path for each build. Omit the
preview option to run the example entirely in memory. All pages are
invented and the reference boxes come from the layouts.

## Explore the offline viewer

Open the [Reader interface](docs/ui.md) on a phone or desktop. Choose
**বাংলা** or **English** in the header. Try **বইমেলা** or **Bird count**
in either language. Switching languages leaves the document, readings,
references and selected word unchanged.

Choose from 16 synthetic samples, select a word on either side and compare its
reported position with the reference. Try **Faded receipt → Run details**
to see a high-confidence error. **Rotated receipt → Original** maps the
selection back to the sideways scan.

Try **Tilted book fair notice → Reading copy** to see uneven paper cleaned
and lines straightened. Under **Run details**, choose **Show local regions**.
The blue rectangles are independent image estimates. The script has 40
words and the image detector found 42 regions. Select a word and switch
images to see how its position changes. All interaction stays in the browser.

Search for **কাগজের নৌকা** and select **Paper boat workshop** or
**কাগজের নৌকার কর্মশালা**. Choose **Reading copy** or press **V** to
switch views. The word **নৌকা** stays highlighted. **Run details** explains
how the colour page becomes a greyscale input. A local script supplies
the five lines and 20 word positions.

To compare archived OCR runs, choose **Text only → Bird count**. Switch
between **Printed base** and **Handwriting v1** and look at the second
line. The recorded readings end in `২১` and `21`. Copy either the whole
page result or the line-by-line transcript. The shaded input band is the
exact image crop used by the model. These runs supplied no word locations
or confidence scores. See [how the inputs were checked](docs/ui.md#text-only-evaluation-plan).

Build the standalone file once with Python, Pillow with RAQM, and the
regular and bold Noto Sans and Noto Sans Bengali fonts under
`/usr/share/fonts/truetype/noto`.

```sh
mkdir -p preview
python3 -m ui.build preview/reader.html
```

Open `preview/reader.html` directly in a browser. Use a new output path
for each build. With Node, Playwright and Chromium already installed,
`node ui/check.cjs preview/reader.html` checks the viewer offline.
On a desktop with PyGObject, GTK 3 and WebKit2 4.1,
`GDK_BACKEND=x11 python3 -B -m ui.check_webkit preview/reader.html`
runs the language checks in a separate browser engine.

## Try the engine locally

From the repository root with Python 3.11 or later, run the following commands.

```sh
python3 -m unittest discover -s tests -v
python3 trials/printed/score.py
python3 -m trials.printed.replay
```

The PNG engine and printed scorer use the standard library. Viewer tests run
when the build dependencies above are present. Replay also needs Pillow.
It starts a local reader and a stand-in gateway, submits three synthetic
pages and closes both servers. It needs no API key. The numbers printed by
the scorer describe the saved [Anthropic trial](trials/printed/README.md).
The model returned two wrong Bangla words with high confidence and misplaced
all ten mixed-page boxes at the trial's overlap cutoff.

## Reader contract in the lab

See the [request](tests/fixtures/request.json), [success](tests/fixtures/response.json)
and [error](tests/fixtures/error.json) examples. The lab sends JSON to
`POST /v1/read` with a fixture selector in `X-Test-Caller`. The selector
is public test data and provides no authentication. Use loopback only.

The PNG route accepts a metadata-free 8-bit greyscale PNG with one unfiltered image
data chunk, up to 1 MiB and two million pixels. The deadline is at most two
seconds. The simulated response supplies word text, position and confidence.
The lab-2 reader preserves raw scores. Confidence values must be in [0, 1]
and survive conversion to a Python float and back to JSON without changing
their decimal value. The reader rejects a reply that would lose precision. Remove the lab-1 `threshold` field
before calling it. That field now triggers HTTP 400 before any gateway
call. digidoc owns thresholds, review flags and acceptance decisions.

The separate [document route](docs/formats.md#read-one-page-over-loopback)
uses `POST /v1/read-document` for PDF, JPEG and TIFF. It selects one page
and reports source boxes for each line and word. The Python interface also
renders inclusive page ranges without a gateway.

## Next milestones

- [Printed line plan](docs/plan-2.md) and [results on six new pages](bench/line_pages/README.md)
- [Word positions on 12 unseen printed pages and sensitivity to uneven paper](docs/word-spacing.md)
- [Roadmap for all 71 reader and shared features](docs/roadmap.md)
- [Colour PNG conversion and workshop checks](docs/plan-6.md)
- [Document rendering and source mapping checks](docs/plan-7.md)
- [Printed digit comparison and independent review](docs/plan-8.md)
- [Document review and extraction](docs/plan-13.md) and [independent cross-checks](docs/plan-14.md)
- [Gateway gaps and development configuration](docs/gateway-development.md)
- [Signed offline gateway trial, with isolated credentials and scripted results](docs/plan-5.md)
- [Caller responsibilities](docs/integration.md)
- [Displaying results in digidoc and DataMesh](docs/ui-handoff.md)
- [Design study](docs/design.md) and [first build plan](docs/plan-1.md)

The live gateway needs support for images, verified caller context and traceable
replies before the reader can use it. The OpenShift benchmark is pending.

## Offline colour conversion

The optional [PNG converter](reader/colour_png.py) takes invented static
PNG bytes in memory. It accepts the [documented subset](docs/plan-6.md#1-convert-one-page-in-memory)
including colour, indexed and transparent pages. It returns a greyscale
PNG suitable for the lab. Keep the colour file and conversion version
with the caller. The endpoint itself still rejects colour PNGs.

```sh
python3 -B -m unittest discover -s tests -p 'test_colour*.py' -v
```

The converter uses the standard library. The workshop tests and optional
reference decoder comparison use the viewer dependencies above. A darker
boat shadow produced an extra crop in a test. Inspect artwork separately
before assuming that every crop contains text.

## Optional reading copy

Add `"prepare": true` to the lab request to stretch greyscale contrast while
preserving page dimensions. This path limits each side to 4,096 pixels.
The gateway must echo `contrast-v1` and receives the exact PNG returned in
`reading_copy.image_base64`. The caller keeps the original. Omit the option
to keep the existing `original-v1` exchange.

`reading_copy.regions` lists candidate ink boxes in row order, in pixels from
the top left with right and bottom excluded. The detector ignores long grid
rules in its temporary mask only. The boxes have no text assignments and
never overwrite model evidence. An empty list means no regions detected,
including pages with less than 16 levels of contrast. More than 1,024 regions
returns `null` to avoid presenting a truncated list.

Run `python3 -m trials.printed.check_layout` with Pillow to compare against
the reference ink bounds. On the three clean development pages, 26 of 26
boxes reached 90% intersection over union. These pages have wide gaps and
upright text. Tight spacing, skew and noise can merge or split words. This
check measures geometry only. It provides no evidence of recognition accuracy.

### Rotation and box agreement

With `prepare` enabled, an optional integer `clockwise` of 0, 90, 180 or 270
turns the page before contrast adjustment. Supply the correction explicitly.
A 90 degree turn maps a source box [l,t,r,b] to [H-b,l,H-t,r] where H is
the source height. Repeat the transform with updated dimensions for further
turns. All returned positions refer to the rotated copy. The gateway must
echo the corresponding version, for example `contrast-v1-cw90`.

In lab-2, replace lab-1 matches and warnings with `alignment.words`. Each
entry refers to a word in zero-based reading order and gives the highest
intersection over union (`overlap`) and second highest (`runner_up`) with
local regions. The `region` index identifies a unique positive maximum in
`reading_copy.regions`. A tie or zero overlap returns `null` for the index.
Two words may share a candidate. Geometry alone cannot confirm the text.

For example, a weak overlap remains available to the caller.

```json
{"status":"compared","words":[{"word":0,"region":2,"overlap":0.25,"runner_up":0.0}]}
```

If regions overflow or the comparison would exceed 250,000 pairs,
`alignment.status` is `unavailable`. See the [four-page trial](trials/scans/README.md).

## Reading one line at a time

For the `lab-3` experiment, change these fields in the
[lab request](tests/fixtures/request.json) and keep the other fields.
The usual `printed` operation remains a single `lab-2` call.

```json
{"operation":"printed-lines","prepare":true,"clockwise":0}
```

Use upright, single-column print on light paper. Supply the quarter turn
needed to make it upright. After contrast adjustment the reader marks rows
with any pixel below 128, bridges up to four empty rows and pads each band
by up to ten rows. Padding stops at the page edge or the midpoint of a
gap. Full-width crops never overlap. Skew, borders, columns, noise and
tightly spaced lines can give extra or merged crops. A crop is a candidate
region. It says nothing about the correctness of the text.

- No bands, including a contrast range below 16, returns `no_lines`.
  More than 32 returns `too_many_lines`. Both are HTTP 422 before any
  gateway call. Omitting `prepare: true` returns HTTP 400.
- The lab sends crops in order. Each request carries the same reader call
  and correlation IDs, a zero-based `line_index` and a unique crop version.
  The version includes a random value to reject replies from another page.
  Each reply must echo that version and contain just one line with
  crop-relative boxes, positioned words and unrounded confidences.
  Line and word text must contain no line breaks, even at the end.
  The reader preserves other spacing.
- On success, index `i` identifies the same line in `lines`,
  `reading_copy.line_crops` and `gateway_calls`. Each crop includes its
  `crop_version` and padded `bounds` on the reading copy. Line and word
  `box` values refer to that full copy. Their `original_box` values refer to
  the uploaded PNG before rotation. Alignment uses the copy.
- `gateway_calls` replaces the single `gateway_call_id`. It lists each
  `line_index`, distinct `gateway_call_id` and accepted `usage`. The top-level
  `usage` is the sum. A malformed response, refusal, duplicate ID, timeout
  or disconnect stops further calls. Failure replies retain available IDs
  and usage from accepted crops. They omit partial text, geometry and images.
- All exchanges share the request deadline and a 256 KiB total gateway reply
  body limit. Each token count per crop is an integer from 0 to 2,147,483,647.
  The page total may be higher.
  No retries or whole-page fallback occur.

Run `python3 -B -m unittest discover -s tests -p test_line_read.py -v` to
exercise the wire contract. Run `python3 -B -m bench.line_pages.check`
to verify real crop pixels on the six new synthetic pages, without a model.
The separate [model comparison](bench/line_pages/README.md#results--17-december-2026)
measures transcription only. A text-only result cannot pass as positioned
word evidence.

A separate [word spacing experiment](docs/word-spacing.md#results-on-unseen-layouts)
increased one-to-one word and region pairs from 167 to 264 out of 272
on twelve clean synthetic pages. Faint background marks inflated its
boxes during a separate development test. Both lab versions still use
the original local region detector.

## Reading a tilted scan

Use `"operation": "scan-lines"` with `"prepare": true` for the opt-in lab-4
operation. It accepts the same bounded greyscale PNG, caller-supplied
quarter turn and scripted single-line replies as lab-3. It estimates
local paper brightness and straightens mildly skewed lines by shifting
columns without clipping source pixels. Try it only on synthetic,
single-column print. The [blind geometry comparison](bench/scans/README.md)
found all 432 lines. Word pairing still regressed on some clean pages.
These results do not measure OCR accuracy.

The copy includes a `transform` with `kind` set to `column-shift-v1`,
`upright_width`, `upright_height` and signed `rise`. Its height grows by
the absolute rise. [Mapping rules](docs/plan-3.md#measurement-rules-after-review)
describe how to reproduce the shift. Each `original_box` encloses the
source pixels in the copy box. It may also cover extra paper. Pure padding
is invalid evidence. Use the copy for the returned alignment scores.

An empty plan, too many lines, more than 1,024 regions, unsupported
foreground or oversized padded image returns HTTP 422 before the first
gateway call. No version fallback occurs. See the [lab-4 plan](docs/plan-4.md)
and run `python3 -B -m unittest discover -s tests -p test_scan_read.py -v`
to check the exchange over loopback.

## Lab limits and evaluation

The two-second service deadline includes headers, upload and the gateway
exchange. A shorter caller budget is checked from the start of the request
once the body is available. On caller disconnect, including a TCP half-close,
the reader closes its gateway connection. Only a real gateway and model
server can confirm whether work and charges stop. The 1 MiB limit applies to
the PNG upload and to each rendered document page. A turned or
contrast-adjusted PNG can compress less well,
so its separate output limit is 2,008,192 bytes before base64 encoding.

See the [offline evaluation guide](bench/evaluation.md) for separate
Bangla and English scoring and the [segmentation comparison](bench/README.md)
for the development grids.
