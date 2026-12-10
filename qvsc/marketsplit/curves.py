"""Scaling curves of the Market Split track: the time to a solution of A x = b against the number of rows m
(method: METRICS.md, "Scaling with N"; code: qvsc/scaling.py). The number of variables is n = 10 (m - 1), so a
factor b per row is a factor b^(1/10) per variable.

One curve per row of the leaderboard and family of instances; families are never pooled, since m grows at fixed
construction only inside one:

* QOBLIB random (m = 3-7): b is half the row sums, a solution was found by solvers;
* QOBLIB planted (m = 8-15): b comes from a planted x, which QOBLIB publishes;
* hidden (m = 10-15): planted by QvsC, the planted x kept secret.

Each instance has one run: its time to a solution, or +inf when the row attempted it and did not find one
(time limit, or reported not solved). A curve is the median over the 12 instances of each m. A published row
counts only up to the first m where it does not report every instance, since a median over the instances it
chose to run is not a median over the family. Rows with no solved instance, or with one complete m only, have no
curve; curves() lists them, with the reason, in `left_out`.

Times are the rows' own (QvsC runs: 1 thread, time limit 3,600 s; QOBLIB rows: the authors' hardware and
budget), so curves of different rows differ by hardware and implementation as well as by algorithm. A time is
fitted only from the floor of qvsc/scaling.py (classical_floor), raised to 10 times the row's timer resolution
(time_resolution: 1 s for the QOBLIB rows that report whole seconds, 50 ms for QvsC's solvediophant runs).
"""

from __future__ import annotations

import math

from .. import protocol
from .. import scaling as scal

UNIT = "s (time to a solution)"
FAMILIES = [("qoblib/random", "QOBLIB random (m 3–7)"),
            ("qoblib/planted", "QOBLIB planted (m 8–15)"),
            ("hidden", "Hidden planted (m 10–15)")]
FAMILY_TITLES = dict(FAMILIES)
ALL = (0, 10 ** 6)


def family(r: dict) -> str:
    return f"{r['family']}/{r['generator']}" if r["family"] == "qoblib" else r["family"]


def resolution(e) -> float:
    """Timer resolution of a row in seconds (time_resolution of its meta; 0 when not stated, i.e. finer than
    the 10 ms floor)."""
    return float(e.meta.get("time_resolution") or 0)


def instances(e, idx: dict, fam: str) -> tuple[list, str | None]:
    """(Instances of the curve of row e on family fam, reason when there is no curve)."""
    by_m: dict[int, list[str]] = {}
    for name, r in idx.items():
        if family(r) == fam:
            by_m.setdefault(r["m"], []).append(name)
    att = e.attempted()
    out, sizes = [], 0
    for m in sorted(by_m):
        names = by_m[m]
        done = [n for n in names if n in att]
        if len(done) < len(names):
            if not sizes:
                return [], (f"attempted {len(done)} of the {len(names)} instances at m = {m}" if done
                            else "not run on this family")
            break
        untimed = [n for n in names if e.at_target(n) and n not in e.tts]
        if untimed:
            if not sizes:
                return [], f"solved without a reported time at m = {m}"
            break
        out += [scal.Instance(n=m, name=n, runs=(e.tts[n] if e.at_target(n) else math.inf,)) for n in names]
        sizes += 1
    if not any(math.isfinite(i.runs[0]) for i in out):
        return [], "no instance solved"
    if sizes < 2:
        return [], f"one complete m only (m = {out[0].n})"
    return out, None


def _curve(base: dict, fam: str, insts: list, floor: float, res: float) -> dict:
    kind, groups = scal.by_size(insts)
    lo_hi = scal.floor_window(insts, floor, *ALL)
    fit = scal.fit(insts, *lo_hi) if lo_hi else None
    pts, closed = scal.window(kind, groups, *(lo_hi or ALL))
    return dict(base, family=fam, family_title=FAMILY_TITLES[fam], unit=UNIT, kind=kind, points=scal.curve(insts),
                fits={"all": fit}, closed_at=closed, fit_sizes=len(pts), floor=floor,
                fit_from=lo_hi[0] if lo_hi else None, time_resolution=res)


