"""Audit complete labelled fields and unclaimed emitted numbers after geometry matching."""
from collections import defaultdict
from dataclasses import dataclass, field
from unicodedata import category, digit

from .geometry import intersections, require
from .schema import numeric

_PREFIX_SIGNS = "+-−±＋－﹣‒–—(（"
_SIGNS = _PREFIX_SIGNS + ")）"
KINDS = ("omitted", "extra", "split", "merged", "misplaced", "reassigned", "misread",
         "script", "sign", "separator", "leading_zero", "line_conflict")


def _digits(text):
    return [digit(c) for c in text if c.isdigit()]


def _scripts(text):
    return [ord(c)-digit(c) for c in text if c.isdigit()]


def _marks(text, signs):
    # Keep the position relative to digits to catch a shifted decimal point.
    digits = 0
    for i, c in enumerate(text):
        digits += c.isdigit()
        internal_dash = (c in "-‒–—" and 0 < i < len(text)-1
                         and text[i-1].isdigit() and text[i+1].isdigit())
        is_sign = c in _SIGNS and not internal_dash
        if is_sign == signs and (is_sign or category(c).startswith("P")):
            yield digits, c


def _changes(expected, actual):
    if expected == actual:
        return set()
    errors = {"misread"}
    a, b = _scripts(expected), _scripts(actual)
    if a and b and (set(a) != set(b) or len(a) == len(b) and a != b):
        errors.add("script")
    if list(_marks(expected, True)) != list(_marks(actual, True)):
        errors.add("sign")
    if list(_marks(expected, False)) != list(_marks(actual, False)):
        errors.add("separator")

    def zeroes(text):
        values = _digits(text)
        return next((i for i, v in enumerate(values) if v), len(values))

    if zeroes(expected) != zeroes(actual):
        errors.add("leading_zero")
    return errors


def _neighbors(pairs, contacts, obs):
    """Record fragments without overriding the geometry-only one-to-one pairing."""
    reverse = {j: i for i, j in pairs.items()}
    left, right = defaultdict(set), defaultdict(set)
    for i, j in contacts:
        if i in pairs and j in reverse and pairs[i] != j:
            continue
        # A repeated full-size prediction is an extra, not a smaller fragment.
        if i in pairs and j not in reverse and obs.words[j].box.bounds == obs.words[pairs[i]].box.bounds:
            continue
        left[i].add(j)
        right[j].add(i)
    return left, right


def _differences(boxed, spoken):
    if len(boxed) == len(spoken):
        for i, (a, b) in enumerate(zip(boxed, spoken)):
            if a != b:
                yield i, i+1, [b]
    else:
        # Avoid inventing a token position in an inconsistent transcript.
        start, end = 0, 0
        while start < min(len(boxed), len(spoken)) and boxed[start] == spoken[start]:
            start += 1
        while end < min(len(boxed), len(spoken))-start and boxed[-1-end] == spoken[-1-end]:
            end += 1
        yield start, len(boxed)-end, spoken[start:len(spoken)-end]


@dataclass
class Audit:
    span: range
    observed: list
    kinds: set = field(default_factory=set)
    conflicts: set = field(default_factory=set)
    needs_line: bool = False


