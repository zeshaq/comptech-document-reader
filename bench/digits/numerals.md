# What the visual check adds to ten frozen numeral runs

**Correct word boundaries are the largest remaining constraint on this
test.** Every checkpoint split the same 1,432 of 4,096 fields. None
omitted or misplaced a whole field. Of 1,355 located mixed-script
numbers, the three mixed-trained versions already read 1,340, 1,335 and
1,330 exactly. The shape check supplied no further exact alternative on
those mixed examples. It did supply four exact alternatives on
single-script examples in each run. The earlier models had many more
errors the check could help with.

These are matched observations on the same 512 groups, each with eight
renderings. The ten runs share the original boundary component and
most training history. Do not count them as 40,960 independently sampled
fields. The [registered follow-up](../../docs/plan-10.md) isolates the
role of a caller-supplied field rectangle.

## Whole-word results

The protocol, training and original measurement are in Bengali AI's
`results/PRINTED-NUMERALS.md` at `1d37c231`. The parent is `syllable-27`.
Replay continued training on older digit crops. Homogeneous training
used one digit script per number. Mixed training included script changes.
Each continuation has three seeds. **Mixed** in a result column means
the test script, independent of the training recipe.

All denominators include split fields. Each script subset has 2,048
examples. The location ceilings are 1,355 mixed and 1,309 single-script
words. The help column gives an exact alternative on a wrong **located**
word, divided by all such errors. Partial help receives no credit. No
suggestion was applied.

| Run | Mixed exact | Mixed help | Single-script exact | Single-script help | Complete word exact / 4,096 | Digit string exact | Decimal digits exact | Exact on 1,148 leading-zero cases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 952 | 138/403 | 1,270 | 0/39 | 2,222 | 2,276 | 2,475 | 573 |
| Replay 1217 | 1,007 | 117/348 | 1,273 | 0/36 | 2,280 | 2,326 | 2,504 | 592 |
| Replay 1218 | 967 | 130/388 | 1,274 | 0/35 | 2,241 | 2,288 | 2,474 | 582 |
| Replay 1219 | 973 | 133/382 | 1,268 | 0/41 | 2,241 | 2,288 | 2,473 | 579 |
| Homogeneous 1217 | 1,013 | 117/342 | 1,288 | 0/21 | 2,301 | 2,323 | 2,515 | 591 |
| Homogeneous 1218 | 1,020 | 113/335 | 1,291 | 0/18 | 2,311 | 2,327 | 2,511 | 597 |
| Homogeneous 1219 | 1,000 | 121/355 | 1,292 | 0/17 | 2,292 | 2,308 | 2,504 | 582 |
| Mixed 1217 | 1,340 | 0/15 | 1,291 | 4/18 | 2,631 | 2,642 | 2,642 | 705 |
| Mixed 1218 | 1,335 | 0/20 | 1,289 | 4/20 | 2,624 | 2,642 | 2,642 | 705 |
| Mixed 1219 | 1,330 | 0/25 | 1,285 | 4/24 | 2,615 | 2,638 | 2,638 | 705 |

The full word includes letters and punctuation. The digit string keeps
the original script and drops other characters. Decimal digits preserve
each value in order, including initial zeroes. Across the repeated runs
there were 881 exact alternatives, including 429 that resolved a decimal
value error. There were no regressions, wrong-to-different-wrong
alternatives, false agreements or suggestions on complete formatted
references. These controls cannot establish live accuracy.

## Limits and uncertainty

Of 1,536 digit-only references per run, just 989 were located. The other
1,675 located readings have formatted references and all were outside
the supported token syntax. Each run had 47 other inconclusive readings
on geometric grounds. Parent and Homogeneous 1218 each had two additional
segmentation failures. No located word was unselected or omitted by
the page budget.

| Run | Agreed | Suggested | Inconclusive | Raw score ≥ 0.99 | Wrong at ≥ 0.99 | Help at ≥ 0.99 | Separate suggestions on fragments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 802 | 138 | 1,724 | 2,218 | 216 | 87 | 74 |
| Replay 1217 | 825 | 117 | 1,722 | 2,273 | 187 | 78 | 66 |
| Replay 1218 | 812 | 130 | 1,722 | 2,253 | 196 | 76 | 72 |
| Replay 1219 | 809 | 133 | 1,722 | 2,246 | 187 | 75 | 71 |
| Homogeneous 1217 | 825 | 117 | 1,722 | 2,309 | 206 | 78 | 65 |
| Homogeneous 1218 | 827 | 113 | 1,724 | 2,293 | 183 | 73 | 69 |
| Homogeneous 1219 | 821 | 121 | 1,722 | 2,320 | 230 | 91 | 73 |
| Mixed 1217 | 938 | 4 | 1,722 | 2,553 | 2 | 2 | 0 |
| Mixed 1218 | 938 | 4 | 1,722 | 2,536 | 0 | 0 | 0 |
| Mixed 1219 | 938 | 4 | 1,722 | 2,537 | 0 | 0 | 0 |

The raw CTC sequence probability describes recognition on one crop. It
does not measure boundary correctness. Among the 23,538 repeated
located readings at or above 0.99, 1,407 were wrong and 560 received an
exact suggestion. No probability was assigned to suggestions.

## Where the splits occurred

Each run emitted 4,301 fragments on the same 1,432 split images. On
760 of these, one fragment alone covered at least half the true box by
intersection over union. Require **exactly one emitted word in total**.
The 490 fragment suggestions across runs received no whole-word credit
and were never reassembled. A fragment agreement cannot confirm a field.

| Font | Splits / 1,024 | Family | Splits / 512 | Family | Splits / 512 |
| --- | ---: | --- | ---: | --- | ---: |
| Sans regular | 128 | Plain | 178 | Grouped | 158 |
| Sans bold | 8 | Leading zero | 197 | Amount | 173 |
| Serif regular | 866 | Repeated | 172 | Date | 228 |
| Serif bold | 430 | Reference code | 173 | Time | 153 |

## Reproduce the aggregate check

See [plan 9](../../docs/plan-9.md) and [the frozen scorer](numerals.py)
at Reader `3f09fa1`. Run with the existing private study root only.
No weights, training files, model calls or GPUs are needed.

```sh
python3 -B -m bench.digits.numerals "$LAB"
```

The scorer verifies the model lock, original score file, test metadata,
ordered inputs, predictions, summary pins and common positions. It
reuses only exact duplicate word sequences and positions on the same
image. There were 4,881 distinct ordered inputs to the comparison.
The decision digest precedes reference comparison. The 15 original
endpoints agreed for all 15 scopes on all ten runs. The two Pillow
versions and an independent reviewer obtained SHA-256
`683d917fac9833e33138fc141ed77087fc10965093dfb0c7f0b775cf67769b3b`.
These are offline observations, with no model selection or Gateway grant.
