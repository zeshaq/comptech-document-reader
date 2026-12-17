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

## Implementation and independent reviews

### 1. Amount comparison

Codex reviewed `3510767` using new printed controls outside the panel.
It reproduced false agreement with an omitted faint minus and a narrow
fragment at a crop edge. At `ba950a3`, checking pale clusters, the
actual ink next to a fringe and a wider margin resolved those examples.
The reviewer also found distinct dashes resembling minus signs and
showed that short OCR tokens could generate longer suggestions than
the page character budget. Revision `f5d6da6` vetoed distinct dashes
and charged the longer spelling.

The independent recheck passed all 20 focused tests with each image
installation and 13 without site packages, with seven optional skips.
On 560 invented clean controls, 516 were exact and 44 inconclusive
with no wrong readings. Additional checks included 3,600 individual
glyphs, 1,920 punctuation cases, 192 JPEG controls, 18 stale inputs,
20 cancellations and simultaneous cold-cache runs. Eight distinct
dash confusions were resolved. Some hyphens are pixel-identical.
Five modifier minus signs also resembled a hyphen-minus. Very pale
or distant signs can escape a bounded crop. In the independent quality
75 JPEG comparison exact results fell from 43 to 31 of 48 after the
faint-mark guard. Keep these [limits](amounts.md#what-the-pixels-can-support)
visible. The method was frozen before the paired study.

### 2. Linked warnings and bilingual review

An independent review of `5993b90` reproduced all four local trial
variants, both original coordinate systems, the per-word scores and
the 22 comparison links. All 21 focused tests passed without site
packages. It rejected 132 malformed evidence changes. The opt-in
warning for the receipt brought complete coverage from 7/8 to 8/8,
holding one additional incorrect word and no further correct words.
The [example](amounts.md#try-the-bilingual-example) shows all counts.

The first browser review found that the WebKit test omitted the clean
default and that both languages needed to explain partial coverage.
At `6255654` both browser tests check the variant's own counts. The
reviewer reproduced the clean default at 320 × 568, rejected inconsistent
counts and confirmed the text in both languages. Thirteen focused UI
tests passed. A separate review of the [guides](review-ui.md) at
`28ec6e8` checked 136 links and 28 fragments. The guide now distinguishes
the one new warning from combined coverage and the clickable image
from its text link.

### 3. Independent amount challenge

Codex reviewed `c8309ee` with stand-ins only, before the comparison.
It reproduced both input digests and all 46 groups across the eight
possible outcomes. It checked 75 malformed evidence and geometry cases
and nine paired controls on each build. The synthetic page identifier
is fixed. A purely structural check cannot detect substituted readings
with identical owner geometry. A valid rectangle can earn geometric
coverage without a valid amount link. Report both measures separately.

An independent counter then evaluated the frozen export at `5993b90`
without the scoring module. It reproduced 1,584 distinct rasters,
2,587 magnitudes, all 3,168 calls, expected issue links, immutable inputs
and all 2,392 counters in 46 groups on each installation. Nine focused
tests passed on both. Eight passed with one skip under `-S`.
The [report](../bench/amounts/results.md) records 647/1,152 decisive
pairs on the reference installation and 650/1,152 on the system build.
The 432 control pairs stay separate. No settings were selected from
these outcomes.

### 4. Archived warning areas

At `9940267`, independent review rebuilt the anonymous warning plan
before opening the ledger. It matched the saved decision and result
digests in both image environments. All six new tests and the full
45-test pilot group passed in both. Without site packages the pilot
group passed 44 with one skip. An independent integer-geometry and
text recount confirmed every count, per-format difference and
distinct-source result. Edge contact alone never holds a word.
The [comparison](../bench/pilot/contexts.md) reports 3, 10, 3 and 11
completely covered errors for the four rules with 0, 20, 40 and 160
correct words held, respectively.

An independent review of both reports at `7869267` and `28ec6e8`
matched all four CLI outputs, checked 159 relative links and 29 section
anchors, and clarified the distinction between notices and renderings.

## Verification on the lab machine

The complete suite at `5993b90` collected 424 tests in each environment.
The alternate installation skipped one older image regeneration test
pinned to the primary build. The minimal run omitted optional image
and other dependency checks.

| Environment | Passed | Skipped | Seconds |
| --- | ---: | ---: | ---: |
| System Python, Pillow 10.2.0 | 424 | 0 | 97.581 |
| Benchmark Python, Pillow 13.0.0 | 423 | 1 | 80.429 |
| System Python with `-S` | 346 | 78 | 29.302 |

At the browser fix, Chromium and WebKitGTK passed the four variants
at four and three viewport sizes respectively. Per size the default
had 1,576 selections, the opt-in example 1,580 and either clean control
1,548. Each checked pack compared 88 crops against the source pixels
per size, with both languages and both frames. All 1,232 comparisons
matched. Separate controls detected two deliberate three-pixel shifts.
The WebKit offscreen window emitted GDK warnings. Physical devices,
native WebKit keystrokes and screen-reader speech remain untested.

Eight fresh exports covered all four trial variants in both image
installations. There were 48 distinct call IDs and 48 distinct
receipts. File modes, 48 payload hashes, eight complete re-scores
with pinned revisions and all 16 incorrect-pin refusals passed.
Every HTML file reproduced byte for byte from its own review JSON.
All word, line, warning, field and grid regions were recut and compared
after accounting for contrast and JPEG rotation. The default and clean
roster, run, report and structure files matched the earlier system
exports byte for byte. The alternative renderer gave the same scores,
events and structure on a different raster digest.

The [local example](amounts.md) is opt-in. No product rule, live
endpoint, approval, model, training data or archived decision changed.
