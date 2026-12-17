# Can a digit comparison be trusted on a fragment?

[Plan 10](plan-10.md) isolates field boundaries. Keep that study's
primary comparison unchanged. Before receiving predictions, record
this separate secondary question. How often can the [unchanged
printed-digit check](digits.md) help on each path, and how often might
agreement on an incomplete word mislead someone reading a field?

No model calls, changes to any method, training, new data, selection or
tuning. This is a Reader-only replay on the same repeated observations,
with no deployment or change to either interface.

## 1. Freeze the secondary audit

- Reuse the pinned input manifest and all twenty prediction files from
  the paired trial. Stop on failed integrity checks. Use only the image
  pixels, observed word texts and their boxes to run the exact
  [existing comparison](../bench/digits/numerals.py). Treat each crop
  as a page with one line. Join its words with spaces only for the line
  field required by the interface. The observer supplies no independent
  line transcript. Keep empty predictions. Reuse identical ordered
  word sequences and boxes only within one image.
- Freeze a digest of ordered decisions before reading reference text.
  Then verify the complete primary score, geometry and aggregate
  endpoints. Fail on missing comparison tools. Report aggregates only.
- On the 4,096 positive fields, use the existing whole-word scoring rule.
  Count exact suggestions, loss of a previously exact result, changes
  from one wrong string to another, false agreements, separate decimal
  sequence gains and harms, controls with formatting, and changes on
  wrong readings at raw probability ≥ 0.99. Keep both single-script
  and alternating subsets, and count distinct groups with help.
- In split cases count both individual agreements and suggestions.
  How many split fields have agreement on **every** fragment, including
  all non-digit fragments in the denominator? A field qualifies only
  if every word received explicit agreement. Never count it as an
  agreement on a whole field.
- For two-code controls separate a one-word merge from two located
  outputs, omissions, extras and other placement failures. Report
  agreements and suggestions on merged outputs and correct or harmful
  comparisons on both separately located words. Include empty-field
  controls. Give no single-field credit for any of these cases.
- Test the accounting with invented doubles before using the predictions.
  Record the revision and an independent Codex review of the plan,
  implementation and results.

## 2. Report the limits

Run the frozen audit on both pinned image environments. Compare digests
and report disagreements. Show all checkpoints and both paths, distinguish
repeated observations from unique values and keep control failures
visible. State what a product may infer from a single word, a split,
a merge or a missing check. Do not substitute the suggested text or
claim an accuracy gain from a hypothetical replacement.

## Plan review

An independent Codex reviewer checked `7eb44ff` with 18 passing tests,
15 passing and three optional skips under the standard library alone.
Eight invented two-code cases covered two correct placements, two
wrong placements, two merges, one omission and one extra-word case.
On one positioned pair a helpful and a harmful alternative occurred
together. Count each outcome by word and by field. Include the raw
score group for false agreements. Bind the decision digest to the run
index and ordered mode and checkpoint names. Use the new script labels
and defer the original scorer until after the digest. Count agreement
only on an explicit answer, never on an empty collection.

## Implementation review

At `31397b4` the independent reviewer reproduced a reporting gap.
Swapping a harmful change and an inconclusive comparison between
two invented wrong readings with raw probabilities 0.99 and 0.98
left the same totals. Report the high group separately for every
comparison status, both kinds of wrong suggestion and decimal
benefit and harm. Reconcile their subtotals. This changes accounting
only. Both image environments passed all 18 field tests after adding
the regression. The standard library passed 16 with two image skips.

Independent retest of `5152e3b` passed seven secondary tests with
and without site packages. A miniature replay of six invented crops
across twenty runs verified nine distinct comparison inputs, digest
order, reference separation, reordered run receipts and rejection of
changed prediction bytes. Reversing the declared pair order changed
the digest. Eight noncanonical records were rejected. The reviewer
checked 630 exact, decimal and high-score outcomes, 25 fragment and
25 located-pair combinations. The original scoring step in this check
used an invented stand-in. Real run verification remains separate.

## Step 2 results and review

The [aggregate report](../bench/fields/advice.md) separates the
ordinary and field paths, word comparisons and field structure. At
`5152e3b` the independent reviewer ran the pinned audit and verified
the 87,040 ordered records, 8,586 distinct comparison inputs and
decision digest before loading references. Their independent location,
script, decimal and exact counters reproduced all 2,941 reported
values in the primary environment. The SHA-256 of the full JSON on
standard output was
`19af73e5702f14843491e9820b4bc21b665a3f0479dee6100c0b7c4c82e0ef70`.
All 2,974 repeated split observations with unanimous agreement still
failed the complete field check.

An independent comparison of the two frozen environments at
`5152e3b` verified both decision digests. In 30 repeated fragment
decisions an agreement became inconclusive. In 20 it went the other
way. This affected five tiles and six distinct ordered inputs. No
alternative, whole-field decision or control result changed.

The documentation audit at `22d1667` checked both aggregate hashes,
220 measurements across 30 rows, six environment and digest entries
and 11 links. All matched. The report now makes explicit that a
useful suggestion matches the reference and corrects a previously
wrong reading. The entire suite at `ea39546` passed 259 tests with
the primary libraries, 258 with one exact-regeneration skip on
Pillow 13 and 204 with 55 optional skips without site packages.
