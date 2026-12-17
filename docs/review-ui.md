# Review an invented document

Build one local HTML file from the [printed review trial](review-trial.md).
Use a new output path. The builder runs the synthetic Reader and a
scripted gateway on loopback. Opening the result requires only a browser.

```sh
mkdir -p preview
python3 -B -m trials.review --preview preview/review.html
```

Open `preview/review.html` directly. **বাংলা** changes the interface to
Bangla. **English** switches back. Search by either document title.
A change of language keeps the page, selected item, image, zoom and
search. The interface preserves spelling, combining signs and digit
scripts in every reading.

## Find an issue across documents

Choose **All issues** in the header or press **I**. On a small screen
the button shows a warning triangle and the total. **সব সতর্কতা**
opens the same list in Bangla. The **Issues** tab beside the image
counts only the current page.

Each section identifies the document, its order in the example and the
page. Select a row to focus the exact warning. Follow its field, cell
or source word links to inspect the evidence. A missing word can still
have a known area. If the warning has no area, the list says **No
position supplied** and the page has no selected outline.

Try **Account statement** on its second page. **Branch** and **Batch**
both report a crossing on the same reading. Switch between them to see
two different areas. The two possible swaps also have distinct entries.
Counts describe warnings. Several can refer to the same reading, and an
error can still go unmarked.

- In the list, use Up and Down, Home or End. Enter and Space open
  the focused warning. Opening the list again returns to that warning
  while it remains selected. Escape closes the list without navigating.
- The list always covers the whole synthetic file, even when the
  document search is filtered. A jump keeps a compatible search and
  clears it if it would hide the destination. Language, original or
  reading copy and outline visibility stay as selected.
- The default example has eight issues on three of its six pages.
  With amount checks enabled, it has nine on four pages. The clean
  controls have zero. The [navigation checks](plan-16.md) include
  examples without evaluation metrics.

## Check the amount on a receipt

To include the [printed number comparison](amounts.md), build a
second file. This leaves the original example available for comparison.

```sh
python3 -B -m trials.review --check-amounts --preview preview/amounts.html
```

Open `preview/amounts.html`. It starts at **Payment receipt** with
**Amount paid** selected. The word as read is **২৮০.০০** and its
normalized value is `280.00`. The separate comparison suggests
**২৩০.০০**. Compare the second digit against the printed image.

1. Select the small image to enlarge it. Press **Escape** to return.
   **Original** shows the same word on the sideways JPEG. **Reading
   copy** restores the upright view. Each crop comes directly from
   the selected image and its word bounds. The comparison itself
   always uses the reading copy.
2. Select **২৮০.০০** under **Word as read**. The word's scripted score
   is `0.999`. The separate digit check cannot compare this decimal
   form. Only the printed number check supplies this suggestion.
   No score or correction is applied to the suggestion.
3. Choose **Issues** to see the full review area. Select the field
   link to return to the reading. For a checked table cell, **Tables**
   brings the selected word back to its cell. Select **বাংলা** at any
   step to keep the evidence in place and change the controls.

Try **Sales invoice** as well. The total has a separate **৳** word.
Both words belong to the field. Only the numeric word has a comparison.
The full reading preserves currency and signs. A match covers only the
checked word. An unconfirmed result shows a reason without a suggestion.
If a suggestion has a different length, compare the two complete words.
The viewer marks changed characters only for equal lengths.

The optional screen links each observed number or amount to its
`printed-amount-v1` result. The scripted example has 22 checks, with one
difference and 21 matches. All 22 match in the clean control. The
warning for the receipt brings the number of fully covered numeric
errors from seven to eight. No original reading changes. A caller must
still decide what to review and what to deliver.

## Follow an invoice number

1. On **Sales invoice**, the first field reads **০০৮৭২**. The normalized
   identifier is `00872`. Both preserve the two leading zeroes. The
   field outline is `[643, 204, 940, 273]` on the reading copy. Blue
   dashes enclose the actual word at `[659, 224, 789, 253]`.
2. Choose the word under **Source words**. Its scripted score is `0.97`.
   The digit comparison suggests **০০৪৭২**, or `00472`. The differing
   third character is marked in each string. The suggestion has no
   score and the image has only a word box. The original reading and
   its normalized value remain unchanged.
3. Choose **View line 7** for the separate line text and score. In
   **Text**, selecting a line number shows its supplied text even if
   its spacing or spelling differs from the individual words. Select
   a word on the image to return to its position in the text.
4. Choose **Tables** and inspect the subtotal spanning three columns.
   Open the second page to see a package spanning two rows. Spans
   occupy one cell each. Each source word remains individually selectable.

## More cases

| Document | What to inspect |
| --- | --- |
| Bank application | The account number has two pieces. Inspect each word separately. The branch code has ink but no word. Its location remains available. |
| Payment receipt | Switch from **Reading copy** to **Original** to inspect a sideways JPEG. In the default preview the amount error has no warning. |
| Account statement, page 1 | Select one of the three empty transaction cells, then inspect a separate balance table. A cell can have a location without a reading. |
| Account statement, page 2 | Two words have suggestions consistent with a swap. One other reading crosses two field areas. Check both outlines and the shared word. |

