"""Local, read-only scoring. Send only aggregate counts to stdout by default."""
import argparse
import json
from pathlib import Path
import sys

from . import evaluate
from .geometry import require
from .schema import MAX_BYTES


def _reject(value):
    raise ValueError


def _integer(value):
    require(len(value) <= 8)
    return int(value)


def _object(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs))
    return data


def load(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES+1)
    require(len(data) <= MAX_BYTES)
    return json.loads(data.decode("utf-8"), object_pairs_hook=_object, parse_int=_integer,
                      parse_float=_reject, parse_constant=_reject)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster")
    parser.add_argument("run")
    parser.add_argument("--roster-sha256", help="check an independently pinned roster digest")
    parser.add_argument("--revision", help="check the predeclared run revision")
    parser.add_argument("--resamples", type=int, default=0, help="optional document bootstrap draws")
    parser.add_argument("--bn-clusters", action="store_true", help="use the pinned local segmenter on bn pages")
    parser.add_argument("--details", action="store_true", help="include private page and document indices")
    args = parser.parse_args()
    try:
        roster, run = load(args.roster), load(args.run)
        require(type(run) is dict)
        if args.roster_sha256 is not None:
            require(args.roster_sha256 == run.get("roster_sha256"))
        if args.revision is not None:
            require(args.revision == run.get("revision"))
        report = evaluate(roster, run, resamples=args.resamples, bn_clusters=args.bn_clusters)
    except (OSError, ValueError, TypeError, RecursionError):
        raise SystemExit("Cannot verify the pilot inputs.") from None
    if not args.details:
        for key in ("roster_sha256", "pages", "by_document"):
            del report[key]
    json.dump(report, sys.stdout, sort_keys=True, indent=2)
    print()


if __name__ == "__main__":
    main()
