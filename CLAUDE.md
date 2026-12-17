# Comptech Document Reader

## What this product is

Comptech Document Reader reads Bangla and English scans, photos and PDFs for digidoc and DataMesh. It prepares a reading copy, identifies scripts and layout, and returns positioned text, proposed types, fields, tables and confidences. The reader preserves original text, normalised values and uncertainty together.

**digidoc owns the quality checks, thresholds and verdict (AIX-003).** It also owns intake, the public reading service (AIX-009), process decisions, verification, storage, permissions and audit. It flags readings below its thresholds. Identity verification, face matching, liveness and signature comparison stay there. DataMesh owns storage, access and governed tables in milestone 26.

### Product scope by feature

The 12 December 2026 digidoc split (bfbd8b36) sets the scope. This list covers future work too. See [the contract](docs/integration.md#feature-allocation) for the handoff on each shared feature. All models, including custom ones, run behind the gateway. QR means quick response code, MRZ means machine-readable zone and MICR means magnetic ink character recognition.

| Feature | Work | Owner | Responsibility |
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

“Reader” assigns the reading work here. “both” splits it with digidoc. Other digidoc features stay outside this engine.
