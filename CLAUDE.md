# Working on Comptech Document Reader

Read this first in every session. Written on 12 December 2026 by DataMesh's master session, at the owner's request ("for the document reader should we do the same", then "yes"). The owner works on this repository from a terminal with another Claude account. What the two platforms need from the reader is in [docs/integration.md](docs/integration.md).

## What this product is

**A reading engine for Bangla and English documents.** Scanned pages, PDFs and phone photos go in. Out come:
- a quality verdict for each page;
- the language and script;
- the text, with each word's position and confidence;
- normalised numbers and dates;
- the fields of known document types, such as a national ID card.

**It never silently corrects what it is unsure of.** A word or field read with low confidence is flagged, so a person can check it.

**It is a product of its own, shared by two of the owner's platforms:**
- **digidoc** (`/home/system/digidoc`), the owner's low-code platform for banks. The reader is the built-in on-premises engine behind digidoc's reading service (its features AIX-009 and AIX-031). digidoc keeps everything around reading: intake, quality screens, classification as a process step, the verification screen, maker-checker and audit.
- **DataMesh** (`/home/system/datamesh`), the owner's governed data platform. Its milestone 26 uses the reader to turn scanned papers into governed tables.

**eKYC is not built here.** It is a digidoc feature that uses the reader.

**The scope comes from digidoc.** digidoc's document AI plan (`docs/feature-plan/06-ai.md` §4.1 to §4.2) is the most detailed one, and its master session was asked on 12 Dec 2026 to mark which of its features belong to the reader. Until that list arrives, the scope in the integration page is a first draft: don't build past it.

## The owner's rules for this repository

1. **A stateless engine.** The reader reads and answers. It keeps no documents, no text and no results after it answers.
   - The callers store, audit, verify and decide who may see what.
   - Its logs hold no document text: only fingerprints, sizes, timings and outcomes.
2. **Every model call goes through the Comptech AI Gateway** (`/home/system/comptech-ai-gateway`, `zeshaq/comptech-ai-gateway`). The reader never calls a model server or a hosted model directly. Its own work is image clean-up, layout and checks; models run behind the gateway.
3. **No route off the server.** The reader works with no internet. Hosted models stay switched off in the gateway unless a bank turns them on.
4. **Licences:**
   - Code: Apache 2.0 or MIT, unless the owner agrees otherwise.
   - The models come from the owner's **Comptech Bengali AI** (`zeshaq/comptech-bengali-ai`, public, Apache 2.0 code), which stays its own project on the owner's OpenShift:
     - `zeshaq/comptech-paddleocr-bangla` is under CC BY-SA 4.0, which is share-alike. It is fine for the lab, but a lawyer reads it before any bank uses it.
     - `zeshaq/comptech-gemma-bangla` is under Apache 2.0.
   - Every download (weights, images, packages) is the owner's word, named with its source, size and licence.
5. **Made-up documents only** in this repository and its tests. Never a real customer's document, ID card, cheque or form.
6. **Keep the platforms' internals out.** No DataMesh or digidoc limits, review findings, secrets, bank names or tender text. Only the contract in the integration page.
7. **Secrets** stay in `.env` files and are never committed, printed or put in a page or a chat.
8. **Plain English** in every page, message and commit: short sentences, each term explained the first time.

## This server is shared

DataMesh (three test labs), digidoc and the AI gateway run here.

- Never stop, start or change a container, network or volume that isn't this project's. Never run `docker ... prune`.
- Never touch `/home/system/datamesh*`, `/home/system/digidoc*` or the gateway's folder.
- **Names:** this project's containers, networks and volumes begin with `comptech-dr-`.
- **Ports:** 127.0.0.1 only. Use 4010 to 4019, which are free today; check before you take one. Not 4000 to 4009 (the gateway), 8300 to 8449 and 8340 (DataMesh), or 8600 to 8699 (digidoc).
- **The GPU** (one NVIDIA RTX 4000 Ada, 20 GB) is shared with the gateway's model server. Ask the owner before anything changes the host itself.

## How to work

- **Plans:** a plan before each piece of work, with numbered "done when" points, numbered tasks, your assumptions about each tool, and the risks.
- **Tests:** a test for each point. Tests wait for a condition, never for a fixed time.
- **Accuracy** is a number, not a feeling. Measure each model version on held-out made-up test sets:
  - Bangla by grapheme clusters (letters as a reader sees them, conjuncts included);
  - English by words;
  - table layout separately.
- **Reviews:** Fable reviews each plan and each finished step as a read-only helper. Use high effort, and xhigh for anything that decides what leaves the reader or what is flagged. Never `max`.
- **Commits:**
  - name the files (`git commit -m … -- <files>`);
  - no secret in any file or message;
  - the owner decides when to push.

## The order of work

1. **Wait for the scope.** digidoc's list of which reading features are the reader's. Meanwhile, a design study: the API, how pages flow through clean-up, layout, reading and checks, and how accuracy is measured.
2. **Wait for the gateway** to take calls: its sign-in, limits and call record (its steps 2 to 4).
3. **Printed Bangla and English reading** with confidences and quality verdicts, through the gateway.
4. **Normalisation:** Bangla digits, lakh and crore grouping, the taka sign, Bangla and English month names, and Bengali calendar dates.
5. **Fields of known document types,** the national ID card first, with a flag on every field under its confidence threshold.
6. **Handwriting,** boxed first, then free. These are model-quality projects, measured before promised.
7. **Joining:** digidoc and DataMesh each plug it in from their own side, with their own sessions.
