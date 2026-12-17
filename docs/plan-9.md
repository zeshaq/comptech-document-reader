# Check the frozen printed numeral runs

This is a separate offline evaluation of the unchanged [digit comparison](plan-8.md).
Bengali AI has frozen the protocol (`8568b6e`), invented set (`e39fb56`),
training (`f0e62e3`) and scoring (`7ffcf28`). Its ten predictions share
a boundary detector. The reported 1,432 splits in each run are already
known. Reader froze its comparison at `cae6c93` and synchronized font
construction at `cea1a8c`. Do not tune either method, choose a model,
edit readings, use labels for selection, or run a service or model.

## One paired check

1. Freeze the evaluation code in Git before scoring. Verify the study,
   lock, score file, both manifests, 4,096 PNGs, ten summaries and
   prediction files by SHA-256. Use read-only private inputs. Check the
   identities, order, common boxes and association to the locked models.
   Publish aggregate counts and integrity digests only.
2. Pass each unmodified ordered word list, positions and greyscale pixels
   to the same Reader comparison. Join words with a space for the line
   because these predictions supply words only. Never feed scores, tags,
   labels, family or grouping into the check. Identical inputs on one
   image can reuse the same result across models. Record the decision
   digest before consulting the reference words. Leave no private copies.
3. Reproduce the original positioned counts independently. Exactly one
   word at intersection over union of at least 0.5 with the reference
   is located. Use NFC for scoring. Never join fragments or give credit
   for a right substring. Preserve punctuation, letters, script and
   leading zeroes. Keep all 4,096 examples per run including splits,
   misses and misplaced boxes. Separate 2,048 mixed and 2,048 single
   script examples, eight families of 512 and 512 related groups of eight.
4. The main measure is the number of **wrong located mixed readings
   with an exactly matching suggestion**, alongside wrong suggestions
   on correct readings and changes to a different wrong answer. Report
   all ten runs. Count agreements on errors, abstentions, unsupported
   tokens, omissions, unselected words, and any fragment suggestions
   separately. Compare full words and ordered decimal digits, including
   leading zeroes, without changing any reading. Keep high raw sequence
   probabilities (at least 0.99) separate from measured accuracy.
5. Show the common boundary ceiling, the remaining cases needing
   segmentation work, and appropriate next tests. No statistical
   independence across variants, runs or fragments is assumed.
   No calibrated confidence, threshold, caller verdict, automatic
   substitution or release is implied. Record independent Codex review
   of the plan and the finished check with revisions and results.

## Independent review of the plan

At `1c26adc`, the reviewer checked 16 invented tokens, eight geometry
cases, an empty prediction and a comparison omission. Exactly **one
emitted word in total** must meet the overlap requirement. A split
with one matching fragment is still a split. Report both the location
ceiling and whether a digit-only suggestion could reproduce the full
word. Include leading zeroes in the digit string and value comparisons.
Only a located word with a score of at least 0.99 enters the high group.

Use separate file limits for predictions, labels and images. A mock
manifest exceeded the earlier 1 MiB cap. The source PNGs use filters
the lab upload parser cannot decode. Verify the digest and dimensions
and decode only single-frame greyscale PNGs with Pillow. Keep unsupported
tokens within the inconclusive count. Distinguish comparison omissions
from absent OCR words. Run no model or provider calls.

## Results and independent review

Freeze `3f09fa14c7493a8a81bf3ed0ab6c4f92e6aabab1` preceded scoring.
The [per-run counts](../bench/digits/numerals.md) separate full results
from suggestions on fragments. Pillow 10.2.0 and 13.0.0 and independent
review reproduced decision SHA-256
`683d917fac9833e33138fc141ed77087fc10965093dfb0c7f0b775cf67769b3b`.
The reviewer passed 25 tests and independently checked all 512 groups,
2,048 pairs of each kind, 4,881 distinct ordered comparison inputs,
1,050 aggregate fields, 3,680 original endpoints and 80 paired endpoints.

Each run located 2,664 whole words. The lowest matched IoU was 0.8453.
In 760 of the 1,432 splits exactly one fragment reached 0.5 IoU.
Requiring one output in total correctly left every such case split.
The mixed-trained versions had no additional exact suggestion on
mixed strings, and four each on single-script strings. The other
versions received between 113 and 138 useful suggestions on mixed
strings. These outcomes motivate the [fresh field trial](plan-10.md).

An independent documentation audit at `df1a91b` reproduced the
decision digest and verified 270 table entries, 210 statements and
denominators and 2,250 internal aggregate checks. Eight tests passed.
The earlier review's distinct inputs and split-box overlaps were
outside this aggregate replay. The reviewer checked the Gateway test
code and confirmed the corrections at `3054748`. The
[Gateway notes](gateway-development.md#isolated-budget-and-recovery-check)
now distinguish limits from usage, preserved receipts from refusals
and dispatch records from events. They record the revocation timing
and identify the separate response-size test. The patch check passed.
