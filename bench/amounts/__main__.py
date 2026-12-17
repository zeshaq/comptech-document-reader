"""Print the preflight fingerprint or a verified aggregate printed amount comparison."""
import argparse
import json

from .render import manifest
from .score import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--design", action="store_true", help="render and hash only")
    mode.add_argument("--evaluate", metavar="DESIGN_SHA256", help="verify all inputs before observing")
    args = parser.parse_args()
    try:
        report = manifest() if args.design else evaluate(args.evaluate)
    except (ImportError, OSError, RuntimeError, ValueError):
        raise SystemExit("Cannot verify the synthetic amount panel.") from None
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
