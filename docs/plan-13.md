# From printed page to review

Start from `ba55006`. Exercise four Reader priorities together on new,
invented Bangla and English bank forms, invoices, receipts and statements.
An operator should be able to select a value and follow the evidence
back to the right place on the right page. Keep the application stateless.
Use the existing scripted loopback routes. No customer documents, hosted
models, credentials, training, threshold fitting, changes to the signed
protocol or changes to caller policies. Keep the earlier viewers,
experiments and reserved test sets intact.

## 1. Measure complete readings

Build a reproducible offline evaluator with separate reference and
observed files and an independent reference digest. Join by page
identity and source digest. Pin the run revision. Check the supplied
boxes or convex polygons on the original, including line membership
and order. Match one to one by geometry alone at intersection over
union ≥ 0.5, maximizing count then total overlap with deterministic
ties. Score the actual spelling in NFC with case, punctuation and
digit script intact. Keep missing pages, failed responses, rejected
evidence, reviews, extra words and extra pages visible in the accounting.
Separate raw readings and automatically delivered results. Report
word precision and recall, line and page exactness, and counts by
language, layout and format. Test ambiguous matching, repeated text,
bad shapes, mixed versions, empty inputs, resource limits and a roster
of at least 500 synthetic pages.

The pilot targets in Bengali AI `511e3a7` are proposals. The suggested
99% positioned words, 95% complete pages and zero silent numeric errors
on at least 500 new pages need agreement and independent release data.
The demonstration measures the evaluation pipeline. No fixture
performance here qualifies a real recognizer.

## 2. Find numeric errors and show uncertainty

Use labelled numeric fields in the evaluator to identify missing,
unexpected, split, merged, misplaced and changed readings. Check
scripts, signs, decimal marks, punctuation and initial zeroes.
Record whether a caller-visible warning or failure covers the affected
location. Keep partial matches and fragments out of complete-field
credit. An error can be silent even when the score is high.

Separately inspect only completed Reader evidence, structured regions,
declared form settings and the existing visual checks to generate
local observations. No answer keys enter this path. Link observations
to the actual boxes and words. Preserve unresolved cases, empty cells,
ambiguities and conflicting lines. Never replace text, transfer scores
or infer agreement from missing evidence. Test swaps, two codes on
one line, displaced values, plausible wrong readings and unmarked misses.
The caller decides what to review, release or block.

## 3. Review a document

Generate one self-contained local HTML file with bilingual controls.
Navigate documents and pages, inspect original and reading-copy pixels,
zoom and select words in either direction. Link extracted fields, table
cells and numeric observations to their own positions. Display unmodified
OCR, normalized values, raw word scores, known limitations and separate
suggestions. Distinguish a cell outline from an observed word box.
Use explicitly synthetic examples only. Keep reference answers out of
the viewer. Exercise keyboard, touch, narrow layouts, language changes,
selection after navigation and content safety offline.

## 4. Extract fields and tables

Provide a local Python interface for validated positioned readings and
their pixels. Support fixed rectangles, label-based extraction and
detection of clear ruled grids. Include names, addresses, identifiers,
dates, amounts, multiple tables, row and column spans and empty cells.
Keep the reading order, source references, individual scores and raw
characters alongside any derived value. Preserve leading zeroes in
identifiers. Check Bengali and ASCII digits, separated amounts, valid
local grouping, taka and dates. Withhold unreliable conversions and
assignments. Reject stale grids, conflicting evidence or malformed
layouts safely. Exercise split words, touching edges, irregular grids,
unmatched labels, image limits, cancellation and table structure
independently of recognition.

## Connect and verify

Use Python standard-library code for core processing where feasible.
Use the lab's existing optional image and PDF tools to render invented
material. Demonstrate both caller identities, PNG, JPEG, PDF and
multi-page TIFF, with original-coordinate evidence after rotation.
Bind call and correlation IDs, page, accepted document, model and copy
versions, receipt and usage. Give the evaluator the output from these
reads. Export only explicit synthetic examples and aggregate reports on
request. Keep processing in memory and reject overwrites. Reconcile
field and table output with independent layouts. Include fresh
faults and failing calls to test silence, missing data and attribution.
Keep lab diagnostics separate from the public API, storage and quality
decisions that belong to the products.

An independent Codex reviewer checks this plan and each completed
step. Record revisions, findings, fixes and tests here. Run the full
regression suite with the primary and alternate image installations
and without site packages.

## Plan review

Three independent Codex checks of `12fd5a0` found no blockers. Each
reviewer looked at another part of the plan before implementing their own.

