# Showing a Reader result in digidoc and DataMesh

This is a proposed screen and test specification for the two product
teams. The [offline viewer](ui.md) demonstrates word selection using
invented documents. It has no sign-in, product data or live reader.
Build the following checks into each product before enabling reads.

The [document reviewer](review-ui.md) adds multi-page navigation,
field and cell outlines, source word links and numeric observations.
The [scripted trial](review-trial.md) supplies JSON for both caller
identities. Its self-contained HTML embeds all source pages. Only use
it for the synthetic examples. A product must filter the data before
building an authorised view.

## One document, two workflows

| Product | What the user sees | What the product owns |
| --- | --- | --- |
| digidoc | Open a permitted work item, inspect a word against its source and see any review request separately. Keep a correction beside the observed text. | Intake, the public API (AIX-009), thresholds, quality verdict (AIX-003), corrections, approvals and audit |
| DataMesh, milestone 26 | Open a permitted search hit or table entry and follow its source to the page. If a source image is restricted, omit it and its thumbnails. | Original documents, governed text tables, sensitivity, access and retention. Filter by permission **before** ranking, counting or making snippets. |

Both products authenticate the user and check the requested action on
the server. The product backend calls the internal reader. Never expose
gateway credentials or trust a browser-supplied caller identity. The lab
selector `X-Test-Caller` has no authority. Keep the original in the
product and render the reading copy separately.

For text-only permission, filter the response **on the product server**
before delivery. Omit original pixels, `reading_copy.image_base64`,
thumbnails, rendered crops, image URLs and download links. Check access
again on any image or export endpoint. Hiding a control cannot remove
bytes already sent to a browser.

## Bind the response before drawing

1. On a new attempt, clear the preceding reading, selections, overlays,
   copy dialogs and notices. Bind the request to the current signed-in
   session, installation, product, feature, document ID and accepted
   version, page, operation, settings and a fresh call ID. Keep this
   context in the product. The lab reply echoes only some of it.
2. Match the call and correlation IDs and verify the expected protocol,
   page and copy versions on success. Validate the entire response before displaying
   any part. Recheck that this view is still current and permitted after
   each asynchronous step, including image decoding. Discard late
   responses even if the user has reopened the same page.
3. Select by the bound result, line index and word index. Two words can
   have identical text. Render the original string as a text node, preserve
   spacing, digits and combining signs, and keep corrections separate.
   Changing the interface language changes only labels.

### Worked example

In the [example request](../tests/fixtures/request.json) for version
`v1`, the [success reply](../tests/fixtures/response.json) has call
`first`, correlation `group-1` and page 1. Select
`lines[1].words[0]`. The text is **শিক্ষা**, script `Bengali`, score
`0.87`, box `[11, 60, 72, 87]` on `original-v1`. This is a scripted word
score. It gives no accuracy guarantee or review decision. Geometric
overlap, when available, is a separate measurement.

Bounds are integer pixels from the top left, excluding the right and
bottom edges. On the 320 × 168 source this box is 61 × 27 pixels.
With the image displayed at 640 × 336 and its content beginning at
(16, 24), draw at (38, 144) with size 122 × 54 in CSS pixels. Scale
each axis by displayed content size divided by source size. Account for
letterboxing and scrolling. Recalculate when the image or layout changes.

