"""Scaling curves of the MIS track (qvsc/mis/curves.py), on synthetic rows."""

import math
import tempfile
import unittest
from pathlib import Path

from qvsc import scaling as sc
from qvsc.mis import curves as mc
from qvsc.mis.leaderboard import Submission


def index(names_n, family="rydberg-udg", target=10):
    return {name: dict(family=family, n=n, best_known=target, status="optimal") for name, n in names_n}


class FamilyTest(unittest.TestCase):
    def test_families(self):
        idx = {**index([("ebadi22-L10-g61", 80), ("qredumis-L10-s1518", 80), ("juelich25-dugg-11", 11),
                        ("pelofske26-n128-d0.5", 128), ("aquila137-hp125", 137)]),
               **index([("evil-N60-p98-myc5x12", 60), ("evil-N60-p98-g136x6", 60)], family="evil"),
               **index([("frb30-15-1", 450)], family="qoblib")}
        got = {n: mc.family(n, idx) for n in idx}
        self.assertEqual(got, {"ebadi22-L10-g61": "kings-ebadi", "qredumis-L10-s1518": "kings-schuetz",
                               "juelich25-dugg-11": "dugg-rava", "pelofske26-n128-d0.5": "udg-pelofske",
                               "aquila137-hp125": None, "evil-N60-p98-myc5x12": "evil-myc5",
                               "evil-N60-p98-g136x6": None, "frb30-15-1": None})

    def test_hits_counts_only_the_target_size(self):
        self.assertEqual(mc._hits({"size_counts": "9:40;10:3;8:7"}, 10), 3)
        self.assertEqual(mc._hits({"size_counts": "9:40"}, 10), 0)
        self.assertEqual(mc._hits({"size_counts": ""}, 10), 0)


