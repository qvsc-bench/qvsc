"""Scaling curves of K-SAT (qvsc/ksat/curves.py) and Market Split (qvsc/marketsplit/curves.py), and the floor of
classical times (qvsc/scaling.py)."""

import csv
import gzip
import math
import tempfile
import unittest
from pathlib import Path

from qvsc import scaling as sc
from qvsc.ksat import curves as kc
from qvsc.marketsplit import curves as msc
from qvsc.marketsplit.leaderboard import Entry


class FloorTest(unittest.TestCase):
    def test_classical_floor(self):
        insts = [sc.Instance(n=n, runs=(t,)) for n, t in ((3, 0.002), (4, 0.05), (5, math.inf))]
        self.assertAlmostEqual(sc.overhead(insts), 0.002)
        self.assertAlmostEqual(sc.classical_floor(insts), 0.02)            # 10 x the start-up cost
        self.assertEqual(sc.classical_floor([sc.Instance(n=3, runs=(0.0,))]), sc.FLOOR_S)
        self.assertEqual(sc.classical_floor([]), sc.FLOOR_S)

    def test_floor_window_restarts_after_a_dip(self):
        insts = [sc.Instance(n=n, value=v) for n, v in ((1, 0.5), (2, 0.001), (3, 0.2), (4, 0.4))]
        self.assertEqual(sc.floor_window(insts, 0.1), (3, 10 ** 6))
        self.assertIsNone(sc.floor_window(insts, 1.0))


