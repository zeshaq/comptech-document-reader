# Score a printed reading against its original page

This offline benchmark measures positioned text and numeric errors. It
accepts an independent roster and one observed run. It never opens a
document, sends a request, edits a reading or decides whether to accept
it. Use invented inputs in the lab. The [printed-page plan](../../docs/plan-13.md)
describes the larger exercise and the proposed pilot goals.

See the [six-page scripted example](../../docs/review-trial.md) for
the full path from the two local Reader routes to a reviewable result.
The [archived model comparison](formats.md) shows why ten useful
suggestions covered only three complete numeric errors. The
[warning area comparison](contexts.md) measures the benefit and
review cost of showing each affected line.

## Try a script change

The following Python example draws a tiny `7` and supplies a deliberately
wrong-script reading. An exact digit value earns no spelling credit.
The caller has marked the affected box, so the error is visible.

```python
import base64
from hashlib import sha256

from bench.pilot import evaluate, roster_digest
from reader import png

pixels = bytes(0 if c == "1" else 255 for c in "11111" "00001" "00010" "00100" "01000" "10000")
source = base64.b64decode(png.encode(5, 6, pixels))
identity = dict(id="notice-1", sha256=sha256(source).hexdigest())
box = [0, 0, 5, 6]

def lines(text):
    return [dict(text=text, box=box, words=[dict(text=text, box=box)])]

ref = dict(**identity, document="notice", language="en", format="png", layout="code",
           width=5, height=6, lines=lines("7"), fields=[[0, 0, 1]])
roster = dict(version="pilot-v1", pages=[ref])
pin = roster_digest(roster)  # Freeze before collecting observations.
obs = dict(**identity, status="ok", page_flag=False, flags=[box], lines=lines("৭"))
run = dict(version="pilot-v1", roster_sha256=pin, revision="scripted-v1", pages=[obs])
result = evaluate(roster, run)
assert result["total"]["numeric_script"] == 1
assert result["total"]["covered_numeric_errors"] == 1
assert result["total"]["exact_words"] == 0
assert result["total"]["raw_word_edits"] == 1
```

## Run on two files

From the repository root, use Python 3.11 or later. The core needs only
the standard library. Supply UTF-8 JSON files containing the two objects
above. Set `PIN` and `REVISION` from the predeclared study record.

```sh
python3 -B -S -m bench.pilot roster.json run.json --roster-sha256 "$PIN" --revision "$REVISION"
python3 -B -S -m unittest discover -s tests -p 'test_pilot*.py'
```

The command prints totals and groups by language, layout and format.
Treat group names and the revision as publishable labels. Keep names,
page IDs, hashes and study files private. Use `--details` only locally to
include `by_document`, the roster digest and `pages` keyed by page ID.
The Python API includes these details. Each page has a status, counts and
numeric events with indices only. The scorer writes no files.

### Seal and join the inputs

* `roster_digest(roster)` hashes UTF-8 JSON with sorted keys, literal
  Unicode, compact separators and unchanged array order. Pin the roster
  and the complete run configuration independently. The scorer checks
  the run's declared roster digest. The CLI options also check the
  externally recorded digest and revision.
* Identify each original page once. Use a unique `id` and `sha256`
  with 64 lowercase hexadecimal characters. Use a common `document` ID
  across pages of the same document. The lab hashes the PNG bytes from
  `base64.b64decode(reader.png.encode(width, height, pixels))` on the
  grayscale source grid. For raster files use stored pixels before
  orientation changes. For PDF use the selected displayed page at the
  bound rendering size. Use the same frozen encoding on both sides.
* Join by ID and check the digest. Reject duplicate identities, reused
  source digests, unknown observation pages, malformed inputs, duplicate
  JSON keys and extra schema keys. A missing observation stays in the
  denominator with status `missing` and no visible warning. A roster must
  contain at least one page. The run may have no observations.
* The caller's adapter must verify the source pixels, selected page,
  call and correlation IDs, versions, scores, model identity, usage,
  receipts and original coordinate mapping before projection. Preserve
  invalid evidence as a `rejected` row. The scorer cannot authenticate
  declarations, prove source independence or detect related re-encodings.
  Keep variants, blanks and unsupported layouts in separate control
  rosters. Exclude training and tuning sources from any release study.

