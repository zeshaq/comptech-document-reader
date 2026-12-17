"""Score one frozen observation per source page, including absent observations."""
from collections import Counter, defaultdict
from random import Random

from . import numeric
from .geometry import Budget, match, require, shape
from .schema import STATUSES, VERSION, field_ranges, join, reading
from .text import Transcripts


def _inverted(pairs):
    """Both endpoints of each order inversion, ignoring missing and extra emissions."""
    bad = set()
    high, low = -1, float("inf")
    for i, j in pairs.items():
        if j < high:
            bad.add(i)
        high = max(high, j)
    for i in reversed(pairs):
        if pairs[i] > low:
            bad.add(i)
        low = min(low, pairs[i])
    return bad


def _measure(row, result, budget, transcripts):
    width, height = row["width"], row["height"]
    ref = reading(row["lines"], width, height, reference=True)
    obs = reading(result["lines"], width, height)
    fields = field_ranges(row["fields"], ref)
    flags = [shape(v, width, height) for v in result["flags"]]
    review = numeric.review(result["page_flag"], flags, ref, obs, budget)
    lines, _ = match([v.box for v in ref.lines], [v.box for v in obs.lines], budget)
    words, contacts = match([v.box for v in ref.words], [v.box for v in obs.words], budget)
    bad_words, bad_lines = _inverted(words), _inverted(lines)
    events, raw_fields, delivered_fields, referred = numeric.inspect(
        fields, ref, obs, words, lines, contacts, bad_words, bad_lines, review)
    budget.events -= len(events)
    budget.positions -= sum(len(e["observed"]) for e in events)
    require(budget.events >= 0 and budget.positions >= 0)

    status = result["status"]
    readable = status in ("ok", "review")
    automatic = status == "ok" and not review.page
    raw_exact = {i for i, j in words.items() if ref.words[i].text == obs.words[j].text}
    if automatic:
        delivered = set(range(len(obs.words))) - review.touched_obs
        delivered.difference_update(words[i] for i in review.touched_ref if i in words)
    else:
        delivered = set()
    exact = {i for i in raw_exact if words[i] in delivered}
    raw_lines = exact_lines = 0
    for i, j in lines.items():
        a, b = ref.lines[i], obs.lines[j]
        if (a.text == b.text and a.stop-a.first == b.stop-b.first
                and all(k in raw_exact and words[k] == b.first+k-a.first for k in range(a.first, a.stop))):
            raw_lines += 1
            exact_lines += int(exact.issuperset(range(a.first, a.stop)))
    membership = sum(lines.get(ref.words[i].line) != obs.words[j].line for i, j in words.items())
    complete = (readable and raw_lines == len(ref.lines) == len(obs.lines)
                and not bad_words and not bad_lines)
    counts = Counter(
        pages=1, failed_pages=int(not readable), reviewed_pages=int(review.page or bool(flags)),
        page_flags=int(review.page), region_flags=len(flags),
        words=len(ref.words), emitted_words=len(obs.words), located_words=len(words),
        missing_words=len(ref.words)-len(words), extra_words=len(obs.words)-len(words),
        raw_exact_words=len(raw_exact), exact_words=len(exact), delivered_words=len(delivered),
        withheld_words=len(obs.words)-len(delivered),
        lines=len(ref.lines), emitted_lines=len(obs.lines), located_lines=len(lines),
        missing_lines=len(ref.lines)-len(lines), extra_lines=len(obs.lines)-len(lines),
        raw_exact_lines=raw_lines, exact_lines=exact_lines,
        unordered_words=len(bad_words), unordered_lines=len(bad_lines),
        unordered_word_pages=int(bool(bad_words)), unordered_line_pages=int(bool(bad_lines)),
        wrong_line_words=membership,
        raw_exact_pages=int(complete), exact_pages=int(complete and automatic and not flags),
        numeric_fields=len(fields), raw_exact_numeric_fields=raw_fields,
        exact_numeric_fields=delivered_fields, reviewed_numeric_fields=referred,
        numeric_errors=len(events), covered_numeric_errors=sum(e["covered"] for e in events),
        silent_numeric_errors=sum(not e["covered"] for e in events),
        silent_numeric_pages=int(any(not e["covered"] for e in events)),
    )
    for label in (*STATUSES, "missing"):
        counts["status_"+label] = int(status == label)
    for kind in numeric.KINDS:
        counts["numeric_"+kind] = sum(kind in e["kinds"] for e in events)
    counts.update(transcripts.measure(ref, obs, row["language"]))
    return counts, events


