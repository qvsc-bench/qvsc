"""Import the MIS submissions of QOBLIB (07-independentset/submissions) into QvsC.

    python problems/mis/scripts/import_qoblib_submissions.py --qoblib PATH/TO/QOBLIB

PATH/TO/QOBLIB is a checkout of https://github.com/ZIB-AOPT/QOBLIB (QvsC imported commit
55384509a610f040bea517a6c16079ce5c4edf0d, 10 Nov 2026). For each submission listed in SUBMISSIONS it
writes problems/mis/reference/qoblib/<submission>/:

* meta.toml: who, what, on which hardware, and how QvsC classifies and shows the row;
* results.csv.gz: one row per instance with the largest valid independent set among the solution files
  the submission published (1-based vertices, space-separated; empty when none was published or none is
  valid), how many solution files there were and how many were valid, and the self-reported numbers of
  the submission's summary file (best value, runs, times).

Nothing is trusted: every solution file is checked against the QvsC copy of the graph (the QOBLIB
graph, byte for byte, problems/mis/instances/qoblib/) and the leaderboard checks the kept set again.
QOBLIB data are CC BY 4.0 (QOBLIB/LICENSE.data).

Paradigm (QvsC rule, problems/mis/README.md#quantum-and-hybrid-rows): "quantum" only when the solution
is a sample of the quantum device (or simulator) used as it is, apart from training the circuit
parameters and keeping the best valid sample; "hybrid" as soon as a classical step builds or changes the
solution (reductions, repair of invalid samples, greedy decoding, local search). QOBLIB's own column
("Quantum Hardware", "Quantum Simulator", "Classical") is kept in the note.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from qvsc.mis.graph import read_dimacs, read_solution  # noqa: E402
from qvsc.mis.registry import PROBLEM_DIR, instance_path, load_index  # noqa: E402
from qvsc.mis.verify import verify  # noqa: E402

QOBLIB_COMMIT = "55384509a610f040bea517a6c16079ce5c4edf0d"
REFERENCE_DIR = PROBLEM_DIR / "reference" / "qoblib"
QOBLIB_URL = "https://github.com/ZIB-AOPT/QOBLIB/tree/main/07-independentset/submissions/"

# time_field: the column of the QOBLIB summary used as "time" (QvsC shows it only for instances at
# target, and never as a time *to* target unless the column is "Time to Solution").
SUBMISSIONS = {
    # ---------------------------------------------------------------- quantum hardware
    "20250115_QAOA_Egger": dict(
        method="QAOA p = 1 + classical post-processing", paradigm="hybrid",
        authors=["D. Egger (IBM Quantum)"], hardware="ibm_fez (IBM Heron) + laptop",
        budget="5 runs", reference="https://github.com/eggerdj/independent_set_benchmarking",
        time_field="Total Runtime", source="reported (QOBLIB)", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Samples of the QPU are classically post-processed (QOBLIB workflow, "
             "step 3), hence hybrid. No solution files: values as reported."),
    "20260611_QAOA_ibm_boston_Montanez": dict(
        method="Reductions + QAOA (largest valid sample)", paradigm="hybrid",
        authors=["A. Montañez-Barrera"], hardware="ibm_boston (IBM Heron)",
        budget="20,000 shots", reference="https://github.com/alejomonbar/qoblib-solutions",
        time_field="Total Runtime", source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Exact degree-0/1 reductions, degree-2 folding and a heuristic pruning "
             "shrink the graph before QAOA; samples are unfolded and only valid sets kept (no repair; 221 of "
             "20,000 shots valid)."),
    "20260624_QctrlSolver_Maller": dict(
        method="Q-CTRL Fire Opal QAOA solver", paradigm="hybrid",
        authors=["K. Maller (Q-CTRL)"], hardware="ibm_boston (IBM Heron)",
        budget="1 run, 16 iterations × 8,192 shots",
        reference="https://docs.q-ctrl.com/fire-opal/execute/run-algorithms/solve-optimization-problems/fire-opal-qaoa-solver",
        time_field="Total Runtime", time_unit=60, source="published solutions, rechecked",
        technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Listed as hybrid because the solver post-processes the measured bit "
             "strings with a greedy bit-flip pass (Sachdeva et al., arXiv:2406.01743, Sec. II, 'Classical "
             "post-processing'). Runtimes reported in minutes, converted to seconds."),
    "20260630_Qunova_Lee": dict(
        method="Qunova variational solver (log-encoded circuit + classical acceptance)", paradigm="hybrid",
        authors=["J. R. Lee (Qunova Computing)"], hardware="ibm_fez or ibm_marrakesh (IBM Heron) with ibm_miami (IBM Nighthawk) + Intel i9-14900K",
        budget="5 runs", reference="QOBLIB submission 2026-06-30", time_field="Total Runtime",
        source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. A classical initial solution is improved by re-assignments proposed by "
             "the circuit and accepted classically (QOBLIB workflow), hence hybrid."),
    "20260709_JIJ": dict(
        method="JIJ SQOA solver (with pre- and post-processing)", paradigm="hybrid",
        authors=["K. Sato, H. Matsuyama, Y. Nakano, K. Nishimura, Y. Yamashiro (JIJ)"],
        hardware="ibm_boston (IBM Heron) + Apple M4", budget="10 runs",
        reference="https://ieeexplore.ieee.org/document/11250318", time_field="Total Runtime",
        source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. The authors state classical pre- and post-processing. Runtimes are "
             "averages over the runs."),
    "20260711_Aqarios_Optimizer": dict(
        method="Iterative warm-start QAOA with XY mixers (Aqarios)", paradigm="hybrid",
        authors=["D. Bucher (Aqarios)"], hardware="ibm_fez (IBM Heron) + MacBook Pro M5",
        budget="5 runs × 10 iterations × 500 shots", reference="https://arxiv.org/abs/2604.02083",
        time_field="Time to Solution", source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Classical preprocessing (simplicial and pendant vertices, clique "
             "constraints) and greedy post-processing of the samples. Time to solution averaged over runs."),
    "20260730_Parity_Twine_Optimizer": dict(
        method="Parity Twine Optimizer (QAOA p = 1 + post-processing)", paradigm="hybrid",
        authors=["ParityQC Team"], hardware="ibm_fez (IBM Heron, 100,000 shots) + Apple M3",
        budget="5 runs", reference="https://parityqc.com/products/parity-twine-optimizer",
        time_field="Time to Solution", source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Samples are classically post-processed (QOBLIB workflow, step 3)."),
    "20260804_HSQC_Hegade": dict(
        method="HSQC (Kipu Quantum)", paradigm="hybrid",
        authors=["N. N. Hegade (Kipu Quantum)"], hardware="ibm_aachen (IBM Heron r3) + Apple M5 Max",
        budget="5 runs", reference="https://arxiv.org/abs/2505.08663", time_field="Total Runtime",
        source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Hybrid sequential quantum computing: quantum sampling alternated "
             "with classical optimisation (method papers arXiv:2405.13898, 2505.08663)."),
    "20260907_QAOA_Vivek": dict(
        method="Reductions + QAOA marginals, greedy (IBM)", paradigm="hybrid",
        authors=["V. Dixit, V. Kumar, K. Ohno, A. Maldonado Romo (IBM Research), L. Bowden (Woodside Energy)"],
        hardware="IBM Heron r3, Heron r2 and Nighthawk r1 QPUs (one per instance) + 32-core VM", budget="10 runs",
        reference="https://arxiv.org/abs/2609.00881", time_field="Total Runtime",
        source="published solutions, rechecked", technology="superconducting (IBM)",
        note="QOBLIB: Quantum Hardware. Classical reductions fix vertices; QAOA marginals choose the next "
             "vertex, which is added greedily (QOBLIB workflow)."),
    # ---------------------------------------------------------------- quantum simulators
    "20260611_QAOA_AerMPS_Montanez": dict(
        method="Reductions + QAOA p = 15 (MPS simulator)", paradigm="hybrid",
        authors=["A. Montañez-Barrera"], hardware="Qiskit Aer MPS simulator (classical CPU)",
        budget="2,000 shots", reference="https://github.com/alejomonbar/qoblib-solutions",
        time_field="Total Runtime", source="published solutions, rechecked", technology="simulator",
        note="QOBLIB: Quantum Simulator (a classical computer simulates the circuit)."),
    "20260831_VQE_Dasgupta": dict(
        method="CVaR-VQE + greedy repair and local search (MPS simulator)", paradigm="hybrid",
        authors=["K. Dasgupta, S. Mukherjee, D. Verma, S. S. K. Sajja, A. Singh, D. Phan, J. Kalagnanam (IBM Research)"],
        hardware="Qiskit Aer MPS simulator on Apple M1 Pro", budget="6 runs × 10 trials × 100,000 shots",
        reference="https://arxiv.org/abs/2606.28866", time_field="Total Runtime",
        source="published solutions, rechecked", technology="simulator",
        note="QOBLIB: Quantum Simulator. Samples are repaired greedily and improved by local search."),
    "20260902_QAOA_TheStructure": dict(
        method="QAOA p ≤ 3, best sample (Qiskit Aer simulator)", paradigm="quantum",
        authors=["The Structure"], hardware="Qiskit Aer on 4 vCPU (classical CPU)",
        budget="10 restarts × 3 depths × 4,096 shots", reference="https://arxiv.org/abs/1411.4028",
        time_field="Total Runtime", source="published solutions, rechecked", technology="simulator",
        note="QOBLIB: Quantum Simulator. Plain QAOA, best sample kept: quantum algorithm, simulated classically."),
    "20260308_Arvak_Hinderink": dict(
        method="Arvak PCE (qubit-compressed variational, statevector simulator)", paradigm="hybrid",
        authors=["D. Hinderink (hiq-lab)"], hardware="Apple M3 Pro (statevector simulation)",
        budget="1 run", reference="https://arvak.io", time_field="Total Runtime",
        source="published solutions, rechecked", technology="simulator",
        note="QOBLIB: Quantum Simulator for farm and karate; its es60fst01 run on ibm_torino returned an invalid "
             "set (the author's own note), so that instance has no valid solution here."),
    # ---------------------------------------------------------------- classical
    "20250715_MIP_Schicker": dict(
        method="Gurobi (binary linear program)", paradigm="classical", authors=["M. Schicker (ZIB)"],
        hardware="Intel Xeon Gold 6338", budget="QOBLIB baseline", reference="https://arxiv.org/abs/2504.03832",
        time_field="Total Runtime", source="published solutions, rechecked", technology="CPU"),
    "20250715_Abs2_Schicker": dict(
        method="ABS2 (GPU QUBO solver)", paradigm="classical", authors=["M. Schicker (ZIB)"],
        hardware="4× NVIDIA A40", budget="QOBLIB baseline", reference="https://arxiv.org/abs/2504.03832",
        time_field="Total Runtime", source="reported (QOBLIB)", technology="GPU"),
    "20250627_Quicopt_Bode": dict(
        method="Quicopt 2025 (mean-field AOA, quantum-inspired)", paradigm="classical",
        authors=["T. Bode"], hardware="Apple M1 Pro", budget="QOBLIB submission",
        reference="https://doi.org/10.1103/PRXQuantum.4.030335", time_field="Total Runtime",
        source="published solutions, rechecked", technology="CPU"),
    "20260813_Quicopt_Bode": dict(
        method="Quicopt v0.1 (mean-field AOA, quantum-inspired)", paradigm="classical",
        authors=["T. Bode"], hardware="AMD EPYC-Rome, 1 core", budget="QOBLIB submission",
        reference="https://doi.org/10.1103/PRXQuantum.4.030335", time_field="Total Runtime",
        source="published solutions, rechecked", technology="CPU"),
    "20260709_SA_QBridge": dict(
        method="GPU-parallel simulated annealing + repair (Q-Bridge)", paradigm="classical",
        authors=["Q-Bridge Team"], hardware="Apple M5 Max (CPU backend)", budget="QOBLIB submission",
        reference="QOBLIB submission 2026-07-09", time_field="Total Runtime",
        source="published solutions, rechecked", technology="CPU"),
    "20260806_ParallelILS_Hegade": dict(
        method="Cooperative parallel ILS (Kipu Quantum, classical)", paradigm="classical",
        authors=["N. N. Hegade (Kipu Quantum)"], hardware="Apple M5 Max, 18 cores", budget="QOBLIB submission",
        reference="QOBLIB submission 2026-08-06", time_field="Total Runtime",
        source="published solutions, rechecked", technology="CPU"),
    "20261102_NuMVC_Canli": dict(
        method="NuMVC local search (vertex cover)", paradigm="classical", authors=["Canli"],
        hardware="Apple M5 Pro, 1 thread per run", budget="QOBLIB submission",
        reference="https://doi.org/10.1613/jair.3907", time_field="Total Runtime",
        source="published solutions, rechecked", technology="CPU"),
}


def num(v):
    try:
        return float(str(v).strip())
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
    idx = load_index()
    graphs = {}
    base = a.qoblib / "07-independentset" / "submissions"
    for sub, meta in SUBMISSIONS.items():
        rows = []
        for summ in sorted((base / sub).glob("*/*_summary.csv")):
            for r in csv.DictReader(open(summ, encoding="utf-8", errors="replace")):
                name = summ.parent.name  # the folder; "Problem" is sometimes decorated (e.g. "es60fst01 MIS")
                if name not in idx:
                    print(f"  {sub}: skip unknown instance {name}")
                    continue
                if name not in graphs:
                    graphs[name] = read_dimacs(instance_path(idx[name]))
                files = sorted(summ.parent.glob("*.sol")) + sorted(summ.parent.glob("solutions/*.sol"))
                best, n_valid = [], 0
                for f in files:
                    v = verify(graphs[name], read_solution(f))
                    if v.valid:
                        n_valid += 1
                        sol = sorted(read_solution(f))
                        if len(sol) > len(best):
                            best = sol
                t = num(r.get(meta["time_field"]))
                q = num(r.get("QPU Runtime"))
                unit = meta.get("time_unit", 1)
                rows.append(dict(instance=name, solution=" ".join(map(str, best)), size=len(best) if best else "",
                                 solution_files=len(files), valid_files=n_valid,
                                 reported_value=r["Best Objective Value"].strip(), runs=r["# Runs"].strip(),
                                 successful_runs=r["# Successful Runs"].strip(),
                                 time_s="" if t is None else round(t * unit, 4),
                                 qpu_s="" if q is None else round(q * unit, 4)))
        # a summary file may hold several rows (one per run) for the same instance: keep one row per
        # instance, the one with the best reported value (the solution files are the same folder's)
        keep = {}
        for r in rows:
            k = r["instance"]
            if k not in keep or (num(r["reported_value"]) or 0) > (num(keep[k]["reported_value"]) or 0):
                keep[k] = r
        rows = sorted(keep.values(), key=lambda r: r["instance"])
        od = REFERENCE_DIR / sub
        od.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        with gzip.GzipFile(od / "results.csv.gz", "wb", mtime=0) as gz:
            gz.write(buf.getvalue().encode("utf-8"))
        m = {k: v for k, v in meta.items() if k != "time_unit"}
        m["link"] = QOBLIB_URL + sub
        lines = ["# Imported from QOBLIB by problems/mis/scripts/import_qoblib_submissions.py; do not edit by hand.",
                 f"# QOBLIB commit {QOBLIB_COMMIT}, folder 07-independentset/submissions/{sub}", "[submission]"]
        lines += [f"{k} = {toml_value(v)}" for k, v in m.items()]
        (od / "meta.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        bad = sum(1 for r in rows if r["solution_files"] and not r["valid_files"])
        print(f"{sub}: {len(rows)} instances, {sum(1 for r in rows if r['solution'])} with a valid set"
              + (f", {bad} with solution files but none valid" if bad else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
