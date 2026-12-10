"""Draw the scaling figures of QvsC from the curves the leaderboards wrote (docs/data/<track>.json, key
"curves"). Nothing is recomputed here, so a figure always shows the numbers of its LEADERBOARD.md.

    python scripts/make_scaling_figures.py         # every track with curves -> docs/figures/<track>-scaling.svg
    python scripts/make_scaling_figures.py labs    # one track

Needs matplotlib (docker/requirements.lock pins the version that CI installs). The SVG is deterministic: fixed
hash salt, no date in the metadata, text kept as text.

Colours follow the paradigm in every QvsC figure: blue classical, orange quantum hardware, aqua quantum
simulator, violet hybrid. Within a paradigm, methods differ by marker and line style and are named on the plot.
Each panel has one family and one unit (seconds, evaluations and shots are never on the same axis), so slopes
compare within a panel, never across panels. Points are medians over runs (or S99 for samplers); a filled
marker is inside the fitted window, a faded one outside it; the line is the fit e^a * b^N over its window, and the legend gives b with its 95% bootstrap interval.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.lines  # noqa: E402
import matplotlib.ticker  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"
OUT = ROOT / "docs" / "figures"

TEXT, TEXT2, GRID, AXIS = "#191919", "#5c5c5c", "#e6e6e6", "#8c8c8c"
COLOUR = {"classical": "#257de0", "quantum": "#f47230", "quantum (simulator)": "#00b894", "hybrid": "#6a4ce2"}

plt.rcParams.update({
    "svg.fonttype": "none", "svg.hashsalt": "qvsc", "font.family": "DejaVu Sans", "font.size": 9,
    "axes.edgecolor": AXIS, "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlecolor": TEXT, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2,
})


def colour(paradigm: str) -> str:
    return COLOUR.get(paradigm, COLOUR["hybrid"] if paradigm.startswith("hybrid") else AXIS)


def points(curve: dict, fit: dict | None) -> tuple[list, list, list, list]:
    """(N, median) inside the fitted window, and outside it (all inside when there is no fit); N without a finite
    positive median are left out."""
    inside, outside = ([], []), ([], [])
    for p in curve["points"]:
        if not p["median"] or p["median"] <= 0:
            continue
        box = inside if not fit or fit["n_min"] <= p["n"] <= fit["n_max"] else outside
        box[0].append(p["n"])
        box[1].append(p["median"])
    return inside[0], inside[1], outside[0], outside[1]


def fit_text(f: dict | None, exact: bool = False, digits: int = 3, none: str = "no fit (fewer than 5 sizes)",
             var: str = "N") -> str:
    if not f:
        return none
    d = digits
    ci = f" [{f['ci'][0]:.{d}f}, {f['ci'][1]:.{d}f}]" if f.get("ci") else (", no sampling" if exact else "")
    tail = ", unstable interval" if f.get("unstable") else ""
    return f"b = {f['b']:.{d}f}{ci}, {var} {f['n_min']}–{f['n_max']}{tail}"


def draw(ax, curve: dict, window: str, marker: str, style: str, name: str, filled: bool = True, digits: int = 3,
         none: str = "no fit (fewer than 5 sizes)", var: str = "N"):
    """One method: its medians (markers) and its fit over the window (line); the legend carries b."""
    col = colour(curve["paradigm"])
    f = (curve.get("fits") or {}).get(window)
    xi, yi, xo, yo = points(curve, f)
    face = col if filled else "white"
    kw = dict(ms=4.5, mfc=face, mec=col, mew=1.2, ls="none")
    ax.plot(xi, yi, marker, zorder=3, **kw)
    ax.plot(xo, yo, marker, alpha=0.3, zorder=2, **kw)
    if f:
        xs = [f["n_min"], f["n_max"]]
        ax.plot(xs, [math.exp(f["a"] + n * math.log(f["b"])) for n in xs], style, color=col, zorder=4,
                solid_capstyle="round")
    ax.plot([], [], marker=marker, ls=style if f else "none", color=col, mfc=face, mec=col, mew=1.2, ms=4.5,
            label=f"{name}\n{fit_text(f, digits=digits, none=none, var=var)}" if none else name)


def exact_line(ax, curve: dict, window: str, style: str, name: str, var: str = "N"):
    """A published exact curve (no sampling): a thin line through every N; the legend carries the fit's b."""
    col = colour(curve["paradigm"])
    pts = [(p["n"], p["median"]) for p in curve["points"] if p["median"] and p["median"] > 0]
    f = (curve.get("fits") or {}).get(window)
    ax.plot([n for n, _ in pts], [c for _, c in pts], style, color=col, lw=1.4, zorder=2,
            label=f"{name}\n{fit_text(f, exact=True, var=var)}")


