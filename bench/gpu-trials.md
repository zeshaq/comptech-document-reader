# Private model trials · 17 December 2026

The first page-level OCR run lost most body text. Keep page layout and
line recognition as separate measurements. Check the result on new pages
before committing to any segmentation or model choice.

## Printed OCR on GPU-1

We used the four pages in [synthetic-holdout-1](evaluation.md). The
first pass submitted whole images. In a follow-up prompted by the
omissions, we split the same images into lines. This second pass is
exploratory. Both passes use the fixed reference units and normalisation
from [evaluate.py](evaluate.py) at reader revision `f3cbe4e`. Counts
pool edits over two pages per language. Lower is better.

| Model and input | Bangla grapheme errors | English word errors |
| --- | ---: | ---: |
| Printed base, whole page | 178/197 (90.36%) | 55/61 (90.16%) |
| Handwriting v1, whole page | 181/197 (91.88%) | 55/61 (90.16%) |
| Printed base, line crops | 0/197 | 0/61 |
| Handwriting v1, line crops | 1/197 (0.51%) | 0/61 |

The one line-level error was গ্রন্থাগরের for গ্রন্থাগারের. We measured
printed transcription only. Handwriting, real scans, geometry, confidence
and end-to-end gateway or reader accuracy remain untested. Both OCR
model cards list CC BY-SA 4.0. Review licensing before deployment.

### Reproduction notes

- The printed base was [PaddleOCR-VL-1.6-Bangla](https://huggingface.co/hasanmdsadadul/PaddleOCR-VL-1.6-Bangla/tree/1429249a4aff1455812af052e58701cf2462684c).
  Handwriting v1 was [Comptech PaddleOCR Bangla](https://huggingface.co/zeshaq/comptech-paddleocr-bangla/tree/89dff80b34cb7c70e914d75deb67d3ab414a3c02).
- The lab directory on each host is `~/bangla-eval-20261217`. It holds
  pinned manifests, downloads, dependency versions and raw outputs under
  `out/`. The download script checks SHA-256 for LFS objects and Git blob
  hashes for ordinary files. No model repository Python was loaded.
- PyTorch 2.8.0 with CUDA 12.8 and Transformers 5.14.1 ran in temporary
  containers with networking disabled. GPU-1 used one L40S, BF16, RGB
  input followed by `OCR:`, greedy decoding and a 256-token cap.
  The built-in loader needed `vision_config.return_dict=True` in memory
  to avoid a tuple output error. Transformers warned about the rotary
  embedding setting `mrope_section`. No missing or unexpected weights were
  reported. Both models read a separate control line before the page run.
- For the second pass, mark rows with any grey value below 128. Merge
  gaps up to four rows via `reader.layout.spans`. Keep full width, pad
  vertically by ten pixels within bounds and join outputs in row order.
  Each page produced five crops. Use `bench.evaluate.measure` on the
  raw text. No reference strings were passed to the models. No synthetic
  boxes, scores or reader replies were created.

## Text extraction on GPU-0

[Comptech Gemma Bangla](https://huggingface.co/zeshaq/comptech-gemma-bangla/tree/85e877da0194d48041fcdf91292fa55c21cb1b30)
received two invented Bangla receipts as text with thinking disabled.
We asked for the literal receipt number, amount and date, using null for
absent fields. The FP8 checkpoint was decompressed during inference across
two L40S cards. This run does not measure native FP8 serving performance.

Both responses wrapped the JSON in Markdown fences. **Neither raw response
parsed as strict JSON.** For diagnostic scoring only, removing the fences
gave five exact source values and one correct null for the absent date.
Keep strict validation in the reader. This was a smoke test without a
base model comparison, OCR input or application traffic.

## Review

Independent Codex review at reader `f3cbe4e` and Bengali AI `2dc7685`
flagged loader compatibility before testing. After the run it matched all
four image hashes and 20 crops, reproduced the OCR counts from 48 outputs,
and verified the Gemma values and both JSON failures. The reader suite
passed 38 tests with no failures, errors or skips. The models remain on
the GPU hosts. No inference service was started.
