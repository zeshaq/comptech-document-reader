# Offline printed-text evaluation

The four pages in [holdout](holdout/manifest.json) are new synthetic originals,
separate from the archived trials and scripted reader fixtures. Each language
has one sans and one serif page. The UTF-8 originals are the references.
I checked the rendered glyphs and line breaks against all four originals.
The manifest pins both the PNG and reference bytes with SHA-256. Keep these
pages out of training, prompt examples and model selection.

## Run

Use a dedicated result directory per model, model version, reader version and
reading copy. Submit just the PNG bytes in each single-page reader request.
Save the complete response body from each call as a matching JSON file such
as `en-01.json` or `bn-02.json`. The filename associates the response with the
image. Never send the reference text. Keep results outside the repository.

From the repository root, run the following commands with the local
[reviewed Bengali AI checkout](README.md) available at
`~/comptech-bengali-ai`. The scorer reads only the pinned Git blob for
`eval/gcer.py` and checks its digest before executing it. Scoring needs
Python 3.12 and Git. It uses no network, OpenCV or Pillow.

```sh
python3 -B -m unittest discover -s tests -p test_evaluate.py -v
python3 -B -m bench.evaluate /path/to/results
```

The tests include a scripted reader response that omits four lines.
Three tests skip when the local Bengali AI checkout is absent. The PNG
and reference integrity test always runs. To regenerate the images and
manifest, use `python3 -B -m bench.holdout.generate` with Pillow 10.2.0,
RAQM and the system Noto Sans, Serif, Sans Bengali and Serif Bengali fonts.
Font or renderer changes can alter image bytes. Review any diff before
assigning a new dataset version.

## Interpret the report

The scorer joins each successful response's `lines[].text` in returned
order, normalises to NFC, collapses whitespace and unifies danda variants
using the pinned scorer. A line break counts like one space. It computes
one Levenshtein distance per page and pools edits over reference units
within each language.

- English WER uses 61 whitespace-separated words, preserving case and punctuation.
- Bangla GER uses 197 units from the pinned akshara segmenter, including
  inter-word spaces, digits and punctuation. This differs from the earlier
  aligned-token comparison.
- Missing files and failure replies count as empty predictions. Extra
  text counts in the alignment, including all words or graphemes on extra
  pages named like `en-03.json` or `bn-03.json`. Error rates are fractions
  and can exceed 1. Unknown filenames and mixed versions stop the run.

This tiny clean-print set checks the measurement pipeline. The current
gateway is scripted and live accuracy remains unmeasured. The report does
not assess boxes, confidence, mixed pages, handwriting or table structure.
