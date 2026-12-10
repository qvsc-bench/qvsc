"""Scaling curves of the K-SAT track on the MAX 3-SAT instances of Pelofske et al. (2023): the cost to reach the
optimum against the number of variables n (method: METRICS.md, "Scaling with N"; code: qvsc/scaling.py).

These are the only K-SAT instances with quantum data, and they have one instance per n (n = 6, ..., 22, clause
density 4): every interval below reflects the noise of the shots, not the spread between instances, and one hard
or easy instance moves a point. QvsC runs nothing on RandCSPBench, so there is no curve there.

Cost of one instance, in its unit:

* hardware (every published shot, problems/ksat/reference/pelofske2023/runs.csv.gz): S99 = ln 0.01 / ln(1 - p)
  shots, with p the share of optimal shots; one curve per device and depth p, the files of the same instance
  and depth pooled shot by shot. Only (device, p) with at least 5 sizes give a curve;
* noiseless QAOA with the published angles (reference/pelofske2023/ideal.csv, exact state-vector probabilities
  computed by QvsC): S99 from the exact probability of an optimal shot, at the depths that the hardware ran on
  at least 5 sizes. The fit stops before the first n where QvsC does not reproduce the approximation ratio that
  the authors publish for the same circuit (n = 21 and 22 today), since the circuit simulated there may not be
  theirs;
* QvsC's exhaustive search (one deterministic run): the time to enumerate all 2^n assignments, which proves the
  optimum, with the floor of classical times of qvsc/scaling.py (classical_floor).
"""

from __future__ import annotations

import csv
import gzip
import math
import tomllib

from .. import scaling as scal
from .registry import PROBLEM_DIR, REFERENCE_DIR

BASE = REFERENCE_DIR / "pelofske2023"
FAMILY = "pelofske"
FAMILY_TITLE = "MAX 3-SAT of Pelofske et al. 2023 (one instance per n, clause density 4)"
SHOTS = "shots (S99)"
PROOF = "s (time to prove the optimum)"
ALL = (0, 10 ** 6)
REPRODUCED = 5e-5      # the published ideal ratios have 4 decimals
EXHAUSTIVE = "2026-11-27_exhaustive_qvsc-baselines"


def hardware_instances(path=BASE / "runs.csv.gz") -> dict[tuple[str, int], list]:
    """{(device, p): [Instance(n, hits, shots)]}, the shot files of the same instance and depth pooled."""
    pool: dict[tuple[str, int, str], list[int]] = {}
    size: dict[str, int] = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            g = pool.setdefault((r["device"], int(r["p"]), r["name"]), [0, 0])
            g[0] += int(r["optimal_shots"])
            g[1] += int(r["shots"])
            size[r["name"]] = int(r["n"])
    out: dict[tuple[str, int], list] = {}
    for (dev, p, name), (hits, shots) in sorted(pool.items()):
        out.setdefault((dev, p), []).append(scal.Instance(n=size[name], name=name, hits=hits, shots=shots))
    return out


def ideal_instances(path=BASE / "ideal.csv") -> tuple[dict[int, list], dict[int, int | None]]:
    """({p: [Instance(n, value=S99 of the exact probability)]}, {p: first n not reproduced, or None})."""
    out: dict[int, list] = {}
    off: dict[int, int | None] = {}
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            p, n = int(r["p"]), int(r["n"])
            out.setdefault(p, []).append(scal.Instance(n=n, name=r["name"], value=scal.s99_p(float(r["p_optimal_qvsc"]))))
            if abs(float(r["ratio_published"]) - float(r["ratio_qvsc"])) > REPRODUCED:
                off[p] = n if off.get(p) is None else min(off[p], n)
            off.setdefault(p, None)
    return out, off


