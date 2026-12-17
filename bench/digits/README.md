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

## What the comparison found

The method and scorer were committed at `cae6c93`. A later cache
synchronization change at `cea1a8c` reproduced the exact decisions.
Both installed Pillow versions and the independent primary-runtime
review produced SHA-256
`9107e90f2a1104c3b4e86294de9e20531b0c7c133ef40b79d107ac8ed2c4b846`.

| Format | Exact OCR numbers | Agreements | Exact suggestions | Inconclusive | Exact numbers if all suggestions were used | Exact pages before → after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PNG | 93/96 | 93 | 3 | 0 | 96/96 | 29 → 32 |
| Scan PDF | 94/96 | 64 | 1 | 31 | 95/96 | 30 → 31 |
| JPEG | 93/96 | 83 | 3 | 10 | 96/96 | 29 → 32 |
| TIFF | 93/96 | 93 | 3 | 0 | 96/96 | 29 → 32 |
| All occurrences | 373/384 | 333 | 10 | 41 | 383/384 | 117 → 127 |

Each format has 32 pages. The 128 renderings share 32 source pages and
48 distinct numeric strings. All 2,688 words matched one location each.
The 11 errors involved three distinct strings. Each had a useful
alternative on at least one rendering. **One PDF error remained among
the 41 inconclusive checks.** The other 40 inconclusive readings were
correct. All 333 numeric agreements matched the reference. There were
no changes from correct to incorrect numbers, wrong-to-wrong suggestions
or suggestions on the 2,304 other words. No words were missed or extra.
Exact words under hypothetical substitution would rise from 2,677 to
2,687. The original OCR, scores and ledgers were left untouched.

All 11 errors involved mixed, leading-zero identifiers. Eight changed
both value and script. Three included a non-digit. Taking every suggestion
would change mixed exactness from 21/32 to 31/32 and leading-zero string
exactness from 245/256 to 255/256. The remaining error affects both value
and script. This measures a possible review aid on correlated invented
inputs. It cannot establish a production error rate.

### Separate independent controls

A reviewer sealed 52 images including 21 JPEG conversions before the
method was committed. The 102 comparisons include multiple readings
of the same image. They used the declared bounds and the exact frozen
comparison in a clean archive. Inputs remained unchanged. A reverse-order
run in a fresh process reproduced every result.

| Condition | Agreement or suggestion | Incorrect readings with exact suggestions |
| --- | ---: | ---: |
| Clear | 22/24 | 10/12 |
| Lossy | 12/16 | 6/8 |
| Other fonts | 0/16 | 0/8 |
| Damaged | 2/16 | 1/8 |
| Numeric cases | 36/72 | 17/36 |
| Other, blank and letter controls | 0/30 | — |

The 19 agreements and 17 suggestions were exact. There were no false
agreements or unsafe suggestions on controls. Of 63 inconclusive cases,
36 were numeric and 27 were controls. Three letter-only controls had
no digit to select. Hypothetical exact numeric matches would rise from
36 to 53 of 72 and exact decimal values from 52 to 59. Suggestions
helped 10/16 script errors, 4/9 value errors, 3/8 letter substitutions
and 0/3 length errors. Both omitted initial-zero cases remained wrong.

### Development results

With Pillow 10.2.0 the 3,040 initial controls gave 1,553/1,632 clear
and 119/192 smaller exact matches and no suggestion for 1,216 genuine
letter cases. Among the 5,456 stress controls, 81 had a match and all
3,152 letter cases were withheld. Early comparisons misread a letter
as zero in five DejaVu cases and one 8 as Bengali ৪. Adding the whole
word fit requirement removed those six false suggestions on these
development data. The native-size comparison recovered many softened PDF
edges. Of the same 400 invented numbers rendered four ways, the final
method matched 397 PNG, 381 PDF, 398 JPEG and 397 TIFF samples. All
other decisions were inconclusive. The controls do not justify new
acceptance thresholds. The [review record](../../docs/plan-8.md)
documents independent checks and the [caller guide](../../docs/digits.md)
explains the response.
