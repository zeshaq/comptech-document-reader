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

## Results on unseen layouts

Run the commands from the repository root with the [specified system
fonts and renderer](../bench/word_spacing/heldout.md). The isolated
benchmark environment has a different Pillow version. A changed rendering
must fail the hash check.

```sh
python3 -B -m bench.word_spacing.compare development
python3 -B -m bench.word_spacing.compare heldout --details
```

The detector and scorer were frozen at `a4ebfb3` before the comparison.
The twelve pages have 60 lines and 272 space-delimited words, including
attached punctuation. Each of the three language groups has four pages.
The lines and layouts are new. Both sets use the same two font families
and share a few common words.

For one-to-one pairs, only a single region touches the word's ink, and
that region touches no other word. Overlap is intersection over union
(IoU) against the tight reference box. The last column gives every
unpaired word zero overlap. The merge columns count distinct regions and
the number of distinct words touched by those regions respectively.
A word can be both merged and split.

| Pages and detector | Words | Regions | Pairs | Merged regions | Words in merges | Split words | Pair IoU | All-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bangla, current | 91 | 87 | 28 | 19 | 56 | 13 | 0.935 | 0.288 |
| Bangla, candidate | 91 | 96 | 86 | 0 | 0 | 5 | 1.000 | 0.945 |
| English, current | 98 | 90 | 81 | 7 | 16 | 1 | 0.978 | 0.808 |
| English, candidate | 98 | 100 | 96 | 0 | 0 | 2 | 1.000 | 0.980 |
| Mixed, current | 83 | 68 | 58 | 10 | 25 | 0 | 0.954 | 0.666 |
| Mixed, candidate | 83 | 84 | 82 | 0 | 0 | 1 | 1.000 | 0.988 |
| All, current | 272 | 245 | 167 | 36 | 97 | 14 | 0.962 | 0.591 |
| All, candidate | 272 | 280 | 264 | 0 | 0 | 8 | 1.000 | 0.971 |

Both methods had zero missing words, empty regions, overflows and pages
with out-of-order unique pairs. Every candidate pair on these clean pages
had exact ink bounds. Unique pair counts rose on ten pages and tied on two.
The candidate gained 98 pairs and lost one, `চিঁড়া,` on `bn-04`. The other
seven split words were `হবে।`, `লাগবে।`, `নাও।`, `দাও।`, `14,`, `17` and
`Tape`. None of those seven had a unique pair before. English and mixed
split counts increased despite better overall coverage. Do not tune on
these cases or generalise to physical scans.

Independent Codex review of `a4ebfb3` reproduced all 24 page results and
eight summary entries. It verified 1,468,107 pixels, the reference hashes
and the unchanged reading copies. All 72 tests passed with no failures,
errors or skips. The reviewer also checked 4,096 binary images and 1,000
sparse greyscale images for bounds, ordering, disjointness and coverage.
Review of `45eabb5` confirmed the table and noted that eight common words
occur in both sets. No complete lines overlap. The detector reads pixels
only.

## Paper sensitivity check

The candidate includes every pixel darker than white when tightening a box.
An exploratory check on development samples found that light background
marks could greatly inflate the boxes while leaving pair counts unchanged.
Keep `a4ebfb3` and the held-out comparison frozen. Test a control on
development inputs only. Compare uniform paper and a one-level change
from 255 to 254 at every 101st raster position that is paper, starting
at index zero. Keep reference ink unchanged. Within each candidate box
measure the bounds of pixels below 128, the same threshold already used
to find gaps. Compare both overlap measures and verify this control
neither changes the reading copy nor invents new regions or labels.

Independent plan review of `45eabb5` confirmed the problem on a 101-pixel
wide example. The periodic marks fall in the same column at that width.
This is a deterministic stress test. It does not simulate a scanner.
Following review, check that the dark masks and tightened boxes remain
identical on both backgrounds. Preserve overflow and fail explicitly on a
region without dark ink.

Run `python3 -B -m bench.word_spacing.paper` for the 324 development
renderings. Each row covers the same 1,314 words, including repeats.

| Method | Pairs on either background | Clean pair IoU | Speckled pair IoU | Clean all-word IoU | Speckled all-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current reader | 882 | 0.949 | 0.949 | 0.637 | 0.637 |
| Frozen candidate | 1,264 | 1.000 | 0.386 | 0.962 | 0.371 |
| Candidate with dark bounds | 1,264 | 0.946 | 0.946 | 0.910 | 0.910 |

The frozen candidate's overlap falls sharply despite unchanged pair
counts. Tightening to dark ink removes the sensitivity to these particular
specks at the cost of some light edges on clean paper. The dark control
has no held-out score. Both experiments remain outside the reader.
The next comparison needs independent synthetic scans with uneven paper,
dark noise, skew and faint marks. Measure the retained ink of detached
marks separately. Do not substitute these regions for model evidence.

## Review of the paper check

At `e1332c4` the implementation and independent Codex review runs of
`python3 -B -m unittest discover -s tests -v` each passed 75 tests with
zero failures, errors or skips. Independent review reproduced all six
results above and passed another 500 randomized mask and box checks.
No blocker remains for the offline measurement.
