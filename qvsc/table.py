"""The main results table, identical for every problem of QvsC, and the evaluation protocol.

Every track of every problem (MIS, Max-Cut, K-SAT, LABS, Market Split) opens with the same table, with
the same columns and the same definitions. What only makes sense for one problem is shown below it, in
separate tables of that problem. Two tables below the main one are common to every problem:
"Robustness over the runs" (rows with more than one run per instance) and "Time breakdown" (rows that
report device time or classical pre/post-processing separately). METRICS.md explains everything in words.

Runs. A stochastic method is run R times per instance with different seeds. Per instance:

    reached       some run reaches the target (best of R): this is what the main table counts
    p             runs that reach the target / R
    time          median of the times to target of the runs that reach it

Definitions of the main table (each instance of a track has a *target*: the value a method is asked to reach)

    At target     X / Y: X instances where the best of the R runs reaches the target (verified solution),
                  out of the Y instances of the track that have a known target.
    Attempted     instances with a solution from this method / instances of the track.
    Runs          R, the runs per instance; for published rows the number of shots or "best reported".
    Mean gap      mean, over the attempted instances with a known target, of |value - target| / scale of the
                  best run, in %, with a 95% bootstrap interval. 0 exactly when every attempted instance is
                  at target; lower is better, for maximisation and minimisation problems alike.
    Median time to target
                  median, over the instances at target, of the per-instance time (seconds, end-to-end
                  wall-clock, queue excluded), with a 95% bootstrap interval. Times declared by a submitter
                  or a paper are in italics; times measured by QvsC on its own runs are upright.
    Budget        time limit per run x runs, or the budget stated by the authors (steps, shots).
    Source        verified, re-run: QvsC ran the code; verified: values recomputed from the submitted
                  solutions; published solutions/samples, rechecked: recomputed from what the authors
                  published; reported (paper / QOBLIB): taken as published.

Rows are ranked by instances at target, then mean gap, then median time to target.

Simulated quantum rows. A quantum or hybrid row declares platform = "hardware" (a quantum device) or
"simulator" (a classical computer simulating one). A simulated row reads "quantum (simulator)" (or "hybrid
(simulator)") in the Paradigm column and has no time to target ("–"): the time of a simulation measures the
classical computer, not a quantum device. Its cost is counted in shots, in the problem's own tables.

Intervals. Percentile bootstrap over the instances (the population of interest), 10,000 resamples, fixed
seed, so every rebuild gives the same numbers. The variability between runs of one instance is summarised
by p, in the robustness table, where the fraction at target also gets a Wilson 95% interval.

TTS99 (robustness table, samplers only). A sampler is a method whose runs all last the same time, declared
as sampler_run_s (an annealing job, a fixed number of sweeps). Per instance TTS99 = sampler_run_s *
ln(0.01) / ln(1 - p), the time to reach the target with probability 0.99 by repeating independent runs;
sampler_run_s itself when p >= 0.99, infinite when p = 0. The table shows its median over the instances.
Methods that record a time to target inside each run (QvsC's local searches, exact solvers) are not
samplers: their time is the median time to target.
"""

from __future__ import annotations

import csv
import math
import random
import statistics
from pathlib import Path

from qvsc import protocol

HEAD = ["#", "Method", "Paradigm", "Source", "At target", "Attempted", "Runs", "Mean gap [95% CI]",
        "Median time to target (s) [95% CI]", "Budget", "Hardware", "Submission"]
ALIGN = ["--:", ":--", ":--", ":--", "--:", "--:", "--:", "--:", "--:", ":--", ":--", ":--"]

LEGEND = [
    "> **Main table (same columns for every problem of QvsC).** **At target** = instances where the best of the",
    "> R runs reaches the target (verified solution) / instances of the track with a known target. **Runs** = R,",
    "> runs per instance (published rows: shots, or \"best reported\"). **Mean gap** = mean of |value − target| / scale",
    "> of the best run over the attempted instances, in %: 0 means always at target, lower is better.",
    "> **Median time to target** = median, over the instances at target, of the per-instance time to target",
    "> (end-to-end wall-clock; *italics* = declared by the submitter or the paper, upright = measured by QvsC).",
    "> [95% CI] = bootstrap over the instances. **Source** = *verified, re-run* when QvsC ran the code, *verified*",
    "> when QvsC recomputed the values from the submitted solutions. **quantum (simulator)** = a quantum algorithm",
    "> simulated on a classical computer, no quantum device: no time to target. Budgets and hardware differ between",
    "> rows: read them, and the Runs column, before comparing. Full protocol: [METRICS.md](../../METRICS.md).",
]

BOOT_N = 10_000
BOOT_SEED = 20261209
BOOT_MAX = 2_000