def exhaustive_instances(folder=PROBLEM_DIR / "submissions" / EXHAUSTIVE) -> list:
    """Time of the exhaustive search on each Pelofske instance (results.csv: total_time_s)."""
    path = folder / "results.csv"
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["instance"].startswith("pelofske_k3_n") and r.get("total_time_s"):
                out.append(scal.Instance(n=int(r["instance"].rsplit("n", 1)[1]), name=r["instance"],
                                         value=float(r["total_time_s"])))
    return out


def _curve(base: dict, unit: str, insts: list, hi: int = ALL[1], floor: float | None = None) -> dict:
    kind, groups = scal.by_size(insts)
    lo_hi = scal.floor_window(insts, floor, ALL[0], hi) if floor is not None else (ALL[0], hi)
    fit = scal.fit(insts, *lo_hi) if lo_hi else None
    pts, closed = scal.window(kind, groups, *(lo_hi or (ALL[0], hi)))
    d = dict(base, family=FAMILY, family_title=FAMILY_TITLE, unit=unit, kind=kind, points=scal.curve(insts),
             fits={"all": fit}, closed_at=closed, fit_sizes=len(pts), floor=floor,
             fit_from=lo_hi[0] if lo_hi and floor is not None else None, fit_to=hi if hi != ALL[1] else None)
    if kind == scal.SAMPLES:
        d["binomial"] = {"all": scal.binomial_fit(insts, *ALL)}
        d["bound"] = None if any(i.hits for i in insts) else scal.s99_p(3 / min(i.shots for i in insts))
    return d


def curves() -> list[dict]:
    """Every curve, in table order: hardware (by device, then p), noiseless at the same depths, exhaustive search."""
    if not (BASE / "runs.csv.gz").exists():
        return []
    hw = {k: v for k, v in hardware_instances().items() if len({i.n for i in v}) >= scal.MIN_POINTS}
    ideal, off = ideal_instances()
    out = []
    for (dev, p), insts in sorted(hw.items()):
        c = _curve(dict(id=f"pelofske2023:{dev}:p{p}", method=f"QAOA p = {p} on {dev}", paradigm="quantum",
                        source="published samples, rechecked",
                        protocol="angles per instance from noiseless simulation, p fixed", p=p, device=dev),
                   SHOTS, insts)
        f = c["fits"]["all"]
        same = scal.fit(ideal[p], f["n_min"], f["n_max"]) if f and p in ideal else None
        aligned = same and (same["n_min"], same["n_max"]) == (f["n_min"], f["n_max"])
        c["noiseless_same_n"] = same["b"] if aligned else None
        out.append(c)
    for p in sorted({p for _, p in hw}):
        if len(ideal.get(p, [])) >= scal.MIN_POINTS:
            hi = off[p] - 1 if off.get(p) else ALL[1]
            out.append(_curve(dict(id=f"pelofske2023:ideal-p{p}", method=f"QAOA p = {p}, published angles, noiseless "
                                   "(exact probabilities computed by QvsC)", paradigm="quantum (simulator)",
                                   source="verified, re-run", protocol="published angles, p fixed", p=p, device=""),
                              SHOTS, ideal[p], hi=hi))
    ex = exhaustive_instances()
    if ex:
        meta = tomllib.loads((PROBLEM_DIR / "submissions" / EXHAUSTIVE / "submission.toml").read_text(encoding="utf-8"))
        out.append(_curve(dict(id=EXHAUSTIVE, method=meta["submission"]["method"], paradigm="classical",
                               source="verified, re-run", protocol="–", p=None, device=""),
                          PROOF, ex, floor=scal.classical_floor(ex)))
    return out


# ------------------------------------------------------------------ Markdown

def _ci(c, fmt=".3f"):
    return f" [{c[0]:{fmt}}, {c[1]:{fmt}}]" if c else ""


def _ms(x: float) -> str:
    return f"{x * 1000:.3g} ms" if x < 1 else f"{x:.3g} s"


def fit_cell(c: dict) -> str:
    f = c["fits"]["all"]
    if f:
        return f"{f['b']:.3f}{_ci(f['ci'])}" + (" (unstable)" if f["unstable"] else "")
    if c.get("floor") is not None:
        if c.get("fit_from") is None:
            return f"– (every time under {_ms(c['floor'])})"
        return f"– (fewer than 5 sizes with a time of at least {_ms(c['floor'])})"
    return "– (fewer than 5 sizes in the window)"


