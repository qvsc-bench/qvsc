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
        q = {k: "x" for k in protocol.QUANTUM} | {"parameter_training": "none", "platform": "hardware"}
        self.assertEqual(protocol.check_meta({**META, "paradigm": "hybrid", "quantum": q})[0], [])

    def test_quantum_platform(self):
        q = {k: "x" for k in protocol.QUANTUM} | {"parameter_training": "none"}
        err, _ = protocol.check_meta({**META, "paradigm": "quantum", "quantum": q})
        self.assertTrue(any("platform must be one of" in e for e in err))
        del q["platform"]
        err, _ = protocol.check_meta({**META, "paradigm": "quantum", "quantum": q})
        self.assertTrue(any("missing field 'platform'" in e for e in err))
        sim = {**META, "paradigm": "quantum", "quantum": {**q, "platform": "simulator"}}
        self.assertEqual(protocol.check_meta(sim)[0], [])
        self.assertTrue(protocol.is_simulator(sim))
        self.assertEqual(protocol.paradigm_label(sim), "quantum (simulator)")
        self.assertEqual(protocol.paradigm_label({**sim, "quantum": {**q, "platform": "hardware"}}), "quantum")
        # a classical row never has a platform, whatever its meta says
        self.assertIsNone(protocol.platform({**sim, "paradigm": "classical"}))
        self.assertEqual(protocol.paradigm_label({**sim, "paradigm": "classical"}), "classical")

    def test_environment_cpu_or_gpu(self):
        gpu_only = {**META, "environment": {"gpu": "NVIDIA H100", "threads": 1}}
        self.assertEqual(protocol.check_meta(gpu_only)[0], [])
        err, _ = protocol.check_meta({**META, "environment": {"threads": 1}})
        self.assertTrue(any("'cpu' or 'gpu'" in e for e in err))

    def test_sampler_run_s(self):
        self.assertEqual(protocol.check_meta({**META, "sampler_run_s": 0.5})[0], [])
        self.assertTrue(protocol.check_meta({**META, "sampler_run_s": 0})[0])
        self.assertTrue(protocol.check_meta({**META, "sampler_run_s": "1 s"})[0])

    def test_rerun_only_for_maintainers(self):
        self.assertTrue(protocol.check_meta({**META, "rerun_by_qvsc": True})[0])
        ok = {**META, "rerun_by_qvsc": True, "authors": ["QvsC maintainers"], "tuning": "none",
              "tuning_budget": "none", "parameters": "defaults"}
        self.assertEqual(protocol.check_meta(ok)[0], [])
        self.assertEqual(protocol.source(ok), "verified, re-run")
        self.assertEqual(protocol.source(META), "verified")

    def test_tuning_fields(self):
        tun = {"tuning": "literature", "tuning_budget": "none", "parameters": "population 100"}
        self.assertEqual(protocol.check_meta({**META, **tun})[0], [])
        mine = {**META, "authors": ["QvsC maintainers"]}
        err = protocol.check_meta(mine)[0]
        self.assertEqual(sum("BASELINES.md" in e for e in err), 3)        # required on QvsC's own runs
        self.assertEqual(protocol.check_meta({**mine, **tun})[0], [])
        self.assertTrue(protocol.check_meta({**META, "tuning": "none"})[0])  # partial: the others are missing
        self.assertTrue(protocol.check_meta({**META, **tun, "tuning": "grid"})[0])
        self.assertTrue(protocol.check_meta({**META, **tun, "parameters": ""})[0])
        self.assertTrue(protocol.check_meta({**META, **tun, "tuning": "tuned"})[0])       # budget 'none'
        self.assertTrue(protocol.check_meta({**META, **tun, "tuning_budget": "2 CPU h"})[0])  # not tuned
        ok = {**META, **tun, "tuning": "tuned", "tuning_budget": "grid of 12 settings on 6 instances, 2 CPU h"}
        self.assertEqual(protocol.check_meta(ok)[0], [])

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
            (sol / "b" / "run-1.sol").write_text("1\n")
            with gzip.open(sol / "b" / "run-2.sol.gz", "wt") as fh:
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
            (f / "solutions" / name / "run-1.sol").write_text("1\n")
            (f / "solutions" / name / "run-2.sol").write_text("1\n10\n")   # vertices 1 and 10 are not adjacent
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
        self.assertEqual(table.tts99(2.0, 1.0), 2.0)

    def test_tts99_only_for_samplers(self):
        runs = {"x": [(True, 0.1), (False, None)], "y": [(True, 0.1), (True, 0.2)], "z": [(False, None)] * 2}
        kw = dict(id="r", attempted=["x", "y", "z"], total=3, with_target=3, hit=["x", "y"], gaps=[0, 0, 0.1],
                  times=[0.1, 0.15], runs=runs)
        plain = table.row(meta={"method": "M", "time_limit_s": 10}, **kw)
        self.assertIsNone(plain["robust"]["tts99"])
        self.assertEqual(len(table.common_specific([plain])[0]["head"]), 7)   # no TTS99 column
        s = table.row(meta={"method": "S", "time_limit_s": 10, "sampler_run_s": 1.0}, **kw)
        # per instance: x p = 1/2 -> 6.64 s, y p = 1 -> 1 s, z p = 0 -> infinite; median 6.64 s
        self.assertAlmostEqual(s["robust"]["tts99"], table.tts99(1.0, 0.5))
        spec = table.common_specific([plain, s])[0]
        self.assertEqual(spec["head"][-1], "TTS99, median (s)")
        self.assertEqual([c[-1] for c in spec["rows"]], ["–", "6.64"])

    def test_iqr_stays_within_the_observed_times(self):
        runs = {"x": [(True, 0.001), (True, 0.01)]}
        r = table.row(id="r", meta={"method": "M"}, attempted=["x"], total=1, with_target=1, hit=["x"],
                      gaps=[0], times=[0.0055], runs=runs)
        lo, hi = r["robust"]["time_iqr"]
        self.assertGreaterEqual(lo, 0.001)
        self.assertLessEqual(hi, 0.01)


