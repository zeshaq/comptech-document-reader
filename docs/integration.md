# Comptech Document Reader integration contract

The digidoc allocation of 12 December 2026 (bfbd8b36) fixes responsibility. The [API design](design.md) is proposed. The [first build](plan-1.md) covers only printed pages with a test gateway.

## Who decides

The reader prepares a separate reading copy (AIX-002). **digidoc alone checks page quality, sets thresholds and gives the verdict (AIX-003).** The reader reports evidence. digidoc applies field and cross-document rules, flags low scores, routes work to a person and records decisions. It owns intake (AIX-001), the public API (AIX-009), verification, permissions and audit.

The reader can compare coded and printed content on the same identity document. Identity verification, face matching, liveness and signature comparison stay in digidoc. Keep live captures, specimen collections, account records and registry answers out of reading requests.

DataMesh keeps originals, stores text in governed tables, controls sensitivity and access, and filters search by permission before ranking. Each platform retains its own results. The reader keeps no documents, text or results after answering.

See the [product screen handoff](ui-handoff.md) for an example, coordinate mapping and checks to run in both callers.
The [offline document lab](formats.md) demonstrates how to select a page
and trace each word through preparation to stored image pixels or the
displayed PDF page. Its test caller selector provides no authentication.
The optional [digit comparison](digits.md) links separate suggestions
to the original words on either scripted route. A match does not confer
acceptance. A caller must also account for inconclusive and omitted checks.

The [printed review trial](review-trial.md) connects both scripted routes
to the local [field and table extractor](extraction.md), [reviewer](review-ui.md)
and [independent evaluator](../bench/pilot/). The Python helpers consume
a completed, bound page in memory. They add no fields to the HTTP contract.
Keep the caller's original, template, permissions and decision history
separate. Word and line scores belong to their original occurrences.
Field and cell confidence are still unavailable. The example export
contains source pixels and should be limited to the invented lab pages.

## Request and reply

Version the internal interface alongside AIX-009. A small call returns directly. For batches the proposed caller service issues a job number, runs bounded reading calls and delivers a callback. It owns retry records and storage.

Send the following for an accepted document.

- Identify the installation, platform and feature. Include a unique reader call ID, a correlation ID linking related work and an idempotency key identifying a repeat submission.
- Supply the accepted version, media type, pages or range and bytes. The target formats are text or scanned PDF, multi-page TIFF, JPEG and PNG, including phone photos. Allow internal references only through an authorised resolver within the deployment boundary.
- Specify operations, type and language hints, handwriting, versioned settings, field IDs and kinds, zones, tables, normalisation and approved layout version as needed. Include page and time limits, model policy and sensitivity class.

Every model call goes through Comptech AI Gateway. Preserve separate verified identities, limits and records per installation, platform and feature. Pass those identities, reader version and both call and correlation IDs. Never include credentials in document metadata or replies.

Return only requested content plus the information needed to trace it.

- Echo both IDs and report success, partial success or failure. Use stable codes and plain explanations for page or field errors. Refuse content that cannot be opened. Never invent missing text or silently correct uncertain readings.
- Return proposed page or document types with confidence, language and script by page and region, positioned lines and words, and the requested reading copy or text layer. Each box identifies the page, coordinate system and reading-copy version.
- Include field IDs, original text, normalised values or structured parts, source boxes and confidences. Return table, row, column and cell structure with values, boxes and cell confidences. Scores range from 0 to 1. For AIX-100 digidoc multiplies field, cell and type scores by 100 without rounding before comparison. These scores combine reading, location and available agreement evidence. Keep reading warnings separate from caller decisions.
- Return requested codes, document photo or signature crops and indicators. QR means quick response code, MRZ means machine-readable zone and MICR means magnetic ink character recognition on cheques.
- Report reader version, model names and versions, applicable rules, settings and layout versions, gateway call IDs, time and usage. The caller links these to its audit record.

## What the reader must show by tests

Use made-up documents only. Test caller behaviour in the caller's own project.