### Page records

All keys in the example are required. Use an ASCII letter or digit first
in IDs, layout names and the run revision. Up to 95 more ASCII letters,
digits, dots, underscores or hyphens may follow. Use language `bn`, `en`
or `mixed` and format `png`, `jpeg`, `tiff`, `pdf-scan` or `pdf-text`.

* Supply lines and their words in reading order. Each item has the raw
  text and an original-coordinate `box`. A rectangle uses integer
  `[left, top, right, bottom]` from the upper left with right and bottom
  excluded. A polygon uses 3–8 integer `[x, y]` vertices of a strictly
  convex boundary in either direction. Omit a repeated closing vertex.
  Every word must fit its line and every shape must fit its page.
* Reference line tokens split on whitespace must equal the labelled
  words in NFC. Each numeric field is `[line, first, stop]` in zero-based
  indices, excluding `stop`. Label complete values, including detached
  signs, grouped amounts, currency and date parts. Place separate codes
  in separate fields. Ranges must be ordered, disjoint and within one
  line. Each must contain a digit. Every word with a Unicode digit
  (`str.isdigit`) must belong to exactly one field. Use `[]` for a page
  without numbers. A blank page has `lines=[]`.
* For status `ok`, supply the observed lines. Use `flags` for original
  regions visibly held for caller review before delivery. A true
  `page_flag` marks and withholds the whole page. Use `review` with
  `page_flag=true` for a whole-page referral, preserving the original
  observation. Keep corrected readings separate. Failures use
  `failed`, `rejected`, `unsupported`, `timeout`, `overflow` or
  `cancelled` with empty lines. A failure covers numeric errors only
  when the caller actually exposes a corresponding flag. Internal
  uncertainty, model confidence and a failure code alone give no coverage.

## How scores work

Match words and lines independently across the original page. An edge
requires polygon intersection over union (IoU) of at least one half.
Use exact rational clipping. Within each connected component, maximize
pair count first and then total IoU using integer Hungarian assignment.
Sort indices, put the smaller side in rows, prefer references on equal
sizes and retain the first equal-cost choice. Text and confidence never
affect assignment.

* `raw_exact_words` counts matched words with equal NFC spelling. Preserve
  case, punctuation, digits and script. `exact_words` counts those still
  delivered automatically. Any positive overlap with a flagged area
  withholds a word, including all parts of an affected labelled field.
  The recall or accuracy denominator is every reference word. Precision
  uses emitted words for raw readings and delivered words for automatic
  readings. A zero denominator gives `null`. Missing and extra counts
  come from unmatched geometry.
* An exact line also needs exact line text, membership and word order
  with no extras. Order counts mark both endpoints of any inversion among
  the geometry matches. An exact page needs all lines and words once in
  order. Failure, absence or any referral prevents automatic page credit.
  Raw counts retain readable results before referral. The scorer makes
  no acceptance decision.
* Each faulty field contributes one event. A merge affecting two codes
  costs both. Count extra digit-bearing words outside fields separately,
  including duplicates. Missing pages lose every field. Report an
  unpositioned surplus number in the transcript even when its word box
  is absent. `field` gives the reference span or `null` for an extra.
  `observed` lists the affected `[line, word]` positions. An empty list
  can indicate an omission or a transcript-only addition.
* For split, merge and displacement diagnostics only, retain contacts
  covering at least half the smaller shape when either endpoint lacks
  a match. A duplicate of an assigned word's envelope stays extra.
  A field requires one-to-one matches, consecutive positions on the
  corresponding line, correct order and exact unaltered tokens.
  Fragments earn no joined credit. A value elsewhere matching a missing
  value suggests reassignment and cannot move the geometric match.
* Event kinds may overlap. Compare digit scripts, leading zero counts,
  signs and punctuation positions on comparable spellings. Internal
  date hyphens count as separators. Also check a new detached prefix
  sign, a closing parenthesis and disagreement between line and word text.
  Keep new marks between the parts of a value in its coverage check.
  For example, inserting a decimal point between `1` and `000` needs
  coverage of the point as well. If it exists only in the transcript,
  the caller must have marked the whole line to cover that error.
  A split or merge alone gives no reliable character-level attribution.
  These descriptions identify discrepancies without inferring monetary
  meaning or a particular cause.
