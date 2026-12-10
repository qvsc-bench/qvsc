"""Check the simulator against simulation results that other authors published.

    python -m qvsc.quantum.published --pelofske data/ksat/pelofske2023/zenodo
    python -m qvsc.quantum.published --qokit QAOA_with_fixed_parameters_p_opt.json --max-n 20

Pelofske, Bärtschi, Golden & Eidenbenz (arXiv:2306.03238; data Zenodo 10.5281/zenodo.8201693, file
`problems.md`) give, for each of their 17 MAX 3-SAT instances and each depth p = 1..20, the QAOA angles
they trained and the ideal approximation ratio <satisfied clauses> / max_obj those angles reach. Their
circuit is exp(-i beta B) exp(-i gamma C) per layer with C = satisfied clauses; with QvsC's cost
(unsatisfied clauses U = m - C) the same circuit is qaoa_state(-U, gammas, betas), up to a global phase.
The ratios are printed with 4 decimals, so the check allows 5e-5. On 2026-12-10 the 259 (instance, p)
pairs with n = 6..20 agree; the 8 pairs with n = 21 and 22 (p = 1..4) do not, by 4e-4 to 9e-3 in both
directions, although the formulas match the published ones (hashes) and their optimum (max_obj): the
paper does not say how those angles and ratios were obtained. CI checks n <= 20.

QOKit (github.com/jpmorganchase/QOKit, Apache-2.0), file qokit/assets/QAOA_with_fixed_parameters_p_opt.json,
gives for LABS, N = 10..40, the fixed parameters of Shaydulin et al. (Sci. Adv. 10, eadm6761, 2024) and
the probability of measuring an optimal sequence with them ("overlap transferred"). QOKit's phase layer
is exp(-i gamma E / 2). The check allows a relative difference of 1e-6.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from .problems import labs_diagonal, unsat_diagonal
from .statevector import probabilities, qaoa_state


def check_pelofske(problems: dict, max_n: int = 22, max_p: int = 20, tol: float = 5e-5):
    """Rows (n, p, published ratio, QvsC ratio, probability of an optimal assignment, ok)."""
    rows = []
    for n in sorted(problems):
        if n > max_n:
            continue
        d = problems[n]
        unsat = unsat_diagonal(d["cnf"]).astype(np.float64)
        sat = d["cnf"].m - unsat
        if sat.max() != d["max_obj"]:
            raise ValueError(f"n = {n}: max satisfied clauses {sat.max()} != published max_obj {d['max_obj']}")
        for p, (ang, score) in enumerate(zip(d["angles"], d["scores"]), start=1):
            if p > max_p:
                break
            betas, gammas = ang[:p], ang[p:]
            pr = probabilities(qaoa_state(-unsat, gammas, betas))
            ratio = float(pr @ sat) / d["max_obj"]
            popt = float(pr[sat == d["max_obj"]].sum())
            rows.append((n, p, score, ratio, popt, abs(ratio - score) <= tol))
    return rows


def check_qokit(data: dict, max_n: int = 20, tol: float = 1e-6):
    """Rows (N, p, published probability, QvsC probability, ok)."""
    rows = []
    by_n: dict[int, list] = {}
    for v in data.values():
        if v["N"] <= max_n:
            by_n.setdefault(v["N"], []).append(v)
    for n in sorted(by_n):
        e = labs_diagonal(n).astype(np.float64)
        opt = e == e.min()
        for v in sorted(by_n[n], key=lambda v: v["p"]):
            pr = probabilities(qaoa_state(e, [g / 2 for g in v["gamma"]], v["beta"]))
            got = float(pr[opt].sum())
            want = float(v["overlap transferred"])
            rows.append((n, v["p"], want, got, abs(got - want) <= tol * want))
    return rows


def pelofske_text(path: Path) -> str:
    """problems.md from a file, a zip, or a folder holding either (e.g. data/ksat/pelofske2023, where
    python -m qvsc.ksat.fetch keeps the Zenodo download)."""
    import zipfile
    from qvsc.ksat.fetch import _pelofske_problems_text
    path = Path(path)
    if path.is_dir() and not any(p for p in path.rglob("problems.md") if "__MACOSX" not in p.parts):
        for z in sorted(path.rglob("*")):
            if z.is_file() and zipfile.is_zipfile(z):
                try:
                    return _pelofske_problems_text(z, z)
                except SystemExit:
                    continue
    return _pelofske_problems_text(path, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--pelofske", type=Path, help="problems.md, the Zenodo zip, or a folder that contains it")
    ap.add_argument("--qokit", type=Path, help="QOKit's QAOA_with_fixed_parameters_p_opt.json")
    ap.add_argument("--max-n", type=int, default=None, help="largest instance (default: 22 Pelofske, 20 QOKit)")
    a = ap.parse_args(argv)
    bad = 0
    if a.pelofske:
        from qvsc.ksat.sources import parse_pelofske_problems
        t = time.time()
        rows = check_pelofske(parse_pelofske_problems(pelofske_text(a.pelofske)), max_n=a.max_n or 22)
        worst = max(abs(r[3] - r[2]) for r in rows)
        bad += sum(not r[5] for r in rows)
        print(f"Pelofske et al. 2023: {len(rows)} (instance, p) pairs, largest |QvsC - published| ratio "
              f"{worst:.2e}, {sum(not r[5] for r in rows)} outside 5e-5 ({time.time() - t:.0f} s)")
        for r in rows:
            if not r[5]:
                print(f"  MISMATCH n={r[0]} p={r[1]}: published {r[2]}, QvsC {r[3]:.6f}")
    if a.qokit:
        t = time.time()
        rows = check_qokit(json.loads(a.qokit.read_text()), max_n=a.max_n or 20)
        worst = max(abs(r[3] - r[2]) / r[2] for r in rows)
        bad += sum(not r[4] for r in rows)
        print(f"QOKit LABS: {len(rows)} (N, p) pairs, largest relative difference {worst:.2e}, "
              f"{sum(not r[4] for r in rows)} outside 1e-6 ({time.time() - t:.0f} s)")
        for r in rows:
            if not r[4]:
                print(f"  MISMATCH N={r[0]} p={r[1]}: published {r[2]}, QvsC {r[3]}")
    if not (a.pelofske or a.qokit):
        ap.error("give --pelofske and/or --qokit")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