The page controls move through the current document. On small screens
use **Browse documents** to open the document list and page thumbnails.
Narrow layouts start at page width. **Fit page** shows the entire image.
The percentage button returns to actual pixel size. Zoom and pan for
small marks. **Show outlines** toggles the active layer.

**Fields**, **Tables**, **Text** and **Issues** each control which items
can be selected on the page. Select either the outline or the corresponding
entry. **Printed label** follows the label words independently, including
when the value is missing. A field, cell or issue can point to several
separate words. Use
the links under **Source words** to see the individual scores. Field and
cell scores are unavailable. An empty cell, missing word, invalid value
and ambiguous assignment remain distinct. The caller owns review and
acceptance decisions.

### Keyboard

Tab to a tab heading. Left and right change tabs. Tab again to reach
the current entry. Arrow keys select adjacent entries in reading order.
Home and End move to the first and last entries. Enter and Space activate
buttons. The keyboard button opens the shortcut list.

| Keys | Action |
| --- | --- |
| `I` | List all issues in the open example |
| `/` | Find a document. Enter opens the first result. |
| Page Up, Page Down | Previous or next page |
| `V` | Switch between original and reading copy |
| `B` | Show or hide outlines |
| `−`, `+`, `0` | Zoom out, zoom in, fit page |
| Escape | Close a dialog |

## Evidence and scope

**Run details** identifies the current reader, model, scripted usage,
call and image versions. All coordinates are pixels from the top left
of the selected image, excluding the right and bottom edges. A PDF uses
its display raster. For JPEG and TIFF the original uses stored pixels.
The viewer uses the supplied coordinates in each frame and applies no
second rotation.

**Test results** shows optional aggregate counts from the evaluator.
The six-page example has 226 observed words against 227 reference words.
The page-level issues group observations at the same location. A single
error can affect several fields and a missing warning does not establish
correctness. An error without a warning, or with only partial coverage,
counts as silent. Keep measured errors separate from counts in the Issues
tab. The bundle contains no reference transcripts, per-item answers or
approval rules.

The [builder](../ui/review/) accepts the synthetic `review-v1` projection
of a completed local trial. It validates the display schema, PNG sizes,
page and occurrence links, bounds, digit comparisons and the coverage
of every table position. The [trial](../trials/review/) binds the
source document, request, version, receipt and usage before projection.
Do not use the HTML builder to authenticate a response or expose
restricted material. All bundled pages are accessible to anyone who
has the file. There are no uploads, remote fonts, network calls,
browser storage writes, corrections or live model calls.

## Check the preview

Use fresh builds from this revision for the following checks. An older
HTML file keeps its original scripts. Choose unused names for both
the build and the corresponding check if the example paths exist.

Run the Python checks with the standard library. The browser checks
use locally installed Node, Playwright and Chromium.

```sh
python3 -BS -m unittest discover -s tests -p 'test_review_ui*.py' -v
python3 -BS -m unittest discover -s tests -p 'test_review_amount_ui.py' -v
python3 -BS -m unittest discover -s tests -p 'test_review_projection.py' -v
node ui/review/check.cjs preview/review.html
node ui/review/check.cjs preview/amounts.html
```

The [offline Chromium check](../ui/review/check.cjs) exercises the
six-page example at 1440 × 900, 761 × 620, 390 × 844 and 320 × 568.
It matches all 25 fields, 49 cells, 86 lines, 226 words and eight
issue positions in both languages and both images. This gives 1,576
placements and 12 marked suggestions per size. The tests include
scripted touch input, accessibility-tree labels, keyboard navigation,
selection after zoom, table spans, empty cells and network isolation.
They also check the bilingual fallback when JavaScript is disabled.

The lab desktop also has PyGObject, GTK 3 and WebKit2 4.1. Run the
[second browser check](../ui/review/check_webkit.py) in an X11 session.

```sh
GDK_BACKEND=x11 python3 -B -m ui.review.check_webkit preview/review.html
GDK_BACKEND=x11 python3 -B -m ui.review.check_webkit preview/amounts.html
```

This exercises DOM keyboard events, focus, geometry, image decoding,
navigation, zoom, language and local storage at 1366 × 820, 390 × 844
and 320 × 568. Both scripts check the six-page examples. With amount
checks enabled, both compare all 22 crops pixel by pixel against each
displayed image in both languages, giving 88 checks per size. They
follow each comparison to the word and back to its owner. The amount
example adds one issue, bringing the placement count to 1,580 per size.
Both clean variants have 1,548 placements and zero digit suggestions.
For **All issues**, each browser follows 32 default or 36 opted-in
warning links per size across both frames and both languages.
WebKitGTK may print GTK offscreen window warnings.
Physical devices, native key input in WebKit and screen-reader speech
still need separate testing.

During the [plan](plan-13.md) implementation, visual and browser checks
caught a minimum height stretching small word boxes, adjacent score
labels running together and small initial images on phones. Keyboard
tests found that Enter could reactivate the previous dialog after a
search and the document drawer could lose focus at its breakpoint.
The fixes keep outline geometry separate from button sizing, preserve
the image selection and restore focus between the list and drawer.
