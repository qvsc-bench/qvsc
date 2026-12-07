"""Merge the per-shard outputs of run_baselines.py into QvsC submission folders.

    python problems/marketsplit/scripts/merge_runs.py runs --date 2026-12-04 --team qvsc-baselines

For each algorithm folder runs/<algo>/ (results-*.csv + solutions/) writes
problems/marketsplit/submissions/<date>_<algo>_<team>/ with submission.toml, solutions/ and
results.csv (instance, status, time_to_target_s, total_time_s, best_l1, cpu). The CPU of every
instance's run is kept: GitHub-hosted runners do not all have the same processor.
"""

from __future__ import annotations

import argparse
import csv
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUBS = ROOT / "problems" / "marketsplit" / "submissions"

META = {
    "sa": dict(method="Simulated annealing on the QUBO model", folder="sa-qubo",
               code="problems/marketsplit/baselines/sa_qubo.cpp",
               notes="E(x) = sum_i (b_i - a_i.x)^2, single-bit flips, geometric schedule, 20,000 sweeps per "
                     "restart, restarts until the time limit; 1 thread per instance. The same penalty model as "
                     "the QUBO-based quantum methods."),
    "cpsat": dict(method="OR-Tools CP-SAT (slack minimisation)", folder="cpsat",
                  code="problems/marketsplit/baselines/cpsat.py",
                  notes="a_i.x + p_i - q_i = b_i, minimise sum(p_i + q_i); 2 search workers per instance; "
                        "stops when the residual is 0."),
    "sd2": dict(method="solvediophant (BKZ-40 + enumeration), QvsC rerun", folder="solvediophant",
                code="third_party/solvediophant; problems/marketsplit/scripts/run_baselines.py",
                notes="A. Wassermann's lattice solver, run with the options of his QOBLIB runs: BKZ block size "
                      "40, then depth-first and limited-discrepancy (20) enumeration in parallel, first solution "
                      "wins (2 processes per instance). An instance without a solution has no x, so its gap is "
                      "unknown."),
    "ss": dict(method="Schroeppel–Shamir (Kempke & Koch), CPU build, QvsC rerun", folder="schroeppel-shamir-cpu",
               code="third_party/MarketShareGpu; problems/marketsplit/scripts/run_baselines.py",
               notes="The algorithm of arXiv:2507.05045 compiled without CUDA (the authors report the CPU-only "
                     "variant to be about 10x slower than CPU+GPU); 2 OpenMP threads per instance, memory capped "
                     "at 6 GB per process. From m = 10 the program aborts within about a "
                     "minute (SIGABRT, status 'exit -6' in results.csv), as the C++ runtime does when an allocation "
                     "beyond the cap fails (on ms_09_050_003 it aborted the same way after 3,265 s). An instance without a solution has "
                     "no x, so its gap is unknown."),
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", type=Path)
    ap.add_argument("--date", required=True)
    ap.add_argument("--team", default="qvsc-baselines")
    ap.add_argument("--time", type=float, default=3600)
    a = ap.parse_args(argv)
    for algo, meta in META.items():
        src = a.runs / algo
        if not src.exists():
            continue
        rows = [r for f in sorted(src.glob("results-*.csv")) for r in csv.DictReader(open(f))]
        if not rows:
            continue
        dst = SUBS / f"{a.date}_{meta['folder']}_{a.team}"
        if dst.exists():
            shutil.rmtree(dst)
        (dst / "solutions").mkdir(parents=True)
        for s in sorted((src / "solutions").glob("*.sol")):
            shutil.copy(s, dst / "solutions" / s.name)
        rows.sort(key=lambda r: r["instance"])
        with open(dst / "results.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        cpus = Counter(r["cpu"] for r in rows)
        hw = "GitHub-hosted runner (4 vCPU): " + " / ".join(c for c, _ in cpus.most_common()) + \
             " (per-instance CPU in results.csv)"
        toml = ["[submission]", f'method = "{meta["method"]}"', f'authors = ["QvsC baselines"]',
                'paradigm = "classical"', f'date = {a.date}', f'hardware = "{hw}"', f"time_limit_s = {a.time:g}",
                f'code = "{meta["code"]}"', f'notes = "{meta["notes"]}"']
        (dst / "submission.toml").write_text("\n".join(toml) + "\n")
        print(f"{dst.name}: {len(rows)} instances, {sum(1 for r in rows if r['time_to_target_s'])} solved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
