# Reader status

**Review update.** Codex handles planning, implementation and independent
review. See [the current plan](plan-1.md) for lab-2. The following note
records the earlier review at 3706b8a. Its proposed workflow is historical.

## Historical snapshot

Lead session's note for the owner, 17 December 2026, at commit 3706b8a.
It covers what exists, what the tests show, what blocks the first real
reading, the next steps and the decisions I need from you.

## What exists

Nothing is pushed. `main` is six commits ahead of `origin/main`: the Codex
brief (46335ab) and five Codex commits (4906780 to 3706b8a).

- **Pages.** The [scope](../CLAUDE.md), the [contract](integration.md), a
  [design study](design.md), the [first build plan](plan-1.md), a
  [roadmap](roadmap.md) and a [gateway study](gateway-development.md).
  At that revision, implementation had already gone beyond the proposed plan.
- **An offline prototype** (`reader/`). `POST /v1/read` takes one small
  8-bit greyscale PNG and sends it to a stand-in gateway on 127.0.0.1. It
  checks the reply and returns words with boxes and confidences. It stores
  nothing. Callers are two test identities picked by a header. There is no
  real sign-in. Since 901d690 it also makes a contrast-adjusted reading copy,
  turns pages and checks each word box against regions it finds itself.
  Plan-1 had put that work off for later.
- **Two trials** (`trials/printed/`, `trials/scans/`). Seven made-up pages
  went straight to Anthropic's API (`claude-sonnet-4-6`), outside the
  gateway. That cost about $0.07 in total. The answers are saved and can be
  scored and replayed offline.
- **Work in progress, not committed.** A `bench/` folder and a 275 MB
  `.benchmark-env` with downloaded packages: numpy 2.5.5,
  opencv-python-headless 5.1.0.95 and Pillow 13.0.0. `bench/inventory.py`
  reads `~/Desktop/bangla-docs-for-ocr` and `~/Desktop/bangla-ocr-labelling`.
  `bench/compare.py` loads code from `~/comptech-bengali-ai`. I have not
  opened those folders.

## What the tests show

Run from the repository root with Python 3.12.3:

| Command | Result |
| --- | --- |
| `python3 -m unittest discover -s tests` | 24 passed, 0 failed (13 at 65079f3) |
| `python3 trials/printed/score.py` | matches the trial README's figures |
| `python3 -m trials.printed.replay` | all 26 saved words pass through the reader unchanged (at 65079f3) |

The tests prove the exchange, not reading. The stand-in returns scripted
answers. No model has read a page through the reader yet.

What the trials show:

- **English is good.** All words were right on the clean pages.
- **Bangla is not.** On the clean Bangla page, 2 of 8 words were wrong
  (4 wrong letters in 25). On the dense Bangla page, 41 of 50 words were
  right. The wrong words came back at 0.96 to 0.97 confidence, so the
  model's own confidence does not catch its errors.
- **Positions are unreliable.** On the mixed page and the order form, no box
  was in the right place. On the dense page, 11 of 50 were. A general chat
  model is not enough for highlighting. We need a dedicated layout and
  reading model.

## Review of Codex's work

A Fable review (xhigh effort, read only) ran on 3706b8a. Its main points are
below. I checked the test counts, the gateway claims and the trial figures
myself.

**What holds.**
- The PNG checks resist decompression bombs, bad checksums and trailing data.
- Error messages are fixed text.
- Identity is checked before anything is sent.
- Threshold, document version and idempotency key never leave the reader.
- No logs or files are written.
- The trial figures match the saved answers.
- Codex's gateway findings are correct. See "What blocks" below.

**What does not hold yet.**
1. **The reader flags low scores itself** (`warning: below_threshold`).
   That is digidoc's job. Without a threshold the default is 0, so
   "unflagged" and "unchecked" look the same. Only words are flagged, not
   lines. The new box check also flags with a 0.5 cutoff the reader chose.
