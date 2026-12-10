import itertools
import math
import unittest

from qvsc.labs.leaderboard import check_references, scaling, Submission
from qvsc.scaling import exp_base
from qvsc.labs.registry import load_index, load_references, parse_name
from qvsc.labs.sequence import (energy, from_run_lengths, is_skew_symmetric, merit_factor, parse,
                                skew_form, symmetric_images)
from qvsc.labs.verify import verify

BARKER13 = [1, 1, 1, 1, 1, -1, -1, 1, 1, -1, 1, -1, 1]


def brute_force(n):
    return min(energy([1] + [1 if b == "1" else -1 for b in format(m, f"0{n - 1}b")]) for m in range(1 << (n - 1)))


class SequenceTest(unittest.TestCase):
    def test_barker13(self):
        self.assertEqual(energy(BARKER13), 6)
        self.assertAlmostEqual(merit_factor(BARKER13), 169 / 12)
        self.assertTrue(is_skew_symmetric(BARKER13) or skew_form(BARKER13) is not None)

    def test_parse_formats(self):
        self.assertEqual(parse("++-+"), [1, 1, -1, 1])
        self.assertEqual(parse("# comment\n1101\n"), [1, 1, -1, 1])
        self.assertEqual(parse("1 1 -1 +1"), [1, 1, -1, 1])
        with self.assertRaises(ValueError):
            parse("12+")
        with self.assertRaises(ValueError):
            parse("  ")

    def test_symmetries_preserve_energy(self):
        s = parse("+--+-+++--+")
        self.assertEqual({energy(t) for t in symmetric_images(s)}, {energy(s)})

    def test_run_lengths(self):
        self.assertEqual(from_run_lengths("21"), [1, 1, -1])
        self.assertEqual(len(from_run_lengths("a1")), 11)

    def test_optima_small_n_by_brute_force(self):
        idx = load_index()
        for n in range(3, 17):
            self.assertEqual(idx[f"labs-{n}"]["best_known"], brute_force(n), n)


class VerifyTest(unittest.TestCase):
    def test_names(self):
        self.assertEqual(parse_name("labs-64"), (64, False))
        self.assertEqual(parse_name("labs-skew-65"), (65, True))
        with self.assertRaises(ValueError):
            parse_name("labs-x")

    def test_length_and_skew(self):
        self.assertFalse(verify("labs-14", BARKER13).valid)
        self.assertTrue(verify("labs-13", BARKER13).valid)
        sk = skew_form(BARKER13)
        self.assertTrue(verify("labs-skew-13", sk).valid)
        self.assertFalse(verify("labs-skew-13", parse("+" * 13)).valid)


class RegistryTest(unittest.TestCase):
    def test_references_verify(self):
        self.assertEqual(check_references(load_index()), [])

    def test_every_instance_has_a_reference(self):
        idx, refs = load_index(), load_references()
        have = {r["instance"] for r in refs}
        self.assertEqual(set(idx) - have, set())
        for r in refs:
            self.assertEqual(r["energy"], idx[r["instance"]]["best_known"])


class ScalingTest(unittest.TestCase):
    def test_fit_recovers_base(self):
        pts = [(n, 3.0 * 1.34 ** n) for n in range(20, 40)]
        self.assertAlmostEqual(exp_base(pts), 1.34, places=6)

    def test_scaling_on_synthetic_runs(self):
        idx = load_index()
        s = Submission("x", {})
        for n in range(28, 41):
            s.runs[f"labs-{n}"] = [dict(reached="1", time_to_target_s=str(1.3 ** n * f), evals_to_target="")
                                   for f in (0.5, 1.0, 2.0)]
        sc = scaling(s, idx, 28, 40, "time_to_target_s")
        self.assertAlmostEqual(sc["b"], 1.3, places=6)
        self.assertEqual((sc["n_min"], sc["n_max"], sc["points"]), (28, 40, 13))
        self.assertIsNone(scaling(s, idx, 28, 40, "evals_to_target"))



