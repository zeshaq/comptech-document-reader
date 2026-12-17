# PDF, JPEG and multi-page TIFF in the offline Reader

Start from `57bad02`. A digidoc or DataMesh caller needs to read a chosen
page and find the same words on the source. Exercise the [printed reading
milestone](roadmap.md#1-read-printed-pages) on invented data only. Keep
the existing PNG endpoint, signed trial, viewer and frozen evaluation
inputs unchanged. No model downloads, live calls, storage or caller changes.

## 1. Render selected pages from bytes

Add a Python interface for immutable bytes, an exact media type, a
one-based page or inclusive range, a document page ceiling, a monotonic
deadline and cancellation. Return pages in order or fail the selection
as a whole. Never take a filename or URL. Check these limits before
decoding the requested raster.

- At most 16 MiB of input and 32 document pages. Enforce the caller's
  lower ceiling against the entire document. Bound selected output to
  eight pages per invocation. A caller can select another range.
- For JPEG and classic TIFF, check dimensions up to 8,192 per side and
  24 million pixels per page. Bound the TIFF directory walk, check strip
  or tile storage and reject cycles. Decode only selected frames. Support
  ordinary phone photos, bilevel scans and colour pages. Composite alpha
  on white, apply all eight orientation values once and reduce large pages
  to fit. Map pixel edges back through the reduction and orientation,
  rounding outwards. Source coordinates refer to the stored pixels.
- Render both scanned and text PDFs from their visible page. Use the
  displayed crop box with the PDF rotation applied, up to 144 dpi. Bound
  Poppler's reported page dimensions and the output pixel count before
  rendering. Report the exact raster size and resolution. The display defines PDF
  source pixels. Do not extract hidden text or infer word evidence from it.
  Reject protected documents, invalid envelopes and decoder diagnostics.
- Use the existing greyscale PNG limits of 4,096 per side, two million
  pixels and 1 MiB per result. Return the source page number, page count,
  source and derived dimensions, transform and conversion version with
  each image. Leave the caller's bytes untouched.
- Use existing local Pillow and Poppler tools only in short-lived Linux
  processes with fixed arguments, no shell, private pipes, a minimal
  environment, restricted file and network access, resource limits,
  bounded output and checked exit status. Bound concurrency. Stop and
  reap workers on expiry or cancellation. Return fixed failures without
  content, tool messages, paths or partial images. Keep the base lab
  usable without these tools. Review licence and isolation separately
  before deployment.

## 2. Read one selected page through the loopback lab

Provide an explicit `POST /v1/read-document` route for the existing
synthetic caller identities and the three new media types. Preserve
`POST /v1/read`, its size ceiling and lab-2 to lab-4 responses. Keep
the document request bounded even before parsing. Validate identity,
policy, byte and page limits before any gateway dispatch. Reuse the
two-second budget across upload, rendering, preparation, gateway calls
and evidence checking. Reject disagreement about the page or version.

Support whole pages, printed lines and scan lines. Send only the
selected derived PNG or its crops to the scripted gateway. Preserve
usage and receipts on the existing terms. Report the source page and
document version, the rendering and any preparation, and the bounds
of every line and word on the reading copy and source. Use top-left
integer pixels with right and bottom excluded. Fail a page without
partial text. The caller owns multi-page jobs, ordering and retries.

## 3. Prove the handoff and publish usage

Test independently generated text and scanned PDFs, JPEG photos and
multi-page TIFFs with varied sizes, orientations, compression and page
orders. Check exact reference pixels where lossless, known marks and
positions where lossy, and inspect displayed Bangla and English pages.
Test malformed and oversized files, wrong types, encryption, page and
time limits, cancellation, missing tools, isolation and fixed failures.
Check that both callers see the right page, only selected pixels leave
the renderer, and rejected documents cause no gateway calls.

Document a runnable offline example, compatibility limits and observed
resource costs. Run the existing tests again. Record independent Codex
review of this plan and each finished step with revisions, findings and
test results. Scripted responses demonstrate transport and geometry.
Real OCR accuracy, general upload safety, product integration and the
remaining milestone criteria need separate evidence.

## Independent plan reviews

Two Codex reviewers checked `79ae03c`. Ten isolated geometry and layout
tests passed. Both installed Pillow versions passed 152 orientation and
44 frame checks each. They disagree on TIFF size before loading. Read
the stored dimensions and tag from the directory and control when the
transform takes effect. A TIFF loop can look like a one-page file. A
second JPEG can be ignored by the first decoder. Check both containers
independently. A grainy two-million-pixel photo grew to 1,548,207 PNG
bytes. Make one bounded reduction if needed, then recheck the final
size and record the actual transform.

All four PDF rotations worked on an offset crop. Poppler silently opened
four damaged variants in eight inspection and rendering probes. It can
ignore a nonstandard unit scale, round reported page boxes and produce
a blank result with a diagnostic. Check the header, final marker, last
cross-reference pointer, unique page records, rotation, diagnostics and
actual raster. Bound allocation conservatively for fractional points.
Use Poppler's addressable pages and nominal resolution. The lab cannot
detect every silent repair or prove physical measurements from a PDF.

Six page-selection probes showed why the PNG exchange needs its own
boundary. Validate the single-image reply with a fresh version before
binding the selected source page to every box. Verify stale replies,
preparation of whole pages, edge pixels, late failures, deadlines,
concurrent uploads and cancellation. Preserve the original PNG limit
and the separate prepared-image limit.

## Step 1 results and review

The two independent checks of `90a5b9c` each passed 24 decoder tests.
Probes covered 16 strip and tile variants, 3,728 mapped rectangles and
eight rotated PDF pages with a nonzero crop origin. With 32 cancelled or
timed-out requests, 21 children started and all were reaped. All 63 pipes
closed with no file descriptor growth. The largest successful image
controls contained 24 million pixels.

Review found that a valid eight-frame TIFF could exhaust the three-second
worker CPU quota. Both four-frame selections rendered correctly. Review
also found inverted 16-bit WhiteIsZero samples, ambiguous fourth channels
and JPEG scans that Pillow silently padded with grey. In `0b9e251`,
CPU exhaustion is a timeout. Other abnormal worker terminations have a
separate error. The TIFF decoder now handles polarity explicitly, checks
the sample type and requires declared alpha. The JPEG parser rejects
impossibly short DC scans. It cannot detect every damaged entropy stream
with an intact end marker. All 28 tests passed with system Pillow and
the benchmark Pillow. With site packages disabled, 17 passed and 11
Pillow-dependent tests skipped.

A local Pango/Cairo visual check rendered an invented two-page PDF. The
selectable text page retained the two leading zeroes in `০০৭`, the vowel
marks and English label. The second page showed a scanned Bangla and
English fixture. Both pages rendered in 0.17 seconds in this run.

### Independent correction check

At `0b9e251` each of the two Pillow versions passed the 28 tests, eight
complete 16-bit ramps of 65,536 levels, 20 alpha cases and 504 JPEG
header checks. The reviewer verified four status paths in isolated
workers. Even a short entropy stream with a surviving JPEG end marker
can satisfy the minimum length and yield grey fill. Limit integrity
claims to the checks the reader actually makes.

### Step 2 adjustment for tilted scans

During integration, a 1,200 × 1,666 synthetic scan exhausted the
two-million-pixel limit when straightening added padding. Reserve the
maximum supported shift in the requested upright frame before decoding
for `scan-lines`. At 1,171 × 1,626 the same example passed all 19 crops
and returned source coordinates. Whole pages and ordinary printed lines
retain the original limits. Check A4 PDFs across all four caller turns.

## Step 2 results and review

At `724e649` one reviewer passed 83 route, original PNG, signed contract
and transport tests. A 22,373,720-byte request at both limits passed.
An extra decoded byte or metadata byte failed without dispatch. Two
partial uploads took both slots. A third received HTTP 503. The two slots
recovered after disconnects. Disconnecting on crop two stopped further
calls and retained the first receipt. Four A4 turns gave 36 checked
mappings from twelve crops.

The second reviewer passed 36 targeted tests. Independent checks covered
3,536 mapped boxes, 64 boxes in padding only, 48 TIFF size cases,
16 PDF turn combinations and 12 high-entropy image reductions. Eight
tilted TIFF reads returned 48 source boxes whose edges were within two
stored pixels of the independently drawn marks.

The reviews found that an A4 PDF could use the same source version at
143, 140 and 137 dpi. Include the resolution and dimensions in each
PDF source version. Reject duplicate content types and content encodings
before reading the body. Drop the upload before releasing its slot. The
test gateway now bounds its own receipt when a 78–80 character caller
ID would otherwise exceed the 80-character receipt limit. The Reader's
ID rules stay unchanged.

### Independent route correction check

At `3982030` all 84 targeted tests passed. Six header cases were rejected
before decoding. Call IDs of 77–80 characters worked and 81 was rejected.
Five reads of page two produced three distinct PDF grids. All 34 line
and word source boxes named the right page, accepted version and grid.
The full system Python suite at this step passed 200 tests.

## Step 3 example and measurements

Run the [five-page comparison](formats.md#see-the-five-sample-pages).
The fixtures are public development examples. Keep them separate from
unseen OCR evaluation. The two TIFF frames matched both binary pages
pixel for pixel. On the moon notice, 370 dark reference pixels in the
chandrabindu above `চাঁদ` gave 370 matches for TIFF, 369 for JPEG and
363 for scanned PDF. The comparison counted greyscale values below 128
in the area [55, 119, 106, 142]. The PDF had 377 dark pixels in the union
with the original. These observations use the system fonts, Pillow
10.2 and Poppler 24.02 on the lab machine.

The following are single synthetic observations during step 2.
The Reader times include the scripted calls. The memory column is peak
resident memory reported for the Python test process, which includes the
fixture generator, HTTP client and both test servers. Child peak uses the operating system's
maximum resident set size for children. This can include the parent's
footprint at process creation. Results vary with data and host load.

| Source | Reader time | Test process peak | Child peak | Scripted calls |
| --- | ---: | ---: | ---: | ---: |
| 16 MiB TIFF, 4,096 × 4,095 | 383 ms | 152,720 KiB | 152,720 KiB | 1 |
| 24 million pixel JPEG, 6,000 × 4,000 | 380 ms | 126,800 KiB | 147,224 KiB | 1 |
| PDF, page 32 of 32 | 85 ms | 40,240 KiB | 32,672 KiB | 1 |
| Tilted TIFF with reserved padding | 633 ms | 59,568 KiB | 36,184 KiB | 19 |

Run the optional browser check with installed Node, Playwright and Chromium.

```sh
node trials/formats/check.cjs preview/formats.html
```

The check exercised three formats at viewport widths of 320, 390, 820
and 1,320 pixels, keyboard navigation and toggling the reference boxes.
The HTML made no external requests. The two examples in the integration
guide agreed on group `০০৮` at [651, 371, 742, 403] on TIFF page two.

### Independent example review

Two Codex reviews of `2c525a0` reproduced the five pages and the mark
counts. One reviewer passed 32 targeted tests, verified all 68 local
links and compared all 806,400 TIFF pixels. The other passed the sample
tests on both Pillow versions, checked 21 additional script-disabled
browser layouts and verified all 12 overlays. The PDF scan rendered
identically with and without its hidden text. Both reviewers confirmed
the page-two example. The Reader session separately replayed the HTTP
example over loopback from a clean export.

Review prompted three changes. Distinguish selectable source text from
the PNG preview, check the ink near every edge of each overlay and
report an existing preview path cleanly while preserving exclusive file
creation. These changes leave the rendered pages unchanged.

From the same clean export, all 202 tests passed with system Python.
The benchmark environment passed 201 with one skip. With site packages
disabled, 164 passed and 38 skipped. The original viewer rebuilt
byte-for-byte. Chromium passed the four existing viewport checks and
WebKit passed the three language checks on 16 samples and 273 selections
each. The offscreen WebKit run emitted GTK window warnings and returned
success. The five-page comparison also rebuilt byte-for-byte.

### Final correction review

The independent recheck at `0fc6a14` detected 48 of 48 deliberate shifts
and size changes across 12 boxes. Both Pillow configurations passed the
trial tests. The browser checks passed again. Existing paths, an incorrect
suffix, a missing parent and missing Pillow produced brief usage errors
and left the preview intact. Review found one further case where checking
an overlong path could itself raise an operating system error. The CLI
now handles that condition as a usage error. A 264-character name and a
mocked filesystem error both returned status 2. The two trial tests passed
on both Pillow versions after this change.

A clean export of `0fc6a14` repeated the three suite results above.
The one benchmark skip requires exact system font rendering versions.
The original printed replay preserved all 26 archived words and the six
line fixtures verified all 28 crops and both coordinate spaces. No new
model was used or qualified in this work.
