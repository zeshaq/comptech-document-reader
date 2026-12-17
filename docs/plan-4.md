# Scanned lines in the loopback lab

**Decision to test.** The [frozen comparison](plan-3.md#frozen-comparison)
at `adeab3f` recovered all 432 synthetic lines and 1,897 of 2,028 one-to-one
word pairs with the scan method. The simpler dark-bounds control had ten
more pairs on clean pages. A few non-text patterns produced plausible
crops. Test a separate, explicit scan operation while keeping both earlier
operations. These measurements say nothing about transcription accuracy.

## Scope and exchange

Start at `e1bb7e3`. Keep lab-2 `printed` and lab-3 `printed-lines` unchanged.
Add lab-4 `scan-lines` to the same loopback endpoint. Require `prepare` set to
true. Accept only the existing synthetic selectors, scripted gateway,
greyscale PNG format and explicit quarter turns. Leave the scan detector,
its comparison, inputs and settings frozen. No new document source or
live integration.

1. Pass the decoded pixels and the caller's quarter turn to the frozen
   scan preparation code. Check the same deadline and disconnect signal
   between stages, including before dispatch. Enforce the original upload
   limit, padded raster and copy limits, 32 lines and 1,024 regions before
   the first call. Empty crops, excess lines or regions, invalid images
   and unsupported foreground must fail the entire page. Report HTTP 422
   with stable codes. Preserve 400 on invalid requests, 403 for caller
   mismatch and 504 for timeout. Send no image on preflight failure.
2. Return the actual prepared PNG with `width`, padded `height`, `clockwise`,
   candidate `regions`, `line_crops`, page and coordinate keys. Set a
   distinct `copy_version` containing the turn and signed correction.
   Include a `transform` object with `kind` equal to
   `column-shift-v1`, `upright_width`, `upright_height` and signed
   integer `rise`. Use the [exact shift definition](plan-3.md#measurement-rules-after-review).
   The page version names the process. Each crop gets a fresh page nonce
   and zero-based line index as in lab-3.
3. Send the precise full-width, disjoint crop PNGs in order with lab-4
   metadata. Keep raw confidence, text, decoding and single-line evidence
   requirements. Lift validated boxes to the reading copy and return
   `original_box` for each line and word using the exact inverse. Clip
   padding from a mixed box. Reject evidence wholly in padding as
   `invalid_reply`. An enclosing source box can contain additional pixels.
   Compare geometric overlap in copy coordinates only.
4. Reuse the two-second maximum deadline, 256 KiB total reply body budget,
   caller identity, trace, model and per-crop usage rules. Record observed
   gateway IDs, and usage for accepted replies only. Failure returns no
   partial readings, images or geometry. No automatic retry or fallback.

## Acceptance and viewer

Test through loopback HTTP with fresh invented pixels at both signs and all
quarter turns. Independently verify the page and crop bytes, trace, order,
versions, source boxes and alignment. Test a clipped one-pixel box,
padding-only evidence, incorrect versions, late refusal, concurrent callers,
cancellation during preparation and after dispatch, exact limits, unsolicited
fields and preflight failures. Rerun both old suites and the offline browser
checks. Record independent Codex review of the plan and each finished step.

Extend the [offline viewer](ui.md) in a second step. Show a degraded
synthetic specimen and its actual lab-4 copy. Make it possible to inspect
the same word on both images and see the movement. Label scripted readings,
reference positions and local candidates separately. For this specimen
the labelled ink should be derived from independent layers on the source
and transformed pixel by pixel. Identify source envelopes as such. Retain
the archival examples and current controls. No private inputs or models.

## Independent plan review

Review of `fad759c` passed 58 earlier reader, transport, geometry and UI
tests and the three-size browser checks. The reviewer reproduced the
[frozen scan results](../bench/scans/README.md), checked 9,168 receipt
IDs and found that undoing just the turn misplaces 1,472 of 1,984 test
points. Use the complete transform for every word and line. A two-pixel
box touching padding can map to one pixel. Padding-only evidence is an
invalid reply even when the enclosing line is valid.

The page version is `scan-v1-cw{turn}-r{rise}`, with an explicit minus
only when negative. Use `scan-line-v1-{nonce}-{index}` for crops with a
fresh 32-character hexadecimal nonce per page. Keep the turn and rise
out of the scripted gateway's receipt IDs since they survive failure.
Reject extra request and evidence fields. The outer completion envelope
may include unused provider fields, which the lab discards. Reuse the
encoded reading copy for any full-page crop. The review found a 628,398
byte upload with a 1,212,512 byte prepared crop. No upload decoder should
be applied a second time.

For the viewer, use the actual reported source envelope and independently
measure the source reference. Inverting the reference's copy rectangle can
produce a larger box than the labelled source ink. Read the unpadded source
size from the transform. Keep scores, source names and initial word
selection specific to each sample. Label copy-space overlap explicitly.

## Engine review

At `58acdc9` both complete runs passed 116 tests. The 11 lab-4 HTTP tests
passed twice more with site packages disabled. Independent Codex review
verified 36 pages over nine signed rises and four turns. All 144 lines
and 4,320 word rectangles matched the oracle, including 368 partly in
padding. Checks covered 136 late failures, six concurrent caller pairs,
eight deadline or disconnect cases, and 26 boundary cases. A prepared
crop larger than the upload limit passed without a second decode.

The review replayed 2,880 status and response pairs and 1,728 outbound
payloads for lab-2 and lab-3 against `fad759c`. They matched byte for byte
with a fixed nonce in the test harness. The working lab uses a fresh
nonce for each page.
