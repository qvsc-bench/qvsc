"""Figures of the QvsC preprint, drawn from the repository data.

    pip install matplotlib
    python paper/scripts/make_figures.py      # from the repository root

Writes paper/generated/fig_*.pdf. Data: docs/data/*.json and the submission folders, read through the
leaderboard modules (the same code that builds LEADERBOARD.md).
"""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "paper" / "generated"
DATA = ROOT / "docs" / "data"

# categorical slots of a colour-blind-checked palette (fixed order; markers are the secondary encoding)
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"

plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
    "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.5,
    "legend.frameon": False, "pdf.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})
COL = 3.375   # one column of a two-column APS page, inches
FULL = 7.0


def load(problem: str) -> dict:
    return json.loads((DATA / f"{problem}.json").read_text(encoding="utf-8"))


def instances(d: dict) -> dict:
    i = d["instances"]
    return dict(i) if isinstance(i, list) else i


# ===================================================================== MIS on Rydberg graphs

def fig_mis():
    d = load("mis")
    I = instances(d)
    subs = d["submissions"]
    groups = [
        ("Ebadi et al. 2022, raw shots", ["ref:literature/ebadi22-raw"], C[0], ["o"]),
        ("Schuetz et al. 2026, Aquila, raw shots", ["ref:literature/schuetz26-qaa-raw"], C[1], ["s"]),
        ("Rava et al. 2025 (Aquila, Fresnel, QAA)\nand Pelofske 2026 (Aquila), raw shots",
         ["ref:literature/rava25-aquila-qaa", "ref:literature/rava25-fresnel-qaa", "ref:literature/pelofske26-aquila"],
         C[2], ["^", "v", "D"]),
    ]
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 2.5), gridspec_kw={"width_ratios": [1.25, 1]})
    for label, ids, color, markers in groups:
        first = True
        for rid, mk in zip(ids, markers):
            sizes = subs[rid]["sizes"]
            xs = [I[n]["n"] for n in sizes]
            ys = [sizes[n] / I[n]["best_known"] for n in sizes]
            a.scatter(xs, ys, s=14, marker=mk, facecolor=color, edgecolor="white", linewidth=0.4, alpha=0.9,
                      label=label if first else None, zorder=3)
            first = False
    a.axhline(1.0, color=INK, lw=1, zorder=2)
    a.text(4, 1.012, "optimum (proven by KaMIS branch-and-reduce on all 256 graphs)", fontsize=6.5, color=INK,
           va="bottom")
    a.set_xlabel("vertices $n$")
    a.set_ylabel("largest valid raw sample / optimum")
    a.set_ylim(0.6, 1.05)
    a.legend(loc="lower left", handletextpad=0.3, borderaxespad=0.2)
    a.set_title("(a) raw hardware samples on the Rydberg-graph track", loc="left")

    rows = {r["instance"]: r for r in csv.DictReader(open(
        ROOT / "problems/mis/submissions/2026-12-03_kamis-branch-reduce_qvsc-baselines/results.csv", encoding="utf-8"))}
    ry = [n for n, r in I.items() if "rydberg-udg" in r["tracks"]]
    xs = [I[n]["n"] for n in ry]
    t_br = [float(rows[n]["total_time_s"]) for n in ry]
    b.scatter(xs, t_br, s=12, marker="o", facecolor=C[0], edgecolor="white", linewidth=0.3, zorder=3)
    b.set_yscale("log")
    b.set_xlabel("vertices $n$")
    b.set_ylabel("total run time, one CPU thread (s)")
    b.set_ylim(5e-4, 3e-2)
    b.set_title("(b) KaMIS branch-and-reduce: solve and prove", loc="left")
    fig.tight_layout(w_pad=1.5)
    fig.savefig(OUT / "fig_mis_rydberg.pdf", metadata={"CreationDate": None})
    plt.close(fig)


# ===================================================================== scaling with N (all problems)

def _curve(d: dict, cid: str, unit: str | None = None, family: str | None = None) -> dict:
    cs = [c for c in d["curves"] if c["id"] == cid and (unit is None or c["unit"] == unit)
          and (family is None or c.get("family") == family)]
    assert len(cs) == 1, (cid, unit, family, len(cs))
    return cs[0]


