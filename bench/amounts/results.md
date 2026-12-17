# Printed amounts on 1,584 new synthetic pairs

The [design and scorer](README.md) were frozen at `c8309ee` and the
[comparison](../../docs/amounts.md) at `f5d6da6`. Both runs used an
export of `5993b90`. These pages were separate from the development
examples and the six-page demonstration. No settings were selected
using this study. Each installation made **3,168 local calls** to
`review_page`. Each pair has the same ink and positions, one correct
transcript and one changed transcript. No OCR model ran.

## What the checker distinguished

On the 1,152 clear pairs in the reference build, the checker matched
**647 correct readings** and proposed the **exact printed spelling**
when those same readings were changed. It could not decide on either
reading of the other **505 pairs**. All 1,152 changes received linked
warnings enclosing the entire assigned value, including any separate
currency word.

| Clear pairs | Reference, Pillow 13 | System, Pillow 10 |
| --- | ---: | ---: |
| Exact suggestion on change and agreement on correct reading | 647 (56.16%) | 650 (56.42%) |
| Inconclusive on both readings | 505 (43.84%) | 502 (43.58%) |
| Wrong suggestions on either reading | 0 | 0 |
| Agreement with changed text | 0 | 0 |
| Disagreement between two decisive readings of the same ink | 0 | 0 |
| Changed values with a full linked amount warning | 1,152 | 1,152 |
| Changed values newly covered in full by amount warnings | 1,122 | 1,122 |
| Correct values sent for inspection | 505 | 502 |

The 30 remaining changed values already had geometric coverage through
another issue in the same opt-in result. The reference run included
17 changed digits and 13 changes of script in this category.
No clear target was missing,
invalid or unassigned. No call failed, returned a malformed result or
had a broken amount link across any group on either installation.

**Review effort matters.** In the reference build the checker requested
inspection on 505 of 1,152 correct readings. An independent count found
247 ambiguous matches, 225 segmentation problems and 33 geometry
problems among those 505. The corresponding system counts were 248,
220 and 34. A full warning can simply mean that the method
declined to read the amount. There were no automatic corrections.

## Breakdown of the 1,152 clear pairs

A success below requires an agreement without an amount warning on the
correct arm and an exact, linked suggestion on the changed arm.
Subtract successes from pairs to count inconclusive results. Each
breakdown covers the same set of pairs.

| Input | Pairs | Reference successes | System successes |
| --- | ---: | ---: | ---: |
| Lossless grey | 576 | 485 | 485 |
| JPEG quality 78 | 576 | 162 | 165 |
| ASCII | 384 | 212 | 212 |
| Bangla | 384 | 221 | 224 |
| Alternating scripts | 384 | 214 | 214 |
| Fixed zone | 384 | 221 | 223 |
| Label on same line | 384 | 217 | 218 |
| Ruled cell | 384 | 209 | 209 |
| Amount | 576 | 330 | 328 |
| Number | 576 | 317 | 322 |

The largest gap was between the capture groups. Of 576 correct JPEG
readings, **414** went to review in the reference build, compared
with **91** of 576 lossless readings. The groups contain different
values. This comparison cannot isolate the effect of JPEG on a
particular number. The two installations repeat the design and must
be reported separately. A net difference of three successes does
not mean only three cases changed.

| Controlled change | Pairs | Reference successes | System successes |
| --- | ---: | ---: | ---: |
| Replace one digit | 144 | 79 | 79 |
| Switch one digit's script | 144 | 83 | 84 |
| Insert a digit | 144 | 87 | 87 |
| Delete a digit | 144 | 92 | 92 |
| Remove a sign | 144 | 70 | 71 |
| Remove a decimal point | 144 | 80 | 81 |
| Remove grouping commas | 144 | 70 | 70 |
| Remove a leading zero | 144 | 86 | 86 |

The aggregate CLI also reports font, size, currency, sign and grouping.
It preserves the full denominators for all 46 groups.

## Unsupported and damaged controls

The 432 control pairs have **no decisive comparisons**. The following
counts apply to each arm separately on each installation.

| Condition | Pairs | Inconclusive with full linked warning | No observed value for comparison | Fully covered by all issues combined |
| --- | ---: | ---: | ---: | ---: |
| Currency attached | 72 | 72 | 0 | 72 |
| Detached sign | 72 | 0 | 72 | 72 |
| Split number | 72 | 0 | 72 | 72 |
| Faint number | 72 | 0 | 72 | 72 |
| Occlusion | 72 | 72 | 0 | 72 |
| Unassigned stroke | 72 | 0 | 72 | 72 |

All 432 correct controls also required inspection. For 288, extraction
withheld a conversion and the amount comparator made no claim. Those
cases have no linked amount warning. Other observations covered the
supplied positions. In 38 of 72 stroke controls the mark preceded
a distinct currency prefix. In the 24 labelled stroke controls the
mark itself was outside the assigned envelope. Full coverage here
refers only to supplied value words. In 16 split controls the sign
was on the second token. These are form-level tests of refusal behaviour.

## Reproducibility and limits

Use the [two input pins and commands](README.md#reproduce-the-input).
The aggregate JSON including its final newline has these SHA-256 digests.

| Installation | SHA-256 |
| --- | --- |
| Reference | `325a4207dbe54a1000304154782b462db4f54a05bc6954c109f7b97fccf4e9b6` |
| System | `b0682c561a3026fc152481603f214956ca1b867f47e771b508dc4f5106058acf` |

The study supplies word positions. Known fonts, flat forms and one
controlled change per observation make this a narrow comparison.
It measures neither word detection nor how frequently a real OCR system
would be wrong. These counts do not establish an acceptance threshold.

The scorer checks the returned structure against each call. Fixed page
and copy IDs cannot distinguish a substituted reply with identical
positions and links. A rectangle from another issue can count toward
combined coverage even if its issue code is invalid. Only the expected
amount issue, owner, ordered references and exact area earn link credit.
The independent audit checked the actual responses directly. See the
[review record](../../docs/plan-15.md).