class CurvesTest(unittest.TestCase):
    def test_published_shots_and_zero_hit_bound(self):
        idx = index([(f"juelich25-dugg-{n}", n) for n in range(11, 31)])
        s = Submission("ref:literature/x", {"method": "QAA", "paradigm": "quantum",
                                            "quantum": {"platform": "hardware", "parameter_training": "none"}})
        for n in range(11, 31):
            s.extra[f"juelich25-dugg-{n}"] = {"shots": "1000", "size_counts": f"10:{round(1000 * 0.1 * 1.2 ** -(n - 11))};9:5"}
        c, = mc.curves([s], idx)
        self.assertEqual((c["family"], c["unit"], c["kind"], c["protocol"]), ("dugg-rava", mc.SHOTS, sc.SAMPLES,
                                                                            "fixed schedule"))
        f = c["fits"]["all"]
        self.assertEqual(f["n_min"], 11)
        self.assertEqual(c["closed_at"], f["n_max"] + 1)          # stops where fewer than 5 optimal shots
        self.assertAlmostEqual(c["binomial"]["all"]["b"], 1.2, delta=0.02)
        self.assertIsNone(c["bound"])
        for name in s.extra:                                        # no optimal shot anywhere: only a bound
            s.extra[name] = {"shots": "40000", "size_counts": "9:100"}
        c, = mc.curves([s], idx)
        self.assertIsNone(c["fits"]["all"])
        self.assertIsNone(c["binomial"]["all"])
        self.assertAlmostEqual(c["bound"], sc.s99_p(3 / 40000))
        self.assertGreater(c["bound"], 61000)

    def test_runs_floor_leaves_out_start_up_times(self):
        idx = index([(f"evil-N{n}-p98-myc5x{n // 5}", n) for n in range(60, 160, 10)], family="evil")
        s = Submission("arw", {"method": "Some local search", "paradigm": "classical", "runs_per_instance": 3})
        for name, r in idx.items():
            t = max(0.03, 1e-4 * 1.08 ** r["n"])                    # start-up 30 ms, then exponential growth
            s.runs[name] = [dict(seed=k, size=10, time=t * f, row={}) for k, f in ((1, 0.9), (2, 1.0), (3, 1.1))]
        c, = mc.curves([s], idx)
        self.assertEqual(c["unit"], mc.SECONDS)
        self.assertAlmostEqual(c["floor"], 0.3, places=6)          # 10 x the smallest median (0.027 s)
        f = c["fits"]["all"]
        self.assertEqual(c["fit_from"], f["n_min"])
        self.assertTrue(all(p["median"] >= 0.3 for p in c["points"] if f["n_min"] <= p["n"] <= f["n_max"]))
        self.assertAlmostEqual(f["b"], 1.08, places=6)
        for runs in s.runs.values():                                # every time flat: no fit
            for x in runs:
                x["time"] = 0.002
        c, = mc.curves([s], idx)
        self.assertIsNone(c["fits"]["all"])
        self.assertIn("every median under 20 ms", mc.fit_cell(c))   # 10 x the 2 ms start-up

    def test_missed_run_and_missing_time(self):
        idx = index([("evil-N60-p98-myc5x12", 60), ("evil-N80-p98-myc5x16", 80)], family="evil")
        s = Submission("x", {"method": "Some local search", "paradigm": "classical", "runs_per_instance": 2})
        s.runs["evil-N60-p98-myc5x12"] = [dict(seed=1, size=9, time=0.5, row={}), dict(seed=2, size=10, time=1.0, row={})]
        s.runs["evil-N80-p98-myc5x16"] = [dict(seed=1, size=10, time=None, row={})]
        got = mc.run_times(s, idx)["evil-myc5"]
        self.assertEqual([(i.n, i.runs) for i in got], [(60, (math.inf, 1.0))])   # N = 80: time unknown, left out

    def test_proof_times(self):
        idx = index([("evil-N60-p98-myc5x12", 60), ("evil-N80-p98-myc5x16", 80), ("evil-N100-p98-myc5x20", 100)],
                    family="evil")
        bnr = Submission("b", {"method": mc.EXACT_SOLVERS[0], "paradigm": "classical"})
        rows = {"evil-N60-p98-myc5x12": ("optimal", "0.5", 10), "evil-N80-p98-myc5x16": ("timeout", "3600", 10),
                "evil-N100-p98-myc5x20": ("optimal", "2.0", 10)}
        for name, (st, t, size) in rows.items():
            bnr.runs[name] = [dict(seed=1, size=size, time=None, row=dict(status=st, total_time_s=t))]
        got = {i.n: i.value for i in mc.proof_times(bnr, idx)["evil-myc5"]}
        self.assertEqual(got, {60: 0.5, 80: math.inf, 100: 2.0})
        cps = Submission("c", {"method": mc.EXACT_SOLVERS[1], "paradigm": "classical"})
        cps.runs["evil-N60-p98-myc5x12"] = [dict(seed=1, size=10, time=None, row=dict(upper_bound="10", total_time_s="0.2"))]
        cps.runs["evil-N80-p98-myc5x16"] = [dict(seed=1, size=10, time=None, row=dict(upper_bound="", total_time_s="30"))]
        got = {i.n: i.value for i in mc.proof_times(cps, idx)["evil-myc5"]}
        self.assertEqual(got, {60: 0.2, 80: math.inf})               # no matching bound = not proved

    def test_protocol_label(self):
        self.assertEqual(mc.protocol_label({"paradigm": "quantum", "quantum": {"parameter_training": "per-instance: x"}}),
                         "tuned per instance")
        self.assertEqual(mc.protocol_label({"paradigm": "hybrid", "quantum": {"parameter_training": "transferred"}}),
                         "fixed schedule")
        self.assertEqual(mc.protocol_label({"paradigm": "classical"}), "–")


class PublishedTest(unittest.TestCase):
    def test_repository_file_is_valid(self):
        pub, err = mc.load_published()
        self.assertEqual(err, [])
        self.assertEqual(set(pub), {"andrist-bnb", "andrist-sa"})
        rows = mc.published_table(pub)
        self.assertTrue(rows[0][2].startswith("1.0031 ("))

    def test_bad_entries(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.toml"
            f.write_text('[x]\nmethod = "m"\nfamily = "other"\nparadigm = "quantum"\nb = 5\ndecimals = 0\n')
            _, err = mc.load_published(f)
        self.assertEqual(len(err), 5, err)   # missing fields, family, platform, b, decimals


if __name__ == "__main__":
    unittest.main()
