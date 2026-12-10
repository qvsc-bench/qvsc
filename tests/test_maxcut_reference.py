"""Published rows of the Max-Cut track (problems/maxcut/reference/)."""
import tempfile
import unittest
from pathlib import Path

from qvsc.maxcut import leaderboard as lb
from qvsc.maxcut.registry import load_index

META = """[submission]
method = "test"
paradigm = "classical"
authors = ["x"]
hardware = "x"
budget = "x"
runs_label = "best of 20 runs"
source = "reported (paper)"
"""


class ReferenceTest(unittest.TestCase):
    def load(self, csv_text):
        idx = {"a": dict(upper_bound=10, best_known=8, reference_value=9), "b": dict(upper_bound=None, best_known=5,
                                                                                    reference_value=None)}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "literature" / "row"
            f.mkdir(parents=True)
            (f / "meta.toml").write_text(META)
            (f / "results.csv").write_text(csv_text)
            return lb.load_reference(f, idx)

    def test_reported_values(self):
        s = self.load("instance,value,time_to_best_s\na,9,1.5\nb,4,2\n")
        self.assertEqual(s.errors, [])
        self.assertEqual(s.reported, {"a": 9, "b": 4})
        self.assertEqual(s.cuts, {})                     # never a verified cut, never a record
        self.assertTrue(s.is_reference)
        self.assertEqual(lb.time_to_target(s, "a", 9), 1.5)
        self.assertIsNone(lb.time_to_target(s, "b", 5))  # below target: no time to target

    def test_errors(self):
        s = self.load("instance,value\na,11\nzz,3\nb,4.5\n")
        self.assertEqual(len(s.errors), 3)               # above the bound, unknown instance, not an integer

    def test_repository_rows_are_valid(self):
        idx = load_index()
        refs = lb.load_references(idx)
        self.assertGreaterEqual(len(refs), 4)
        for s in refs:
            self.assertEqual(s.errors, [], s.id)
            for n, v in s.reported.items():           # a published value never exceeds the target
                self.assertLessEqual(v, lb.target(idx[n]), (s.id, n))


if __name__ == "__main__":
    unittest.main()