def style(ax, ylabel: str, title: str, xlabel: str = "N (sequence length)", ncol: int = 1, headroom: float = 0.38,
          legend: bool = True):
    ax.set_yscale("log")
    ax.grid(True, which="major", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title, pad=8)
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * (hi / lo) ** headroom)  # room for the legend above the data
    if not legend:
        return
    ax.legend(loc="upper left", fontsize=7.3 if ncol == 1 else 6.6, handlelength=2.6, borderaxespad=0.2,
              labelspacing=0.55, ncol=ncol, columnspacing=1.0)


def labs(data: dict) -> plt.Figure:
    rows = {(c["id"].split("_")[1] if "_" in c["id"] else c["id"], c["unit"]): c for c in data["curves"]}
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13.5, 4.5), facecolor="white",
                                     gridspec_kw={"width_ratios": [1, 1, 1]})
    fig.suptitle("LABS: median cost to reach the proven optimum, against the length N", x=0.008, ha="left",
                 fontsize=11, fontweight="bold", color=TEXT)

    draw(a1, rows["mts", "evals"], "28-66", "o", "-", "Memetic tabu search")
    draw(a1, rows["ls", "evals"], "28-66", "s", "--", "Steepest descent with restarts", filled=False)
    style(a1, "energy evaluations (median over runs)", "All sequences, classical (QvsC runs)")

    draw(a2, rows["mts-skew", "evals"], "29-119", "o", "-", "Memetic tabu search, skew-symmetric")
    style(a2, "energy evaluations (median over runs)", "Skew-symmetric sequences only, classical")

    exact_line(a3, rows["qokit-p1", "shots (S99)"], "28-40", "--", "p = 1, exact probabilities (QOKit data)")
    exact_line(a3, rows["qokit-p12", "shots (S99)"], "28-40", "-", "p = 12, exact probabilities (QOKit data)")
    draw(a3, rows["qaoa-p1-sim", "shots (S99)"], "10-26", "s", ":", "p = 1, sampled by QvsC (10 × 1,000 shots)",
         filled=False)
    draw(a3, rows["qaoa-p12-sim", "shots (S99)"], "10-26", "o", ":", "p = 12, sampled by QvsC (10 × 1,000 shots)")
    style(a3, "shots for the optimum at 99% (S99)", "QAOA, fixed parameters, noiseless simulator")

    fig.text(0.008, 0.012,
             "Points: medians per N (faded: outside the fitted window). Lines: fits of log cost against N, "
             "b = growth factor per unit of N, [95% bootstrap interval]. Units differ between panels: compare "
             "slopes within a panel only.\nNoiseless simulation, no device: hardware QAOA on LABS has no published "
             "curve in N. Data and published exponents: problems/labs/LEADERBOARD.md; method: METRICS.md, "
             "\"Scaling with N\".", fontsize=7.2, color=TEXT2, ha="left", va="bottom", linespacing=1.3)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95), w_pad=1.5)
    return fig


