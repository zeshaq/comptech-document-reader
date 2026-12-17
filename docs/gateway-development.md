# Development gateway proposal

**Live reader integration is blocked.** Keep the [first build](plan-1.md) on its offline
stand-in. The [example rules](../config/gateway-signin.dev.example.yaml) cover
local access only. The separate [Anthropic experiment](../trials/printed/)
provides comparison data. It did not test the gateway.

## Signed local proof · 17 December 2026

The [Reader trial](plan-5.md) uses a separate client and temporary signed
identities for north digidoc and south DataMesh. Its [drill](plan-5.md#run-both-https-hops)
pins the gateway's opt-in synthetic route at `b4fc4563b1` or the earlier
`de75435d9a`. Both passed on five whole-page versions and all 28 printed
line crops for each caller. The Reader validates the gateway call ID,
revision, usage and native evidence envelope. The private server returns
prewritten positions and scores. A caller cannot use text-only OCR as
positioned evidence.

Both trial issuers have separate limits and in-memory keepers. The client
checks the total page cost before sending any crop. Three requests per
minute cannot fit any of the six pages. Only the isolated test grants
five in a fresh window. The live gateway, original Reader lab and
example policies are unchanged. Deployment, a suitable model, approved
identity and quota settings, and durable records need separate checks.

### Isolated budget and recovery check

Gateway reported a separate local CPU run at test revision `38b6b327f4`,
runtime `b4fc4563b1` and Reader `a600ef3`. Its isolated TCP relay
preserved the client's end-to-end TLS certificate and address checks.
Each synthetic issuer had a limit of ten requests and 80,000 tokens
per minute. Each completed crop used 12 simulated tokens. All 72
fresh-window ordered page-pair preflights fit.
The six pages for each caller retained their scripted word positions.
For each caller, the eleventh request returned 429 without a receipt
or charge. Reader retained receipts for the preceding two completed
crops and discarded the partial reading.
Cancellation and expiry of the page deadline closed the
upstream request on crop four. The test recorded 78 distinct dispatches
and 156 call records, one before and one after each dispatch. Event
and refusal entries were separate. Both authorizations were revoked
before restart and remained revoked afterward.

A separate response test accepted 262,144 cumulative bytes and
rejected 262,145. All four charges matched the records. Reader kept
four IDs and three validated usage entries on the oversized case.
This was a scripted test. It changed no shared quota, signed Reader
profile, deployed endpoint or live permission.

## Earlier gateway baseline

Source reviewed at `comptech-ai-gateway` revision `bd35eb84c6`, under
`gateway/comptech/` unless stated otherwise. This describes the Comptech
image. The gateway repository's root README describes a different CD image,
so check the running image and policy before assuming parity on OpenShift.

| Boundary | Current behaviour and gap |
| --- | --- |
| Request | `request_filter.py` accepts authenticated JSON at `POST /v1/chat/completions`. `body_rules.py` permits text parts and JSON response formats. Inline `image_url` parts and top-level `metadata` each fail with 400. The sample `model-server/compose.yaml` also sets `--language-model-only`. |
| Model | `model_rules.py` permits declaring a `hosted` model but rejects hosted defaults and application grants at startup pending masking and a recorded decision. `guard.py`, `checks.py` and `egress.py` restrict models to private, approved `hosted_vllm/` endpoints. That prefix names a provider adapter. It grants no hosted access. |
| Trace | The filter drops custom request and response headers. `records.py` links records by platform, `start_up_id` and `call`. It lacks a reader call ID, correlation ID and model revision. A completion ID cannot establish the gateway record link. |

The [lab reader](../reader/engine.py) sends no bearer token. It expects
`scripted-ocr`, a `model_version` of `fake-1` and a completion ID matching
`x-request-id` when present. Live use needs an authenticated client and an
agreed response contract. Changing the endpoint alone would fail.

### Offline compatibility check · 17 December 2026

With reader `7fa15c4` and gateway `bd35eb84c6`, we passed the decoded
`reader.engine.payload` for `tests/fixtures/request.json` and the original
copy version to `body_rules.check_body("chat", body)`. The full request
failed on `metadata`. Removing that field in memory exposed the rejection
of the inline PNG. Removing the image too left a text control that passed.
These controls isolate two independent blockers. Keep both fields in the
reader request. This check used no network and did not exercise authentication,
model grants or call records.

## Lab configuration

Mount the example read-only and set `COMPTECH_GW_SIGNIN_FILE` to its path.
Supply public key files and a separate records volume. Replace the sample issuers with trusted
lab issuers that issue the required service-account claims. Use one issuer per
installation and product, one registered application per feature. Bind the
verified caller to that application before forwarding. Authenticate with its
short-lived OIDC bearer token. Reject conflicting identity claims.

The example matches the bundled `local-model` and
`COMPTECH_GW_MODEL_API_BASE=http://10.248.1.20:8000/v1` in the sample stack.
Keep the master and record keys in the gateway. Share a separate model key
only with the private model server. Keep records separate and text retention off.
Run one gateway process because limits are in memory. The sample quotas are
per application. For one answer the gateway initially reserves half the JSON
bytes rounded up plus the answer token limit. Include base64 overhead when
testing `COMPTECH_GW_MAX_BODY_BYTES` and token quotas.

## Proposed sequence and acceptance checks

1. **Prove the boundary offline.** Have the gateway support one bounded inline
   PNG and reject remote URLs, files, redirects and extra parts. Add validated
   reader version, trace IDs, policy and sensitivity to the gateway record,
   keeping these out of provider prompts. Return a stable gateway call ID
   and actual model revision. Verify correlation on concurrent calls, failures
   and retries. Test wrong token (401), unapproved application or model (403),
   quota exhaustion (429) and unavailable write-ahead keeper (503). Verify zero
   model calls for refusals and no cross-caller charges or content in logs.
2. **Gateway-mediated synthetic Anthropic trial.** Follow the gateway's
   `docs/comptech/plan-step-5.md` masking and decision requirements. After
   the gateway supports this, grant only a dedicated `reader-synthetic`
   application the `reader-anthropic-dev` model with `kind: hosted` via an
   approved private relay. Pin its revision and keep the default grant empty.
   Retain the offline policy for both sample applications. Only the relay holds
   the provider credential and can reach the approved provider. Record usage
   and set an expiry. Allow only reviewed [fixture](../trials/printed/) and
   prompt digests at the gateway. Prove that changed bytes, arbitrary text,
   ordinary callers and an expired grant cannot reach the relay. Record model
   kind, version, usage, cost and outcome. Revoke the grant after the run.
3. **OpenShift trial.** Repeat the same cases through the gateway with a pinned
   vision model running privately as `own`. Match the model name and service
   host and port in both engine settings and rules. Verify with network policy
   and observed traffic that only the gateway reaches the model and neither
   workload can reach hosted services. Stop the model and confirm a controlled
   failure with no fallback.

For each live run report Bangla grapheme and English word errors separately,
check boxes against the original pixels, and report missing or invalid evidence.
Reject absent positions or scores. Treat self-reported confidence as uncalibrated.
Keep scripted results separate from both trials.

## Printed line coordination · 17 December 2026

The [second reader lab](plan-2.md) keeps the local simulated protocol.
Each crop carries the page's unchanged call ID, correlation ID, identity,
policy and sensitivity, plus a zero-based `line_index` and a distinct
`copy_version`. A rotated page uses a version of the form
`contrast-v1-cw90-line-v1-<32 random hex digits>-0`. The model must echo
the supplied version. The gateway must distinguish every billed attempt.

The proposed authenticated profile uses a gateway-owned
`X-Comptech-Call-ID` on recorded attempts and a verified
`X-Comptech-Model-Revision` on success. Keep these separate from the
completion ID and `x-request-id`. A proposed `X-Comptech-Deadline-Ms`
carries an absolute Unix millisecond deadline, bounded locally. Those
headers do not exist in the current reader exchange.

The six new pages need four or five calls each. The example limit of three
calls per minute would reject call four on every page. In a separate
offline check, Bengali AI `5df4d308` used its `eval/reader_preflight.py`
with reader `95ab266`, gateway `bd35eb84c6`, 32-character IDs, inline PNGs
and a 2,048-token answer limit. We independently reproduced these estimates
with reader `528dd6a`.

| Example application | Initial tokens per page | Total initial tokens for 28 crops |
| --- | ---: | ---: |
| digidoc north AIX-020 | 16,782–22,974 | 121,754 |
| DataMesh south AIX-021 | 16,786–22,979 | 121,782 |

These are sums of initial reservations before usage corrections. Each
page fits the example 80,000-token minute budget by itself. The short
text-only offline experiments used 5,330 tokens for the base and 5,334
for v1 over all crops. Their different prompt and output format cannot
predict usage for structured replies.

With the synthetic-only model name, exact request sizes in the new trial
give 122,398 initial tokens per caller across 28 crops in separate windows.
See [the complete line check](plan-5.md#line-trial). Coordinate a dedicated
test grant or a different batching contract before enabling a live route.
The sample configuration has no live grant. The gateway's current weight
policy limits deployment to approved Apache 2.0 or MIT weights. Both
CC BY-SA OCR checkpoints stay in offline evaluation. A real endpoint
also needs reliable word positions and scores.
