# What digidoc and DataMesh need from the Comptech Document Reader

Written on 12 December 2026 by DataMesh's master session for the owner. This is the contract between the reader and the two platforms that use it. **It is a first draft.** digidoc's master session is marking which of its reading features belong to the reader, and this page follows that list once it comes.

## The shape

```
digidoc's reading service (AIX-009) ──┐
                                      ├──▶ Comptech Document Reader ──▶ Comptech AI Gateway ──▶ models
DataMesh's documents service (26) ────┘        (stateless)                 (sign-in, limits,
                                                                            call record)
```

- **Callers.** Each calling platform, and each feature within it, is a caller of its own. Each has its own token from an OpenID Connect issuer, its own limits and its own record. One caller never sees another's requests or results.
- **Statelessness.** The reader keeps nothing after it answers. The callers own:
  - storing the original;
  - storing the text;
  - who may see it;
  - the person who checks flagged values;
  - the audit trail.
- **Models.** Every model call goes through the gateway as the reader's own caller, carrying which platform and feature asked, so the gateway's limits and records stay per caller.

## The API (first draft)

**Submit:** one document of one or more pages. Accepted:
- PDF, text or scanned;
- multi-page TIFF, JPEG and PNG;
- phone photos.

Optional settings:
- the expected document type;
- the languages expected;
- the fields wanted.

Both synchronous (small documents) and asynchronous (large ones, with a job number) calls are offered.

**Answer, per page:**
- **A quality verdict:** readable, doubtful or unreadable, with the reasons (blur, skew, glare, too dark, cut off).
- **The language and script** per page and per region: Bangla, English or mixed.
- **The text:** lines and words, each with its position on the page and a confidence from 0 to 1.
- **Normalised values:** numbers with Bangla digits turned into Western digits, lakh and crore grouping, amounts with the taka sign, and dates in Bangla or English, Gregorian or Bengali calendar. Each keeps its original text beside it.

**Answer, per document:**
- the document type, with its confidence;
- the fields of known document types, each with its value, its page region, its confidence and a flag when under the type's threshold;
- the version of each model used.

**Errors:**
- plain sentences with fixed codes;
- a document the reader can't open is refused, not guessed at.

**Never in an answer:** a silent correction. A low-confidence word is returned as read and flagged.

## What the reader must show by tests

1. A made-up Bangla page and a made-up English page are read, with word positions and confidences, measured against their known text.
2. A word under the confidence threshold is flagged, never changed.
3. A blurred or cut-off page gets "doubtful" or "unreadable", with the reason.
4. Bangla digits, lakh and crore grouping, and a Bengali calendar date are normalised correctly, with the original kept.
5. A made-up national ID card yields its fields, each with a confidence and a flag where low.
6. The reader keeps nothing after answering: no file, row or log line holds the document's text.
7. Every model call goes through the gateway. With the gateway stopped, the reader refuses rather than calling a model directly.
8. Accuracy for each model version is recorded: Bangla by grapheme clusters, English by words, and table layout.
9. With no internet, everything still works.

## The scope (first draft, waiting for digidoc's list)

**Likely the reader's:**
- the reading itself: printed Bangla and English, boxed hand-print, free handwriting, tick boxes, barcodes and QR codes, the MICR cheque line;
- language and script detection;
- image clean-up for reading;
- the quality verdict;
- normalisation;
- fields of known document types;
- confidences.

**Likely digidoc's:**
- intake and channels;
- the verification screen;
- classification as a process step;
- duplicate policy;
- e-mail classification;
- processes, maker-checker and audit;
- everything a person sees.

**Likely DataMesh's** (its milestone 26):
- keeping originals in its lake;
- text in declared tables;
- each document's audience and sensitivity;
- search by meaning, filtered by access before ranking.

## How each platform joins (built on their side, by their own sessions)

- **digidoc:** the reader is the built-in engine behind its reading service (AIX-009), registered through its pluggable engines (AIX-031).
- **DataMesh:** a removable service in its milestone 26. DataMesh builds its own image from a pinned commit, and the reader is reached only through DataMesh's sign-in.
