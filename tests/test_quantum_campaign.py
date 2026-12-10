"""Tests of the simulated quantum rows: angle conventions, sampling, submission folders (needs numpy)."""

import gzip
import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

try:
    import numpy as np
except ImportError:          # the rest of QvsC has no dependencies
    np = None

if np is not None:
    from qvsc.quantum import campaign
    from qvsc.quantum.assemble import assemble, shots_99
    from qvsc.quantum.problems import cut_diagonal
    from qvsc.quantum.statevector import probabilities, qaoa_state
from qvsc.maxcut.graph import make_graph

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(np is None, "numpy not installed")
class AngleConventionTest(unittest.TestCase):
    def test_wurtz_lykov_p1_on_the_cube(self):
        # the cube graph Q3 is 3-regular without triangles: the p = 1 ratio of Wurtz & Lykov holds exactly there
        # (up to the 10 published digits of the angles)
        edges = [(u, u ^ (1 << b), 1) for u in range(8) for b in range(3) if u < u ^ (1 << b)]
        cut = cut_diagonal(make_graph(8, edges)).astype(float)
        g, b = campaign.WL3[1]
        p = probabilities(qaoa_state(-cut, [x / 2 for x in g], [-x for x in b]))
        self.assertAlmostEqual(float(p @ cut) / 12, 0.6924500474, places=6)

    def test_sk_angles_two_forms(self):
        # H = sum w Z Z / sqrt(n) with angles (gamma, -beta) is the circuit of cost -cut with 2 gamma / sqrt(n)
        n = 8
        rng = np.random.default_rng(3)
        edges = [(i, j, int(rng.choice([-1, 1]))) for i in range(n) for j in range(i + 1, n)]
        cut = cut_diagonal(make_graph(n, edges)).astype(float)
        h = (sum(w for _, _, w in edges) - 2 * cut) / math.sqrt(n)
        g, b = campaign.SK[10]
        p1 = probabilities(qaoa_state(h, g, [-x for x in b]))
        p2 = probabilities(qaoa_state(-cut, [x * 2 / math.sqrt(n) for x in g], [-x for x in b]))
        self.assertTrue(np.allclose(p1, p2, atol=1e-12))

    def test_sk_p1_energy_on_sk_n20(self):
        task = next(campaign.maxcut_tasks(["sk-n20-s1"]))
        g, b, _ = campaign.angles_maxcut(task, 1)
        cut = -task.cost
        p = probabilities(qaoa_state(task.cost, g, b))
        from qvsc.maxcut.graph import read_maxcut
        from qvsc.maxcut.registry import instance_path, load_index
        w = sum(x for _, _, x in read_maxcut(instance_path(load_index()["sk-n20-s1"])).edges)
        e_h = (w - 2 * float(p @ cut)) / math.sqrt(task.n)
        # QOKit's p = 1 value of E[H] / n in the infinite-size limit is -0.3033; one n = 20 instance is close
        self.assertAlmostEqual(e_h / task.n, -0.3048, places=3)

    def test_labs_reproduces_published_probability(self):
        task = next(campaign.labs_tasks(["labs-12"]))
        g, b, info = campaign.angles_labs(12, 12)
        p = probabilities(qaoa_state(task.cost, g, b))
        self.assertAlmostEqual(float(p[task.at_target].sum()) / info["p_target_published"], 1, places=7)

    def test_no_randcspbench(self):
        with self.assertRaises(ValueError):
            next(campaign.ksat_tasks(Path("data/ksat"), "randcspbench"))
        for m in campaign.METHODS.values():
            self.assertNotEqual(m.instances, "randcspbench")


