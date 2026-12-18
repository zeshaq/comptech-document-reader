# Document Reader session handoff

## Project status

The offline bilingual Reader prototype supports scripted PDF, JPEG and
multi-page TIFF examples, positioned words, fields, table cells, issue
navigation and optional printed amount verification. It accepts no
customer documents and has no production OCR route.

Start with [project scope](../CLAUDE.md), [integration contract](integration.md),
[design study](design.md) and [roadmap](roadmap.md). Plans 15–17 record the
most recent amount verification, navigation and matched image checks.

## Current evidence

- The amount check raised coverage in the six-page example from seven
  to eight of eight planted numeric errors.
- The independent synthetic comparison raised inconclusive warnings on
  correct values from 85/576 on grey originals to 426/576 after one
  JPEG encode at quality 78. Keep source images when available.
- The whole Python suite passed 430 tests on the system build. The
  benchmark environment passed 429 and skipped one renderer-specific
  test. The dependency-free run passed 351 and skipped 79.
- The bilingual interface has browser checks in Chromium and WebKit.
  Physical mobile devices and spoken screen-reader output remain to be checked.

See [amount review](amounts.md), the [JPEG comparison](../bench/amounts/captures.md)
and the [issue navigation plan](plan-16.md) for methods, limits and commands.

## Next milestones

1. Qualify an eligible printed vision model on new held-out pages,
   including word positions, numeric errors, original images and JPEG.
2. Verify the model's native response, licence, usage and resource needs.
3. Repeat the signed synthetic Gateway trial using the intended deployment.
4. Obtain product and platform approval for access, quotas, retention and rollback.
5. Integrate each calling product only after its own identity and record tests pass.

Gateway's signed Reader development trial used scripted replies. No live model,
customer document, Gateway deployment or product integration has been approved.

## Session start

Use the [working agreement](../AGENTS.md), [acceptance cases](acceptance.md)
and [recorded decisions](decisions.md). Reuse completed evidence for
status questions. Keep the original text and suggested readings separate.
To undo a local milestone, review its diff, use `git revert <commit>`
on the feature branch and repeat the affected checks.

In this repository, inspect `git status -sb` and `git log -5 --oneline`.
The working tree has existing generated previews under `preview/amounts*`.
They are intentionally ignored by Git and contain only synthetic examples.
Do not add credentials, raw OCR responses, weights or private source material.

The Bengali AI model work is in the separate `codex/llm-evaluation` branch.
Its [model operations guide](https://github.com/zeshaq/comptech-bengali-ai/blob/main/docs/MODEL-OPERATIONS.md)
sets the evaluation and release responsibilities. The AI Gateway branch
`codex/reader-gateway` documents the signed transport trial. Reader owns
source preparation and evidence mapping. Bengali AI owns model evaluation.
Gateway owns model access and accounting.