def _line_conflicts(obs, owners, audits):
    """Line text can contradict its words, including a number invented only in the line."""
    extras, disputed = [], {}
    for n, line in enumerate(obs.lines):
        words = [w.text for w in obs.words[line.first:line.stop]]
        for start, end, spoken in _differences(words, line.text.split()):
            old = words[start:end]
            region = range(line.first+start, line.first+end)
            direct = {f for j in region for f in owners[j]}
            loose = len(old) != len(spoken)
            disputed.update((j, loose) for j in region)
            before = owners[region.start-1] if start else set()
            after = owners[region.stop] if end < len(words) else set()
            # A transcript addition between parts belongs to that whole
            # field even if the added material has no corresponding box.
            related = before & after
            if not direct:
                signs = {t for t in old+spoken if len(t) == 1 and t in _SIGNS}
                if signs.intersection(_PREFIX_SIGNS):
                    related.update(after)
                if signs.intersection(")）"):
                    related.update(before)
            for idx in direct | related:
                audit = audits[idx]
                audit.kinds.add("line_conflict")
                audit.conflicts.add(n)
                if loose:
                    audit.needs_line = True
                elif idx not in direct:
                    # A changed detached mark has its own disputed box.
                    # A flag on only the intact number cannot cover it.
                    audit.observed = sorted(set(audit.observed).union(region))
                if max(len(old), len(spoken)) == 1:
                    audit.kinds.update(_changes("".join(old), "".join(spoken)))
            # Count surplus line-only digit tokens even if their line has no known fields.
            # A number in the transcript and a misread letter at its labelled
            # box belong to the same faulty field.
            claimed = max(len(direct), sum(map(numeric, old)))
            extras.extend([n]*max(0, sum(map(numeric, spoken))-claimed))
            require(len(extras) <= 4096)
    return extras, disputed


def _added_marks(ref, obs, pairs, owners, audits):
    """Retain new marks within a multiword value and detached signs at its edges."""
    reverse = {j: i for i, j in pairs.items()}
    work = 0
    for idx, audit in enumerate(audits):
        if not audit.observed:
            continue
        first, last = audit.observed[0], audit.observed[-1]
        if last-first+1 != len(audit.observed):
            work += last-first
            require(work <= 65_536)
            for a, b in zip(audit.observed, audit.observed[1:]):
                if obs.words[a].line != obs.words[b].line:
                    continue
                for j in range(a+1, b):
                    word = obs.words[j]
                    if owners[j] or numeric(word.text):
                        continue
                    if j in reverse and ref.words[reverse[j]].text == word.text:
                        continue
                    # This gap already lost consecutive-position credit.
                    # Include its nonnumeric insertions in coverage as well.
                    audit.kinds.update(_changes("", word.text))
                    owners[j].add(idx)
                    audit.observed.append(j)
            audit.observed.sort()
        for j, neighbor, signs in ((first-1, first, _PREFIX_SIGNS), (last+1, last, ")）")):
            if j < 0 or j >= len(obs.words) or owners[j]:
                continue
            word = obs.words[j]
            if word.line != obs.words[neighbor].line or len(word.text) != 1 or word.text not in signs:
                continue
            if j in reverse and word.text == ref.words[reverse[j]].text:
                continue
            audit.kinds.update(("misread", "sign"))
            audit.observed.append(j)
            audit.observed.sort()
            owners[j].add(idx)


def _audit_fields(fields, ref, obs, word_pairs, line_pairs, contacts, inverted, unordered_lines):
    left, right = _neighbors(word_pairs, contacts, obs)
    owners = defaultdict(set)
    audits, wants, reads = [], [], []
    inspected = 0
    for idx, span in enumerate(fields):
        observed = sorted({j for i in span for j in left[i]})
        audit = Audit(span, observed)
        audits.append(audit)
        for j in observed:
            owners[j].add(idx)
        original = [ref.words[i].text for i in span]
        actual = [obs.words[j].text for j in observed]
        inspected += sum(map(len, actual))
        require(inspected <= 2_000_000)
        wants.append(tuple(original))
        reads.append(tuple(actual))
        kinds = audit.kinds
        if any(not left[i] for i in span):
            kinds.add("omitted")
        if (any(len(left[i]) > 1 for i in span)
                or any(sum(map(numeric, text.split())) > 1 for text in actual)):
            kinds.add("split")
        if any(len(right[j]) > 1 for j in observed):
            kinds.add("merged")
        if any(i not in word_pairs and len(left[i]) == 1 and len(right[next(iter(left[i]))]) == 1
               for i in span):
            kinds.add("misplaced")
        expected_line = line_pairs.get(ref.words[span.start].line)
        if observed and expected_line is None:
            kinds.add("misplaced")
        elif any(obs.words[j].line != expected_line for j in observed):
            kinds.add("reassigned")
        if (ref.words[span.start].line in unordered_lines or any(i in inverted for i in span)
                or any(b != a+1 for a, b in zip(observed, observed[1:]))):
            kinds.add("reassigned")
        if original != actual and actual and kinds.isdisjoint(("split", "merged")):
            # Keep neighbouring codes out of spelling diagnostics. Concatenation
            # annotates changed characters only after testing the original tokens.
            changes = _changes("".join(original), "".join(actual))
            kinds.update(changes)
            if not kinds:
                kinds.add("misread")
    # Equal strings at other damaged positions annotate possible reassignment.
    # They never move a match or rescue an omission.
    missing_values = {a for a, b in zip(wants, reads) if a != b}
    for audit, want, got in zip(audits, wants, reads):
        if want != got and got in missing_values:
            audit.kinds.add("reassigned")
    _added_marks(ref, obs, word_pairs, owners, audits)
    return audits, owners, missing_values


