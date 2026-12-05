"""Run the Market Split baselines on a shard of the instances (used by the GitHub Actions campaign).

    python problems/marketsplit/scripts/run_baselines.py --algo sd2 --time 3600 --shard 3/24 --out runs

Algorithms (build them first with problems/marketsplit/baselines/build.sh):
    sa     simulated annealing on the QUBO model, 1 thread per instance, 4 instances at a time
    cpsat  OR-Tools CP-SAT, 2 workers per instance, 2 instances at a time
    sd2    solvediophant as in Wassermann's QOBLIB runs (QOBLIB/start_parallel.bash of the upstream repo):
           BKZ with block size 40, then two enumerations in parallel, depth-first (-t1) and limited
           discrepancy search (-lds20 -t1); the first to find a solution wins. 2 instances at a time
    ss     Schroeppel-Shamir of Kempke & Koch, CPU build, 2 OpenMP threads, 2 instances at a time, at most
           6 GB of address space per process

Every solver reads the instance without its comment lines (QOBLIB writes the planted solution of the
m >= 8 instances in a comment). The time limit is wall clock per instance; a run that exceeds it by
more than 60 s is killed. Shards interleave the instances (shard i takes every k-th instance) so that
they get a similar mix of sizes.

Output: OUT/<algo>/results-<i>.csv (instance, status, time_to_target_s, total_time_s, best_l1, cpu) and
OUT/<algo>/solutions/<instance>.sol (best x found; exact solvers write one only when they solve it).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import os
import platform
import re
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from qvsc.marketsplit.instance import format_instance, format_solution, read_instance  # noqa: E402
from qvsc.marketsplit.registry import instance_path, load_index  # noqa: E402
from qvsc.marketsplit.verify import verify  # noqa: E402

BIN = ROOT / "problems" / "marketsplit" / "baselines" / "bin"
PARALLEL = {"sa": 4, "cpsat": 2, "sd2": 2, "ss": 2}
GRACE = 60
# Address-space limit of each Schroeppel-Shamir process: its lists grow quickly with m, and a runner that
# runs out of memory is shut down with everything it computed. With the limit the process fails alone
# (status "exit ..."), and the instance counts as attempted and not solved.
SS_MEM_BYTES = 6 * 1024 ** 3


def _limit_memory():
    resource.setrlimit(resource.RLIMIT_AS, (SS_MEM_BYTES, SS_MEM_BYTES))


def cpu_model() -> str:
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def first_binary_line(text: str, n: int):
    for line in text.splitlines():
        t = line.split()
        if len(t) == n and all(v in ("0", "1") for v in t):
            return [int(v) for v in t]
        s = line.strip()
        if len(s) == n and set(s) <= {"0", "1"}:
            return [int(c) for c in s]
    return None


def run_one(algo: str, name: str, limit: float, workdir: Path) -> dict:
    inst = read_instance(instance_path(name))
    w = workdir / name
    w.mkdir(parents=True, exist_ok=True)
    dat = w / f"{name}.dat"
    dat.write_text(format_instance(inst))  # no comments: no planted solution in the solver's input
    t0, t0_wall = time.perf_counter(), time.time()
    x, tt, status = None, None, "timeout"
    if algo == "sa":
        out = subprocess.run([str(BIN / "sa_qubo"), str(dat), str(limit), "1", "20000", str(w / "x.sol")],
                             capture_output=True, text=True, timeout=limit + GRACE).stdout
        f = dict(zip(out.split()[::2], out.split()[1::2]))
        x = first_binary_line((w / "x.sol").read_text(), inst.n)
        tt = float(f["time_to_target_s"]) if float(f.get("time_to_target_s", -1)) >= 0 else None
        status = "solved" if tt is not None else "timeout"
    elif algo == "cpsat":
        out = subprocess.run([sys.executable, str(ROOT / "problems/marketsplit/baselines/cpsat.py"), str(dat),
                              "--time", str(limit), "--workers", "2", "--out", str(w / "x.sol")],
                             capture_output=True, text=True, timeout=limit + GRACE).stdout
        f = dict(zip(out.split()[::2], out.split()[1::2]))
        if (w / "x.sol").exists():
            x = first_binary_line((w / "x.sol").read_text(), inst.n)
        tt = float(f["time_to_target_s"]) if float(f.get("time_to_target_s", -1)) >= 0 else None
        status = "solved" if tt is not None else ("timeout" if x is not None else f.get("status", "timeout").lower())
    elif algo == "sd2":
        procs = [subprocess.Popen([str(BIN / "sd2"), "-bkz", "-beta40", *extra, "-t1", f"-o{w / tag}.sol", str(dat)],
                                  stdout=subprocess.DEVNULL, stderr=open(w / f"{tag}.log", "w"), cwd=w)
                 for tag, extra in (("dfs", []), ("lds", ["-lds20"]))]
        while time.perf_counter() - t0 < limit and x is None:
            for tag, p in zip(("dfs", "lds"), procs):
                if p.poll() is not None:
                    sol = w / f"{tag}.sol"
                    if sol.exists():
                        x = first_binary_line(sol.read_text(), inst.n)
                        if x is not None:
                            tt, status = time.perf_counter() - t0, f"solved ({tag})"
                            break
            if all(p.poll() is not None for p in procs) and x is None:
                status = "finished, no solution"
                break
            time.sleep(0.05)
        for p in procs:
            if p.poll() is None:
                p.kill()
            p.wait()
    elif algo == "ss":
        env = {**os.environ, "OMP_NUM_THREADS": "2"}
        p = subprocess.Popen([str(BIN / "markshare_main"), "-f", str(dat)], stdout=open(w / "ss.log", "w"),
                             stderr=subprocess.STDOUT, cwd=w, env=env, preexec_fn=_limit_memory)
        try:
            p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        sol = w / f"{name}.sol"
        if sol.exists():
            x = first_binary_line(sol.read_text(), inst.n)
            if x is not None:
                tt, status = sol.stat().st_mtime - t0_wall, "solved"
        if x is None and p.returncode not in (0, None) and not (p.returncode == -9 and time.perf_counter() - t0 >= limit):
            status = f"exit {p.returncode} (memory limit {SS_MEM_BYTES // 1024 ** 3} GB?)"
    total = time.perf_counter() - t0
    l1 = ""
    if x is not None:
        v = verify(inst, x)
        if not v.valid:
            x, status, tt = None, "invalid output", None
        else:
            l1 = v.l1
            if v.l1 != 0:
                tt = None
                if status.startswith("solved"):
                    status = "invalid: not A x = b"
    return dict(instance=name, status=status, time_to_target_s="" if tt is None else f"{tt:.3f}",
                total_time_s=f"{min(total, limit):.3f}", best_l1=l1, cpu=cpu_model(),
                solution="" if x is None else format_solution(x).strip())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algo", required=True, choices=sorted(PARALLEL))
    ap.add_argument("--time", type=float, default=3600)
    ap.add_argument("--shard", default="1/1")
    ap.add_argument("--only", nargs="*", help="instance names (default: all)")
    ap.add_argument("--out", type=Path, default=Path("runs"))
    a = ap.parse_args(argv)
    i, k = map(int, a.shard.split("/"))
    names = a.only or sorted(load_index())
    names = names[i - 1::k]
    out = a.out / a.algo
    (out / "solutions").mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp, cf.ThreadPoolExecutor(PARALLEL[a.algo]) as ex:
        futs = {ex.submit(run_one, a.algo, n, a.time, Path(tmp)): n for n in names}
        for f in cf.as_completed(futs):
            try:
                r = f.result()
            except Exception as e:  # noqa: BLE001
                r = dict(instance=futs[f], status=f"error: {e}"[:200], time_to_target_s="", total_time_s="",
                         best_l1="", cpu=cpu_model(), solution="")
            print(f"{r['instance']}: {r['status']} {r['time_to_target_s']} (L1 {r['best_l1']})", flush=True)
            if r["solution"]:
                (out / "solutions" / f"{r['instance']}.sol").write_text(r["solution"] + "\n")
            rows.append({k2: v for k2, v in r.items() if k2 != "solution"})
    with open(out / f"results-{i:02d}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["instance"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
