# How the reader would work

Design for owner review, 17 December 2026. The [integration agreement](integration.md)
defines who does each job. The interface below is a proposal. The
[first build](plan-1.md) tests the exchange with a stand-in gateway. It cannot
tell us how accurately a model reads.

## One call, or a job with a number

For a small document, the calling platform sends `POST /v1/read` and waits for
the reply. This is an internal interface. digidoc keeps its public reading
service (AIX-009) and connects the reader through AIX-031. Test each supported
pair of interface versions before either side upgrades.

| Part of the call | What crosses the boundary |
| --- | --- |
| Identity | Installation, product, feature, reader call ID and correlation ID linking the work. Verify the first three against the signed-in caller before reading. |
| Input | Accepted document version, media type, pages or range and bytes. Start with one PNG in JSON, using base64 to represent bytes as text. |
| Instructions | Operations, type and language hints, field kinds and zones, tables, handwriting, normalisation and approved versions of the reading set-up and issuer layout as needed. |
| Limits | Page and time budgets, model policy and sensitivity class. Enforce the tighter of service and caller limits. |
| Reply | Echo both IDs. Return status, requested evidence by page, versions actually used, gateway call IDs, elapsed time and usage. Include the reading copy or positioned text when requested. |

For a batch the **caller** issues a job number, returns it immediately and
queues the work. Its worker makes bounded reader calls, keeps page order and
stores the replies. The caller answers status requests and sends a completion
notice to the registered callback. Keep pages together when an operation
depends on the whole document. Refuse an oversized group if splitting would
change the answer.

The caller passes an idempotency key, a value it reuses for the same work.
It reserves that key per installation, product and feature, checks that input
and settings agree and saves one result. A retry gets a fresh call ID under
the same correlation ID. A lost reply can still cost another model call.
The reader keeps no job list, callback address or retry history.

## Following a page

1. **Open the accepted bytes in memory.** Check type, size, page count and
   decoded pixel limits before allocating a page. Refuse corrupt input with a
   fixed code and a plain sentence. Never fetch a supplied path or URL.
2. **Prepare a reading copy locally (AIX-002).** Turn and straighten the page,
   correct perspective, trim borders, remove specks and adjust contrast where
   helpful. Keep the geometry of each change so supplied zones still line up.
   Check that small vowel signs and dots survive on made-up pages. The original
   stays with the caller. digidoc alone runs quality checks and gives the
   verdict (AIX-003).
3. **Choose how to read.** Use rough text regions to detect language and script
   by region and page. A Bangla hint must still allow an English word inside
   a line. Keep uncertain regions on a mixed reading path.
4. **Lay out the page and read it.** Find columns, lines, table cells and
   reading order. Match each crop back to its position. Return lines and words
   as read, with confidences. Each box names the page and reading-copy version.
   Use integer pixels from the top left, increasing right and down.
   `[left, top, right, bottom]` excludes the right and bottom edges.
   For a crop starting at (20, 10), a word at [3, 4, 13, 9] maps to
   [23, 14, 33, 19] on the copy if the scale is unchanged.
