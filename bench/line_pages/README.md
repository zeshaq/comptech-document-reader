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
