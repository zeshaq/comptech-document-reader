"""Measure paired changes in review effort on the same ink before and after JPEG."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from itertools import product
import json

from . import design, render, score

VERSION = "amount-captures-v1"
REASONS = ("geometry", "low_contrast", "segmentation", "ambiguous", "line_conflict",
           "unsupported_token", "length_limit", "page_limit", "box_limit", "unavailable")


def sources():
    """Use the previous issue rules with a new seed and both prior arms excluded."""
    used = {design._key(text.removeprefix("৳")) for c in design.cases()
            for text in (c.printed, c.altered)}
    factors = product(design.LAYOUTS, design.SCRIPTS, design.FACES, ("amount", "number"))
    for i, (layout, script, face, kind) in enumerate(factors):
        for j, edit in enumerate(design.EDITS):
            # The capture component of the old seed now identifies the source
            # study. Both encodings use the exact same issued case.
            c = design._case((layout, script, face, VERSION), kind, edit, "clear", used)
            yield replace(c, capture="lossless"), bool((i+j) % 2)


def copies(case, jpeg_first):
    from PIL import Image
    grey = render.render(case)
    image = Image.frombytes("L", (render.WIDTH, render.HEIGHT), grey.pixels)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=78, optimize=False)
    with Image.open(buffer) as encoded:
        jpeg = replace(grey, case=replace(case, capture="jpeg78"),
                       pixels=encoded.convert("L").tobytes())
    return (jpeg, grey) if jpeg_first else (grey, jpeg)


def _read(sheet, order, reviewer):
    """Keep the frozen judge. Record only a known reason from the correct arm."""
    reason = "other"

    def correct(page, *args, **kwargs):
        nonlocal reason
        reply = reviewer(page, *args, **kwargs)
        if type(reply) is dict and type(reply.get("amount_checks")) is dict:
            items = reply["amount_checks"].get("items")
            if type(items) is list and len(items) == 1 and type(items[0]) is dict:
                if type(items[0].get("reason")) is str and items[0]["reason"] in REASONS:
                    reason = items[0]["reason"]
        return reply

    outcomes = {}
    for changed in order:
        outcomes[changed] = score.observe(sheet, changed, reviewer if changed else correct)
    clean, edit = outcomes[False], outcomes[True]
    if clean.state == "differs":
        reason = "different_spelling"
    elif clean.state != "inconclusive":
        reason = "other"
    return clean, edit, reason


def _transition(before, after):
    if before:
        return "both" if after else "lossless_only"
    return "jpeg78_only" if after else "neither"


def _group():
    outcomes = dict(both=0, lossless_only=0, jpeg78_only=0, neither=0)
    return dict(sources=0, correct_warning=Counter(outcomes, unusable=0), discriminated=Counter(outcomes),
                new_warning_reasons=Counter())


def _count(result, case, observations):
    warnings, successes = [], []
    for capture in ("lossless", "jpeg78"):
        clean, edit, _ = observations[capture]
        arms = result["captures"][capture]
        arms["correct"].update(score._arm(clean, False, case.printed))
        arms["changed"].update(score._arm(edit, True, case.printed))
        # Never give a missing or unreliable comparison credit for saving work.
        usable = clean.state in ("agrees", "differs", "inconclusive") and not clean.link_fault
        warnings.append(clean.amount != "none" if usable else None)
        successes.append(clean.state == "agrees" and not clean.link_fault
                         and edit.linked and edit.state == "differs" and edit.proposal == case.printed)

    change = "unusable" if None in warnings else _transition(*warnings)
    success = _transition(*successes)
    for group in (result["all"], result["by_script"][case.script],
                  result["by_layout"][case.layout], result["by_size"][str(case.size)]):
        group["sources"] += 1
        group["correct_warning"][change] += 1
        group["discriminated"][success] += 1
        if change == "jpeg78_only":
            group["new_warning_reasons"][observations["jpeg78"][2]] += 1


def measure(reviewer=None):
    fingerprint = sha256((VERSION + "\n").encode())
    results = dict(version=VERSION, sources=0)
    if reviewer is not None:
        results.update(method=score.METHOD, all=_group(), by_script=defaultdict(_group),
                       by_size=defaultdict(_group), by_layout=defaultdict(_group),
                       captures={k: dict(correct=Counter(), changed=Counter()) for k in design.CAPTURES})
    for case, jpeg_first in sources():
        observations = {}
        for sheet in copies(case, jpeg_first):
            # Prefix the canonical arms and pixel hash with the two actual
            # arm indices. Visit the captures in their actual call order.
            order = (sheet.case.changed_first, not sheet.case.changed_first)
            fingerprint.update(bytes(order))
            render.bind(fingerprint, sheet)
            if reviewer is not None:
                observations[sheet.case.capture] = _read(sheet, order, reviewer)
        if reviewer is not None:
            _count(results, case, observations)
        results["sources"] += 1
    results["design_sha256"] = fingerprint.hexdigest()
    return results


def evaluate(expected):
    if measure() != dict(version=VERSION, sources=576, design_sha256=expected):
        raise ValueError("Unexpected paired captures")
    from reader.observations import review_page
    result = measure(review_page)
    if result["design_sha256"] != expected or result["sources"] != 576:
        raise ValueError("Capture inputs changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--design", action="store_true", help="render and hash without observing")
    mode.add_argument("--evaluate", metavar="DESIGN_SHA256")
    args = parser.parse_args()
    try:
        report = measure() if args.design else evaluate(args.evaluate)
    except (ImportError, OSError, RuntimeError, ValueError):
        raise SystemExit("Cannot verify the matched captures.") from None
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
