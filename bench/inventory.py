"""Aggregate local collection statistics. Never emit file paths, text or digests."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess


def files(root):
    if not root.is_dir():
        raise ValueError("Collection missing")
    return [p for p in root.rglob("*") if not p.is_symlink() and p.is_file()]


def pdf(path):
    def run(*args):
        return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=12, check=True, env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"}).stdout

    try:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").digest()
    except OSError:
        return None, 0, "unreadable"
    try:
        info = run("pdfinfo", str(path))
        count = int(re.search(rb"(?m)^Pages:\s+(\d+)", info)[1])
    except (OSError, subprocess.SubprocessError, TypeError):
        return digest, 0, "metadata_failed"
    try:
        sample = run("pdftotext", "-f", "1", "-l", "1", str(path), "-").decode(errors="replace")
        kind = ("bangla_text" if re.search("[ঀ-৿]", sample) else
                "other_text" if sample.strip() else "no_text")
    except (OSError, subprocess.SubprocessError):
        kind = "extraction_failed"
    return digest, count, kind


def labels(paths):
    photos = Counter(p.stem for p in paths if p.suffix.lower() == ".jpg")
    drafts = Counter(p.stem[:-6] for p in paths if p.name.endswith("_draft.txt") and p.stat().st_size)
    rows = Counter()
    for path in paths:
        if path.suffix.lower() == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.reader(stream):
                    for field in row:
                        if field.lower().endswith(".jpg"):
                            rows[Path(field).stem] += 1
    return dict(photos=sum(photos.values()), drafts=sum(drafts.values()), csv_images=sum(rows.values()),
                unique_triples=sum(photos[k] == drafts[k] == rows[k] == 1 for k in photos))


def main():
    root = Path.home() / "Desktop"
    collection = files(root / "bangla-docs-for-ocr")
    counts = Counter(p.suffix.lower() for p in collection)
    print(json.dumps({ext: counts[ext] for ext in (".pdf", ".png", ".jpg", ".bmp", ".xml")}))
    print(labels(files(root / "bangla-ocr-labelling")))
    pdfs = [p for p in collection if p.suffix.lower() == ".pdf"]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(pdf, pdfs))
    unique = {digest: pages for digest, pages, _ in results if digest}
    print(dict(files=len(results), unique=len(unique), pages=sum(p for _, p, _ in results),
               unique_file_pages=sum(unique.values()), first_pages=dict(Counter(k for _, _, k in results))))


if __name__ == "__main__":
    main()
