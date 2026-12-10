"""Scaling curves of the MIS track: the cost to reach the optimum against the number of vertices N, one curve
per row, family of graphs and unit (method and statistics: METRICS.md, "Scaling with N"; code: qvsc/scaling.py).

N grows at fixed structure only inside a family, so the curves are cut by family, never pooled:

* the Rydberg-atom graphs (track rydberg-udg), by the set they come from: the King's-lattice graphs of
  Ebadi et al. (2022) and of Schuetz et al. (2026), both with 80% of the L x L sites filled; the "dugg"
  graphs of Rava et al. (2025); the unit-disk graphs of Pelofske (2026). The four 137-vertex Aquila graphs
  have a single N and give no curve;
* the EVIL graphs (family evil), by gadget: copies of the same gadget, more copies for larger N.

Cost of one instance, in its unit:

* quantum samplers (published shots, QvsC's noiseless simulations): S99 = ln 0.01 / ln(1 - p) shots, with
  p the share of shots that are a maximum independent set; all the shots of an instance pooled;
* classical solvers with several runs (ARW, ReduMIS): the median over the runs of the time to reach the
  optimum (a run that missed it costs +inf);
* exact solvers (KaMIS branch-and-reduce, CP-SAT; one run): the time to prove the optimum, +inf at the time
  limit. One run and one graph per N leave nothing to resample, so these curves have no interval.

On the Rydberg graphs and on several EVIL gadgets every classical cost is a few milliseconds: there the
measured time is start-up and timer resolution, not search. A curve in seconds is therefore fitted only from
the first N after which every median is at least its floor: FLOOR_S, and at least OVERHEAD_FACTOR times the
smallest median of that row over all its graphs (its start-up cost, about 0.03 s for ReduMIS), so that the fixed
cost is under a tenth of every fitted point. If fewer than 5 sizes remain, there is no fit and the table says so.
"""

from __future__ import annotations

import math
import re
import tomllib
from pathlib import Path

from .. import protocol
from .. import scaling as scal
from .registry import PROBLEM_DIR

FLOOR_S = 0.01            # seconds: below this a classical time is overhead, not search
OVERHEAD_FACTOR = 10      # and a fitted time is at least 10 x the row's smallest median (its start-up cost)
SHOTS = "shots (S99)"
SECONDS = "s (time to the optimum)"
PROOF = "s (time to prove the optimum)"
ALL = (0, 10 ** 6)        # MIS curves use every N of the family, up to where the window closes

# (key, name prefix, title); order = order of the tables and of the figure
RYDBERG = [
    ("kings-ebadi", "ebadi22-", "King's lattice, 80% filled: graphs of Ebadi et al. 2022"),
    ("kings-schuetz", "qredumis-", "King's lattice, 80% filled: graphs of Schuetz et al. 2026"),
    ("dugg-rava", "juelich25-dugg-", "dugg graphs of Rava et al. 2025"),
    ("udg-pelofske", "pelofske26-", "unit-disk graphs of Pelofske 2026"),
]
EVIL_GADGETS = ("chv12", "myc5", "myc11", "myc23", "s3m25")   # gadgets with at least 5 sizes
_EVIL = re.compile(r"evil-N\d+-p98-(.+?)x\d+$")
FAMILY_TITLES = dict([(k, t) for k, _, t in RYDBERG] +
                     [(f"evil-{g}", f"EVIL graphs, gadget {g} (copies of one gadget)") for g in EVIL_GADGETS])
EXACT_SOLVERS = ("KaMIS branch-and-reduce (exact)", "OR-Tools CP-SAT (edge formulation)")
PUBLISHED = PROBLEM_DIR / "reference" / "published_scaling.toml"


def family(name: str, idx: dict) -> str | None:
    """The curve family of an instance, or None if it is on no curve."""
    r = idx[name]
    if r["family"] == "rydberg-udg":
        return next((k for k, p, _ in RYDBERG if name.startswith(p)), None)
    if r["family"] == "evil":
        m = _EVIL.match(name)
        return f"evil-{m.group(1)}" if m and m.group(1) in EVIL_GADGETS else None
    return None


