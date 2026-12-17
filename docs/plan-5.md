# Authenticated Reader trial on loopback

The [roadmap](roadmap.md) asks for one authenticated page and a traceable
receipt. Start from Reader `cc6456c` and the separate gateway branch at
`de75435d9af8e22bb0300cb609b98ed98b3f6e65`. Its opt-in route is described in
`docs/comptech/plan-document-reader.md` there. The shipped gateway rules
still have no Reader grant. This is a local proof of the exchange using
invented pages and a scripted private server. It measures no OCR accuracy.

## Scope

Keep the new code in an optional offline trial. Leave the scripted HTTP
server, the viewer, the three lab protocols and gateway checkout unchanged.
No public listener, proxy, external issuer, real credentials, GPU, grant,
download, hosted service, fallback or deployment. Use throwaway keys and
test certificates, two distinct local issuers, one gateway process and
separate in-memory record keepers. Allow connections only to ephemeral
IPv4 loopback ports. The trial bypasses normal gateway startup and persistent
disk records. It cannot qualify a live installation.

### 1. Send one bounded request and validate the evidence

Write failing tests first. Use the [fixture page](../tests/fixtures/request.json)
and its [scripted reading](../tests/fixtures/gateway.json). Start with
lab-2 `original-v1`, then contrast and all three quarter turns. Pin the
original, each outgoing PNG and the exact instruction by version. Reuse
Reader's existing PNG, preparation and prompt builders. Change only the
model to `reader-synthetic-<40 lowercase hexadecimal digits>` and generate
fresh 32-digit lowercase hexadecimal call and correlation IDs. Retain
the exact JSON spacing, `offline` and `synthetic`. Enforce one PNG, at
most 4,096 per side, 2,000,000 pixels, 1,048,576 original or 2,008,192
prepared bytes and 3,000,000 wire bytes. Check request count and total
initial reservation against the configured page allowance before I/O.
Count half the wire bytes rounded up plus 2,048 per answer. The gateway
owns the actual limits and may still deny the request.

Require a single successful, non-refused assistant completion, exactly
one gateway call ID and one revision matching the configured release.
Ignore neither conflicting headers nor duplicate JSON keys. Never use
the completion ID or `x-request-id` as a receipt. Check the response
model, revision, counts and sum, exact page and copy version, scripts,
nonempty text, raw confidence, word containment and pixel coordinates.
Use Reader's own evidence validation. Map prepared coordinates back to
the source. Reject missing geometry, guessed scores, lossy numbers,
fenced answers and plain OCR. Retain a valid acknowledgement and verified
usage if content then fails validation. Return no text, image, coordinates
or arbitrary gateway error on failure.

### 2. Prove identity and transport

Verify a short-lived signed caller token for a Reader-specific audience
against locally provisioned keys. Match the verified application to one
configured tuple. Compare all three body fields to that tuple. Only then
select the separate gateway service token. Never forward the caller token
or use a name in the body, an unverified claim or a test header to pick a
credential. Separate signing keys and audiences. Reject mismatched,
expired, overlong, ambiguous or incomplete credentials.

| Installation | Product | Feature | Gateway issuer and application |
| --- | --- | --- | --- |
| north | digidoc | AIX-020 | digidoc-north/reader-aix-020 |
| south | DataMesh | AIX-021 | datamesh-south/reader-aix-021 |

Verify TLS trust, hostname and exact leaf digest **before** sending the
service token or image on every connection. Use only the fixed HTTPS
chat path. Enforce one monotonic deadline of at most two seconds through
preparation, connect, send, receipt and validation. Send one matching
absolute Unix millisecond `X-Comptech-Deadline-Ms`. Cancel promptly on
interruption. Bound headers and response framing, with a 256 KiB total
body budget per page. No redirects or retries. Require the gateway's
`X-Comptech-Call-ID` on success and preserve it on recorded failures.
Accept `X-Comptech-Model-Revision` only on success. Verify failure,
timeout and cancellation without leaks or partial evidence.

### 3. Exercise the actual gateway code offline

Replay the client through an isolated export of the pinned gateway's
request filter, signature verification, limits, ledger and private
HTTPS adapter. Test both identities, concurrent attempts, changed
images, denied models, authentication failures, exhausted limits, keeper
outage and rollback. Ensure a refusal makes zero model calls. Inspect
the request at the stand-in, excluding credentials, traces and metadata
other than its separate model key and the fixed prompt's copy version.
Pair the Reader receipt with the correct write-ahead and final entries,
including real byte reservations, charges and usage. A bad reading after
dispatch still costs a call. Check that records and output contain no
credentials, image bytes, instructions or readings. Keep failure messages
generic. Report counts and revisions only.

