# Frozen word spacing evaluation

These twelve invented printed pages cover 60 lines and 272 words. The
three groups each contain four independently typeset pages. Use only for
evaluation after the detector and scorer are frozen. Do not use the text,
line count, language, paper level, type size or reference masks as hints.

Call `bench.word_spacing.heldout.pages()` from the repository root with the
system Python 3.12, Pillow 10.2.0, FreeType 2.13.2, RAQM 0.10.1 and system
Noto Sans and Serif fonts for Latin and Bengali, regular and bold. Other
rendering stacks can produce different antialiasing. The benchmark virtual
environment with Pillow 13.0.0 produced a different digest here.

Each tuple contains the name, group, width, height, raw 8-bit greyscale
pixels and a list of ink sets in reading order. A word is a space-delimited
token, including attached punctuation. Its set includes every pixel changed
from white in the isolated layer, including antialiasing. Every layer must
be nonempty, within bounds and disjoint. Their composite must match the full
page byte for byte. Only pass the detector the allowed page inputs.

Each SHA-256 digest covers width, height and word count as unsigned big-endian
32-bit values, then the raw image, then each word in order. Each word starts
with its 32-bit pixel count followed by sorted (x, y) unsigned big-endian
16-bit pairs. The generator creates a manifest only if none exists.
