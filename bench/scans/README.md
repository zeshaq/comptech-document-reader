# Reading tilted and uneven print

The frozen scan method found **432 of 432 complete lines** and paired
**1,897 of 2,028 words** on the independent synthetic set. The current
lab detector found 237 complete lines and paired 642 words. The simpler
dark-bounds experiment performed better on clean pages by one measure.
Use the scan method as a separate [opt-in experiment](../../docs/plan-4.md).

The comparison measures location only. It used no OCR, language recognition,
word confidence, live gateway, private inputs or models. In particular, a
complete crop does not establish that anyone can read the faint ink inside it.

## What counts

The [13 sources](heldout.md) comprise four Bangla, four English and four
mixed layouts plus a blank. Each has six versions. Treat the 78 images as
paired variations. Angles have magnitudes of 0.7–2.8 degrees. These are
synthetic single-column pages, with labelled, nonoverlapping word ink.
The [protocol](../../docs/plan-3.md) and detector were frozen before evaluation.

- A pair means one word touched exactly one region and that region touched
  only that word. **All ink** also requires every labelled pixel inside it.
- A complete line has all its ink in a unique ordered crop with no other
  line's ink. A mark counts in both when all its pixels are in the paired
  region and the complete crop. Marks include signs, dots, punctuation
  and some small letter fragments. Each missed mark stays in the denominator.
- Intersection over union (IoU) compares the inferred source envelope
  with the tight reference envelope. All-word IoU treats unpaired words
  as zero. Actual membership uses the exact pixel transform.

| Method | Complete lines / 432 | Pairs / 2,028 | All ink | Marks in both / 648 | Pair IoU | All-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Current lab | 237 | 642 | 106 | 200 | 0.959 | 0.304 |
| Dark bounds | 237 | 1,013 | 131 | 260 | 0.945 | 0.472 |
| Scan | 432 | 1,897 | 1,882 | 587 | 0.961 | 0.899 |

The control uses the [spacing study](../../docs/word-spacing.md) with dark
bounds on the current reading copy. The new detector uses a local paper
estimate, a separate noise mask and a reversible integer column shift.
Neither experimental region list is model evidence.

## Results by language

Each group has 144 line instances. The scan method captured all of them.
Mark counts below require both the word and the line.

| Group | Words | Current pairs | Dark pairs | Scan pairs | Scan all ink | Scan marks | Scan all-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bangla | 624 | 108 | 321 | 582 | 578 | 78 / 78 | 0.897 |
| English | 738 | 291 | 348 | 673 | 671 | 337 / 372 | 0.879 |
| Mixed | 666 | 243 | 344 | 642 | 633 | 172 / 198 | 0.923 |

## Results by condition

Each row covers the same 338 words, 72 lines and 108 marks. Both controls
use identical line crops. The scan method captured all 72 lines per row.

| Version | Control lines | Current pairs | Dark pairs | Scan pairs | Scan marks | Scan all-word IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clean | 72 | 243 | 324 | 314 | 96 | 0.923 |
| Shaded | 34 | 100 | 146 | 321 | 99 | 0.916 |
| Speckled | 12 | 1 | 34 | 315 | 97 | 0.923 |
| Left tilt | 56 | 153 | 251 | 318 | 100 | 0.894 |
| Right tilt | 57 | 141 | 250 | 309 | 95 | 0.866 |
| Combined | 6 | 4 | 8 | 320 | 100 | 0.871 |

## Errors and limits

All 12 nonblank sources improved against both controls on paired word count,
complete lines, joint mark coverage and all-word overlap when pooled over
all six variants. Per-page regressions remain visible in the
[234 method and page records](page-results.csv).

- The scan method lost word pairs on seven pages against dark bounds
  and one against the current reader. On `en-04-clean` it paired 29 words
  versus 31 with dark bounds and 33 with the current reader. Against
  dark bounds, two clean pages lost jointly covered marks, one on
  `en-02-clean` and two on `mixed-02-clean`. All-word IoU was lower on
  14 pages against dark bounds and three against the current reader.
- The scan method produced 2,026 regions. It split 45 words and merged 90
  words into 43 regions. Four words had both problems. It missed no word
  outright and returned no empty region. Of the 1,897 pairs, 15 omitted
  some antialiased ink. All 648 marks were in the correct line, with
  61 outside a valid corresponding word region.
- The controls each produced 333 crops, including 39 empty ones, and had
  194 merged and five split lines. Each detected something on three of the
  six blank controls. The scan method produced 432 crops with no extras
  or blank detections. No method overflowed or inverted a unique pair.
  Some blank variants share a raster. A separate [stress test](stress.py)
  produced a false crop on a partly noisy image.

## Reproduction

Use the [specified renderer](heldout.md#verification) at
`adeab3fdb427a632bad2b5338a3b1a6cf23ddf12`. The [freeze record](../../docs/plan-3.md#frozen-comparison)
is at `e1bb7e3`. Run the following commands from the repository root.

```sh
python3 -B -m unittest discover -s tests -p 'test_scan*.py' -v
python3 -B -m bench.scans.compare --evaluation
python3 -B -m bench.scans.compare --evaluation --details | sha256sum
```

The detailed report has 415,962 bytes and SHA-256
`56d8f3de7aaa7d8d981f947338c31ad177978a67157adac49a93759c7d387da5`.
The CSV flattens its per-page records. An empty rate is undefined. The
input hash is over the raw greyscale raster, the copy hash over PNG bytes
and the geometry hash over signed rise, regions and crop ranges. Keep
these inputs out of tuning, thresholds and subsequent validation sets.

## Independent review

Two independent Codex runs at the freeze matched the report hash. Review
of `e4b1a63` matched all 11,466 CSV fields, twelve results rows and 24 scan
tests. The independent checks reconstructed all 78 source fingerprints,
14,016,456 pixels and 2,676 transformed masks, plus 5,325 region envelopes
and 1,098 crop ranges. The 15 partial pairs excluded 20 labelled edge
pixels of opacity 1–4 out of 255. All occurred on shaded or combined
variants. The six blank controls contain four distinct rasters.
