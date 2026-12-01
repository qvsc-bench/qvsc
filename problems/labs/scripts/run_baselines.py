"""Run the LABS reference baselines and write them as QvsC submissions.

    g++ -O3 -march=native -std=c++17 -o problems/labs/baselines/labs_heur problems/labs/baselines/labs_heur.cpp
    python problems/labs/scripts/run_baselines.py --algo mts --family labs --nmin 3 --nmax 66 --runs 16 --time 600
    python problems/labs/scripts/run_baselines.py --algo mts --family labs --nmin 67 --nmax 128 --runs 1 --time 60

Each (instance, seed) is an independent run that stops at the best-known energy or at the time limit.
Runs are appended to results.csv of the submission folder (so a long campaign can be split in parts);
solutions/<instance>.sol keeps the best sequence over all runs.
"""

from __future__ import annotations

import argparse
import csv
import os
import platform
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from qvsc.labs.registry import PROBLEM_DIR, instance_name, load_index  # noqa: E402
from qvsc.labs.sequence import energy, read_solution  # noqa: E402

BIN = PROBLEM_DIR / "baselines" / "labs_heur"
LOCK = threading.Lock()
FIELDS = ["instance", "seed", "energy", "target", "reached", "time_to_target_s", "evals_to_target",
          "total_time_s", "total_evals"]
META = {
    "mts": ("Memetic tabu search", "Memetic algorithm with tabu-search improvement of every child, in the "
            "style of Gallardo, Cotta & Fernandez (2009). Population 100, one-point crossover with "
            "probability 0.9, tournament selection of size 2, bit-flip mutation with rate 1/N, tabu "
            "search of N/2..3N/2 iterations with tenure between 1/10 and 1/8 of the iterations.",
            "https://doi.org/10.1016/j.asoc.2009.03.005"),
    "ls": ("Steepest descent with restarts", "Steepest-descent local search (best single flip) from a random "
           "sequence until a local minimum, then a new random restart. A deliberately simple floor.", ""),
}


def cpu_name() -> str:
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown CPU"


def one_run(algo, name, n, skew, target, seed, tlim, soldir):
    with tempfile.NamedTemporaryFile(suffix=".sol", delete=False) as tf:
        out = tf.name
    cmd = [str(BIN), "--n", str(n), "--algo", algo, "--seed", str(seed), "--time", str(tlim),
           "--target", str(target), "--out", out] + (["--skew"] if skew else [])
    p = subprocess.run(cmd, capture_output=True, text=True, check=True)
    lines = [ln.split() for ln in p.stdout.splitlines()]
    done = [ln for ln in lines if ln and ln[0] == "#"][-1]
    traj = [ln for ln in lines if ln and ln[0] != "#"]
    seq = read_solution(out)
    os.unlink(out)
    e = energy(seq)
    assert e == int(done[4]), f"{name} seed {seed}: solver reported {done[4]}, recomputed {e}"
    hit = next((t for t in traj if int(t[2]) <= target), None)
    row = dict(instance=name, seed=seed, energy=e, target=target, reached=int(hit is not None),
               time_to_target_s=hit[0] if hit else "", evals_to_target=hit[1] if hit else "",
               total_time_s=done[2], total_evals=done[3])
    best = soldir / f"{name}.sol"
    with LOCK:
        if not best.exists() or energy(read_solution(best)) > e:
            best.write_text("".join("+" if x > 0 else "-" for x in seq) + "\n", encoding="utf-8")
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algo", choices=sorted(META), required=True)
    ap.add_argument("--family", choices=["labs", "labs-skew"], default="labs")
    ap.add_argument("--nmin", type=int, default=3)
    ap.add_argument("--nmax", type=int, default=66)
    ap.add_argument("--runs", type=int, default=16, help="independent runs (seeds) per instance")
    ap.add_argument("--seed0", type=int, default=1)
    ap.add_argument("--time", type=float, default=600, help="time limit per run, seconds")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--team", default="qvsc-baselines", help="last part of the submission folder name")
    ap.add_argument("--out", type=Path, default=PROBLEM_DIR / "submissions", help="parent folder of the submission")
    a = ap.parse_args(argv)
    if not BIN.exists():
        print(f"compile first: g++ -O3 -march=native -std=c++17 -o {BIN} {BIN}.cpp")
        return 2
    skew = a.family == "labs-skew"
    idx = load_index()
    tag = f"{a.algo}{'-skew' if skew else ''}"
    folder = a.out / f"{a.date}_{tag}_{a.team}"
    soldir = folder / "solutions"
    soldir.mkdir(parents=True, exist_ok=True)
    method, desc, ref = META[a.algo]
    toml = folder / "submission.toml"
    if not toml.exists():
        toml.write_text(
            "[submission]\n"
            f'method = "{method}{" (skew-symmetric subspace)" if skew else ""}"\n'
            'authors = ["QvsC maintainers"]\n'
            'paradigm = "classical"   # classical | quantum | hybrid\n'
            f'date = "{a.date}"\n'
            f'hardware = "{cpu_name()}, 1 thread per run"\n'
            f"time_limit_s = {a.time:g}   # wall-clock budget per run\n"
            'cost_units = ["seconds", "evaluations"]   # columns time_to_target_s and evals_to_target\n'
            'code = "https://github.com/qvsc-bench/qvsc/tree/main/problems/labs/baselines"\n'
            f'description = "{desc}"\n' + (f'reference = "{ref}"\n' if ref else ""), encoding="utf-8")
    jobs = []
    for n in range(a.nmin, a.nmax + 1):
        name = instance_name(n, skew)
        if name not in idx:
            continue
        for k in range(a.runs):
            jobs.append((a.algo, name, n, skew, idx[name]["best_known"], a.seed0 + k, a.time, soldir))
    res = folder / "results.csv"
    new = not res.exists()
    with open(res, "a", newline="", encoding="utf-8") as fh, ThreadPoolExecutor(a.jobs) as ex:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        for row in ex.map(lambda j: one_run(*j), jobs):
            w.writerow(row)
            fh.flush()
            print(row["instance"], row["seed"], row["energy"], "hit" if row["reached"] else "miss",
                  row["time_to_target_s"] or row["total_time_s"], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
