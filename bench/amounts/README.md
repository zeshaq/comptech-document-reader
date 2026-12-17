# Paired checks on printed amounts

This is the independent synthetic challenge for [plan 15](../../docs/plan-15.md).
Freeze the reader method and this generator and scorer in Git **before** the
first comparison. Never use this panel to choose a font, recognizer,
threshold, prompt, preprocessing step or release policy. Use separate
invented examples for development. The panel reads no saved study,
calls no service and uses no model.

[Read the first frozen results](results.md). They report exact
suggestions, inconclusive comparisons and the cost of inspecting
correct readings separately.
The [matched JPEG study](captures.md) repeats a new set of 576
values before and after compression with identical word positions.

## Reproduce the input

Run from the repository root with Python 3.12 and Pillow with RAQM.
[The renderer](render.py) verifies the five Noto files installed in
`/usr/share/fonts/truetype/noto` by SHA-256. Preflight renders and hashes
the entire panel without importing the amount checker.

```sh
.benchmark-env/bin/python -B -m bench.amounts --design
```

The two local builds have distinct raster fingerprints. The reference
run uses the [benchmark installation](../requirements.txt). Treat a
second build as a rendering check on the same values. Do not pool the
two runs as independent observations.

| Installation | Pillow | FreeType | libjpeg | RAQM | Design SHA-256 |
| --- | --- | --- | --- | --- | --- |
| Benchmark | 13.0.0 | 2.14.3 | 6.2 | 0.11.0 | `809c199d8835924186ae167d6474fb3cfd668947dc5b336c21053637f5411847` |
| System | 10.2.0 | 2.13.2 | 8.0 | 0.10.1 | `5361c8fdee043fdecd617b77c644ded206097612c619484a87dbabdbe8d950e6` |

After both freezes, use the corresponding published fingerprint. A mismatch
stops the run before any reader call. A second digest made during scoring
must match before the program releases the aggregate JSON.

```sh
.benchmark-env/bin/python -B -m bench.amounts --evaluate 809c199d8835924186ae167d6474fb3cfd668947dc5b336c21053637f5411847
```

The digest starts with `amount-panel-v1` and a newline. Each additional
line is compact UTF-8 JSON with sorted keys. It binds a case, dimensions,
SHA-256 of the decoded grey pixels, owner, assigned area, token indices,
template and both complete Reader inputs. Keep output outside Git.
The CLI emits only the design identity, counts and fixed group labels.
It exports no pages, candidate strings, exception details or private paths.

## Sampling and controls

One pair is one independently issued value on one invented sheet. The
3,168 reader calls cover **1,584 pairs**. Each pair supplies a correct
transcript and a controlled change on the identical pixels, positions
and template. Both line text and word text follow the supplied reading.
The script labels follow those strings. Demonstration confidences are
constant at 0.8 and carry no accuracy claim. A deterministic bit sets the
call order. The observer gets the ordinary form template and one reading
at a time, with no answer key, edit name or pair ID.

[The design](design.py) takes SHA-256 bytes of each factor combination
and a bounded counter to choose digits, punctuation, size, currency and
order. Across sources the issued magnitudes and their altered counterparts
never repeat, ignoring script, grouping, sign, leading zeros and insignificant
fractional zeros. The 1,584 pairs contain 2,587 distinct magnitudes.
A spelling-only edit can preserve the magnitude within one pair. Five of
the 144 insertions add a leading zero. No fitted parameters or prior
study values are used as inputs.

The primary `clear` group has 1,152 pairs, one at each combination below.

| Factor | Levels |
| --- | --- |
| Layout | Fixed amount zone, same-line label, interior of a two-column ruled table with a header |
| Requested kind | Amount, number |
| Printed digits | ASCII, Bangla, alternating mixed script |
| Numeric face | Noto Sans Bengali and Noto Serif Bengali, each regular and bold |
| Capture | Uncompressed grey, grey JPEG at quality 78 decoded back to pixels |
| Change | Substitute a digit, switch one digit's script, insert a digit, delete a digit, remove a sign, remove a decimal point, remove grouping commas, remove a leading zero |

Sizes are 21, 27 and 33 pixels. The design includes both thousands and
lakh or crore grouping, positive signs, ASCII hyphens, mathematical minus
signs and decimal precision up to two places. Amounts can have a separate
`BDT`, `Tk.` or `৳` prefix, a `টাকা` suffix or no currency. Numeric
tokens use faces with coverage for both digit sets. Latin labels and
currency abbreviations use Noto Sans. Word boxes enclose the original
mask with a two-pixel margin and stay fixed through compression or damage.
These are supplied locations, so this cannot measure word detection.

Six additional conditions each contain 72 pairs, one per layout, script,
face and capture. All use amount fields or cells and a digit substitution.
They remain outside the primary group.

- `unsupported` covers currency attached to the numeric token, a separately
  boxed minus sign, and an amount split into separate words.
- `damaged` covers faint numeric ink, a nine-pixel white vertical occlusion,
  and an unassigned dark stroke before the amount.

The intended print defines the correct arm even where damage destroys
visible information. A refusal can be desirable. These controls diagnose
failure modes and cannot establish an expected recognition rate.

## Read the score

[The scorer](score.py) invokes `reader.observations.review_page` with
`check_amounts=True`. Every group reports `paired`, `correct` and
`changed` counts. The `by_*` breakdowns refer only to the clear group.
The `controls` breakdown separates all six diagnostic conditions.
Each arm's denominator is `attempts`, including refusals and failures.

- The mutually exclusive arm outcomes are `agrees`, `differs`,
  `inconclusive`, `not_observed`, `unassigned`, `missing_check`,
  `call_failed` and `invalid_reply`. An inconclusive comparison is the
  explicit unconfirmed result. An extraction that withholds conversion
  has its own `not_observed` count. A missing assignment or a missing
  comparison on an observed target is separate.
- `exact_suggestions` and `wrong_suggestions` partition differences.
  The suggestion must match the issued numeric spelling exactly, including
  script, zeros, sign and punctuation. There is no normalization or joining.
  Currency is outside the numeric claim, including an initial `৳` in the
  attached control. Every agreement on a changed token is a
  `false_agreements` event.
- `linked_warnings` requires the right comparison code, owner, full assigned
  area and ordered references to every value word. `link_faults` includes
  absent, duplicate or stale issue links and unexpected amount issues.
  `changed_without_link` includes every altered reading lacking this
  warning, even a failed call. It need not imply automatic delivery.
- `amount_full`, `amount_partial` and `amount_none` measure geometric
  coverage by amount issues. The `combined_*` counts include other issues.
  Full coverage requires an enclosing valid rectangle for each supplied
  value word including separate signs and currency. A partial mark touches
  a word while leaving some part uncovered. A failed or invalid response
  provides no usable mark. Geometric coverage alone cannot verify a link.
- `correct_amount_warnings` counts correct readings touched by amount
  issues, including requests to inspect unconfirmed values. `newly_marked`
  and `newly_full` compare all issue rectangles with the other issues
  in the same opt-in response. They count affected values once each.
  This comparison does not run or reconstruct a separate default method.
- `both_decisive` counts pairs with two proposals, using the supplied
  numeric token on agreement. `conflicting_proposals` counts disagreements
  between those proposals on identical ink. `discriminated` requires a
  clean agreement with no amount issue and an exact, properly linked
  suggestion on the altered arm.

The tests use stand-ins, including the existing extraction path for
invented layouts. They never apply the new checker to these cases.

```sh
python3 -B -m unittest discover -s tests -p test_amount_panel.py
python3 -B -S -m unittest discover -s tests -p test_amount_panel.py
```
