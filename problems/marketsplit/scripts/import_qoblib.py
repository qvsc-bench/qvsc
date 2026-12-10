"""Import the Market Split material of QOBLIB into QvsC.

    python problems/marketsplit/scripts/import_qoblib.py --qoblib PATH/TO/QOBLIB

PATH/TO/QOBLIB is a checkout of https://github.com/ZIB-AOPT/QOBLIB (QvsC imported commit
55384509a610f040bea517a6c16079ce5c4edf0d, 10 Nov 2026). What it writes:

* problems/marketsplit/instances/qoblib/<name>.dat.gz: the 156 instance files, byte for byte;
* problems/marketsplit/instances/index.csv: the qoblib rows (hidden rows are kept as they are);
* problems/marketsplit/reference/qoblib/<submission>/: for each QOBLIB submission, meta.toml (who,
  what, hardware, how QvsC shows it) and results.csv (one row per instance: the solution bit string
  when one was published, and the self-reported numbers of the submission's summary file).

Data license: QOBLIB data are CC BY 4.0 (QOBLIB/LICENSE.data); see problems/marketsplit/instances/SOURCES.md.
Nothing here is trusted: the leaderboard recomputes every residual from the bit strings.
"""

from __future__ import annotations

import argparse
import csv
import glob
import gzip
import hashlib
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from qvsc.marketsplit.instance import parse_instance, read_solution  # noqa: E402
from qvsc.marketsplit.registry import (INDEX, INSTANCE_DIR, REFERENCE_DIR, load_index, save_index,  # noqa: E402
                                       tracks_for)
from qvsc.marketsplit.verify import verify  # noqa: E402

QOBLIB_COMMIT = "55384509a610f040bea517a6c16079ce5c4edf0d"

