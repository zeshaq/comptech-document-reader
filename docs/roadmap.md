# Document Reader roadmap

This proposed sequence covers the [product scope](../CLAUDE.md#product-scope-by-feature).
Each feature appears once, at the milestone that can demonstrate the reader's
part. The [integration contract](integration.md#feature-allocation) gives the
handoff for all 30 reader features and 41 shared features. A shared feature
also needs a test in the calling product before that product can release it.

## Current priorities

| Work | Status | Next evidence |
| --- | --- | --- |
| 1. Printed reading | [Scan lab](plan-4.md), [colour PNG](plan-6.md), [PDF, JPEG and multi-page TIFF](formats.md) and [digit checks](digits.md) tested offline | [Compare Qwen and Tesseract](#qualify-the-models), [verify each word](#verify-each-word) and measure accuracy by format on unseen layouts |
| Reader interface | [Bilingual document review](review-ui.md) with page navigation, linked words, fields, cells and warnings. The [first viewer](ui.md) retains 16 separate examples. | Check accessibility on physical devices and test the [screen handoff](ui-handoff.md) in each product |
| Gateway | [Signed local trial](plan-5.md) and [dedicated budget check](#test-the-gateway-budget) with both scripted callers | Verify a private vision service, its true costs and a batching contract for long pages |
| 2. Caller integration | [Screen examples and acceptance cases](ui-handoff.md) prepared for both teams | Prove each caller's identity, access and record handling before enabling reads |
| 3. Extraction | [Fixed and labelled fields and ruled tables](extraction.md) and [printed amounts](amounts.md) work offline | Check new templates, damaged borders and unruled layouts. Evaluate field and cell confidence separately. |
| 4–7. Handwriting, identity, document packs and workflows | Planned | Build on measured positions and versioned caller contracts |
| 8. Evaluation | [Positioned words, transcripts and numeric errors](../bench/pilot/) with a [field and grid trial](review-trial.md) | Agree on a release protocol, reserve independent pages and measure a qualified model through the Gateway |

The UI work supports the milestones. It adds no product feature IDs.

## Early results

These studies measure different parts of printed reading. Live operation
still depends on the gateway and verified model evidence.

- **Feasibility trial.** The separate [direct Anthropic experiment](../trials/printed/)
  used three made-up pages. All ten words on the mixed page matched, yet
  none of their boxes reached 50% overlap with the reference, measured as
  intersection divided by union. The Bangla page had two incorrect words.
  Test location and text independently before relying on either. Keep the
  experiment outside the application and reserve new layouts for evaluation.
- **First engine build.** The [printed-page plan](plan-1.md) passed all
  nine groups of checks with a local simulated gateway. Scripted answers
  tested the exchange, including isolation, offline failure and cancellation.
- **Printed lines.** The [second lab build](plan-2.md) reads one crop per
  call and maps the boxes to the original. In a separate offline trial
  the printed base made zero scored errors on the [six synthetic pages](../bench/line_pages/)
  when given ordered line crops. It returned text only.
- **Word positions.** Following the [spacing experiment](word-spacing.md),
  the [opt-in scan method](../bench/scans/README.md) recovered all 432
  synthetic lines and uniquely paired 1,897 of 2,028 reference words.
  It preserved 587 of 648 labelled marks in the corresponding word
  regions. These are image measurements. Check real model readings and
  positions independently.
- **Document formats.** The [document lab](plan-7.md) renders text and
  scanned PDFs, corrects JPEG orientation and selects TIFF pages in
  order. It maps line and word evidence to source pixels. The
  [five-page comparison](formats.md) shows one small Bangla mark across
  three formats. This tests the renderer. The gateway replies in the
  transport tests are scripted.
- **Printed digits.** On a [frozen retrospective replay](../bench/digits/),
  the optional comparison suggested the correct alternative for 10 of
  11 numeric errors across 128 renderings of 32 invented pages. One
  error remained among 41 inconclusive checks. On separate controls it
  helped 17 of 36 errors. Keep the original OCR and score. All
  [ten frozen recognition runs](../bench/digits/numerals.md) split
  1,432 of 4,096 numbers in the earlier test.
- **Known fields.** On [4,096 fresh single-value crops](../bench/fields/),
  treating the whole rectangle as one value took the three mixed-trained
  runs from 3,019–3,028 exact to 4,083–4,091. It also merged **all 128**
  two-code controls. Keep ordinary line reading as the default.
  The [local caller example](digits.md#link-one-fixed-length-code)
  checks existing words against a declared area and length. Test how
  to detect shifted templates, unexpected entries and stray marks on
  new material before using an explicit field assumption.
- **Document review.** The [six-page trial](review-trial.md) exercises
  the printed routes and four local tools together. The correct script
  yielded all 25 fields and 49 cells. With deliberate faults, seven of
  eight numeric errors had a complete warning. One plausible amount
  escaped. The [optional local check](amounts.md) exposed that payment
  error without changing any reading. A [fresh paired test](../bench/amounts/results.md)
  yielded 647 exact suggestions on 1,152 altered values in the reference
  build. The other 505 needed inspection even with correct text.
  In a [matched test of 576 new sources](../bench/amounts/captures.md), JPEG
  compression at quality 78 increased warnings on correct readings
  from 85 to 426. Preserve original pixels when available.
  Evaluate workload and failures on fresh layouts and independent
  degraded captures before considering any acceptance rule.
- **Warning area.** The [archived comparison](../bench/pilot/formats.md)
  found 11 wrong numbers across 128 renderings of 32 invented notices.
  Replaying the same ten differences with [full line warnings](../bench/pilot/contexts.md)
  raised complete coverage from three to ten, holding 20 additional
  correct words. Including inconclusive lines covered all 11 and held
  160 correct words in total. Let each product weigh missed errors
  against review effort.

**Hosted application calls are blocked.** Every model used by the reader,
including custom models, must go through Comptech AI Gateway. The local
trial uses short-lived synthetic credentials and in-memory ledgers.
Before a live test, agree on identities and policy and repeat the isolation,
cancellation and accounting checks with the approved deployment and
durable records. Never fall back to a direct provider call.

## Risks that affect every milestone

- **Misleading scores.** Agree on minimum results for each operation with
  the caller before testing. Record sample counts, failed cases, settings
  and model versions. Leave an operation disabled if it misses its target.
  Never treat a model's own confidence as measured accuracy.
- **Data leakage.** Repeat the offline and cleanup tests after adding each
  decoder, model or caller. Include timeouts, refusals and interrupted jobs.
  Check logs, files, outbound traffic and the next caller's reply for leaks.
- **Model availability.** Check source, licence and size
  before downloading any candidate. Resolve the licence question in the
  [design study](design.md#tool-assumptions-and-risks) before bank use.

## 1. Read printed pages

The first goal is to select a word on a printed Bangla and English page
and see the matching ink on the original. For example, `০০৭` must keep
its script and both leading zeroes. The three teams can work in parallel.
Model evaluation, a supervised trial and production access each need
separate approval.

| Reader feature | Evidence to return |
| --- | --- |
| AIX-002 | A separate cleaned copy with a record of how positions moved |
| AIX-007 | Language and script by page and region, including mixed lines |
| AIX-020 | Printed English lines, word boxes and confidence |
| AIX-021 | Printed Bangla and mixed text in reading order with the same evidence |

### Qualify the models

**Bengali AI** will compare whole pages and line crops on a fresh set of
invented Bangla, English and mixed pages held out from development.
Agree on [scoring rules](design.md#measuring-accuracy), position tolerance,
accuracy targets and resource budgets with each caller before scoring.
Confirm each package's full revision, size and eligibility under the
[Gateway weight policy](gateway-development.md#printed-line-coordination--17-december-2026)
(Apache 2.0 or MIT). Obtain owner approval before transfer or offline
evaluation.

- **Vision candidate.** Start with the existing [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)
  snapshot at `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`. Gateway verified
  the files for text use. Vision remains untested in this stack.
  Pin the weights, processor, template and runtime.
  Coordinate with the GPU operator to reserve and lock one idle L40S.
  Measure recognition, word positions, score reliability,
  latency and peak memory. If it fails, evaluate another eligible model
  or seek approval to fine-tune one. Keep the existing Bangla OCR
  checkpoints as offline comparisons.
- **Independent baseline.** Test Tesseract `tessdata_best` with `ben+eng`
  and its [word boxes and confidence scores](https://tesseract-ocr.github.io/tessdoc/APIExample.html).
  Bengali AI's earlier Bangla-only test measured 2.61% grapheme error on
  1,526 printed images. Mixed text, box accuracy and score calibration
  still need their own tests.

### Verify each word

**Document Reader** will validate each engine's output independently,
then test a hybrid OCR workflow. Compare Tesseract's original reading
with a separate Qwen correction suggestion. The [digidoc review screen](ui-handoff.md)
should show both.
Keep each word with its own box, raw score and engine revision. Never
transfer boxes or scores between engines or put a draft in the positioned
reading. Leave review decisions to digidoc.

For a [positioned reading](integration.md#request-and-reply), require strict
JSON with the page and copy version, ordered lines and words, scripts,
bounds and scores from 0 to 1. Verify how each engine maps native scores
to this scale. Reject absent or invalid scores before conversion. Check
the crop version and map each box back to the original. A transcript
alone cannot satisfy this contract.

Match words one to one. Count a word only if both its text and position
are correct. Divide by all reference words, including those on failed
pages. Report extra words, missing pages and changes to scripts, digits,
dates and amounts separately. Run the [format checks](formats.md) before
scoring. Measure script detection on unseen JPEG photos, multi-page TIFFs
and scanned and text PDFs. Keep the published examples out of the holdout.

### Test the gateway budget

**AI Gateway** will check the private server's model list, chat responses,
usage fields and release identity in a separate vision configuration.
Test a dedicated development budget of
**10 requests and 80,000 tokens per rolling minute per Reader application**
for digidoc and DataMesh independently. Shared defaults and live grants
stay unchanged.

The offline limiter check used the [six synthetic pages](plan-5.md#line-trial)
with four or five crops per page and one request per crop. Each case
started with a fresh budget. There are 36 ordered pairs per caller,
including repeated pages.

| Requests per minute | Pages per case | Cases within budget across both callers |
| --- | --- | --- |
| 3 | 1 | 0 of 12 |
| 5 | 1 | 12 of 12 |
| 10 | 2 | 72 of 72 |

The largest pair reserved 46,178 tokens before usage corrections. Calling
two engines on every crop at that same cost would require up to 20 requests
and 92,356 tokens. Measure each route separately and check the whole
page budget, including any second pass, before dispatch. These figures
measure reservations only.

Gateway's [isolated signed test](gateway-development.md#isolated-budget-and-recovery-check)
also verified the eleventh-call denial, recovery and shared two-second
deadline. A separate test verified the cumulative 256 KiB reply limit
against file records. Recheck the
240,000-token daily example against actual model usage. Gateway's
30-second cap cannot extend the page deadline.
For 11–32 crops, even one pass exceeds ten calls. Evaluate a separate
batching contract that preserves crop identities, usage and receipts.
If quota runs out mid-page, keep receipts, discard partial readings
and verify the other caller can continue.

### First joint trial

After the offline checks pass and the owner approves the trial, run
invented pages through **Reader → Gateway → approved private model**
on one reserved GPU. Verify the served revision, response format,
actual usage, separate caller records,
cancellation and rollback. Release the GPU after the trial. Keep any
route that fails the evidence or budget checks disabled.

**Ready when** a held-out set covers PNG, JPEG photos, multi-page TIFF and
both scanned and text PDFs. Check page order, unchanged originals and mapped
boxes after straightening. Check that small Bangla signs survive. Reject
corrupt or oversized input safely. Report real Bangla grapheme and English
word errors separately by model version, including missing pages. Block a
model that cannot supply required evidence.

## 2. Connect digidoc and DataMesh

Both teams can build against the simulated responses in parallel. Test both
with milestone 1 before enabling live reads.

| Shared with digidoc | Handoff |
| --- | --- |
| AIX-031 | digidoc registers the built-in engine behind its public reading service |
| AIX-028 | Return positioned text for digidoc to store as a searchable rendition |

In **DataMesh milestone 26**, DataMesh builds a removable service image from
a pinned reader commit. Reach it only through DataMesh sign-in. DataMesh
stores the original and governed text tables, controls sensitivity and
filters search results by permission before ranking.

**Ready when** each caller tests supported version pairs, concurrent
installations, retries, cancellation, partial page failure and callbacks.
A repeated submission produces one saved result. The caller owns the queue,
job record, audit and storage. Check that one caller cannot see another's
content and the reader retains none. Test removal in DataMesh and verify
that an unauthorised search returns no protected text. digidoc alone tests
page quality, sets thresholds, flags readings and decides the verdict.

## 3. Extract fields and tables

Build on the positioned words from milestone 1. Agree on versioned settings
with digidoc during milestone 2. Field and table tests can run independently.

The [offline extractor](extraction.md) now handles fixed zones,
same-line labels and multiple clear ruled grids. It retains raw words,
anchors and coordinates through normalisation. The [reviewer](review-ui.md)
links each value to its source. Empty and spanning cells are included.
Full name and address parsing, Bengali calendar conversion, table
semantics, document classification and calibrated field and cell
scores remain open. A word score alone cannot establish a field score.

For the next joint comparison, distinguish the Reader's
[cell interiors](extraction.md#inspect-the-grid-separately) from
Bengali AI's closed-cell study at `78e2b0a` in `docs/GRID-METHOD.md`.
Both give zero-based row and column anchors with spans. The study
reports corners at the centres of the rules on the source page.
Reader reports rectangles inside those rules on the reading copy.
Compare row, column and span first. For location, use the same
source frame and boundary convention, including after deskewing.
Count blank cells and repeated occurrences separately and keep
recognition accuracy distinct from finding a grid.

| Owner | Features and work |
| --- | --- |
| Reader | AIX-004 page and document classification, AIX-040 fields linked to their source regions |
| Reader | AIX-029 numbers, amounts and dates, AIX-030 Bengali calendar conversion, AIX-047 structured names and addresses |
| Reader | AIX-043 table cells and spans, AIX-044 multiple tables, groups and subtotals |
| Reader | AIX-046 extraction from descriptions through the gateway, AIX-100 field, cell and type confidence |
| Shared | AIX-220 execute the reading setup, AIX-041 read fixed zones, AIX-045 apply per-field settings |
| Shared | AIX-042 apply field kinds, AIX-605 extend the supported kinds |

**Ready when** each proposed value points to the source and preserves the
original beside any conversion. Test Bangla digits, taka, lakh and crore,
calendar boundaries and empty fields. Reject unsupported model claims.
Measure table structure precision and recall on held-out layouts, including
merged and empty cells, separately from cell text. Test scores from 0 to 1
and digidoc's conversion to percentages without rounding before comparison.

## 4. Read handwriting, marks and codes

Use milestone 1's reading copy and boxes. Run in parallel with milestone 3.
Test deterministic decoding locally. Send learned recognition through the gateway.

| Reader features | Work |
| --- | --- |
| AIX-022, AIX-023 | Boxed English hand-print and free handwriting |
| AIX-024 | Boxed and free Bangla handwriting |
| AIX-025, AIX-026, AIX-027 | Tick boxes and marks, barcodes and QR codes, cheque MICR lines |

**Ready when** results distinguish blank, marked and uncertain regions.
Report errors by script and writing style on unseen examples. Test known
payloads, damaged codes and incomplete cheque lines. Keep undecodable
content explicit so a caller cannot mistake it for a valid value.

## 5. Read identity documents and locate sensitive content

Use milestone 3 for fields and milestone 4 for codes. Test device capture
and server reading separately with fictional identities.

| Owner | Features and work |
| --- | --- |
| Reader | AIX-060 both generations of Bangladesh national ID, AIX-061 passports and machine-readable zones, AIX-062 driving licences and birth certificates |
| Reader | AIX-063 photo crops, AIX-064 signature crops, AIX-065 visual authenticity indicators, AIX-200 sensitive regions |
| Shared | AIX-066 live code reading, AIX-067 regions for masking before upload, AIX-263 cleaned specimen crops |
| Shared | AIX-106 Bangla–English name normalisation and similarity scores |

**Ready when** tests expose printed and coded disagreements, locate known
regions and report ambiguous names without an identity decision. Verify
that digidoc controls the camera, masking, upload and specimen storage.
Identity verification, face matching, liveness and signature comparison
remain in digidoc.

## 6. Supply document packs

Start with milestone 3. Add marks, handwriting and cheque lines from
milestone 4 where needed. Financial, trade and legal packs can proceed
independently of identity work.

| Owner | Features and work |
| --- | --- |
| Shared | AIX-080 initial library, AIX-606 stage 3 additions, AIX-091 bank-configured forms |
| Shared | AIX-081 cheques, AIX-082 bank statements, AIX-085 invoices, AIX-088 financial statement lines |
| Reader | AIX-084 salary certificates and payslips, AIX-086 trade documents |
| Reader | AIX-089 land records, AIX-090 company and legal documents |

**Ready when** each pack has a version, expected fields and tables, and
results for unseen layouts, missing values and conflicting totals. Check
each pack against its digidoc type. digidoc owns cheque rules, balance
checks, supplier checks and mapping for financial spreading.

## 7. Supply evidence to digidoc workflows

Deliver each group when its caller connection and required fields, regions
or packs are ready. General intake can precede specialist workflows.

| Shared features | Reader work for digidoc |
| --- | --- |
| AIX-005, AIX-006 | Propose upload metadata and read email attachments |
| AIX-008, AIX-180 | Score possible duplicates against supplied candidates and propose batch boundaries |
| AIX-303, AIX-308, AIX-343 | Read paper forms, interpret setup samples and supply evidence for field suggestions |
| AIX-403, AIX-430, AIX-436, AIX-442 | Run reading steps for fixed flows, intake, service triage and filing |
| AIX-433, AIX-434, AIX-435 | Read income and statements, financial lines and trade documents |
| AIX-440, AIX-441 | Supply sensitive regions and authenticity indicators |

**Ready when** each workflow can trace its evidence to the accepted version,
page and region. Test ambiguous boundaries, similar submissions and missing
pages. Check that the reader creates no work items, takes no governance
action and keeps no duplicate index. digidoc confirms, routes and acts.

## 8. Evaluate and improve approved versions

Start sample runs as soon as milestone 3 supports a draft. Use them before
releasing packs. Calibration and training depend on verified history and
explicit approval from digidoc. They run separately from serving requests.

The [offline evaluator](../bench/pilot/) measures exact text at
matching positions, reading order, transcript edits, losses from
referral and silent numeric errors. A position match requires
intersection over union of at least 0.5.
The [layout audit](review-trial.md#what-happened)
scores tables, cell positions and values separately. A 500-page
synthetic stress test exercises accounting. Agree on target error rates
and an independent panel before attempting a release comparison. Keep
the proposed 99% positioned words, 95% exact pages and zero silent
numeric errors on at least 500 fresh pages provisional.

| Shared features | Reader work |
| --- | --- |
| AIX-224, AIX-225 | Run draft samples and provide measured accuracy for digidoc's release decision |
| AIX-222, AIX-161 | Learn from confirmed samples and version issuer layouts |
| AIX-101, AIX-162 | Calibrate confidence per bank and evaluate controlled model changes |
| AIX-226 | Serve approved custom models through the gateway |

**Ready when** digidoc can reproduce a comparison against the current
version, reject a regression and restore a prior version. Compare observed
correctness by confidence band. Test bank isolation and prove that a draft
cannot become active without approval. Keep bank data out of this repository.

## Future OpenShift benchmark

Before choosing a deployment, compare candidates on the intended OpenShift
hardware through the gateway. Start with printed reading once milestone 1
works, then repeat for tables and specialist packs as they become available.
Agree accuracy, latency and capacity targets with each caller before the run.

Freeze the synthetic test set, scorer, reader image, gateway policy, model
versions and resource limits. Replay the same page mix with each caller
alone and both together. Compare shared and separate reader deployments.
Report accuracy alongside pages per minute, median and 95th percentile
latency, failures, peak memory, CPU and any GPU use, and cost where known.
Test offline operation, isolation under load and gateway failure. Record
which configurations meet the agreed targets and which remain untested.
Neither scripted timings nor a hosted feasibility trial establishes
OpenShift capacity.

## Allocation check

Independent review of `f92c094` confirmed all 71 IDs, names, owners and
responsibilities in the scope and contract, with each ID assigned exactly
once. Milestones 1–8 cover 4, 2, 14, 6, 11, 11, 16 and 7 features. The
roadmap test passed. It now also rejects misspelled owner cells instead
of accidentally inheriting the previous row's allocation.

## Printed reading review · 17 December 2026

Independent plan review at Reader `f7fbb54` checked Bengali AI
`e2f5225` (`docs/ROADMAP.md`, `results/PRINTED-BAKEOFF-RESULTS.md`)
and Gateway `836d5dc2eb` (`docs/comptech/plan-document-reader.md`,
`model-server/weights.lock`). The reviewer confirmed the 71 assignments
and all 36 page pairs per caller. The plan now distinguishes the
Bangla-only text result from the proposed bilingual word tests and
accounts for the cost of a second pass.

Independent review of `343310b` reproduced the budget table from the
prepared requests for both callers. Charging twice for identical
requests would put all 72 pairs over the request limit and 40 over the
token limit. A clean export passed all 156 Reader tests. After review,
the full Qwen revision matched Gateway's lock and the allocation check
and all 23 local links passed.
