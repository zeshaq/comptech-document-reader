# Linking one printed code to word evidence

The [field study](../bench/fields/) and [comparison replay](plan-11.md)
exposed two opposite errors. The reader can split one printed code,
or a rectangle can cover more than one code. Agreement on a piece
does not resolve either problem.

## Offline caller example

Provide a small **local helper** for a caller that already knows a
rectangle should contain one fixed-length printed code. It operates on
an already validated, permitted, complete scripted lab response. It
neither requests new evidence nor changes the response. It cannot
verify the template, permissions, or whether OCR found everything.
Keep this outside HTTP request handling and the signed Gateway client.
Use only new invented controls and the existing lab fixtures.

1. Bind the caller's selection to the expected call, correlation,
   page, reading-copy version and pixel dimensions. Match the document
   version when the document route supplies one. The caller must bind
   an original PNG to the correct request. It also owns layout versions,
   authorisation, storage and the current view. Reject stale contexts,
   invalid rectangles and non-integer counts. Use top-left pixels with
   right and bottom excluded.
2. Collect **all** intersecting words, including text without digits.
   Preserve their line and word indices. Treat a crossing, zero or
   multiple words, a contradictory line, wrong length, absent comparison
   or inconclusive result as separate structural observations. A touching
   edge alone has zero area. Never assemble fragments, combine scores,
   or treat a missing word as evidence of a blank.
3. Link to the existing comparison only for a single contained word of
   the expected length with consistent line evidence and one matching,
   internally consistent agreement or alternative. Even this link
   asserts no field correctness. Return indices and a descriptive state.
   Copy no images, values, probabilities or suggestions. A missed second
   code, a wrong but plausible length, or an incorrectly placed form
   rectangle can still escape these checks.
4. Exercise both lab callers and routes, prepared and original reading
   copies, duplicate and conflicting references, split and merged cases,
   a high score, non-digits, leading zeroes, failed calls, omissions and
   edge contact. Show an executable caller example and limitations.
   Keep all model and service settings unchanged.

Record independent Codex reviews of the plan and completed helper,
including revision, findings and tests.

## Plan review

The independent reviewer at `154ba7e` checked four synthetic reading
grids and eight evidence cases. Use the word's reading-copy box, also
when source coordinates differ. Give a crossing precedence over multiple
words and retain every overlapping position. Compare the intersecting
line's entire token sequence independently of the capped numeric
conflicts. Never reconstruct a particular mixed spelling from the
decimal value and script label alone. Keep a valid letter alternative
with no observed decimal transcription.

## Implementation

The [local example](digits.md#link-one-fixed-length-code) uses the
existing lab fixtures on loopback. The whole selection linked word
(0, 0) to comparison 0. The clipped selection and wrong declared length
both withheld the link. All eight tests passed in both image environments.
Seven passed with one optional image skip under the standard library.
The integration test exercised both callers, original and prepared PNG,
and the second TIFF page with and without preparation. Eight scripted
reads made eight Gateway calls in total. The helper made none.

## Independent implementation review

At `bc5ec6b` the reviewer repeated the example and the tests on
both image installations and without site packages. All 52 extra
scripted cases linked the intended words across the two callers,
both routes, three operations and each quarter turn. Responses were
unchanged and no additional calls occurred. The reviewer rejected
360 stale contexts, 115 malformed area inputs and 49 inconsistent
reports or references. They checked 2,000 combinations of rectangle
geometry and all eight states and 132 positions across the two
reporting caps. No material issue remained for an intact, validated
reading. Original PNG dimensions must come from the bound request.

A separate pixel-set calculation matched all 3,582 area selections
on 300 invented pages. On both library versions, 56 checks of the
seven illustrated examples included four word links, two inconclusive
comparisons and one wrong length. No clipped, stale or multi-row
selection returned a comparison index.

The full regression at `bc5ec6b` passed all 267 tests on the primary
installation. Pillow 13 passed 266 and skipped one exact regeneration
that requires the earlier libraries. Without site packages 211 passed
and 56 optional tests skipped. Both JavaScript files passed syntax
checks and all 141 local links in the changed guides resolved.
