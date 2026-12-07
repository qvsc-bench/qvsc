"""Run a KaMIS program on the MIS instances and write a QvsC submission folder.

    problems/mis/kamis/build.sh                                         # once
    python problems/mis/kamis/run_kamis.py redumis --time 600 --jobs 2
    python problems/mis/kamis/run_kamis.py branch_reduce --time 3600 --jobs 2 --shard 3/12 --out runs/br-3
    python problems/mis/kamis/run_kamis.py --merge runs/br-* --into problems/mis/submissions/<name>

The exact commands of the reference runs are in .github/workflows/mis-kamis.yml.

Programs (all from KaMIS, https://github.com/KarlsruheMIS/KaMIS, copy in third_party/KaMIS):

  redumis        evolutionary algorithm on the reduced graph (Lamm et al. 2017); heuristic
  online_mis     iterated local search with online reductions (Dahlum et al. 2016); heuristic
  branch_reduce  exact branch-and-reduce (Lamm et al. 2019, run with unit weights). When it ends
                 before the time limit, the set it returns is a maximum independent set and its size
                 is written as a proven upper bound; on a time-out it returns its best set so far.
                 QvsC runs it twice, with --reduction-style normal and dense, and merges the two runs
                 (an instance is solved if either run finishes).

Each graph is converted from DIMACS to METIS (qvsc.mis.graph.write_metis) in a temporary folder.
Every program gets --time_limit; because branch_reduce does not always stop on time, each process is
also killed at 1.1 x time limit + 60 s, and an instance whose process was killed has no solution file.
The independent set KaMIS writes is converted to QvsC's format (1-based vertex list); the size in the
leaderboard is recomputed from that file by qvsc.mis.leaderboard, never taken from KaMIS's output.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent             # problems/mis/kamis
PROBLEM = HERE.parent                              # problems/mis
ROOT = PROBLEM.parents[1]
sys.path.insert(0, str(ROOT))
from qvsc.mis.graph import read_dimacs, write_metis, write_solution  # noqa: E402
from qvsc.mis.registry import instance_path, load_index  # noqa: E402

KAMIS_COMMIT = "2e4b3861b8063f05e8520434b97ce59e21ca49e7"
FIELDS = ["instance", "reported_size", "time_to_best_s", "total_time_s", "seed", "upper_bound", "status", "config", "cpu"]

META = {
    "redumis": dict(
        method="KaMIS ReduMIS",
        description="Evolutionary algorithm that alternates exact reductions with a memetic search on the "
                    "reduced graph (KaMIS v3.2, program redumis, default configuration). Heuristic: no optimality proof.",
        reference="https://doi.org/10.1007/s10732-017-9337-x"),
    "online_mis": dict(
        method="KaMIS OnlineMIS",
        description="Iterated local search (ARW) that removes high-degree vertices and applies reductions "
                    "on the fly (KaMIS v3.2, program online_mis). Heuristic: no optimality proof.",
        reference="https://doi.org/10.1007/978-3-319-38851-9_9"),
    "branch_reduce": dict(
        method="KaMIS branch-and-reduce (exact)",
        description="Exact branch-and-reduce for maximum weight independent set (KaMIS v3.2, program "
                    "weighted_branch_reduce), run with all weights equal to 1, twice per instance: with the "
                    "reductions for sparse graphs (normal) and for dense graphs (dense), each with the time "
                    "limit below. An instance is solved when either run finishes: the result is then optimal and "
                    "results.csv gives its size as upper_bound (column config says which run). Otherwise the "
                    "larger of the two sets found so far is reported, with no bound.",
        reference="https://arxiv.org/abs/1810.10834"),
}


def cpu_name() -> str:
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def read_kamis_set(path: Path) -> list[int]:
    """KaMIS writes one line per vertex, 1 if it is in the set: return the 1-based members."""
    return [i for i, line in enumerate(path.read_text().split(), 1) if line == "1"]


def run_one(algo: str, row: dict, a, sol_path: Path, log_path: Path | None) -> dict:
    binary = a.bin / algo
    with tempfile.TemporaryDirectory(prefix="qvsc-kamis-") as tmp:
        graph = Path(tmp) / "g.graph"
        out = Path(tmp) / "is.txt"
        write_metis(read_dimacs(instance_path(row)), graph)
        cmd = [str(binary), str(graph), f"--time_limit={a.time:g}", f"--seed={a.seed}",
               f"--output={out}", "--console_log"]
        if algo == "branch_reduce":
            cmd.append(f"--reduction_style={a.reduction_style}")
        hard = 1.1 * a.time + 60
        t0 = time.perf_counter()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=hard)
            stdout, rc, killed = p.stdout, p.returncode, False
        except subprocess.TimeoutExpired as e:
            stdout = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            rc, killed = None, True
        total = time.perf_counter() - t0
        if log_path:
            log_path.write_text(stdout)
        res = dict(instance=row["name"], total_time_s=f"{total:.3f}", seed=a.seed,
                   reported_size="", time_to_best_s="", upper_bound="",
                   config=f"reduction_style={a.reduction_style}" if algo == "branch_reduce" else "default")
        if killed:
            res["status"] = "killed"
            return res
        if rc != 0 or not out.exists():
            res["status"] = f"error (exit {rc})"
            return res
        members = read_kamis_set(out)
    res["reported_size"] = len(members)
    if algo == "branch_reduce":
        timeout = "%timeout" in stdout
        res["status"] = "timeout" if timeout else "optimal"
        m = re.findall(r"^time\s+([0-9.eE+-]+)", stdout, re.M)
        if not timeout:
            res["upper_bound"] = len(members)
            res["time_to_best_s"] = f"{float(m[-1]):.3f}" if m else ""
    else:
        res["status"] = "time limit"
        m = re.findall(r"Time found:\s+([0-9.eE+-]+)", stdout)
        res["time_to_best_s"] = f"{float(m[-1]):.3f}" if m else ""
    header = [f"QvsC reference run: KaMIS {algo} (commit {KAMIS_COMMIT[:7]}) time_limit={a.time:g} seed={a.seed} "
              f"{res['config']}",
              f"size = {len(members)}", f"status = {res['status']}"]
    if res["upper_bound"] != "":
        header.append(f"upper_bound = {res['upper_bound']}")
    write_solution(members, sol_path, header)
    return res


def write_toml(folder: Path, algo: str, time_limit: float, date: str, hardware: str) -> None:
    m = META[algo]
    lines = [
        "[submission]",
        f'method = "{m["method"]}"',
        'authors = ["QvsC maintainers"]',
        'paradigm = "classical"   # classical | quantum | hybrid',
        f'date = "{date}"',
        f'hardware = "{hardware}"',
        f"time_limit_s = {time_limit:g}   # wall-clock budget per instance (0 = run to completion)",
        f'code = "https://github.com/qvsc-bench/qvsc/tree/main/problems/mis/kamis"',
        f'solver = "KaMIS {KAMIS_COMMIT} (https://github.com/KarlsruheMIS/KaMIS), vendored in third_party/KaMIS"',
        f'description = "{m["description"]}"',
        f'reference = "{m["reference"]}"',
    ]
    if algo == "branch_reduce":
        lines.append("exact = true   # results.csv upper_bound column holds proven bounds")
    (folder / "submission.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_results(folder: Path, rows: list[dict], order: list[str]) -> None:
    by = {r["instance"]: r for r in rows}
    with open(folder / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for n in order:
            if n in by:
                w.writerow({k: by[n].get(k, "") for k in FIELDS})


def _rank(r: dict):
    """Order for picking one result per instance among runs: proven optimal first (fastest wins),
    then the largest set."""
    size = int(r["reported_size"]) if r.get("reported_size") else -1
    t = float(r["time_to_best_s"]) if r.get("time_to_best_s") else float("inf")
    return (r.get("status") != "optimal", -size, t)


def merge(parts: list[Path], into: Path) -> None:
    """Merge folders written by this script (shards, or the two branch_reduce configurations) into one
    submission folder. When an instance was run more than once, keep the best run (see _rank)."""
    idx = load_index()
    tomls, cpus, best, runs = set(), set(), {}, []
    for p in parts:
        text = (p / "submission.toml").read_text(encoding="utf-8")
        hw = re.search(r'^hardware = "(.*)"$', text, re.M).group(1)
        cpu, rest = hw.split(",", 1) if "," in hw else (hw, "")
        tomls.add(re.sub(r'^hardware = ".*"$', "hardware = {}", text, flags=re.M))
        for r in csv.DictReader(open(p / "results.csv", encoding="utf-8")):
            r["_dir"] = p
            r["cpu"] = r.get("cpu") or cpu   # shards may run on different machines: keep the CPU per instance
            runs.append(r)
            if r["instance"] not in best or _rank(r) < _rank(best[r["instance"]]):
                best[r["instance"]] = r
    if len(tomls) != 1:
        raise SystemExit(f"the folders disagree on submission.toml ({len(tomls)} versions): not merging")
    cpus = sorted({r["cpu"] for r in best.values()})
    where = cpus[0] if len(cpus) == 1 else f"{len(cpus)} CPU models, see column cpu of results.csv"
    (into / "solutions").mkdir(parents=True, exist_ok=True)
    (into / "submission.toml").write_text(tomls.pop().replace("hardware = {}", f'hardware = "{where},{rest}"'),
                                          encoding="utf-8")
    for name, r in best.items():
        sol = r["_dir"] / "solutions" / f"{name}.sol"
        if r.get("reported_size") and sol.exists():
            shutil.copy(sol, into / "solutions" / sol.name)
    write_results(into, list(best.values()), sorted(idx, key=str.lower))
    if len(runs) > len(best):   # some instances were run more than once: keep every run for the record
        with open(into / "all_runs.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            w.writerows(sorted(runs, key=lambda r: (r["instance"].lower(), r.get("config", ""))))
    print(f"merged {len(parts)} folders, {len(best)} instances -> {into}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("algo", nargs="?", choices=sorted(META))
    ap.add_argument("--time", type=float, default=600, help="time limit per instance in seconds")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--reduction-style", default="normal", choices=["normal", "dense"],
                    help="branch_reduce only: reductions for sparse (normal) or dense graphs")
    ap.add_argument("--jobs", type=int, default=1, help="instances run in parallel (each program is single-threaded)")
    ap.add_argument("--shard", default="1/1", help="i/k: run the i-th of k interleaved slices of the instances")
    ap.add_argument("--only", nargs="*", help="instance names")
    ap.add_argument("--family", help="only the instances of this family (e.g. rydberg-udg)")
    ap.add_argument("--bin", type=Path, default=HERE / "bin")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--out", type=Path, help="output folder (default problems/mis/submissions/<date>_kamis-<algo>_qvsc-baselines)")
    ap.add_argument("--logs", action="store_true", help="keep each program's console output in <out>/logs/")
    ap.add_argument("--merge", nargs="+", type=Path, help="shard folders to merge (with --into)")
    ap.add_argument("--into", type=Path)
    a = ap.parse_args(argv)

    if a.merge:
        if not a.into:
            ap.error("--merge needs --into")
        merge(a.merge, a.into)
        return 0
    if not a.algo:
        ap.error("give a program or --merge")
    if not (a.bin / a.algo).exists():
        ap.error(f"{a.bin / a.algo} not found: run problems/mis/kamis/build.sh first")

    idx = load_index()
    i, k = map(int, a.shard.split("/"))
    names = sorted(idx, key=lambda n: (idx[n]["m"], n))          # small graphs first
    names = [n for n in names if (not a.only or n in a.only) and (not a.family or idx[n]["family"] == a.family)]
    names = names[i - 1::k]
    out = a.out or PROBLEM / "submissions" / f"{a.date}_kamis-{a.algo.replace('_', '-')}_qvsc-baselines"
    (out / "solutions").mkdir(parents=True, exist_ok=True)
    if a.logs:
        (out / "logs").mkdir(exist_ok=True)

    def job(name):
        try:
            r = run_one(a.algo, idx[name], a, out / "solutions" / f"{name}.sol",
                        out / "logs" / f"{name}.log" if a.logs else None)
        except Exception as e:  # noqa: BLE001 - keep the other instances running
            r = dict(instance=name, status=f"error ({e})")
        print(f"{name}: {r.get('reported_size', '')} [{r.get('status')}] (best known {idx[name]['best_known']})",
              flush=True)
        return r

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(job, names))
    for r in rows:
        r["cpu"] = cpu_name()
    write_results(out, rows, sorted(idx, key=str.lower))
    hardware = f"{cpu_name()}, 1 thread per instance, {a.jobs} instances in parallel on {os.cpu_count()} logical CPUs"
    write_toml(out, a.algo, a.time, a.date, hardware)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
