# Does a known field boundary help with printed numbers?

**When the supplied rectangle contained exactly one printed value,
the three mixed-trained checkpoints went from 73.7–73.9% to 99.7–99.9%
exact readings.** This is a result on invented, already located fields
in familiar fonts. When the rectangle incorrectly enclosed two codes,
the one-field method merged all 128 pairs on every run. The standard
method read all 128 pairs exactly. Keep both cases in view when
considering a fixed form.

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

## Whole fields

Standard split 1,064 of 4,096 values, leaving 3,032 complete positioned
words per checkpoint. Field returned 4,096 positioned words. Neither
path omitted a value or misplaced a singleton. Each gain came from a
previous split. No formerly exact positive became wrong. **The 128
two-code rectangles are separate controls** and every one suffered a
loss there. Both paths returned zero regions and zero text on all 128
unfilled fields, in all ten runs.

The parent is `syllable-27`. Replay, Homogeneous and Mixed are the
[three training recipes](../digits/numerals.md) with seeds 1217–1219.
Every exact count requires the correct script, punctuation, letters
and location. Net gain is in percentage points out of 4,096.
Arrows throughout the tables show standard → field.

| Run | Standard | Field | Gained | Lost | Recovered splits | Net gain in points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 1,967 | 2,699 | 732 | 0 | 732 | 17.87 |
| Replay 1217 | 2,043 | 2,789 | 746 | 0 | 746 | 18.21 |
| Replay 1218 | 1,956 | 2,702 | 746 | 0 | 746 | 18.21 |
| Replay 1219 | 1,985 | 2,736 | 751 | 0 | 751 | 18.33 |
| Homogeneous 1217 | 1,982 | 2,703 | 721 | 0 | 721 | 17.60 |
| Homogeneous 1218 | 2,019 | 2,761 | 742 | 0 | 742 | 18.12 |
| Homogeneous 1219 | 1,969 | 2,689 | 720 | 0 | 720 | 17.58 |
| Mixed 1217 | 3,028 | 4,091 | 1,063 | 0 | 1,063 | 25.95 |
| Mixed 1218 | 3,024 | 4,088 | 1,064 | 0 | 1,064 | 25.98 |
| Mixed 1219 | 3,019 | 4,083 | 1,064 | 0 | 1,064 | 25.98 |

The recognizer received 7,134 regions per standard run, including
3,846 fragments, and 4,224 per field run. Its resize compressed 54
standard regions on 54 inputs. The field path compressed 225 single
values and all 128 two-code controls. On singles, 309 field regions
used all 64 frames and none ran short of the minimum for the target
characters and repeats. The reference counts were used only in scoring.

### Effects within the same value

Count a base value as improved or worse by the change in exact
readings among its 16 versions. The first column after the run counts
groups with all 16 exact out of 256. The last two columns count changes
among the 3,032 positive cases where both paths returned the identical
single box. Their texts stayed the same. Many raw scores changed.
The number and grouping of recognition inputs changed between paths.
Preserve each observation's own score.

Across the 30,320 repeated observations of identical boxes, 28,001
scores changed. The largest absolute change was about 0.00165.
An incorrect reading in Replay 1219 crossed from below 0.99 to at
least 0.99 without changing its text or position. No other common
box crossed that boundary.

| Run | All 16 exact | Improved | Worse | Unchanged | Changed text | Changed raw score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 5 → 27 | 207 | 0 | 49 | 0 | 2,862 |
| Replay 1217 | 5 → 31 | 207 | 0 | 49 | 0 | 2,758 |
| Replay 1218 | 5 → 27 | 207 | 0 | 49 | 0 | 2,799 |
| Replay 1219 | 4 → 25 | 207 | 0 | 49 | 0 | 2,800 |
| Homogeneous 1217 | 5 → 23 | 206 | 0 | 50 | 0 | 2,782 |
| Homogeneous 1218 | 5 → 29 | 206 | 0 | 50 | 0 | 2,803 |
| Homogeneous 1219 | 5 → 25 | 206 | 0 | 50 | 0 | 2,802 |
| Mixed 1217 | 46 → 253 | 209 | 0 | 47 | 0 | 2,790 |
| Mixed 1218 | 46 → 253 | 209 | 0 | 47 | 0 | 2,787 |
| Mixed 1219 | 46 → 251 | 209 | 0 | 47 | 0 | 2,818 |

