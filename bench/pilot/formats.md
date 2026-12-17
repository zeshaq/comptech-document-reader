# Archived printed recognition in four formats

On 32 invented bilingual notices, the frozen recognizer read and
located 2,677 of 2,688 words across four encodings. Eleven numeric
readings were wrong. Ten had a useful suggestion. **Just three of
the eleven had their entire affected area covered** when only the
recognized word's box was marked for review. A warning can reach the
word while omitting some printed ink.

## What was measured

This is a retrospective comparison against the original
`syllable-27` observations from Bengali AI `9ac2477`. The design,
earlier results and broad error patterns were already known. The 32
pages appeared in 16 pairs, each rendered four ways. PNG and TIFF
reuse crop observations. The totals count repeated occurrences. This
is neither 128 independent examples nor a model qualification run.

| Encoding | Positioned words | Transcript edits | Derived lines | Exact pages | Exact numbers | Errors | Word boxes marked | Fully covered | Silent under this rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PNG | 669/672 | 3 | 189/192 | 29/32 | 93/96 | 3 | 3 | 1 | 2 |
| Scanned PDF | 670/672 | 2 | 190/192 | 30/32 | 94/96 | 2 | 1 | 0 | 2 |
| JPEG | 669/672 | 3 | 189/192 | 29/32 | 93/96 | 3 | 3 | 1 | 2 |
| TIFF | 669/672 | 3 | 189/192 | 29/32 | 93/96 | 3 | 3 | 1 | 2 |
| All renderings | 2,677/2,688 | 11 | 757/768 | 117/128 | 373/384 | 11 | 10 | 3 | 8 |

The word error rate was 11/2,688 (0.41%). Every word had a unique
location at intersection over union of at least one half. All lines
were derived by joining each crop's observed words with spaces and
enclosing their actual boxes. The model supplied no independent line
transcript. These readings cannot demonstrate native line confidence,
a serving contract or Gateway usage.

The [earlier comparison](../digits/#what-the-comparison-found) used
unique partners and literal spelling. The [pilot evaluator](README.md)
optimizes all pairings, compares NFC spelling and requires exact lines
and order for page credit. Both methods gave identical raw word and
page counts in all four encodings.

### Why suggestions and coverage differ

The first run marks nothing. All eleven errors count as silent. The
second run marks the actual word box on each explicit visual difference.
The evaluator withholds all ten affected words from automatic delivery.
It still requires **both** the observed and reference boxes to fit fully
within marked regions. Seven of those ten marks only partially covered
the printed extent. The remaining PDF error had an inconclusive check
and no mark. Thus eight events fail the complete coverage test, even
though only one lacked a useful suggestion. No text was replaced.

This example tests a particular choice of warning area. When a caller
knows a complete field or needs to review a whole line, it should show
the reviewer that context. Do not derive the review area from the
answer key. A separate trial on new layouts would be needed to measure
the extra review burden and whether the selected areas suffice.

## Reproduce on the lab machine

Use the original private synthetic stage and observer run from the
[sealed digit replay](../digits/#frozen-retrospective-replay). The
[adapter](formats.py) at Reader `9b9263d25c266bf97ca80fe0715100533a8f42fd`
was frozen with its scorer before opening the study.

```sh
python3 -B -m bench.pilot.formats "$STAGE" "$RUN"
```

1. Check the pinned metadata, summary, manifest and observation files
   and identify the 336 anonymous crops by digest. Commit to all
   comparison decisions in memory before opening the page ledger.
2. Reproduce the original document, selected page, raster, reading
   copy and every crop at its occurrence. Require 768 distinct crop
   versions and matching crop bytes. Check stored EXIF 6 and 8
   coordinates for JPEG and both pages of each TIFF.
3. Evaluate each encoding separately to keep duplicate sources out of
   a roster. Compare the two sets of flags on the same readings.
   Return aggregate JSON only. Neither the HTML nor the sample bundle
   contains any of these archived pages.

The decision digest was
`9107e90f2a1104c3b4e86294de9e20531b0c7c133ef40b79d107ac8ed2c4b846`.
The complete CLI output, including the final newline, had SHA-256
`31fca72dfd9e84cfbf7ee7c25036de0550e5804e8b2fe084392f83e13a9efd55`
on both the primary and alternate image installations. An independent
upright-coordinate calculation reproduced the totals. See the
[review record](../../docs/plan-14.md).