def _report(counts):
    report = dict(counts)
    for key, top, bottom in (
        ("raw_word_accuracy", "raw_exact_words", "words"),
        ("raw_word_precision", "raw_exact_words", "emitted_words"),
        ("word_accuracy", "exact_words", "words"),
        ("word_precision", "exact_words", "delivered_words"),
        ("raw_wer", "raw_word_edits", "raw_reference_tokens"),
        ("raw_line_accuracy", "raw_exact_lines", "lines"),
        ("line_accuracy", "exact_lines", "lines"),
        ("raw_page_accuracy", "raw_exact_pages", "pages"),
        ("page_accuracy", "exact_pages", "pages"),
        ("numeric_flag_coverage", "covered_numeric_errors", "numeric_errors"),
    ):
        report[key] = counts[top]/counts[bottom] if counts[bottom] else None
    report["word_recall"] = report["word_accuracy"]
    report["raw_word_recall"] = report["raw_word_accuracy"]
    if "bn_pages" in counts:
        denominator = counts["bn_reference_clusters"]
        report["bn_cluster_error_rate"] = counts["bn_cluster_edits"]/denominator if denominator else None
    return report


def _intervals(documents, draws):
    """Resample whole documents and recompute pooled ratios, keeping every failure."""
    n = len(documents)
    require(n >= 2 and n*draws <= 2_000_000)
    seed = 1217
    rng = Random(seed)
    rows = [tuple(documents[key][k] for k in ("exact_words", "words", "exact_pages", "pages"))
            for key in sorted(documents)]
    word_rates, page_rates = [], []
    for _ in range(draws):
        w = words = p = pages = 0
        for _ in range(n):
            a, b, c, d = rows[rng.randrange(n)]
            w, words, p, pages = w+a, words+b, p+c, pages+d
        if words:
            word_rates.append(w/words)
        page_rates.append(p/pages)

    def limits(values):
        values.sort()

        def percentile(k):
            return values[(k*draws+999)//1000-1] if len(values) == draws else None

        return dict(defined=len(values), p025=percentile(25), p975=percentile(975))

    return dict(documents=n, draws=draws, seed=seed,
                word_accuracy=limits(word_rates), page_accuracy=limits(page_rates))


def evaluate(roster, run, *, resamples=0, bn_clusters=False):
    """Return measured counts and index-only diagnostics. Never choose a passing score."""
    require(type(resamples) is int and (resamples == 0 or 100 <= resamples <= 10_000))
    total, pages, budget = Counter(), {}, Budget()
    transcripts = Transcripts(bn_clusters)
    groups = {key: defaultdict(Counter) for key in ("language", "layout", "format", "document")}
    for row, result in join(roster, run):
        counts, events = _measure(row, result, budget, transcripts)
        pages[row["id"]] = dict(status=result["status"], counts=_report(counts), events=events)
        total.update(counts)
        for key, group in groups.items():
            group[row[key]].update(counts)
    report = dict(version=VERSION, roster_sha256=run["roster_sha256"], revision=run["revision"],
                  total=_report(total), pages=pages)
    for key, group in groups.items():
        report["by_"+key] = {label: _report(counts) for label, counts in group.items()}
    if resamples:
        report["bootstrap"] = _intervals(groups["document"], resamples)
    if bn_clusters:
        report["bn_segmenter_revision"] = transcripts.revision
    return report
