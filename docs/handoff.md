# Resume after signing in · 17 December 2026

The owner reported upgrading to Pro and paused to sign in again. Account status
was not verified. Git work survives a sign-out. No background job is scheduled.

## Start here

From `~/comptech-document-reader`, run `git status -sb` and `git log -5 --oneline`.
Read [AGENTS.md](../AGENTS.md) and this handoff. The [old status note](status.md)
describes 3706b8a. Later changes supersede its review workflow and test counts.

The owner wants Codex to manage LLM and OCR development across the projects
and proceed independently on routine work. Use Codex models for planning,
implementation and independent review. High effort suits engineering and
Extra High suits critical review. No Fable session is needed. Preserve parallel
edits. Keep commits local unless the owner requests a push. Never put credentials
in source, logs, handoffs or chat. Do not assume a fresh sign-in grants SSH access.

## Local repositories

- **Document Reader** on `main` has local commits only since the last push.
  The bilingual viewer is at `47441fd` and the stored ink tests at `55a6f28`.
  `docs/downloads.md` already existed untracked and was left untouched.
- **Bengali AI** at `~/comptech-bengali-ai` is the owner's clean original
  checkout on `main` at `b48b057`. Work on models in the separate Git worktree
  `~/comptech-bengali-ai-codex`, branch `codex/llm-evaluation`. See its
  `docs/MODEL-OPERATIONS.md` at `c94fd8c`. Candidate `2dc7685` is local and
  unmerged. Keep training data and weights outside Git.
- **AI Gateway** at `~/comptech-ai-gateway` served as a read-only baseline at
  `bd35eb84c6`. No gateway change or live reader integration was made.

## Reader state

