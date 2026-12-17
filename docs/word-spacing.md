# Separating printed words

The [line trial](../bench/line_pages/README.md#local-word-positions)
found just 12 one-to-one pairs for 30 words on two Bangla pages. Can a
local detector reduce the number of merged words without losing positions
on English and mixed pages?

## Offline comparison · 17 December 2026

Start at `8b8bd53`. Keep both reader versions and the frozen line benchmark
unchanged. Work only in the benchmark and tests. No model, application
traffic, corpus access or download. No release or quality decision.

1. Use new invented development text to investigate printed spacing.
   Compare the current reader regions with a single candidate that uses only
   upright, contrast-adjusted pixels. It may use the reader's line bands.
   No word count, OCR text, language hint, font size, filename or reference
   geometry may enter either detector.
2. Have a separate author prepare unseen, deterministic pages of upright
   single-column Bangla, English and mixed print. Include light ink, digits,
   punctuation, changes in type size and spacing, and detached marks. Use
   isolated word layers, include antialiasing and check every composited
   pixel. Freeze the source and hashes independently. Keep this set and
   all earlier evaluation pages out of development.
3. Keep the existing pixel, side and region limits. Candidate bounds must
   be nonempty half-open rectangles on the copy. Report any overflow and
   count all affected words as missing. Test blank input, isolated marks,
   reading order and the limits. No changes to the reading copy.
4. Freeze the candidate and scorer before opening the new evaluation set.
   Run both detectors once for comparison. Use the [same ink test](../bench/line_pages/word_regions.py)
   across the entire page, including any regions spanning lines. Report
   words, regions, one-to-one pairs, missing words, empty regions, merges,
   splits and one-to-one IoU by page language. Also divide the sum of those
   IoUs by **all** reference words to expose any loss of coverage. Report
   regressions as well as improvements. Retain the result without tuning
   on evaluation inputs.
5. Record independent plan and implementation review, revisions and test
   results. A local region has no text assignment or recognition confidence.
   Skewed layouts, handwriting, real scans and integration remain separate.

## Plan review and freeze

Independent Codex review at `705cc11` passed five scoring checks, including
a cross-line merge and an omitted word. The reviewer noted that counting
merged regions alone hides the number of affected words. Record both
counts, pool IoUs across individual words and mark an undefined mean as
`null`. Check the reading order of one-to-one pairs separately.

The [development generator](../bench/word_spacing/development.py) uses
18 new phrases, two Noto families, three size and weight combinations
and three space widths. These are repeated variations of the same text.
We explored projection thresholds, gap lengths and nearby stroke widths
on those inputs. Keep development scores separate from evaluation.

The [candidate](../bench/word_spacing/candidate.py) measures gaps between
columns with ink darker than 128. To reduce the effect of tall accent marks
it uses the 70th percentile of occupied column heights as a scale. A normal
gap must exceed 37.5% of that scale to split a word. Next to a connected
run at least 1.5 times the scale, use 22.5%. A narrow final mark, at most
one quarter of the scale, stays attached across gaps up to 55%. Split at
the midpoint and include light ink on either side to bound the result.
This assumes uniform white paper after contrast stretching.

The separate author froze 12 evaluation pages in `dae1239`. The
[scorer](../bench/word_spacing/compare.py) pins the manifest digest.
It supplies the same prepared pixels to both methods. Eight new tests
and all 72 reader tests passed before opening the evaluation set.
