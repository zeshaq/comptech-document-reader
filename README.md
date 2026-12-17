# Comptech Document Reader

A shared Bangla and English reading engine for digidoc and DataMesh.
The offline HTTP prototype validates a synthetic page, sends either a
whole page or individual line crops to a simulated gateway and checks the
returned word evidence. Live OCR remains separate from the reader.

## Explore the offline viewer

Open the [Reader interface](docs/ui.md) on a phone or desktop. Choose from
eight synthetic samples, select a word on either side and compare its
reported position with the reference. Try **Faded receipt → Run details**
to see a high-confidence error. **Rotated receipt → Original** maps the
selection back to the sideways scan. All interaction stays in the browser.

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

## Try the engine locally

From the repository root with Python 3.11 or later, run the following commands.

```sh
python3 -m unittest discover -s tests -v
python3 trials/printed/score.py
python3 -m trials.printed.replay
```

The engine and printed scorer use the standard library. Viewer tests run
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

The lab accepts a metadata-free 8-bit greyscale PNG with one unfiltered image
data chunk, up to 1 MiB and two million pixels. The deadline is at most two
seconds. The simulated response supplies word text, position and confidence.
The lab-2 reader preserves raw scores. Confidence values must be in [0, 1]
and survive conversion to a Python float and back to JSON without changing
their decimal value. The reader rejects a reply that would lose precision. Remove the lab-1 `threshold` field
before calling it. That field now triggers HTTP 400 before any gateway
call. digidoc owns thresholds, review flags and acceptance decisions.

## Next milestones

- [Printed line plan](docs/plan-2.md) and [results on six new pages](bench/line_pages/README.md)
- [Word positions on 12 unseen printed pages and sensitivity to uneven paper](docs/word-spacing.md)
- [Roadmap for all 71 reader and shared features](docs/roadmap.md)
- [Gateway gaps and development configuration](docs/gateway-development.md)
- [Caller responsibilities](docs/integration.md)
- [Design study](docs/design.md) and [first build plan](docs/plan-1.md)

The live gateway needs support for images, verified caller context and traceable
replies before the reader can use it. The OpenShift benchmark is pending.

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

## Lab limits and evaluation

The two-second service deadline includes headers, upload and the gateway
exchange. A shorter caller budget is checked from the start of the request
once the body is available. On caller disconnect, including a TCP half-close,
the reader closes its gateway connection. Only a real gateway and model
server can confirm whether work and charges stop. The 1 MiB upload limit
remains in force. A turned or contrast-adjusted PNG can compress less well,
so its separate output limit is 2,008,192 bytes before base64 encoding.

See the [offline evaluation guide](bench/evaluation.md) for separate
Bangla and English scoring and the [segmentation comparison](bench/README.md)
for the development grids.
