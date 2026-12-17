# Follow a printed value from source to review

The [local reviewer](review-ui.md) puts a printed page beside its
fields, tables, words and warnings. The [six-page trial](../trials/review/)
also produces reproducible JSON so an engineer can check the same
reading independently. The pages, readings and scores are invented.
For separate measurements on saved model output, see the
[archived comparison](../bench/pilot/formats.md).

## Build and inspect

On the Linux lab machine use Python 3.11 or later, Poppler,
Pillow with JPEG and RAQM, and the regular and bold Noto Sans and
Noto Sans Bengali fonts. Run from the project root with fresh output
paths. Both lab endpoints run on loopback for the duration of the build.

```sh
mkdir -p preview
python3 -B -m trials.review --preview preview/review.html --export preview/review-data
python3 -B -m trials.review --clean --export preview/review-clean
python3 -B -S -m bench.pilot preview/review-data/roster.json preview/review-data/run.json
```

Open `preview/review.html` directly. Try **Sales invoice → Invoice
number**. Compare the reading **০০৮৭২** with its highlighted source.
Select a digit suggestion to inspect the word, then **Tables** for
the spanning subtotal. **বাংলা** changes the controls to Bangla. The
[viewer guide](review-ui.md) covers navigation, zoom and keyboard use.

Omit both output options for an in-memory trial. Export only to a
private local directory. Existing names are refused. A failed page stays
in the score and suppresses the viewer. After a failed write the
exporter attempts to remove only unchanged files it created. Check
the output directory if a storage error interrupts cleanup.

| Export | Purpose |
| --- | --- |
| `roster.json` | Independent source hashes, reference text, numeric spans and printed positions. Keep separate from the reviewer. |
| `run.json` | Raw lines and words on the original, status and marked regions per page. No corrected readings. |
| `report.json` | Complete evaluator result including events, page and document groups. Add `--details` to the scorer above to reproduce it. |
| `structure.json` | Field and cell assignment checks. `metrics.total` and `metrics.pages` separate table, grid and cell precision and recall from text and conversion checks. |
| `evidence.json` | Request metadata, Reader replies, copy and source pixels, template settings, extracted values and individual observations. Includes call and correlation IDs, receipts and usage. |
| `review.json` | Bilingual display data for completed trials. Excludes the roster and per-item answers. Render with `ui.review.render(pack)`. |
| `sha256.json` | SHA-256 for each of the other JSON files. These hashes identify a local export. They do not authenticate a caller. |

In `evidence.json`, inspect
`pages[0].observations.extraction.fields[0]`. The `box` describes the
field on the reading copy. Its `source_box` describes the same area on
the original. Follow `words[0]` for the narrower word box, script,
confidence and indices into `response.lines`. For a table use
`observations.extraction.tables[0].cells`. A blank cell still has an
outline. No score is assigned to a whole field, cell or suggested word.

## What happened

The default trial sent the same four documents through the Reader twice.
The clean control supplies the correct words and positions. The other
script omits a code, splits a code, swaps two, joins two and changes
two more. No table readings are altered in these runs. A separate
[test set](../tests/test_layout_audit.py) damages borders, table
selection, spans, words, conversions and evidence independently.

| Measure | Clean control | With scripted faults |
| --- | ---: | ---: |
| Successful page calls | 6/6 | 6/6 |
| Exact words at matching positions | 227/227 | 219/227 |
| Raw word edits | 0 | 8 |
| Exact lines | 86/86 | 81/86 |
| Exact pages | 6/6 | 2/6 |
| Exact labelled numeric values | 41/41 | 33/41 |
| Errors fully covered by warnings | No errors | 7/8 |
| Numeric errors without full coverage | 0 | 1 |
| Exact template fields | 25/25 | 17/25 |
| Exact ruled grids | 4/4 | 4/4 |
| Exact cells including three blanks and two spans | 49/49 | 49/49 |

The six pages have 25 named fields. The evaluator also checks numbers
elsewhere on the page, including table entries. Its 41 numeric spans
use a different denominator. For each grid, identity and outer bounds
must match. Each cell is checked once by its row, column, spans and
interior bounds. A correct spelling in a damaged cell can earn raw
text credit and lose location credit. Full value credit also requires
the correct kind, status, conversion and original word evidence. Empty
denominators give null rates. Failed pages lose their expected cells.

