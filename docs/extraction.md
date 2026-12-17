# Fields and ruled tables on a reading copy

[Extraction v1](../reader/extraction/) works offline on one completed,
validated [Reader page](integration.md#request-and-reply). It uses the
positioned words and greyscale pixels already available to the caller.
It makes no model call, stores no page and sets no acceptance threshold.
This is a local Python interface for the [printed review trial](plan-13.md).

## Select the evidence

Bind the request, authorised caller, call and correlation IDs, accepted
document, page, model and template versions before extraction. Pass the
upright reading copy as row-major, one-byte greyscale pixels. If the page
contains a lab `reading_copy`, or an unprepared document `raster`, the
helper checks the frame and its canonical lab PNG against these pixels.
For an unprepared PNG the caller must retain the correct raster from the
request. A page number and a copy version alone cannot identify a file.

For a 1,000 × 1,300 copy the caller could request a fixed code, a name
located by its label and a table with one header row.

```python
from reader.extraction import extract_page

template = {
    "version": "form-v1",
    "fields": [
        {"id": "account", "kind": "id", "bounds": [340, 75, 680, 125]},
        {"id": "holder", "kind": "name", "labels": ["Name:", "নাম:"]},
    ],
    "tables": [
        {"id": "items", "bounds": [20, 410, 980, 850],
         "kinds": ["text", "number", "amount"], "header_rows": 1},
    ],
}
result = extract_page(page, 1000, 1300, pixels, template=template)
```

The result carries `version`, `template_version`, `page`, `copy_version`,
`fields`, `tables` and `warnings`. Omit either selection for automatic
detection or give an empty list to disable it. Omitting the whole
template enables both detectors. Every `box` identifies the page, copy
version and top-left pixel grid. Its `bounds` are integer
`[left, top, right, bottom]` with right and bottom excluded. Use the
existing [source transform](formats.md) to display the original.

## Read a field

- A fixed `bounds` selects every intersecting word in reading order,
  including words without digits. Draw the zone inside any border.
  An edge touch has zero area. A clipped word blocks conversion.
  Use a fixed zone for a multiline address.
- A `labels` list supplies literal alternatives. Match complete words
  with NFC and case folding. A trailing colon requires a separator
  in print. Accept `:`, `ঃ` or `：` on the label or in its own word.
  An undecorated setting also permits a bare label at line start.
  For example, `Account` can match an unpunctuated heading as well as
  the account field. A duplicate leaves the result ambiguous.
- Combine both settings to search inside a rectangle containing the
  label and its entire value. Keep other fields outside. Read only
  the words following the label on that line and stop at another
  recognised label. Never borrow the next line or slice an OCR word.
  A token like `Other:123` in a name can hide an unknown field.
  Keep the token and withhold conversion. Allow common Bangla
  abbreviations, an internal visarga and numeric times or ratios.
  Automatic detection uses a small [English and Bangla dictionary](../reader/extraction/_fields.py)
  with a required separator. It skips labels in detected tables.

A field has an `id`, `kind`, `status`, `issues`, `box`, `anchors`, `words`,
`text` and `normalized`. The box is the fixed zone or the envelope of
the words following a label. A missing labelled value can have a null
box. Each anchor and value word retains the original `text`, `script`,
`box`, `confidence`, `line_confidence` and zero-based `line_index` and
`word_index` into the supplied page. Keep the page for the full line
and its source boxes. There is no derived field or cell score.

| Status | Meaning |
| --- | --- |
| `observed` | A supported display conversion is available. OCR can still be wrong. |
| `empty` | A fixed zone or cell has neither a word nor a pixel darker than 128. |
| `missing` | A label or following value was absent, or ink had no linked word. |
| `ambiguous` | Inspect issues such as `crossing`, `overlapping_words`, `duplicate_label`, `unread_ink`, `line_conflict` or `ambiguous_date`. |
| `invalid` | The spelling does not fit the requested conversion or exceeds its limit. |

`text` displays the collected words with original separators where
available and a newline between lines. On ambiguity these are candidate
words only. `normalized` is null unless the status is `observed`.
A line whose tokens disagree with its words prevents conversion.
Checks for unassigned dark ink cover the selected area or the span
from a label through its observed words. A misplaced template, a missing
word outside that area and a plausible digit substitution can escape
these checks. Retain separate [digit observations](digits.md).

| Kind | Conversion and limits |
| --- | --- |
| `text`, `name`, `address` | NFC spelling. No inferred personal or address components. |
| `id` | One token of Latin ASCII letters and ASCII or Bengali digits with optional internal hyphens or slashes. Require a digit. Preserve letters and leading zeroes. `০0৩৯` gives `0039`. |
| `number`, `amount` | Convert digits to ASCII. Validate thousands or lakh and crore comma groups before removing commas. Preserve sign and decimal precision without floating point. Allow up to two decimal places for taka and one optional `৳`, `Tk`, `Tk.`, `BDT` or `টাকা`. `৳ ১,২৩,৪৫৬.৭৮` gives `123456.78`. Never concatenate separate number tokens. |
| `date` | Gregorian dates with a four-digit year. Accept year first, or year last when only one date is possible, with consistent `-`, `/` or `.`. Support English and Bangla Gregorian month names. `১৮ জুন ২০২৬` gives `2026-06-18`. `০১/০২/২০২৬` stays ambiguous. Bengali calendar conversion remains open. |

## Inspect the grid separately

The detector follows connected dark rules independently of the words.
Use clean, axis-aligned grids on light paper with two or more rows and
columns. Rules should be 1–4 pixels thick, with starts at least 24 pixels
apart. Leave white space between tables and around text. A complete
missing divider segment can indicate a merge. The surrounding walls
must enclose a rectangle without internal slits. Broken rules,
nonrectangular joins and nested grids can produce `irregular_grid` or
`overlapping_tables`. Entirely invisible rows or columns cannot be
recovered. A completely erased divider can look like a real span.
Unruled, skewed, open or very faint tables can be missed.

Automatic tables are ordered by top then left. Unsupported detected grids
give warning codes. In a template, each table `bounds` must enclose one
whole grid and each grid can serve just one search. An unresolved search
returns the requested ID with no cells and a reason in `issues`.
Optional `kinds` must match the column count. The first row defaults to
text when kinds are supplied. Set `header_rows` to zero for no header.
A cell spanning different column kinds also uses text.

Table boxes include the outer rules. `rows` and `columns` count the
visible divisions. `cells` are in row-major order with zero-based `row`
and `column`, positive `row_span` and `column_span`, and interior boxes
excluding the borders. Each cell carries the same value evidence as
a field except for the ID and anchors. A crossing word appears once in
the table's `unassigned_words`. Affected cells withhold conversion.
If a fixed field and a table cell claim the same word, both keep
the original text with `shared_word` and withhold conversion.
To read only a known area inside a grid, disable table detection for
that pass with `tables: []`.

## Check numbers and assignments

Use [review_page](../reader/observations.py) to obtain the extraction,
digit comparison and observations in one pass. It takes the same inputs
as `extract_page` and an optional dict of field constraints. For example,
use the `account` field in the [template above](#select-the-evidence).

```python
from reader.observations import review_page

observed = review_page(page, 1000, 1300, pixels, template=template,
                       settings={"account": {"required": True, "digits": 8}})
fields = observed["extraction"]["fields"]
issues = observed["issues"]
```

Only existing field IDs are accepted. Use a boolean `required` and,
for an identifier expected to be a single sequence of digits, an integer
`digits` from 1 to 24. A setting describes the form. It never supplies
the expected answer. The `observations-v1` result leaves the original
characters, normalized display value and scores unchanged. For a split
code or a crossing the extraction may already withhold conversion.

| Observation | Evidence |
| --- | --- |
| `required`, `unread_ink` | The required area is empty, or there are dark marks without a matching word. A missing label can have no known position. |
| `split`, `multiple` | Consecutive same-line digit pieces total the expected length, or each piece is a complete code. Keep the individual occurrences. |
| `length`, `unexpected` | A single code has the wrong length, or the words do not fit the declared pattern. |
| `crossing`, `merged`, `shared_word` | A word crosses a boundary, a numeric reading is claimed by separate disjoint areas, or areas share evidence. Inspect the original. |
| `digit_difference`, `possible_swap` | A visual suggestion differs. A swap needs unique reciprocal suggestions in different assigned areas with disjoint word boxes. Neither is a correction. |
| `line_conflict`, `unconfirmed` | Line text and words disagree, or a comparison was unavailable or exceeded a limit. A line-only addition can lack a box. |
| `amount_difference`, `amount_unconfirmed` | With `check_amounts=True`, a printed number suggests another spelling or needs inspection. Both link the full assigned area. |

Each issue has a `code`, optional position and zero-based `refs` into
the line and word lists. Check `field_id` or `cell_id` when present.
Cell IDs are `table.row.column`. Unresolved table searches and unassigned
table words carry `table_id`. Line-only additions carry `line_index`.
The full `checks` object also retains individual inconclusive results
and reasons. The helper recomputes the comparison from the same pixels
and rejects a conflicting supplied `digit_checks` report.

These are review clues. The [independent evaluator](../bench/pilot/)
uses a labelled roster to measure actual missing and misassigned
numbers. In the [six-page example](review-trial.md) a formatted amount
produces no warning by default. The separate [printed amount check](amounts.md)
exposes the discrepancy. Pass `check_amounts=True` to `review_page`
to include the optional `amount_checks` object in local observations.

## Limits and checks

Use at most 4,096 pixels per side and two million pixels, 256 lines,
2,048 words and 256 KiB of combined UTF-8 line and word text. Numeric
and date conversions take at most 128 characters. Supply at most 64
fields, 16 aliases per field and 16 tables. Each grid permits 64 rows
and 32 columns, with 1,024 unmerged positions across the page. Guards
also bound repeated regions and evidence. Invalid settings, stale frames
and exceeded work limits raise `ValueError`. Pass a `check` callback
that raises on cancellation or expiry to discard the whole result.

Run the standard-library checks from the repository root.

```sh
python3 -B -S -m unittest discover -s tests -p 'test_extraction*.py'
```

The [tests](../tests/test_extraction.py) draw each cell's edges from
independent rectangular covers. Of 322 partitions of a three-by-three
board, 219 leave every division visible. Those 219 cover 1,327 cells.
The tests also remove word evidence from a merged heading, clip searches,
break dividers and distinguish missed ink from clean blank interiors.
These invented controls exercise geometry and conversion only.
