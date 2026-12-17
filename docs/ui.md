# Document Reader interface

For multi-page documents, fields, tables and numeric warnings, use
the [bilingual review screen](review-ui.md). The earlier viewer below
keeps the 16 examples with separate reference overlays, scan experiments
and text-only benchmark runs.

The first interface is a local viewer for engineers and product reviewers.
Open an invented document, select a word in its transcript and see where
the result places it on the original or the reading copy. A reviewer
should be able to spot a correctly read word in the wrong place and a
confidently misspelt word in the right place.

[Build the standalone preview](../README.md#explore-the-offline-viewer)
and open `preview/reader.html` in a browser. The invoice, book fair
notice and [colour workshop notice](plan-6.md) use scripted local exchanges.
Seven pages preserve
archived readings from direct trials. Six more pages compare two
text-only benchmark runs. Filter by **Word boxes** or **Text only**.
Use **বাংলা** to browse sample names, help, evidence and run details
in Bangla. Switch back with **English**. The document text stays exactly
as supplied. Search sample titles in either language.

## Where the screens belong

| Surface | Primary use | Owner |
| --- | --- | --- |
| Offline reader lab | Inspect synthetic examples, versions, raw readings, coordinates and known reference errors | Document Reader |
| Capture and verification | Intake, finding work, correcting text, drawing zones, checking fields, approvals, redaction and audit | digidoc |
| Setup and sample tests | Define document types, provide verified examples and present draft results and release criteria | digidoc |
| Document ingestion and search | Select the governed source and destination table, show permitted text and search results | DataMesh |

This follows the [integration contract](integration.md), digidoc's
`docs/feature-plan/06-ai-reader-split.md` as checked at `7b4a49b4`, and
DataMesh milestone 26 as checked at `6971845`. Keep AIX-003 verdicts and
AIX-009 public access with digidoc. The local lab never connects to either
product. It is outside the deployed reader image.

The [product screen handoff](ui-handoff.md) walks through a word on a
rotated page and gives both teams a checklist for failures, access
changes, keyboard use and isolated retries.

## First build

Start at `969632b`. Provide a single local HTML file with the scripts,
styles and approved example pixels built in. It should open without
sign-in, installation, a running reader or a network connection.

1. **Find a page.** Start with a readable bilingual example. Offer named
   printed and scanned samples, search and a clear empty state. Identify
   synthetic data and distinguish scripted examples from saved, direct
   trial responses. Display only the selected sample's data.
2. **Inspect the image.** Toggle original and reading copy, zoom in and
   out, fit the image and hide overlays. Show selectable, correctly scaled
   boxes in the visible coordinate system, including after rotation. A
   reference overlay must stay distinct from the reported locations.
3. **Inspect the text.** Link the transcript and image in both directions.
   Preserve Bangla signs, punctuation, digits, spelling and raw confidence.
   Support keyboard navigation, focus indicators, accessible labels,
   narrow layouts and copying the selected sample's transcript on request.
   State how trial words are grouped. Never invent missing readings.
4. **Check the evidence.** Show the selected text and the known reference
   with clearly labelled bounds and numeric overlap. Preserve errors.
   Expose source, model or script version, preparation and measured usage
   where available. Report missing evidence plainly. No pass thresholds,
   verdicts, edits, automatic correction, approval or training actions.
5. **Keep it local.** Use fixed synthetic fixtures only. No uploads,
   credentials, remote fonts, analytics, remote assets, external requests,
   local storage or background jobs. Build safely with escaped embedded
   data. Use text nodes for readings. Deny network connections in the
   browser policy. Do not write over existing previews by default.

## Acceptance

- Independently check the plan, fixture provenance, text, bounds, source
  images and rotations against the archived data or scripted lab.
- Exercise the built file in a browser at desktop and phone sizes. Test
  switching samples, empty search, two-way selection, keyboard operation,
  zoom, copy, image changes and source details. Check the layout visually.
  Verify no unexpected requests, console errors or retained data.
- Record the revisions, automated test results, findings and fixes here.
  Keep a short local build command with the preview.

## Later milestones

- The [printed reading](roadmap.md#1-read-printed-pages) viewer now includes
  measured scan geometry and text-only results. Next, check touch controls
  on physical devices and listen to a screen reader in both languages.
- For caller integration, run the [acceptance cases](ui-handoff.md#interaction-and-acceptance)
  in each product before release, including permission changes, isolation,
  cancellation and removal.
- For fields and tables, link each value to its source, show original and
  normalised values side by side and retain empty cells and spans.
  The receiving workflow controls what its user may see and change.

## Review log

Independent Codex review of `3c1b032` checked all 71 feature assignments,
116 archived word pairs and four prepared scan hashes. All boxes were
in bounds. The reviewer checked the rotated source by pixel equality.
For example, the first reported rectangle [74,44,196,84] on the 800 × 480
copy maps to [44,604,84,726] on the original. Use the upright dimensions
to undo the turn. Select by sample and index, since text repeats. Clearly
label reconstructed rows, later preparation and scripted scores. Test
empty search, clipboard denial and selections after changing the image.


Independent data review of `52d5166` verified 16 pinned files, 157 words
in 48 rows and 3,764,800 source pixels. Two disconnected builds matched.
The reviewer checked fresh crop versions, receipts and rejection of an
altered file. Forcing the basic font renderer changed a 104-pixel word to
124 pixels. Build `e398d80` requires RAQM to shape Bangla.

Independent browser review of `e398d80` matched 1,256 rectangles across
eight pages, both images and both layers at two screen sizes. Thirteen
sizes from 320 × 568 to 1366 × 768 passed the overflow and selected-token
checks. The reviewer found ambiguous reference coordinates and lost focus
at keyboard limits and after clearing search. The viewer now shows both
sets of bounds with a coordinate system, focuses the selected word at
either end, and restores focus after zoom limits and mobile search.

Independent completion review of `fec1994` matched the built preview byte
for byte. Five Python tests passed. Offline Chromium at 1440 × 900,
390 × 844 and 320 × 568 checked 628 box placements and 13 text differences
per size, including the search, keyboard, image, dialog, copy and privacy
checks. The reviewer separately verified both coordinates and selection
visibility for 1,570 word and image changes at five sizes, including the
reported focus failures. Only the local file was requested. The full
suite with the roadmap test passed 81 tests at `f92c094`. Other browser
engines, screen readers and physical touch devices remain untested.

## Text-only evaluation plan

Start at `a1b66ff`. Add an offline way to inspect the [six frozen printed
pages](../bench/line_pages/README.md) and the two actual saved OCR runs
without implying the models were integrated. The comparison belongs to
the lab. Keep the evaluation data out of product requests and tuning.

1. Recheck both complete prediction file hashes, pinned model identities,
   all 68 page or crop hashes, the reference manifest and the absence of
   duplicate, missing or truncated answers. Extract only the literal
   generated text and necessary input and version identifiers. Exclude
   paths, environment, run logs, weights and credentials. Pin the small
   extract and verify it on every build. Build from the repository alone.
2. In a separate sample group, show the output on the whole page, the
   output on each crop and the reference. Switch between the printed
   base and handwriting v1 runs without moving to another crop or changing
   image orientation. Preserve raw Unicode, spacing and digit scripts.
   A literal difference can be shown. The experiment's official scoring
   uses its separate pinned normalisation rules.
3. Only highlight the actual full-width **input crop** in this view.
   Reconstruct its original coordinates using the stored turn. No word
   boxes, local word estimates, overlap indicators, confidence, fabricated
   omissions or acceptance decisions. Explain that these are benchmark
   outputs. Display separate evidence for the page and crops even when the
   page output stops at the title. Link selected crop and output in both
   directions. Clearly distinguish copying the crop transcript from copying
   the whole-page answer.
4. Verify labels, keyboard navigation, long lines, mobile and desktop
   layouts, zoom and selection across image and run switches, clearing
   search, clipboard fallback, and transitions back to positioned words.
   Test the bird count's digit-script changes. Check every visible crop
   and underlying reading against the pinned files. Keep all existing
   offline controls and restrictions. Record independent reviews and tests.

### Review of the scan example and text-only plan

At `a1b66ff`, 118 tests passed. Independent review confirmed seven viewer
tests and browser checks at three sizes, each covering 788 word boxes,
84 region positions and 13 text differences. Both scripted exchanges
verified 42 unique crop versions across two builds. All 197 words, 57
rows, 16 archive digests and 4,496,000 source pixels matched. On the
book fair notice 39 of 40 reported source envelopes contained more
than the tight reference. The 42 local image regions have no labels.
The reviewer found a focus loss at the sidebar breakpoint. Restore
focus to Browse or the filter when a responsive change hides a control.

Independent plan review of `614b730` passed five line-layout and seven UI
tests, verified both run identities and files, and checked 937,750 page
pixels, 836,170 crop pixels and 99,648 ink pixels. All 28 actual input
crops exceeded the tight reference rectangles. For example, the second
bird count crop spans [0,63,530,122] on the prepared image and
[156,0,215,530] on the original. Match predictions by ID. Preserve
unknown spellings, search both variants and discard stale clipboard
fallbacks when switching between trials.

Independent review of `bacc13b` regenerated the 7,121-byte
[extract](../ui/predictions.json) with SHA-256
`58615d6408042bbe654c8f6d4603d03292c38cbeda14e6941a12f4e1e587f0a3`.
It contains 34 input hashes and 68 literal answers. Two clean offline
sample builds matched with an empty home directory. A changed digit,
a re-encoded equivalent PNG and swapped run files all failed. To
reproduce the extract, run the following with the two verified archives.

```sh
python3 -B -m ui.benchmarks /path/to/base/predictions.jsonl /path/to/v1/predictions.jsonl /tmp/new-extract.json
sha256sum /tmp/new-extract.json ui/predictions.json
```

The extractor refuses to replace an existing file. The ordinary HTML
build needs only repository data, Pillow with RAQM and the local fonts.
The two models remain offline benchmark subjects. Do not use their
results as a substitute for a successful gateway exchange.

### Text-only viewer review

At `cc6456c`, 120 tests passed. Independent Codex review reproduced all
nine viewer tests, both archives, 68 individual readings, 34 input
hashes, 937,750 page pixels and 836,170 crop pixels. The four literal
digit-script differences all occurred on **Bird count** with handwriting
v1. Chromium passed at 1440 × 900, 390 × 844 and 320 × 568, with 788
positioned word checks, 84 independent regions, 56 input crop placements
and 13 archived word differences per size. Focus returned correctly at
the drawer breakpoint. Delayed clipboard denials from an earlier sample
or run left the current reading alone.

The reviewer found that at 320 × 568, 21 of the 56 selected crop
readings could sit below the visible screen. A new regression check
failed on **Bird count** before the fix. At short heights, the text-only
view now leaves more room for the transcript. Browser checks at all
three sizes now require the selected reading to be visible both within
the transcript and on screen for every input and run. Other browser
engines, physical phones and screen readers remain to be tested.

Independent follow-up at `a0e48e3` confirmed 112 real pointer clicks on
all 28 crops in both orientations and both runs at 320 × 568. No page
scroll was needed. All 4,807 selections stayed inside their transcript
scrollers across 19 viewport sizes. The 1,064 selected crop readings
also stayed inside the screen. All nine viewer tests and the three-size
browser check passed. A fresh build matched the delivered preview.

## Bangla interface and caller handoff plan

Start at `4aa4064`. Give a bilingual team one offline file that can be
demonstrated in either language. Keep English as the initial interface,
with a visible **বাংলা** button. In Bangla, label the same control
**English**. The choice lasts only until the file is closed or reloaded.

1. Translate interface text, accessible names, sample titles, search,
   instructions, dialogs, evidence labels and error messages. Set the
   document language and the target language of the switch. Keep the
   brand, protocol identifiers, keyboard shortcuts, numeric measurements
   and model revisions stable. Describe synthetic scores, original-image
   envelopes and crop-only results accurately in both languages.
2. Never translate or reformat a reading, reference, extracted digit,
   screenshot, model identifier or copied result. Bind interface labels
   separately from data. Test a reading identical to an interface label.
   Search sample titles in English and Bangla in either mode. Switching
   keeps the query, empty state, filter, current sample, tab, model, crop
   or word, zoom, layer and orientation. Preserve focus and cancel stale
   notices or clipboard fallbacks.
3. Check keyboard navigation, contrast, label clipping, dialog layout,
   copy denial and empty results at desktop and phone sizes. Compare all
   readings and coordinates before and after a round trip. Repeat the
   offline browser checks. Verify the language tools in a second browser
   engine if locally available. Record the exact coverage and limitations.
4. Document a small integration example for digidoc and DataMesh showing
   how to handle a verified result, partial evidence, unavailable or
   invalid readings, revoked access and stale asynchronous completions.
   Include keyboard behaviour, coordinate mapping, permitted clipboard
   actions and a minimum test matrix. Keep review, authorisation and
   storage in the respective products. No product changes in this step.

### Independent plan review

At `865fbc7`, all nine viewer tests passed. Three Chromium sizes and five
additional width probes showed that a toolbar span could disappear at
mobile widths and a new button could wrap the product name. Existing
word and crop controls were replaced when changing pages. Keep a stable
language button and avoid re-opening the page when translating. Use
separate accessible descriptions for the input label and the reading.
Darken row numbers and search hints. Test raw text equal to labels,
combining marks, repeated spaces and a delayed clipboard reply.
WebKitGTK 4.1 also ran the baseline viewer offscreen.

### Bilingual viewer review

Independent review at `5be8b83` passed all 11 viewer tests and matched
the delivered file byte for byte. Chromium and WebKitGTK each checked
253 selections on each of three sizes. In Chromium the reviewer also
checked 13,156 selections in two languages at 26 sizes, 240 title
searches with decomposed characters, keyboard focus, clipboard refusal
and late replies. No unexpected requests or script errors appeared.
The smallest measured contrast among the revised controls was 5.76 to 1.

The reviewer found three improvements. The Bangla note about credentials
now refers to sign-in, the JavaScript-disabled message appears in both
languages, and long titles wrap at narrow tablet widths. The browser
tests check the two titles on every page and a separate 320 × 568
fallback without JavaScript. After these changes all 138 Reader tests
passed. Chromium at 1440 × 900, 761 × 620, 390 × 844 and 320 × 568
checked 788 word boxes, 84 local regions, 56 input crops, 13 differences
and 253 bilingual selections per size. WebKitGTK at 1366 × 820, 390 × 844
and 320 × 568 passed the language checks. Its offscreen window emitted
GTK warnings, so the result covers functionality only. Physical devices,
screen readers and production workflows still need separate tests.

Independent follow-up at `89002c8` passed all 11 viewer tests, the
four-size Chromium run and a byte-for-byte preview rebuild. In a separate
12-size sweep all 360 titles fit, 84 Bangla sign-in explanations were
correct and all 12 script-disabled layouts showed both messages with
no inactive controls visible. The original library notice still contains
its reference to an identity document.

### Product handoff review

Independent review of `d6f3735` passed 63 targeted tests, 13 local
links and the four-size Chromium run. A loopback replay confirmed the
word, score, CSS position, 36 line and word box mappings over all four
turns, and rejection of wrong pages, unknown copies and missing scores.
Refusal on crop four preserved four IDs and three usage records without
content. The reviewer identified a gap in the text-only access example.
The [handoff](ui-handoff.md) now requires removing all restricted image
derivatives on the product server and checking both the response and
the visible screen. These are acceptance criteria for the product teams.

The same review found that the lab exposed a word's text and pressed
state without its ordinal. Each word now has a separate accessible
description with its line and position, including an explicit label
for reconstructed rows. Crops retain their input number. The interface
language controls the description and the literal reading stays intact.

Independent follow-up confirmed the revised handoff at `2cca915` and
the viewer at `299c561`. The 11 viewer tests, roadmap check and four-size
Chromium run passed. Browser accessibility trees at 1440 × 900 and
320 × 568 each exposed the correct names and descriptions for 162
scripted words, 232 reconstructed words and 112 crop results across
both languages. Checks included 12 repeated occurrences, 42 keyboard
focus changes and 42 simulated clipboard actions. Only the local file
was requested. Actual speech and product enforcement remain untested.

### Colour notice review

Choose **Paper boat workshop** or **কাগজের নৌকার কর্মশালা**. Press **V**
to switch between the colour preview and the reading copy. **Run details**
separates the [white paper conversion](plan-6.md), `original-v1` lab
input, `contrast-v1` preparation and scripted results. The selected
word **নৌকা** occupies [332, 415, 491, 475] in both views on this system.

Independent review at `47441fd` matched the delivered 1,736,911-byte file
with a fresh build. Both local rendering environments preserved their 15
earlier samples. For each, a separate calculation checked all 668,800
pixels per stage, the 20 word boxes and three detached marks. The bundle
contains only the opaque colour preview and prepared grey page for this
sample. Neither the raw transparent image nor the intermediate input
is embedded. A darker shadow adds an unlabelled crop, so the viewer
rejects that variant instead of presenting a sixth line.

The tilted book fair notice renders with slightly different pixels
under the two font libraries. The system build uses Pillow 10.2.0, RAQM
0.10.1 and FreeType 2.13.2. Its 36-pixel correction gives 27/31 overlap
for the selected word. The alternate raster with Pillow 13.0.0, RAQM
0.11.0 and FreeType 2.14.3 requires 37 pixels and gives 27/29. The test
binds the latter expectation to the exact source hash. The reviewer
independently projected all 40 words and 42 regions on each raster.

Both Chromium builds passed at 1440 × 900, 761 × 620, 390 × 844 and
320 × 568. Each size covered 868 word rectangles, 84 local regions,
56 crop placements, 13 archived differences and 273 bilingual selections.
Desktop and narrow-screen accessibility trees each exposed 546 correct
names and descriptions. WebKitGTK passed at three sizes with the
offscreen warnings described above. These results cover synthetic
examples and browser behaviour. Actual speech, physical devices and
live OCR still need separate checks.

### Workshop walkthrough in Firefox

Independent review of the [session handoff](handoff.md#reader-state)
at `2cdef7e` found a missing step. Search for **কাগজের নৌকা**, then
**select the result**. This moves focus out of the search field and
closes the sample menu on a narrow screen. Choose **Reading copy** or
press **V**. Shortcuts are inactive while typing or browsing the open
menu. The review also distinguished the earlier gateway limitations
from the [signed local trial](plan-5.md).

Firefox 162.0 with geckodriver 0.37.1 checked the `47441fd` viewer in a
fresh profile with external networking disabled. The first test containers
lost a tab under tight resource limits. After increasing those limits,
two runs of the [language checks](../ui/check-languages.js) passed on
the standalone file and in frames at 1440 × 900, 761 × 620, 390 × 844
and 320 × 568. Each covered 16 samples and 273 selections. The viewer
file was unchanged throughout.

A separate WebDriver run at each frame size entered the Bangla query,
selected the result, pressed **V**, switched to **বাংলা**, pressed
**V** again and clicked the reading copy control. The word **নৌকা**
and its highlighted rectangle stayed in place. The frames reported
zero remote resources. These checks exercised real browser input
events on a desktop with simulated viewport sizes.

Independent follow-up at `ce98ec7` found both handoff issues resolved.
All 82 local links across the four updated documents resolved, including
15 anchors. The reviewer verified the viewer digest, ten Firefox checks
of all 16 samples and four walkthroughs against the recorded results.
A separate clean export passed all 156 Reader tests and reproduced the
delivered HTML byte for byte. Its SHA-256 is
`946c438940014dc5d6d75df47b439e2cfd62e7a0d7396bdb48a646500dd2de31`.
