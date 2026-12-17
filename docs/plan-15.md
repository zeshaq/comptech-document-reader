# Check printed amounts and show the full review area

Start at Reader `8379c81`. The [six-page example](review-trial.md)
has an unmarked error in a formatted payment. The [format
replay](../bench/pilot/formats.md) also shows that a warning at a word
can miss part of the ink. Address both problems locally. Use invented
pages only. Preserve the original trial, the signed client, the HTTP
routes, the digit method and all frozen studies. No new model calls,
training, grants, credentials, product policies or deployments.

## 1. Compare the numeric token with its ink

Add an opt-in local `check_amounts=True` to
`reader.observations.review_page` after normal page and extraction
checks. Examine every observed amount or number in a field or table
cell. Compare its one numeric token on the reading copy. Keep separately
boxed currency words visible and outside the claim. Decline to compare
a currency sign attached to the number unless its ink can be accounted
for. Never join OCR words, infer missing characters from a sum or give
a suggestion the original score.

Read a bounded crop with the pinned local fonts independently of
OCR characters, scores, templates and answer keys. Preserve ASCII,
Bangla and mixed digits, leading zeroes, signs, comma groups and decimal
points. Require evidence for punctuation and separation. Treat
ambiguous shapes, bad or conflicting boundaries, unsupported text,
unavailable tools and exhausted budgets as unresolved. Keep cancellation
and repeated or concurrent runs safe. Test low contrast, unexpected
marks, short codes, signs and ambiguous punctuation.

Return an optional `amount_checks` record with `method` set to
`printed-amount-v1`, `page`, `copy_version` and ordered `items`.
An item has `field_id` or `cell_id` (the other null), zero-based
`line_index` and `word_index`, and a `status`. Only `differs` carries
a `candidate` string for that token. Only `inconclusive` carries a
`reason`. `agrees` applies to the visible numeric token alone. An
unobserved field or cell keeps the extraction's own evidence and
reasons. The existing digit checks and original readings stay intact.

## 2. Expose warnings in context

For a difference or an inconclusive comparison, link the complete
assigned field or cell and its original words. On this opt-in path,
also place a visual identifier discrepancy at the complete area
when a unique observed field or cell owns it. Keep weak or conflicting
assignments local. Never use reference positions for a review flag.
Distinguish partial coverage, full coverage and automatic delivery.
The caller decides whether to hold any value.

Add `--check-amounts` to the scripted six-page trial, leaving its
default unchanged. Compare both clean and faulty controls, including
the receipt in stored and upright orientations. Preserve all old
raw metrics and verify each new warning against its actual source
and occurrence. Report the cost in extra warnings on correct values.
Keep a difference separate from a request to inspect an unresolved
value.

Use the existing bilingual screen. Project `amount_method` on the
opted-in pack and `amount_check` on each observed number or amount,
omitting the two owner IDs in this nested item. Distinguish
`amount_difference` and `amount_unconfirmed` in Issues. Link the
field or cell, full review area, numeric token and visual comparison
in both directions. Help the reviewer inspect the actual ink. Keep
currency and decimal punctuation legible. Check stale references,
both languages, reading copy and original, narrow and wide viewports,
keyboard, touch, privacy and the original viewer.

## 3. Measure on new independent examples

Before applying the method, separately freeze a fresh synthetic
challenge set and its scoring. Compare correct OCR to controlled errors
on the same pixels. Exercise numeric signs, decimal and grouping
marks, mixed scripts, digit changes and length changes across
typography and capture conditions. Include table cells and fields.
Keep unsupported and damaged controls distinct. Measure exact
suggestions, wrong suggestions, false agreements, unconfirmed
cases, missing warnings and warnings on correct text. Report the
sample units and coverage, including all failures. No thresholds,
choices or adjustments based on this panel. Use independent controls
for development. The regular six-page example is a known development
case.

## 4. Compare review areas on the archived study

Keep the [previous replay](../bench/pilot/formats.md) and underlying
decisions frozen. In a new aggregate-only retrospective check, compare
the previously marked word boxes with the verified crop bands for
those same differences. Separately show what happens if inconclusive
numeric checks are included. Use only the original hash-pinned study,
including every duplicate occurrence. Predeclare all flags from
anonymous crop observations before reading the page ledger. Keep
verified placement and existing strict scoring unchanged. Report
complete warning coverage, the extra correct words withheld and
pages affected. No reference-derived enlargement, corrected spelling,
new predictions, archived data exports or live actions.

## Verification

Obtain independent Codex checks of this plan and each finished step.
Record revisions, findings and tests. Keep the new review and JSON
outside version control. Repeat the full regression suite with both
image installations and without site packages. Record review effort
as well as corrected coverage. This work cannot qualify a recognizer
or choose an acceptance threshold.

## Independent plan review

Three Codex reviewers checked `246e707`. No blocker emerged.

- Fourteen invented observations included eleven spellings and
  three label boundaries. Extra ink just beyond a labelled number
  can lie outside its envelope. Inspect a bounded margin for clipped
  marks. Retain ambiguous and unsupported readings as separate costs.
- Two reviews reproduced the case of a negative sign attached only
  to a separate currency word. For example, `−৳ ৫.০০` can normalize
  to `-5.00` while the number crop shows only `৫.০০`. Keep it
  inconclusive, along with attached currency and a numeric word
  containing internal spaces. A separate unsigned currency marker
  is allowed. Never claim to have verified the currency.
- In separate small controls and six pilot runs, a numeric word
  warning withheld the value without covering the whole field.
  Using the assigned area covered it. Whole bands also withheld
  correct neighbours. Count excess words, unique marked areas,
  reviewed pages and complete coverage separately. Deduplicate
  triggers for the same band within each occurrence.
