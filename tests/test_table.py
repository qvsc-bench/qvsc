"""The main results table is the same for every problem: same columns, gap >= 0, 0 at target."""

import unittest

from qvsc import table
from qvsc.labs import leaderboard as labs_lb
from qvsc.labs.registry import load_index as labs_index
from qvsc.maxcut import leaderboard as mc_lb
from qvsc.maxcut.registry import load_index as mc_index

KEYS = {"method", "paradigm", "source", "hits", "with_target", "attempted", "total", "gap", "tts", "budget", "hardware"}


class TestTable(unittest.TestCase):
    def test_row_and_rank(self):
        a = table.row(id="a", meta={"method": "A", "time_limit_s": 10}, attempted=["x", "y"], total=3, with_target=3,
                      hit=["x"], gaps=[0.0, 0.1], times=[2.0])
        b = table.row(id="b", meta={"method": "B", "time_limit_s": 0}, attempted=["x", "y"], total=3, with_target=3,
                      hit=["x"], gaps=[0.0, 0.02], times=[5.0])
        self.assertAlmostEqual(a["gap"], 5.0)
        self.assertEqual(a["budget"], "10 s")
        self.assertEqual(b["budget"], "none (runs to completion)")
        self.assertEqual([r["id"] for r in table.rank([a, b])], ["b", "a"])  # same hits: smaller gap first
        self.assertEqual(table.fmt_gap(0), "0%")
        self.assertEqual(table.fmt_gap(0.0004), "< 0.001%")
        self.assertEqual(table.fmt_time(0), "< 0.001")
        self.assertEqual(len(table.markdown([a], lambda r: r["id"])[2].split("|")), len(table.HEAD) + 2)

    def _check(self, rows):
        self.assertTrue(rows)
        for r in rows:
            self.assertTrue(KEYS <= r.keys(), KEYS - r.keys())
            self.assertGreaterEqual(r["gap"], 0)
            if r["hits"] == r["attempted"]:
                self.assertEqual(r["gap"], 0)

    def test_problems_share_the_columns(self):
        idx = mc_index()
        subs = [mc_lb.load_submission(f, idx, {}) for f in sorted((mc_lb.PROBLEM_DIR / "submissions").iterdir())
                if "greedy" in f.name or "exact" in f.name]
        mc_lb.update_records(subs, idx)
        rows = mc_lb.summarize(subs, idx, "planted")
        self._check(rows)
        idx = labs_index()
        subs = [labs_lb.load_submission(f, idx) for f in sorted((labs_lb.PROBLEM_DIR / "submissions").iterdir())]
        labs_lb.update_records(subs, idx)
        self._check(labs_lb.summarize(subs, idx, "skew"))


if __name__ == "__main__":
    unittest.main()