def _plot_curve(ax, c: dict, fit_keys, color: str, marker: str, label: str, line_label: bool = True,
                n_max_plot: int | None = None):
    """Median cost per N (filled inside the fit window, open outside), quartile bars, and the fitted lines."""
    fits = [c["fits"][k] for k in fit_keys if (c.get("fits") or {}).get(k)]
    lo = min((f["n_min"] for f in fits), default=None)
    hi = max((f["n_max"] for f in fits), default=None)
    pts = [p for p in c["points"] if p["median"] is not None and p["median"] > 0 and math.isfinite(p["median"])
           and (n_max_plot is None or p["n"] <= n_max_plot)]
    inside = [p for p in pts if lo is not None and lo <= p["n"] <= hi]
    outside = [p for p in pts if p not in inside]
    for group, filled in ((inside, True), (outside, False)):
        if not group:
            continue
        xs = [p["n"] for p in group]
        ys = [p["median"] for p in group]
        err = [[max(p["median"] - (p["q1"] or p["median"]), 0) for p in group],
               [max((p["q3"] or p["median"]) - p["median"], 0) for p in group]]
        if any(p["instances"] > 1 for p in group):
            ax.errorbar(xs, ys, yerr=err, fmt="none", ecolor=color, elinewidth=0.6, alpha=0.6, zorder=2)
        ax.scatter(xs, ys, s=11, marker=marker, facecolor=color if filled else "white", edgecolor=color,
                   linewidth=0.7, zorder=3, label=label if (filled or not inside) else None)
    for i, f in enumerate(fits):
        nn = [f["n_min"], f["n_max"]]
        ax.plot(nn, [math.exp(f["a"] + n * math.log(f["b"])) for n in nn], color=color, lw=1.1,
                ls="-" if i == 0 else (0, (3, 1.5)), zorder=2,
                label=(f"${f['b']:.3f}^N$, $N$ {f['n_min']}–{f['n_max']}" if line_label else None))


def fig_scaling():
    labs, mis, ks, ms = load("labs"), load("mis"), load("ksat"), load("marketsplit")
    fig, axs = plt.subplots(2, 3, figsize=(FULL, 4.9))
    S = "shots (S99)"

    def n_runs(rid):
        return next(r["n_runs"] for r in labs["tracks"]["optimum-known"] if r["id"] == rid)

    a = axs[0, 0]
    _plot_curve(a, _curve(labs, "2026-11-30_mts_qvsc-baselines", "evals"), ["28-66", "28-40"], C[0], "o",
                f"memetic tabu search, {n_runs('2026-11-30_mts_qvsc-baselines')} runs")
    _plot_curve(a, _curve(labs, "2026-11-30_ls_qvsc-baselines", "evals"), ["28-40"], C[1], "s",
                f"steepest descent, {n_runs('2026-11-30_ls_qvsc-baselines')} runs")
    a.set_yscale("log")
    a.set_xlabel("length $N$")
    a.set_ylabel("energy evaluations (median)")
    a.set_title("(a) LABS, classical (QvsC runs)", loc="left")
    a.legend(loc="lower right", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)

    b = axs[0, 1]
    _plot_curve(b, _curve(labs, "qokit-p12", S), ["28-40", "10-26"], C[6], "D", "QAOA $p$=12, exact")
    _plot_curve(b, _curve(labs, "qokit-p1", S), ["28-40"], C[3], "v", "QAOA $p$=1, exact")
    _plot_curve(b, _curve(labs, "2026-12-10_qaoa-p12-sim_qvsc-baselines", S), [], C[2], "o",
                "QAOA $p$=12, sampled (QvsC)", line_label=False)
    b.set_yscale("log")
    b.set_xlabel("length $N$")
    b.set_ylabel("shots to 99% (S99)")
    b.set_title("(b) LABS, noiseless QAOA", loc="left")
    b.legend(loc="upper left", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)

    c = axs[0, 2]
    _plot_curve(c, _curve(mis, "ref:literature/schuetz26-qaa-raw", S, "kings-schuetz"), ["all"], C[0], "o",
                "QAA, Aquila, raw (Q)")
    _plot_curve(c, _curve(mis, "ref:literature/schuetz26-qaa-fixup", S, "kings-schuetz"), ["all"], C[1], "s",
                "QAA + fix-up (H)")
    c.set_yscale("log")
    c.set_xlabel("vertices $N$")
    c.set_ylabel("shots to 99% (S99)")
    c.set_title("(c) MIS, King's graphs of Schuetz et al.", loc="left")
    c.legend(loc="upper left", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)

    e = axs[1, 0]
    for cid, col, mk, lab in [("ref:literature/rava25-aquila-qaa", C[0], "o", "QAA, Aquila"),
                              ("ref:literature/rava25-fresnel-qaa", C[1], "s", "QAA, Fresnel"),
                              ("2026-12-10_lr-qaoa-p10-sim_qvsc-baselines", C[2], "^", "LR-QAOA $p$=10, noiseless"),
                              ("2026-12-10_qaoa-p1-sim_qvsc-baselines", C[3], "v", "QAOA $p$=1, noiseless")]:
        _plot_curve(e, _curve(mis, cid, S, "dugg-rava"), ["all"], col, mk, lab, line_label=False)
    e.set_yscale("log")
    e.set_xlabel("vertices $N$")
    e.set_ylabel("shots to 99% (S99)")
    e.set_title("(d) MIS, unit-disk graphs of Rava et al.", loc="left")
    e.legend(loc="lower right", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)

    f = axs[1, 1]
    _plot_curve(f, _curve(ks, "pelofske2023:IonQ Forte:p1"), ["all"], C[0], "o", "IonQ Forte, $p$=1")
    _plot_curve(f, _curve(ks, "pelofske2023:ideal-p1"), ["all"], C[2], "D", "noiseless $p$=1, exact")
    _plot_curve(f, _curve(ks, "pelofske2023:ideal-p10"), ["all"], C[6], "v", "noiseless $p$=10, exact")
    f.set_yscale("log")
    f.set_xlabel("variables $n$")
    f.set_ylabel("shots to 99% (S99)")
    f.set_title("(e) MAX 3-SAT of Pelofske et al.", loc="left")
    lo, hi = f.get_ylim()
    f.set_ylim(lo, hi * 300)   # room for the legend above the points
    f.legend(loc="upper left", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)

    g = axs[1, 2]
    cs = [x for x in ms["curves"] if x["id"] == "2026-12-04_schroeppel-shamir-cpu_qvsc-baselines"
          and (x.get("fits") or {}).get("all")]
    assert len(cs) == 1
    _plot_curve(g, cs[0], ["all"], C[0], "o", "Schroeppel–Shamir, CPU")
    g.set_yscale("log")
    g.set_xlabel("rows $m$")
    g.set_ylabel("seconds to $Ax=b$ (median)")
    g.set_title("(f) market split, QOBLIB random", loc="left")
    g.legend(loc="upper left", fontsize=5.5, handletextpad=0.2, borderaxespad=0.1)
    fig.tight_layout(w_pad=0.8, h_pad=1.0)
    fig.savefig(OUT / "fig_scaling.pdf", metadata={"CreationDate": None})
    plt.close(fig)