For a separate 90° clockwise preparation of the same raster, these
pixels occupy `[81, 11, 108, 72]` on the 168 × 320 copy. The example
reply itself has no rotated copy. For [lab-2](../README.md#rotation-and-box-agreement)
apply the recorded inverse turn when needed. For lab-3 and lab-4 use
`box` on the reading copy and `original_box` on the original. The reader
has already added each crop offset. The [scan transform](plan-4.md)
can enclose extra paper on the original. Suppress unsupported overlays.
Local ink regions and input crops alone provide no word locations.

### Reviewing a printed number

In the [scripted digit example](digits.md), select **Entry pass**.
The reading is `00872` at a simulated score of 0.9991. The separate
shape comparison suggests `00৪72`, whose decimal sequence is `00472`.
Highlight the third character in both strings. Keep the score on the
original, keep all leading zeroes and show the alternative only for
the selected occurrence. The original remains the text returned by
Reader. A product can record a human correction separately.

Match the comparison to the current page and copy version, then to the
zero-based line and word indices. Mark the differing characters in the
text. Use the word box on the image. The check supplies no character
locations. Recompute the overlay after a language, layout or zoom change.
If a comparison is missing or cannot be linked, suppress its suggestion.
If a line and its words disagree, preserve the discrepancy.

| Exercise | What the screen should make clear |
| --- | --- |
| `০০৭` versus `007` | Both have decimal sequence `007`. They are different transcriptions. |
| One expected code returned in two pieces | Even when every piece agrees, the field boundary is unresolved. Keep both positions. Never join their scores. |
| One selected rectangle covers two codes | A one-word reading can merge them. Show the whole permitted rectangle and its word box separately. Avoid presenting either code as verified. |
| No comparison, a faint sample or an omitted word | Leave the original visible where permitted. Show no approval mark. |

Keep any suggestion out of the original-text copy action and out of
automatic replacement in governed search text. The product controls
who can see each value, its image and a recorded correction.
Use the [offline example](digits.md#link-one-fixed-length-code) to
exercise word lookup in a known, fixed-length code area.

## What to show when a read stops

| State | Screen behaviour |
| --- | --- |
| Waiting | Show progress for this request only. Offer cancellation. |
| [Invalid image](../tests/fixtures/error.json), unsupported scan or missing lines | Show “This page could not be read.” / “এই পাতাটি পড়া যায়নি।” Offer an authorised way to supply a new page. |
| Timeout, gateway refusal, invalid evidence or unknown reply | Show “Reading unavailable.” / “এখন পড়া যাচ্ছে না।” No partial transcript, image from the reply, highlight or copy action. Keep verified receipts and usage in the product’s restricted audit trail. |
| Cancelled, superseded or closed | Invalidate the view immediately, cancel pending work where possible and discard late completions. A dispatched call may still incur a charge. |
| Access lost or account changed | Clear the document and derived data including thumbnails, search hits, selections and pending downloads. Close open dialogs. Announce “Access unavailable.” / “প্রবেশাধিকার নেই।” Return focus to a permitted screen. |

Current lab calls succeed or fail for the **entire page**. A failed
fourth crop cannot produce a three-line transcript. For a future batch
with explicit partial success, identify failed pages or fields in place.
Show only independently validated and permitted results. Preserve page
order and label the batch incomplete. Never fill gaps from an older run.

For an authorised retry of unchanged work, the product reuses its
idempotency key and correlation ID with a fresh call ID. Check the
[input and settings](design.md#one-call-or-a-job-with-a-number) and save at most one
result. A changed version starts new work. Never retry automatically
through another model or expose provider errors.

## Interaction and acceptance

Keep the page beside the transcript on desktop and above it on a narrow
screen. Tab to the transcript, move with arrow keys, use Enter or Space
to select, and keep the selected word visible on both sides. Label it
with its line, position and text. Make focus and selection distinguishable
without colour. Escape closes a dialog and returns focus to its opener
if still permitted. Announce progress and errors in the interface language.

Allow copying only on an explicit action with current permission for that
content. Recheck before writing. A denied copy must never open a fallback
containing restricted text. Ignore stale callbacks. A completed system
clipboard write cannot be recalled. Keep document content out of browser
storage, analytics, URLs and diagnostic logs.

Run this minimum set in **each product** with synthetic data.

| Exercise | Required observation |
| --- | --- |
| Select the example, duplicate a word, zoom, turn and resize | Correct occurrence and bounds each time, exact text on a permitted copy |
| Keyboard, screen reader and narrow screen in each language | Spoken context, visible focus and selection, no lost controls |
| Missing score, wrong page, unknown copy, fourth-crop refusal and timeout | No stale or partial content, separate authorised accounting |
| Complete A after B, reopen A, switch accounts, revoke access during image load or copy | No data from the previous view, including dialogs and announcements |
| Two installations use the same identifiers, then retry twice | Separate permissions and records, one saved result per logical submission |
| Permit text but restrict images | Inspect the browser response and the screen. Neither contains original or derived pixels, image links or downloads. Direct retrieval is denied. |
| Restrict a search hit or a work item | No disallowed counts, snippets, source pixels or actions. Decisions remain in the owning product. |
