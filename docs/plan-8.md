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
