import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

from qvsc.mis.graph import Graph, write_metis
from qvsc.mis.leaderboard import Submission, bound_conflicts, certification_summary, update_records

ROOT = Path(__file__).resolve().parents[1]


def load_runner():
    spec = importlib.util.spec_from_file_location("run_kamis", ROOT / "problems/mis/kamis/run_kamis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def row(best, ub, status, bound_source=()):
    return dict(best_known=best, upper_bound=ub, status=status, bound_source=list(bound_source),
                record_source="x", tracks=["all"])


class MetisTest(unittest.TestCase):
    def test_sorted_one_based_adjacency(self):
        g = Graph(4, [(0, 2), (0, 1), (2, 3)])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.graph"
            write_metis(g, p)
            self.assertEqual(p.read_text().splitlines(), ["4 3", "2 3", "1", "1 4", "3"])

    def test_isolated_vertex_gives_empty_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.graph"
            write_metis(Graph(2, []), p)
            self.assertEqual(p.read_text(), "2 0\n\n\n")


class BoundSourceTest(unittest.TestCase):
    def exact(self, sid, ubs):
        s = Submission(sid, {"date": "2026-12-03", "exact": True})
        s.times = {n: {"instance": n, "upper_bound": str(u)} for n, u in ubs.items()}
        return s

    def test_confirmation_is_appended_once(self):
        idx = {"a": row(5, 5, "optimal", ["qoblib"])}
        s = self.exact("2026-12-03_kamis-branch-reduce_t", {"a": 5})
        update_records([s], idx)
        update_records([s], idx)
        self.assertEqual(idx["a"]["bound_source"], ["qoblib", "2026-12-03_kamis-branch-reduce_t"])

    def test_tighter_bound_replaces_and_proves(self):
        idx = {"a": row(5, 9, "best-known", ["2026-11-25_cpsat_t"])}
        update_records([self.exact("2026-12-03_kamis-branch-reduce_t", {"a": 5})], idx)
        self.assertEqual((idx["a"]["upper_bound"], idx["a"]["status"]), (5, "optimal"))
        self.assertEqual(idx["a"]["bound_source"], ["2026-12-03_kamis-branch-reduce_t"])
        cs = certification_summary(idx)
        self.assertEqual(cs["by_source"], {"kamis-branch-reduce": 1})

    def test_bound_below_verified_solution_is_a_conflict(self):
        idx = {"a": row(6, None, "best-known")}
        self.assertTrue(bound_conflicts([self.exact("s_x_y", {"a": 5})], idx))


class MergeTest(unittest.TestCase):
    def test_optimal_run_wins_then_larger_set(self):
        rank = load_runner()._rank
        opt = dict(status="optimal", reported_size="5", time_to_best_s="9")
        big = dict(status="timeout", reported_size="6", time_to_best_s="")
        small = dict(status="timeout", reported_size="4", time_to_best_s="")
        self.assertEqual(sorted([small, big, opt], key=rank), [opt, big, small])

    def test_merge_picks_best_run_per_instance(self):
        mod = load_runner()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for name, status, size, ub in [("n", "timeout", 2, ""), ("dn", "optimal", 3, 3)]:
                f = d / name
                (f / "solutions").mkdir(parents=True)
                (f / "submission.toml").write_text('[submission]\nhardware = "CPU %s, 1 thread"\n' % name)
                with open(f / "results.csv", "w", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=mod.FIELDS)
                    w.writeheader()
                    w.writerow(dict(instance="karate", reported_size=size, status=status, upper_bound=ub,
                                    time_to_best_s="1" if ub else ""))
                (f / "solutions" / "karate.sol").write_text(name)
            mod.merge([d / "n", d / "dn"], d / "out")
            self.assertEqual((d / "out/solutions/karate.sol").read_text(), "dn")
            self.assertIn('hardware = "CPU dn, 1 thread"', (d / "out/submission.toml").read_text())
            res = list(csv.DictReader(open(d / "out/results.csv")))
            self.assertEqual(res[0]["cpu"], "CPU dn")


if __name__ == "__main__":
    unittest.main()
