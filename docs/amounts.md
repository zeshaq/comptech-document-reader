# Check a printed amount against the page

The [payment receipt](review-ui.md#check-the-amount-on-a-receipt) shows
**২৩০.০০** in print. The scripted reader reports **২৮০.০০**, assigns
the word a score of `0.999` and converts the text to `280.00`.
The optional checker reads the image of that word independently and
suggests **২৩০.০০**. The original text, score and conversion stay visible.

## Try the bilingual example

Use the [six-page trial prerequisites](review-trial.md#build-and-inspect)
and the [eight pinned Noto font files](../reader/digit_shapes.py).
Use a fresh name for each generated file and directory.

```sh
mkdir -p preview
python3 -B -m trials.review --check-amounts --preview preview/amounts.html --export preview/amounts-data
python3 -B -m trials.review --check-amounts --clean --preview preview/amounts-clean.html --export preview/amounts-clean
python3 -BS -m bench.pilot preview/amounts-data/roster.json preview/amounts-data/run.json
```

Open `preview/amounts.html` locally. Select the small image of the
number to enlarge it. Switch to **Original** for the stored JPEG, or **বাংলা**
for Bangla labels. In **Issues**, follow the warning back to **Amount
paid**. The numeric word links to its line and original score. The
inspector also works on a ruled cell. In **Sales invoice**, try the
quantity and price cells.

Press **I** for [all issues](review-ui.md#find-an-issue-across-documents).
Compare `preview/amounts-clean.html` to see the same pages with the
correct scripted readings and no issues.

| Six scripted pages | Default, faults | Checked, faults | Checked, clean |
| --- | ---: | ---: | ---: |
| Raw exact words at their positions | 219/227 | 219/227 | 227/227 |
| Raw exact numeric values | 33/41 | 33/41 | 41/41 |
| Numeric errors completely covered | 7/8 | 8/8 | No errors |
| Pages with a warning | 3 | 4 | 0 |
| Distinct marked regions | 8 | 9 | 0 |
| Returned words held by the example | 6 | 7 | 0 |
| Correct words among those held | 0 | 0 | 0 |
| Amount checks, matched / differed / inconclusive | Off | 21 / 1 / 0 | 22 / 0 / 0 |

The 41 reference values include identifiers, missing values and
other numeric spans. Only 22 are observed fields or cells of kind
`number` or `amount`. The 219 exact words stay exact in both faulty
runs. The opted-in example holds one additional word, the misread
amount. It changes no OCR. Product teams own any decision to withhold,
correct or accept a reading.

This example informed development. In a [new frozen comparison](../bench/amounts/results.md)
the reference build made exact suggestions on 647 of 1,152 changed
values. The other 505 required inspection, even with correct text.
On [576 other values](../bench/amounts/captures.md), the same correct
readings required 85 inspections on uncompressed pages and 426 after
one JPEG compression at quality 78. Keep the original pixels when
available. Saving an existing JPEG as PNG cannot recover lost detail.

The [archived line comparison](../bench/pilot/contexts.md) measures
review effort when only word or line areas are available.

## Use the local check

Pass a validated page, its matching upright greyscale pixels and
the caller's existing [field and table settings](extraction.md#select-the-evidence).

```python
from reader.observations import review_page

report = review_page(page, width, height, pixels, template=template, check_amounts=True)
for item in report["amount_checks"]["items"]:
    word = page["lines"][item["line_index"]]["words"][item["word_index"]]
    if item["status"] == "differs":
        print(word["text"], item["candidate"])  # Invented lab input only.
```

The local Python flag defaults to `False`. It adds no HTTP option and
does not change the signed client, gateway, model, extraction or the
original [digit checks](digits.md). It runs after a completed page.
The caller must still bind the request, identity, document, model,
page and raster. A copy version alone cannot identify a document.
A supplied comparison for an enabled check must equal the recomputed
one. Cancellation propagates through the caller's `check` callback.

The optional `amount_checks` member of `observations-v1` holds
`method` (`printed-amount-v1`), `page`, `copy_version` and `items`.
Items follow extraction order, fields first, then table cells. Each
carries exactly one non-null `field_id` or `cell_id` and the numeric
word's zero-based `line_index` and `word_index`. Cell IDs use the
table name and the anchor row and column, including for spanning cells.

| Status | Extra data | Meaning |
| --- | --- | --- |
| `agrees` | None | The literal numeric token matches this visual comparison. Currency remains outside the claim. |
| `differs` | `candidate` | Another literal spelling fits the ink. The suggestion has no score. Inspect `amount_difference`. |
| `inconclusive` | `reason` | The comparison could not support one spelling. Inspect `amount_unconfirmed`. |

Every difference or unresolved result points to the **whole assigned
area** and the exact word occurrences, including any separately boxed
currency. A fixed field uses its declared area. A label can yield only
the assigned word envelope. A cell uses its interior. A warning can miss
a mark outside that area. A difference on an identifier also uses the
assigned area when it has one observed owner. Ambiguous ownership keeps
the warning at the word. Missing, invalid, empty and ambiguous values
retain extraction evidence without an amount comparison.

The trial writes full observations in `evidence.json`. The optional
`review.json` projection has `amount_method` and a nested `amount_check`
on each eligible owner. It removes the two redundant owner IDs after
checking the page, version, order and occurrence. Related warnings
can share one headline in the viewer. The JSON evidence retains the
original reasons.

## What the pixels can support

1. The [comparison](../reader/amounts.py) locates one numeric word in
   an observed value. It keeps separate unsigned currency words outside
   the crop. Attached currency, internal whitespace and a sign on the
   currency word are unsupported. Separate number pieces stay separate.
2. Inspect two rows above and below the word and up to half its height
   horizontally, rounded up and bounded to 3–24 pixels. Stop at a
   separately assigned currency box. Reject page-edge contact, no gap
   at the currency, dark fragments and detached pale marks in this margin.
3. The [shape reader](../reader/amount_shapes.py) receives only the
   greyscale crop, its dimensions and a cancellation callback. It checks
   contrast, connected components at four ink levels and clusters of
   faint ink outside a one-pixel fringe. It takes the character count
   from the ink. A comma, decimal point or sign needs its own evidence.
4. Compare component shapes, size, baseline and spacing against one
   font and size at a time. The eight pinned Sans and Serif faces use
   integer sizes 16–56. Confusable letters and distinct long dashes
   can veto a match. Require separation from competing spellings.
   Cache only fixed font material. The first call builds samples locally.
5. Check syntax with the existing number or amount rules. A conflicting
   conclusive digit comparison vetoes the proposed spelling. Neither
   syntax, the OCR confidence, a declared length nor a computed sum
   selects a candidate. Compare the original strings literally, preserving
   signs, grouping, decimal precision, mixed scripts and leading zeroes.

| Inconclusive reason | What to inspect |
| --- | --- |
| `unsupported_token`, `line_conflict` | Currency or sign placement, spaces, line and word evidence |
| `geometry`, `segmentation` | Crop edges, separate marks, touching or faint strokes, character size |
| `low_contrast`, `ambiguous` | Legibility, competing shapes, incompatible syntax or disagreement with another visual check |
| `length_limit`, `box_limit`, `page_limit` | The bounded work described below |
| `unavailable` | Optional Pillow components or a missing or unverified reference font |

Each crop is bounded to 1,024 × 128 and 32,768 pixels. Limit each
spelling to 24 characters. Inspect at most 64 eligible items with
a prior digit record, 256,000 crop pixels and 256 characters across
the page, charging the longer of the OCR token and any suggestion.
The existing digit comparison has a separate budget. It can report
`page_limit` where the amount comparison still succeeds. Keep both
results. Items beyond a limit remain visible as unresolved.

A match is visual. Several Unicode hyphens produce identical pixels.
A very pale, missing or distant sign can leave no usable evidence.
In one independent control a sign with grey level 240 on white, or a
12-pixel gap beside a tight 24-pixel-high word, could escape notice.
Lossy images, small print, unusual fonts, handwriting and clipped or
touching marks need independent review. This lab check does not verify
a currency, reconstruct a missing amount, calculate a balance or
authorize automatic delivery.

See [plan 15](plan-15.md) for the revisions and independent checks.