def _num(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def _hits(row: dict, target: int) -> int:
    """Shots whose independent set has the target size (results.csv column size_counts, "size:count;...")."""
    counts = dict(map(int, part.split(":")) for part in (row.get("size_counts") or "").split(";") if part)
    return counts.get(target, 0)


def published_shots(s, idx: dict) -> dict[str, list]:
    """Sampler instances per family from a published row with shots (results.csv: shots, size_counts)."""
    out: dict[str, list] = {}
    for name, r in s.extra.items():
        fam, shots = family(name, idx), _num(r.get("shots"))
        if fam and shots and idx[name]["status"] == "optimal":
            out.setdefault(fam, []).append(scal.Instance(n=idx[name]["n"], name=name, shots=int(shots),
                                                         hits=_hits(r, idx[name]["best_known"])))
    return out


def simulated_shots(s, idx: dict) -> dict[str, list]:
    """Sampler instances per family from a QvsC simulation (results.csv: shots, shots_at_target), runs pooled."""
    out: dict[str, list] = {}
    for name, runs in s.runs.items():
        fam = family(name, idx)
        rows = [x["row"] for x in runs if _num(x["row"].get("shots"))]
        if fam and rows and idx[name]["status"] == "optimal":
            out.setdefault(fam, []).append(scal.Instance(
                n=idx[name]["n"], name=name, shots=int(sum(_num(r["shots"]) for r in rows)),
                hits=int(sum(_num(r.get("shots_at_target")) or 0 for r in rows))))
    return out


def run_times(s, idx: dict) -> dict[str, list]:
    """Run instances per family: the time to the optimum of every run (+inf if the run missed it). An
    instance where a run reached the optimum without a recorded time is left out."""
    out: dict[str, list] = {}
    for name, runs in s.runs.items():
        fam, target = family(name, idx), idx[name]["best_known"]
        if not fam or idx[name]["status"] != "optimal":
            continue
        costs = [math.inf if (x["size"] or 0) < target else x["time"] for x in runs]
        if costs and None not in costs:
            out.setdefault(fam, []).append(scal.Instance(n=idx[name]["n"], name=name, runs=tuple(costs)))
    return out


def proof_times(s, idx: dict) -> dict[str, list]:
    """Exact instances per family: total_time_s of the run when it proved the optimum, +inf otherwise
    (time limit). Proved = status optimal (KaMIS), or an upper bound equal to the size found (CP-SAT)."""
    out: dict[str, list] = {}
    for name, runs in s.runs.items():
        fam = family(name, idx)
        if not fam or idx[name]["status"] != "optimal" or len(runs) != 1:
            continue
        r, size = runs[0]["row"], runs[0]["size"]
        proved = r.get("status") == "optimal" or (r.get("status") in (None, "") and _num(r.get("upper_bound")) == size)
        t = _num(r.get("total_time_s"))
        if t is not None:
            out.setdefault(fam, []).append(scal.Instance(n=idx[name]["n"], name=name,
                                                         value=t if proved and size == idx[name]["best_known"] else math.inf))
    return out


def floor_window(insts: list, floor: float = FLOOR_S) -> tuple[int, int] | None:
    """Fit window of a curve in seconds: from the first N after which every median, up to where the window
    closes, is at least `floor`. None if no N qualifies."""
    kind, groups = scal.by_size(insts)
    pts, _ = scal.window(kind, groups, *ALL)
    lo = None
    for n, c in pts:
        if c < floor:
            lo = None
        elif lo is None:
            lo = n
    return (lo, ALL[1]) if lo is not None else None


def overhead(insts: list) -> float:
    """Smallest finite cost of a row over all its graphs: its start-up cost (0 when below timer resolution)."""
    costs = [c for i in insts if math.isfinite(c := scal.cost(i))]
    return min(costs) if costs else 0.0


def _curve(base: dict, fam: str, unit: str, insts: list, floor: float | None = None) -> dict:
    """One curve. floor: for a curve in seconds, the smallest median that the fit may use."""
    kind, groups = scal.by_size(insts)
    lo_hi = (floor_window(insts, floor) if floor is not None else ALL)
    fit = scal.fit(insts, *lo_hi) if lo_hi else None
    pts, closed = scal.window(kind, groups, *(lo_hi or ALL))
    d = dict(base, family=fam, family_title=FAMILY_TITLES[fam], unit=unit, kind=kind, points=scal.curve(insts),
             fits={"all": fit}, closed_at=closed, fit_sizes=len(pts), floor=floor,
             fit_from=lo_hi[0] if lo_hi and floor is not None else None)
    if kind == scal.SAMPLES:
        d["binomial"] = {"all": scal.binomial_fit(insts, *ALL)}
        d["bound"] = _zero_hit_bound(insts)
    return d


def _zero_hit_bound(insts: list) -> float | None:
    """When no shot of any instance is optimal: the 95% lower bound on S99 for the instance with the fewest
    shots (rule of three: p < 3 / shots)."""
    if any(i.hits for i in insts):
        return None
    return scal.s99_p(3 / min(i.shots for i in insts))


def protocol_label(meta: dict) -> str:
    """'fixed schedule' unless the schedule or the parameters were tuned per instance (quantum_protocol.toml):
    a fixed schedule can make a curve flatter than the scaling of the best protocol (Rønnow et al. 2014)."""
    if meta.get("paradigm") == "classical":
        return "–"
    t = str((meta.get("quantum") or {}).get("parameter_training") or meta.get("parameter_training") or "")
    return "tuned per instance" if t.startswith("per-instance") else "fixed schedule"


def curves(subs, idx: dict) -> list[dict]:
    """Every scaling curve of MIS, in table order: Rydberg families (published shots, then QvsC simulations,
    then classical solvers), then the EVIL gadgets (classical)."""
    out = []
    for s in subs:
        base = dict(id=s.id, method=s.meta.get("method", s.id), paradigm=protocol.paradigm_label(s.meta),
                    source=s.source, protocol=protocol_label(s.meta))
        if s.is_reference:
            out += [_curve(base, f, SHOTS, i) for f, i in published_shots(s, idx).items()]
            continue
        if s.meta.get("paradigm") != "classical":
            out += [_curve(base, f, SHOTS, i) for f, i in simulated_shots(s, idx).items()]
            continue
        if s.meta.get("method") in EXACT_SOLVERS:
            unit, by_family = PROOF, proof_times(s, idx)
        elif (s.meta.get("runs_per_instance") or 1) > 1:
            unit, by_family = SECONDS, run_times(s, idx)
        else:
            continue
        floor = max(FLOOR_S, OVERHEAD_FACTOR * overhead([i for v in by_family.values() for i in v]))
        out += [_curve(base, f, unit, i, floor) for f, i in by_family.items()]
    order = {k: i for i, k in enumerate(FAMILY_TITLES)}
    return sorted(out, key=lambda c: (order[c["family"]], c["unit"] != SHOTS, c["paradigm"], c["method"]))


# ------------------------------------------------------------------ published exponents

PUBLISHED_FIELDS = ["method", "family", "paradigm", "b", "unit", "model", "lengths", "statistic", "hardware",
                    "where", "link"]


def load_published(path: Path = PUBLISHED) -> tuple[dict[str, dict], list[str]]:
    """Scaling exponents published for MIS on the same families (reference/published_scaling.toml), shown
    next to QvsC's curves and never used for anything else. Returns ({key: fields}, errors)."""
    if not path.exists():
        return {}, []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        return {}, [f"{path.name}: {e}"]
    out, err = {}, []
    for key, q in data.items():
        e = lambda msg: err.append(f"{path.name}: [{key}] {msg}")   # noqa: E731
        if not isinstance(q, dict):
            e("must be a table")
            continue
        if missing := [k for k in PUBLISHED_FIELDS if k not in q]:
            e(f"missing fields {missing}")
        if q.get("family") != "kings" and q.get("family") not in FAMILY_TITLES:
            e("family must be kings or a family of qvsc/mis/curves.py")
        if q.get("paradigm") not in protocol.PARADIGMS:
            e(f"paradigm must be one of {sorted(protocol.PARADIGMS)}")
        if q.get("paradigm") in ("quantum", "hybrid") and q.get("platform") not in protocol.PLATFORMS:
            e("a quantum or hybrid row needs platform (hardware or simulator)")
        b = q.get("b")
        if isinstance(b, bool) or not isinstance(b, (int, float)) or not 1 < b < 3:
            e("b must be a number between 1 and 3")
        d = q.get("decimals")
        if d is not None and (isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= 6):
            e("decimals must be an integer from 1 to 6")
        out[key] = dict(q)
    return out, err


def published_table(pub: dict[str, dict]) -> list[list[str]]:
    rows = []
    for q in pub.values():
        v = f"{q['b']:.{q['decimals']}f}" if q.get("decimals") else str(q["b"])
        par = q["paradigm"] + (f" ({q['platform']})" if q.get("platform") else "")
        rows.append([q["method"], par, f"{v} ({q['unit']})", q["model"], q["lengths"], q["statistic"],
                     q["hardware"] + (f"; {q['note']}" if q.get("note") else ""), f"[{q['where']}]({q['link']})"])
    return rows


# ------------------------------------------------------------------ Markdown

def _ci(c, fmt=".3f"):
    return f" [{c[0]:{fmt}}, {c[1]:{fmt}}]" if c else ""


def _ms(x: float) -> str:
    return f"{x * 1000:.3g} ms" if x < 1 else f"{x:.3g} s"


def fit_cell(c: dict) -> str:
    f = c["fits"]["all"]
    if f:
        return f"{f['b']:.4f}{_ci(f['ci'], '.4f')}" + (" (unstable)" if f["unstable"] else "")
    if c.get("floor") is not None:
        if c.get("fit_from") is None:
            return f"– (every median under {_ms(c['floor'])})"
        return f"– (fewer than 5 sizes with a median of at least {_ms(c['floor'])})"
    return "– (fewer than 5 sizes)"


def table_markdown(curve_list: list[dict]) -> list[str]:
    L = ["| Family | Method | Paradigm | Protocol | Unit | b per vertex [95% interval] | N of the fit | Stopped at | "
         "Failed | Sizes, graphs | Largest median cost | Binomial check b_bin [95% interval] |",
         "|:--|:--|:--|:--|:--|:--|:--|--:|--:|:--|--:|:--|"]
    for c in curve_list:
        f, pts = c["fits"]["all"], c["points"]
        finite = [p["median"] for p in pts if p["median"] is not None]
        big = f"{max(finite):.3g}" if finite else "–"
        if c.get("bound"):
            big = f"> {c['bound']:,.0f} (no optimal shot)"
        bf = (c.get("binomial") or {}).get("all")
        bin_txt = f"{bf['b']:.4f}{_ci(bf['ci'], '.4f')} (N {bf['n_min']}–{bf['n_max']})" if bf else "–"
        n_fit = f"{f['n_min']}–{f['n_max']}" if f else "–"
        fail = (f"{100 * f['failed'] / f['resamples']:.1f}%" if f and f["resamples"] else "–")
        stop = c["closed_at"] or "–"
        k = sum(p["instances"] for p in pts)
        sizes = (f"{len(pts)} size{'s' if len(pts) > 1 else ''} (N {pts[0]['n']}" +
                 (f"–{pts[-1]['n']}" if len(pts) > 1 else "") + f"), {k} graph{'s' if k > 1 else ''}")
        L.append(f"| {c['family_title']} | {c['method']} | {c['paradigm']} | {c['protocol']} | {c['unit']} | "
                 f"{fit_cell(c)} | {n_fit} | {stop} | {fail} | {sizes} | {big} | {bin_txt} |")
    return L


def markdown(curve_list: list[dict], pub: dict[str, dict]) -> list[str]:
    L = ["## Scaling of the cost to target", "",
         "![Cost to the optimum against N, MIS](../../docs/figures/mis-scaling.svg)", "",
         "Cost to reach a maximum independent set against the number of vertices N, one curve per row, family of "
         "graphs and unit, and its exponential fit cost ∝ b^N (b is per vertex; method: "
         "[METRICS.md](../../METRICS.md#scaling-with-n), code: `qvsc/mis/curves.py`). Families are never pooled: "
         "N grows at fixed structure only inside one. Quantum rows (hardware, hybrid, simulator) in shots: S99 = "
         "ln(0.01) / ln(1 − p), with p the share of all shots of the graph that are a maximum independent set. "
         "Classical rows in seconds: the median over runs of the time to the optimum (ARW, ReduMIS), or the time "
         "to prove the optimum (branch-and-reduce, CP-SAT; one run per graph and one graph per N, so no interval). "
         "Shots and seconds are different units: compare b only within one unit and one family.", "",
         "*Stopped at*: the first N where half of the graphs or more have fewer than 5 optimal shots (samplers), "
         "or where the median run, or the single run, did not reach the optimum or the proof within its time "
         "limit. A curve in seconds is fitted only from the first N after which every median is at least "
         f"{FLOOR_S * 1000:g} ms and at least {OVERHEAD_FACTOR} times the smallest median of that row over all its "
         "graphs (its start-up cost): below that the time is start-up and timer resolution, not search. *Binomial "
         "check*: a logistic fit of every shot, the graphs without any optimal shot included, so it also covers "
         "the N beyond the stop; b_bin is the factor per vertex of the odds of an optimal shot. *Protocol*: every "
         "hardware curve here uses a schedule that does not grow with N (reference/quantum_protocol.toml); a "
         "fixed schedule can make a curve flatter than the scaling of the best protocol (Rønnow et al., "
         "Science 345, 420 (2014), Sec. IV A). One graph per N (Rava et al., Pelofske): the interval reflects the "
         "noise of the shots, not the spread between graphs.", ""]
    L += table_markdown(curve_list)
    if pub:
        L += ["", "**Published scaling exponents on the same family (reported, not re-run)**", "",
              "Exponents as published (reference/published_scaling.toml lists the sources), on graphs of the same "
              "construction as the King's-lattice families above but other instances, larger N and another "
              "statistic: read them as context, not as a fit on the same points.", "",
              "| Method | Paradigm | b per vertex (unit) | Model | Lengths | Statistic | Hardware | Where |",
              "|:--|:--|:--|:--|:--|:--|:--|:--|"]
        L += ["| " + " | ".join(r) + " |" for r in published_table(pub)]
    return L
