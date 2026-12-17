# First build · Printed Bangla and English

**Offline prototype complete.** Tests show that a printed page can travel through the reader and a local test gateway and come back as positioned words with confidences. The stand-in gives scripted answers. Real recognition accuracy remains unmeasured until an approved gateway and model are available.

Start with one made-up PNG image per synchronous call. Use the original pixels by default and test the optional contrast-adjusted reading copy. Defer further enhancement, other formats, job orchestration, normalisation, fields, tables and handwriting. The [study](design.md) covers the wider service.

## Done when

Numbers in parentheses refer to the [integration tests](integration.md#what-the-reader-must-show-by-tests). Each point requires a passing automated test.

1. **Printed pages (1).** Submit English, Bangla and mixed lines to `POST /v1/read`. Check the actual image sent and each returned line, word, script, order, page, copy version, box and confidence against independent expectations. Include conjuncts, vowel signs and Bangla digits.
2. **Uncertain text (2).** Preserve 0.59, 0.60 and 0.61 without applying a cutoff. Reject a supplied threshold. Preserve even a deliberately misspelt word. Accept 0 and 1. Return no pass decision.
3. **Page boundary (3).** Blurred and cropped fixtures keep the input bytes unchanged. Boxes refer to the named copy. The response contains no quality checks or verdict.
4. **Privacy (6).** On success, refusal, malformed replies, timeout and disconnect, check that unique fixture markers never reach logs, error messages, standard error or files. Check no request data remains in shared state or a subsequent response.
5. **Attribution (7).** Run overlapping calls from distinct products, installations and features. Check every outgoing identity, policy, version and trace ID, and match gateway IDs and usage to the right reply. Reject identity conflicts before transmission.
6. **Offline failure (7, 9).** With all other destinations blocked by the test harness, observe one gateway call per valid page. With the stand-in unavailable or redirecting, observe a controlled failure and zero attempts elsewhere.
7. **Measurement (8).** Check known insertion, deletion and substitution counts on manually segmented Bangla and English examples. Label all scores as scripted by fixture and fake version. Mark table results and live model accuracy unmeasured.
8. **Invalid data (10).** Reject unsupported, corrupt or oversized input before any gateway call. Reject malformed replies, wrong page references, reversed or out-of-bounds boxes, missing scores, booleans, non-finite numbers and scores outside 0–1. Verify fixed codes and safe messages.

9. **Reading copy (1, 3).** Preserve the original, show that the gateway received the returned copy and require the matching version. Check rotations, the output size limit and numeric overlap. Distinguish equal candidates, no overlap and unavailable comparisons.

### Checks for review

Run the suite in task 5. These named tests are starting points for reviewing each requirement.

| Point | Test |
| --- | --- |
| 1 | `test_positioned_bangla_english_and_mixed`, `test_boxes_cover_printed_ink` |
| 2 | `test_preserves_uncertain_readings_without_decisions` |
| 3 | `test_unchanged_cropped_and_blurred` |
| 4 | `test_no_retained_content`, `test_disconnect_closes_in_flight_gateway_socket` |
| 5 | `test_simultaneous_identities`, `test_unknown_and_conflicting_identities` |
| 6 | `test_unavailable_and_redirect`, `test_slow_body_expires` |
| 7 | `test_counts_and_denominators`, `test_reader_response_omitted_lines_and_pages` |
| 8 | `test_invalid_png`, `test_invalid_evidence`, `test_empty_page_script_and_line_containment` |
| 9 | `test_prepared_copy`, `test_rotated_copy_can_exceed_upload_limit`, `test_equal_candidates_and_absent_regions` |

## Tasks

1. Freeze the first request, response and error examples from the study. Define test limits for bytes, pixels, reply size and time. Prepare synthetic images and independent handwritten expectations for points 1–3 and 8.
2. Build a test-only OpenAI-compatible HTTP server with scripted success and failure cases. Bind an available port on 127.0.0.1 from 4010–4019. Wait for readiness, receipt and shutdown signals with deadlines. Add destination checks and concurrent callers for points 5–6.
3. Implement bounded input validation and trusted test identity lookup. Send the inline image and instructions to the configured gateway only. Validate the response and map boxes, text and confidences for points 1–3, 5–6 and 8. Verify the reading copy and overlap measurements for point 9.
4. Restrict logs to approved measurements and fixed outcomes. Exercise cleanup through cancellation and error paths for point 4.
5. Add the scoring tests for point 7. Run the full suite with `python3 -m unittest discover -s tests -v`. Report the command and pass, failure, error and skip counts. Keep the fake results separate from any later model report.
6. Run an independent Codex review of the plan and the finished step. Resolve findings and repeat affected tests before claiming completion. Live integration needs a separate check of identity, limits, call records and model output.

## Closure · 17 December 2026

Independent Codex review of the plan and implementation at `7fa15c4`
(checked out at `cc77e00` with only handoff changes) found coverage for
all nine criteria and no remaining blocker. The earlier review of `e6e6170`
found that decimal rounding could move a score across a caller threshold.
The fix rejects lossy conversions on lines and words and accepts equivalent
decimal spellings.

Both the implementation and independent review runs of
`python3 -B -m unittest discover -s tests -v` passed 38 tests each with
0 failures, 0 errors and 0 skips. The gateway answers were scripted.
Separately, offline replay preserved 26 archived words across three printed
pages and scan scoring reproduced 79 correct words out of 90 across four
saved responses. Neither exercise measured live gateway performance.

## Assumptions and risks

- Python's standard library should suffice for local HTTP, JSON, image transport and tests. Its test server and fixture identities are for the lab only. Disable proxy use and redirects. A loopback address alone cannot authenticate a caller.
- Use a narrow PNG subset with bounded decompression and explicit rejection of unsupported forms. A header check alone misses damaged or excessively large images. Use made-up page images with known text and review the glyphs before relying on them.
- Manual grapheme boundaries support small scoring tests. Automatic Bangla segmentation and model calibration need separate validation. No package, image or weight download is assumed.
- The fake gateway may differ from the real model interface. Missing positions or confidences block that integration. Never manufacture them.
