# Mildly skewed and uneven scans

## Question

Can a local reading copy recover lines, word positions and faint detached
marks on degraded print while keeping each location traceable? The previous
[spacing study](word-spacing.md) found that a one-level change to the paper
could expand boxes. The dark-bounds control still needs independent tests.
Start at `969632b`. This work supports AIX-002, AIX-020 and AIX-021.

## Measurement first

1. Reserve new synthetic English, Bangla and mixed pages with an independent
   author. Keep entire layouts out of development. Label each word's actual
   foreground pixels and line number. Identify isolated marks on the clean
   rendering before degradation. Include small Bangla marks and punctuation.
   Freeze page pixels, order, ink and mark labels with hashes. Record the
   renderer and limitations. No real scans, private inputs or model calls.
2. For each source, include clean, shaded or faded, dark specks, mild skew
   of both signs and combined defects. Preserve empty controls. Report by
   condition and language. The controls are paired variations of each layout.
   Do not count them as independent layouts. Use new development text or the
   previous **development** phrases. No tuning on evaluation data.
3. Compare the existing reader, the frozen spacing experiment with dark
   bounds, and a new method that accepts only greyscale pixels. Use the same
   labelled ink test across complete pages. Count pairs, misses, splits,
   merges, empty regions and order errors. Report overlap in the source
   coordinate system. Score unpaired words as zero in the all-word mean.
   Reported source boxes are half-open envelopes. Separately use the exact
   transform when measuring which ink each proposed region contains.
4. Measure how many true lines have exactly one ordered crop with all
   their ink and no ink from another line. Report extra crops, blank pages
   with detections and overflow. Track how many labelled detached marks
   are wholly inside the correct word and line, including misses in the
   denominator. Keep geometric coverage distinct from ink contrast and
   transcription accuracy. Freeze the scorer and implementation before
   the independent run, and retain unfavourable results.

## Reading copy

Use a temporary mask for line detection. Estimate the background locally,
test dark noise removal with small signs and measure a bounded baseline
slope. Consider a column shift for near-horizontal print. Preserve the
greyscale image for reading. A shifted raster needs explicit padding and
an exact inverse transform, including quarter turns. Do not lose original
pixels at the edge. Keep quiet pages, uniform paper and strong noise
in the tests. Never infer labels, words or confidence from boxes.

Retain the two-million-pixel and 4,096-pixel side limits, bounded encoded
size, 32 crops, 1,024 regions and no partial plans. Test worst-case raster
cost, unsupported sizes, invalid transforms, one-pixel boxes, cancellation,
source mapping, rotations and blank controls. No new reader dependency or
existing wire change. Review the measurements before an opt-in lab path.

## Integration and review

If an experimental operation is justified, specify its version, transform,
evidence, failure and time limits separately. Keep lab-2 and lab-3 available.
Test the loopback exchange, concurrent identities, per-crop accounting and
privacy. Preserve the gateway-only path for application models. Keep live
work disabled. Record independent Codex reviews, revisions, tests and
limitations at each step.

## Measurement rules after review

- The source is the input raster, including any existing skew. For an
  upright width W, column x shifts by the rounded value of x times the
  signed rise divided by W−1, minus the smaller of 0 and rise. Half steps
  round away from zero. A single column has zero shift. The output height
  increases by the absolute rise. Preserve one copy of every source pixel.
- Inverse mapping intersects each selected column's translated vertical
  range with the upright source. Ignore empty columns and reject a region
  entirely in padding. Undo the caller's turn using the **unpadded**
  upright width and height. Return the enclosing source rectangle.
- To test membership, move labelled pixels forward individually. Count a
  pair only when each partner touches just the other. Record incomplete
  coverage separately. Score overlap of the inverse box with the source
  word's tight ink envelope. Include unpaired words at zero in the overall
  mean. Report any page out of order among unique pairs.
- A complete line requires one crop with all its ink and no foreign
  line ink, in order. Count only lines that do not take part in a reading
  order inversion. Count extra and empty crops separately. A blank crop
  cannot invalidate an otherwise correct line. A mark must lie entirely in
  its paired word box or correct complete line. Count both tests and their
  intersection, keeping even wholly missed marks in the denominator.
- Pool counts by summing numerators and denominators, leaving zero-denominator
  rates null. Describe each source once and report results by language and
  condition. Count blank pages with any detections. On a limit failure keep
  the whole page in the denominator and never use a truncated list.

## Review log

Independent Codex plan review of `311eab5` checked 32,396 rectangles over
signed column shifts and quarter turns. All 3,468 source pixels round-tripped.
There were 2,888 padding-only rectangles and 9,608 loose inverse envelopes.
This led to the exact membership rule above, explicit padding rejection,
paired reporting and separate mark tests.

The independent fixture author sealed revision `92184c2`. The manifest
SHA-256 is `000e18f953fc0dab3059fc1921df5118746dd01ef91ee429f95fdf8ef8d9cc32`.
The author checked 284 font and character combinations, 14,016,456 source
pixels, 2,676 transformed word and mark masks, repeatability, mutation
detection and overwrite protection. Keep these inputs sealed until the
detectors, scorer and settings are reviewed and frozen.

Independent review of `3f0ce9d` passed all three geometry tests and the
roadmap regression test. A separate raster oracle verified 176 transforms,
160,000 source pixels, 144 half-step columns and 44,000 rectangles.
It matched 5,021 padding-only rejections. Five boundary rasters up to
two million padded pixels passed and rejected one additional row.

