"""Page transcript diagnostics independent of geometry, review and correction."""
from subprocess import CalledProcessError

from .geometry import require

MAX_CLUSTER_CHARS = 65_536
MAX_PATTERN = 16_384
MAX_EDIT_CELLS = 1 << 34


def _distance(pattern, text):
    """Unit-cost Levenshtein distance using Myers' bit-vector recurrence.

    Each bit represents a position in the shorter sequence. Positive and
    negative differences between adjacent DP cells suffice to update the
    row and its final distance. Keep all vectors within the pattern width.
    """
    if not pattern:
        return len(text)
    require(len(pattern) <= MAX_PATTERN)
    masks = {}
    for i, token in enumerate(pattern):
        masks[token] = masks.get(token, 0) | (1 << i)
    score = len(pattern)
    high = 1 << (score-1)
    full = (1 << score)-1
    positive, negative = full, 0
    for token in text:
        equal = masks.get(token, 0)
        vertical = equal | negative
        horizontal = (((equal & positive) + positive) ^ positive) | equal
        plus = negative | (full & ~(horizontal | positive))
        minus = positive & horizontal
        score += bool(plus & high) - bool(minus & high)
        plus = (plus << 1) | 1
        positive = full & ((minus << 1) | ~(vertical | plus))
        negative = plus & vertical
    return score


def _tokens(reading):
    # schema.reading already performed NFC on line text. A line boundary
    # separates tokens. The positioned word list can disagree with the line.
    return [token for line in reading.lines for token in line.text.split()]


class Transcripts:
    """One short-lived comparison budget and at most one verified segmenter per run."""

    def __init__(self, bn_clusters):
        require(type(bn_clusters) is bool)
        self.enabled = bn_clusters
        self.revision = None
        self._segment = None
        self._remaining = MAX_EDIT_CELLS

    def _edits(self, expected, actual):
        # Equal ends can be discarded without changing Levenshtein distance.
        if len(expected) > len(actual):
            expected, actual = actual, expected
        start, end = 0, 0
        while start < len(expected) and expected[start] == actual[start]:
            start += 1
        while end < len(expected)-start and expected[-end-1] == actual[-end-1]:
            end += 1
        n, m = len(expected)-start-end, len(actual)-start-end
        if not n:
            return m
        self._remaining -= n*m
        require(self._remaining >= 0)
        return _distance(expected[start:start+n], actual[start:start+m])

    def _clusters(self, tokens):
        text = " ".join(tokens)
        require(len(text) <= MAX_CLUSTER_CHARS)
        if self._segment is None:
            # Importing the pilot or running a word-only evaluation never
            # touches a sibling checkout. The loader checks the Git blob hash.
            from bench.evaluate import REVISION, SOURCE, load_gcer
            require(SOURCE.is_dir())
            try:
                self._segment = load_gcer().seg
            except (OSError, CalledProcessError):
                raise ValueError("Cannot load the pinned Bangla segmenter") from None
            self.revision = REVISION
        # gcer.norm folds two punctuation forms. Only use its segmenter.
        return self._segment(text)

    def measure(self, ref, obs, language):
        expected, actual = _tokens(ref), _tokens(obs)
        counts = dict(raw_reference_tokens=len(expected), raw_transcript_tokens=len(actual),
                      raw_word_edits=self._edits(expected, actual),
                      raw_blank_insertions=0 if expected else len(actual))
        if self.enabled:
            bn = language == "bn"
            a, b = (self._clusters(expected), self._clusters(actual)) if bn else ([], [])
            counts.update(bn_pages=int(bn), bn_reference_clusters=len(a), bn_transcript_clusters=len(b),
                          bn_cluster_edits=self._edits(a, b), bn_blank_insertions=0 if a else len(b))
        return counts
