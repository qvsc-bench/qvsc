"""Planted (feasible by construction) Market Split instances.

A line-by-line Python port of the generator QOBLIB used for its instances with m >= 8
(QOBLIB/01-marketsplit/misc/marketsplit_gen/src/{instance,utils}.rs, Apache-2.0, by the QOBLIB
authors), so that the hidden instances of QvsC follow the same recipe as those QOBLIB instances:

1. a random 0/1 vector x with n/2 + U{-2..2} ones;
2. each row of A uniform in [0, D-2] (Rust's Uniform::new(0, D-1) excludes the upper end);
3. b_i = floor(sum_j a_ij / 2);
4. each row is then made to satisfy a_i . x = b_i: first by repeatedly swapping the pair of entries
   (one under a 1 of x, one under a 0) that most reduces |slack|; if that stalls, by moving s/c units
   from c random entries under the 0s to c random entries under the 1s (c = min(2*ones/3, |s|),
   entries kept in [0, D-1]); repeated until the slack is 0.

The random number generator is Python's random.Random, not Rust's StdRng, so the same seed does not
give the same instance as QOBLIB; the distribution is the same.
"""

from __future__ import annotations

import random

from .instance import Instance


def _trunc_div(a: int, b: int) -> int:
    """Integer division rounding toward zero, as in Rust."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def planted(m: int, n: int, D: int, rng: random.Random) -> tuple[Instance, list[int]]:
    low, high = 0, D - 1
    ones = n // 2 + rng.randint(0, 4) - 2
    x = [1] * ones + [0] * (n - ones)
    rng.shuffle(x)
    one_idx = [j for j in range(n) if x[j]]
    zero_idx = [j for j in range(n) if not x[j]]
    rows, rhs = [], []
    for _ in range(m):
        row = [rng.randrange(low, high) for _ in range(n)]  # [0, D-2], as Uniform::new(low, high)
        rows.append(row)
        rhs.append(sum(row) // 2)

    def slack(row, b):
        return b - sum(row[j] for j in one_idx)

    for row, b in zip(rows, rhs):
        s = slack(row, b)
        while s != 0:
            # step 1: greedy swaps
            while True:
                best, pair = abs(s), None
                for i in one_idx:
                    for j in zero_idx:
                        c = abs(s + row[i] - row[j])
                        if c < best:
                            best, pair = c, (i, j)
                if pair is None:
                    break
                i, j = pair
                row[i], row[j] = row[j], row[i]
                s = slack(row, b)
                if s == 0:
                    break
            if s == 0:
                break
            # step 2: move s/c units between c pairs of entries
            c = max(1, min(2 * len(one_idx) // 3, abs(s)))
            adj = _trunc_div(s, c)
            assert adj != 0
            for _ in range(c):
                i = rng.choice([k for k in one_idx if low <= row[k] + adj <= high])
                j = rng.choice([k for k in zero_idx if low <= row[k] - adj <= high])
                row[i] += adj
                row[j] -= adj
            s = slack(row, b)
    inst = Instance(tuple(tuple(r) for r in rows), tuple(rhs))
    assert all(v == 0 for v in inst.residual(x))
    assert all(low <= v <= high for r in rows for v in r)
    return inst, x
