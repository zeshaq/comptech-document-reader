# Check printed identifiers in the offline Reader

Start at `0912773`. In Bengali AI's synthetic format study at `9ac2477`,
11 of 384 numeric strings were wrong across 128 renderings. Three
different identifiers account for those errors. Eight errors had word
and line scores of at least 0.99. Some mixed identifiers came back in
one script. A confidence or script filter alone would miss them.

Work towards [printed digit fidelity](roadmap.md#1-read-printed-pages)
and the digit portion of AIX-029. Preserve the exact OCR, scores and
positions. Only the caller can decide what to review or accept. Use
invented pages only. No learning, model calls, downloads, deployment,
customer data, retention or changes to the signed Gateway trial.

## 1. Compare the ink and freeze an offline evaluation

- Keep ASCII and Bengali digits as characters. Distinguish single and
  mixed scripts, retain leading zeroes and compare decimal strings
  without guessing values for letters, punctuation or unsupported digits.
- Compare bounded word pixels with fixed printed glyphs in locally
  installed Noto fonts. This is a narrow deterministic comparison.
  Include single-script and high-scoring readings and account for
  a digit read as a letter. Require clear visual separation from
  alternatives. Withhold suggestions on weak or ambiguous evidence.
  Report agreement, disagreement or an inconclusive check. Distinguish
  a script change from a value change. Never supply a confidence score
  or silently replace a character.
- Use fresh invented development strings to test fonts, sizes, noise,
  lossy conversion, real letters, difficult shapes, leading zeroes,
  blanks, boundaries and resource ceilings. Bound work and check for
  cancellation. Cache only the fixed references. Keep Pillow optional.
- Freeze the method, limits and scorer in Git before replay. Verify
  the original hashes. Give the checker only the saved crop pixels,
  word positions and raw readings. Keep the reference transcriptions,
  filenames, format and pairing out of its decisions. Compare in a
  separate pass. Count every occurrence including repeated crops,
  abstentions and correct controls. Report coverage, disagreements,
  useful alternatives, regressions, missed errors and exact strings
  and pages by format. Any substitution score is hypothetical.
  Never tune on this study. Record other independent checks separately.

## 2. Attach optional evidence to a completed lab read

Allow a strict boolean `check_digits` on the two loopback read routes
only. Absent or false preserves the response. Keep the Gateway requests,
accounting, identities and original evidence unchanged. Link each
comparison to a line and word on the verified reading copy so the caller
can use its existing source coordinates. Explain omissions and limits.
Respect the shared deadline, cancellation and no-partial-page rule.
Test both callers, all four encodings, preparation and rotations,
invalid requests, missing dependencies, bounded work and failures.

## 3. Show what a caller can do with the evidence

Publish a reproducible invented example, a local visual comparison,
the replay results, limitations and integration notes. Check the
example and run the existing suite, including the standard-library
configuration. Record independent Codex review of this plan and each
finished step with revisions, findings and tests. Keep original trials,
the model research, and the caller's acceptance policies separate.
General number parsing, amounts, dates, handwriting and production
accuracy remain open.

## Independent plan reviews

Two Codex reviewers checked `a600ef3`. The first checked 21 script
cases, 2,000 glyph samples and a valid 1,600-word reply with overlapping
boxes. Very small masks can coincide across digits. Use explicit digit
ranges, distinct alternatives, minimum sizes and cumulative limits
before copying pixels. Take the exact reading pixels already in memory.
Keep the shared signed request validator strict. Separate an expired
request from unavailable comparison tools.

The second reviewer required independent geometry matching, all missed
and extra readings and controls, false agreements, unsafe suggestions,
distinct identifiers and repeated formats. See the [scoring rules](../bench/digits/).
They sealed 52 other invented images with 102 comparisons, including
21 JPEG conversions. Regeneration and visual checks passed. Manifest
SHA-256 `020775f3e227cff0c62f3e315934420208e75851c903300d78e72febfd0aea69`.
Keep that material separate until the comparison has been committed.

## Step 1 review and freeze

Commit `cae6c930cd5be265c5cf147c67f9717b2489037c` fixed the method and
scorer before replay. Three independent Codex reviewers checked it.
All 17 targeted tests passed on both installed Pillow versions. The
standard library passed 12 with five optional image checks skipped.

- **Implementation.** The reviewer reproduced 3,040 development cases
  and 5,456 stress cases. They checked 400 descriptions, 7,600 changes,
  15 cancellation points, 1,500 geometry cases and 500 numeric counts.
  A 64-word, 256-character page took about 1.04 seconds cold and
  0.26 seconds warm. Test expiry during font rendering. Keep counters
  for numeric regressions separate from nonnumeric and extra suggestions.
- **Independent controls.** All 102 reports reproduced in reverse order
  in another process, with inputs unchanged. Of 72 numeric cases, 19
  agreed, 17 proposed the exact alternative and 36 were inconclusive.
  All 30 controls were left alone, including three with no numeric
  character to select. The method helped 17 of 36 errors. Every length
  error and every case using the alternate fonts remained unresolved.
- **Replay.** The reviewer verified all five digests, 336 PNGs and 768
  occurrences. A separate integer overlap calculation uniquely matched
  all 2,688 words, with minimum overlap 0.7401. All 92 aggregate checks
  and another 5,000 geometry tests passed. At most three numeric words,
  eight characters and 2,959 pixels were selected per page. The two
  installed Pillow versions and the review agreed on the decision digest
  `9107e90f2a1104c3b4e86294de9e20531b0c7c133ef40b79d107ac8ed2c4b846`.
  Ten of 11 errors had an exact suggestion. One remained inconclusive.
  There were no numeric regressions, suggestions on 2,304 other words
  or extra words. See the [retrospective results](../bench/digits/).

## Step 2 review

At `b2cbaa1` the independent reviewer passed 103 targeted tests,
32 signed-option rejection checks and 36 pixel and position checks.
With no optional packages 17 passed and nine skipped in the digit
suite. Concurrent first reads could render the same reference twice
and approach the two-second limit. At the 64-word ceiling both initial
pages timed out with receipts and no text. A local synchronization
experiment avoided the duplicate builds. Guard one fixed reference
set at a time and check cancellation before, during and after waiting.
This changes scheduling only. Preserve the frozen samples and decisions.

At `cea1a8c` the independent reviewer passed 105 targeted tests.
The digit subset without optional packages passed 18 and skipped ten.
Repeated concurrent pairs had exactly 168 cache misses for 168 sets.
One-word pages took 804–817 ms cold. The 64-word pairs took
1,473–1,534 ms cold and 746–761 ms warm. Four deliberately held
deadlines and four client disconnects left receipts without partial
evidence. No waiting request rendered a sample or released another
request's lock. The two subsequent reads succeeded. These are local
observations. The deadline still applies on slower machines.

## Step 3 demonstration

The [caller guide](digits.md) shows how to request the comparison,
inspect one word and build a bilingual example. All seven synthetic
codes, both languages and six browser widths passed offline checks for
selection, crop, coordinates, highlighting, keyboard controls, score and
evidence. The guided loopback example returned the scripted `১২৩`,
score 0.91 and decimal string `123` with an inconclusive visual check.
The full suite passed 233 tests on the primary installation, 232 with
one exact regeneration skip on Pillow 13, and 182 with 51 optional
skips under `python3 -B -S`.

At `39e99b8` the independent reviewer passed all 31 digit checks,
18 with 13 optional skips without installed packages. The guide,
score table, prior reports, exact seven crops, positions, candidate
links, script differences and file regeneration all checked out.
Both languages passed six widths and three touch sizes. The unchanged
format viewer passed four widths. Three generated samples in the
existing Reader viewer passed 808 overlay checks.

The fixed captions describe specific outcomes. Simulating a different
valid decision for the second code left the preceding example's
explanation visible. Before writing the example, require all seven
outcomes, alternatives, indices and links to match the captions.
Seven deliberate changes must fail. The verified HTML stayed byte-identical.

Independent retest of `c661d7d` on both installed Pillow versions
rejected the earlier case before writing and all 67 tested reason
changes. The seven readings and decisions matched across versions.
The final crop started one pixel lower on Pillow 13, following the
actual ink. All four preview tests passed with either Pillow and
skipped under the standard library alone.

Later regression at `5152e3b` passed the Chromium keyboard and
coordinate checks at six widths. An offscreen WebKitGTK check
verified seven links in each language at 1366 × 820, 390 × 844 and
320 × 568. Measure the page and selection together after each layout
change. An initial test had retained the earlier viewport position
while opening the evidence panel. Recalculating after each selection
resolved that test error. Physical devices and spoken navigation
remain unverified.
