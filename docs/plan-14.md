# Cross-checks for the printed review trial

Start from the four-part [review trial](plan-13.md) at `284f2ed`.
Test the distinction between matching positions, transcript accuracy,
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

## Independent Codex review

Three reviewers examined the plan at `5bf9161` before scoring. Seven
in-memory controls passed. The reviewers agreed on grouping each
encoding separately, hashing all anonymous decisions before reading
labels, checking each repeated crop in its own source frame and
leaving empty observations without an invented box. They asked for
bounded edit work, explicit blank insertions and undefined rates, and
comparison with the original unique-pair scoring rule. Their grid
review required the correct outer table region and both a miss and
an extra for a displaced cell. They also asked for independent storage,
focus and browser checks.

### 1.1 Transcript diagnostics

The [scorer](../bench/pilot/text.py) at `e62a7e7` passed nine new
tests on all three Python setups. The implementation checks included
3,969 exhaustive short pairs, 30 longer pairs, dense 2,048-token
comparisons and a 500-page comparison with the earlier scoring fields.
The original counts, events and bootstrap results were unchanged.

An independent review at `9b9263d` passed 5,000 more edit comparisons and
240 invented pages, 80 of them Bangla. It verified the segmenter pin
and found a Git path in the error stream when the optional repository
was unusable. At `4ad3dd6` all 34 targeted tests passed. Six failure
probes printed only the generic error and no output data. Five
successful outputs were unchanged byte for byte. A mismatched hash
stopped the optional comparison before execution.

### 1.2 Cell and value accounting

The [audit](../trials/review/audit.py) at `41ff787` passed 12 tests
and 216 combined fault cases. An independent review at `9b9263d`
reproduced the results on 500 generated pages with 774 grids and
7,338 cells. These included 22 failed pages, 74 unresolved grids and
395 unresolved cells. The reviewer found that copied evidence with
stale page numbers, a boolean in place of a score or a float in place
of an integer could still earn exact credit. A retained outline on
an unsuccessful search also needed a frame check.

Revision `b74fb53` validates the page, copy version, outlines and
typed word evidence in both audits. The implementation passed 17
tests and 1,548 generated checks. The independent reviewer repeated
the 17 tests, the 500 controls and 214 evidence checks. Both audits
agreed on all 49 cells in both scripts. A corrupt word loses value
credit without changing an independently correct cell location.

### 2. Sealed format replay

The [adapter](../bench/pilot/formats.py) at `bd17790` and the
transcript scorer were frozen together at `9b9263d`. All five
adapter tests passed on the primary setup. Four ran without site
packages, which omitted the JPEG test. The reviewer checked 1,500
independent orientation cases, five failures before label access,
130 altered preparation and geometry cases, 192 repeated positions
and three budget failures.

The two image installations produced identical
[aggregate results](../bench/pilot/formats.md) from 336 anonymous
decisions and 768 occurrences. A second implementation checked
upright integer overlaps, line unions, transcript edits and full
warning containment. It reproduced 2,677 exact words, 117 exact
pages and 373 exact numbers. Both runs retained the eleven wrong
numbers. Marking only the observed words left eight errors **without
full coverage**. Compact sorted JSON without a newline had SHA-256
`68e709df38ef7a76c84958c63a5f839b42c9bb3bb12728fb347a3f31f75d4f0c`.
The study was read only. No settings or thresholds were fitted.

### 3. Reviewer and browser checks

The optional [WebKitGTK test](../ui/review/check_webkit.py) at
`9b9263d` exercised both languages, all pages and both image frames.
Deliberately shifting or hiding outlines failed the test. A separate
reviewer also confirmed detection of a one-pixel shift, a blocked
arrow key and retained browser storage.

The independent review of `2011dce` found generic issue headings,
a clipped split code that failed projection and an orphaned label
that could be mistaken for a value. The fixes at `97d41b3` use
specific bilingual headings, preserve each unresolved table search
and link printed labels separately. They give crossing evidence
priority over a split headline at the same position. Complete
observations remain available in JSON.

The recheck passed 23 focused tests, 972 label cases, 48 boundary
cases, 16 two-table cases, five title checks and 32 language and
position checks. In 48 further fused-label variants, the reviewer
confirmed rejection of 192 wrong occurrences and 34 malformed
links. Browser probes covered 288 table issue labels and 24 two-way
label jumps by mouse or touch. The full runs checked 6,304 positions
at four Chromium sizes and 4,728 keyboard selections at three
WebKitGTK 2.52.6 sizes. GTK emitted offscreen X11 warnings. The checks
did not measure physical devices or screen-reader speech.

## Guide and final regression

An independent Codex review of the [guide](review-trial.md) and
related documents at `6827896` checked 157 local links including 32
anchors, parsed 14 shell and three Python examples, reproduced both
reports and verified 12 payload hashes and the four archived rows.
Two shifted-box controls distinguished overlap of 0.5 from 0.412.
The roadmap now states the word matching threshold explicitly. The
guide describes cleanup after a failed export as best effort.

The full suite at `6827896` used `-B -m unittest discover -s tests -v`
on the lab machine. All 377 tests were collected in each environment.

| Python environment | Passed | Skipped | Time |
| --- | ---: | ---: | ---: |
| Primary, Pillow 10.2.0 | 377 | 0 | 68.485 s |
| Alternate, Pillow 13.0.0 | 376 | 1 | 63.415 s |
| Primary with `-S` | 309 | 68 | 21.963 s |

The alternate installation skipped the older crop regeneration
test pinned to the primary font and image versions. The standard
library run omitted tests requiring optional packages.

Both exported controls used one source roster and 12 distinct
successful call IDs and receipts across the two builds. All 12
payload digests, file permissions and full pinned re-scores passed.
The faulty example had 99 links to word occurrences and the clean
control had 91. Both had another 17 links to printed labels. The
primary HTML regenerated byte for byte from its own review JSON and
passed both browser suites. Random request IDs make separate HTML
builds differ. A fresh alternate build reproduced all per-page and
grouped scores, events and structure checks despite a different
source digest. No archived study inputs entered either preview.

At `dbe077c` the final independent documentation check found no
remaining issue. It resolved 344 local links including 71 anchors
across 46 Markdown files and parsed 34 shell and four Python blocks.
The reviewer confirmed both wording changes, both fresh exports,
all 12 hashes, the occurrence links in each coordinate system and
six CLI controls including the refusal of incorrect pins. The default
HTML reproduced byte for byte from its own JSON.