def budget(v, runs: int | None = None) -> str:
    """Time limit of a submission as shown in the Budget column (per run when there are several)."""
    if v in (0, "0", 0.0):
        return "none (runs to completion)"
    if isinstance(v, (int, float)):
        return f"{v:g} s" + (" per run" if runs and runs > 1 else "")
    return str(v or "")   # a budget stated in words is shown as stated


def bootstrap_ci(values: list[float], stat, n: int = BOOT_N, seed: int = BOOT_SEED,
                 level: float = 0.95) -> tuple[float, float] | None:
    """Percentile bootstrap interval of stat(values), resampling the values (one per instance).

    Above BOOT_MAX values the bootstrap is replaced by its large-sample limit, which it matches there and
    costs nothing: mean +- z sd / sqrt(k) for a mean, the distribution-free order-statistic interval for a
    median (ranks k/2 -+ z sqrt(k)/2). Only the K-SAT rows of the RandCSPBench paper (tens of thousands of
    instances) are that large."""
    k = len(values)
    if k < 2:
        return None
    z = 1.959964
    if k > BOOT_MAX:
        if stat is statistics.median:
            v = sorted(values)
            h = z * math.sqrt(k) / 2
            return v[max(0, int(math.floor(k / 2 - h)))], v[min(k - 1, int(math.ceil(k / 2 + h)))]
        m, sd = statistics.fmean(values), statistics.stdev(values)
        return m - z * sd / math.sqrt(k), m + z * sd / math.sqrt(k)
    rng = random.Random(seed)
    est = sorted(stat(rng.choices(values, k=k)) for _ in range(n))
    lo = est[int(math.floor((1 - level) / 2 * n))]
    hi = est[min(n - 1, int(math.ceil((1 + level) / 2 * n)) - 1)]
    return lo, hi


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float] | None:
    """Wilson score interval of the proportion k / n."""
    if n <= 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def tts99(t_run: float, p: float) -> float | None:
    """Time to solution with 99% confidence for a sampler: t_run * ln(0.01) / ln(1 - p) (None when p = 0)."""
    if p <= 0:
        return None
    if p >= 0.99:
        return t_run
    return t_run * math.log(0.01) / math.log(1 - p)


def per_instance(runs: list[tuple[bool, float | None]]) -> dict:
    """Outcome of one instance from its runs [(reached target, time to target or None)]."""
    ok = [t for r, t in runs if r]
    times = [t for t in ok if t is not None]
    return dict(reached=bool(ok), p=len(ok) / len(runs) if runs else 0.0, n=len(runs),
                time=statistics.median(times) if times else None)


def row(*, id: str, meta: dict, attempted: list[str], total: int, with_target: int,
        hit: list[str], gaps: list[float], times: list[float], source: str = "verified",
        verified: bool = True, runs: dict[str, list[tuple[bool, float | None]]] | None = None,
        runs_label: str | None = None, timing: dict[str, list[float]] | None = None,
        measured: bool | None = None, **extra) -> dict:
    """One row of the main table.

    gaps are fractions (|value - target| / scale of the best run), one per attempted instance with a known
    target; times are the per-instance times to target of the instances in hit that have one. runs, when
    given, maps every attempted instance to its runs [(reached, time)] and feeds the robustness table.
    timing maps qpu / pre / post / total to the per-instance times of that kind (time breakdown table).
    measured: True when QvsC measured the times on its own runs (default: source starts with "verified, re-run").

    A simulated quantum or hybrid row (platform = "simulator", protocol.is_simulator) has no time to target:
    its times measure the classical computer that simulates the device, so they are dropped here (main
    table, robustness IQR, time breakdown) and its Paradigm cell reads "quantum (simulator)".
    """
    simulated = protocol.is_simulator(meta)
    if simulated:
        times, timing = [], None
        runs = {n: [(ok, None) for ok, _ in v] for n, v in runs.items()} if runs else runs
    n_runs = max((len(v) for v in (runs or {}).values()), default=1)
    r = dict(id=id, method=meta.get("method", id), paradigm=meta.get("paradigm", "?"),
             paradigm_label=protocol.paradigm_label(meta), platform=protocol.platform(meta) or "",
             authors=", ".join(meta.get("authors", [])), hardware=meta.get("hardware", ""),
             time_limit=meta.get("time_limit_s", ""), budget=budget(meta.get("time_limit_s", ""), n_runs),
             source=source, verified=verified,
             hits=len(hit), with_target=with_target, attempted=len(attempted), total=total,
             gap=100 * statistics.fmean(gaps) if gaps else None,
             gap_ci=[100 * x for x in ci] if (ci := bootstrap_ci(gaps, statistics.fmean)) else None,
             tts=statistics.median(times) if times else None, tts_n=len(times),
             tts_ci=list(ci) if (ci := bootstrap_ci(times, statistics.median)) else None,
             measured=source.startswith("verified, re-run") if measured is None else measured)
    r["runs"] = runs_label or (str(n_runs) if runs else meta.get("runs_label", "1"))
    r["n_runs"] = n_runs
    if runs:
        inst = {n: per_instance(v) for n, v in runs.items() if v}
        ps = [x["p"] for x in inst.values()]
        median_hits = sum(x["p"] >= 0.5 for x in inst.values())
        run_times = sorted(t for v in runs.values() for ok, t in v if ok and t is not None)
        # inclusive quartiles (linear interpolation between order statistics): with few runs the default
        # "exclusive" method extrapolates beyond the observed times, below 0 with two values
        q = statistics.quantiles(run_times, n=4, method="inclusive") if len(run_times) >= 2 else None
        t_run = meta.get("sampler_run_s")
        sampler = isinstance(t_run, (int, float)) and not isinstance(t_run, bool) and t_run > 0
        r["robust"] = dict(
            instances=len(inst), mean_p=statistics.fmean(ps) if ps else None,
            median_run_hits=median_hits, best_hits=len(hit), with_target=with_target,
            wilson_best=wilson(len(hit), with_target), wilson_median=wilson(median_hits, with_target),
            all_runs_hits=sum(x["p"] == 1 for x in inst.values()),
            time_iqr=(q[0], q[2]) if q else None,
            tts99=statistics.median([t if (t := tts99(t_run, x["p"])) is not None else math.inf
                                     for x in inst.values()]) if sampler and inst else None)
    if timing:
        r["timing"] = {k: statistics.median(v) for k, v in timing.items() if v}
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


