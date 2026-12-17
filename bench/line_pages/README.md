# Synthetic printed lines

`synthetic-line-pages-1` freezes six invented pages and 28 reference lines
for [the second lab build](../../docs/plan-2.md). Use the images only for
evaluation. Keep the references out of requests and the entire set out of
training, prompt selection and tuning.

The two English, two Bangla and two mixed pages vary in type size, spacing,
indentation and orientation. The closest pair has six blank rows between
lines. One page has faded ink. Another has no outer vertical padding.
These single-column layouts leave skew, tables and overlapping lines untested.

[manifest.json](manifest.json) indexes the PNGs by filename stem. Each page
has its SHA-256, stored pixel dimensions, paper grey level and clockwise
correction in degrees. Lines follow upright reading order. Each line has its
literal text, script and two tight, half-open ink rectangles. `bounds` refers
to the upright page and `original_bounds` to the stored PNG. Both count
every pixel differing from paper, including antialiasing. The generator
measures each line in isolation before compositing. No detector supplies
these references.

Run `python3 -B -m bench.line_pages.generate` from the repository root to
rebuild in place. The originals use Pillow 10.2.0, RAQM 0.10.1, FreeType
2.13.2 and the system Noto Sans, Serif, Sans Bengali and Serif Bengali fonts
(Regular and Bold). Compare hashes and review the glyphs before replacing
a frozen set. Any changed content needs a new dataset version.

Run `python3 -B -m bench.line_pages.check` from the repository root. It
uses only the standard library and the local reader. It checks each crop
against the corresponding reference in order. It checks non-overlap and
the PNG pixel bytes as well as the tight ink boxes in both coordinate
systems. Add `--export /path/to/new/directory` to write just the six
prepared images and their line crops for a separate offline benchmark.
No synthetic answers or positions are sent to a model by this command.

## Text scoring protocol

Freeze the inputs at reader `1237a40`. Compare the same fixed model and
decoding settings on each prepared page and its ordered line crops. Read
only generated tokens. Score raw output separately from reader evidence.
Use the pinned `bench.evaluate` scorer to pool Bangla grapheme edits on
`bn-*` and English word edits on `en-*`. Score a missing response as
empty. Concatenate crop outputs in order with newline separators.

For the two `mixed-*` pages, preserve both scripts on each reference line.
Report ordered line edits with the same normalisation applied to each
nonempty line and literal comparison thereafter. Report the number of
entire mixed pages correct as well. This measures line boundaries and
script order together. Keep mixed pages out of the monolingual rates.
Report all failures and truncations. Do not pick a model, change prompts
or tune line detection on these pages.

## Results · 17 December 2026

Bengali AI revision `5ea3074` ran both [pinned OCR checkpoints](../gpu-trials.md)
on the 34 PNGs exported at reader `1237a40`. We applied the scoring protocol
in `76d5f92` to the raw generated text. Each run used RGB, the same `OCR:`
instruction, BF16, Transformers 5.14.1, greedy decoding, a 256-token cap
and batch size one. All 68 image hashes matched. Neither run had a blank,
missing or truncated response.

| Checkpoint and input | Bangla grapheme edits | English word edits | Mixed line edits | Exact mixed pages |
| --- | ---: | ---: | ---: | ---: |
| Printed base, whole pages | 64/116 | 40/46 | 8/10 | 0/2 |
| Printed base, line crops | 0/116 | 0/46 | 0/10 | 2/2 |
| Handwriting v1, whole pages | 99/116 | 40/46 | 9/10 | 0/2 |
| Handwriting v1, line crops | 0/116 | 0/46 | 4/10 | 1/2 |

On line crops, handwriting v1 transcribed ২১, ১২, ৩ and ৩৬ as 21, 12, 3
and 36 on the bilingual bird count. Keep the script of the original digits
in OCR evidence. A caller can request separate normalised values later.

The base improved on all six pages. Handwriting v1 improved on five and
tied on the bird count at four line edits out of five in each pass.
These small, clean, single-column printed pages cannot establish handwriting
or real-world accuracy. The model runs supplied text only. They do not
prove word positions, confidence, gateway integration or compliance with
the lab deadline. A page used four or five
generations in the crop arm. No service or model was promoted.

Run `python3 -B -m bench.line_pages.score /path/to/predictions.jsonl` for
each saved Bengali AI run, with the pinned scorer available as described in
[the evaluation guide](../evaluation.md). Input file SHA-256 values follow.

- Base `c5191c5c293a8323c729d7b110f6b43e722cb82d2562632755105e309b3f459b`
- v1 `6f0bb69100474e4a94b514498c1f8d07e368c89da96b40ed1980f3820d66ee83`

## Local word positions

Run `python3 -B -m bench.line_pages.word_regions` with the renderer and
fonts listed above. This separate diagnostic draws each space-delimited
word in isolation and requires the combined layers, rotated back to the
stored orientation, to reproduce every original pixel. It uses no OCR.

A region touches a word when it contains at least one ink pixel from that
word, including antialiasing. A one-to-one pair requires both a region
touching a single word and that word touching a single region. We measure
intersection over union (IoU) against tight ink bounds only for those pairs.

| Pages | Reference words | Candidate regions | One-to-one pairs | Regions spanning multiple words | Words split across regions |
| --- | ---: | ---: | ---: | ---: | ---: |
| English | 46 | 47 | 42 | 1 | 2 |
| Bangla | 30 | 23 | 12 | 6 | 3 |
| Mixed | 34 | 30 | 27 | 3 | 0 |
| Total | 110 | 100 | 81 | 10 | 5 |

Nine lines had fewer regions than words, three had more and 16 had equal
counts. Every region touched ink and every word touched a region. This
only measures contact. Among the 81 one-to-one pairs, mean IoU was 0.9761,
minimum IoU was 0.8846 and 19 boxes matched exactly. The other 29 words
had no unique pairing. Do not attach boxes to text by position in a list
or treat overlap as recognition confidence. The biggest gap on these pages
was Bangla word separation. Use separate development pages to work on it.
