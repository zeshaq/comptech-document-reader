# Bengali AI reuse study

The offline comparison reads three Python files from the local Bengali AI
Git database at b48b05717be286a73813240686cd9fa42e9aea4d. It ignores working
files and branch changes. Review these files before changing the pin because
the benchmark executes their code. Production reader requests have no
dependency on another checkout.

## Reproduce

Use Python 3.12 with an isolated environment. The local benchmark environment
was created with pip binary packages, pinned in requirements.txt. The grid
uses the system Noto Sans Bengali font.

```sh
python3 -m venv .benchmark-env
.benchmark-env/bin/python -m pip install --only-binary=:all: -r bench/requirements.txt
.benchmark-env/bin/python -B -m bench.compare
.benchmark-env/bin/python -B -m bench.grid
```

## Results and decisions

On seven previously used synthetic pages, v3 and v5 covered all 116 reference
word centres. The reader's local regions covered 115. This only checks if a
centre falls in a polygon. A page-sized polygon could cover all centres.
Both Bengali AI segmenters grouped the four faded lines into one region.
On the two 32-cell grids, with and without a dark border, v3 returned eight
row crops. v5 returned 40 cell crops and covered eight word centres more
than once on each grid. Investigate duplicate crops before adopting v5.
Its small-grid fallback also disables table mode below 25 detected cells.

Reuse v3 as a candidate for line crops and retain the reader's word geometry.
Test the inverse transform for deskewed polygons. Keep v5 experimental for
tables. Do not copy the scan service's direct model calls or text cleanup
that collapses repeated characters. Retain the raw response.

The pinned gcer.py scorer measured 9.796% grapheme error, 16.049% word error
and 85.714% conjunct recall on 81 Bangla tokens with 21 conjuncts from the
archived Anthropic responses. The score uses aligned words, including digits,
and excludes inter-word spaces. It is a development comparison. A release
test must account for whole missing lines, extra tokens and reading order.

## Local inventory

Run `python3 -m bench.inventory` only on a machine authorised for both local
collections with Poppler installed. It hashes PDFs, counts pages and probes
first-page text locally. It prints aggregate counts only. It never transmits
the collection or writes a manifest.

Of 1,593 PDFs covering 37,254 pages, 1,577 distinct file hashes account for
36,810 pages. First-page extraction on all files found no text on 1,161,
Bangla code points on 16 and other text on 416. No text can mean a blank
cover or an extraction limitation. This cannot classify handwriting.

All 100 JPGs each have one nonempty draft text file and one CSV reference.
No draft is verified by a filename match. Keep the collection out of hosted
tests and training pending source, consent, licence, sensitivity and prior
training checks. Review draft transcriptions independently. Group related
pages, writers and near-duplicates before assigning splits. Reserve unseen
sources for final evaluation. None of the seven trial pages belongs there.

## Candidate comparison and holdout

The grid command also reads the v5 candidate at Bengali AI commit
`2dc76852b2d9b5a062b51fd4908d0db2b3b6b590` on the local
`codex/llm-evaluation` branch. It requires both commits in the same Git
object database. The seven-page comparison remains pinned to the original
revision. The grid candidate preserves short, detached horizontal strokes
that the previous mask treated as rules. Both grids yielded 32 crops with
all 32 centres covered and zero repeated centres. Verify on more tables
before promotion. Long strokes and strokes touching rules still need tests.

See [printed-text evaluation](evaluation.md) for the separate synthetic
holdout and offline scoring of actual reader responses.
