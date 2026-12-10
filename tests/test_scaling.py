import math
import random
import unittest

from qvsc import scaling
from qvsc.scaling import Instance


class CostTest(unittest.TestCase):
    def test_quantile_with_infinite_costs(self):
        q = scaling.quantile
        self.assertEqual(q([1.0, 2.0, 3.0], 0.5), 2.0)
        self.assertEqual(q([1.0, 2.0, 3.0, 4.0], 0.5), 2.5)
        self.assertEqual(q([1.0, 2.0, math.inf], 0.5), 2.0)          # 2 of 3 runs reached: defined
        self.assertTrue(math.isinf(q([1.0, 2.0, math.inf, math.inf], 0.5)))   # half reached: undefined
        self.assertEqual(q([1.0, 3.0, 5.0, 7.0, 9.0], 0.25), 3.0)

    def test_s99(self):
        self.assertAlmostEqual(scaling.s99(500, 1000), math.log(0.01) / math.log(0.5))
        self.assertEqual(scaling.s99(995, 1000), 1.0)
        self.assertTrue(math.isinf(scaling.s99(0, 1000)))

    def test_kinds(self):
        self.assertEqual(Instance(n=3, runs=(1.0,)).kind, scaling.RUNS)
        self.assertEqual(Instance(n=3, hits=1, shots=10).kind, scaling.SAMPLES)
        self.assertEqual(Instance(n=3, value=2.0).kind, scaling.EXACT)
        with self.assertRaises(ValueError):
            Instance(n=3).kind
        with self.assertRaises(ValueError):
            scaling.fit([Instance(n=3, runs=(1.0,)), Instance(n=4, value=2.0)], 0, 10)


class FitTest(unittest.TestCase):
    def test_exp_and_power_recover_their_parameters(self):
        self.assertAlmostEqual(scaling.exp_base([(n, 3.0 * 1.34 ** n) for n in range(20, 40)]), 1.34, places=9)
        self.assertAlmostEqual(scaling.power_degree([(n, 0.1 * n ** 3) for n in range(20, 40)]), 3.0, places=9)

    def test_runs_window_closes_and_bootstrap_brackets_b(self):
        rng = random.Random(1)
        insts = []
        for n in range(20, 36):
            runs = [1.3 ** n * rng.lognormvariate(0, 0.3) for _ in range(10)]
            if n == 32:          # only 5 of 10 runs reach the target: the median is undefined here
                runs[:5] = [math.inf] * 5
            insts.append(Instance(n=n, runs=tuple(runs)))
        sc = scaling.fit(insts, 20, 35, n_boot=500)
        self.assertEqual((sc["n_min"], sc["n_max"], sc["points"], sc["closed_at"]), (20, 31, 12, 32))
        self.assertLess(sc["ci"][0], 1.3)
        self.assertGreater(sc["ci"][1], 1.3)
        self.assertEqual(sc, scaling.fit(insts, 20, 35, n_boot=500))      # fixed seed: same numbers
        self.assertIsNone(scaling.fit(insts, 20, 23))                      # 4 points < MIN_POINTS

    def test_several_instances_per_size(self):
        insts = [Instance(n=n, runs=(f * 1.2 ** n,)) for n in range(10, 20) for f in (0.5, 1.0, 2.0)]
        sc = scaling.fit(insts, 10, 19, n_boot=300)
        self.assertAlmostEqual(sc["b"], 1.2, places=9)
        self.assertEqual(sc["instances"], 30)
        pts = scaling.curve(insts)
        self.assertEqual(pts[0]["instances"], 3)
        self.assertAlmostEqual(pts[0]["median"], 1.2 ** 10)
        self.assertAlmostEqual(pts[0]["q1"], 0.75 * 1.2 ** 10)

    def test_samples_window_needs_min_hits(self):
        # p = 0.6 * 0.8^(N-10), 10,000 shots per instance, two instances per N
        insts = []
        for n in range(10, 50):
            p = 0.6 * 0.8 ** (n - 10)
            insts += [Instance(n=n, hits=round(10_000 * p), shots=10_000)] * 2
        sc = scaling.fit(insts, 10, 49, n_boot=300)
        first_short = next(n for n in range(10, 50) if round(10_000 * 0.6 * 0.8 ** (n - 10)) < scaling.MIN_HITS)
        self.assertEqual(sc["closed_at"], first_short)
        self.assertEqual(sc["n_max"], first_short - 1)
        self.assertGreater(sc["b"], 1.2)          # S99 ~ 1/p grows by 1/0.8 = 1.25 per unit of N
        self.assertLess(sc["b"], 1.3)
        self.assertFalse(sc["unstable"])

    def test_exact_values_have_no_interval(self):
        sc = scaling.fit([Instance(n=n, value=2.0 ** n) for n in range(5, 12)], 5, 11)
        self.assertAlmostEqual(sc["b"], 2.0)
        self.assertIsNone(sc["ci"])
        self.assertEqual(sc["resamples"], 0)


class BinomialTest(unittest.TestCase):
    def test_logistic_fit_recovers_the_odds_factor(self):
        a, lnb = 1.0, math.log(1.15)
        insts = []
        for n in range(10, 60, 5):
            p = 1 / (1 + math.exp(-(a - lnb * (n - 10))))
            insts.append(Instance(n=n, hits=round(1_000_000 * p), shots=1_000_000))
        insts.append(Instance(n=70, hits=0, shots=1000))      # zeros are used, not dropped
        bf = scaling.binomial_fit(insts, 10, 70, n_boot=200)
        self.assertAlmostEqual(bf["b"], 1.15, places=2)
        self.assertEqual((bf["n_min"], bf["n_max"], bf["instances"]), (10, 70, 11))
        self.assertLess(bf["ci"][0], bf["b"])
        self.assertGreater(bf["ci"][1], bf["b"])

    def test_no_hits_no_fit(self):
        self.assertIsNone(scaling.binomial_fit([Instance(n=n, hits=0, shots=100) for n in range(5, 9)], 5, 9))
        with self.assertRaises(ValueError):
            scaling.binomial_fit([Instance(n=5, runs=(1.0,))], 0, 10)

    def test_binomial_fallback_without_binomialvariate(self):
        class OldRandom:              # the random.Random of Python 3.11 has no binomialvariate
            def __init__(self):
                self.r = random.Random(3)

            def random(self):
                return self.r.random()

        rng = OldRandom()
        for n, p in ((1000, 0.02), (200, 0.7)):
            mean = sum(scaling._binomial(rng, n, p) for _ in range(2000)) / 2000
            self.assertAlmostEqual(mean / n, p, delta=0.01)


if __name__ == "__main__":
    unittest.main()