### Script and numeric content

Each column here contains 1,024 positives. Standard split 165 ASCII,
397 Bengali and 244 and 258 alternating fields respectively.
The three mixed-trained
runs read 2,041–2,044 of the 2,048 alternating fields exactly with
the field method. The other seven read 657–759. Controlling the
boundary alone left substantial script errors on those runs.

| Run | ASCII | Bengali | Alternating from ASCII | Alternating from Bengali |
| --- | ---: | ---: | ---: | ---: |
| Parent | 847 → 1,010 | 611 → 1,008 | 306 → 401 | 203 → 280 |
| Replay 1217 | 857 → 1,022 | 611 → 1,008 | 321 → 418 | 254 → 341 |
| Replay 1218 | 840 → 1,005 | 609 → 1,006 | 286 → 385 | 221 → 306 |
| Replay 1219 | 854 → 1,019 | 609 → 1,006 | 296 → 391 | 226 → 320 |
| Homogeneous 1217 | 852 → 1,016 | 627 → 1,024 | 311 → 405 | 192 → 258 |
| Homogeneous 1218 | 857 → 1,022 | 626 → 1,023 | 306 → 396 | 230 → 320 |
| Homogeneous 1219 | 847 → 1,008 | 627 → 1,024 | 301 → 392 | 194 → 265 |
| Mixed 1217 | 859 → 1,024 | 627 → 1,023 | 780 → 1,024 | 762 → 1,020 |
| Mixed 1218 | 857 → 1,022 | 625 → 1,022 | 780 → 1,024 | 762 → 1,020 |
| Mixed 1219 | 859 → 1,024 | 621 → 1,018 | 780 → 1,024 | 759 → 1,017 |

Digit strings retain the script. Decimal sequences retain each
digit's value. Both keep leading zeroes and omit all other characters.
The third column of measurements requires full exact text on 1,184
cases whose first digit is zero. The last two columns count wrong
readings among located words with a raw sequence probability of at
least 0.99. This group excludes the fragments. A high raw score
cannot rule out a wrong reading or a wrong field boundary.

| Run | Digit string | Decimal sequence | First digit zero | Wrong / high standard | Wrong / high field |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parent | 1,993 → 2,725 | 2,391 → 3,265 | 490 → 722 | 297/1,993 | 401/2,743 |
| Replay 1217 | 2,066 → 2,812 | 2,367 → 3,229 | 510 → 744 | 349/2,148 | 482/2,960 |
| Replay 1218 | 2,001 → 2,747 | 2,351 → 3,224 | 507 → 742 | 340/2,061 | 468/2,857 |
| Replay 1219 | 2,014 → 2,765 | 2,348 → 3,217 | 502 → 737 | 332/2,082 | 460/2,888 |
| Homogeneous 1217 | 1,986 → 2,707 | 2,405 → 3,281 | 475 → 699 | 506/2,333 | 680/3,187 |
| Homogeneous 1218 | 2,022 → 2,764 | 2,358 → 3,226 | 504 → 735 | 421/2,228 | 575/3,060 |
| Homogeneous 1219 | 1,969 → 2,689 | 2,351 → 3,218 | 476 → 700 | 469/2,240 | 639/3,078 |
| Mixed 1217 | 3,032 → 4,095 | 3,032 → 4,095 | 837 → 1,183 | 0/2,962 | 0/3,997 |
| Mixed 1218 | 3,032 → 4,096 | 3,032 → 4,096 | 835 → 1,182 | 0/2,941 | 0/3,980 |
| Mixed 1219 | 3,032 → 4,096 | 3,032 → 4,096 | 837 → 1,184 | 0/2,930 | 0/3,973 |

### Spacing, capture, style and value family

Of the 1,064 splits, 1,060 occurred with three extra pixels of
tracking. The same base values at normal advances produced four.
This panel uses different spacing and different values from the
earlier trial. Avoid extrapolating its split rate to other layouts.