class QOKitTest(unittest.TestCase):
    """The published noiseless QAOA data of Shaydulin et al. (2024), copied from QOKit (reference/qokit)."""

    def test_file_and_exponent(self):
        from qvsc.labs.leaderboard import load_qokit, qokit_scaling, qokit_table, shots_to_99
        q = load_qokit()
        self.assertEqual(len(q), 1012)                       # N 10-40, p 1-33 (N = 40 up to p = 22)
        self.assertEqual(sorted({n for n, _ in q}), list(range(10, 41)))
        self.assertAlmostEqual(qokit_scaling(q, 12, 28, 40)["b"], 1.461, places=3)   # paper: 1.46
        self.assertAlmostEqual(shots_to_99(0.5), math.log(0.01) / math.log(0.5))
        self.assertEqual(shots_to_99(0.995), 1.0)
        t = qokit_table(load_index())[0]
        self.assertEqual(len(t["rows"]), 31)
        self.assertTrue(all(len(r) == len(t["head"]) for r in t["rows"]))

    def test_parameters_reproduce_the_published_probability(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy not installed")
        import csv
        import gzip
        from qvsc.labs.leaderboard import QOKIT_DIR
        from qvsc.quantum.problems import labs_diagonal
        from qvsc.quantum.statevector import probabilities, qaoa_state
        with gzip.open(QOKIT_DIR / "fixed_parameters.csv.gz", "rt", encoding="utf-8") as fh:
            rows = [r for r in csv.DictReader(fh) if int(r["N"]) <= 12 and int(r["p"]) in (1, 4)]
        self.assertEqual(len(rows), 6)
        for r in rows:
            e = labs_diagonal(int(r["N"])).astype(float)
            g = [float(x) / 2 for x in r["gamma"].split()]       # QOKit's phase layer is exp(-i gamma E / 2)
            pr = probabilities(qaoa_state(e, g, [float(x) for x in r["beta"].split()]))
            self.assertAlmostEqual(pr[e == e.min()].sum() / float(r["p_opt_fixed"]), 1.0, places=6)


class PublishedScalingTest(unittest.TestCase):
    def test_repository_file_is_valid(self):
        from qvsc.labs.leaderboard import load_published_scaling
        pub, err = load_published_scaling()
        self.assertEqual(err, [])
        self.assertEqual({q["family"] for q in pub.values()}, {"labs", "labs-skew"})

    def test_bad_entries(self):
        import tempfile
        from pathlib import Path
        from qvsc.labs.leaderboard import load_published_scaling
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.toml"
            f.write_text('[x]\nmethod = "m"\nfamily = "other"\nb_evals = 5\n')
            _, err = load_published_scaling(f)
            self.assertEqual(len(err), 4)   # missing fields, family, paradigm, b_evals out of range
            full = ('method = "m"\nfamily = "labs"\nmodel = "x"\nlengths = "x"\nstatistic = "x"\nhardware = "x"\n'
                    'where = "x"\nlink = "x"\n')
            f.write_text('[q]\n' + full + 'paradigm = "quantum"\nb_evals = 1.3\nci_evals = [1.31, 1.4]\n'
                         'window = [40, 28]\ndecimals = 9\nunit = ""\nprojection = "yes"\n')
            _, err = load_published_scaling(f)
        self.assertEqual(len(err), 6, err)   # platform, ci_evals, window, decimals, unit, projection
        for word in ("platform", "ci_evals", "window", "decimals", "unit", "projection"):
            self.assertTrue(any(word in e for e in err), word)

    def test_table_prints_values_as_published(self):
        from qvsc.labs.leaderboard import published_scaling_table
        pub = {"a": dict(method="A", family="labs", paradigm="classical", b_evals=1.33, ci_evals=[1.3, 1.366],
                         decimals=3, window=[27, 60], lengths="27-60", statistic="median", hardware="h",
                         where="Table II", link="https://example.org"),
               "b": dict(method="B", family="labs", paradigm="quantum", platform="simulator", projection=True,
                         b_evals=1.21, unit="circuit runs", lengths="28-40", statistic="s", hardware="h",
                         note="n", where="w", link="https://example.org"),
               "c": dict(method="C", family="labs-skew", paradigm="classical", b_evals=1.1435, b_seconds=1.1504,
                         lengths="x", statistic="s", hardware="h", where="w", link="l")}
        seen = []
        ours = lambda lo, hi: seen.append((lo, hi)) or dict(b=1.393, ci=(1.362, 1.414), n_min=lo, n_max=hi)
        rows = published_scaling_table(pub, "labs", ours)[0]["rows"]
        self.assertEqual(rows[0][2], "1.330 [1.300, 1.366]")
        self.assertEqual(rows[0][6], "1.393 [1.362, 1.414] (N 27–60)")
        self.assertEqual(seen, [(27, 60)])                       # only rows with a window get QvsC's fit
        self.assertEqual(rows[1][1], "quantum (simulator); projection, not a measurement")
        self.assertEqual(rows[1][2], "1.21 (circuit runs)")
        self.assertEqual((rows[1][6], rows[1][7]), ("–", "h; n"))
        skew = published_scaling_table(pub, "labs-skew")[0]["rows"]
        self.assertEqual((skew[0][2], skew[0][3]), ("1.1435", "1.1504"))
        self.assertEqual(published_scaling_table(pub, "other"), [])


class CurvesTest(unittest.TestCase):
    """The curves of LEADERBOARD.md and docs/data/labs.json (qvsc.labs.leaderboard.scaling_curves)."""

    def test_sampler_row_gives_an_s99_curve(self):
        from qvsc.labs.leaderboard import scaling_curves
        from qvsc.scaling import s99_p
        idx = load_index()
        s = Submission("q", {"method": "Q", "paradigm": "quantum",
                             "quantum": {"platform": "simulator"}})
        for n in range(10, 27):
            p = 0.05 * 1.25 ** -(n - 10)
            s.runs[f"labs-{n}"] = [dict(shots="100000", shots_at_target=str(round(1e5 * p)), reached="1")]
        c, = [c for c in scaling_curves([s], idx, q={}) if c["id"] == "q"]
        self.assertEqual((c["unit"], c["kind"], c["family"]), ("shots (S99)", "samples", "labs"))
        f, bf = c["fits"]["10-26"], c["binomial"]["10-26"]
        self.assertEqual((f["n_min"], f["n_max"], f["closed_at"]), (10, 26, None))
        self.assertAlmostEqual(c["points"][0]["median"], s99_p(0.05), places=6)
        self.assertAlmostEqual(f["b"], 1.25, delta=0.02)          # S99 ~ 1 / p for small p
        self.assertAlmostEqual(bf["b"], 1.25, delta=0.01)
        self.assertLess(f["ci"][0], f["b"])
        self.assertLess(f["b"], f["ci"][1])

    def test_published_qokit_curves(self):
        from qvsc.labs.leaderboard import scaling_curves
        curves = {c["id"]: c for c in scaling_curves([], load_index())}
        self.assertEqual(set(curves), {"qokit-p1", "qokit-p12"})
        f = curves["qokit-p12"]["fits"]["28-40"]
        self.assertEqual((f["kind"], f["ci"], f["n_min"], f["n_max"]), ("exact", None, 28, 40))
        self.assertAlmostEqual(f["b"], 1.461, places=3)          # Shaydulin et al.: 1.46 on N 28-40


if __name__ == "__main__":
    unittest.main()
