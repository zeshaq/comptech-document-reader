# Matching printed words to local regions

Four invented PNGs were prepared locally and sent in four separate, direct
Anthropic Messages calls for this experiment. The saved responses identify `claude-sonnet-4-6`. The experiment notes
record temperature 0, a 3,600 token output limit and the same [prompt](prompt.txt).
The saved response files do not independently verify those settings.
Only the prepared image and prompt were supplied. The reader itself continues
to use the offline test gateway. The live calls took 37.92 seconds in total
and used 2,632 input and 2,733 output tokens.

| Page | Exact words | Local regions | Correct model boxes | Warnings | Correct boxes flagged |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Rotated scan](rotated.png) | 7/8 | 8 | 4/8 | 4 | 0 |
| [Faded noisy scan](faded.png) | 7/8 | 8 | 8/8 | 0 | 0 |
| [Dense Bangla](dense.png) | 41/50 | 49 | 11/50 | 41 | 2 |
| [Order form](form.png) | 24/24 | 26 | 0/24 | 24 | 0 |

**The form is the main failure case.** Its 20 cell values, rows, columns
and spans matched, including the merged header and total. All 24 word
positions failed. Matching by overlap alone assigned two of them to unrelated
regions. Adding the order check after observing this failure caught both.
This is a development result. Test on unseen layouts before relying on it.

A separate failure appears on the faded page. Every position agreed but
the model transcribed রসিদ as রিসদ. A position match says nothing about
whether the text or confidence is trustworthy.

## Repeat offline

Run `python3 -m trials.scans.score` with Pillow from the repository root.
The script verifies the prepared PNG against the recorded SHA-256 digest,
then runs the reader's alignment code on the saved responses. Changes to PNG
compression can change that digest. The images and reference boxes were
created with [fixtures.py](fixtures.py) before the calls. Use the checked-in
images for reproduction. The generator uses Noto fonts and Pillow with RAQM.

All four responses have the expected number of words. Compare each word
in reading order after Unicode NFC normalisation. For this small comparison,
a model box is correct if its intersection with its reference ink box divided
by their union is at least 0.5. That reference is used only for evaluation.
The reader compares predictions against local regions without seeing the
reference. It flagged 67 incorrect and two correct boxes. It retained 21
unambiguous matches. It never rewrites model positions or text.

The rotated fixture is a blurred quarter-turn with a supplied correction.
The faded scan uses blur, reduced contrast and seeded noise. They share the
same eight words. No physical scans, automatic orientation detection, skew
correction or general Bangla accuracy benchmark are covered here.
