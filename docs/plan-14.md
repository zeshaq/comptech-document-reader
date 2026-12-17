# Cross-checks for the printed review trial

Start from the four-part [review trial](plan-13.md) at `284f2ed`.
Test the distinction between exact placement, transcript accuracy,
correct table boundaries and numeric errors that a caller could miss.
Keep all application contracts, model settings and the original lab
data unchanged.

## 1. Measure transcripts and grids

1. In the [pilot evaluator](../bench/pilot/), count raw transcript
   word edits as a separate diagnostic. Use NFC, whitespace tokens
   and unit edit cost. Keep punctuation and digit script. Compare
   whole pages in reading order, including lost and extra lines.
   Pool edits and reference counts before dividing, report additions
   on blank pages and keep zero-denominator rates null.
   Separately support Bangla cluster diagnostics on pages explicitly
   labelled `bn`, with the existing pinned Bengali AI segmenter and
   hand-checked conjunct cases. Describe the limits of that segmenter.
   Mixed pages need labelled spans for a language-specific error rate.
   Do not guess a span language or load sibling code on the default path.
2. For the six invented pages, report structural precision and recall
   separately from cell text and the full value checks. Match declared
   tables by identity and region on the page. Count each cell once by
   position, span and bounds, including blank cells. Count missing,
   extra and unresolved detections. Exercise a damaged boundary with a
   correct value, a wrong conversion in an intact grid and a failed read.

## 2. Verify the evaluator with archived recognition

Run an **aggregate-only retrospective check** of the already evaluated,
invented [format study](../bench/digits/) at Bengali AI `9ac2477`.
Use only the same local, hash-pinned observations, crops, stage and
originals. No customer data, other studies, training, scoring changes
based on this panel, new recognizer call or live connection.

- Freeze the adapter, metrics and checks before scoring. Verify the
  existing pins with `bench.digits.replay`. Commit in memory to all
  336 anonymous crop decisions before opening the reference ledger.
  Verify the original document and the selected render, preparation
  and all 768 occurrences. Use every page.
- Compare 32 underlying bilingual notices separately in each of PNG,
  scanned PDF, JPEG and TIFF. These are dependent encodings. PNG and
  TIFF reuse observations. For each, take actual word bounds and
  letters, preserving order, and trace them to the stored or displayed
  grid. Use the union of observed words and space-joined text per crop
  for line diagnostics. These derived lines do not demonstrate native
  line evidence.
- Run once without warnings and once with only the unchanged visual
  comparison's explicit differences marked at the actual word boxes.
  Keep the strict full-containment rule. Report raw exact words, lines,
  pages, transcript edits, complete numeric fields and silent errors.
  Never substitute a suggestion. This illustrative warning rule grants
  no authority to release or correct a value.
- Confirm the raw counts against the earlier study. Explain discrepancies.
  Keep individual results, identifiers, pages and readings out of Git and
  the HTML. Report study totals and reproducibility digests only.

## 3. Inspect the actual local viewer

Check the final HTML beyond the Chromium tests in the lab's second
available browser engine. Exercise both languages, narrow and wide
layouts, multi-page navigation, both image frames, keyboard controls
and privacy. Keep any temporary inspection material local. Record
visible limitations and the exact test scope.

Obtain independent Codex review of the plan and the finished work.
Record pins, findings, remedies and results. Rerun the project's
regression suite. No production or Gateway changes.
