"""Generate the review example in memory. Write only to explicitly requested, new paths."""
import argparse
from contextlib import ExitStack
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


def _discard(path, created, *, directory=False):
    """On a failed write remove only an unchanged name created in this call."""
    try:
        if os.path.samestat(path.lstat(), created):
            if directory:
                path.rmdir()
            else:
                path.unlink()
    except OSError:
        pass  # Preserve the original error and never recurse into an export.


def _new(path, data, rollback):
    with NamedTemporaryFile(dir=path.parent) as staging:
        staging.write(data)
        staging.flush()
        identity = os.fstat(staging.fileno())
        os.link(staging.name, path)  # No replacement, including symlinks.
        rollback.callback(_discard, path, identity)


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
    if bundle.review:
        from ui.review import render, validate
        if preview:
            html = render(bundle.review).encode("utf-8")
        else:
            validate(bundle.review)
    with ExitStack() as rollback:
        if export:
            payloads = {k+".json": _json(v) for k, v in vars(bundle).items() if v is not None}
            hashes = {name: sha256(data).hexdigest() for name, data in payloads.items()}
            export.mkdir(mode=0o700)
            rollback.callback(_discard, export, export.lstat(), directory=True)
            for name, data in payloads.items():
                _new(export / name, data, rollback)
            _new(export / "sha256.json", _json(hashes), rollback)
        if html is not None:
            _new(preview, html, rollback)
        rollback.pop_all()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="new standalone HTML file")
    parser.add_argument("--export", type=Path, help="new directory for separate synthetic JSON outputs")
    parser.add_argument("--clean", action="store_true", help="run a clean control without scripted errors")
    parser.add_argument("--check-amounts", action="store_true", help="inspect printed numbers and full review areas")
    args = parser.parse_args(argv)
    try:
        _check(args.preview, args.export)
        bundle = build(faults=not args.clean, check_amounts=args.check_amounts)
        publish(bundle, preview=args.preview, export=args.export)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    counts = subset(bundle.report["total"], "pages", "failed_pages", "raw_exact_pages",
                    "words", "raw_exact_words", "numeric_fields", "numeric_errors",
                    "covered_numeric_errors", "silent_numeric_errors")
    if args.check_amounts:
        status = dict(agrees=0, differs=0, inconclusive=0)
        for row in bundle.evidence["pages"]:
            if "observations" in row:
                for item in row["observations"]["amount_checks"]["items"]:
                    status[item["status"]] += 1
        counts["amount_checks"] = status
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
