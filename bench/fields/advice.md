# When every fragment agrees

**A visual match on every piece cannot confirm a whole number.** In
each of the three mixed-trained runs, the standard observer split 1,064
single values. On 380 of those fields, the shape check agreed with
every returned piece. Those 380 still failed the one-word requirement.
No fragments were joined or given whole-field credit.

This is a secondary [predeclared replay](../../docs/plan-11.md) on the
[same 256 values and controls](README.md). Each of the ten checkpoints
processed each crop on both paths. The tables show the primary image
environment. Repeated readings share images, values and model history.
Use these counts to understand the check's limits, without treating
them as independent population samples.

## Where the comparison helped

The [shape check](../../docs/digits.md) compares separate printed glyphs
without using the recognition score. It can suggest same-length digits
or leave a word unresolved. A useful suggestion matches the **exact
reference spelling** when the located OCR word was wrong. An additional
decimal gain requires that the original digit values were wrong.
The comparison changed no observation.

Help counts are divided by the number of wrong, located whole words
in the indicated subset. Single-script and alternating refer to the
printed digits. A high error is a wrong reading with a raw CTC
probability of at least 0.99. A dash means there were no errors in
that subset. Groups helped counts distinct base values out of 256
with at least one useful suggestion in their 16 versions.

### Standard path

