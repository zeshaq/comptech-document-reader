"""One milestone and one consistent responsibility per product feature."""
from collections import Counter
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
FEATURE = re.compile(r"\bAIX-\d{3}\b")


def table_rows(path):
    for line in (ROOT / path).read_text(encoding="utf-8").splitlines():
        if line.startswith("|"):
            yield [part.strip() for part in line.strip("|").split("|")]


class RoadmapTests(unittest.TestCase):
    def test_allocation(self):
        roles = {}
        for name in ("CLAUDE.md", "docs/integration.md"):
            rows = [(row[0], row[2]) for row in table_rows(name) if FEATURE.fullmatch(row[0])]
            roles[name] = dict(rows)
            self.assertEqual(len(roles[name]), len(rows), f"Duplicated feature in {name}")
            self.assertEqual(Counter(roles[name].values()), {"Reader": 30, "both": 41})
        expected = roles["CLAUDE.md"]
        self.assertEqual(expected, roles["docs/integration.md"])
        planned = {}
        owner = None
        for row in table_rows("docs/roadmap.md"):
            if row[0] == "Owner":
                owner = None
            elif row[0].startswith("Shared "):
                owner = "both"
            elif row[0].startswith("Reader "):
                owner = "Reader"
            for feature in FEATURE.findall(" ".join(row)):
                self.assertNotIn(feature, planned, f"Duplicated milestone for {feature}")
                if owner is None:
                    self.assertIn(row[0], ("Reader", "Shared"))
                    planned[feature] = "Reader" if row[0] == "Reader" else "both"
                else:
                    self.assertTrue(row[0].startswith("AIX-"))
                    planned[feature] = owner
        self.assertEqual(planned, expected)