def mis(data: dict) -> plt.Figure:
    by = {}
    for c in data["curves"]:
        by[(c["family"], c["method"])] = c
    def get(fam, start):
        return next((c for (f, m), c in by.items() if f == fam and m.startswith(start)), None)
    N = "N (vertices)"
    fig, axes = plt.subplots(2, 3, figsize=(15, 9.6), facecolor="white")
    (a1, a2, a3), (a4, a5, a6) = axes
    fig.suptitle("MIS: cost to reach a maximum independent set, against the number of vertices N", x=0.006,
                 ha="left", fontsize=11, fontweight="bold", color=TEXT)
    d4 = dict(digits=4)

    # (a) King's lattice, 80% filled: two sets of graphs, raw shots (hardware) and post-processed (hybrid)
    for fam, mk, who in (("kings-ebadi", "o", "Ebadi et al., Harvard/QuEra"), ("kings-schuetz", "^", "Schuetz et al., Aquila")):
        draw(a1, get(fam, "Quantum annealing, raw") or get(fam, "QAA on QuEra Aquila, raw"), "all", mk, "-",
             f"{who}, raw shots", **d4)
        draw(a1, get(fam, "Quantum annealing +") or get(fam, "QAA on QuEra Aquila +"), "all", mk, "--",
             f"{who}, + classical post-processing", filled=False, **d4)
    for fam in ("kings-ebadi", "kings-schuetz"):
        for start, mk in (("QAOA p = 1", "D"), ("LR-QAOA", "v")):
            c = get(fam, start)
            if c:
                draw(a1, c, "all", mk, ":", "", filled=False, none="")
    a1.plot([], [], "D", mfc="white", mec=COLOUR["quantum (simulator)"], ls="none", ms=4.5,
            label="QvsC noiseless simulation (QAOA p = 1, LR-QAOA), N ≤ 20: no fit")
    style(a1, "shots for an optimal set at 99% (S99)", "King's lattice, 80% filled (two sets of graphs)", N,
          headroom=0.75)

    # (b) dugg graphs of Rava et al.: four hardware protocols, and QvsC's simulations
    for start, mk, ls, filled, name in (("QAA on QuEra", "o", "-", True, "QAA, QuEra Aquila"),
                                        ("QAOA on QuEra", "s", "--", True, "QAOA, QuEra Aquila"),
                                        ("QAA on Pasqal", "o", "-", False, "QAA, Pasqal Fresnel"),
                                        ("QAOA on Pasqal", "s", "--", False, "QAOA, Pasqal Fresnel")):
        draw(a2, get("dugg-rava", start), "all", mk, ls, name, filled=filled, **d4)
    draw(a2, get("dugg-rava", "QAOA p = 1"), "all", "D", ":", "QvsC simulation, QAOA p = 1", filled=False, **d4)
    draw(a2, get("dugg-rava", "LR-QAOA"), "all", "v", ":", "QvsC simulation, LR-QAOA p = 10", filled=False, **d4)
    style(a2, "shots for an optimal set at 99% (S99)", "dugg graphs of Rava et al. 2025 (one graph per N)", N,
          headroom=1.0)

    # (c) Pelofske: no optimal shot at all, so only a lower bound
    c = get("udg-pelofske", "Linear-ramp")
    if c and c.get("bound"):
        ns = [p["n"] for p in c["points"]]
        a3.plot(ns, [c["bound"]] * len(ns), "^", color=COLOUR["quantum"], ms=6, ls="none",
                label=f"QuEra Aquila, linear ramp: no optimal shot in\n40,000 per graph, so S99 > {c['bound']:,.0f} (95%)")
    style(a3, "shots for an optimal set at 99% (S99)", "Unit-disk graphs of Pelofske 2026", N)
    a3.set_ylim(1e3, 1e7)

    # (d) classical solvers on the same Rydberg graphs: time to prove the optimum
    for fam, mk, name in (("kings-ebadi", "o", "King's lattice, Ebadi et al."), ("kings-schuetz", "^", "King's lattice, Schuetz et al."),
                          ("dugg-rava", "s", "dugg, Rava et al."), ("udg-pelofske", "D", "Pelofske")):
        c = get(fam, "KaMIS branch-and-reduce")
        if c:
            draw(a4, c, "all", mk, "-", f"branch-and-reduce, {name}", filled=mk in "o^", none="")
    a4.axhline(0.01, color=AXIS, lw=1, ls=":")
    a4.annotate("10 ms", (a4.get_xlim()[1], 0.01), xytext=(-2, 3), textcoords="offset points", ha="right",
                fontsize=7.5, color=TEXT2)
    style(a4, "seconds to prove the optimum (one run)", "The same Rydberg graphs, exact classical solver", N)
    a4.set_ylim(3e-4, 1e1)

    # (e) EVIL graphs: branch-and-reduce, one curve per gadget
    for g, mk in (("myc5", "o"), ("myc11", "s"), ("myc23", "^"), ("s3m25", "D"), ("chv12", "v")):
        draw(a5, get(f"evil-{g}", "KaMIS branch-and-reduce"), "all", mk, "-", f"gadget {g}", **d4,
             none="no fit (fewer than 5 sizes above 10 ms)")
    a5.axhline(3600, color=AXIS, lw=1, ls=":")
    a5.annotate("time limit 3,600 s", (a5.get_xlim()[1], 3600), xytext=(-2, 3), textcoords="offset points",
                ha="right", fontsize=7.5, color=TEXT2)
    style(a5, "seconds to prove the optimum (one run)", "EVIL graphs: KaMIS branch-and-reduce, per gadget", N, ncol=2,
          headroom=0.3)

    # (f) one EVIL gadget, every classical solver
    for start, mk, ls, filled, name in (("KaMIS branch-and-reduce", "D", "-", True, "branch-and-reduce, to prove"),
                                        ("OR-Tools CP-SAT", "s", "--", True, "CP-SAT, to prove (limit 30 s)"),
                                        ("KaMIS ReduMIS", "o", "-", False, "ReduMIS, to the optimum (median of 10)"),
                                        ("ARW", "^", "--", False, "ARW local search, to the optimum (median of 10)")):
        draw(a6, get("evil-s3m25", start), "all", mk, ls, name, filled=filled, **d4,
             none="no fit (fewer than 5 sizes above its floor)")
    style(a6, "seconds (median over runs, or one run)", "EVIL graphs, gadget s3m25: four classical solvers", N)

    fig.text(0.006, 0.006,
             "Points: medians per N (faded: outside the fitted window). Lines: fits of log cost against N; b = growth "
             "factor per vertex, [95% bootstrap interval] (none with one run per N).\nTop row in shots, bottom row in "
             "seconds: compare slopes within a panel only. Hardware curves use a schedule that does not grow with N, "
             "which can make them flatter than the best protocol (Rønnow et al. 2014).\nTimes of 0 ms (below the "
             "timer resolution) are not drawn: on the Rydberg graphs every classical solver proves the optimum in "
             "milliseconds. Data: problems/mis/LEADERBOARD.md, \"Scaling of the cost to target\".",
             fontsize=7.2, color=TEXT2, ha="left", va="bottom", linespacing=1.3)
    fig.tight_layout(rect=(0, 0.055, 1, 0.96), w_pad=1.2, h_pad=2.0)
    return fig