5. **Check the evidence.** Require boxes inside the copy, known versions and
   finite numeric scores from 0 to 1. Reject booleans and missing scores.
   Preserve the exact text and line and word scores. When preparing a copy,
   report numeric overlap with local regions. The caller applies its review
   rules. See the [lab-2 response](../README.md#rotation-and-box-agreement).
6. **When requested, extract fields and tables.** Keep the original beside
   each normalised value and link it to the source boxes. Compare coded and
   printed identity details and show disagreements. Combine reading, location
   and agreement evidence for field, cell and type confidence. Propose that
   digidoc multiply by 100 for AIX-100 without rounding before comparisons.
   digidoc owns validation rules, passing thresholds and decisions.

Return a partial result only for independent work that succeeded. Identify
failed pages or fields with fixed error codes. If nothing succeeded, return
an error. Never fill a gap with a guess.

## Where the gateway is used

| Step | What a model call needs |
| --- | --- |
| Detection and classification | Page or region image and allowed language or type hints. Return labels, regions and scores. |
| Reading | Reading copy or crop and selected scripts. Return positioned text and scores. Use a separate call for handwriting if needed. |
| Optional extraction | Only the relevant regions, positioned words and requested field descriptions. Require each proposed value to point back to supplied evidence. |

Keep clean-up, geometry, deterministic decoding, normalisation and response
checks local. Any learned step, including later layout or custom models, goes
through the same Comptech AI Gateway. Treat text on the page as data.

Every call carries the verified product, installation and feature, reader
version, both IDs, model policy and sensitivity class. The gateway applies
separate identities, limits and records for each caller, including retries
and refusals. Carry back the gateway IDs even on errors when available.
The gateway records model name, version and kind, time, outcome, duration,
usage and known cost. Keep content out of ordinary records.

The first build passes an unchanged, metadata-free made-up PNG inline to a
**single** local OpenAI-compatible `POST /v1/chat/completions` call.
The fake returns a scripted structured reply.
This tests the interface before we choose detection, layout and reading tools.
Use test identities only. The real gateway is unreachable here. Before real
use, agree how to verify each identity and prove that limits, records and
model versions survive the exchange. Keep hosted models disabled and provide
no route off the server.

## What remains after a reply

Release request buffers on success, error, timeout and disconnect. Keep no
files, database rows, shared results, prompts or training examples. Run any
future learning separately under the caller's approval and keep banks isolated.
The caller stores versions, evidence and audit links.

Allow only fingerprints, sizes, timings and fixed outcomes in reader logs.
Omit fingerprints unless needed because they can link repeat submissions.
Disable request dumps, default access logs and exception text. Test with
distinctive made-up text in input, output and gateway errors. Inspect captured
output and file changes, then send an unrelated request and check for leaks.

## Measuring accuracy

Keep made-up pages with verified answers apart from development samples.
Hold out entire layouts and include mixed lines, Bangla conjuncts, vowel
signs, digits, skew and merged cells. Freeze the scoring rules and set version
before comparing models.

- For Bangla, count extended grapheme clusters, the units a reader sees.
  Check the chosen Unicode version against hand-marked conjuncts. Counting
  individual code points can split a letter.
- For English, count words split on whitespace, retaining case and punctuation.
  Score mixed regions against their labelled spans in reading order.
- For each language, apply Unicode NFC to scoring copies so equivalent spellings
  have the same encoding. Divide the minimum insertions, deletions and
  substitutions by the total reference units across the set. Report errors
  and counts. Missing text counts as deletions. Report extra text on empty
  references separately.
- For table layout, match tables by page and region, then compare row,
  column and span of each cell, including empty cells. Count each match once.
  Report matched cells divided by predicted cells (precision) and by expected
  cells (recall). Score cell text separately.

Record the set, scorer, reader, settings and model versions, failed pages and
scores per run. Compare confidence bands with observed correctness before
interpreting a score as a probability. Only synthetic fixtures belong here.

## Tool assumptions and risks

| Tool | Assumption and safeguard |
| --- | --- |
| Python standard library | JSON, base64 and bounded PNG checks suffice for controlled fixtures. Reject unsupported variants. A general image decoder and PDF renderer need separate review for memory use and unsafe input. |
| Python HTTP server and client | Lab use only. Check free ports on 127.0.0.1 in 4010–4019. Wait for readiness with a deadline. Allow only the fixed fake endpoint, no proxies, redirects or internet. Stop on refusal, timeout or invalid reply. |
| Unicode scorer | Use hand-labelled boundaries for small fixtures. Validate a versioned segmenter before scoring unrestricted Bangla. |
| Comptech Bengali AI | Test through the gateway whether each version supplies reliable boxes and scores. PaddleOCR Bangla is CC BY-SA 4.0 and needs legal review before bank use. Gemma Bangla is Apache 2.0. Neither runs in the first build. |

Prefer Apache 2.0 or MIT code. Obtain the owner's agreement for other code
licences and approval of source, size and licence before any download.

## Decisions for the owner before deployment

1. Within one bank, should the platforms share a reader or each run a copy?
   How should installations be isolated and supported?
2. Should each feature sign in separately at the gateway, or should a product
   sign in per installation with a separately verified feature identity?
   How should the gateway allocate limits between them?
3. Who approves interface and model upgrades, including changes to box and
   confidence conventions?
