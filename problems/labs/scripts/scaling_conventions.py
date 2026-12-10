"""Re-fit the scaling exponent of QvsC's memetic tabu search with the conventions of the published one.

    python problems/labs/scripts/scaling_conventions.py

QvsC fits the MEDIAN number of energy evaluations to the optimum over 16 runs, on every N of 28-60 together.
Boskovic, Brglez & Brest (arXiv:1406.5301, Eqs. 22-25) fit the MEAN over 100 runs, separately on the hardest
odd and even lengths. This script uses only the existing runs (results.csv of the submission): nothing is
re-run. The mean needs every run of an N to reach the optimum, so N where a run failed are left out of the
mean fits (listed in the output). Prints a Markdown table.
"""

from __future__ import annotations

import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "problems/labs/submissions/2026-11-30_mts_qvsc-baselines/results.csv"
L_ODD = [13, 21, 27, 41, 43, 45, 51, 57, 71, 77, 83, 87]                                  # Eq. 22
L_EVEN = [20, 24, 28, 32, 34, 36, 38, 40, 42, 44, 48, 52, 54, 58, 60, 62, 64, 66, 68, 74, 76, 78, 80,
          82, 84, 86]                                                                      # Eq. 23
WINDOWS = [
    ("all N 28–60 (QvsC)", list(range(28, 61))),
    ("odd N 28–60", [n for n in range(28, 61) if n % 2]),
    ("even N 28–60", [n for n in range(28, 61) if n % 2 == 0]),
    ("odd N of Eq. 22, ≤ 57", [n for n in L_ODD if n <= 57]),
    ("even N of Eq. 23, ≤ 60", [n for n in L_EVEN if n <= 60]),
]


def fit(points):
    xs = [n for n, _ in points]
    ys = [math.log(c) for _, c in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    return math.exp(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs))


def main() -> int:
    runs = defaultdict(list)
    for r in csv.DictReader(open(RESULTS, encoding="utf-8")):
        cost = float(r["evals_to_target"]) if r["reached"] == "1" and r["evals_to_target"] else math.inf
        runs[int(r["instance"].split("-")[1])].append(cost)

    def stat(n, how):
        c = runs.get(n)
        if not c:
            return None
        v = statistics.median(c) if how == "median" else (statistics.fmean(c) if not any(map(math.isinf, c)) else math.inf)
        return None if math.isinf(v) or v <= 0 else v

    print("| Lengths | Statistic | b (evaluations) | Lengths used | Left out (a run did not reach the optimum) |")
    print("|:--|:--|--:|--:|:--|")
    for name, ns in WINDOWS:
        for how in ("median", "mean"):
            pts = [(n, v) for n in ns if (v := stat(n, how)) is not None]
            out = [n for n in ns if stat(n, how) is None and n in runs]
            print(f"| {name} | {how} | {fit(pts):.3f} | {len(pts)} | {', '.join(map(str, out)) or '–'} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
