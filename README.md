# Comptech Document Reader

A shared Bangla and English reading engine for digidoc and DataMesh.
The first build is an offline HTTP prototype. It validates one synthetic
page, passes it to a simulated gateway and checks the returned word evidence.
It cannot yet recognise a new document.

## Try it locally

From the repository root with Python 3.11 or later, run the following commands.

```sh
python3 -m unittest discover -s tests -v
python3 trials/printed/score.py
python3 -m trials.printed.replay
```

The first two commands use the standard library. Replay also needs Pillow.
It starts a local reader and a stand-in gateway, submits three synthetic
pages and closes both servers. It needs no API key. The numbers printed by
the scorer describe the saved [Anthropic trial](trials/printed/README.md).
The model returned two wrong Bangla words with high confidence and misplaced
all ten mixed-page boxes at the trial's overlap cutoff.

## Reader contract in the lab

See the [request](tests/fixtures/request.json), [success](tests/fixtures/response.json)
and [error](tests/fixtures/error.json) examples. The lab sends JSON to
`POST /v1/read` with a fixture selector in `X-Test-Caller`. The selector
is public test data and provides no authentication. Use loopback only.

The lab accepts a metadata-free 8-bit greyscale PNG with one unfiltered image
data chunk, up to 1 MiB and two million pixels. The deadline is at most two
seconds. The simulated response supplies word text, position and confidence.
The lab-2 reader preserves raw scores. Confidence values must be in [0, 1]
and survive conversion to a Python float and back to JSON without changing
their decimal value. The reader rejects a reply that would lose precision. Remove the lab-1 `threshold` field
before calling it. That field now triggers HTTP 400 before any gateway
call. digidoc owns thresholds, review flags and acceptance decisions.

## Next milestones

- [Roadmap for all 71 reader and shared features](docs/roadmap.md)
- [Gateway gaps and development configuration](docs/gateway-development.md)
- [Caller responsibilities](docs/integration.md)
- [Design study](docs/design.md) and [first build plan](docs/plan-1.md)

The live gateway needs support for images, verified caller context and traceable
replies before the reader can use it. The OpenShift benchmark is pending.

## Optional reading copy

Add `"prepare": true` to the lab request to stretch greyscale contrast while
preserving page dimensions. This path limits each side to 4,096 pixels.
The gateway must echo `contrast-v1` and receives the exact PNG returned in
`reading_copy.image_base64`. The caller keeps the original. Omit the option
to keep the existing `original-v1` exchange.

`reading_copy.regions` lists candidate ink boxes in row order, in pixels from
the top left with right and bottom excluded. The detector ignores long grid
rules in its temporary mask only. The boxes have no text assignments and
never overwrite model evidence. An empty list means no regions detected,
including pages with less than 16 levels of contrast. More than 1,024 regions
returns `null` to avoid presenting a truncated list.

Run `python3 -m trials.printed.check_layout` with Pillow to compare against
the reference ink bounds. On the three clean development pages, 26 of 26
boxes reached 90% intersection over union. These pages have wide gaps and
upright text. Tight spacing, skew and noise can merge or split words. This
check measures geometry only. It provides no evidence of recognition accuracy.

### Rotation and box agreement

With `prepare` enabled, an optional integer `clockwise` of 0, 90, 180 or 270
turns the page before contrast adjustment. Supply the correction explicitly.
A 90 degree turn maps a source box [l,t,r,b] to [H-b,l,H-t,r] where H is
the source height. Repeat the transform with updated dimensions for further
turns. All returned positions refer to the rotated copy. The gateway must
echo the corresponding version, for example `contrast-v1-cw90`.

In lab-2, replace lab-1 matches and warnings with `alignment.words`. Each
entry refers to a word in zero-based reading order and gives the highest
intersection over union (`overlap`) and second highest (`runner_up`) with
local regions. The `region` index identifies a unique positive maximum in
`reading_copy.regions`. A tie or zero overlap returns `null` for the index.
Two words may share a candidate. Geometry alone cannot confirm the text.

For example, a weak overlap remains available to the caller.

```json
{"status":"compared","words":[{"word":0,"region":2,"overlap":0.25,"runner_up":0.0}]}
```

If regions overflow or the comparison would exceed 250,000 pairs,
`alignment.status` is `unavailable`. See the [four-page trial](trials/scans/README.md).

### Lab limits and evaluation

The two-second service deadline includes headers, upload and the gateway
exchange. A shorter caller budget is checked from the start of the request
once the body is available. On caller disconnect, including a TCP half-close,
the reader closes its gateway connection. Only a real gateway and model
server can confirm whether work and charges stop. The 1 MiB upload limit
remains in force. A turned or contrast-adjusted PNG can compress less well,
so its separate output limit is 2,008,192 bytes before base64 encoding.

See the [offline evaluation guide](bench/evaluation.md) for separate
Bangla and English scoring and the [segmentation comparison](bench/README.md)
for the development grids.