### 4. Extend to lines after the single-page proof

Use only the six [already frozen pages](../bench/line_pages/) in lab-3
evaluation mode. Pin every actual full-width crop separately by page,
rotation, index and digest. Keep one page nonce, trace pair, absolute
deadline, 32-crop bound and reply budget. Require zero-based indexes,
distinct gateway receipts, one matching line per response, no embedded
line breaks and valid mapped positions on both images. Stop on any error.
Return all observed receipts and no partial reading. At the example
three calls per minute, refuse each four- or five-line page locally
before dispatch. Prove a later 429 with an independently depleted gateway
and a compatible local allowance. Use a five-call allowance only in memory
for fresh-window success tests. No lab-4 or change to shared policies.

Collect independent Codex reviews of this plan and each finished step.
Record revisions, checks and unresolved limitations here. Keep the
[gateway development notes](gateway-development.md) and roadmap current.

## Independent plan review

At `f0e79b6`, the reviewer verified 26 gateway files at `de75435d9a`,
66 valid bodies, 396 rejections, six deadline and header cases, 36 limit
scenarios and 36 coordinate round trips offline. All 26 ordered swaps
between approved crops sharing a rotation and index passed the gateway's
per-call filter. The Reader must bind each approved crop to the **source
page** as well as its rotation and index. Test those swaps locally.

The original and unrotated contrast images also have identical PNG bytes.
Check the version and instruction alongside each digest. Rotated evidence
can fit inside the image even when the transform is wrong. Compare every
coordinate against an independent rotation. Use the gateway's explicit
2,048-token cap and allow for an early denial without a receipt. Check
the signature and audience separately at each hop. Test same-key leaf
replacement, cancellation before and after dispatch, and valid usage with
invalid content. Use a temporary in-memory keeper in place of the declared
file keeper only inside the isolated test.

## Whole-page checks

At `500b2b5`, nine contract tests passed. Independent review caught an
internal mix-up. The evidence validator could take another page's part
and transform those coordinates with the current page's turn. It also
handled line breaks differently on originals and copies. The regression
tests failed before the fixes. At `98e81e1`, all 11 tests passed. Independent
review verified both caller profiles and every turn against the gateway's
parser and response formatter. All 90 boxes mapped back exactly. All 90
foreign parts and 104 changes to generated requests were refused. Further
tests covered 14,280 receipt header combinations and rejected 84 replays.
Each attempt gets a new receipt. A valid usage report survives rejection
of the reading. This does not establish the final ledger charge.

| Input | digidoc bytes | DataMesh bytes | Reserved tokens per call |
| --- | ---: | ---: | ---: |
| Original | 5,727 | 5,728 | 4,912 |
| Contrast | 5,727 | 5,728 | 4,912 |
| 90° clockwise | 5,797 | 5,798 | 4,947 |
| 180° | 5,599 | 5,600 | 4,848 |
| 270° clockwise | 5,951 | 5,952 | 5,024 |

## Run the isolated checks

The [contract](../bench/bridge/contract.py) uses the standard library.
The [optional client](../bench/bridge/client.py) and its local fixtures
use Python 3.12, PyJWT 2.15.0, cryptography 50.0.0 and h11 0.16.0 in the
test environment. Run these commands at the repository root with those
packages already available. The normal Reader service imports none of them.

```sh
python3 -B -m unittest discover -s tests -p test_bridge.py
python3 -B -m unittest bench.bridge.test_client
```

The [test issuers](../bench/bridge/lab.py) use separate temporary keys
for the Reader and gateway audiences for each account. Their tokens live
for two minutes. Only the test harness holds the private signing keys.
Each TLS identity uses a new leaf certificate. Its temporary key file
is removed before the listener opens. The client trusts only the supplied
certificate and checks its fingerprint before the first HTTP byte. The
trial expects HTTP/1.1 with an explicit length and connection close.

## Signed client and transport review

Independent review of `c97102d` passed all 11 contract tests and seven
optional client tests. An independent loopback harness with the pinned
gateway verified all ten combinations of caller and image, plus 90
source boxes. Neither product token worked as a gateway credential.
All 508 malformed credentials were refused. Untrusted certificates, a
wrong address and a changed certificate using the same key received
zero HTTP bytes. The 25 response probes included exact and excess
16 KiB header and 256 KiB body limits. A slowly streamed reply stopped
at 122 ms for a 120 ms budget with only the receipt. Cancellation
and timeout during the TLS handshake both closed the socket. Synchronous
image and evidence checks can finish after a deadline. The checks then
block dispatch or withhold the reading. They cannot interrupt CPU work.