def ksat(data: dict) -> plt.Figure:
    by = {c["id"]: c for c in data["curves"]}
    n = "n (variables)"
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13.5, 4.6), facecolor="white")
    fig.suptitle("K-SAT (MAX 3-SAT of Pelofske et al. 2023, one instance per n): cost to reach the optimum, against n",
                 x=0.008, ha="left", fontsize=11, fontweight="bold", color=TEXT)

    def ideal(ax, p, style_):
        c = by.get(f"pelofske2023:ideal-p{p}")
        if c:
            exact_line(ax, c, "all", style_, f"p = {p}, noiseless (exact)", var="n")

    for p, mk, ls in ((1, "o", "-"), (2, "s", "--")):
        c = by.get(f"pelofske2023:IonQ Forte:p{p}")
        if c:
            draw(a1, c, "all", mk, ls, f"p = {p}, IonQ Forte (2,500 shots per circuit)", var="n")
    ideal(a1, 1, "-")
    ideal(a1, 2, "--")
    style(a1, "shots for the optimum at 99% (S99)", "QAOA on IonQ Forte and noiselessly, p = 1 and 2", n,
          headroom=0.9)

    for p, mk, ls in ((1, "o", "-"), (2, "s", "--"), (10, "D", ":")):
        c = by.get(f"pelofske2023:Quantinuum H1-1:p{p}")
        if c:
            draw(a2, c, "all", mk, ls, f"p = {p}, Quantinuum H1-1 (40 shots per circuit)", filled=p == 1,
                 none="no fit (fewer than 5 optimal shots from n = "
                      f"{c['closed_at']})" if c.get("closed_at") else "no fit")
    ideal(a2, 10, ":")
    style(a2, "shots for the optimum at 99% (S99)", "QAOA on Quantinuum H1-1, and p = 10 noiselessly", n,
          headroom=0.9)

    c = by.get("2026-11-27_exhaustive_qvsc-baselines")
    if c:
        draw(a3, c, "all", "o", "-", "Exhaustive search, all 2ⁿ assignments (one run)",
             none="no fit (fewer than 5 sizes above the floor)", var="n")
        a3.axhline(c["floor"], color=AXIS, lw=1, ls=":")
        a3.annotate(f"fit floor {c['floor'] * 1000:g} ms", (a3.get_xlim()[0], c["floor"]), xytext=(2, 3),
                    textcoords="offset points", ha="left", fontsize=7.5, color=TEXT2)
    style(a3, "seconds to prove the optimum", "Classical: exhaustive search (QvsC, 1 thread)", n)

    fig.text(0.008, 0.012,
             "Points: S99 or seconds per n (faded: outside the fitted window). Lines through points: fits of log cost "
             "against n, b = growth factor per variable [95% bootstrap interval, shot noise only: one instance per n]. "
             "Noiseless lines: exact probabilities of the same circuits,\nfitted up to n = 20 (QvsC does not reproduce "
             "the published ratios at n = 21, 22). Angles optimized per instance in simulation, p fixed. Shots and "
             "seconds are different units. Data: problems/ksat/LEADERBOARD.md.",
             fontsize=7.2, color=TEXT2, ha="left", va="bottom", linespacing=1.3)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95), w_pad=1.5)
    return fig


