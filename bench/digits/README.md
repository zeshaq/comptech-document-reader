# Comparing ink with printed identifiers

Use only the invented controls in this directory and the pinned synthetic
study below. The Reader never reads these files. All comparisons are
local. No recognizer runs in these commands.

## Development controls

Run from the Reader root on the lab machine with the installed Pillow,
FreeType and Noto fonts. The stress command also uses the installed
DejaVu fonts. The format command uses the Reader document decoders.

```sh
python3 -B -m bench.digits.development
python3 -B -m bench.digits.development --stress
python3 -B -m bench.digits.development --formats
```

The harness supplies the word location and original spelling. For every
other sample, if numeric, it changes the first character of the supplied
reading. Thus `right` counts a correct shape match with either the
original or a changed reading. Every other category besides `wrong`
means no conclusion. A digit suggestion on a genuine letter is wrong.
These are development data used to choose the method.

## Frozen retrospective replay

Use the staged Reader format study and the corresponding original
`syllable-27` observations from Bengali AI's `9ac2477` report. The sample
design, font families, aggregate results and broad error patterns were
known before the method was frozen. Keep both directories private and
unchanged. This optional command prints only totals and digests.

```sh
python3 -B -m bench.digits.replay "$STAGE" "$RUN"
```

1. Check the exact stage lock, observer summary, manifest and observation
   hashes, then all 336 unique input digests and dimensions. A mismatch
   or unavailable comparison tools stop the replay. The frozen primary
   runtime is Python 3.12 with Pillow 10.2.0 and FreeType 2.13.2. Repeat
   on Pillow 13.0.0 with FreeType 2.14.3 as a portability check.
2. Use only the crop pixels and ordered OCR word texts and boxes in
   each check. Join the words with spaces because the saved observer
   supplied no separate line transcription. Use no scores, source,
   labels, format, pairing or page order. Hash every decision before
   opening the separately pinned page ledger.
3. Expand the crops to their 768 occurrences. Validate cumulative
   page budgets. Lift each word by the band's vertical offset to the
   upright raster. These specific pages have no additional preparation
   turn. The references use that same grid. Applying a common EXIF
   rotation to both would leave overlap unchanged.
4. Match words only by a unique partner in **both** directions at
   intersection over union of at least 0.5. Count missing, duplicate or
   ambiguous positions as misses and unmatched predictions as extras.
   Include every reference, even if all its digits became letters.
   Count suggestions on nonnumeric controls or extras separately.
5. A numeric reference is a complete word of ASCII or Bengali digits.
   Count any other word with embedded digits separately. Compare the
   complete string and its decimal characters, preserving leading
   zeroes. Count script changes by position even in mixed words.
   Record length, non-digit or missing, value, script and combined errors
   separately. Count leading-zero words with fewer initial zeroes.
6. Count agreement, disagreement, inconclusive, unselected and missing
   outcomes. Measure useful suggestions, regressions, changes from
   wrong to a different wrong string, false agreements and unresolved
   errors. Report repeated occurrences, distinct reference strings
   and source pages. Distinct error sets can overlap across formats.
7. Compare the raw result with a hypothetical copy taking **every**
   suggestion. All other predictions stay unchanged. Exact pages
   require every word, location and order with no extras. The Reader
   never applies that substitution. No outcome authorizes editing a
   reading, enabling a model or selecting a new method on these data.
