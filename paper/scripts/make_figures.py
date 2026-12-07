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


# ===================================================================== LABS scaling

def fig_labs():
    from qvsc.labs import leaderboard as L
    from qvsc.labs.registry import load_index

    idx = load_index()
    s = L.load_submission(ROOT / "problems/labs/submissions/2026-11-30_mts_qvsc-baselines", idx)
    assert not s.errors, s.errors
    col = "evals_to_target"
    pts = []
    for name, runs in s.runs.items():
        r = idx[name]
        if r["family"] != "labs":
            continue
        m = L.median_cost(runs, col)
        pts.append((r["n"], m))
    pts.sort()
    sc = L.scaling(s, idx, 28, 66, col)
    fit_pts = [(n, c) for n, c in pts if c and sc["n_min"] <= n <= sc["n_max"]]
    xs = [n for n, _ in fit_pts]
    ys = [math.log(c) for _, c in fit_pts]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    lb = math.log(sc["b"])
    a0 = my - lb * mx

    fig, ax = plt.subplots(figsize=(COL, 2.4))
    ok = [(n, c) for n, c in pts if c]
    ax.scatter([n for n, _ in ok if n < sc["n_min"] or n > sc["n_max"]],
               [c for n, c in ok if n < sc["n_min"] or n > sc["n_max"]],
               s=10, facecolor="white", edgecolor=C[0], linewidth=0.8, zorder=3,
               label="median of 16 runs, not fitted")
    ax.scatter(xs, [c for _, c in fit_pts], s=12, facecolor=C[0], edgecolor="white", linewidth=0.3, zorder=4,
               label=f"fitted, $N$ = {sc['n_min']}–{sc['n_max']}")
    nn = [sc["n_min"], 66]
    ax.plot(nn, [math.exp(a0 + lb * n) for n in nn], color=INK, lw=1,
            label=f"fit: ${sc['b']:.3f}^N$", zorder=2)
    # slope guides from the literature, anchored at the fitted line at N = 28 (slopes only)
    for base, txt, ls in [(1.34, "$1.34^N$: MTS, literature", (0, (4, 2))),
                          (1.46, "$1.46^N$: QAOA $p$=12, simulated", (0, (1, 1.5)))]:
        y0 = math.exp(a0 + lb * 28)
        ax.plot(nn, [y0 * base ** (n - 28) for n in nn], color=INK2, lw=0.9, ls=ls, label=txt, zorder=1)
    if sc["censored_at"]:
        ax.axvline(sc["censored_at"] - 0.5, color=GRID, lw=3, zorder=0)
        ax.text(sc["censored_at"] + 0.8, 30, f"$N\\geq${sc['censored_at']}:\ncensored", fontsize=6, color=INK2,
                ha="left", va="center")
    ax.set_yscale("log")
    ax.set_xlabel("sequence length $N$")
    ax.set_ylabel("energy evaluations to the optimum")
    ax.set_xlim(2, 70)
    ax.set_ylim(3, 3e12)
    ax.legend(loc="upper left", handletextpad=0.3, borderaxespad=0.1, fontsize=6)
    fig.savefig(OUT / "fig_labs_scaling.pdf", metadata={"CreationDate": None})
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
    a.set_title("(a) the 156 QOBLIB instances, 12 per $m$", loc="left")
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
    b.set_title("(b) the 72 hidden instances, 12 per $m$", loc="left")
    fig.tight_layout(w_pad=1.2)
    h, lab = a.get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, handletextpad=0.3, fontsize=6.5)
    fig.savefig(OUT / "fig_marketsplit.pdf", metadata={"CreationDate": None})
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_mis()
    fig_labs()
    fig_marketsplit()
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("fig_*.pdf"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