class QuantumProtocolFile(unittest.TestCase):
    FULL = dict(platform="hardware", device="d", shots_per_run="1", schedule="s", error_mitigation="none",
                parameter_training="none", classical_preprocessing="none", classical_postprocessing="none",
                source="paper")

    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "quantum_protocol.toml"
            f.write_text(text, encoding="utf-8")
            return protocol.load_quantum_protocol(f)

    def toml(self, key, **over):
        q = {**self.FULL, **over}
        return f'["{key}"]\n' + "".join(f'{k} = "{v}"\n' for k, v in q.items() if v is not None)

    def test_complete_table_loads(self):
        qp, err = self.load(self.toml("lit/a"))
        self.assertEqual(err, [])
        self.assertEqual(qp["lit/a"]["source"], "paper")

    def test_missing_unknown_and_bad_training(self):
        _, err = self.load(self.toml("lit/a", source=None, parameter_training="tuned", colour="red"))
        text = " ".join(err)
        self.assertIn("missing fields ['source']", text)
        self.assertIn("unknown fields ['colour']", text)
        self.assertIn("parameter_training must start", text)
        _, err = self.load(self.toml("lit/a", platform="QPU"))
        self.assertIn("platform must be one of", " ".join(err))

    def test_match(self):
        rows = {"lit/a": {"paradigm": "quantum"}, "lit/b": {"paradigm": "classical"}}
        self.assertEqual(protocol.match_quantum_protocol({"lit/a": {}}, rows), [])
        self.assertIn("names no published row", protocol.match_quantum_protocol({"lit/a": {}, "x": {}}, rows)[0])
        self.assertIn("has no protocol fields", protocol.match_quantum_protocol({}, rows)[0])

    def test_rows_show_source(self):
        meta = protocol.attach_quantum_protocol({"paradigm": "hybrid", "hardware": "h"}, dict(self.FULL))
        row = protocol.quantum_protocol_rows([("m", meta)])[0]
        self.assertEqual(row[1:3], ["hardware", "d"])
        self.assertEqual(row[-1], "paper")
        self.assertEqual(len(row), len(protocol.quantum_protocol_table([("m", meta)])[0]["head"]))
        sub = protocol.quantum_protocol_rows([("m", {"paradigm": "quantum", "quantum": {"device": "q"}})])[0]
        self.assertEqual(sub[-1], "submission.toml")

    def test_repository_files_are_complete(self):
        root = Path(__file__).resolve().parents[1] / "problems"
        for track in ("mis", "ksat", "marketsplit"):
            qp, err = protocol.load_quantum_protocol(root / track / "reference" / "quantum_protocol.toml")
            self.assertEqual(err, [], track)
            self.assertTrue(qp, track)
            self.assertTrue(all(q["platform"] in protocol.PLATFORMS for q in qp.values()), track)


if __name__ == "__main__":
    unittest.main()