1. Read printed Bangla and English pages against known text, word boxes and confidences. Include mixed text.
2. Preserve uncertain words and their scores exactly. Reject the old threshold parameter. Return numeric agreement when comparing boxes. digidoc tests thresholds and review flags.
3. On a blurred or cropped page preserve the original, identify the reading copy and return no quality verdict. digidoc tests the verdict separately.
4. Normalise Bangla digits, lakh and crore grouping, taka amounts, month names and Bengali calendar dates alongside the originals.
5. Extract a fictional national ID's fields with source boxes and confidence. Leave acceptance to digidoc.
6. Check success, failure and cancellation for retained files, records, text or payloads in logs.
7. Trace each model request through the gateway by caller and feature. Refuse when unavailable. Check separate identities and no direct fallback.
8. Report accuracy per model version on held-out samples by Bangla grapheme clusters, English words and table structure separately.
9. Exercise the service offline. Detect any attempted external connection.
10. Reject invalid input and malformed model replies safely. Preserve page attribution on partial failure.
11. Check job isolation, safe retries and callback handling at the caller boundary.

## Feature allocation

Each row names the work assigned in the split. Reader rows describe engine work. Shared rows name both sides. The caller always owns persistence and decisions. Learning and calibration are separate controlled activities. Serving a custom model still requires the gateway.