## Run both HTTPS hops

With the same packages, httpx 0.28.1 and Starlette 1.3.1, use a **local**
gateway repository that already has the specified commit.

```sh
python3 -B -m bench.bridge.drill /path/to/comptech-ai-gateway
```

The [drill](../bench/bridge/drill.py) exports only the named revision
to a temporary directory and verifies the 24 Python files before import.
It defaults to `b4fc4563b12417a0f1df924b0258ebd1a78219e0`. Append
`--baseline` to repeat the same checks on `de75435d9a`.
It blocks non-loopback socket connections, binds and name lookups in
the Python process. The [harness](../bench/bridge/gateway_lab.py) sends
the TLS request through the gateway's ASGI filter, signed identity
checks, grant, rate limiter, ledger and private TLS model adapter. It
injects in-memory keepers and sets the filter ready explicitly. It skips
normal gateway startup, the ingress server, disk durability and deployment
controls. The private server rotates the prewritten fixture boxes and
reports 12 scripted tokens. No model, operator credentials or network
service outside the process is needed.

## Independent gateway review

At `7795be4`, eight gateway checks passed. An intentionally mismatched
answer caused the test runner to print text from the failed assertion.
At `db155d3`, the command keeps failures in memory and reports aggregate
counts. The reviewer confirmed eight negative cases, including changed
input code, a failed comparison and a blocked connection. No private
marker or reading appeared. Eleven contract, seven client and eight
gateway tests passed again.

Independent checks verified ten successful exchanges, 14 direct denials,
52 response cases, eight interruptions, eight backend TLS rejections,
two overlapping calls and two keeper recoveries. The limiter and ledger
agreed. Two traced runs each observed 34 binds and 79 connections, all
on IPv4 loopback. Neither run modified the gateway checkout. A completed
call with invalid reading evidence still charged 12 simulated tokens. A
malformed completion with no confirmed usage kept the 4,912 reservation.
Cancellation before dispatch cost zero. After dispatch it retained the
reservation. A depleted issuer did not block the other.

## Line trial

The [input file](../bench/bridge/line_inputs.json) binds each of six
approved source pages to its rotation, prepared image and ordered
full-width crops. The synthetic request uses the fixture name as its
`document_version`. Only the stand-in uses the [word labels](../bench/bridge/stand_in_words.json)
and the existing line references. It looks up the input digest and
returns the known text and boxes, with **scripted** scores of 0.5.
The labels come from rendering each word separately and reproducing
every source pixel. They do not come from a model. No saved OCR output
is sent to or consumed by this drill.

To reproduce both small files in a new directory, use the original
Pillow 10.2.0, RAQM 0.10.1 and FreeType 2.13.2 environment with regular
and bold Noto Sans and Noto Serif in both scripts. Regeneration is
optional. The explicit command always checks the original pixels and
refuses to generate labels if even one differs.

```sh
python3 -B -m bench.bridge.freeze /tmp/new-reader-fixtures
cmp /tmp/new-reader-fixtures/line_inputs.json bench/bridge/line_inputs.json
cmp /tmp/new-reader-fixtures/stand_in_words.json bench/bridge/stand_in_words.json
python3 -B -m unittest discover -s tests -p 'test_bridge*.py'
```

For each caller the six pages reserve 16,874, 20,691, 18,560, 23,089,
21,869 and 21,315 tokens respectively in manifest order. The sum of
122,398 counts initial reservations across separate fresh windows.
Do not infer actual OCR cost from a scripted answer. With three calls
available, every page was blocked locally before any connection. With
five available in memory, the 28 requests passed for each caller. The
drill checked 56 separate receipts, 56 lines and 220 word positions.
After using two of five slots, call four on the five-line bird count
received 429. The first three receipts remained available. No partial
text, image or geometry was returned. The second issuer still had all
five slots. This is an isolated test, with no changes to normal quotas.

## Independent line review and gateway comparison