# How each QOBLIB submission is shown in QvsC. "source" is the Source column of the main table:
#   published solutions, rechecked   QOBLIB has the solution of every attempted instance: QvsC
#                                    recomputes the residuals (the times stay self-reported)
#   reported (QOBLIB)                no solutions published: values as reported
SUBMISSIONS = {
    "20250715_Lattice_Wassermann": dict(
        method="solvediophant (BKZ-40 + enumeration)", paradigm="classical",
        authors=["A. Wassermann (Univ. Bayreuth)"], hardware="Intel Xeon E-2288G, 1 core",
        budget="until solved (QOBLIB)", reference="arXiv:2508.08702; QOBLIB submission 2025-07-15",
        time_field="Total Runtime", source="published solutions, rechecked", time_resolution=1,
        note="Time = 'Total Runtime' of the QOBLIB summary files (no separate time to the first solution is "
             "given); for the instances where the solver enumerated all solutions it includes that enumeration."),
    "20250715_SchroeppelShamir_Kempke": dict(
        method="Schroeppel–Shamir, CPU+GPU", paradigm="classical",
        authors=["N.-C. Kempke, T. Koch (ZIB)"], hardware="NVIDIA GH200 (H200 GPU + 72-core Grace CPU)",
        budget="until solved (QOBLIB)", reference="arXiv:2507.05045; QOBLIB submission 2025-07-15",
        time_field="Runtime", source="reported (QOBLIB)",
        note="Run times as listed in the QOBLIB results.csv of the submission; no solutions were published."),
    "20241224_MIP_Schicker": dict(
        method="Gurobi 11 (binary linear program)", paradigm="classical",
        authors=["M. Schicker (ZIB)"], hardware="AMD EPYC 7542 (32 cores)",
        budget="until solved (QOBLIB)", reference="QOBLIB submission 2024-12-24 (QOBLIB paper baseline)",
        time_field="Time to Solution", source="reported (QOBLIB)", time_resolution=1,
        note="Times to solution are reported in whole seconds."),
    "20241222_Abs2_Schicker": dict(
        method="ABS2 (GPU QUBO solver)", paradigm="classical",
        authors=["M. Schicker (ZIB)"], hardware="4× NVIDIA Tesla V100",
        budget="600 s", reference="QOBLIB submission 2024-12-22 (QOBLIB paper baseline)",
        time_field="Time to Solution", source="published solutions, rechecked"),
    "20260709_SA_QBridge": dict(
        method="GPU-parallel simulated annealing (penalty QUBO, proprietary)", paradigm="classical",
        authors=["Q-Bridge Team"], hardware="Apple M5 Max (CPU backend)",
        budget="60 s per run, 5 runs", reference="QOBLIB submission 2026-07-09",
        time_field="Time to Solution", source="published solutions, rechecked"),
    "20260728_Parity_Twine_Optimizer": dict(
        method="Parity Twine Optimizer (QAOA p = 1 + classical post-processing)", paradigm="hybrid",
        authors=["ParityQC Team"], hardware="ibm_boston (IBM QPU, 100,000 shots) + Apple M3",
        budget="5 runs; QPU time ≈ 30 s per instance", reference="QOBLIB submission 2026-07-28",
        time_field="Time to Solution", source="published solutions, rechecked",
        note="QOBLIB lists it as 'Quantum Hardware'; QvsC lists it as hybrid because, by the submission's own workflow, the QPU samples are classically post-processed before the reported solution is chosen (step 3 of the QOBLIB README); the post-processing is not described, so its effect cannot be separated, and most of the time to solution is CPU time (e.g. 115 s CPU vs 29 s QPU on ms_03_050_002)."),
    "20260826_QHybrid_Verma": dict(
        method="Lattice pre-conditioning + variational quantum sampling (IBM)", paradigm="hybrid",
        authors=["D. Verma, K. Dasgupta, D. Phan, J. Kalagnanam (IBM)"],
        hardware="ibm_aachen (IBM Heron r3, 156 qubits) + Apple M4 Max",
        budget="5 runs per instance", reference="QOBLIB submission 2026-08-26",
        time_field="Total Runtime", source="published solutions, rechecked",
        note="Listed by QOBLIB as 'Quantum Hardware'; QvsC lists it as hybrid because a classical lattice "
             "reduction (fpylll) prepares the problem before the quantum sampling. Reported times are averages "
             "over the successful runs and exclude hyperparameter and basis-search time (authors' README)."),
}
# Not imported: 20260308_Arvak_Hinderink (one instance, infeasible, marked "Withdrawn" by its author).


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def toml_value(v):
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--qoblib", required=True, type=Path)
    a = ap.parse_args(argv)
    ms = a.qoblib / "01-marketsplit"
    idx = load_index() if INDEX.exists() else {}
    idx = {k: v for k, v in idx.items() if v["family"] != "qoblib"}
    blind = {Path(p).name.split(".")[0] for p in glob.glob(str(ms / "solutions" / "*.opt.sol"))}
    out_dir = INSTANCE_DIR / "qoblib"
    out_dir.mkdir(parents=True, exist_ok=True)
    insts = {}
    for p in sorted((ms / "instances").glob("ms_*.dat")):
        raw = p.read_bytes()
        name = p.stem
        inst = parse_instance(raw.decode("ascii"))
        insts[name] = inst
        m, D = int(name.split("_")[1]), int(name.split("_")[2])
        assert inst.m == m and inst.n == 10 * (m - 1), name
        with gzip.GzipFile(out_dir / f"{name}.dat.gz", "wb", mtime=0) as fh:
            fh.write(raw)
        b = "yes" if name in blind else "no"
        idx[name] = dict(name=name, family="qoblib", m=m, n=inst.n, D=D, tracks=tracks_for("qoblib", b),
                         generator="random" if m <= 7 else "planted", blind=b,
                         blind_source="QOBLIB solutions/" if b == "yes" else "",
                         sha256=hashlib.sha256(raw).hexdigest())
        if b == "yes":  # the published solution must be valid
            x = read_solution(ms / "solutions" / f"{name}.opt.sol", inst.n)
            assert verify(inst, x).feasible, name
    save_index(idx)
    print(f"{len(insts)} instances, {len(blind)} solved blind")

    for sub, meta in SUBMISSIONS.items():
        d = ms / "submissions" / sub
        rows = []
        if sub == "20250715_SchroeppelShamir_Kempke":
            for r in csv.DictReader(open(d / "results.csv", encoding="utf-8"), delimiter=";"):
                rows.append(dict(instance=r["Instance"], solution="", runs=1, feasible_runs=1, successful_runs=1,
                                 reported_value=0, time_s=r["Runtime"], qpu_s=""))
        else:
            for summ in sorted(d.glob("ms_*/*_summary.csv")):
                r = next(csv.DictReader(open(summ, encoding="utf-8")))
                name = r["Problem"]
                sol = summ.parent / f"{name}_solution.sol"
                bits = ""
                extra = sorted(summ.parent.glob("solutions/*.sol"), key=lambda q: int(re.findall(r"\d+", q.stem)[-1]))
                if not sol.exists() and extra:  # full enumeration: one file per solution; keep the first
                    sol = extra[0]
                if sol.exists():
                    x = read_solution(sol, insts[name].n)
                    bits = "".join(map(str, x))
                t = num(r.get(meta["time_field"]))
                rows.append(dict(instance=name, solution=bits, runs=r["# Runs"], feasible_runs=r["# Feasible Runs"],
                                 successful_runs=r["# Successful Runs"], reported_value=r["Best Objective Value"],
                                 time_s="" if t is None else t, qpu_s=r.get("QPU Runtime", "")))
        od = REFERENCE_DIR / "qoblib" / sub
        od.mkdir(parents=True, exist_ok=True)
        with gzip.open(od / "results.csv.gz", "wt", encoding="ascii", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(rows, key=lambda r: r["instance"]))
        lines = ["# Imported from QOBLIB by problems/marketsplit/scripts/import_qoblib.py; do not edit by hand.",
                 f"# QOBLIB commit {QOBLIB_COMMIT}, folder 01-marketsplit/submissions/{sub}", "[submission]"]
        lines += [f"{k} = {toml_value(v)}" for k, v in meta.items()]
        (od / "meta.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{sub}: {len(rows)} instances, {sum(1 for r in rows if r['solution'])} with a solution")
    return 0


if __name__ == "__main__":
    sys.exit(main())
