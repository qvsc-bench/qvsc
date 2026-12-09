"""Evaluation protocol: submission.toml fields, runs per instance, best of R, intervals."""

import gzip
import statistics
import tempfile
import tomllib
import unittest
from pathlib import Path

from qvsc import protocol, table
from qvsc.mis import leaderboard as mis_lb
from qvsc.mis.registry import load_index as mis_index

ROOT = Path(__file__).resolve().parents[1]

META = {"method": "M", "authors": ["A"], "paradigm": "classical", "date": "2026-12-09", "hardware": "cpu",
        "time_limit_s": 10, "runs_per_instance": 10, "deterministic": False, "code": "https://x",
        "environment": {"cpu": "x", "threads": 1}}


class TestMeta(unittest.TestCase):
    def test_complete_meta_is_valid(self):
        self.assertEqual(protocol.check_meta(META), ([], []))

    def test_missing_fields(self):
        err, _ = protocol.check_meta({k: v for k, v in META.items() if k not in ("runs_per_instance", "environment")})
        self.assertTrue(any("runs_per_instance" in e for e in err))
        self.assertTrue(any("environment" in e for e in err))

    def test_deterministic_has_one_run(self):
        err, _ = protocol.check_meta({**META, "deterministic": True})
        self.assertTrue(any("deterministic" in e for e in err))

    def test_few_runs_is_a_warning(self):
        err, warn = protocol.check_meta({**META, "runs_per_instance": 3})
        self.assertEqual(err, [])
        self.assertEqual(len(warn), 1)

    def test_quantum_needs_its_table(self):
        err, _ = protocol.check_meta({**META, "paradigm": "quantum"})
        self.assertTrue(any("submission.quantum" in e for e in err))
        q = {k: "x" for k in protocol.QUANTUM} | {"parameter_training": "none"}
        self.assertEqual(protocol.check_meta({**META, "paradigm": "hybrid", "quantum": q})[0], [])

    def test_rerun_only_for_maintainers(self):
        self.assertTrue(protocol.check_meta({**META, "rerun_by_qvsc": True})[0])
        ok = {**META, "rerun_by_qvsc": True, "authors": ["QvsC maintainers"]}
        self.assertEqual(protocol.check_meta(ok)[0], [])
        self.assertEqual(protocol.source(ok), "verified, re-run")
        self.assertEqual(protocol.source(META), "verified")

    def test_every_submission_in_the_repository_is_valid(self):
        for p in sorted(ROOT.glob("problems/*/submissions/*/submission.toml")):
            meta = tomllib.loads(p.read_text(encoding="utf-8"))["submission"]
            self.assertEqual(protocol.check_meta(meta)[0], [], p)


class TestRuns(unittest.TestCase):
    def test_solution_layout(self):
        with tempfile.TemporaryDirectory() as d:
            sol = Path(d) / "solutions"
            (sol / "b").mkdir(parents=True)
            (sol / "a.sol").write_text("1\n")
            (sol / "b" / "seed-1.sol").write_text("1\n")
            with gzip.open(sol / "b" / "seed-2.sol.gz", "wt") as fh:
                fh.write("2\n")
            files = protocol.solution_files(Path(d))
            self.assertEqual(set(files), {"a", "b"})
            self.assertEqual(set(files["a"]), {None})
            self.assertEqual(set(files["b"]), {1, 2})

    def test_runs_label(self):
        self.assertEqual(protocol.runs_label({"deterministic": True}, [1]), "1 (deterministic)")
        self.assertEqual(protocol.runs_label({}, [10, 10]), "10")
        self.assertEqual(protocol.runs_label({}, [4, 16]), "4–16")

    def test_best_of_r_and_robustness(self):
        runs = {"x": [(True, 1.0), (False, None), (False, None)],   # p = 1/3: best run at target, median run not
                "y": [(True, 2.0), (True, 4.0), (False, None)]}     # p = 2/3
        r = table.row(id="r", meta={"method": "M", "time_limit_s": 10}, attempted=["x", "y"], total=2,
                      with_target=2, hit=["x", "y"], gaps=[0, 0], times=[1.0, 3.0], runs=runs)
        self.assertEqual(r["hits"], 2)
        self.assertEqual(r["runs"], "3")
        self.assertEqual(r["budget"], "10 s per run")
        self.assertEqual(r["robust"]["median_run_hits"], 1)
        self.assertEqual(r["robust"]["all_runs_hits"], 0)
        self.assertAlmostEqual(r["robust"]["mean_p"], 0.5)
        self.assertEqual([s["title"] for s in table.common_specific([r])], ["Robustness over the runs"])

    def test_mis_seed_folders(self):
        """A MIS submission with two runs of one instance: best of the two counts, both are verified."""
        idx = mis_index()
        name = "karate"
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "2026-12-09_test_x"
            (f / "solutions" / name).mkdir(parents=True)
            (f / "submission.toml").write_text(
                '[submission]\nmethod = "T"\nauthors = ["A"]\nparadigm = "classical"\ndate = "2026-12-09"\n'
                'hardware = "cpu"\ntime_limit_s = 1\nruns_per_instance = 2\ndeterministic = false\n'
                'code = "https://x"\n[submission.environment]\ncpu = "x"\nthreads = 1\n')
            (f / "solutions" / name / "seed-1.sol").write_text("1\n")
            (f / "solutions" / name / "seed-2.sol").write_text("1\n10\n")   # vertices 1 and 10 are not adjacent
            (f / "results.csv").write_text("instance,reported_size,time_to_best_s,total_time_s,seed,upper_bound\n"
                                           f"{name},1,0.1,1,1,\n{name},2,0.2,1,2,\n")
            s = mis_lb.load_submission(f, idx, {})
            self.assertEqual(s.errors, [])
            self.assertEqual(s.sizes[name], 2)
            self.assertEqual(sorted(r["size"] for r in s.runs[name]), [1, 2])


class TestIntervals(unittest.TestCase):
    def test_bootstrap_is_reproducible_and_brackets_the_estimate(self):
        v = [i / 100 for i in range(100)]
        a = table.bootstrap_ci(v, statistics.fmean)
        self.assertEqual(a, table.bootstrap_ci(v, statistics.fmean))
        self.assertLess(a[0], statistics.fmean(v))
        self.assertGreater(a[1], statistics.fmean(v))
        self.assertIsNone(table.bootstrap_ci([1.0], statistics.fmean))

    def test_large_sample_limit(self):
        v = [float(i % 97) for i in range(5000)]
        lo, hi = table.bootstrap_ci(v, statistics.median)
        self.assertLessEqual(lo, statistics.median(v))
        self.assertGreaterEqual(hi, statistics.median(v))

    def test_wilson(self):
        lo, hi = table.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)
        self.assertEqual(table.wilson(0, 0), None)

    def test_tts99(self):
        self.assertAlmostEqual(table.tts99(1.0, 0.5), 6.6439, places=3)
        self.assertIsNone(table.tts99(1.0, 0.0))


if __name__ == "__main__":
    unittest.main()
