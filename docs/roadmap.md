# Document Reader roadmap

This proposed sequence covers the [product scope](../CLAUDE.md#product-scope-by-feature).
Each feature appears once, at the milestone that can demonstrate the reader's
part. The [integration contract](integration.md#feature-allocation) gives the
handoff for all 30 reader features and 41 shared features. A shared feature
also needs a test in the calling product before that product can release it.

## Current priorities

| Work | Status | Next evidence |
| --- | --- | --- |
| 1. Printed reading | [Scan lab](plan-4.md) and separate [colour PNG conversion](plan-6.md) checked offline | Check JPEG, TIFF and PDF inputs, script identification and independent model evidence |
| [Reader interface](ui.md) | 16 synthetic examples in English and Bangla, including colour conversion, scan correction and two saved text-only runs | Check accessibility on physical devices and test the [screen handoff](ui-handoff.md) in each product |
| Gateway | [Signed local trial](plan-5.md) linked both callers to receipts and tested whole pages and 28 crops | Agree limits, verify deployment controls and qualify an approved vision model with native word evidence |
| 2. Caller integration | [Screen examples and acceptance cases](ui-handoff.md) prepared for both teams | Prove each caller's identity, access and record handling before enabling reads |
| 3–8. Extraction, handwriting, identity, document packs, workflows and evaluation | Planned | Build on measured positions and versioned caller contracts |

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

Start with the simulated exchange. Live recognition depends on the gateway
checks above and a model that returns usable positions and confidence scores.
Work on bounded image decoding and the [accuracy tests](design.md#measuring-accuracy)
can proceed while access is blocked.

| Reader feature | Evidence to return |
| --- | --- |
| AIX-002 | A separate cleaned copy with a record of how positions moved |
| AIX-007 | Language and script by page and region, including mixed lines |
| AIX-020 | Printed English lines, word boxes and confidence |
| AIX-021 | Printed Bangla and mixed text in reading order with the same evidence |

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
