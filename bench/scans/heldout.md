# Frozen synthetic scan references

Keep these sources out of development. Report the paired changes for each
source. The 78 pages come from 12 original print layouts and one empty
source. The six versions of a source share the same text and geometry
before rotation. Rotating empty uniform paper leaves identical blank
rasters, so those controls cannot establish independent error rates.

## Verification

Run from the repository root with the system interpreter.

```sh
sha256sum bench/scans/heldout.json
python3 -B -c 'from bench.scans.heldout import pages; print(sum(1 for _ in pages()))'
```

The manifest SHA-256 is
`000e18f953fc0dab3059fc1921df5118746dd01ef91ee429f95fdf8ef8d9cc32`.
Each entry binds the page identity, dimensions, angle, greyscale bytes,
ordered words and line numbers, ordered marks and owners, and every
labelled coordinate. Exhaust the iterator to check the full sequence.
Imports and verification never write a manifest. The initial freeze used
`python3 -B -m bench.scans.heldout`, which refuses to replace an existing
file. Investigate any drift before evaluating.

The renderer used Python 3.12.3, Pillow 10.2.0, FreeType 2.13.2,
RAQM 0.10.1 and Ubuntu `fonts-noto-core` 20201225-2. Fonts, shaping,
resampling and random sampling can change across environments.

## Geometry

Each space-delimited word includes its attached punctuation. Its ink
is every pixel of nonzero opacity on an isolated antialiased layer.
The disjoint union must reproduce a separate full-page rendering byte
for byte. Words follow reading order. Both line and word indices start
at zero. Coordinates are integer `(x, y)` locations on the supplied
raster, with the origin at top left. Angles are degrees counterclockwise.

A mark is an eight-connected island of clean word ink. For a type size
of `s` pixels, a qualifying island has area at most `s²/8` and strictly
less than half the word ink, width at most `s/2`, height at most
`0.4s` and at least one opacity of 128 or more out of 255. This geometric
definition includes detached Bangla signs, Latin dots and some punctuation.
It can also include small letter fragments. Touching signs do not qualify.

Nearest-neighbour rotation transports opacity and both label maps together.
It can duplicate or drop individual edge samples. Every word and mark must
survive, and the transformed opacity must match an independent page rotation.
Shading varies both paper and contrast. Edge darkening rounds up to keep
every ink pixel distinct from its paper. Seeded specks affect background
only and have no labels. This tests location coverage on synthetic print.
It cannot establish legibility, transcription accuracy or real scanner
performance.
