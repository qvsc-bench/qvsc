"""OR-Tools CP-SAT on Market Split.

    python problems/marketsplit/baselines/cpsat.py INSTANCE.dat[.gz] --time 3600 --workers 4 --out x.sol

Model (the binary linear program of QOBLIB, with a slack on both sides of each row):

    a_i . x + p_i - q_i = b_i,   p_i, q_i >= 0 integer,   minimise sum_i (p_i + q_i)

so that every incumbent is a valid x with L1 residual = objective, and the target A x = b is reached
when the objective is 0 (CP-SAT then stops: 0 is a proven lower bound). The best x is written to
--out. Prints one line: "status <S> best_l1 <v> time_to_target_s <t or -1> total_time_s <t>".
Requires `pip install ortools`.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from qvsc.marketsplit.instance import format_solution, read_instance  # noqa: E402


def main(argv=None) -> int:
    from ortools.sat.python import cp_model

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance")
    ap.add_argument("--time", type=float, default=600)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    inst = read_instance(a.instance)
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f"x{j}") for j in range(inst.n)]
    slack = []
    for i, (row, bi) in enumerate(zip(inst.A, inst.b)):
        p = m.NewIntVar(0, bi, f"p{i}")
        q = m.NewIntVar(0, sum(row), f"q{i}")
        m.Add(sum(c * v for c, v in zip(row, x) if c) + p - q == bi)
        slack += [p, q]
    m.Minimize(sum(slack))

    class Recorder(cp_model.CpSolverSolutionCallback):
        def __init__(self):
            super().__init__()
            self.best, self.x, self.tt = None, None, -1.0

        def on_solution_callback(self):
            v = round(self.ObjectiveValue())
            if self.best is None or v < self.best:
                self.best, self.x = v, [self.Value(z) for z in x]
                if v == 0 and self.tt < 0:
                    self.tt = time.perf_counter() - t0

    rec = Recorder()
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = max(0.0, a.time - (time.perf_counter() - t0))
    s.parameters.num_search_workers = a.workers
    s.parameters.random_seed = a.seed
    st = s.Solve(m, rec)
    total = time.perf_counter() - t0
    if rec.x is not None:
        Path(a.out).write_text(format_solution(rec.x))
    print(f"status {s.StatusName(st)} best_l1 {-1 if rec.best is None else rec.best} "
          f"time_to_target_s {rec.tt:.3f} total_time_s {total:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