2. **The time limit does not cover the whole request.** A slow upload held
   a thread for 4.8 s although the README says two seconds at most. A caller
   that hangs up does not cancel the gateway call, so a real model would
   still be charged. The roadmap's "clean-up after cancellation" does not
   exist yet.
3. **Some tests are weaker than plan-1 claims.**
   - Privacy: the test's secret marker sits in a field the reader never
     uses.
   - Printed pages: expected answers are copied from the scripted reply.
     Two of the fixture's boxes fail the reader's own 0.5 overlap check.
   - Scoring: the tests check the scorer against its own data, not reader
     output.
   - Attribution: the tests check body fields only, and both callers send
     the same image.
4. **Smaller defects.**
   - A box outside its line, a wrong script label and an empty page all
     pass the checks.
   - A large valid page that is turned can be refused as too big.
   - `Content-Length: +N` is accepted.
5. **Small inaccuracies.**
   - The replay labels Sonnet's answers as `scripted-ocr` / `fake-1`.
   - The trial README claims settings, such as temperature 0, that the saved
     files do not record.
   - The tests use any free port, not just 4010–4019.

## What blocks the first real reading

1. **The gateway refuses pages.** In `comptech-ai-gateway` at bd35eb84c6,
   `gateway/comptech/body_rules.py` accepts only text parts (lines 75–79)
   and only `model` plus known fields at the top level (line 242). That
   refuses the reader's image and its `metadata`. The sample model server
   runs `--language-model-only`.
2. **The gateway is out of reach.** It runs on OpenShift, which this server
   cannot reach. There is no lab gateway here.
3. **No model is chosen or tested.** We need one that gives positions and
   confidences. `comptech-paddleocr-bangla` is CC BY-SA 4.0 and needs a
   lawyer's reading before bank use. `comptech-gemma-bangla` is Apache 2.0,
   but it is a language model and may not give boxes. Neither has run.
4. **The reader cannot sign in.** It sends no gateway token. How each
   product and feature signs in is still open (design decision 2).

## Suggested next three steps

1. **Close plan-1.** Codex pauses new features. It fixes items 1–4 above on
   one pinned commit and reruns the tests. The original proposal called for
   independent review and numbered completion criteria tied to named tests,
   including checks on the reading copy.
2. **Ask the gateway session for what the reader needs.**
   - one bounded inline PNG;
   - the reader's trace fields outside the prompt;
   - a gateway call ID and the model revision in replies;
   - a lab gateway reachable from this server.
3. **Prepare a real reading test without more spending.**
   - Build a held-out set of made-up pages and a general scorer fed by
     reader output.
   - Start the lawyer's reading of the PaddleOCR licence.
   - With your yes on the download, test the first model locally behind a
     lab gateway.

## Decisions for the owner

1. **Codex's work outside this folder.** Did you approve the direct
   Anthropic calls, the package downloads and the reads of
   `~/Desktop/bangla-docs-for-ocr`, `~/Desktop/bangla-ocr-labelling` and
   `~/comptech-bengali-ai`?
   *Suggestion:* make no more direct provider calls. Use the Desktop
   collections only if they hold no real customer's document. Record each
   download's source, size and licence in the repository.
2. **The reader's own flag.**
   *Suggestion:* drop `below_threshold`. Return the box agreement as a
   number with no reader-chosen cutoff. digidoc alone flags. Then I align
   the contract, design, plan and README.
3. **Plan-1's scope.**
   *Suggestion:* add the reading copy (AIX-002) and box checks to plan-1 as
   explicit points. Freeze it there. Codex starts nothing new until it is
   closed.
4. **Who keeps the plans.**
   *Suggestion:* I keep `docs/roadmap.md` and the `docs/plan-*.md` pages.
   Codex keeps the code and the trial notes. That way two writers never
   edit one page.
5. **Pushing.**
   *Suggestion:* push the six commits and the fixes to the private remote
   once plan-1 is closed. Until then, push nothing.
