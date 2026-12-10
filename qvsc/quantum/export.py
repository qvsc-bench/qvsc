"""Write QvsC instances as the cost function a quantum device minimises (JSON, one file per instance).

    python -m qvsc.quantum.export mis --track quantum-scale --out hamiltonians/
    python -m qvsc.quantum.export maxcut --names reg3-n20-s1 heavyhex-d3-pm1-s1 --out hamiltonians/
    python -m qvsc.quantum.export labs --max-variables 40 --out hamiltonians/
    python -m qvsc.quantum.export marketsplit --track solved --max-variables 30 --out hamiltonians/
    python -m qvsc.quantum.export ksat --track qaoa-hardware --instances data/ksat --out hamiltonians/

Each file holds the same function twice: over binary variables (QUBO, or a higher-order polynomial for
K-SAT and LABS) and over spins z_q = 1 - 2 x_q (Ising: z = +1 for x = 0, the eigenvalue of Pauli Z on
|0>). Terms are [coefficient, [variables]] with 0-based variables. `target.cost` is the value of the
function at the instance's target (best known or proven value), so a sample with cost <= target.cost
reaches the target. The simulated rows of QvsC use exactly these functions (qvsc/quantum/problems.py),
so a hardware run of an exported file and the simulated row are runs of the same Hamiltonian.

Submissions do not use these files: a solution is still the instance's own solution file (vertices,
cut side, assignment, sequence, x), checked by the problem's verifier.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from pathlib import Path

from .hamiltonian import Poly
from .problems import MIS_PENALTY, ksat_poly, labs_poly, marketsplit_poly, maxcut_poly, mis_poly

FORMAT = "qvsc-hamiltonian-1"
SPIN_CONVENTION = "z_q = 1 - 2 x_q (z = +1 for x = 0, eigenvalue of Pauli Z on |0>)"


def _sites(path: Path) -> list[list[int]] | None:
    """Atom positions (square-lattice sites) of a rydberg-udg graph, from its comment line."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("c"):
                break
            m = re.match(r"c sites \(vertex x y\):\s*(.*)$", line.strip())
            if m:
                pts = {}
                for tok in m.group(1).split():
                    v, xy = tok.split(":")
                    x, y = xy.split(",")
                    pts[int(v)] = [int(x), int(y)]
                return [pts[v] for v in sorted(pts)]
    return None


def _record(problem: str, name: str, poly: Poly, variables: str, encoding: str, target: dict | None,
            extra: dict | None = None) -> dict:
    rec = {"format": FORMAT, "problem": problem, "instance": name, "n_variables": poly.n,
           "variables": variables, "objective": "minimise", "encoding": encoding,
           "binary": poly.to_binary().to_json(), "spin": poly.to_spin().to_json(),
           "spin_convention": SPIN_CONVENTION, "degree": poly.degree}
    if target is not None:
        rec["target"] = target
    rec.update(extra or {})
    return rec


def export_mis(names, track, max_vars):
    from qvsc.mis.graph import read_dimacs
    from qvsc.mis.registry import instance_path, load_index
    for name, row in sorted(load_index().items()):
        if not _wanted(name, row["tracks"], row["n"], names, track, max_vars):
            continue
        path = instance_path(row)
        if not path.exists():
            raise SystemExit(f"{name}: {path} missing (graphs that are not redistributed: python -m qvsc.mis.fetch)")
        g = read_dimacs(path)
        extra = {}
        if row["family"] == "rydberg-udg":
            sites = _sites(path)
            if sites:
                extra["positions"] = {"unit": "lattice spacing", "sites": sites,
                                      "graph": "edges between nearest and diagonal neighbours"}
        yield _record("mis", name, mis_poly(g),
                      "x_q = 1: vertex q+1 of the instance file is in the set",
                      f"-sum_q x_q + {MIS_PENALTY:g} * sum over edges x_u x_v (penalty {MIS_PENALTY:g} > 1: the "
                      "minima are the maximum independent sets)",
                      {"problem_value": row["best_known"], "cost": -row["best_known"],
                       "meaning": "independent set of size best_known"
                                  + (" (proven optimal)" if row["status"] == "optimal" else "")}, extra)


def export_maxcut(names, track, max_vars):
    from qvsc.maxcut.graph import read_maxcut
    from qvsc.maxcut.registry import instance_path, load_index, target
    for name, row in sorted(load_index().items()):
        if not _wanted(name, row["tracks"], row["n"], names, track, max_vars):
            continue
        t = target(row)
        yield _record("maxcut", name, maxcut_poly(read_maxcut(instance_path(row))),
                      "x_q = 1: vertex q+1 of the instance file is on side 1",
                      "minus the cut weight: -sum over edges w_uv (x_u + x_v - 2 x_u x_v)",
                      None if t is None else {"problem_value": t, "cost": -t, "meaning": "cut of weight target"})


