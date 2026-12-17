"""Compare seven invented book fair codes with their simulated OCR."""
import argparse
from pathlib import Path
from . import build, example


def main():
    cli = argparse.ArgumentParser(prog="python3 -B -m trials.digits", description=__doc__)
    cli.add_argument("--preview", type=Path, help="write a new, standalone .html file")
    path = cli.parse_args().preview
    if path and path.suffix.lower() != ".html":
        cli.error("Choose a new .html file.")
    try:
        sample = example()
    except (OSError, ImportError, RuntimeError, ValueError, AttributeError):
        cli.error("Check the Pillow, RAQM and Noto requirements in docs/digits.md.")
    if path:
        try:
            html = build(sample)
            with path.open("x", encoding="utf-8", newline="\n") as target:
                target.write(html)
        except OSError:
            cli.error("Choose a new .html file in a writable directory.")
    for item in sample["items"]:
        check = item["check"]
        note = check.get("candidate", {}).get("text", check.get("reason", ""))
        print(f'{item["title"][0]:16} {item["word"]["text"]:8} {check["status"]:14} {note}')
    print("Invented examples with scripted OCR. No reading has been changed.")


if __name__ == "__main__":
    main()