def fmt_ci(ci, fmt) -> str:
    if not ci:
        return ""
    lo, hi = (fmt(x).replace("%", "") for x in ci)
    return f" [{lo}, {hi}]"


def gap_cell(r: dict) -> str:
    return fmt_gap(r["gap"]) + (fmt_ci(r.get("gap_ci"), fmt_gap) if r["gap"] else "")


def time_cell(r: dict) -> str:
    res = r.get("time_resolution")
    t = fmt_time(r["tts"], res)
    if r["tts"] is None:
        return t
    t += fmt_ci(r.get("tts_ci"), lambda x: fmt_time(x, res))
    return t if r.get("measured") else f"*{t}*"


def markdown(rows: list[dict], link) -> list[str]:
    """The main table as Markdown lines; link(row) gives the Submission cell."""
    L = ["| " + " | ".join(HEAD) + " |", "|" + "|".join(ALIGN) + "|"]
    for i, r in enumerate(rows, 1):
        L.append(f"| {i} | {r['method']} | {r.get('paradigm_label', r['paradigm'])} | {r['source']} | {r['hits']}/{r['with_target']} | "
                 f"{r['attempted']}/{r['total']} | {r['runs']} | {gap_cell(r)} | {time_cell(r)} | {r['budget']} | "
                 f"{r['hardware']} | {link(r)} |")
    return L


def _pct(x) -> str:
    return "–" if x is None else f"{100 * x:.0f}%"


def _tts(x) -> str:
    return "–" if x is None else ("∞" if math.isinf(x) else fmt_time(x))


def common_specific(rows: list[dict]) -> list[dict]:
    """The tables below the main one that are the same for every problem: robustness over the runs
    (rows with R > 1) and time breakdown (rows that report device or pre/post-processing time)."""
    out = []
    rb = [r for r in rows if r.get("robust") and r["n_runs"] > 1]
    if rb:
        with_tts = any(r["robust"].get("tts99") is not None for r in rb)
        out.append({
            "title": "Robustness over the runs",
            "note": "Rows with more than one run per instance. The main table counts an instance at target when the "
                    "best of the R runs reaches it; here: when the median run reaches it (at least half of the runs), "
                    "when every run does, the mean over the attempted instances of p (runs at target / runs of the "
                    "instance), with Wilson 95% intervals of the fraction of instances, and the interquartile range "
                    "of the times to target of all successful runs."
                    + (" TTS99, for samplers only (runs of fixed length t): median over the instances of "
                       "t ln(0.01) / ln(1 − p), ∞ when p = 0." if with_tts else ""),
            "head": ["Method", "Runs", "At target, best run", "At target, median run", "At target, every run",
                     "Mean p", "Times to target, IQR (s)"] + (["TTS99, median (s)"] if with_tts else []),
            "align": [":--", "--:", "--:", "--:", "--:", "--:", "--:"] + (["--:"] if with_tts else []),
            "rows": [[r["method"], r["runs"],
                      f"{x['best_hits']}/{x['with_target']} [{_pct(x['wilson_best'][0])}, {_pct(x['wilson_best'][1])}]"
                      if x["wilson_best"] else f"{x['best_hits']}/{x['with_target']}",
                      f"{x['median_run_hits']}/{x['with_target']} [{_pct(x['wilson_median'][0])}, {_pct(x['wilson_median'][1])}]"
                      if x["wilson_median"] else f"{x['median_run_hits']}/{x['with_target']}",
                      f"{x['all_runs_hits']}/{x['with_target']}", _pct(x["mean_p"]),
                      f"{fmt_time(x['time_iqr'][0])} – {fmt_time(x['time_iqr'][1])}" if x["time_iqr"] else "–"]
                     + ([_tts(x.get("tts99"))] if with_tts else [])
                     for r in rb for x in [r["robust"]]]})
    tb = [r for r in rows if r.get("timing") and set(r["timing"]) - {"total"}]
    if tb:
        keys = ["qpu", "pre", "post", "total"]
        out.append({
            "title": "Time breakdown",
            "note": "Medians over the attempted instances, in seconds, as declared: device time (QPU), classical "
                    "pre-processing (embedding, compilation, parameter training on the instance), classical "
                    "post-processing (repair, local search, decoding) and the whole run. Device time alone is never "
                    "used as the time to target of the main table.",
            "head": ["Method", "QPU", "Pre-processing", "Post-processing", "Total"],
            "rows": [[r["method"]] + [fmt_time(r["timing"].get(k)) if k in r["timing"] else "–" for k in keys]
                     for r in tb]})
    return out


