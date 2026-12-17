# Measure review work on matched JPEG copies

The [paired amount study](../bench/amounts/results.md) needed review
on 414 correct JPEG readings and 91 correct lossless readings out of
576 each. The two groups used different values. Check whether the gap
persists when only the pixels change. Start from `a41d9a6`. This is one
offline verification step. Keep the Reader, trial, earlier generators,
scorers, measurements and sample pages frozen.

## Paired comparison

- Issue 576 new clear values, one per combination of the existing three
  layouts, three digit scripts, four faces, two kinds and eight edits.
  Use a new deterministic seed domain. Exclude every printed and altered
  numeric magnitude issued by the earlier panel and avoid repeats across
  sources. Reuse the published fonts, sizes, grouping and currency rules.
- Render once per value. Compress the **same** full grey sheet once as
  JPEG at quality 78 and decode back to grey pixels. Keep both transcripts,
  template, supplied positions and call options identical. Alternate the
  capture order evenly per edit. Keep the issued transcript order within
  each capture. One source gives four calls to the existing local checker.
- Fingerprint both images and all four inputs in order before running
  the comparison. Bind them again during the run. Stop on a mismatch.
  Keep only aggregate counts with fixed keys. Use stand-ins to test the
  scorer and independently review this design and the completed code
  before observing the real checker. Record the pins and recheck the
  final results independently on both image installations.

## What counts

The primary measure is the number of correct readings that gain or lose
an amount warning after compression. Count sources with a warning on
both copies or neither as well. Separately count gains and losses of
the earlier paired success criterion, which needs agreement on the
correct reading and an exact linked suggestion on the edited reading.
Retain all 576 sources, including failed calls, invalid replies, missing
checks and link faults. Report these separately so that a failed call
cannot look like a useful reduction in work. Include wrong suggestions,
false agreements and full warning coverage on edits.

Break down changes by script, size and layout. For new warnings on
correct JPEG copies, report the checker's stated reasons without
assigning a physical cause. Do not combine the two renderers, select
new settings, adapt the recognizer or make an acceptance rule. This
tests one synthetic compression setting and supplied positions. It
cannot measure a live OCR service or characterize all JPEG files.

## Independent plan review

At `f83322a` Codex checked the issue rules and found that leaving
the attached taka sign on old numeric tokens could miss 144 prior
magnitudes while preserving the total number of keys. Remove this
prefix before computing keys. Verify the exclusion independently with
absolute decimal values. Include the actual transcript call order in
the fingerprint and count unusable comparisons separately from saved
warnings. Export only known reasons or a fixed fallback.

The [six stand-in checks](../tests/test_amount_captures.py) verify
2,587 excluded and 862 new magnitudes, 36 sources in each capture order
per edit, image provenance, all four execution orders, paired counts,
failed reads, links, limited reason categories and both digest checks.
All six passed on both installations. Five passed without site packages,
with one rendering test skipped.
