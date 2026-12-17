# Printed lines · second lab build

The [first GPU trials](../bench/gpu-trials.md) found large omissions on
whole pages and very few errors after line splitting. The second pass used
the same four pages, so we need independent layouts. This step tests the
reader's part of AIX-002, AIX-020 and AIX-021. It does not release a model.

Start from `f3cbe4e`. Keep `operation: printed`, its response shape and its
single gateway call unchanged. Add an explicit `printed-lines` operation on
the same loopback lab endpoint with `prepare: true`. Give this operation
its own reader version. Only test identities and synthetic inputs are in
scope. Use the scripted gateway until real identity, model evidence and
accounting are available. Keep application traffic out of raw model tests.

## Layout and coordinates

1. Reuse the rotated and contrast-adjusted pixels. Find top-to-bottom ink
   bands on a light background using row projections. Start with the trial's
   four-pixel merge gap and ten-pixel padding. Clip at page edges and divide
   gaps so crops never overlap. Preserve small marks. Use full width with no
   resize. Do not let the word-region limit truncate or disable line finding.
2. Bound a page to 32 candidate lines in this lab. Reject an empty plan,
   a low-contrast page without usable regions or overflow before sending
   anything. No partial plans. Stay within the existing input, copy and
   pixel limits. No additional decoder dependencies.
3. Map a validated crop-local line and its words onto the reading copy and
   also the original page using the inverse quarter turn. Use half-open
   rectangles. Check containment, all four rotations, non-square images,
   one-pixel boxes, faded and detached marks and close lines. Distinguish
   local crop extents from model evidence. Measure overlap on the copy.
4. Freeze fresh synthetic English, Bangla and mixed layouts and independently
   labelled line extents. Check ordered one-to-one coverage, splits, merges,
   duplicates, leakage across crops and exact source pixels. Record limitations
   for skew, noise, columns, forms and touching lines. Keep these pages out of
   prompts, training and tuning. Report geometry separately from text accuracy.

## Lab exchange

1. Send one inline crop at a time. Carry the verified caller, trace, policy
   and reader version every time. Give each crop a distinct version within
   the page and require the matching version, page and exactly one line.
   Retain the strict word, script, confidence and evidence checks.
2. On success preserve raw readings in order. Include per-crop gateway IDs,
   usage and bounds and the page total. Reject duplicate IDs. On failure keep
   available call identifiers and validated usage, discard all partial text,
   return a fixed error and stop. Never retry or fall back to the whole page.
3. Use the existing absolute deadline across all calls, a shared 256 KiB
   gateway reply budget and the existing cancellation behaviour. Test
   overlapping products, malformed replies, refusal, timeout, disconnect,
   offline destinations, privacy and cleanup. No caller verdicts.
4. Run the full suite and archived offline checks. Record independent plan
   and code review findings, fixes and exact revisions. No downloads,
   hosted calls, new listeners outside loopback or changes to sibling repos.

## Independent plan review · 17 December 2026

At `d3909d7` the 38 baseline tests passed. Review found the scripted
gateway reused one ID per reader call and reproduced an integer overflow
when serializing the sum of two otherwise accepted token counts. Keep the
original call ID, use a random per-request crop version prefix with a line
index, and require a distinct gateway ID per reply. Bound each line's token
counts to signed 32-bit nonnegative values. Check the remaining reply budget
before connecting. Verify concurrent same-sized pages, the 80-character ID
limit, 4 and 5 blank rows, odd gaps, 32 and 33 lines, and rotated pixels
whose prepared PNG exceeds the upload limit.