def export_ksat(names, track, max_vars, instances: Path | None):
    from qvsc.ksat.cnf import read_cnf
    from qvsc.ksat.registry import instance_file, load_index, target_known, target_unsat
    if instances is None:
        raise SystemExit("ksat: give --instances (the folder of python -m qvsc.ksat.fetch --out ...)")
    for name, row in sorted(load_index().items()):
        if not _wanted(name, row["tracks"], row["n"], names, track, max_vars):
            continue
        tgt = None
        if target_known(row):
            u = target_unsat(row)
            tgt = {"problem_value": u, "cost": u, "meaning": "unsatisfied clauses at the target (0 = satisfiable)"}
        yield _record("ksat", name, ksat_poly(read_cnf(instance_file(instances, row))),
                      "x_q = 1: variable q+1 of the CNF file is true",
                      "number of unsatisfied clauses (a clause of k literals gives a term of degree up to k)", tgt)


def export_labs(names, track, max_vars):
    from qvsc.labs.registry import load_index, parse_name
    for name, row in sorted(load_index().items(), key=lambda kv: (kv[1]["family"], int(kv[1]["n"]))):
        n, skew = parse_name(name)
        if skew:
            continue           # skew-symmetric sequences are a constrained subspace: not exported yet
        tracks = row["tracks"] if isinstance(row["tracks"], list) else row["tracks"].split(";")
        if not _wanted(name, tracks, n, names, track, max_vars):
            continue
        e = int(row["best_known"])
        yield _record("labs", name, labs_poly(n), "x_q = 1: s_q = -1 (s_q = 1 - 2 x_q), q = 0..N-1",
                      "E(s) = sum_{k=1}^{N-1} C_k(s)^2, C_k = sum_i s_i s_{i+k} (terms of degree 2 and 4)",
                      {"problem_value": e, "cost": e, "meaning": "energy of the best known sequence"
                       + (" (proven optimal)" if row.get("status") == "optimal" else "")})


def export_marketsplit(names, track, max_vars):
    from qvsc.marketsplit.instance import read_instance
    from qvsc.marketsplit.registry import instance_path, load_index
    for name, row in sorted(load_index().items()):
        tracks = row["tracks"] if isinstance(row["tracks"], list) else row["tracks"].split(";")
        if not _wanted(name, tracks, int(row["n"]), names, track, max_vars):
            continue
        yield _record("marketsplit", name, marketsplit_poly(read_instance(instance_path(name, row["family"]))),
                      "x_q = 1: column q+1 of A is selected",
                      "sum_i (b_i - sum_q a_iq x_q)^2, without slack variables",
                      {"problem_value": 0, "cost": 0, "meaning": "A x = b (every instance is feasible)"})


def _wanted(name, tracks, n, names, track, max_vars) -> bool:
    if names and name not in names:
        return False
    if track and track not in tracks:
        return False
    if max_vars is not None and int(n) > max_vars:
        return False
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write QvsC instances as Hamiltonians (JSON).")
    ap.add_argument("problem", choices=["mis", "maxcut", "ksat", "labs", "marketsplit"])
    ap.add_argument("--names", nargs="+", help="instance names (default: all)")
    ap.add_argument("--track", help="only the instances of this track")
    ap.add_argument("--max-variables", type=int, help="only instances with at most this many variables")
    ap.add_argument("--instances", type=Path, help="K-SAT only: folder of the downloaded formulas")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--gzip", action="store_true", help="write .json.gz")
    a = ap.parse_args(argv)
    gen = {"mis": export_mis, "maxcut": export_maxcut, "labs": export_labs, "marketsplit": export_marketsplit}
    it = (export_ksat(a.names, a.track, a.max_variables, a.instances) if a.problem == "ksat"
          else gen[a.problem](a.names, a.track, a.max_variables))
    out = a.out / a.problem
    out.mkdir(parents=True, exist_ok=True)
    k = 0
    for rec in it:
        text = json.dumps(rec, separators=(",", ":"))
        if a.gzip:
            with gzip.open(out / f"{rec['instance']}.json.gz", "wt", encoding="utf-8") as fh:
                fh.write(text)
        else:
            (out / f"{rec['instance']}.json").write_text(text, encoding="utf-8")
        k += 1
    print(f"{k} instance(s) written to {out}")
    return 0 if k else 1


if __name__ == "__main__":
    raise SystemExit(main())