The independent review at `3624b22` matched the original scoring implementation
on 2,200 additional synthetic pages with 8,870 words, 6,194 marks, 5,391
lines and 218 overflows. It found five inversions hidden by first discarding
partial pairs. Three lines received undue credit. Check order across all
unique pairs before testing completeness, explicitly validate mark pixel
types and count overflow on blank controls separately. The seven updated
scoring tests cover these findings. Development uses only the earlier
development phrases and independent, invented perturbations.

Independent review of `2153330` confirmed all seven scoring tests and the
corrected results on 2,200 independent cases. All 1,812 word and mark masks
on the 60 development pages matched an independently rotated raster. Two
noise dots wrapped to the next row. Guard the second pixel at the edge
and reject any completely lost mark instead of silently filtering it.

## Candidate before the blind run

Estimate local paper on a 16-pixel grid using the 80th percentile of
neighbouring grey levels. Limit large downward changes to retain broad
strokes and interpolate across the grid. The output increases ink contrast
without using the temporary detection mask to erase pixels. If no supported
ink is found, keep the original tones. Isolated specks may remain visible.

In the separate mask, keep strokes with neighbouring support, including
weaker components far from strong strokes. Search at most 10,000 sampled
points for a correction up to seven pixels per hundred horizontally.
Require a projection score improvement over a level page. Apply the
integer shift above, with white padding. Keep at most 32 ordered lines
and 1,024 regions. Estimate gaps using the spacing study's body
height and broad-run rules, allowing a larger gap between neighbouring
tall, narrow runs. No language, source angle, text or labels reach the
detector. The limits reject supported foreground covering more than half the detection mask.
This is a conservative refusal for unsupported texture in this experiment.

Uniform paper, faint edges, broad strokes, noise, overflow, cancellation,
each quarter turn and known inclinations are covered in `tests/test_scan.py`.
All six tests passed at `3e59025`. The implementation has no HTTP entry point at this stage.

### Review and development comparison

Independent review of `3e59025` found two cases where a tiny dense page
passed as empty and an interior of a broad, faint stroke became white.
Revision `08bfdf8` checks supported foreground density before the empty
case and fills short troughs in the background estimate. It passed 102
tests. Independent review confirmed both fixes and the 17 scan tests at
that revision. It verified 800 transforms, 2,986,560 pixels, 40,000
rectangles, four orientations of 1,500 additional rasters, all 51
tested cancellation points and four signed padding limits. Exceeding
those limits by a row failed before encoding.

A second independent review of `08bfdf8` reproduced all 180 development
page results, 63 aggregate rows and the per-layout comparisons, plus
forced refusals. All four comparison tests passed. The complete report
hash was `e2a1292f8d1fa46fb1259c0f68f36422554e8acff3518bc7bbf1fefd1bdf6a93`.

Further probes caught two issues. A regular sampling interval could match
the spacing of a repeated stroke and make a level page look tilted.
A broad, smooth shadow could look like a vertical stroke. Vary the
sampling position deterministically inside each interval and recheck
proposed corrections on the full foreground. Require distinct edges
on each side of a dark trough before filling it. Keep both examples in
the regression suite.

Run `python3 -B -m bench.scans.compare --details` for the development data.
The revised full report has SHA-256
`1631dfbe7ed9348dec57df6578832ab183fcf159018750625bc0a002ac6910b3`.
The 60 variants are from nine nonblank layouts and one blank layout.

| Development method | Pairs / 1,314 | Pairs with all ink | Complete lines / 324 | Marks in both / 498 | All-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current | 482 | 32 | 205 | 186 | 0.345 |
| Dark bounds | 806 | 47 | 205 | 230 | 0.576 |
| Scan | 1,287 | 1,220 | 324 | 480 | 0.938 |

These figures guided development. They cannot establish unseen performance.
`python3 -B -m bench.scans.stress` exercises eight patterns near the size
limits. One run took 52–772 ms per prepared or refused page, with at most
62 ms between checks. Independent probes on the earlier revision observed
up to 868 ms preparation and a 120 ms gap for encoding. These are samples
on this machine. They exclude the request, model and network. A partially
noisy image can still produce a spurious crop. Very broad areas of uniform
dark tone can look like paper. Limit the experiment to single-column print.

## Frozen comparison

Freeze the detectors, scoring rules, control modules, comparison program,
parameters and inputs at `adeab3fdb427a632bad2b5338a3b1a6cf23ddf12` before
opening the independent layouts. The complete unit suite passed 105 tests.
Independent review of the candidate and test blobs at this revision
passed 20 scan tests and confirmed the two fixes. It checked 400 full
projections over 17,024,076 pixels, 80 sloped patterns and 6,000 rotation
trials. Of the sloped patterns, 73 recovered the exact rises and line
counts, six exceeded the line limit and one exceeded the region limit.
The reviewer measured up to 1.038 seconds on additional large rasters
and 305 ms between checks surrounding a PNG encode. Encoding is a
bounded operation but cannot be interrupted mid-compression.

Run `python3 -B -m bench.scans.compare --evaluation --details` with the
system renderer. Keep the report digest, both controls, errors, blank
controls and unfavourable differences. A re-run at the same fixed revision
may verify the result. Any further detector work needs a new reservation.

Independent freeze review of `adeab3f` reproduced the full development
report and all 24 scan tests, including ten detector tests. Eight stress
cases ran in 50–815 ms, with at most 71 ms between checkpoints. All 115
cancellation checks passed. No blocker remained for the fixed comparison.

The [independent results](../bench/scans/README.md) support testing a
separate [scanned-line operation](plan-4.md). Preserve the tested methods
and settings, including the clean-page regression.
