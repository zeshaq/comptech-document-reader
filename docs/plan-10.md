# Does an explicit field boundary prevent number splits?

The [ten frozen numeral runs](plan-9.md) shared 1,432 split images out
of 4,096. A reader must distinguish a single code from neighbouring
fields. Test one limited case, where a caller already knows a rectangle
contains **one printed value**. Use new invented pages and the same ten
frozen checkpoints. This offline study changes no model or application.
Do not use the results for model selection, training or threshold fitting.
Do not join word outputs, synthesize scores or give the observer reference
ink locations.

## 1. Freeze new fields and the scoring rules

- Reader builds 256 independent base values across eight families
  (plain, leading zero, repeated digits, grouped number, decimal amount,
  date, time, reference code), four Noto styles, four sizes (22, 27,
  32 and 38 px) and two values per cell. Retain punctuation and letters.
  Exclude previous decimal strings by SHA-256, preserving leading zeroes.
  Use prior keys only to prevent overlap. No prior image or reading
  may enter generation. No example filtering by predictions.
- For each base value render ASCII, Bengali and two complementary
  mixed spellings with multiple switches. Cross ordinary advances and
  three extra pixels of tracking with greyscale PNG and JPEG quality 76
  capture. These are **4,096** positive occurrences from 256 groups.
  Add 128 unfilled fields with slight background variation and 128 fields
  deliberately spanning two separate codes. The latter violate the
  one-value assumption and expose possible merges.
- Each invented source page has eight caller rectangles at fixed
  coordinates, with labels and borders outside. Use the Reader renderer
  for JPEG. Crop the same 480 × 96 rectangle per placement in both
  paths, without threshold-based adjustment. Verify exact crop content,
  margins, control composition, box transforms, digest uniqueness, page
  provenance and reproducibility. Keep the staging folder owner-only
  outside Git. Reject overwrites and changed inputs.
- Use the five-field `ink.manifest` schema in digest order. The entire
  blind folder contains just `manifest.jsonl` and 4,352 single-frame
  greyscale PNGs. Every row gives `id`, `img`, `image_sha256`, `width`
  and `height`. Both IDs equal the byte digest and the filename is
  that digest plus `.png`. Keep script, field type, length, grouping,
  labels, positions, source documents and reference ink boxes private.
- Commit the generator, evaluation rules and synthetic tests before
  predictions. Pin and independently review the actual inputs. Use
  no pilot or development fixture as a test input.

## 2. Compare paired offline results

Bengali AI owns the isolated observer and existing approved lab
resources. Reader runs no model. Compare all ten original checkpoints
from the same model lock used by plan 9. For every image in every run
use both paths with the unchanged recognizer, preprocessing and greedy
decoding. The ordinary path uses the learned gaps. The field path uses
the observed ink with all internal cuts disabled before recognition.
An observed blank has no word. No labels, fallback, retries based on
content, known character counts or concatenated predictions.

- Before scoring verify independent pins for the run records, hashes,
  model and path identities, ordering, inputs, complete word lists and
  bounds. Require the field box to equal the measured extent and
  verify shared geometry across the frozen checkpoints. Keep raw
  sequence scores separate from any confidence or quality decision.
- The primary measure per checkpoint is the **paired change in exact,
  positioned whole fields out of 4,096**, with separate gains and losses.
  Require exactly one word, IoU ≥ 0.5 and exact NFC including script,
  leading zeroes, letters and punctuation. Keep splits, no word, wrong
  location and wrong spelling in the denominator. Compare the ordered
  digit strings and decimal values separately. Count restored split
  fields, harmful changes to formerly exact cases and wrong located
  results with raw sequence probability at least 0.99.
- Report every checkpoint. Separate scripts, capture, spacing, family
  and font styles. Keep all 16 versions of a value together. Distinguish
  256 base groups from repeated renderings and training seeds. Count
  false ink on blanks. On two-code controls require exactly two words
  with both locations and texts correct in order. Count one-word
  replies explicitly even if the transcript resembles two codes.
- Publish aggregate evidence and remaining limits. The one-field
  assumption needs a reliable caller template. It cannot be applied
  indiscriminately to text lines. No service, grant, production change,
  caller verdict or user document is involved.

