"""The main results table, identical for every problem of QvsC.

Every track of every problem (MIS, Max-Cut, K-SAT, LABS) opens with the same table, with the same
columns and the same definitions. What only makes sense for one problem (proven optima for MIS,
the scaling exponent for LABS, the score S of the K-SAT paper, ...) is shown below it, in a
separate table of that problem.

Definitions (each instance of a track has a *target*: the value a method is asked to reach)

    At target     X / Y: X instances where the verified solution reaches the target, out of the Y
                  instances of the track that have a known target (for MIS, Max-Cut and LABS every
                  instance has one; for K-SAT an instance has one when it is known to be satisfiable,
                  or its optimum is proven).
    Attempted     instances with a solution from this method / instances of the track.
    Mean gap      mean, over the attempted instances with a known target, of
                      |value - target| / scale
                  in %. It is never negative, it is 0 exactly when the method reaches the target on
                  every attempted instance, and lower is better, whether the problem is a maximisation
                  (MIS, Max-Cut) or a minimisation (LABS, K-SAT). The scale is the target itself for MIS,
                  Max-Cut and LABS; for K-SAT it is the number of clauses M, because the target there is
                  usually 0 unsatisfied clauses.
    Median time to target
                  median, over the instances at target, of the time at which the run first reached the
                  target (self-reported, in seconds; see each problem for where the times come from).
                  "< 0.001" means a median of 0, i.e. below the resolution of the submitted times.
    Budget        time limit per instance (or the budget stated by the authors).
    Source        verified: recomputed by QvsC from the submitted solutions; otherwise the rows come
                  from a paper and say how (for example "reported (paper)").

Rows are ranked by instances at target, then mean gap, then median time to target.
"""

from __future__ import annotations

import statistics

HEAD = ["#", "Method", "Paradigm", "Source", "At target", "Attempted", "Mean gap",
        "Median time to target (s)", "Budget", "Hardware", "Submission"]
ALIGN = ["--:", ":--", ":--", ":--", "--:", "--:", "--:", "--:", ":--", ":--", ":--"]

LEGEND = [
    "> **Main table (same columns for every problem of QvsC).** **At target** = instances where the verified",
    "> solution reaches the target / instances of the track with a known target. **Mean gap** = mean of",
    "> |value − target| / scale over the attempted instances, in %: 0 means always at target, lower is better.",
    "> **Median time to target** = median, over the instances at target, of the time at which the run first",
    "> reached the target (self-reported). **Source** = *verified* when QvsC recomputed the values from the",
    "> submitted solutions. Budgets and hardware differ between rows: read them before comparing.",
]


def budget(v) -> str:
    """Time limit of a submission as shown in the Budget column."""
    if v in (0, "0", 0.0):
        return "none (runs to completion)"
    if isinstance(v, (int, float)):
        return f"{v:g} s"
    return str(v or "")


def row(*, id: str, meta: dict, attempted: list[str], total: int, with_target: int,
        hit: list[str], gaps: list[float], times: list[float], source: str = "verified",
        verified: bool = True, **extra) -> dict:
    """One row of the main table. gaps are fractions (|value - target| / scale), one per attempted
    instance with a known target; times are the times to target of the instances in hit that have one."""
    r = dict(id=id, method=meta.get("method", id), paradigm=meta.get("paradigm", "?"),
             authors=", ".join(meta.get("authors", [])), hardware=meta.get("hardware", ""),
             time_limit=meta.get("time_limit_s", ""), budget=budget(meta.get("time_limit_s", "")),
             source=source, verified=verified,
             hits=len(hit), with_target=with_target, attempted=len(attempted), total=total,
             gap=100 * statistics.fmean(gaps) if gaps else None,
             tts=statistics.median(times) if times else None, tts_n=len(times))
    r.update(extra)
    return r


def rank(rows: list[dict]) -> list[dict]:
    inf = float("inf")
    rows.sort(key=lambda r: (-r["hits"], inf if r["gap"] is None else r["gap"],
                             inf if r["tts"] is None else r["tts"], -r["attempted"], r["method"]))
    return rows


def fmt_gap(g) -> str:
    if g is None:
        return "–"
    if g == 0:
        return "0%"
    if g < 0.001:
        return "< 0.001%"
    return f"{g:.2f}%" if g >= 0.01 else f"{g:.4f}%"


def fmt_time(t, resolution=None) -> str:
    """A median of 0 means below the resolution of the submitted times (at most 1 ms in QvsC, unless the
    row states a coarser resolution, e.g. times reported in whole seconds)."""
    if t is None:
        return "–"
    return f"< {resolution or 0.001:g}" if t == 0 else f"{t:.3g}"


def markdown(rows: list[dict], link) -> list[str]:
    """The main table as Markdown lines; link(row) gives the Submission cell."""
    L = ["| " + " | ".join(HEAD) + " |", "|" + "|".join(ALIGN) + "|"]
    for i, r in enumerate(rows, 1):
        L.append(f"| {i} | {r['method']} | {r['paradigm']} | {r['source']} | {r['hits']}/{r['with_target']} | "
                 f"{r['attempted']}/{r['total']} | {fmt_gap(r['gap'])} | {fmt_time(r['tts'], r.get('time_resolution'))} | {r['budget']} | "
                 f"{r['hardware']} | {link(r)} |")
    return L


def specific_markdown(spec: dict) -> list[str]:
    """A problem-specific table {title, note, head, rows} as Markdown lines."""
    L = [f"**{spec['title']}**", ""]
    if spec.get("note"):
        L += [spec["note"], ""]
    L += ["| " + " | ".join(spec["head"]) + " |",
          "|" + "|".join(spec.get("align") or [":--"] + ["--:"] * (len(spec["head"]) - 1)) + "|"]
    L += ["| " + " | ".join(str(c) for c in cells) + " |" for cells in spec["rows"]]
    return L