| ID | Feature | Allocation | Responsibility |
|---|---|---|---|
| AIX-002 | Automatic image clean-up | Reader | prepare the reading copy |
| AIX-004 | Document classification | Reader | page and document types with confidence |
| AIX-005 | Classify and fill metadata on upload | both | Reader proposes type, values, regions and confidence. digidoc confirms and saves |
| AIX-006 | Classify incoming e-mails and attachments | both | Reader reads attachments. digidoc classifies messages and routes |
| AIX-007 | Language and script detection | Reader | detect language and choose the reading path |
| AIX-008 | Duplicate and re-submission detection | both | Reader returns similarity scores and regions. digidoc applies policy |
| AIX-020 | Printed English reading | Reader | text, positions and word confidence |
| AIX-021 | Printed Bangla reading | Reader | read Bangla and mixed scripts |
| AIX-022 | Boxed hand-print reading (English) | Reader | boxed hand-print recognition |
| AIX-023 | Free handwriting reading (English) | Reader | free handwriting and confidence |
| AIX-024 | Bangla handwriting reading | Reader | boxed and free Bangla handwriting |
| AIX-025 | Tick boxes and marks | Reader | mark recognition |
| AIX-026 | Barcodes and QR codes | Reader | decode and parse payloads |
| AIX-027 | Cheque MICR line reading | Reader | read and parse the cheque line |
| AIX-028 | Text layer for search and the assistant | both | Reader returns positioned text. digidoc stores the rendition |
| AIX-029 | Number, amount and date normalisation | Reader | original and normalised values |
| AIX-030 | Bengali calendar dates | Reader | read and convert Bengali dates |
| AIX-031 | Pluggable reading engines | both | digidoc owns the slot. Reader is the built-in engine |
| AIX-040 | Layout-aware field extraction | Reader | values, regions and confidence |
| AIX-041 | Fixed-form zone extraction | both | digidoc stores zones. Reader reads them |
| AIX-042 | Field kinds | both | digidoc defines fields. Reader applies reading kinds |
| AIX-605 | Further field kinds | both | digidoc defines fields. Reader applies added kinds |
| AIX-043 | Table extraction for any document | Reader | tables, cells, regions and confidence |
| AIX-044 | Several tables and sub-totals | Reader | table structure and row grouping |
| AIX-045 | Per-field reading settings | both | digidoc stores settings. Reader honours them |
| AIX-046 | Description-based extraction with a language model | Reader | grounded field extraction through the gateway |
| AIX-047 | Structured names and addresses | Reader | split and normalise names and addresses |
| AIX-060 | Bangladesh national ID card reading | Reader | read both card generations and compare coded data |
| AIX-061 | Passport and machine-readable zone reading | Reader | MRZ, printed page and agreement |
| AIX-062 | Other Bangladesh identity documents | Reader | ready driving-licence and birth-certificate reading |
| AIX-063 | Face photo extraction | Reader | find and crop the document photo |
| AIX-064 | Signature region extraction | Reader | detect and crop signature regions |
| AIX-065 | Identity-document authenticity indicators | Reader | visual authenticity flags |
| AIX-066 | Reading help on the device | both | Reader supplies live MRZ and QR readings. digidoc owns camera and upload |
| AIX-067 | Masking on the device before upload | both | Reader finds regions. digidoc controls masking |
| AIX-080 | Ready document-type library | both | Reader supplies reading packs. digidoc ships types and checks |
| AIX-606 | Ready document types, stage 3 set | both | Reader supplies added packs. digidoc ships added types |
| AIX-081 | Cheque reading | both | Reader reads. digidoc applies cheque rules |
| AIX-082 | Bank statement reading | both | Reader extracts statements. digidoc checks balances |
| AIX-084 | Income documents | Reader | read salary certificates and payslips |
| AIX-085 | Invoice reading | both | Reader reads invoices. digidoc checks suppliers |
| AIX-086 | Trade document pack | Reader | read the trade document types |
| AIX-088 | Financial statement reading for spreading | both | Reader reads lines. digidoc maps and checks them |
| AIX-089 | Land document reading | Reader | extract and normalise land records |
| AIX-090 | Company and legal documents | Reader | extract parties, dates, numbers and powers |
| AIX-091 | The bank's own forms | both | digidoc configures. Reader reads |
| AIX-100 | Confidence per field, cell and document type | Reader | calculate reading confidences |
| AIX-101 | Confidence calibrated on the bank's data | both | Reader calibrates. digidoc supplies verified history and controls use |
| AIX-106 | Bangla–English name matching | both | Reader normalises and scores names. digidoc applies checks |
| AIX-161 | Layout memory per issuer | both | Reader learns layouts. digidoc governs versions and approval |
| AIX-162 | Controlled model improvement | both | Reader trains and evaluates. digidoc controls data and activation |
| AIX-180 | Split a batch into documents and work items | both | Reader proposes boundaries. digidoc confirms and creates work |
| AIX-200 | Sensitive-item detection | Reader | detect items and propose regions |
| AIX-220 | Reading set-up of a document type | both | digidoc owns set-up. Reader executes it |
| AIX-222 | Teach from samples | both | digidoc provides the studio. Reader learns from confirmed samples |
| AIX-224 | Test run on samples | both | Reader runs the draft. digidoc presents results |
| AIX-225 | Release gate on measured accuracy | both | Reader supplies evaluation. digidoc enforces the gate |
| AIX-226 | Bring your own document model | both | Reader serves the model through the gateway. digidoc registers and approves it |
| AIX-263 | Specimen signature capture | both | Reader crops and cleans. digidoc stores specimens |
| AIX-303 | Digitise a paper form | both | Reader reads the scan. digidoc proposes the application design |
| AIX-308 | Generate document types and capture profiles | both | Reader interprets samples. digidoc drafts and reviews configuration |
| AIX-343 | Suggest field values from documents | both | Reader extracts evidence. digidoc proposes and accepts mappings |
| AIX-403 | Fixed AI flows in the process designer | both | Reader performs reading steps. digidoc orchestrates the flow |
| AIX-430 | Document intake agent | both | Reader classifies and reads. digidoc checks and drafts next steps |
| AIX-433 | Statement and income analysis agent | both | Reader reads documents. digidoc reconciles and analyses |
| AIX-434 | Financial spreading agent | both | Reader reads statements. digidoc spreads and comments |
| AIX-435 | Trade document checking agent | both | Reader classifies and reads. digidoc checks discrepancies |
| AIX-436 | Service request triage agent | both | Reader reads letters and attachments. digidoc triages |
| AIX-440 | Sensitive-data protection agent | both | Reader detects sensitive items. digidoc scans and proposes governance action |
| AIX-441 | Document authenticity agent | both | Reader supplies indicators. digidoc correlates and refers |
| AIX-442 | Records filing agent | both | Reader classifies and extracts. digidoc proposes filing |

All reader and shared rows have an owner. Deployment and credential choices remain open in the study.

## How each platform joins (built on their side, by their own sessions)

- **digidoc:** the reader is the built-in engine behind its reading service (AIX-009), registered through its pluggable engines (AIX-031).
- **DataMesh:** a removable service in its milestone 26. DataMesh builds its own image from a pinned commit, and the reader is reached only through DataMesh's sign-in.