At `4aa4064`, 136 Reader tests passed. Independent review confirmed 16
contract and line tests, nine client tests and ten tests on the original
gateway revision. Both data files regenerated byte for byte. The reviewer
independently checked 937,750 source pixels, 28 crop inputs and 110 word
labels. Both callers had the correct 276 line and word mappings combined,
56 receipts, 12 unique page nonces and 672 scripted tokens in total.
All 156 source, name and turn mismatches, 3,080 wrong versions and 2,872
foreign parts were refused. Additional checks included 16 transport
cases and six interruptions or denials on the fourth crop.

The expanded drill checks line-specific text in records and logs, and
cancels a five-line request while the fourth model call is in flight.
The first three calls each charged 12 and the fourth retained its 4,659
reservation. The fifth never ran. Compare a failure before dispatch by
stopping the private server after readiness. Both gateway revisions
returned 502 with an acknowledged ID, no revision and zero daily charge.
The baseline kept the 4,912-token minute reservation. The newer gateway
released it. The CLI verifies these distinct outcomes on each revision.

Independent comparison at `e57006e` passed all 12 checks on each gateway
revision plus the 16 contract and nine TLS client tests. With a 4,912
token allowance, the second attempt after a failed connection reached
the newer gateway and returned another 502. On the baseline it returned
429. Both callers' fourth-crop cancellations charged 4,695 in each window.
The reviewer found a test gap for escaped Bangla text stored inside a
record string. Serialising the record twice hid the escape sequences.
A nested-record test reproduced this. The privacy check now examines the
individual values before serialisation. Neither run found an actual leak.

Independent review of `6471416` reproduced all 18 missed escaped Bangla
cases at `e57006e`. The revised checks caught all 28 labels and 1,008
additional insertions per gateway revision. These covered 896 nested
record keys and values, including lists and tuples, and 112 log cases.
All 49 tests passed across the 16 contract checks, nine TLS client checks
and 12 gateway checks on each revision. For each revision, all 26 sets of
actual records and logs were clean. All 52 binds and 231 connections
observed per revision used IPv4 loopback.

### Separate report from the gateway project

The gateway team also reported a seven-minute-window trial of its packaged
`b4fc4563b1` with Reader `4aa4064`, file-backed records and scripted replies.
At three calls per minute all 12 pages stopped before dispatch. Five calls
per minute in that test allowed 56 crops and 220 word boxes, with 122,398
tokens reserved per caller across the six pages. In the seventh window
one caller used two slots before beginning a five-line page. Its fourth
crop received 429. Receipts survived without partial text. The other
caller completed all five. This separate test changed no deployment,
grant or normal quota.

## Check the stored ink without rebuilding fonts

The [original line pages](../bench/line_pages/README.md) name the tools
used to generate them. At `47441fd` the system Python reproduced the
files. The separate benchmark environment with Pillow 13.0.0, RAQM
0.11.0 and FreeType 2.14.3 stopped on a pixel mismatch for `en-walk`.
That refusal is correct. Keep the existing pages, independent labels,
input digests, generators, reader and gateway code unchanged.

Add a standard-library test that always checks the 110 stand-in word
rectangles, even without fonts or Pillow. Verify the stored hash of the
labels, source images and crop identities. Require tight bounds, reading
order, line membership, coverage of all ink and no duplicate ownership
on each prepared raster. Include a negative check for a pixel missed on
an edge. Keep the independent font regeneration test separate and run
it in the documented reference environment. Never ignore a mismatch in
an attempted reconstruction. Record the results for all three environments.

Independent plan review at `68c9481` counted 937,750 prepared pixels.
Of the 99,648 ink pixels, 23,317 would be missed by a threshold at 128.
Use every value except white. Moving each of the 440 box edges inward
by one pixel lost ink. On the fourth line of the bird count, the
second word would lose just one pixel at (313, 170) with grey value
253. The new test includes this example and verifies the original
labels without invoking a font renderer. The automatic reproduction
test checks its tools before starting and skips with a reason when
they are unavailable. An attempted rebuild still fails on any difference.

Independent review at `55a6f28` passed all seven targeted tests on
the reference system. The benchmark environment and Python without
site packages each passed six and skipped only font regeneration.
Without Pillow, the two new tests verified 110 rectangles around
99,648 ink pixels. Moving any of the 440 edges inward by one pixel
failed the independent check. The reference renderer reproduced both
files byte for byte and detected a changed pixel and changes to either
file. An explicit rebuild on the other renderer still rejected
`en-walk`. The frozen files and generators did not change.

The full Reader suite passed 156 tests on the reference system, 155
with one skip in the benchmark environment, and 138 with 18 optional
skips using only the standard library.