# ===================================================================== Market Split

def fig_marketsplit():
    from qvsc.marketsplit import leaderboard as L
    from qvsc.marketsplit.registry import INDEX, PROBLEM_DIR, load_index

    idx = load_index(INDEX)
    entries = L.load_qoblib(idx)
    entries += [L.load_submission(f, idx) for f in sorted((PROBLEM_DIR / "submissions").iterdir()) if f.is_dir()]
    E = {e.id: e for e in entries}
    ms = sorted({r["m"] for r in idx.values()})
    lines = [
        ("lattice (solvediophant), QOBLIB runs, no limit", "qoblib:20250715_Lattice_Wassermann", C[0], "o", "-"),
        ("lattice (solvediophant), rerun, 1 h", "2026-12-04_solvediophant_qvsc-baselines", C[1], "s", "-"),
        ("Schroeppel–Shamir, CPU, rerun, 1 h", "2026-12-04_schroeppel-shamir-cpu_qvsc-baselines", C[2], "^", "-"),
        ("simulated annealing, QUBO, 1 h", "2026-12-04_sa-qubo_qvsc-baselines", C[3], "v", "-"),
        ("CP-SAT, 1 h", "2026-12-04_cpsat_qvsc-baselines", C[4], "D", "-"),
    ]
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 2.4), sharey=True, gridspec_kw={"width_ratios": [1.6, 1]})
    for label, eid, color, mk, ls in lines:
        e = E[eid]
        xs, ys = [], []
        for m in ms:
            names = [n for n, r in idx.items() if r["family"] == "qoblib" and r["m"] == m]
            xs.append(m)
            ys.append(sum(1 for n in names if n in e.attempted() and e.at_target(n)) / len(names))
        a.plot(xs, ys, color=color, marker=mk, ms=4, mec="white", mew=0.4, ls=ls, label=label)
    a.set_xticks(ms)
    a.set_xlabel("rows $m$ (variables $n = 10(m-1)$)")
    a.set_ylabel("share of instances with $Ax=b$")
    a.set_ylim(-0.03, 1.05)
    per_m = {m: sum(1 for r in idx.values() if r["family"] == "qoblib" and r["m"] == m) for m in ms}
    assert len(set(per_m.values())) == 1
    a.set_title(f"(a) the {sum(per_m.values())} QOBLIB instances, {per_m[ms[0]]} per $m$", loc="left")
    hid_ms = sorted({r["m"] for r in idx.values() if r["family"] == "hidden"})
    for label, eid, color, mk, ls in lines[1:]:
        e = E[eid]
        xs, ys = [], []
        for m in hid_ms:
            names = [n for n, r in idx.items() if r["family"] == "hidden" and r["m"] == m]
            xs.append(m)
            ys.append(sum(1 for n in names if n in e.attempted() and e.at_target(n)) / len(names))
        b.plot(xs, ys, color=color, marker=mk, ms=4, mec="white", mew=0.4, ls=ls)
    b.set_xticks(hid_ms)
    b.set_xlabel("rows $m$")
    hper_m = {m: sum(1 for r in idx.values() if r["family"] == "hidden" and r["m"] == m) for m in hid_ms}
    assert len(set(hper_m.values())) == 1
    b.set_title(f"(b) the {sum(hper_m.values())} hidden instances, {hper_m[hid_ms[0]]} per $m$", loc="left")
    fig.tight_layout(w_pad=1.2)
    h, lab = a.get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, handletextpad=0.3, fontsize=6.5)
    fig.savefig(OUT / "fig_marketsplit.pdf", metadata={"CreationDate": None})
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_mis()
    fig_scaling()
    fig_marketsplit()
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("fig_*.pdf"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
