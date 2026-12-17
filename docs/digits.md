# Check printed codes in Bangla and English

A printed `00৪72` can be read as `00872`. Bengali `৪` represents four.
The two codes differ in both script and value. The comparison keeps the
original reading and its score. A second example, `০০৭` and `007`, has
the same value in different scripts. Both leading zeroes matter.

## See the examples

From the Reader root on the lab machine, run the following commands.
Choose a fresh file. Omit `--preview` to print the comparison only.

```sh
mkdir -p preview
python3 -B -m trials.digits --preview preview/digits.html
```

Open `preview/digits.html` locally. Choose a boxed word or use the left
and right arrows. Switch between **বাংলা** and **English**. Expand **Word
evidence and coordinates** to see the word and comparison. The seven
invented examples use scripted word readings, positions and scores. The
highlighted ink, magnified detail and position all come from one
greyscale page. The examples use only the code column. The browser
needs no server, network, uploads or storage.

Try **Workshop** for a digit read as a letter. **Stall code** contains
a genuine letter. **Ticket** has faint ink. **Book order** has a missing
character. The last three have no alternative. The check cannot insert
or delete a character.

Building the examples needs Python 3.11 or later, Pillow with FreeType
and RAQM and the lab's eight pinned Noto font files in
`/usr/share/fonts/truetype/noto`. The [fixed samples](../reader/digit_shapes.py)
use Sans and Serif, regular and bold, Latin and Bengali. Nothing is
downloaded. With Node, Playwright and Chromium installed locally,
`node trials/digits/check.cjs preview/digits.html` checks the file.

## Ask for the check

Only the **scripted loopback lab** accepts the optional boolean
`check_digits`. Add it to the usual [PNG request](../tests/fixtures/request.json)
or [single document page request](formats.md#read-one-page-over-loopback).
All three operations support it. The default is false. Wrong types and
duplicate keys fail before dispatch. The flag stays local. Omitted or
false gives the previous response. The separate signed client rejects
the field, including false.

A working example with the PNG fixture and a temporary stand-in follows.
It needs a free pair of loopback lab ports between 4010 and 4019.

```sh
PYTHONPATH=tests python3 -B - <<'PY'
from lab import ReadCase
case = ReadCase()
try:
    case.setUp()
    status, page = case.post(dict(case.req, check_digits=True))
    assert status == 200
    report = page["digit_checks"]
    for item in report["items"]:
        line = page["lines"][item["line_index"]]
        word = line["words"][item["word_index"]]
        print(word["text"], word["confidence"], item)
finally:
    case.doCleanups()
PY
```

The response includes `digit_checks` only on a successful opted-in
read. `method` is `noto-digits-v1`. Match `page` and `copy_version`
with the completed page. For each entry in `items`, use zero-based
`line_index` and `word_index` to find the unchanged word in `lines`.
Its `box` is on the reading copy. Use the existing `original_box` and
`source_box` where supplied. The check never invents character boxes.

The **Entry pass** example has the following comparison.

```json
{
  "line_index": 0, "word_index": 0, "status": "differs",
  "observed": {"ascii": "00872", "script": "ASCII"},
  "change": "value_and_script", "indices": [2],
  "candidate": {"text": "00৪72", "ascii": "00472", "script": "Mixed"}
}
```

- `observed` describes only the OCR word. `ascii` is a string preserving
  every digit and leading zero. `script` is `ASCII`, `Bengali` or `Mixed`,
  derived from the digits independently of the OCR's language label.
  A word containing other characters has `observed: null`. An overlong
  word has no `observed` field.
- `agrees` means the shapes support the same sequence. `differs` includes
  a separate candidate and zero-based character indices. `change` is
  `value`, `script`, `value_and_script` or `non_digit`. The last covers
  a reading containing a letter. No confidence is assigned to a candidate.
- `inconclusive` always gives a reason and no candidate. It can mean
  `unsupported_token`, `line_conflict`, `length_limit`, `box_limit`,
  `page_limit`, `low_contrast`, `segmentation`, `geometry`, `ambiguous`
  or `unavailable` for missing tools or changed fonts.
- `line_conflicts` lists up to 64 line indices where the whitespace-separated
  digit-bearing tokens differ from those in the words. This includes
  a number in the line alone. `omitted_conflicts` counts further such
  lines. `omitted_words` counts digit-bearing words beyond the first 64.
  A missing check never indicates agreement.

The caller owns quality policy, review and acceptance. Keep the original
field and score, comparison and source link together. Never copy the OCR
score onto a suggestion. Never infer a complete field from a fragment.
The [screen examples](ui-handoff.md#reviewing-a-printed-number) cover
identifiers with mixed scripts, split readings and ambiguous boundaries.

## What the comparison measures

The comparison runs only after the complete evidence and its positions
pass validation. Each selected word uses the actual reading pixels after
any orientation, contrast adjustment and scan correction. It considers
every digit-bearing word regardless of score. Only ASCII and Bengali
digits, or at least two such digits with one Latin ASCII or Bengali letter,
can be compared. Other numeral systems, signs, separators, groups, dates
and amounts are outside this operation. A word read entirely as letters
has no numeric anchor and is unselected.

The lab separates dark shapes by column gaps or connected ink. It needs
one shape per character with compatible height, spacing and baseline.
Glyphs must be at least four pixels wide and ten tall. For each shape it
compares a 16 × 24 sample of the ink and its aspect ratio against a
fixed set of Noto glyphs. Similar letters compete with digits but cannot
be proposed. A weak match or close tie can prevent a conclusion for the
whole word. For some softened edges it also verifies a common font and
size for all glyphs by aligning the original-size samples on their ink
centres. This deterministic comparison uses no learned model.

The maximum length is 24 characters. Each word box can be at most
1,024 × 128 pixels and 32,768 pixels in area. A page can send at most
256 characters and 256,000 pixels to comparison, counting duplicate
regions. The two-second request budget still includes upload, rendering,
preparation, all scripted calls and comparison. Timeout or cancellation
discards the reading and keeps the usual receipts. Only fixed reference
samples are cached. Without Pillow, eligible words can still have a
decimal transcription and an unavailable comparison.

Read the [frozen replay and independent controls](../bench/digits/) for
results, limitations and commands. Unfamiliar typefaces, blur, wrong
word boundaries and missing digits remain significant limitations.
In a [separate paired field study](../bench/fields/advice.md), every
piece of a split number could agree while the complete word was missing.
The [plan and reviews](plan-8.md) describe what was checked.
