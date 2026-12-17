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

## Code and measurement review

At `387616a` an independent Codex reviewer rebuilt all 576 grey sheets
and compressed copies on each installation before measurement. Both
fingerprints matched. All 2,304 stand-in calls per build followed
the expected order. A 24 × 24 combination of stand-in outcomes
checked all ten groups, including 512 unusable warning comparisons.
The reviewer checked broken links, malformed types, mutations and
unknown reasons. The six focused tests passed in both image builds.

An export of this revision regenerated both fingerprints. Each CLI
refused the other build's fingerprint with no aggregate output.
After the freeze, both installations ran the [comparison](../bench/amounts/captures.md).
A second independent reviewer passed 36 stand-in checks and repeated
all 2,304 local calls per build without importing the scoring module.
Both aggregate files matched byte for byte. All 1,152 edited readings
per installation had a full linked warning. The reference build added
342 warnings on correct readings and removed one. The system build
added 343 and removed one.

All 430 Python tests passed on the system build in 89.407 seconds.
The benchmark installation passed 429 in 88.164 seconds and skipped
the older exact crop test tied to the system rendering versions.
With site packages disabled 351 passed in 30.825 seconds and 79
optional tests skipped. No Reader, trial, UI or service code changed
during this comparison.

Independent Codex review at `7b5c105` matched the tables, percentages,
reason counts and both input and output digests. The reviewer confirmed
the lower bound of seven differing sources across builds and checked
77 links and 20 section anchors. The final report clarifies how many
edited readings needed inspection without a suggestion.
