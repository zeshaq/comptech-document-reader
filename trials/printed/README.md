# Printed page feasibility trial

**Decision.** Test a dedicated layout and word recognition model before using
these results for highlighting or automatic acceptance. Sonnet is worth testing
for proposed values and table content. Its own scores missed both mistakes.
A reader that only checks whether coordinates fit on the page would accept
bad highlights.

## Observations on 17 December 2026

Three separate direct Anthropic Messages requests succeeded with HTTP 200.
Each sent one invented 800 × 540 PNG and [the same instructions](prompt.txt).
The saved responses identify `claude-sonnet-4-6`. The original run used
temperature 0 and a 1,400 token output limit according to the experiment
notes. The saved response files do not independently verify those settings. This was an isolated experiment outside the reader. No credentials or
live client are needed to replay the recorded observations.

| Page | Exact words | Mean box overlap | Boxes at least 50% | Seconds | Input / output tokens | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [English](english.png) | 8/8 | 0.609 | 7/8 | 7.89 | 710 / 241 | 0.005745 |
| [Bangla](bangla.png) | 6/8 | 0.551 | 6/8 | 5.32 | 710 / 315 | 0.006855 |
| [Mixed](mixed.png) | 10/10 | 0.083 | 0/10 | 5.42 | 710 / 334 | 0.007140 |

The three pages took 18.63 seconds in total. The estimated cost is $0.01974,
or $0.00658 per page, using [Anthropic's standard rates](https://platform.claude.com/docs/en/about-claude/pricing)
of $3 per million input tokens and $15 per million output tokens. This is an
estimate from reported usage. Check the actual bill separately.

- English had 0 errors in 13 whitespace-delimited words including numbers.
  Bangla had 4 substitutions in 41 hand-marked grapheme clusters (9.8%).
  The model returned রিসদ for রসিদ at 0.97 and ক্রিমক for ক্রমিক at 0.96.
  A 0.60 advisory threshold would catch neither. These scores are model
  estimates. The sample cannot establish calibration or general accuracy.
- The mixed table matched all three rows and both columns including headers.
  The model returned 4 of 5 intended label-value pairs exactly. Of its nine
  proposed pairs, several treated headings or descriptions as fields.
  The intended schema was set for scoring and was absent from the prompt.
  Test explicit field IDs and zones next.
- All three answers included Markdown fences despite the JSON instruction.
  Validate structured output and page geometry before using evidence.
  Keep the raw observations for comparison.

## Reproduce the measurements

Run `python3 trials/printed/score.py` from the repository root. It uses the
standard library and makes no network calls. It reads the saved response text,
strips the observed fences and compares words in row order against
[the reference](reference.json). Box overlap is the intersection area divided
by the union area of the predicted box and the rendered ink bounds. The 50%
cutoff is descriptive. It has no effect on digidoc policy.

The small scorer supports only these three aligned observations. All predicted
word counts and cluster lengths match the references. It rejects unknown
Bangla words or unequal lengths. Use an edit-distance scorer for new outputs.
These are development examples with clean type and regular spacing. Keep
them out of the held-out release set.

The optional `fixtures.py` generator needs Pillow with RAQM text shaping and
Noto Sans and Noto Sans Bengali fonts. Rebuilding can change the pixels with
another font version. Keep the original PNGs and use their exact bytes for
future comparisons. They are RGB images. The separate lab reader currently
accepts a narrower greyscale PNG format.

## Replay through the reader

Run `python3 -m trials.printed.replay` from the repository root with Pillow
installed. The command starts two temporary loopback servers and closes them
after checking three pages. It converts pixels to the lab format and selects
the saved answer by exact image bytes. The adapter puts each word on its own
synthetic line and labels scripts from the known fixture character sets.
It verifies text, boxes and confidence survive transport, including mistakes.
No inference runs and no line, field or table quality is measured here.