- On a selected second page with EXIF 6, a raster box [4,2,12,6] mapped to
  stored [2,3,6,11]. Four probes showed that the existing digit-token check
  alone skips detached signs and punctuation. Check complete sequences as
  well as the individual words.
- All 36 rectangle probes over four turns, three rises and three areas
  passed. A two-by-two example with overlaps 9/11, 7/13, 7/13 and 3/17
  loses a valid match under greedy assignment. Keep maximum cardinality,
  page identity on shared inputs and independent grid checks.
- Fifteen existing tests and 3,360 orientation probes passed. Map each
  field and cell independently. Enforce one cell per grid position,
  page-scoped IDs, visible empties and explicit ambiguity. Scope warning
  coverage to the affected evidence. Keep unsuccessful reads in the
  evaluation even when there is nothing to inspect in the viewer.

## Independent implementation reviews

Codex reviewers checked the finished work in separate exports. The
[trial guide](review-trial.md) gives the commands, worked examples
and scores. The [follow-up review](plan-14.md) records the transcript,
grid, archived recognition and second browser checks.

### 1. Positioned accuracy and numeric accounting

At `523311f` the reviewer ran 22 tests, 2,000 polygon comparisons,
300 assignment problems, 768 swaps and ordering cases, 256 omissions,
15 merges and additional CLI, membership and duplicate checks. An
inserted mark could escape the coverage check. A disputed prefix or a
surplus number without a word box could also leave a field credited
or appear fully covered. The correction at `67d568a` requires all
affected positions, including the line for unlocated changes. The
recheck passed 25 tests, 76 coverage probes and 384 swap and warning
checks.

The implementation checks also compared 5,000 small assignments with
exhaustive search. A synthetic run counted 475 exact pages, 15 timeouts
and 10 missing pages out of 500. A separate 500-page run covered 100,000
numeric fields across 250 documents with 1,000 document resamples.
These tests establish accounting behaviour only.

### 2 and 4. Observations, extraction and conversions

An independent review of `de06c17` and `00b1e4a` ran 17 extraction
and eight observation tests without site packages. Further checks
covered 2,000 fixed selections, 400 grids with 4,837 cells, 15,246
dates, 1,536 amounts, 100 invalid cases and 139 cancellation probes.
Of the cells, 1,743 were empty, 1,614 had word evidence and 1,480
had missing readings.

The review found shared mutable boxes, overly broad duplicate-label
warnings, an unlinked fused label and split claims with a wrong total
length. It also exposed inserted transcript words, an unexpected
inline label, a broken grid junction, double assignment to a field
and a cell, and slow cancellation on dense pages.

- At `4bce161`, all 20 extraction and 12 observation tests passed.
  Additional checks included 36 shared assignments, four crossings,
  29 broken junctions, 25 length cases, six fused labels and two sets
  of cancellation checks with 51 and 96 cases. The dense 1,952-word
  probe fell from 3.36 seconds to about 66 milliseconds on this host.
- A remaining clock and ratio exception accepted `Alt1:123`.
  Revision `3dc0aed` restricted it to numeric parts. The 20 extraction
  tests and a later independent 72-case check passed.
- The implementation also checked the 219 three-by-three partitions
  with every division visible at each of four line thicknesses. An
  entirely erased divider can still resemble an intentional span.

### 3. Bilingual document review

At `4523469`, five tests and 6,304 browser placements passed. Five
more viewport checks reached all 600 sampled value centres but only
14 of 16 issue centres. Two overlapping issue markers could activate
the wrong item. The pack could also point to a different existing
word or field. Revision `b4d2cd5` validates linked occurrences and
chooses the nearest issue centre for overlapping hits. The recheck
passed six tests, rejected 12 stale or inconsistent records and
passed 6,304 placements and 80 mouse and touch selections across
both languages and frames.

### Connected trial

At `2667a63`, independent checks covered eight tests, 18 calls and
receipts, 17 file checks, 18,972,800 pixels, 829 reference positions,
789 displayed regions, 182 word links, 136 conversions and 256
warning subsets. The review identified gaps in checking failed-call
receipts, grid types, normalized values and exact assignments.
Unlocated line warnings could look alike. A failed multi-file write
could leave a partial export.

At `284f2ed`, 11 tests and 53 additional checks passed. The reviewer
rejected 14 malformed failures and ten malformed successes, confirmed
that eight altered assignments lost exact credit and rejected three
duplicates. Two unlocated issues kept their line numbers. Eight
injected write failures and eight competing writers left no partial
output or overwritten files.

The full suite at this stage ran 341 tests. All passed on the primary
installation. The alternate image installation skipped one exact
regeneration test and Python without site packages skipped 67 tests.
All remaining cases passed. The later checks are recorded in
[plan 14](plan-14.md).
