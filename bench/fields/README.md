# Does a known field boundary help with printed numbers?

The [earlier numeral test](../digits/numerals.md) found that all ten
checkpoints split the same 1,432 numbers. This study compares two ways
to read **the same supplied rectangle**. Neither path has to find the
rectangle. This tests the effect of word boundaries inside it.

- **Standard** lets the original word boundary model decide which
  gaps separate words. Keep every output in its original order.
- **Field** treats all detected ink inside the rectangle as one word
  before recognition. The recognizer reads that image once. A blank
  stays blank. No predicted fragments are joined.

The [plan](../../docs/plan-10.md) and [scorer](score.py) were frozen
before the paired runs. The software uses no expected number of
characters, spelling list, second attempt or score cutoff to change a
reading. This offline comparison adds no mode to either HTTP route.

## Test material

We invented 256 base values with no decimal sequence in common with
the 39,023 excluded keys. A key retains every digit including leading
zeroes and ignores script, punctuation and letters. The exclusions cover
the supplied training and earlier test inventories, including the
earlier numeral trial. They cannot establish absence from other sources.

Each of eight families has two base values in every combination of
Noto Sans or Serif, regular or bold and 22, 27, 32 or 38 pixels. The
families cover simple numbers, leading zeroes, repeated digits, grouped
numbers, decimal amounts, dates, times and reference codes. The font
and size are fixed within a group. Every base value has 16 versions.

- Use ASCII, Bengali, alternating from ASCII or alternating from Bengali.
  Only the digits switch. Letters and separators stay where they were.
- Use normal advances or add three pixels between characters.
- Capture each version as a greyscale PNG and a quality-76 JPEG.
  Render the JPEG as a full page through Reader before cropping.

The resulting 4,096 single-value crops include 1,184 whose **first
decimal digit** is zero. In 80 of them the zero follows a reference
prefix. All ten checkpoints see the same 256 groups. Count correlated
versions, image encodings and training seeds separately from new values.

An additional 64 unfilled fields with slight shading and 64 deliberately
bad rectangles containing two different six-digit codes use the same
two captures. They give 128 blank and 128 two-code controls. The two
codes use different scripts. Their order varies with font size, so
this control cannot isolate the effect of that order.

## Geometry and evidence

The generator drew 272 form pages, each with eight fixed 480 × 96
rectangles and labels and borders outside the crops. The two captures
give 544 encoded pages. Independent ink layers supply the word boxes.
They are in pixels from the top left, excluding the right and bottom
edges. Adding each rectangle's origin recovers the original page
positions. The JPEG reference remains the pre-compression ink.

All 4,352 decoded crops were distinct. Each of 2,176 JPEG crops matched
a separate JPEG capture of its clean tile pixel for pixel. The smallest
overlap of the measured word extents with their independent references
was 0.8553 by intersection over union. All positive ink had at least 20
pixels of margin. Each two-code control had at least 93 pixels of clear
space between the two codes. No background patch registered as ink.

A correct positive needs **one output in total**, box overlap of at
least 0.5 and exact NFC text, including letters, punctuation, script and
leading zeroes. Count a split, omission, misplaced box or wrong text
as a miss. Exact digit strings drop non-digits. Decimal sequences also
ignore script, preserving order and length. Neither relaxed measure
establishes that a date or amount was read correctly.

Count a two-code control as correct only for two correctly located
words with both texts exact and in order. A single reply is a merge
even if its text looks plausible. Count both unexpected regions and
nonempty text on blank controls. A raw CTC sequence probability belongs
to its own crop. It cannot establish the number of values in a field.

## Reproduce

Reader `eed69f5f83b1965da73bf475a2c50fef1c7a620c` pins the
[generator](forms.py), [private staging procedure](stage.py) and
scorer. Bengali AI `49a6d3c7cdc3de58b85f4e6934b8a27dbd014d26` pins
the paired observer in `finetune/printed_words/read_fields.py`. The
Reader commands run locally and need no model, network or GPU.

Use Python 3.12 on the lab machine for regeneration, with Pillow
10.2.0, FreeType 2.13.2, RAQM, the pinned Noto files and the existing
private synthetic study directory in `LAB`. These commands rerun the
small independent tests and rebuild the staged files in memory for a
byte comparison.

```sh
python3 -B -m unittest discover -s tests -p test_field_trial.py
python3 -B -m bench.fields.stage verify "$LAB"
```

Only on a fresh private study root with the pinned exclusion inputs
would `build` replace `verify`. It refuses to overwrite an existing
study. The `reader-fields43/inputs` subdirectory contains only the
five-key manifest and greyscale images named by digest. The observer
sees only that subdirectory. Reference words, groups, boxes and page
identities stay outside it.

| Artifact | SHA-256 |
| --- | --- |
| Study summary | `d00d6041cc8aed6533d30bf50f53f7a242a9ef82548e37aa73461d889e4fe14f` |
| Blind manifest | `1a2e0cffe3bc7f9bf6d1eab419eb4ec1969df9cadeea6302672ac353f497cd66` |
| Reference manifest | `a9a0374a36c67f32a615f5b32127f0fe6bc24482f060068831665bf25d317c0e` |
| Ten model pins | `b730c7a0629f5ae465eb6f127e06169a93857160bab4411b267a9634a592f487` |
| Observer | `e2eee4279e89cbc42db1ce6e595ba8cc4abc9a4cb6c4bbe1c7881f46b81ce686` |