@dataclass
class Review:
    page: bool
    touched_ref: set
    touched_obs: set
    covered_ref: set
    covered_obs: set
    covered_lines: set


def review(page_flag, flags, ref, obs, budget):
    def marks(items):
        touched, covered = set(), set()
        for i, j, _ in intersections([w.box for w in items], flags, budget):
            touched.add(i)
            if flags[j].contains(items[i].box):
                covered.add(i)
        return touched, covered

    ref_touch, ref_full = marks(ref.words)
    obs_touch, obs_full = marks(obs.words)
    _, lines = marks(obs.lines)
    return Review(page_flag, ref_touch, obs_touch, ref_full, obs_full, lines)


def inspect(fields, ref, obs, pairs, line_pairs, contacts, inverted, unordered_lines, flags):
    """One event per affected field, plus unowned numeric words and line-only additions."""
    audits, owners, missing_values = _audit_fields(
        fields, ref, obs, pairs, line_pairs, contacts, inverted, unordered_lines)
    extra_lines, disputed = _line_conflicts(obs, owners, audits)
    events = []
    raw = delivered = referred = 0
    direct_ref, direct_obs = flags.touched_ref.copy(), flags.touched_obs.copy()

    def event(audit):
        address = None
        if audit.span:
            start = ref.words[audit.span.start]
            address = [start.line, start.index, start.index+len(audit.span)]
        covered = (flags.page or
                   (flags.covered_ref.issuperset(audit.span)
                    and flags.covered_obs.issuperset(audit.observed)
                    and (not audit.needs_line or flags.covered_lines.issuperset(audit.conflicts))))
        positions = [[obs.words[j].line, obs.words[j].index] for j in audit.observed]
        events.append(dict(field=address, observed=positions, kinds=sorted(audit.kinds),
                           conflict_lines=sorted(audit.conflicts), covered=covered))

    for audit in audits:
        # Withhold an entire labelled value when even one part is under review.
        held = (flags.page or not direct_ref.isdisjoint(audit.span)
                or not direct_obs.isdisjoint(audit.observed))
        if held:
            flags.touched_ref.update(audit.span)
            flags.touched_obs.update(audit.observed)
            referred += 1
        if audit.kinds:
            event(audit)
        else:
            raw += 1
            delivered += int(not held)
    for j, word in enumerate(obs.words):
        if not owners[j] and numeric(word.text):
            kinds = {"extra"}
            if (word.text,) in missing_values:
                kinds.add("reassigned")
            if j in disputed:
                kinds.add("line_conflict")
            event(Audit(range(0), [j], kinds, {word.line} if j in disputed else set(),
                        needs_line=disputed.get(j, False)))
    for n in extra_lines:
        event(Audit(range(0), [], {"extra", "line_conflict"}, {n}, needs_line=True))
    return events, raw, delivered, referred