Record independent Codex review of this plan and both completed steps,
with revisions, results and any changes.

## Independent plan review

At `9f8c7c6` the reviewer checked the observer contract on separate
controls. Of 256 long examples, 227 reached the recognizer's width
cap. All 16 two-block controls were reduced to one region with cuts
disabled. JPEG flattened eight weakly shaded backgrounds to one.
Broader patches retained all 128 distinct blank captures with no
detected ink. Use those broad patches on new blanks.

Derive each reference box independently from the original glyph
layer. Report any changes of spelling or raw score for identical
observed boxes. Count compression, use of all 64 frames and any
shortfall in the frames needed for the target including repeated
symbols. Distinguish a compressed region from a recognition error.
Sample from decimal keys whose first digest byte is at least 192.
Exclude the earlier labels, training keys and generator smoke example
before admission. Keep the single-field and two-code counts separate.

## Step 1 review and input freeze

The independent reviewer examined `eed69f5` in a clean archive.
All nine targeted tests passed, or seven with two optional image
tests skipped under the standard library alone. The reviewer reproduced
the complete [study and manifest hashes](../bench/fields/#reproduce)
and all 4,352 images byte for byte. They verified 384 fresh decimal
keys, 128 family and style combinations, 256 groups of 16 single-value
fields, 544 page hashes and 2,176 pixel-identical pairs of full-page
and separate-tile JPEG captures. Both script orders occur in the
two-code controls but vary with size. Do not compare order effects.

The second geometry implementation agreed in 3,600 cases. All 3,590
changed right edges on nonempty regions failed validation. Every one
of the 46,080 possible region sizes gave the expected frame count.
Across the 4,096 positive whole extents, 225 required compression,
309 used 64 frames and even the shortest margin left 25 spare frames.
These are geometric properties of the inputs. Only the observer can
establish recognition accuracy.

Two further fixture tests challenge the run receipt and summaries
with missing or duplicate runs, changed scripts, model, mode, settings
and prediction bytes. All eleven tests passed with both installed
Pillow versions. Nine passed without site packages and two skipped.
The frozen inputs, observer and scoring code remained unchanged.

At `456ae35` an independent reviewer repeated these tests and verified
the summary contract, 120 invented records across 20 runs, 20 changed
summaries and four invalid file fixtures. The pinned writer emits
unique keys and integer dimensions. The general JSON parser would
also accept duplicate keys or equivalent floating-point dimensions.
The [secondary audit](plan-11.md) additionally requires the observer's
exact byte encoding for each row. Keep the primary scorer pinned.

At `ea39546` an independent reviewer checked the optional test
prerequisites and the [product handoff](ui-handoff.md#reviewing-a-printed-number)
at `23960bd`. All 18 field tests passed on both Pillow versions.
Simulating each of eight missing fonts, missing RAQM, missing JPEG
support or no site packages skipped just the two rendering tests.
The handoff matched all seven scripted examples and conflict handling.

## Step 2 results

The [paired results](../bench/fields/#whole-fields) use Bengali AI
observer `49a6d3c7`, Reader scoring code `eed69f5` and all 20 run
files identified in the [index](../bench/fields/#reproduce). Both
Python environments and an independent clean archive produced the
same primary output. All ten standard runs split the same 1,064
positives. The field runs recovered 720–1,064 exactly and lost none
of the previously exact positives. Every field run also merged all
128 two-code controls. This supports further tests on known zones,
with no general change to line reading. Keep the separate
[visual comparison](plan-11.md) out of the primary results.

The independent reviewer at `eed69f5` verified the image and file
pins, recomputed foreground extents by row and reproduced all 9,730
aggregate counters with a separate standard-library implementation.
Seven tests passed without optional packages, with two skips. A
second comparison confirmed the only 0.99 crossing in 30,320
unchanged single boxes. An already wrong reading in Replay 1219
entered the high group without a text or location change.

At `dce22d1` the documentation reviewer verified all 390 table
entries across 60 rows, seven digest pins, 15 local links and four
anchors. They reproduced the score output, exclusion count, number
of zero-prefixed reference values and error breakdown. The guide
now distinguishes the deliberately spaced controls from untested
naturally occurring second entries and includes formatted fields.