* Coverage requires the page flag or full containment of every affected
  reference and observed box, each within a flagged region. A transcript
  addition or ambiguous length change needs the affected line covered.
  Partial overlap can withhold credit while still failing full coverage.
  `numeric_errors` is the sum of covered and silent events. A zero silent
  count cannot establish zero future risk.

## Measure the raw transcript

The [transcript cross-check](../../docs/plan-14.md) uses each line's
original `text` in reading order. A line break separates tokens. Split
on whitespace after NFC, keeping case, punctuation and digit script.
In particular, `।` and `৷` remain distinct. A moved box with unchanged
text can lose placement credit while leaving transcript accuracy intact.
When a line disagrees with its word boxes, this diagnostic measures the
line. Corrections, suggestions and review flags never change it.

Each page and group includes `raw_reference_tokens`,
`raw_transcript_tokens` and `raw_word_edits`. Compute the minimum number
of insertions, deletions and substitutions on each page, at unit cost.
A failed or missing reading loses every reference token. All tokens
added on a blank reference count in both `raw_blank_insertions` and
`raw_word_edits`. Sum page edits and reference tokens separately before
dividing for the word error rate, `raw_wer`. The rate can exceed one and
is null when the reference count is zero.

### Optional Bangla cluster checks

Pass `--bn-clusters` or `evaluate(roster, run, bn_clusters=True)` to
include only pages labelled `bn` in a separate cluster error rate. Word
diagnostics still cover every page. This option needs Git and the local
`~/comptech-bengali-ai` checkout for Bangla pages. The
[existing loader](../evaluate.py) checks the SHA-256 of `eval/gcer.py`
at revision `b48b05717be286a73813240686cd9fa42e9aea4d` before executing
that blob. The default path uses no sibling code. An unavailable or
unverified segmenter stops a requested Bangla comparison.

The segmenter groups common Bangla consonant combinations, vowel signs
and marks. For example, `শিক্ষা প্রশ্ন` has five units, `শি`, `ক্ষা`, one
space, `প্র` and `শ্ন`. The benchmark supplies the NFC tokens joined by
single spaces and skips the segmenter's separate punctuation folding.
Its regular expression approximates written syllables. It can group
consonants across a non-joiner and treats unrecognised nonspace code
points individually. It cannot establish glyph visibility or identify
the language of a mixed span. A language-specific rate within mixed
pages needs separately labelled spans.

The opt-in report adds `bn_segmenter_revision`, `bn_pages`,
`bn_reference_clusters`, `bn_transcript_clusters`, `bn_cluster_edits`,
`bn_blank_insertions` and `bn_cluster_error_rate`. The revision appears
once at the top level. Other counts follow the word pooling rules.
Groups without Bangla pages have zero cluster counts and a null rate.
If there are no Bangla pages the segmenter stays unloaded and the
revision is null.

## Limits and uncertainty

Each file has a 64 MiB cap. Allow up to 10,000 pages, 16,384 pixels per
side, 256 lines, 2,048 words, fields or region flags per page, 4,096
characters per line and 512 per word. Dense geometry stops at 16,384
bounding-box intersections per comparison. Shared run budgets bound
candidate scans, polygon clips, assignment work, diagnostic events and
positions. A component needs an integer scale of at most 4,096 bits.
Inspect at most 65,536 intervening word positions in fragmented fields
on one page.
Exceeding a budget aborts scoring. No page silently drops out.

The edit counter keeps adjacent cost differences in compact bit vectors.
It discards identical prefixes and suffixes before comparing the
middle. The shorter remaining sequence can have at most 16,384 units.
The sum of remaining length products across both diagnostics is capped
at 2³⁴ per run. Each optional Bangla transcript is limited to 65,536
code points after whitespace normalization.

For an optional document bootstrap, pass `--resamples 1000` or
`evaluate(roster, run, resamples=1000)`. Draw whole documents with
replacement using seed 1217 and recompute pooled automatic word and
page accuracy. Report nearest-rank 2.5th and 97.5th percentiles.
Require at least two documents, 100–10,000 draws and at most two million
document selections. If a draw has no reference words, report the number
of defined draws and leave the word limits null. Small groups and
scripted examples exercise accounting only. Their intervals cannot
establish recognizer accuracy or readiness for deployment.