def _shots(x) -> str:
    if x is None or math.isinf(x):
        return "∞"
    return f"{x:,.0f}" if x < 1e7 else f"{x:.1e}"


def _prob(x: float) -> str:
    return "0" if x == 0 else f"{x:.3f}" if x >= 0.01 else f"{x:.1e}"


def simulator_specific(rows: list[dict], names, submissions: Path) -> list[dict]:
    """Table of the simulated quantum rows (platform = "simulator") that publish quantum.csv: from the exact
    output distribution of the circuit, the probability p that one shot is at the target, the same for a
    uniformly random bit string, and the shots needed for a 99% chance of one at the target, ln(0.01) /
    ln(1 - p), each as the median over the attempted instances of the track. Where quantum.csv has several
    rows for an instance (one per depth p: noiseless twins of hardware runs), the best p counts."""
    names = set(names)
    out = []
    for r in rows:
        f = Path(submissions) / r["id"] / "quantum.csv"
        if r.get("platform") != "simulator" or not f.exists():
            continue
        best: dict[str, tuple[float, float]] = {}
        with open(f, encoding="utf-8") as fh:
            for q in csv.DictReader(fh):
                n = q["instance"]
                if n in names:
                    p, u = float(q["p_target"]), float(q["p_target_uniform"])
                    if n not in best or p > best[n][0]:
                        best[n] = (p, u)
        if not best:
            continue
        ps = sorted(p for p, _ in best.values())
        gain = statistics.median(p / u for p, u in best.values() if u > 0)
        s99 = statistics.median(math.log(0.01) / math.log1p(-p) if 0 < p < 1 else (1.0 if p >= 1 else math.inf)
                                for p in ps)
        out.append([r["method"], len(best), _prob(statistics.median(ps)), f"{_prob(ps[0])} – {_prob(ps[-1])}",
                    f"{gain:,.1f}×" if gain < 1e4 else f"{gain:.1e}×", _shots(s99),
                    f"{sum(p >= 1e-3 for p in ps)}/{len(ps)}"])
    if not out:
        return []
    return [{"title": "Simulated quantum rows: probability of a shot at the target",
             "note": "Exact values from the simulated output distribution (quantum.csv of each submission), not from "
                     "the sampled runs: p = probability that one shot is at the target, median and range over the "
                     "attempted instances; gain = p divided by the same probability for a uniformly random bit "
                     "string (median); shots for a 99% chance of at least one shot at the target, ln(0.01) / "
                     "ln(1 − p) (median; ∞ when p = 0); instances with p ≥ 0.001, where a run of 1,000 shots expects "
                     "at least one shot at the target. Noiseless twins of hardware runs: the best depth p of each "
                     "instance. No noise: on hardware these probabilities are lower.",
             "head": ["Method", "Instances", "p, median", "p, range", "Gain over random", "Shots for 99%, median",
                      "Instances with p ≥ 0.001"],
             "align": [":--", "--:", "--:", "--:", "--:", "--:", "--:"],
             "rows": out}]


def specific_markdown(spec: dict) -> list[str]:
    """A problem-specific table {title, note, head, rows} as Markdown lines."""
    L = [f"**{spec['title']}**", ""]
    if spec.get("note"):
        L += [spec["note"], ""]
    L += ["| " + " | ".join(spec["head"]) + " |",
          "|" + "|".join(spec.get("align") or [":--"] + ["--:"] * (len(spec["head"]) - 1)) + "|"]
    L += ["| " + " | ".join(str(c) for c in cells) + " |" for cells in spec["rows"]]
    return L