**Latest local build, 17 December.** Open `preview/reader.html` in a
browser or [build the file](../README.md#explore-the-offline-viewer)
in a new location. The [UI plan](ui.md) now includes 16 invented pages,
Bangla and English controls, and original and prepared views. Search
for **কাগজের নৌকা**, select **Paper boat workshop** or **কাগজের নৌকার
কর্মশালা**, then choose **Reading copy** or press **V** to compare
colour and greyscale.
The preview includes scripted examples and saved experiments only.
It cannot accept uploads. Generated previews are local, outside Git.
The [screen handoff](ui-handoff.md) lists the checks still needed
in the two products, including access changes and image restrictions.

[Roadmap](roadmap.md) covers 30 reader and 41 shared features.
[Integration](integration.md), [design](design.md) and [plan 1](plan-1.md)
describe the work. digidoc owns quality verdicts, thresholds, verification,
storage and audit. DataMesh milestone 26 owns governed ingestion, access and
storage. Both need separate identities, limits and records. The stateless
reader should send every application model call through Comptech AI Gateway.

The [offline prototype](../README.md) accepts a single bounded greyscale PNG
on loopback. It uses synthetic identities and a scripted gateway. Optional
contrast adjustment, caller-supplied quarter turns and local ink regions work.
There is no general live OCR, automatic orientation, PDF/JPEG or batch service
yet. Caller disconnect closes the gateway socket. Remote cancellation and
billing behaviour remain unverified.

- `89a5d1b` added request deadlines, cancellation, evidence validation, stronger
  isolation tests and held-out scoring.
- `e6e6170` introduced lab-2. Remove the old threshold parameter. The reader
  returns raw confidence and numeric overlap with runner-up scores. The
  historical 50% decision rule runs only in the archived scan experiment.
- `9642efa` set Codex-only reviews. Independent Codex review of `e6e6170`
  passed 16 targeted tests and 2,000 overlap checks and found a decimal
  rounding issue. `7fa15c4` fixed it and added a regression test. Independent Codex
  review cleared the fix and [closed the offline plan](plan-1.md#closure--17-december-2026).
- [Lab-3](plan-2.md) adds `printed-lines` with `prepare: true`. It makes
  up to 32 sequential calls with a shared time and response budget. A
  malformed reply stops the page and returns no partial content. Lab-2
  remains the default whole-page protocol for `printed`.
- [Lab-4](plan-4.md) adds optional `scan-lines` for tilted, uneven pages.
  The [blind study](../bench/scans/README.md) found all 432 lines and
  paired 1,897 of 2,028 word regions across 78 synthetic variants.
  These measure image geometry. Keep the study and earlier sets frozen.
- The separate [colour PNG converter](plan-6.md) preserves pixel
  locations and handles transparency on white before greyscale reading.
  A dark illustration shadow produced a spurious line. No general
  colour uploads or new formats are enabled on the HTTP service.
- The [signed loopback gateway trial](plan-5.md) checked both callers,
  whole pages and all 28 line crops against gateway revisions
  `de75435d9a` and `b4fc4563b1`. This supersedes the initial local
  single-page task. Three calls per minute cannot fit any of the six
  pages. Five were allowed only in the isolated test. Keep hosted calls
  disabled until model evidence, identity, deployment, quota, cancellation
  and accounting have been verified with approval.

## Evidence and data

- `python3 -B -m unittest discover -s tests -v` passed 156 tests with
  zero failures, errors or skips at `55a6f28`. The benchmark environment
  passed 155 with one skip for the [original font toolchain](plan-5.md#check-the-stored-ink-without-rebuilding-fonts).
  The standard library alone passed 138 with 18 optional tests skipped.
  The optional TLS client passed nine tests and each pinned gateway
  revision passed 12 checks. No hosted services were contacted.
- The [viewer checks](ui.md#colour-notice-review) passed at four sizes
  in Chromium and [Firefox](ui.md#workshop-walkthrough-in-firefox) and
  three in WebKitGTK. Screen-reader speech and physical devices still
  need testing. The product teams own integration and permissions.
- The [six-page trial](../bench/line_pages/) preserved all 28 lines and
  their source coordinates. On the separate GPU benchmark the printed base
  made zero scored errors on line crops. Handwriting v1 changed four
  Bangla numbers to ASCII on mixed lines. Both returned plain text.
- The [word spacing study](word-spacing.md) improved one-to-one pairs
  from 167 to 264 of 272 on twelve different pages. Near-white specks
  inflated the boxes in development. Neither candidate runs in the service.
- `python3 -B -m trials.printed.replay` preserved 26 words on three pages.
  `python3 -B -m trials.scans.score` reproduced four archived responses.
  [Printed](../trials/printed/README.md) and [scan](../trials/scans/README.md)
  trials were seven direct, owner-approved synthetic Anthropic experiments,
  estimated at about USD 0.07 total. They were separate from the reader.
  Sonnet 4.6 read 24/26 and 79/90 words respectively. High confidence failed
  to reveal errors. All 20 form cells were correct but all 24 word boxes missed.
  Reuse saved responses offline. No need to repeat paid calls.
- [Benchmark notes](../bench/README.md) cover pinned Bengali AI code,
  the isolated `.benchmark-env` and local-only inventory. The 1,593 PDFs
  contained 1,577 distinct file hashes and 36,810 pages after exact file
  deduplication. All 100 JPGs matched draft labels and CSV entries. Rights,
  sensitivity, prior training overlap and transcript quality are unresolved.
  Keep both Desktop collections out of hosted services and training pending
  clearance. No private pages belong in Git.
- [Evaluation instructions](../bench/evaluation.md) cover four synthetic
  holdout pages. Keep them out of training and prompt selection. Score real
  outputs by Bangla grapheme errors and English word errors. Measure layout
  separately. The live models have not run on this set.
- `.benchmark-env/bin/python -B -m bench.grid` compared v3, original v5 and
  the v5 candidate. Protecting short detached Bangla strokes reduced 40 crops
  to 32 on both 32-cell grids, with zero repeated centres. From the Codex
  worktree, `~/comptech-document-reader/.benchmark-env/bin/python -B -m unittest discover -s scan-service -v`
  passed 4 tests. Test irregular grids, scribbles and handwriting before merging.
- Evaluate the printed PaddleOCR base separately from handwriting v1
  (`zeshaq/comptech-paddleocr-bangla`, CC BY-SA 4.0, licence review pending).
  Evaluate `zeshaq/comptech-gemma-bangla` for interpretation separately.
  No model weights were installed in this work.

## Infrastructure and next actions

1. **SSH is blocked.** Cloudflare tunnels `gpu-0.zeteq.com` and
   `gpu-1.zeteq.com` were healthy with SSH routes. The owner approved both
   ED25519 host fingerprints and they were pinned in local known_hosts.
   Both servers require public-key login for user `ze`. Five offered keys
   were rejected. Password login was unavailable. No GPU host was accessed.
   Arrange authorised public-key installation through the server console.
   Keep strict host verification. Never send a private key to a server.
   After provisioning, test each host with the following command, replacing
   gpu-0 with gpu-1 for the second server.

   ```sh
   ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 -o 'ProxyCommand=cloudflared access ssh --hostname %h' ze@gpu-0.zeteq.com 'hostname; nvidia-smi -L'
   ```

   Inventory drivers, GPUs, active jobs, CPU, memory, storage and networking
   read-only first. Two L40S cards per host is an assumption. OpenShift was
   unavailable at last report. No server configuration was changed.
2. **While waiting**, the reader review and offline checks are complete.
   Follow [gateway development](gateway-development.md) for the
   [signed local trial](plan-5.md) and separate deployment checks. The
   earlier gateway rejected inline images and metadata. The local trial
   used a synthetic route and scripted replies. No live access is enabled.
   Continue [offline reading work](roadmap.md#1-read-printed-pages) on
   input formats and script identification. Before a deployed trial,
   agree on an approved model with native word evidence, caller identities,
   quotas and durable records. Verify cancellation and accounting. Check
   bounded PNG support, authentication, per-feature attribution, gateway
   call IDs, model revisions and a reachable lab instance. Do not bypass
   the gateway in application code.
3. **When infrastructure is ready**, benchmark the approved models under
   identical conditions. Validate accuracy, cost, latency, concurrency,
   isolation and rollback before connecting digidoc and DataMesh.