- **Sales invoice, two-page scanned PDF.** The changed invoice number
  has a separate visual suggestion. The dispatch page is intact.
- **Bank application, PNG.** Two pieces of a single account code retain
  their individual scores. The branch area contains ink and no word.
- **Payment receipt, EXIF 6 JPEG.** The amount printed as **২৩০.০০**
  was read as **২৮০.০০** with a scripted word score of `0.999`. The
  syntax is valid and the digit shape check does not establish the
  value of a formatted amount. There was **no matching warning**.
- **Account statement, two-page TIFF.** The first page has two separate
  grids. On page two, reciprocal suggestions point to two possibly
  swapped codes. One joined reading crosses two other fields, costing
  both. Neither suggestion changes the OCR.

The faulty run returned 226 words. Six were withheld under the example
review rule. Of the 220 remaining, 219 were correct. The receipt shows
why a high score, plausible conversion or absence of warnings cannot
establish correctness.

## Inspect formatted numbers

Run the [opt-in amount trial](amounts.md#try-the-bilingual-example)
with `--check-amounts` to inspect the same completed readings locally.
The 22 eligible values include one discrepancy on the receipt.
The separate suggestion **২৩০.০০** carries no confidence score.
The example's nine marked areas fully covered all eight numeric
errors. It held seven returned words, leaving 219 exact words.
All 22 eligible readings matched in the clean control.

The [independent challenge](../bench/amounts/results.md) measures the
cost of requesting inspection when the reader was correct. The
[warning area study](../bench/pilot/contexts.md) separately measures
what a wider warning can cover on archived model output. Neither
study changes the default trial or a caller's decision rules.

## How the pieces connect

1. [Print](../trials/review/samples.py) and hash the source pages before
   reading. Derive reference locations from the ink masks and layout.
   Use the stored raster for JPEG and TIFF and the selected display
   raster for PDF. Keep the source for the caller.
2. Send each page through `POST /v1/read` for PNG or
   `POST /v1/read-document` for the other inputs. Both lab callers use
   `printed`, `prepare` and `check_digits`. An in-process scripted peer
   checks the request and returns the supplied reading with zero token
   usage. The test selector has no authentication authority.
3. [Bind](../trials/review/binding.py) the reply to the caller, request,
   document hash, page, raster, model and copy versions, IDs, receipt and
   usage before displaying anything. Check the original coordinates
   independently. On refusal or invalid evidence, retain available
   receipts and fail the whole page without a partial reading.
4. [Extract and inspect](extraction.md#check-numbers-and-assignments)
   only the completed page, its pixels and the declared settings.
   Group related warnings in the viewer while retaining each original
   reason in the evidence export.
5. [Score](../bench/pilot/) the original-coordinate observations.
   The trial marks the regions actually shown in **Issues** and marks
   failed pages in full. Coverage requires complete containment of all
   affected printed and observed positions. Missing or partial coverage
   counts as a silent error, even if a nearby warning was useful.
   The production caller owns review policy and release decisions.

## Reproduction record

The primary build uses Python 3.12 and Pillow 10.2.0. These digests
exclude random transport IDs. Rerendering with a different font or
decoder can change the inputs. The alternate Pillow 13.0.0 build
gave the same counts on the lab machine.

| Item | Digest or revision |
| --- | --- |
| Roster, both runs | `1d704499675f35a6bcca59b27037d0cdac4c59a26091c2b7086b8922c291a59a` |
| With faults | `scripted-v1-0ff139ecd71e78d43d8a75799db97a7c739fe83de3613c2a1adc55e5591046bd` |
| Clean | `scripted-v1-64d6c032351f24e994bee08957a200472dade872ec4757c3fa78f56f94228b9c` |

These checks exercise the local reading and review path. Production
use still needs a qualified model, approved Gateway access, caller-side
permission checks and validation on independent documents. See the
[implementation reviews](plan-13.md) and [cross-checks](plan-14.md).
