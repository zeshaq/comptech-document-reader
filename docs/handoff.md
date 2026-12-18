# Document Reader session handoff

## Resume here · 18 December 2026

Use `codex/session-practices` for this checkpoint. It adds the working
agreement, [acceptance cases](acceptance.md) and [review record](decisions.md)
to `12561de`. The 13 focused digit tests passed again at closeout.
The changes cover project settings and guidance. The Reader runtime
is unchanged.

**Next comparison.** Coordinate one set of new printed development
pages with Bengali AI. Preserve the original and one matched JPEG
copy per source. Check word positions, script, leading zeroes, nearby
codes and warnings on correct amounts. Report complete pages and
silent numeric errors separately. Keep these examples outside the
release set. Use [the page budget check](roadmap.md#test-the-gateway-budget) before
attempting any approved multi-crop trial.

The [offline replay](https://github.com/zeshaq/comptech-bengali-ai/blob/main/results/READER-BUDGET103.md)
preserved 768 lines per caller. Only 58 of 96 synthetic receipts were
fully correct. The trial used simulated usage. It does not qualify a
live model or either caller.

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

The three projects each have a `codex/session-practices` branch.
Resume with the [Bengali AI handoff](https://github.com/zeshaq/comptech-bengali-ai/blob/codex/session-practices/docs/SESSION-HANDOFF.md)
and [Gateway handoff](https://github.com/zeshaq/comptech-ai-gateway/blob/codex/session-practices/docs/comptech/session-handoff.md).
Reader owns
source preparation and evidence mapping. Bengali AI owns model evaluation.
Gateway owns model access and accounting.

## 18 December 2026 session close-out

The low-usage Codex defaults and project working agreement are on
`codex/session-practices`. The recorded review at `f4db451` covers 13
digit checks and 27 documentation links. Reader PR #1 carries this work.

Gateway's isolated `gateway-ci` runner ran the focused Comptech workflow
successfully twice on commit `a1d594391c` (runs `50236507108` and
`50236513983`; 1,412 passed, 157 skipped). The broader GitHub-hosted checks
remain blocked by account billing. That workflow is a focused repository
check, not the full upstream matrix. The Gateway handoff documents its
remaining work and the runner boundaries.

On ze-tower, Cloudflare WARP was connected and key-based SSH to GPU-0 and
GPU-1 was verified through the private network. The SSH config also
provides Cloudflare Access SSH aliases. Keep private network addresses,
SSH keys and tokens out of Git; refer to ze-tower's local SSH config.

Next session: review [Reader PR #1](https://github.com/zeshaq/comptech-document-reader/pull/1),
[Gateway PR #5](https://github.com/zeshaq/comptech-ai-gateway/pull/5)
and the [Gateway session handoff](https://github.com/zeshaq/comptech-ai-gateway/blob/codex/session-practices/docs/comptech/session-handoff.md).
Resolve the Gateway billing restriction before relying on the full check
suite. Keep Gateway PR #5 open until required checks and review are complete.
Bengali AI's roadmap and session handoff are already on its `main` branch;
its local checkout is clean.

## 19 December 2026 status review

[Reader PR #1](https://github.com/zeshaq/comptech-document-reader/pull/1)
merged into `main` at `0486c93` and the local `main` was fast-forwarded.
The [Gateway PR #5](https://github.com/zeshaq/comptech-ai-gateway/pull/5)
review is done at `a1d594391c`. The tip comparison against Gateway `main`
`07886659c9` shows only the isolated Comptech Reader CI workflow and its
guide differ: 69 added lines, no code changes, so merging will not reapply
Reader work. The workflow review found read-only permissions, a pinned
checkout, the same-repository pull request guard and the isolated
`gateway-ci` runner. The independent review is recorded below in this
handoff; nothing has been posted on the PR itself.

Every GitHub-hosted Gateway check failed with the account billing message
about failed payments or the spending limit. Only the account owner can
resolve this in GitHub Billing and plans. The isolated runner checks
passed twice with 1,412 passed and 157 skipped. Gateway `main` and
`codex/reader-gateway` were fetched and the local Gateway `main`
fast-forwarded to `07886659c9`.

**Recheck after publication.** Making the three repositories public removed
the billing blocker without an account change: hosted Actions is free on
public repositories, and the failed runs started once rerun. After the
rerun the smoke suite, CodeQL, the GitHub Actions Security Analysis and
the PR title check passed. The remaining failures are pre-existing on
`main` and were hidden while billing blocked every hosted job. The OSV
scan reports upstream npm vulnerabilities in the dashboard and VS Code
extension lockfiles and fails identically on `main`. The lint suite
reports 13 Ruff PT011 errors in `tests/comptech/test_signin.py`, which the
signed trial merge landed without the PR-only lint workflow ever running.
The coverage guard reports `gateway/comptech/Dockerfile` and
`Dockerfile.ubi` as built by no job and not allowlisted. The Cost map
guard fails at startup on every recent branch, including non-Comptech
ones. The unit matrix was still queued when this record was written.

**Independent review recorded.** A Codex Sol low-effort read-only review
of the effective 69-line diff at revision `a1d594391c` recommends request
changes before treating the workflow as a merge gate. Unreviewed
same-repository code executes on a persistent self-hosted runner; one
counterexample tampers with the runner's `uv` so later pull requests
report success without running pytest. The path filters omit `Makefile`,
the setup action and shared modules, and fork pull requests skip every
job, which counts as success for required checks. Verified safeguards:
pinned checkout, read-only token permissions, no `pull_request_target`,
no shell interpolation of pull request content, and pytest failures
propagate. The documented network isolation reduces blast radius but is
not a security boundary.

Next session: read the unit matrix result, then decide whether to merge
PR #5 with the pre-existing failures documented, or first fix the
coverage allowlist, the Ruff violations and the runner-hardening
findings. The Gateway milestone after that is per-application quota
recovery after restart, which needs Fable review at `xhigh` for limits
and records changes.