def table_markdown(curve_list: list[dict]) -> list[str]:
    L = ["| Method | Paradigm | Unit | b per variable [95% interval] | n of the fit | Noiseless b, same n | "
         "Stopped at | Sizes | Largest finite cost | Binomial check b_bin [95% interval] |",
         "|:--|:--|:--|:--|:--|--:|--:|:--|--:|:--|"]
    for c in curve_list:
        f, pts = c["fits"]["all"], c["points"]
        finite = [p["median"] for p in pts if p["median"] is not None and math.isfinite(p["median"])]
        big = (_ms(max(finite)) if c["unit"] == PROOF else f"{max(finite):,.3g}") if finite else "–"
        if c.get("bound"):
            big = f"> {c['bound']:,.0f} (no optimal shot)"
        bf = (c.get("binomial") or {}).get("all")
        bin_txt = f"{bf['b']:.3f}{_ci(bf['ci'])} (n {bf['n_min']}–{bf['n_max']})" if bf else "–"
        n_fit = f"{f['n_min']}–{f['n_max']}" if f else "–"
        stop = c["closed_at"] or (f"{c['fit_to'] + 1} (not reproduced)" if c.get("fit_to") else "–")
        sizes = f"{len(pts)} (n {pts[0]['n']}–{pts[-1]['n']})" if pts else "–"
        same = f"{c['noiseless_same_n']:.3f}" if c.get("noiseless_same_n") else "–"
        L.append(f"| {c['method']} | {c['paradigm']} | {c['unit']} | {fit_cell(c)} | {n_fit} | {same} | {stop} | "
                 f"{sizes} | {big} | {bin_txt} |")
    return L


def markdown(curve_list: list[dict]) -> list[str]:
    if not curve_list:
        return []
    return ["## Scaling of the cost to target (instances of Pelofske et al. 2023)", "",
            "![Cost to the optimum against n, K-SAT](../../docs/figures/ksat-scaling.svg)", "",
            "Cost to reach the optimum (the maximum number of satisfied clauses) against the number of variables n, "
            "with its exponential fit cost ∝ b^n (b per variable; method: [METRICS.md](../../METRICS.md#scaling-with-n), "
            "code: `qvsc/ksat/curves.py`). **One instance per n**: the intervals reflect the noise of the shots, not "
            "the spread between instances, and a single easy or hard formula moves a point. Hardware rows: S99 = "
            "ln(0.01) / ln(1 − p) shots, p = share of the published shots of that device and depth that are optimal, "
            "one curve per device and depth p with at least 5 sizes. The angles of each instance were optimized in "
            "noiseless simulation, not on the device, and the depth p does not grow with n: the curve is that "
            "protocol's, not the best QAOA can do (Rønnow et al., Science "
            "345, 420 (2014), Sec. IV A). Noiseless rows: the same circuits (published angles) simulated exactly by "
            "QvsC; the fit stops before the first n where the simulation does not reproduce the approximation ratio "
            "published by the authors (n = 21 and 22: see the tables of the QAOA hardware track). Exhaustive search: "
            "the time to enumerate all 2^n assignments, which proves the optimum; fitted only from "
            f"{scal.FLOOR_S * 1000:g} ms and {scal.OVERHEAD_FACTOR} times its smallest time (below that the time is "
            "start-up and timer resolution). *Noiseless b, same n*: the fit of the noiseless row of the same depth "
            "over the same sizes as the hardware fit, so that the two differ only by the device. *Stopped at*: the "
            "first n where the instance has fewer than 5 optimal "
            "shots. *Binomial check*: a logistic fit of every shot over all n, the zero-hit sizes included. Shots "
            "and seconds are different units: compare b only within one unit.", ""] + table_markdown(curve_list)
