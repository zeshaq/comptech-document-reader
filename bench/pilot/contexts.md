# How much context should a numeric warning show?

This local comparison reuses the [sealed synthetic replay](formats.md).
It measures how the warning area affects coverage and the number of
correct words a caller would have to review. All four runs keep the
same spelling, location, line order and visual comparison for every
word. No suggestion replaces observed text.

| Rule | When to flag | Area |
| --- | --- | --- |
| `word_differences` | `differs` | One observed word box per warning |
| `band_differences` | `differs` | One full crop per affected band |
| `word_both` | `differs` or `inconclusive` | One observed word box per warning |
| `band_both` | `differs` or `inconclusive` | One full crop per affected band |

An inconclusive check requests inspection. It can occur on a token
with unsupported characters. Include every such decision, regardless
of the reason, spelling or eventual reference match. Leave `agrees`
and `unselected` unmarked. A selected band's rectangle includes its
original padding across the full width. Several triggers in that band
produce one band flag. Each repeated occurrence gets its own placement.

## Reproduce the comparison

Use the two private lab directories from the [earlier audit](formats.md)
and its image dependencies. The command prints aggregate JSON only.

```sh
python3 -B -m bench.pilot.contexts "$STAGE" "$RUN"
```

1. Verify metadata, summary, manifest, 336 anonymous crop images and
   observations through the [frozen replay](../digits/replay.py).
   Reproduce its decision digest before reading any page labels.
2. Compute all four sets of crop-local rectangles. `flags_sha256`
   commits to the comparison version, decision digest, ordered rules
   and every rectangle list, including empty lists. Hash compact JSON
   with sorted object keys. The in-memory plans are read-only.
3. Only then open the sealed page ledger. Use the [format adapter](formats.py)
   to verify source bytes, selected pages, raster, reading copy, crop
   dimensions, versions, positions and page limits. Match each projected
   band to its stored rectangle, including both JPEG orientations.
   Require all 128 page occurrences, all 768 crop versions and every
   unique crop. Reproduce the original word flags and complete prior
   CLI digest before scoring the alternatives.
4. Run the [pilot evaluator](README.md) on each encoding separately.
   Require all raw scores and error counts to stay fixed. The output
   contains `total` and a separate summary for each entry in `formats`.

## Read the counts

* `raw` gives common denominators and exact counts. `policies` gives
  each rule's results. The word rules' `region_flags` count triggering
  observations. The band rules count affected bands.
* A box touching a field can withhold it from automatic delivery.
  A fully covered error requires each reference and observed box to
  fit entirely within a flag under the existing strict scorer.
  `partial_numeric_errors` counts affected errors that fall short.
  `untouched_numeric_errors` counts errors outside every mark.
  Their sum is `silent_numeric_errors`. The panel has a single word
  per numeric field. The audit checks that every error belongs to
  a field before computing this split.
* `correct_words_held` subtracts automatically delivered exact words
  from raw exact words. It includes neighbouring text in a flagged
  band. `correct_pages_held` counts previously exact pages removed
  from automatic delivery. These are simulated costs. The caller
  still chooses which values to hold.
* Each `changes` key compares its first rule with the rule after
  `_vs_`. A negative `flag_change` means fewer rectangles. Count
  pages with extra correct words held even if they already had a flag.
  `newly_reviewed_pages` counts only added page occurrences.
* Page counts include repeated renderings. Keys mentioning
  `source_pages` count distinct original notices across those renderings.
  There are 32 notices in 16 pairs. The four encodings share content
  and some share crop observations. Earlier results were known.
  This retrospective study cannot establish release quality or set a
  review threshold.