class KsatTest(unittest.TestCase):
    def test_hardware_files_pooled_per_instance_and_depth(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "runs.csv.gz"
            with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["device", "name", "n", "p", "shots_label", "shots", "mean_ratio", "optimal_shots"])
                w.writerow(["D", "a", 6, 1, "40", 40, 0.9, 10])
                w.writerow(["D", "a", 6, 1, "100", 100, 0.9, 20])
                w.writerow(["D", "a", 6, 2, "40", 40, 0.9, 5])
                w.writerow(["E", "b", 7, 1, "40", 40, 0.9, 0])
            got = kc.hardware_instances(path)
        self.assertEqual({k: [(i.n, i.hits, i.shots) for i in v] for k, v in got.items()},
                         {("D", 1): [(6, 30, 140)], ("D", 2): [(6, 5, 40)], ("E", 1): [(7, 0, 40)]})

    def test_ideal_window_closes_before_the_first_size_not_reproduced(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ideal.csv"
            rows = [("x6", 6, 1, 0.9662, 0.966211, 0.5), ("x7", 7, 1, 0.95, 0.95003, 0.4),
                    ("x8", 8, 1, 0.94, 0.9442, 0.3), ("x9", 9, 1, 0.93, 0.92, 0.2), ("x6", 6, 2, 0.98, 0.98, 0.7)]
            with open(path, "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["name", "n", "p", "ratio_published", "ratio_qvsc", "p_optimal_qvsc"])
                w.writerows(rows)
            insts, off = kc.ideal_instances(path)
        self.assertEqual(off, {1: 8, 2: None})
        self.assertEqual([i.n for i in insts[1]], [6, 7, 8, 9])
        self.assertAlmostEqual(insts[1][0].value, sc.s99_p(0.5))

    @unittest.skipUnless((kc.BASE / "runs.csv.gz").exists(), "Pelofske data not in the repository")
    def test_repository_curves(self):
        cs = {c["id"]: c for c in kc.curves()}
        for c in cs.values():
            self.assertEqual(c["family"], kc.FAMILY)
        ideal = cs["pelofske2023:ideal-p1"]
        self.assertEqual((ideal["kind"], ideal["fit_to"]), (sc.EXACT, 20))          # n = 21, 22 not reproduced
        self.assertEqual(ideal["fits"]["all"]["n_max"], 20)
        hw = [c for c in cs.values() if c["paradigm"] == "quantum" and c["fits"]["all"]]
        self.assertTrue(hw)
        for c in hw:                                     # the noiseless fit covers the same sizes as the hardware's
            self.assertIsNotNone(c["noiseless_same_n"])
            f = c["fits"]["all"]
            self.assertGreaterEqual(f["points"], sc.MIN_POINTS)
            self.assertEqual(c["closed_at"], f["n_max"] + 1)
        ex = cs[kc.EXHAUSTIVE]
        self.assertGreaterEqual(ex["floor"], sc.FLOOR_S)
        self.assertEqual(len(kc.table_markdown(list(cs.values()))), len(cs) + 2)


def ms_index(spec):
    """spec: {(family, generator, m): count} -> an index of instances named f-g-m-k."""
    idx = {}
    for (fam, gen, m), k in spec.items():
        for j in range(k):
            idx[f"{fam}-{gen}-{m}-{j}"] = dict(family=fam, generator=gen, m=m)
    return idx


def entry(times, attempted=None, meta=None):
    """times: {name: seconds or None (attempted, not solved)}."""
    e = Entry("x", dict(method="m", paradigm="classical", **(meta or {})))
    for n, t in times.items():
        e.reported[n] = t is not None
        if t is not None:
            e.tts[n] = t
    return e


class MarketSplitTest(unittest.TestCase):
    def setUp(self):
        self.idx = ms_index({("qoblib", "random", m): 3 for m in range(3, 8)} | {("hidden", "planted", 10): 3})

    def names(self, m, fam="qoblib"):
        return [n for n, r in self.idx.items() if r["m"] == m and r["family"] == fam]

    def test_complete_sizes_only(self):
        t = {n: 0.1 * 4 ** (self.idx[n]["m"] - 3) for n in self.idx if self.idx[n]["family"] == "qoblib"}
        del t[self.names(6)[0]]                              # m = 6 not complete: the curve stops at m = 5
        insts, why = msc.instances(entry(t), self.idx, "qoblib/random")
        self.assertIsNone(why)
        self.assertEqual(sorted({i.n for i in insts}), [3, 4, 5])
        _, why = msc.instances(entry(t), self.idx, "hidden")
        self.assertEqual(why, "not run on this family")

    def test_reasons(self):
        part = {self.names(3)[0]: 1.0}
        self.assertEqual(msc.instances(entry(part), self.idx, "qoblib/random")[1],
                         "attempted 1 of the 3 instances at m = 3")
        none = {n: None for n in self.names(3) + self.names(4)}
        self.assertEqual(msc.instances(entry(none), self.idx, "qoblib/random")[1], "no instance solved")
        one = {n: 1.0 for n in self.names(3)}
        self.assertEqual(msc.instances(entry(one), self.idx, "qoblib/random")[1], "one complete m only (m = 3)")
        e = entry({n: 1.0 for n in self.names(3)})
        e.reported[self.names(3)[0]] = True
        del e.tts[self.names(3)[0]]
        self.assertEqual(msc.instances(e, self.idx, "qoblib/random")[1], "solved without a reported time at m = 3")

    def test_curve_fit_floor_and_resolution(self):
        t = {n: 1.0 * 3.0 ** (self.idx[n]["m"] - 3) for n in self.idx if self.idx[n]["family"] == "qoblib"}
        t[self.names(3)[0]] = 0.001                            # start-up cost of the row: floor 10 ms
        t |= {n: None for n in self.names(10, "hidden")}
        data = msc.curves([entry(t)], self.idx)
        c, = data["curves"]
        self.assertAlmostEqual(c["floor"], sc.FLOOR_S)
        self.assertEqual((c["fit_from"], c["fits"]["all"]["n_min"], c["fits"]["all"]["n_max"]), (3, 3, 7))
        self.assertAlmostEqual(c["fits"]["all"]["b"], 3.0)
        self.assertEqual(data["left_out"][0]["reason"], "no instance solved")
        whole = msc.curves([entry({n: float(round(v)) for n, v in t.items() if v is not None},
                                  meta={"time_resolution": 1})], self.idx)["curves"][0]
        self.assertEqual(whole["floor"], 10.0)                  # 10 x the 1 s resolution
        self.assertIsNone(whole["fits"]["all"])                 # only m = 6, 7 above it
        self.assertIn("fewer than 5 values of m", msc.fit_cell(whole))
        self.assertEqual(msc.seconds(0, 1), "< 1 s")
        self.assertEqual(msc.seconds(1234.5), "1,234 s")
        self.assertEqual(msc.seconds(0.0525), "52.5 ms")

    def test_unsolved_half_stops_the_curve(self):
        t = {}
        for n in self.idx:
            m = self.idx[n]["m"]
            if self.idx[n]["family"] == "qoblib":
                t[n] = 1.0 * 2 ** m if m < 6 or n == self.names(m)[0] else None
        c, = msc.curves([entry(t)], self.idx)["curves"]
        self.assertEqual(c["closed_at"], 6)
        self.assertIsNone(c["fits"]["all"])


if __name__ == "__main__":
    unittest.main()
