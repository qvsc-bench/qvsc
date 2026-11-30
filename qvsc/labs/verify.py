"""LABS checker: recompute the energy and merit factor of a sequence.

Usage:
    python -m qvsc.labs.verify INSTANCE SOLUTION.sol      # INSTANCE = labs-64 or labs-skew-65

The checker never trusts a reported number: it reads the sequence, checks its length (and, for
labs-skew-N, that it is skew-symmetric) and recomputes E = sum_k C_k^2 and F = N^2 / (2E).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field

from .registry import parse_name
from .sequence import energy, is_skew_symmetric, read_solution


@dataclass
class Verdict:
    valid: bool
    energy: int = 0
    merit_factor: float = 0.0
    errors: list[str] = field(default_factory=list)


def verify(instance: str, s: list[int]) -> Verdict:
    try:
        n, skew = parse_name(instance)
    except ValueError as e:
        return Verdict(False, errors=[str(e)])
    if len(s) != n:
        return Verdict(False, errors=[f"sequence has length {len(s)}, instance {instance} needs {n}"])
    if skew and not is_skew_symmetric(s):
        return Verdict(False, errors=["sequence is not skew-symmetric: s[c+l] must equal (-1)^l s[c-l] "
                                      "around the centre c (1-based c = (N+1)/2)"])
    e = energy(s)
    return Verdict(True, e, n * n / (2 * e) if e else float("inf"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance")
    ap.add_argument("solution")
    a = ap.parse_args(argv)
    try:
        v = verify(a.instance, read_solution(a.solution))
    except ValueError as e:
        v = Verdict(False, errors=[str(e)])
    if v.valid:
        print(f"VALID sequence: E = {v.energy}, F = {v.merit_factor:.4f}")
        return 0
    print("INVALID solution:")
    for e in v.errors:
        print("  -", e)
    return 1


if __name__ == "__main__":
    sys.exit(main())
