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
