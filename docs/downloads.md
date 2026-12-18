# Downloads

Every package, image or model weight on this server for the reader, with
its source, size and licence. Add a row before the download, with the
owner's yes.

## Benchmark environment

`.benchmark-env/`, made by Codex on 17 December 2026 with
`pip install --only-binary=:all: -r bench/requirements.txt`. It is ignored
by git and used only by `bench/`. The reader itself needs none of it.
The owner approved these after the download, on 17 December.

| Package | Version | Source | Size on disk | Licence |
| --- | --- | --- | ---: | --- |
| numpy | 2.5.5 | PyPI wheel | 66 MB | BSD-3-Clause with 0BSD, MIT, Zlib and CC0-1.0 parts |
| opencv-python-headless | 5.1.0.95 | PyPI wheel | 173 MB | Apache 2.0; the bundled FFmpeg is LGPL 2.1 |
| pillow | 13.0.0 | PyPI wheel | 22 MB | MIT-CMU |
| pip | 24.0 | Python's own `venv` | 16 MB | MIT |

The whole environment is 275 MB. The licences come from each package's
`METADATA` and licence files. The FFmpeg notice is in OpenCV's
`LICENSE-3RD-PARTY.txt`. Before any of these ships in a reader image, check
the full third-party lists again.

## Already on the server

- **Pillow 10.2.0** in the system Python. `trials/printed/replay.py` and
  `fixtures.py` use it.
- **Noto Sans and Noto Sans Bengali** system fonts. The trial page
  generators use them.

## Read from outside this repository

These are read where they are. Nothing from them is copied here, apart from
aggregate counts in `bench/README.md`.

- **`~/comptech-bengali-ai`** at b48b057. `bench/compare.py` runs three of
  its Python files.
- **Local document collections outside this repository.** Their contents
  and rights have not been reviewed. They are not included in the benchmark
  or Git history. Do not use them for training, hosted services or examples
  until their source, sensitivity and permissions are confirmed.
