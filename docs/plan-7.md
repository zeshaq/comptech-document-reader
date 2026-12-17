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
  the physical page size and output dimensions before rendering. Report
  the exact raster size and resolution. This displayed raster defines PDF
  source pixels. Do not extract hidden text or infer word evidence from it.
  Reject protected documents and any input requiring repair.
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
