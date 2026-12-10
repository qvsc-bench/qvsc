"""Tests of the noiseless QAOA simulator and of the cost functions of qvsc.quantum (needs numpy)."""

import itertools
import random
import unittest

try:
    import numpy as np
except ImportError:          # the rest of QvsC has no dependencies
    np = None

if np is not None:
    from qvsc.quantum.hamiltonian import BINARY, SPIN, Poly
    from qvsc.quantum.problems import (cut_diagonal, labs_diagonal, labs_poly, marketsplit_diagonals,
                                       marketsplit_poly, maxcut_poly, mis_diagonals, mis_poly, ksat_poly,
                                       unsat_diagonal, MIS_PENALTY)
    from qvsc.quantum.schedules import linear_ramp
    from qvsc.quantum.statevector import (apply_mixer, bits_of, expectation, probabilities, qaoa_state,
                                          sample)
from qvsc.ksat.cnf import CNF
from qvsc.labs.sequence import energy as labs_energy
from qvsc.marketsplit.instance import Instance
from qvsc.maxcut.graph import make_graph
from qvsc.mis.graph import Graph

# Three LABS parameter sets of Shaydulin et al., Sci. Adv. 10, eadm6761 (2024), with the probability of
# measuring an optimal sequence that QOKit publishes for them ("overlap transferred"), from
# qokit/assets/QAOA_with_fixed_parameters_p_opt.json of github.com/jpmorganchase/QOKit
# (Copyright JP Morgan Chase & Co, Apache License 2.0). QOKit's phase layer is exp(-i gamma E / 2).
QOKIT_LABS = [
    (10, [0.0959277284], [-0.2411594735], 0.1076788583),
    (12, [0.0389038268, 0.0788262066, 0.0999886854, 0.1178654098],
     [-0.2029779144, -0.1914472561, -0.2032058034, -0.1617395654], 0.0552997025),
    (14, [0.0206526648, 0.045718201, 0.0591679999, 0.0657754883, 0.0676559088, 0.0694056417, 0.0704713781,
          0.0725110275, 0.0745777789, 0.0792511378, 0.0880544217, 0.1004238277],
     [-0.2003621043, -0.1601430304, -0.1526249955, -0.1530119365, -0.1571066395, -0.1594824606,
      -0.1648392631, -0.1677571162, -0.1746881627, -0.1795146472, -0.1746748305, -0.1085032454], 0.204821657),
]


def all_bits(n):
    return [bits_of(i, n) for i in range(1 << n)]


def dense_qaoa(cost, gammas, betas):
    """Reference implementation with explicit 2^n x 2^n matrices (small n only)."""
    n = int(np.log2(len(cost)))
    x1 = np.array([[0, 1], [1, 0]], dtype=complex)
    rx = None
    psi = np.full(len(cost), 1 / np.sqrt(len(cost)), dtype=complex)
    for g, b in zip(gammas, betas):
        psi = np.exp(-1j * g * np.asarray(cost)) * psi
        one = np.cos(b) * np.eye(2) - 1j * np.sin(b) * x1
        rx = np.array([[1]], dtype=complex)
        for _ in range(n):
            rx = np.kron(one, rx)       # the qubit order does not matter: the same matrix on every qubit
        psi = rx @ psi
    return psi


@unittest.skipIf(np is None, "numpy not installed")
class PolyTest(unittest.TestCase):
    def test_spin_binary_roundtrip(self):
        rng = random.Random(1)
        p = Poly(5, BINARY, 3.0)
        for _ in range(12):
            p.add(rng.randint(-5, 5), rng.sample(range(5), rng.randint(1, 4)))
        s = p.to_spin()
        for x in all_bits(5):
            z = [1 - 2 * v for v in x]
            self.assertAlmostEqual(p.evaluate(x), s.evaluate(z))
        back = s.to_binary()
        self.assertAlmostEqual(back.offset, p.offset)
        self.assertEqual({k: round(v, 12) for k, v in back.terms.items()}, {k: round(v, 12) for k, v in p.terms.items()})

    def test_diagonal_matches_evaluate(self):
        p = Poly(4, SPIN, 1.0, {(0, 1): 2.0, (1, 2, 3): -1.5, (2,): 0.5})
        d = p.diagonal()
        for i, x in enumerate(all_bits(4)):
            self.assertAlmostEqual(d[i], p.evaluate([1 - 2 * v for v in x]))

    def test_idempotent_and_involutive(self):
        b = Poly(2, BINARY)
        b.add(1, (0, 0, 1))
        self.assertEqual(b.terms, {(0, 1): 1.0})
        s = Poly(2, SPIN)
        s.add(1, (0, 0, 1))
        self.assertEqual(s.terms, {(1,): 1.0})
        s.add(1, (1, 1))
        self.assertEqual(s.offset, 1.0)


