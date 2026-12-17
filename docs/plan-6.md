# Ordinary PNGs in the offline lab

Start at `d6f3735`. The [printed reading milestone](roadmap.md#1-read-printed-pages)
needs more image formats. The lab currently takes only greyscale PNGs with
unfiltered rows and one data chunk. Test a separate, opt-in conversion of
invented PNGs into that format. Keep the existing HTTP input, lab-2 to
lab-4, all frozen studies and the signed gateway trial unchanged. This
step has no uploads, new service, external requests, credentials, private
documents, downloads, new dependencies or model calls.

## 1. Convert one page in memory

Use a separate Python standard library module. Take immutable PNG bytes.
Keep the original with the caller and return a derived greyscale lab
input with a named conversion version and the original dimensions. Every
pixel keeps its address. The existing `original-v1` in the lab identifies
the derived input there. It cannot identify the caller's colour file.

Use the [W3C PNG specification](https://www.w3.org/TR/png-3/) for chunk
ordering, filter reversal, packing and transparency. Support a deliberate
subset of static non-interlaced images.

- Greyscale and indexed pages with 1, 2, 4 or 8 bits per sample. Also
  allow 8-bit RGB, greyscale with alpha and RGBA. Check the palette
  size, reject missing entries and skip only unused low bits at row ends.
  Support transparency by sample key or palette (`tRNS`) and the full
  alpha channels. Mask sample keys to their declared depth.
- Require the header, contiguous image data and exact end. Validate
  lengths, order and every checksum. Accept only `PLTE`, `tRNS`, `sRGB`
  and `pHYs` as applicable before data. Check shape, placement and range
  before stripping these chunks. Coordinates always refer to raster
  pixels. Reject animation, interlacing, 16-bit samples, text, orientation
  metadata, extra profiles, unknown chunks and trailing bytes.
- Limit **both** input and derived file to 1,048,576 bytes each. Limit
  input to 1,024 chunks, 4,096 per side and 2,000,000 pixels. Fail before
  inflation for a bad container or dimensions. Require one complete zlib
  stream across the data chunks and exactly the stated rows. Cap inflation
  at the expected filtered size plus one byte, at most 8,004,097 bytes.
  Reject short, concatenated and overlong streams. Reverse all five
  filters bytewise including on packed rows.
- Render onto white paper in the encoded sample space. For eight-bit
  red, green, blue and alpha, compute the nearest integer to
  `((299R + 587G + 114B) × A + 255000 × (255 − A)) / 255000`.
  Round a half upward. Use equal channels for grey. This fixed reading
  convention cannot reproduce colour-managed display or recover ink
  indistinguishable from the chosen background.
- Check cancellation and the caller's deadline before work, per chunk,
  around bounded inflation, per row, and around encoding. Never return
  a partial image. Use fixed failures without document content. Keep
  no file, cache, logs or shared result. Conversion must never widen
  the reader's accepted input or silently start a gateway call.

## 2. Verify the conversion and handoff

1. Test from independently made bytes. Cover each supported type, depth
   and filter, narrow images, arbitrary data splits, padding, palette and
   sample transparency, hidden colours, half rounding and Paeth ties.
   Compare exact output with hand calculations and with a second decoder
   on invented data when Pillow is already available.
2. Check corrupt, unsupported and oversized files, resource limits at
   and beyond each boundary, a legal input that grows beyond the output
   cap, cancellation and expiry at several stages, and concurrent callers.
   Measure peak memory and time on large cases. No automatic retry.
3. Feed a new synthetic Bangla and English colour page through the
   conversion and existing loopback reader with scripted evidence only.
   Verify every pixel sent, line order, word boxes in both views and
   preservation of small marks across all four turns. Confirm that a
   colour file sent directly still fails. Check that invalid input or
   cancellation causes no dispatch and no state reaches another caller.
4. Record independent Codex review of this plan and each finished step,
   including revisions, tests and limitations. Keep the existing viewport
   and engine checks passing. General uploads, colour management, JPEG,
   TIFF and PDF each need further work before deployment.

## Independent plan review

At `09635fb` seven layout tests passed. An independent probe covered
600 synthetic PNGs, 26,640 pixels, six compressed-stream cases and
both sides of the output limit. Pillow 10.2.0 disagreed on 90 low-bit
greyscale transparency cases. Check those by hand, including keys
before scaling. Test the single rounding step with RGBA (0, 0, 5, 128)
which must give 127. Limit physical pixel densities to positive integers
through 2³¹ − 1 for this subset. Count every chunk including empty ones.

The largest reachable filtered image is 8,004,000 bytes at 500 × 4000.
The reviewer's one-shot inflation probe peaked at about 16 MB of traced
allocations. Measure the entire conversion separately. Require a finite
monotonic deadline. Check after encoding and just before sending. Pass
only the remaining time to the lab. Cancellation cannot undo a dispatch.
The reviewer also rehearsed both callers with an in-memory stub using
different invented pixels. All 16 crops and 96 boxes matched across
four turns. This checked the previous engine without the new converter.

## 3. Show the colour example in the offline viewer

Use the same newly invented bilingual workshop notice as the loopback
test. Give it a separate entry with an English and Bangla title. Show
the colour source composited over white and the exact prepared greyscale
image. Start with colour visible. Explain white paper and the conversion
version separately from the lab preparation version and scripted word
scores. Keep the invoice as the first sample. Preserve the other 15
examples and the no-upload, no-storage and offline guarantees.

Use a different ink layer per word to obtain the reference positions.
Check the conversion independently of the image decoder under test and
check the script against the labelled pixels, including transparent
pixels and small detached marks. Verify both versions, greyscale image
bytes, search, selection, keyboard controls, accessible descriptions
and bilingual instructions at desktop, tablet and phone sizes. Repeat
the browser checks for all previous samples. No OCR model is involved.