@unittest.skipIf(np is None, "numpy not installed")
class SamplingTest(unittest.TestCase):
    def toy(self, ok=None):
        # 2 qubits; value = index, better = max, target = 3
        idx = np.arange(4)
        return campaign.Task("mis", "toy", 2, -idx.astype(float), idx, idx == 3, "max", ok=ok)

    def test_run_record(self):
        r = campaign.run_record(self.toy(), np.array([1, 2, 3, 0, 3]), 1)
        self.assertEqual((r["best"], r["value"], r["shots_at_target"], r["first_at_target"]), (3, 3, 2, 3))
        ok = np.array([True, True, False, False])
        r = campaign.run_record(self.toy(ok), np.array([2, 3, 1]), 2)     # only states 0 and 1 count
        self.assertEqual((r["best"], r["value"]), (1, 1))
        r = campaign.run_record(self.toy(ok), np.array([2, 3]), 3)
        self.assertIsNone(r["best"])

    def test_runs_are_reproducible(self):
        task = next(campaign.labs_tasks(["labs-10"]))
        g, b, info = campaign.angles_labs(10, 1)
        r1, r2 = campaign.simulate(task, g, b, info), campaign.simulate(task, g, b, info)
        self.assertEqual(r1["runs"], r2["runs"])
        self.assertEqual(len(r1["runs"]), campaign.RUNS)
        hits = sum(x["shots_at_target"] for x in r1["runs"])
        n = campaign.RUNS * campaign.SHOTS
        self.assertLess(abs(hits / n - r1["p_target"]), 4 * math.sqrt(r1["p_target"] / n))

    def test_shots_99(self):
        self.assertAlmostEqual(shots_99(0.5), math.log(0.01) / math.log(0.5))
        self.assertIsNone(shots_99(0.0))
        self.assertEqual(shots_99(1.0), 1.0)


@unittest.skipIf(np is None, "numpy not installed")
class AssembleTest(unittest.TestCase):
    """The submission folders that assemble writes pass the checks of the track's leaderboard."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.raw = self.tmp / "raw"
        self.raw.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _raw(self, key, tasks):
        m = campaign.METHODS[key]
        with open(self.raw / f"{key}.jsonl", "w", encoding="utf-8") as fh:
            for task in tasks:
                g, b, info = campaign.angles_for(m, task, {})
                rec = campaign.simulate(task, g, b, info)
                rec.update(method=key, cpu="test CPU")
                fh.write(json.dumps(rec) + "\n")
        assemble(self.raw, "2026-12-10", "", root=self.tmp)
        return next((self.tmp / "problems" / m.track / "submissions").iterdir()), rec

    def test_maxcut(self):
        from qvsc.maxcut import leaderboard
        from qvsc.maxcut.registry import load_index
        folder, rec = self._raw("maxcut-hh-lr10", campaign.maxcut_tasks(["heavyhex-d3-pm1-s1"]))
        s = leaderboard.load_submission(folder, load_index(), {})
        self.assertEqual(s.errors, [])
        self.assertEqual(s.meta["quantum"]["platform"], "simulator")
        self.assertEqual(sorted(x["cut"] for x in s.runs["heavyhex-d3-pm1-s1"]),
                         sorted(r["value"] for r in rec["runs"]))

    def test_labs(self):
        from qvsc.labs import leaderboard
        from qvsc.labs.registry import load_index
        folder, rec = self._raw("labs-p1", campaign.labs_tasks(["labs-11"]))
        s = leaderboard.load_submission(folder, load_index())
        self.assertEqual(s.errors, [])
        self.assertEqual(s.energies["labs-11"], min(r["value"] for r in rec["runs"]))
        self.assertEqual(len(s.runs["labs-11"]), campaign.RUNS)

    def test_marketsplit_runs(self):
        from qvsc.marketsplit import leaderboard
        from qvsc.marketsplit.registry import load_index
        folder, rec = self._raw("marketsplit-lr10", campaign.marketsplit_tasks(["ms_03_050_002"]))
        # replace run 1 by a known solution: the best run must then be at the target, 1 run of 10
        sol = ROOT / "problems/marketsplit/submissions/2026-12-04_sa-qubo_qvsc-baselines/solutions/ms_03_050_002.sol"
        shutil.copy(sol, folder / "solutions" / "ms_03_050_002" / "run-1.sol")
        e = leaderboard.load_submission(folder, load_index())
        self.assertEqual(e.errors, [])
        self.assertTrue(e.at_target("ms_03_050_002"))
        self.assertEqual(e.runs["ms_03_050_002"], (1, campaign.RUNS))


class KsatBulkTest(unittest.TestCase):
    def test_runs_in_bulk_file(self):
        from qvsc.ksat.leaderboard import read_bulk
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "solutions.txt.gz"
            with gzip.open(p, "wt", encoding="ascii") as fh:
                fh.write("# comment\na 0101\nb 2 0110\n")
            self.assertEqual(list(read_bulk(p)), [("a", None, "0101"), ("b", 2, "0110")])
            with gzip.open(p, "wt", encoding="ascii") as fh:
                fh.write("b 0 0110\n")
            with self.assertRaises(ValueError):
                list(read_bulk(p))


if __name__ == "__main__":
    unittest.main()
