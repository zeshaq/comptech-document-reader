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
  Poppler's reported page dimensions and the output pixel count before rendering. Report
  the exact raster size and resolution. This displayed raster defines PDF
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
