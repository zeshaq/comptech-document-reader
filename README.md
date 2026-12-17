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
The reader marks scores below the supplied advisory threshold. digidoc owns
quality verdicts and acceptance decisions.

## Next milestones

- [Roadmap for all 71 reader and shared features](docs/roadmap.md)
- [Gateway gaps and development configuration](docs/gateway-development.md)
- [Caller responsibilities](docs/integration.md)
- [Design study](docs/design.md) and [first build plan](docs/plan-1.md)

The live gateway needs support for images, verified caller context and traceable
replies before the reader can use it. The OpenShift benchmark is pending.
