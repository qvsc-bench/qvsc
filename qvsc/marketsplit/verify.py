"""Market Split checker: recompute the residual of a solution.

Usage:
    python -m qvsc.marketsplit.verify INSTANCE.dat[.gz] SOLUTION.sol

The checker never trusts a reported number. It reads x, checks that it is a 0/1 vector of length n,
and recomputes r = b - A x. The solution reaches the target exactly when r = 0. It also prints the
two measures QvsC uses for a solution that misses it:

    L1 residual   sum_i |r_i|           (the gap of an instance is this divided by sum_i b_i)
    L2 residual   sum_i r_i^2           (the objective of the QUBO model of QOBLIB)
    violated rows number of i with r_i != 0
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field

from .instance import Instance, read_instance, read_solution


@dataclass
class Verdict:
    valid: bool
    l1: int = 0
    l2: int = 0
    violated: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def feasible(self) -> bool:
        return self.valid and self.l1 == 0


def verify(inst: Instance, x: list[int]) -> Verdict:
    if len(x) != inst.n:
        return Verdict(False, errors=[f"solution has {len(x)} values, the instance has n = {inst.n}"])
    if any(v not in (0, 1) for v in x):
        return Verdict(False, errors=["values must be 0 or 1"])
    r = inst.residual(x)
    return Verdict(True, sum(abs(v) for v in r), sum(v * v for v in r), sum(1 for v in r if v))


def gap(inst: Instance, v: Verdict) -> float:
    """Gap of one instance: L1 residual / sum of b (0 at the target)."""
    return v.l1 / sum(inst.b)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance")
    ap.add_argument("solution")
    a = ap.parse_args(argv)
    inst = read_instance(a.instance)
    try:
        v = verify(inst, read_solution(a.solution, inst.n))
    except ValueError as e:
        v = Verdict(False, errors=[str(e)])
    if not v.valid:
        print("INVALID solution:")
        for e in v.errors:
            print("  -", e)
        return 1
    if v.feasible:
        print(f"FEASIBLE: A x = b on all {inst.m} rows")
    else:
        print(f"VALID but not feasible: {v.violated}/{inst.m} rows violated, L1 residual {v.l1}, "
              f"L2 residual {v.l2}, gap {100 * gap(inst, v):.4f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
