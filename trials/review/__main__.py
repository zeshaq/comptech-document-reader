"""Generate the review example in memory. Write only to explicitly requested, new paths."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .binding import subset
from .run import build


def _json(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")


def _new(path, data):
    with NamedTemporaryFile(dir=path.parent) as staging:
        staging.write(data)
        staging.flush()
        os.link(staging.name, path)  # No replacement, including symlinks.


def _check(preview, export):
    for path in (preview, export):
        if path is not None:
            if path.exists() or path.is_symlink():
                raise FileExistsError("Choose new output paths")
            if not path.parent.is_dir():
                raise ValueError("The parent directory must already exist")
    if export and preview and export.resolve() == preview.resolve():
        raise ValueError("Choose separate paths for HTML and JSON")


def publish(bundle, *, preview=None, export=None):
    _check(preview, export)
    html = None
    if preview and bundle.review:
        from ui.review import render
        html = render(bundle.review).encode("utf-8")
    if export:
        payloads = {key+".json": _json(value) for key, value in vars(bundle).items() if value is not None}
        hashes = {name: sha256(data).hexdigest() for name, data in payloads.items()}
        export.mkdir(mode=0o700)
        for name, data in payloads.items():
            _new(export / name, data)
        _new(export / "sha256.json", _json(hashes))
    if html is not None:
        _new(preview, html)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="new standalone HTML file")
    parser.add_argument("--export", type=Path, help="new directory for separate synthetic JSON outputs")
    parser.add_argument("--clean", action="store_true", help="run a clean control without scripted errors")
    args = parser.parse_args(argv)
    try:
        _check(args.preview, args.export)
        bundle = build(faults=not args.clean)
        publish(bundle, preview=args.preview, export=args.export)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    counts = subset(bundle.report["total"], "pages", "failed_pages", "raw_exact_pages",
                    "words", "raw_exact_words", "numeric_fields", "numeric_errors",
                    "covered_numeric_errors", "silent_numeric_errors")
    print(json.dumps(dict(synthetic=True, clean_control=args.clean, **counts,
                          structure=bundle.structure["total"]), indent=2))
    if not bundle.review:
        codes = [entry["response"]["error"]["code"] for entry in bundle.evidence["pages"]
                 if entry["http_status"] != 200]
        print("No preview generated. Reader failures include " + ", ".join(codes), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