def marketsplit(data: dict) -> plt.Figure:
    fams = [("qoblib/random", "QOBLIB random, m = 3–7", (2.6, 7.4)),
            ("qoblib/planted", "QOBLIB planted, m = 8–15", (7.6, 15.4)),
            ("hidden", "Hidden planted, m = 10–15", (9.6, 15.4))]
    marks = ["o", "s", "D", "^", "v", "P", "X", "<"]
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 6.4), facecolor="white")
    fig.suptitle("Market Split: median time to a solution of A x = b, against the number of rows m", x=0.008,
                 ha="left", fontsize=11, fontweight="bold", color=TEXT)
    order, fits = {}, {}
    for c in data["curves"]:
        order.setdefault(c["method"], len(order))
        if c["fits"]["all"]:
            fits.setdefault(c["method"], []).append(c)
    col = colour("classical")
    for ax, (fam, title, xlim) in zip(axes, fams):
        for c in (c for c in data["curves"] if c["family"] == fam):
            mk, mine = marks[order[c["method"]] % len(marks)], c["source"] == "verified, re-run"
            ls = "-" if mine else "--"
            pts = [(p["n"], p["median"]) for p in c["points"] if p["median"] and p["median"] > 0]
            ax.plot([m for m, _ in pts], [t for _, t in pts], ls, color=colour(c["paradigm"]), lw=1, alpha=0.5,
                    zorder=2)
            draw(ax, c, "all", mk, ls, "", filled=mine, none="")
        ax.axhline(3600, color=AXIS, lw=1, ls=":")
        ax.annotate("QvsC time limit 3,600 s", (xlim[0], 3600), xytext=(2, 3), textcoords="offset points",
                    ha="left", fontsize=7.5, color=TEXT2)
        style(ax, "seconds (median over the 12 instances of m)", title, "m (rows); n = 10 (m − 1) variables",
              headroom=0, legend=False)
        ax.set_xlim(*xlim)
        ax.set_ylim(1e-3, 1e5)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(1))
    handles = []
    for method, k in order.items():
        c = next(c for c in data["curves"] if c["method"] == method)
        mine = c["source"] == "verified, re-run"
        label = method.replace(", QvsC rerun", "") + (" (QvsC run)" if mine else " (QOBLIB)")
        for f in fits.get(method, []):
            label += f"\n{fit_text(f['fits']['all'], var='m')} ({f['family_title'].split(' (')[0]})"
        handles.append(matplotlib.lines.Line2D([], [], marker=marks[k % len(marks)], ls="-" if mine else "--",
                                               color=col, mfc=col if mine else "white", mec=col, mew=1.2, ms=4.5,
                                               label=label))
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.008, 0.075), ncol=3, fontsize=7.3,
               frameon=False, handlelength=2.6, columnspacing=1.5, labelspacing=0.6)
    fig.text(0.008, 0.012,
             "Points: median time per m over 12 instances, an unsolved instance counting as infinite; a curve ends at "
             "the first m where half of the instances or more are unsolved, or where a published row stops reporting "
             "every instance. Solid, filled:\nQvsC runs (1 thread); dashed, hollow: times published in QOBLIB, on "
             "the authors' hardware. Medians below 1 ms or below the row's timer resolution are not drawn.\nOnly one "
             "row has 5 values of m above its fit floor (b per row m). Hybrid QOBLIB rows ran 1 to 4 instances per m: "
             "no median. Data: problems/marketsplit/LEADERBOARD.md.",
             fontsize=7.2, color=TEXT2, ha="left", va="bottom", linespacing=1.3)
    fig.tight_layout(rect=(0, 0.2, 1, 0.95), w_pad=1.5)
    return fig


DRAW = {"labs": labs, "mis": mis, "ksat": ksat, "marketsplit": marketsplit}


def main(argv: list[str] | None = None) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tracks = (sys.argv[1:] if argv is None else argv) or sorted(DRAW)
    for t in tracks:
        src = DATA / f"{t}.json"
        data = json.loads(src.read_text(encoding="utf-8"))
        if not data.get("curves"):
            print(f"skip {t}: {src.relative_to(ROOT)} has no curves")
            continue
        fig = DRAW[t](data)
        out = OUT / f"{t}-scaling.svg"
        fig.savefig(out, format="svg", metadata={"Date": None, "Creator": None}, facecolor="white")
        plt.close(fig)
        print("wrote", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