The parent column shows both paths. The remaining three columns show
the range of exact counts across the three seeds for the **field**
path. A single number means equal counts. The subsets overlap.
On the mixed-trained field runs, 25 of 26 repeated errors were on
reference codes. One occurred in the leading-zero family.

| Subset | Count | Splits | Parent | Replay | Homogeneous | Mixed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal spacing | 2,048 | 4 | 1,340 → 1,340 | 1,332–1,387 | 1,353–1,382 | 2,035–2,044 |
| Extra spacing | 2,048 | 1,060 | 627 → 1,359 | 1,370–1,402 | 1,336–1,379 | 2,047–2,048 |
| PNG | 2,048 | 525 | 990 → 1,351 | 1,352–1,395 | 1,345–1,382 | 2,041–2,046 |
| JPEG | 2,048 | 539 | 977 → 1,348 | 1,350–1,394 | 1,344–1,379 | 2,042–2,045 |
| Sans regular | 1,024 | 338 | 464 → 677 | 676–703 | 666–689 | 1,023–1,024 |
| Sans bold | 1,024 | 158 | 534 → 656 | 652–684 | 656–665 | 1,016–1,020 |
| Serif regular | 1,024 | 390 | 417 → 683 | 687–701 | 693–708 | 1,020–1,024 |
| Serif bold | 1,024 | 178 | 552 → 683 | 686–701 | 674–699 | 1,023–1,024 |
| 22 px | 1,024 | 439 | 390 → 689 | 690–701 | 684–697 | 1,018–1,021 |
| 27 px | 1,024 | 277 | 501 → 695 | 707–711 | 692–709 | 1,022–1,024 |
| 32 px | 1,024 | 230 | 488 → 644 | 642–673 | 641–663 | 1,018–1,022 |
| 38 px | 1,024 | 118 | 588 → 671 | 663–704 | 667–692 | 1,024 |
| Plain | 512 | 142 | 244 → 340 | 340–343 | 332–340 | 512 |
| Leading zeroes | 512 | 145 | 199 → 294 | 296–304 | 281–294 | 511–512 |
| Repeated digits | 512 | 134 | 271 → 362 | 365–366 | 363–366 | 512 |
| Grouped | 512 | 88 | 297 → 362 | 358–372 | 362–366 | 512 |
| Amount | 512 | 118 | 281 → 369 | 366–380 | 364–369 | 512 |
| Date | 512 | 135 | 224 → 312 | 316–322 | 299–325 | 512 |
| Time | 512 | 181 | 224 → 343 | 345–358 | 340–354 | 512 |
| Reference | 512 | 121 | 227 → 317 | 308–350 | 340–352 | 499–508 |

### What this supports

Use a single-value assumption only where a known form version,
page and placement justify it. The trial supplied perfect rectangles.
The two-code controls were deliberately spaced and labelled. Automatic
field finding, shifted templates, naturally occurring second entries,
handwriting, rule lines inside the crop and camera distortion still need
testing. A caller needs a way to see the selected region and spot
a boundary error. Preserve the original evidence wherever the field
definition is uncertain. These results alone cannot approve a reader,
a model, a threshold or a Gateway route.

The [separate digit audit](advice.md) shows why even unanimous shape
agreement on several fragments cannot validate a complete field.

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

The observer returned a separate index covering both paths and all
ten checkpoints. Verify that index against the independent digest
below. The scorer checks the input identities, all four observer source
pins, model pins, run settings, summaries, ordered predictions, measured
regions and resize counts before reporting any aggregate.

```sh
INDEX=22f14ecc7161c1c716bce0052bae7336e86bc351cd114416de9d4943b4be53fd
python3 -B -S -m bench.fields.score "$LAB" "$INDEX"
```

The 87,040 records cover 20 passes over 4,352 crops. With and without
site packages, the primary JSON on standard output, including the last
newline, had SHA-256
`3e9ce11d06c741817ebcc3ac2e4d99e39dc71da5cba83d8b59f636867a668a63`.
An independent archive reproduced it. The score contains no individual
prediction, image, reference text or file path.
