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

## Link one fixed-length code

When a form gives the location and expected length of a printed code,
the [local caller helper](../trials/digits/fields.py) can link that area
to a word comparison. This is an offline example. It performs no new
reading, uploads nothing and leaves every word and score intact.

Run this example from the repository root with the same lab fonts and
Pillow. The fixture supplies an invented three-character code and a
scripted loopback response. The first area contains the whole code.
The second cuts into it. The third illustrates an incorrect length
in the form definition.

```sh
PYTHONPATH=tests python3 -B - <<'PY'
from dataclasses import replace
from lab import ReadCase
from test_digit_read import DigitReads
from reader import png
from trials.digits.fields import CodeArea, inspect_code

case = ReadCase()
try:
    case.setUp()
    image = DigitReads.canvas()
    case.fake.page = DigitReads.script
    request = dict(case.req, check_digits=True,
                   image_base64=png.encode(*image.size, image.tobytes()))
    code, result = case.post(request)
    assert code == 200
    area = CodeArea(request["call_id"], request["correlation_id"], 1,
                    "original-v1", image.size, (65, 24, 201, 90), 3)
    for selected in (area, replace(area, bounds=(110, 24, 201, 90)),
                     replace(area, length=4)):
        link = inspect_code(result, selected)
        print(link.state, link.words, link.check_index)
        if link.check_index is not None:
            print(result["digit_checks"]["items"][link.check_index]["status"])
finally:
    case.doCleanups()
PY
```

The first selection should return `word_link`, word `(0, 0)`, comparison
index `0` and status `differs`. Index zero is valid. The next two return
`crossing` and `length_conflict`, each with no comparison link.

**Use an intact, validated, permitted response for the current view.**
A caller binds the signed-in session, document, version, operation,
settings and accepted layout. Use a fresh call ID per attempt. Keep
the original PNG dimensions with its request. A lab PNG response
alone cannot identify the original bytes or dimensions. For documents
supply `document_version` in the area as well. Bind to the expected
`reading_copy` when present, otherwise the document `raster` or original
PNG. The area uses this grid's size, copy version and four integer
bounds, excluding the right and bottom edges. A source image after a
quarter turn may have a different grid.

A mismatched context, frame or index raises `ValueError`. Otherwise
`words` contains the intersecting zero-based line and word indices in
reading order. The first applicable state below explains the result.

| State | Meaning |
| --- | --- |
| `crossing` | At least one word extends outside the area. Edge contact alone does not count. |
| `multiple_words` | More than one word lies in the area. Even a label or a second matching piece matters. |
| `line_conflict` | An intersecting line and its list of words differ after splitting on whitespace. This also checks words without digits. |
| `no_word` | No word overlaps the area. OCR might have missed it. |
| `length_conflict` | The one word has a different character count from the declared code length of 1–24. |
| `no_check` | There is no digit comparison for that word. |
| `inconclusive` | The comparison could not resolve the word. |
| `word_link` | The existing word comparison can be inspected at `check_index`. It can either agree or suggest an alternative. |

Never transfer a comparison between results. Two mixed-script words
can have the same decimal sequence and script label. The link cannot
detect a lost second value, an incorrect template with plausible text,
or evidence spliced into another reply using the same metadata.
It supplies no field score, correction, approval or proof of completeness.
See [the checks and limits](plan-12.md).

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