def curves(entries, idx: dict) -> dict:
    """{"curves": [...], "left_out": [{method, family, reason}]}, in family order, then paradigm and method."""
    out, left = [], []
    for e in entries:
        base = dict(id=e.id, method=e.meta.get("method", e.id), paradigm=protocol.paradigm_label(e.meta),
                    source=e.source, hardware=e.meta.get("hardware", ""))
        per_fam = {}
        for fam, _ in FAMILIES:
            insts, why = instances(e, idx, fam)
            if why:
                if why != "not run on this family":
                    left.append(dict(id=e.id, method=base["method"], paradigm=base["paradigm"], family=fam,
                                     reason=why))
                continue
            per_fam[fam] = insts
        if not per_fam:
            continue
        every = [i for v in per_fam.values() for i in v]
        res = resolution(e)
        floor = max(scal.classical_floor(every), scal.OVERHEAD_FACTOR * res)
        out += [_curve(base, fam, insts, floor, res) for fam, insts in per_fam.items()]
    order = {k: i for i, (k, _) in enumerate(FAMILIES)}
    key = lambda c: (order[c["family"]], c["paradigm"], c["method"])  # noqa: E731
    return {"curves": sorted(out, key=key), "left_out": sorted(left, key=key)}


# ------------------------------------------------------------------ Markdown

def _ci(c, fmt=".2f"):
    return f" [{c[0]:{fmt}}, {c[1]:{fmt}}]" if c else ""


def seconds(x: float, res: float = 0) -> str:
    if x == 0:
        return f"< {seconds(res)}" if res else "< 1 ms"
    return f"{x * 1000:.3g} ms" if x < 1 else (f"{x:,.0f} s" if x >= 100 else f"{x:.3g} s")


def fit_cell(c: dict) -> str:
    f = c["fits"]["all"]
    if f:
        return f"{f['b']:.2f}{_ci(f['ci'])}" + (" (unstable)" if f["unstable"] else "")
    if c.get("fit_from") is None:
        return f"– (every median under {seconds(c['floor'])})"
    return f"– (fewer than 5 values of m with a median of at least {seconds(c['floor'])})"


def table_markdown(data: dict) -> list[str]:
    L = ["| Family | Method | Paradigm | Source | b per row m [95% interval] | m of the fit | Stopped at | "
         "Median time per m | Fit floor |",
         "|:--|:--|:--|:--|:--|:--|--:|:--|--:|"]
    for c in data["curves"]:
        f = c["fits"]["all"]
        shown = [p for p in c["points"] if not c["closed_at"] or p["n"] <= c["closed_at"]]
        meds = ", ".join(f"{p['n']}: {seconds(p['median'], c['time_resolution']) if p['median'] is not None else '–'}"
                         for p in shown)
        n_fit = f"{f['n_min']}–{f['n_max']}" if f else "–"
        L.append(f"| {c['family_title']} | {c['method']} | {c['paradigm']} | {c['source']} | {fit_cell(c)} | "
                 f"{n_fit} | {c['closed_at'] or '–'} | {meds} | {seconds(c['floor'])} |")
    return L


def markdown(data: dict) -> list[str]:
    if not data["curves"]:
        return []
    L = ["## Scaling of the time to a solution with m", "",
         "![Time to a solution against m, Market Split](../../docs/figures/marketsplit-scaling.svg)", "",
         "Median time to a solution of A x = b against the number of rows m, one curve per row of the leaderboard "
         "and family of instances, with its exponential fit time ∝ b^m (b per row; n = 10 (m − 1) variables, so "
         "b^(1/10) per variable; method: [METRICS.md](../../METRICS.md#scaling-with-n), code: "
         "`qvsc/marketsplit/curves.py`). 12 instances per m and one run per instance: an instance that the row did "
         "not solve counts as an infinite time, and the curve stops at the first m where half of the instances or "
         "more are unsolved (*Stopped at*; the median of that m is shown as –). A published row counts only up to "
         "the first m where it does not report every instance, with its time. Times are each row's own, on its own "
         "hardware and budget (QvsC: 1 thread, 3,600 s per instance; QOBLIB rows: see the main tables), so two curves differ by "
         "hardware and implementation as well as by algorithm. A curve is fitted only from the first m after which "
         f"every median is at least its *fit floor*: {scal.FLOOR_S * 1000:g} ms and {scal.OVERHEAD_FACTOR} times "
         f"the row's smallest time, and {scal.OVERHEAD_FACTOR} times its timer resolution where it states one (1 s "
         "for QOBLIB rows that report whole seconds, 50 ms for QvsC's solvediophant runs). Each family covers 5 to 8 "
         "values of m, so a fit needs a row that solves at least half of the instances at 5 consecutive values of m "
         "above its floor.", ""]
    L += table_markdown(data)
    if data["left_out"]:
        L += ["", "Rows without a curve: " + "; ".join(
            f"{r['method']} on {FAMILY_TITLES[r['family']]} ({r['reason']})" for r in data["left_out"]) + "."]
    return L
