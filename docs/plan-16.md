# Find a warning across the local example

Start at Reader `9b9f808`. The [printed amount example](amounts.md)
has nine displayed issues on four of six pages. The page tab shows only
the current page. Following all warnings requires opening each document
and checking every page. Add one way to find a warning anywhere in the
open synthetic pack and go directly to the corresponding evidence.

## One local UI step

- Add a bilingual **All issues** control with a total. Keep the
  **Issues** tab and count local to the page. In the list, group by
  document and page in their existing order. Keep every displayed issue
  occurrence, including repetitions. Distinguish duplicate titles,
  multiple owners of the same word and repeated issue labels. Give
  owners their field or table and cell names when supplied. Keep an
  issue visible without a word or location.
- Use only the existing validated projection. The list is scoped to the
  whole open example, independently of the document title search.
  Derive counts from issues, never the evaluator, an expected answer,
  confidence, suggestion text or a corrected transcript. Distinguish a
  warning count from an error count and show a cautious empty state.
- Keep navigation available by touch and keyboard. Support opening with
  `I`, moving among issues with arrow keys, Home and End, activating a
  result and closing with Escape. Use the existing dialog conventions.
  Preserve language, original or reading copy, and outline preference.
  Dismissal must leave the prior selection and search unchanged. On
  activation clear an incompatible title filter, focus the exact issue,
  reveal the correct area when visible and retain the links back to the
  evidence. Keep shortcuts out of search, composition and open dialogs.
- No storage, hidden images, network requests, decision actions, new
  fields on the wire, caller integration or changes to the trial, OCR,
  scoring or archived studies. All bundled pages are invented. Each
  product must independently limit what its own user can see before
  counting or listing anything.

## Verification

Obtain independent Codex review of this plan and the finished step.
Exercise all four trial variants in Chromium and WebKitGTK, in Bangla
and English, both coordinate systems and narrow and desktop layouts.
Open repeated warnings, missing words and a synthetic case with no box.
Check exact focus, dismissal, scrolling, original image selection,
keyboard handling, language, empty state, privacy and regression counts.
Record the fixes, revisions and test results and rebuild the local
preview from its validated review export. Keep earlier files intact.

## Reviews and results

Independent Codex review of `04fc956` confirmed the page counts in
all four examples. Three entries on the last statement page share a
word. Two more share a title. The reviewer recommended preserving
the exact document, page and issue occurrence and checking a table
warning and an issue with no location outside the standard examples.
No blocker was found.

The [viewer](review-ui.md#find-an-issue-across-documents) at `0916d03`
adds **All issues** and the **I** shortcut. It uses the supplied
page issues only. A narrow-screen test found that opening the list
immediately after a previous close could leave the first focused
button above the scroll area. Reset the shared dialog's scroll
position before revealing the current entry. Reopening after looking
at the last warning now returns to a visible row. All nine warnings
fit a 1440 × 900 window in either language.

Independent review checked `0916d03`, the guide at `76c0a5f` and
the [browser checks](../ui/review/check-issues.js) at `494ddbf`.
The reviewer completed 312 Chromium and 212 WebKit warning jumps
including repeated owners, identical titles and absent positions.
Keyboard, touch, focus restoration, composition, the document filter,
owner links and offline behaviour passed. All 13 focused UI tests
and 65 guide links including 12 fragments passed.

At `494ddbf` the four standard variants ran in Chromium at four sizes
and WebKitGTK at three. Each size covered both languages and both images.

| Variant | Issues | Pages with issues | Selections per size | Issue jumps per size |
| --- | ---: | ---: | ---: | ---: |
| Scripted faults | 8 | 3 | 1,576 | 32 |
| Faults with amount check | 9 | 4 | 1,580 | 36 |
| Clean control | 0 | 0 | 1,548 | 0 |
| Clean with amount check | 0 | 0 | 1,548 | 0 |

All 28 runs passed, covering 43,764 placements or keyboard selections,
476 jumps, 420 return trips through owners, 476 through words and 56
empty-list checks. The checks caught deliberate changes to a count,
an owner link, a frame and a focused row's scroll position. Offscreen
WebKitGTK emitted its existing GDK warnings. Physical devices, native
WebKit input and spoken screen-reader output remain untested.

Additional Chromium controls checked 46 combinations of language and
window size, 68 accessible warning names and 32 focus restorations in
forced-colour mode. A separate pack with no evaluator metrics contained
two documents with the same title, repeated page IDs across documents,
nonconsecutive page numbers, repeated cells in distinct tables, missing
positions and long labels. Active content in a label remained inert.

The extra pack exposed a limitation in the browser check on phones.
A wrapped warning or a magnified outline could exceed its entire pane.
The check at `f099cbc` verifies that the start is visible, scrolls to
the far edge and restores the view. Ordinary items must still fit in
full. Only the test changed. Independent Codex review replayed all 88
extra jumps at both 320 × 568 and 390 × 844 and confirmed that clipping
an ordinary item at any edge still fails.

The revised check passed at all seven browser sizes with the extra
pack and the four standard variants. It exercised 616 extra jumps and
repeated the 476 standard jumps. The full browser suites also passed
on the delivered amount example at each size, with 1,580 selections,
12 digit suggestions, 88 numeric crop comparisons and 36 warning jumps
per size.

The final Python suite collected 424 tests per installation with the
new viewer. All 424 passed on the system build in 94.234 seconds.
The benchmark build passed 423 in 80.668 seconds, skipping an older
test pinned to the system renderer. With site packages disabled 346
passed in 28.989 seconds and 78 optional tests skipped.

Both [local examples](amounts.md#try-the-bilingual-example) were
rebuilt from the verified scripted exports. Each HTML file matches the
tested copy and its own rendered JSON byte for byte. All twelve payload
hashes, file modes, paired source positions and fresh scores passed.
No older preview, source reading or application setting changed.
