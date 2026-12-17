# Brief for Codex: Comptech Document Reader

Written on 17 December 2026 by DataMesh's master session, at the owner's request ("I want to work on the document reader with codex, can you brief it"). You work here with the owner.

## Read these first, in this order

1. **[CLAUDE.md](CLAUDE.md):** the owner's rules for this repository. They bind you exactly as they bind a Claude session: a stateless engine, every model call through the Comptech AI Gateway, no route off the server, the licences, made-up documents only, names `comptech-dr-`, ports 4010 to 4019 on 127.0.0.1, plain English.
2. **[docs/integration.md](docs/integration.md):** the first draft of the contract with digidoc and DataMesh.
3. **digidoc's scope list:** `/home/system/digidoc/docs/feature-plan/06-ai-reader-split.md` (digidoc commit bfbd8b36, 12 December 2026). It says which reading features are the reader's, which are digidoc's and which are both. **This is the scope.** It replaces the "first draft, waiting for digidoc's list" in the two files above.

You may read that one digidoc file and `docs/feature-plan/06-ai.md` beside it. Read nothing else under `/home/system/digidoc*` or `/home/system/datamesh*`, and change nothing outside this folder.

## Where things stand

- **The repository** holds only the brief (`CLAUDE.md`) and the integration draft. There is no code yet.
- **The scope has arrived.** One change from the draft matters at once: **the quality verdict (AIX-003) is digidoc's, not the reader's.** The reader prepares the reading copy (image clean-up, AIX-002) and reports confidences; digidoc owns the checks, thresholds and verdict. Other rows split work between the two (for example AIX-005: the reader proposes, digidoc confirms).
- **The gateway** (`zeshaq/comptech-ai-gateway`) runs on the owner's OpenShift cluster, which cannot be reached from this server today. No gateway runs on this server. So build against a **stand-in gateway in the tests**: a small fake OpenAI-compatible server on a port from 4010 to 4019, never a real model.

## What to do first

1. **Bring the pages in line with the scope.** Update `docs/integration.md` and `CLAUDE.md`'s product section to match digidoc's split, row by row for the reader's and the shared rows. Remove the quality verdict from the reader's answer and keep it as digidoc's. List any row you cannot place as a question for the owner.
2. **A design study** (`docs/design.md`), as CLAUDE.md's order of work asks:
   - the API, synchronous and with job numbers;
   - how a page flows through clean-up, language and script detection, layout, reading and checks;
   - where each call to the gateway happens and what it carries (the calling platform and feature);
   - how the reader stays stateless, including its logs;
   - how accuracy is measured: Bangla by grapheme clusters, English by words, table layout separately, on made-up test sets.
   Include your assumptions about each tool, and the risks.
3. **A plan for the first build** (`docs/plan-1.md`): printed Bangla and English reading through the gateway, with confidences. Give numbered "done when" points, each tied to a test from the integration page's list, and numbered tasks.
4. **Stop and show the owner** the study and the plan before writing the engine itself.

## Your terms (the owner's, as for any builder here)

- **Downloads need the owner's word first.** That covers packages (pip, npm), container images and model weights. Name each with its source, size and licence, and wait for a yes. Prefer what Python's standard library already gives.
- **Docker:**
  - only this project's own containers, named `comptech-dr-`;
  - never `docker ... prune`;
  - never stop, start or change any other container, network or volume. DataMesh's three labs and digidoc run on this server.
- **Commits:** commit locally by naming the files (`git commit -m "…" -- <files>`), in plain English. **Never push.** The owner pushes. Never leave work staged.
- **Secrets:** never open, print or commit a `.env` file, a key or a token. Never put one in a page or a message.
- **Reviews:** a review of each plan and each finished step comes from a Claude session (Fable), which the owner starts. Your own review of your work does not count as one.
- **What you send:** what you read goes to OpenAI's servers. So read only this folder and the two digidoc files above, and never a real customer's document.
- **When something is refused** (a permission, a download, a command), stop, say so plainly, and carry on with what does not depend on it. Never look for another route.
- **Tests wait for a condition,** never for a fixed time.
- **Claims need proof.** "Done" means its tests were run and passed. Report each test run's command and its counts.