@unittest.skipIf(np is None, "numpy not installed")
class ProblemTest(unittest.TestCase):
    def test_mis(self):
        rng = random.Random(2)
        n = 8
        edges = sorted({tuple(sorted(rng.sample(range(n), 2))) for _ in range(12)})
        g = Graph(n, edges)
        size, viol = mis_diagonals(g)
        d = mis_poly(g).diagonal()
        for i, x in enumerate(all_bits(n)):
            s = sum(x)
            v = sum(x[u] and x[w] for u, w in edges)
            self.assertEqual((size[i], viol[i]), (s, v))
            self.assertEqual(d[i], -s + MIS_PENALTY * v)
        # every minimum of the penalised cost is a maximum independent set
        best = d.min()
        alpha = max(size[i] for i in range(1 << n) if viol[i] == 0)
        self.assertEqual(best, -alpha)
        self.assertTrue(all(viol[i] == 0 and size[i] == alpha for i in np.flatnonzero(d == best)))

    def test_maxcut(self):
        rng = random.Random(3)
        n = 8
        g = make_graph(n, [(u, v, rng.choice([-2, -1, 1, 3])) for u, v in itertools.combinations(range(n), 2)
                           if rng.random() < 0.5])
        cut = cut_diagonal(g)
        d = maxcut_poly(g).diagonal()
        for i, x in enumerate(all_bits(n)):
            c = sum(w for u, v, w in g.edges if x[u] != x[v])
            self.assertEqual(cut[i], c)
            self.assertEqual(d[i], -c)

    def test_ksat(self):
        rng = random.Random(4)
        n = 7
        clauses = [tuple(rng.choice([1, -1]) * v for v in rng.sample(range(1, n + 1), 3)) for _ in range(25)]
        clauses += [(1, 1, -2), (3, -3, 4)]             # repeated variable, tautology
        f = CNF(n, clauses)
        u = unsat_diagonal(f)
        d = ksat_poly(f).diagonal()
        for i, x in enumerate(all_bits(n)):
            want = sum(not any((x[abs(l) - 1] == 1) == (l > 0) for l in c) for c in clauses)
            self.assertEqual(u[i], want)
            self.assertEqual(d[i], want)

    def test_labs(self):
        for n in range(2, 11):
            e = labs_diagonal(n)
            d = labs_poly(n).diagonal()
            for i, x in enumerate(all_bits(n)):
                s = [1 - 2 * v for v in x]
                self.assertEqual(e[i], labs_energy(s))
                self.assertEqual(d[i], e[i])

    def test_marketsplit(self):
        rng = random.Random(5)
        n, m = 8, 2
        A = tuple(tuple(rng.randint(0, 9) for _ in range(n)) for _ in range(m))
        b = tuple(sum(r) // 2 for r in A)
        inst = Instance(A, b)
        l1, l2 = marketsplit_diagonals(inst)
        d = marketsplit_poly(inst).diagonal()
        for i, x in enumerate(all_bits(n)):
            r = inst.residual(x)
            self.assertEqual(l1[i], sum(abs(v) for v in r))
            self.assertEqual(l2[i], sum(v * v for v in r))
            self.assertEqual(d[i], l2[i])


@unittest.skipIf(np is None, "numpy not installed")
class StatevectorTest(unittest.TestCase):
    def test_against_dense_matrices(self):
        rng = np.random.default_rng(6)
        cost = rng.integers(-5, 6, size=1 << 5).astype(float)
        gs, bs = [0.3, -0.7, 1.1], [0.4, 0.2, -0.9]
        self.assertTrue(np.allclose(qaoa_state(cost, gs, bs), dense_qaoa(cost, gs, bs), atol=1e-12))

    def test_grouped_mixer_equals_one_qubit_at_a_time(self):
        def one_by_one(psi, n, beta):
            c, s = np.cos(beta), -1j * np.sin(beta)
            for q in range(n):
                v = psi.reshape(1 << (n - q - 1), 2, 1 << q)
                a, b = v[:, 0, :].copy(), v[:, 1, :].copy()
                v[:, 0, :], v[:, 1, :] = c * a + s * b, s * a + c * b
            return psi
        rng = np.random.default_rng(7)
        for n in (1, 4, 5, 7, 13):            # fewer qubits than a group, one group, groups of 5 and a remainder
            psi = rng.normal(size=1 << n) + 1j * rng.normal(size=1 << n)
            for group in (1, 3, 5):
                self.assertTrue(np.allclose(apply_mixer(psi.copy(), n, 0.37, group), one_by_one(psi.copy(), n, 0.37),
                                            atol=1e-12), msg=f"n = {n}, group = {group}")

    def test_mixer_on_single_qubit(self):
        psi = np.array([1, 0], dtype=complex)                 # |0>
        apply_mixer(psi, 1, np.pi / 2)                        # exp(-i pi/2 X)|0> = -i|1>
        self.assertTrue(np.allclose(psi, [0, -1j]))

    def test_norm_and_sampling(self):
        cost = labs_diagonal(8).astype(float)
        p = probabilities(qaoa_state(cost, [0.05, 0.1], [-0.3, -0.2]))
        self.assertAlmostEqual(p.sum(), 1.0)
        s1, s2 = sample(p, 1000, seed=1), sample(p, 1000, seed=1)
        self.assertTrue((s1 == s2).all())
        self.assertTrue(((s1 >= 0) & (s1 < p.size)).all())
        # empirical frequency of the optimum close to its probability
        opt = cost == cost.min()
        f = opt[sample(p, 200_000, seed=2)].mean()
        self.assertAlmostEqual(f, p[opt].sum(), delta=0.01)
        self.assertLess(expectation(p, cost), cost.mean())   # QAOA lowers the mean energy

    def test_qokit_labs_published_probabilities(self):
        for n, gammas, betas, overlap in QOKIT_LABS:
            e = labs_diagonal(n).astype(float)
            p = probabilities(qaoa_state(e, [g / 2 for g in gammas], betas))
            self.assertAlmostEqual(p[e == e.min()].sum() / overlap, 1.0, places=7, msg=f"N = {n}")

    def test_linear_ramp(self):
        g, b = linear_ramp(4, 0.8)
        self.assertEqual(len(g), 4)
        self.assertAlmostEqual(g[0], 0.2)
        self.assertAlmostEqual(g[-1], 0.8)
        self.assertAlmostEqual(b[0], -0.8)      # exp(+i beta X) in the authors' code: see schedules.py
        self.assertAlmostEqual(b[-1], -0.2)


@unittest.skipIf(np is None, "numpy not installed")
class ExportTest(unittest.TestCase):
    def _check(self, rec):
        from qvsc.quantum.hamiltonian import Poly as P
        n = rec["n_variables"]
        b = P(n, BINARY, rec["binary"]["offset"], {tuple(v): c for c, v in rec["binary"]["terms"]})
        s = P(n, SPIN, rec["spin"]["offset"], {tuple(v): c for c, v in rec["spin"]["terms"]})
        db, ds = b.diagonal(), s.diagonal()
        self.assertTrue(np.allclose(db, ds))                 # the two forms are the same function
        self.assertAlmostEqual(db.min(), rec["target"]["cost"])   # these targets are proven optima

    def test_mis_rydberg(self):
        from qvsc.quantum.export import export_mis
        rec = next(export_mis(["qredumis-L3-s3849"], None, None))
        self.assertEqual(len(rec["positions"]["sites"]), rec["n_variables"])
        self._check(rec)

    def test_labs(self):
        from qvsc.quantum.export import export_labs
        self._check(next(export_labs(["labs-11"], None, None)))

    def test_maxcut(self):
        from qvsc.quantum.export import export_maxcut
        self._check(next(export_maxcut(["heavyhex-d3-pm1-s1"], None, None)))


if __name__ == "__main__":
    unittest.main()
