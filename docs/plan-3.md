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
