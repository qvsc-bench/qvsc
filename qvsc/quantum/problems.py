"""The cost function of each QvsC problem, as a polynomial (to export) and as a diagonal (to simulate).

Variables: one per vertex (MIS, Max-Cut), per Boolean variable (K-SAT), per sequence position (LABS)
or per column of A (Market Split); variable q is bit q of a basis index. Every cost is minimised.

    problem       binary variable x_q = 1 means           cost minimised
    MIS           vertex q is in the set                   -sum_q x_q + penalty * sum_{(u,v) in E} x_u x_v
    Max-Cut       vertex q is on side 1                    -cut(x) = -sum_{(u,v,w)} w (x_u + x_v - 2 x_u x_v)
    K-SAT         variable q+1 is true                     number of unsatisfied clauses
    LABS          s_q = -1 (s_q = 1 - 2 x_q)               E(s) = sum_k C_k(s)^2
    Market Split  x_q = 1                                  sum_i (b_i - sum_q a_iq x_q)^2

The MIS penalty (default 2, any value > 1 keeps every maximum independent set optimal) is the only
modelling choice; the others are the problems' own objectives. The fast `*_diagonal` functions give
the same values as `Poly.diagonal()` (tests check it) in O(terms x 2^n) numpy operations or less.
"""

from __future__ import annotations

import numpy as np

from .hamiltonian import BINARY, SPIN, Poly
from .statevector import basis_index, bit

MIS_PENALTY = 2.0


# -- polynomials ---------------------------------------------------------------------------------
def mis_poly(g, penalty: float = MIS_PENALTY) -> Poly:
    """g: qvsc.mis.graph.Graph."""
    p = Poly(g.n, BINARY)
    for q in range(g.n):
        p.add(-1, (q,))
    for u, v in g.edges:
        p.add(penalty, (u, v))
    return p


def maxcut_poly(g) -> Poly:
    """g: qvsc.maxcut.graph.WGraph. Minus the cut weight."""
    p = Poly(g.n, BINARY)
    for u, v, w in g.edges:
        p.add(-w, (u,))
        p.add(-w, (v,))
        p.add(2 * w, (u, v))
    return p


def ksat_poly(cnf) -> Poly:
    """cnf: qvsc.ksat.cnf.CNF. A clause is unsatisfied when every literal is false: prod over its
    literals of (1 - x_v) for +v and x_v for -v."""
    total = Poly(cnf.n, BINARY)
    for clause in cnf.clauses:
        t = Poly(cnf.n, BINARY, 1.0)
        for lit in clause:
            q = abs(lit) - 1
            f = Poly(cnf.n, BINARY, 1.0, {(q,): -1.0}) if lit > 0 else Poly(cnf.n, BINARY, 0.0, {(q,): 1.0})
            t = t * f
        total = total + t
    return total


def labs_poly(n: int) -> Poly:
    """E = sum_{k=1}^{n-1} C_k^2, C_k = sum_i z_i z_{i+k}, in spin variables z = s."""
    total = Poly(n, SPIN)
    for k in range(1, n):
        c = Poly(n, SPIN)
        for i in range(n - k):
            c.add(1, (i, i + k))
        total = total + c * c
    return total


def marketsplit_poly(inst) -> Poly:
    """inst: qvsc.marketsplit.instance.Instance. Squared residual, no slack variables."""
    total = Poly(inst.n, BINARY)
    for row, b in zip(inst.A, inst.b):
        r = Poly(inst.n, BINARY, -b, {(q,): a for q, a in enumerate(row) if a})
        total = total + r * r
    return total


# -- diagonals (value in every basis state) -------------------------------------------------------
def _popcount(a: np.ndarray) -> np.ndarray:
    return np.bitwise_count(a)


def mis_diagonals(g) -> tuple[np.ndarray, np.ndarray]:
    """(set size, edges inside the set) in every basis state; independent sets have 0 edges."""
    idx = basis_index(g.n)
    size = _popcount(idx).astype(np.int16)
    viol = np.zeros(idx.size, dtype=np.int16)
    for u, v in g.edges:
        viol += ((idx >> np.uint32(u)) & (idx >> np.uint32(v)) & np.uint32(1)).astype(np.int16)
    return size, viol


def cut_diagonal(g) -> np.ndarray:
    idx = basis_index(g.n)
    cut = np.zeros(idx.size, dtype=np.int64)
    for u, v, w in g.edges:
        cut += w * (((idx >> np.uint32(u)) ^ (idx >> np.uint32(v))) & np.uint32(1)).astype(np.int64)
    return cut


def unsat_diagonal(cnf) -> np.ndarray:
    idx = basis_index(cnf.n)
    unsat = np.zeros(idx.size, dtype=np.int32)
    for clause in cnf.clauses:
        sat = np.zeros(idx.size, dtype=bool)
        for lit in clause:
            b = bit(idx, abs(lit) - 1).astype(bool)
            sat |= b if lit > 0 else ~b
        unsat += ~sat
    return unsat


def labs_diagonal(n: int) -> np.ndarray:
    """E in every basis state. C_k = (n - k) - 2 * #{i : x_i != x_{i+k}}, counted with one XOR and
    one popcount per k."""
    idx = basis_index(n)
    e = np.zeros(idx.size, dtype=np.int64)
    for k in range(1, n):
        mask = np.uint32((1 << (n - k)) - 1)
        diff = _popcount((idx ^ (idx >> np.uint32(k))) & mask).astype(np.int64)
        c = (n - k) - 2 * diff
        e += c * c
    return e


def marketsplit_diagonals(inst) -> tuple[np.ndarray, np.ndarray]:
    """(sum_i |b_i - (A x)_i|, sum_i (b_i - (A x)_i)^2) in every basis state."""
    idx = basis_index(inst.n)
    l1 = np.zeros(idx.size, dtype=np.int64)
    l2 = np.zeros(idx.size, dtype=np.int64)
    for row, b in zip(inst.A, inst.b):
        acc = np.full(idx.size, -b, dtype=np.int64)
        for q, a in enumerate(row):
            if a:
                acc += a * bit(idx, q).astype(np.int64)
        l1 += np.abs(acc)
        l2 += acc * acc
    return l1, l2
