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
