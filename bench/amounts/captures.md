# What changes when the same printed number is compressed?

The [first study](results.md) used different values in its lossless
and JPEG groups. This [matched comparison](../../docs/plan-17.md)
changes only the grey pixels on a given sheet. The original check,
the positions and both supplied readings are fixed.

**Compressing the same sheets at JPEG quality 78 added 341 requests
for inspection on 576 correct readings.** In the reference build
the number rose from 85 (14.76%) to 426 (73.96%). There were 342 new
warnings and one that disappeared. Where an uncompressed original is
available, keep it for inspection and avoid extra compression.

| Outcome per source | Both copies | Original only | JPEG only | Neither |
| --- | ---: | ---: | ---: | ---: |
| Warning on correct reading, reference | 84 | 1 | 342 | 149 |
| Agreement and exact linked suggestion, reference | 149 | 342 | 1 | 84 |
| Warning on correct reading, system | 84 | 1 | 343 | 148 |
| Agreement and exact linked suggestion, system | 148 | 343 | 1 | 84 |

In the reference build, exact suggestions on the edited readings fell
from 491 to 150. On all 576 edited readings in each capture the
warning covered every assigned word and linked to the right field or
cell. On the other 85 original and 426 compressed readings the checker
requested inspection without suggesting a value. On correct readings
the requests to inspect were all inconclusive.
Neither build produced a wrong suggestion, agreement with an edited
reading, broken link, missing check, invalid reply or call failure.

### Warnings on correct readings

Each block of rows below divides the same 576 sources in the reference
build. The size is the requested font size in pixels. Differences
between size groups can also reflect different values.

| Group | Sources | Original | JPEG | New on JPEG | Cleared on JPEG | Net added |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ASCII | 192 | 32 | 141 | 109 | 0 | 109 |
| Bangla | 192 | 28 | 140 | 113 | 1 | 112 |
| Mixed | 192 | 25 | 145 | 120 | 0 | 120 |
| Fixed zone | 192 | 21 | 145 | 125 | 1 | 124 |
| Same-line label | 192 | 33 | 150 | 117 | 0 | 117 |
| Ruled cell | 192 | 31 | 131 | 100 | 0 | 100 |
| 21 px | 157 | 60 | 130 | 70 | 0 | 70 |
| 27 px | 213 | 18 | 155 | 138 | 1 | 137 |
| 33 px | 206 | 7 | 141 | 134 | 0 | 134 |

Of the 342 new warnings, the checker reported 255 ambiguous readings,
86 segmentation problems and one geometry problem. These are the
checker's reasons for withholding an answer. They cannot identify
the physical cause of an error.

The system build repeated the same design with a separate rendering.
Correct readings needing inspection went from 85 to 427, a net
increase of 342. Of the 343 new warnings, 258 concerned ambiguity,
82 segmentation and three geometry. Exact suggestions on the changed
readings went from 491 to 149. The one-count net difference hides
at least seven changes. The system build gave three fewer new warnings
in fixed zones, one more by labels and three more in ruled cells.
Do not pool the two builds.

## Interpretation

Each of 576 new sources is one printed value. A correct reading that
receives a linked amount warning only on JPEG adds one inspection.
A warning only on the uncompressed sheet saves one. Subtract the
second count from the first for the net change. A comparison with
a missing result, broken link or invalid reading on either correct
arm counts as unusable. Keep it separate from saved inspections.

The second measure requires the checker to agree with the correct
reading and suggest the exact original spelling with a linked warning
on the controlled change. A request for inspection alone cannot earn
that credit. Check both measures per source. The labels `both`,
`lossless_only`, `jpeg78_only` and `neither` refer to the two copies
of the same source, regardless of which one ran first.

The synthetic forms use known fonts and supplied word positions.
This comparison measures requests for inspection, with no timing
of human work. It cannot estimate OCR errors on real receipts or
predict the effect of other cameras, compression settings, colour
or scaling. No model ran and no acceptance setting changed.

## Reproduce the comparison

The [source and scoring code](captures.py) was frozen at `387616a`.
Use the [two existing image installations](README.md#reproduce-the-input)
with the same fonts. Run from the repository root.

```sh
.benchmark-env/bin/python -B -m bench.amounts.captures --design
.benchmark-env/bin/python -B -m bench.amounts.captures --evaluate ba46d704bfa601b5d790ac40e2ba7daecf1863d24afa5e9ec130217280a24f7d
python3 -B -m bench.amounts.captures --design
python3 -B -m bench.amounts.captures --evaluate 3d34b3330020d208bdb8d577e599739c82a0d6ccb929629fcfc08f7877ea0732
```

The design excludes the earlier 2,587 magnitudes and issues 862 new
ones across both readings. A change of script or grouping, for example,
preserves a magnitude. No two sources share one. There is one source
per layout, script, face, field kind and edit combination. The
[earlier design](README.md#sampling-and-controls) supplies these factors.
Only the clear conditions are used.

The generator substitutes `amount-captures-v1` for the capture name
in the issue seed. It renders one grey sheet per source. It encodes
that full sheet once as greyscale JPEG at quality 78, then decodes back
to grey. The two copies have the same template, words and positions.
For each of the eight edits, 36 sources start with JPEG and 36 start
with the original. Both versions use the same transcript order for
that source. The edited reading comes first for 313 of the 576 sources.
Four local calls per source give 2,304 calls per installation.

The design digest begins with `amount-captures-v1` and a newline. In
execution order, each copy contributes the two raw transcript indices
in call order (0 for correct, 1 for edited) followed by the original
[canonical input record](render.py). The CLI verifies the digest before
making any calls and again before emitting the aggregate result. It
exports no individual values, reasons outside the fixed labels, source
images or transcripts. Unit tests use stand-ins only.

The following SHA-256 digests cover the aggregate JSON including the
final newline. The `new_warning_reasons` counters omit zero categories.

| Installation | Aggregate SHA-256 |
| --- | --- |
| Reference, Pillow 13 | `01dcf6bba54e704c8c76566f713a247c0d15d72a03ff7b0da98344021a11a21a` |
| System, Pillow 10 | `8156db21b83bcf28ce84be531b0d1751ecd4aa41f5db3d1d276d2798732948c2` |