Of 4,096 single values per model, 3,032 had a positioned whole word.
The 1,064 split cases are counted [separately](#split-fields).
All 3,032 words received a comparison, including 1,115 whose references
consisted entirely of digits.

| Run | Agree | Exact suggestion | Inconclusive | Help / single-script errors | Help / alternating errors | Decimal gains | Help / high errors | Groups helped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 708 | 378 | 1,946 | 0/28 | 378/1,037 | 246 | 99/297 | 84 |
| Replay 1217 | 716 | 361 | 1,955 | 0/18 | 361/971 | 257 | 113/349 | 82 |
| Replay 1218 | 715 | 363 | 1,954 | 0/37 | 363/1,039 | 252 | 121/340 | 80 |
| Replay 1219 | 713 | 367 | 1,952 | 0/23 | 367/1,024 | 257 | 105/332 | 84 |
| Homogeneous 1217 | 700 | 387 | 1,945 | 0/7 | 387/1,043 | 249 | 164/506 | 85 |
| Homogeneous 1218 | 705 | 374 | 1,953 | 0/3 | 374/1,010 | 274 | 124/421 | 81 |
| Homogeneous 1219 | 691 | 395 | 1,946 | 0/12 | 395/1,051 | 271 | 151/469 | 84 |
| Mixed 1217 | 1,088 | 0 | 1,944 | — | 0/4 | 0 | — | 0 |
| Mixed 1218 | 1,088 | 0 | 1,944 | 0/4 | 0/4 | 0 | — | 0 |
| Mixed 1219 | 1,088 | 0 | 1,944 | 0/6 | 0/7 | 0 | — | 0 |

### Field path

All 4,096 values had one positioned word. Of these, 1,536 had a
digits-only reference. The mixed-trained runs had five, eight and
thirteen whole-field errors. The check supplied one exact alternative
among those 26 repeated observations. It addressed a single-script
error. See [the main results](README.md#whole-fields) for the role
of letters and punctuation.

| Run | Agree | Exact suggestion | Inconclusive | Help / single-script errors | Help / alternating errors | Decimal gains | Help / high errors | Groups helped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 989 | 506 | 2,601 | 0/30 | 506/1,367 | 326 | 138/401 | 84 |
| Replay 1217 | 997 | 486 | 2,613 | 0/18 | 486/1,289 | 341 | 165/482 | 84 |
| Replay 1218 | 999 | 488 | 2,609 | 0/37 | 488/1,357 | 334 | 166/468 | 84 |
| Replay 1219 | 994 | 496 | 2,606 | 0/23 | 496/1,337 | 340 | 153/460 | 86 |
| Homogeneous 1217 | 979 | 518 | 2,599 | 0/8 | 518/1,385 | 331 | 227/680 | 86 |
| Homogeneous 1218 | 985 | 504 | 2,607 | 0/3 | 504/1,332 | 359 | 184/575 | 84 |
| Homogeneous 1219 | 971 | 523 | 2,602 | 0/16 | 523/1,391 | 354 | 214/639 | 86 |
| Mixed 1217 | 1,497 | 1 | 2,598 | 1/1 | 0/4 | 1 | — | 1 |
| Mixed 1218 | 1,498 | 0 | 2,598 | 0/4 | 0/4 | 0 | — | 0 |
| Mixed 1219 | 1,498 | 0 | 2,598 | 0/6 | 0/7 | 0 | — | 0 |

### Errors and limits

Across the ten runs, the 2,625 standard and 3,522 field suggestions on
located whole words were all exact. Of those suggestions, 1,806 and
2,386 respectively would restore the correct decimal sequence.
Every standard suggestion and all but one field suggestion concerned
alternating digits. No suggestion was made on a complete formatted
reference. No complete located word was skipped by selection or limits.

There were no false agreements among 8,212 standard and 11,407 field
whole-word agreements. The high-score subsets had zero false agreements
among 7,892 and 10,947 respectively. The check offered an exact
alternative on 877 of 2,714 high errors on standard, and 1,247 of 3,705
on field. Of those alternatives, 727 and 1,011 would restore the correct
decimal sequence. Across both paths, including the high-score group,
there were no suggested changes from a correct to an incorrect word,
from a wrong word to a different wrong word, or from correct to
incorrect decimal digits on positioned whole fields. This evidence
is limited to these invented inputs and fonts.

## Split fields

The first three measurement columns count individual fragments. The
last three count fields out of 1,064 splits per run. Every fragment
must explicitly agree for a field to appear in the last column. An
unselected non-digit, an inconclusive comparison or even one omitted
check prevents that outcome. No score is inferred for the set.

| Run | Fragments | Agree | Suggest | Splits with suggestions | Splits with agreement | All fragments agree |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 3,846 | 2,479 | 214 | 193 | 923 | 257 |
| Replay 1217 | 3,846 | 2,511 | 176 | 162 | 933 | 271 |
| Replay 1218 | 3,846 | 2,486 | 195 | 178 | 925 | 261 |
| Replay 1219 | 3,846 | 2,503 | 184 | 169 | 931 | 267 |
| Homogeneous 1217 | 3,846 | 2,484 | 201 | 185 | 926 | 260 |
| Homogeneous 1218 | 3,846 | 2,495 | 197 | 181 | 929 | 262 |
| Homogeneous 1219 | 3,846 | 2,482 | 202 | 185 | 926 | 256 |
| Mixed 1217 | 3,846 | 2,693 | 0 | 0 | 970 | 380 |
| Mixed 1218 | 3,846 | 2,693 | 0 | 0 | 970 | 380 |
| Mixed 1219 | 3,846 | 2,693 | 0 | 0 | 970 | 380 |

Of the 10,640 repeated split observations, 9,403 had at least one
agreement and 2,974 had agreement on every piece. The comparison
suggested 1,369 changes on fragments in 1,253 split observations.
We have a reference for the complete word, so these suggestions
receive no correctness credit.

## Wrong rectangles and blanks

- Each standard run located both codes on all 128 two-code controls.
  All 256 words were exact and agreed with the shape check. All 128
  pairs had two agreements. There were no helpful or harmful changes,
  no misplaced pairs, omissions, extra words or merges.
- Each field run merged all 128 pairs. Across 1,280 repeated merges,
  1,268 checks were inconclusive. Twelve words had no digit to select.
  No merge received an agreement or a suggestion. The shape check
  cannot separate these readings or retrieve a missed field.
- Both paths returned no words on any of the 128 unfilled controls
  per run. An absent comparison is not evidence that a field is blank.

For a product, show each comparison beside its source word. Keep
multiple boxes separate and expose missing evidence. The [screen
handoff](../../docs/ui-handoff.md#reviewing-a-printed-number) includes
cases with high scores, script differences and ambiguous boundaries.

## Reproduce and compare environments

Use the [same private study directory and index](README.md#reproduce).
The only learned recognition used here comes from the already frozen
predictions. Reader `5152e3b96877e7e81e534891d9e5307b8d5aac4a`
binds the ordered run names, input and run digests, image identities
and ordered comparison results before opening the references.

```sh
INDEX=22f14ecc7161c1c716bce0052bae7336e86bc351cd114416de9d4943b4be53fd
python3 -B -m bench.fields.advice "$LAB" "$INDEX"
.benchmark-env/bin/python -B -m bench.fields.advice "$LAB" "$INDEX"
```

Each crop supplies one synthetic line assembled from the observer's
words, separated by spaces. No independently read line was available,
so the replay cannot measure conflicts between word and line transcripts.
One crop per comparison also leaves whole-page time and resource limits
untested. Only identical ordered texts and boxes within one image share
a comparison. This yielded 8,586 distinct inputs across 87,040 records.

| Pillow | FreeType | Decision SHA-256 |
| --- | --- | --- |
| 10.2.0 | 2.13.2 | `0582cc2487820ad2c329c5e0732372f90b094e5198cb94cb859eb69a60afa489` |
| 13.0.0 | 2.14.3 | `e4949d44b5646b5e22792770a6f918dfee081d5e8c2d58a5fe06b6826ea8b0b4` |

An in-memory comparison of the ordered decisions from a second
`advice.freeze` run in each environment found **five differing crops**
and six distinct ordered comparison inputs. All differences involved
single-script fragments on the standard path. Across repeated runs,
30 agreements became ambiguous and 20 ambiguous comparisons became
agreements. Per run, the second environment had one fewer agreeing
fragment but one additional split with any agreement and one additional
split with every fragment agreeing. The changed states occurred on
different fields. No suggested text, whole-field outcome or control
decision changed. Record both library versions when comparing results.
