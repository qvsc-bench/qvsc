"""Independent check of the numbers of the preprint.

    python paper/scripts/verify_numbers.py

Recomputes numbers that the paper states (abstract, tables, captions and text) from the raw files of the
repository: instance indexes, the results.csv of every run, the published samples, shot counts and
probabilities, and the TOML files of published values. It does not import the qvsc package and does not read
the leaderboard JSON files that paper/scripts/make_numbers.py starts from; the definitions are those of
METRICS.md (target, best of R, median run, S99, window of the scaling fits), written again here from the text.
Each recomputed value is compared with the macro of paper/generated/numbers.tex; the script exits with
status 1 if any differs.
"""

from __future__ import annotations

import csv
import gzip
import io
import math
import re
import statistics
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "problems"
MIN_HITS = 5          # METRICS.md: a sampled size enters a fit while more than half of its instances have >= 5 hits
MIN_POINTS = 5


# ------------------------------------------------------------------ reading

def macros() -> dict[str, str]:
    text = (ROOT / "paper/generated/numbers.tex").read_text(encoding="utf-8")
    return {m.group(1): m.group(2) for m in re.finditer(r"^\\newcommand\{\\(\w+)\}\{(.*)\}\s*$", text, re.M)}


def rows(path: Path) -> list[dict]:
    if path.suffix == ".gz":
        raw = gzip.open(path, "rt", encoding="utf-8").read()
    else:
        raw = path.read_text(encoding="utf-8")
    return list(csv.DictReader(io.StringIO(raw)))


def index(prob: str) -> dict[str, dict]:
    f = P / prob / "instances" / ("index.csv.gz" if prob == "ksat" else "index.csv")
    return {r["name"]: r for r in rows(f)}


def by_instance(path: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows(path):
        out[r["instance"]].append(r)
    return dict(out)


def best_and_median(runs: dict[str, list[dict]], reached) -> tuple[int, int]:
    """Instances reached by some run (best of R) and by at least half of the runs (median run, p >= 0.5)."""
    best = med = 0
    for inst, rs in runs.items():
        k = sum(1 for r in rs if reached(inst, r))
        best += k > 0
        med += 2 * k >= len(rs)
    return best, med


def counts(s: str) -> dict[int, int]:
    """'25:343;24:150' -> {25: 343, 24: 150}."""
    return {int(a): int(b) for a, b in (x.split(":") for x in s.split(";") if x)} if s else {}


# ------------------------------------------------------------------ scaling (METRICS.md, "Scaling with N")

def s99(hits: float, shots: float) -> float:
    p = hits / shots
    if p >= 0.99:
        return 1.0
    if p <= 0:
        return math.inf
    return math.log(0.01) / math.log(1 - p)


def ls_base(points: list[tuple[int, float]]) -> float:
    """Least squares of ln C = a + N ln b over the points; returns b."""
    xs = [n for n, _ in points]
    ys = [math.log(c) for _, c in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return math.exp(slope)


def window(by_n: dict[int, list], lo: int, hi: int, usable) -> tuple[list[tuple[int, float]], int | None]:
    """Points (N, median cost) from lo upwards, closed at the first N whose instances fail `usable`."""
    pts = []
    for n in sorted(k for k in by_n if lo <= k <= hi):
        insts = by_n[n]
        if not usable(insts):
            return pts, n
        pts.append((n, statistics.median(c for c, _ in insts)))
    return pts, None


def fit_samples(insts: list[tuple[int, int, int]], lo: int = 0, hi: int = 10 ** 9):
    """insts: (N, hits, shots). Window: more than half of the instances of N with >= MIN_HITS hits."""
    by_n: dict[int, list] = defaultdict(list)
    for n, h, s in insts:
        by_n[n].append((s99(h, s), h))
    pts, closed = window(by_n, lo, hi, lambda xs: 2 * sum(h >= MIN_HITS for _, h in xs) > len(xs))
    return (ls_base(pts) if len(pts) >= MIN_POINTS else None), pts, closed


def fit_costs(insts: list[tuple[int, float]], lo: int = 0, hi: int = 10 ** 9):
    """insts: (N, cost) with cost = median over runs or an exact value. Window: finite median."""
    by_n: dict[int, list] = defaultdict(list)
    for n, c in insts:
        by_n[n].append((c, None))
    pts, closed = window(by_n, lo, hi, lambda xs: math.isfinite(statistics.median(c for c, _ in xs)))
    return (ls_base(pts) if len(pts) >= MIN_POINTS else None), pts, closed


# ------------------------------------------------------------------ the checks

def main() -> int:
    M = macros()
    out: list[tuple[str, str, str]] = []          # (macro, recomputed, what)

    def check(name: str, value, what: str = "") -> None:
        out.append((name, str(value), what))

    def b3(x: float) -> str:
        return f"{x:.3f}"

    # ============================================================ instance counts
    idx = {p: index(p) for p in ("mis", "maxcut", "ksat", "labs", "marketsplit")}
    check("MISinstances", len(idx["mis"]), "rows of problems/mis/instances/index.csv")
    check("MCinstances", len(idx["maxcut"]))
    check("KSinstances", f"{len(idx['ksat']):,}")
    check("LABSinstances", len(idx["labs"]))
    check("MSinstances", len(idx["marketsplit"]))
    check("TOTALinstances", f"{sum(len(v) for v in idx.values()):,}")

    # ============================================================ MIS
    I = idx["mis"]
    best = {k: int(r["best_known"]) for k, r in I.items()}
    n_of = {k: int(r["n"]) for k, r in I.items()}
    check("MISoptimal", sum(r["status"] == "optimal" for r in I.values()))
    opn = [k for k, r in I.items() if r["status"] != "optimal"]
    check("MISopen", len(opn))
    check("MISopenMinN", min(n_of[k] for k in opn))
    check("MISopenMaxN", f"{max(n_of[k] for k in opn):,}")
    ry = [k for k, r in I.items() if r["family"] == "rydberg-udg"]
    check("MISrydberg", len(ry))
    check("MISrydbergMaxN", max(n_of[k] for k in ry))
    check("MISrydbergMinN", min(n_of[k] for k in ry))
    sub = P / "mis/submissions"
    reach = lambda k, r: r["reported_size"] != "" and int(r["reported_size"]) >= best[k]   # noqa: E731
    br = by_instance(sub / "2026-12-03_kamis-branch-reduce_qvsc-baselines/results.csv")
    cp = by_instance(sub / "2026-11-25_cpsat_qvsc-baselines/results.csv")
    ils = by_instance(sub / "2026-11-25_arw_ils_qvsc-baselines/results.csv")
    check("MISryBRmaxMs", f"{max(float(br[k][0]['total_time_s']) for k in ry) * 1000:.0f}", "B&R, total time, Rydberg graphs")
    check("MISryBRmedianMs", f"{statistics.median(float(br[k][0]['total_time_s']) for k in ry) * 1000:.0f}")
    for rid, name in [("2026-11-25_arw_ils_qvsc-baselines", "ILS"), ("2026-12-03_kamis-redumis_qvsc-baselines", "Redumis"),
                      ("2026-12-03_kamis-online-mis_qvsc-baselines", "Online"),
                      ("2026-12-03_kamis-branch-reduce_qvsc-baselines", "BR"),
                      ("2026-11-25_cpsat_qvsc-baselines", "CPSAT"), ("2026-11-25_greedy_qvsc-baselines", "Greedy")]:
        runs = by_instance(sub / rid / "results.csv")
        b, m = best_and_median(runs, reach)
        check(f"MIS{name}Hits", b, "best of R")
        check(f"MIS{name}Med", m, "median run")
        check(f"MIS{name}Runs", max(len(v) for v in runs.values()), "runs per instance")
    lit = P / "mis/reference/literature"
    for folder, name in [("ebadi22-raw", "EbadiRaw"), ("ebadi22-postprocessed", "EbadiPost"), ("ebadi22-fig4", "EbadiHard"),
                         ("schuetz26-qaa-raw", "SchuetzRaw"), ("schuetz26-qaa-fixup", "SchuetzFix"),
                         ("schuetz26-qredumis", "SchuetzRedu"), ("pelofske26-aquila", "PelAquila"),
                         ("pelofske26-dwave", "PelDWave"), ("rava25-aquila-qaa", "RavaAqQAA"),
                         ("rava25-aquila-qaoa", "RavaAqQAOA"), ("rava25-fresnel-qaa", "RavaFrQAA"),
                         ("rava25-fresnel-qaoa", "RavaFrQAOA"), ("perseguers25-hlinear", "PersH"),
                         ("perseguers25-linear", "PersL")]:
        rs = rows(lit / folder / "results.csv")
        check(f"MIS{name}Att", len(rs), f"rows of {folder}")
        check(f"MIS{name}Hits", sum(1 for r in rs if r["size"] and int(r["size"]) >= best[r["instance"]]))
    for folder, name in [("ebadi22-raw", "Ebadi"), ("pelofske26-aquila", "PelAquila")]:
        rs = rows(lit / folder / "results.csv")
        shots = sum(int(r["shots"]) for r in rs)
        check(f"MIS{name}Shots", f"{shots:,}", "sum of shots")
        check(f"MIS{name}Valid", f"{100 * sum(int(r['valid_shots']) for r in rs) / shots:.1f}", "valid shots / shots, %")
    rs = rows(lit / "schuetz26-qaa-raw/results.csv")
    check("MISSchuetzValid", f"{100 * sum(int(r['valid_shots']) for r in rs) / sum(int(r['shots']) for r in rs):.1f}")
    for folder, name in [("schuetz26-qaa-raw", "SchuetzRaw"), ("ebadi22-raw", "EbadiRaw"), ("pelofske26-aquila", "PelAquila")]:
        att = [r["instance"] for r in rows(lit / folder / "results.csv") if r["size"]]
        check(f"MIS{name}MinN", min(n_of[k] for k in att), "smallest graph with a valid sample")
        check(f"MIS{name}MaxN", max(n_of[k] for k in att))

    # rows on hardware (quantum_protocol.toml) and the instances they report
    proto = tomllib.loads((P / "mis/reference/quantum_protocol.toml").read_text(encoding="utf-8"))
    hw_rows = [k for k, v in proto.items() if v["platform"] == "hardware"]
    hw_inst: set[str] = set()
    for k in hw_rows:
        coll, rid = k.split("/")
        f = P / "mis/reference" / coll / rid
        rr = rows(f / "results.csv") if (f / "results.csv").exists() else rows(f / "results.csv.gz")
        for r in rr:
            if r.get("size") or r.get("reported_value") or r.get("mis_reported") or r.get("opt_reported"):
                hw_inst.add(r["instance"])
    q_hw = sorted(k for k in hw_inst if I[k]["family"] == "qoblib")
    check("MISqhQoblibInst", len(q_hw), "QOBLIB graphs with a hardware value")
    check("MISqhRydbergInst", sum(I[k]["family"] == "rydberg-udg" for k in hw_inst))
    check("MISqhHWInstances", len(hw_inst))
    check("MISqhCPSATmaxS", f"{max(float(cp[k][0]['total_time_s']) for k in q_hw):.1f}")
    check("MISqhBRmaxS", f"{max(float(br[k][0]['total_time_s']) for k in q_hw):.0f}")
    med_ils = []
    for k in q_hw:
        assert all(reach(k, r) for r in ils[k]), k
        med_ils.append(statistics.median(float(r["time_to_best_s"]) for r in ils[k]))
    check("MISqhILSmedMaxMs", f"{max(med_ils) * 1000:.0f}", "max over graphs of the median ILS time to target")
    check("MISqhExperiments", len(hw_rows), "hardware rows in quantum_protocol.toml")
    hw_total = len(hw_rows)
    for prob in ("ksat", "marketsplit"):
        t = tomllib.loads((P / prob / "reference/quantum_protocol.toml").read_text(encoding="utf-8"))
        hw_total += sum(1 for v in t.values() if v["platform"] == "hardware")
    check("TOTALhwRows", hw_total, "hardware rows, all problems")
    # no quantum or hybrid value reaches a target that branch and reduce misses
    br_miss = {k for k, rs in br.items() if not reach(k, rs[0])}
    beats = 0
    for k in proto:
        coll, rid = k.split("/")
        f = P / "mis/reference" / coll / rid
        rr = rows(f / "results.csv") if (f / "results.csv").exists() else rows(f / "results.csv.gz")
        for r in rr:
            v = r.get("size") or r.get("reported_value") or r.get("mis_reported") or r.get("opt_reported")
            if v and r["instance"] in br_miss and int(float(v)) >= best[r["instance"]]:
                beats += 1
    check("MISqhBeatsBR", beats, "quantum/hybrid values at a target that B&R misses")

    # scaling: shots to the optimum, published samples and QvsC's simulated rows
    def mis_samples(folder: str, prefix: str, sims: bool = False):
        insts = []
        if sims:
            for k, rs in by_instance(sub / folder / "results.csv").items():
                if k.startswith(prefix):
                    insts.append((n_of[k], sum(int(r["shots_at_target"]) for r in rs), sum(int(r["shots"]) for r in rs)))
        else:
            for r in rows(lit / folder / "results.csv"):
                if r["instance"].startswith(prefix):
                    insts.append((n_of[r["instance"]], counts(r["size_counts"]).get(best[r["instance"]], 0), int(r["shots"])))
        return fit_samples(insts)

    for folder, prefix, name, sims in [("schuetz26-qaa-raw", "qredumis-", "SchuetzRaw", False),
                                       ("schuetz26-qaa-fixup", "qredumis-", "SchuetzFix", False),
                                       ("ebadi22-postprocessed", "ebadi22-", "EbadiPost", False),
                                       ("rava25-aquila-qaa", "juelich25-dugg-", "RavaAqQAA", False),
                                       ("rava25-fresnel-qaa", "juelich25-dugg-", "RavaFrQAA", False),
                                       ("rava25-aquila-qaoa", "juelich25-dugg-", "RavaAqQAOA", False),
                                       ("rava25-fresnel-qaoa", "juelich25-dugg-", "RavaFrQAOA", False),
                                       ("2026-12-10_lr-qaoa-p10-sim_qvsc-baselines", "juelich25-dugg-", "simLR", True),
                                       ("2026-12-10_qaoa-p1-sim_qvsc-baselines", "juelich25-dugg-", "simPone", True)]:
        b, pts, closed = mis_samples(folder, prefix, sims)
        check(f"MISb{name}", b3(b), "S99 fit, base per vertex")
        check(f"MISb{name}Nmin", pts[0][0])
        check(f"MISb{name}Nmax", pts[-1][0])
        if f"MISb{name}Closed" in M:
            check(f"MISb{name}Closed", closed)
    _, pts, closed = mis_samples("ebadi22-raw", "ebadi22-")
    check("MISbEbadiRawClosed", closed, f"raw Ebadi window closes after {len(pts)} sizes")
    pub = tomllib.loads((P / "mis/reference/published_scaling.toml").read_text(encoding="utf-8"))
    for key, name in [("andrist-bnb", "MISandristBnB"), ("andrist-sa", "MISandristSA")]:
        c = float(re.search(r"2\^\(([\d.]+) N\)", pub[key]["model"]).group(1))
        check(name, f"{2 ** c:.4f}", f"2^c of the published model {pub[key]['model']}")

    # ============================================================ Max-Cut
    C = idx["maxcut"]
    tgt = {k: max(int(r["best_known"]) if r["best_known"] else -10 ** 18,
                  int(r["reference_value"]) if r["reference_value"] else -10 ** 18) for k, r in C.items()}
    msub = P / "maxcut/submissions"
    cut_reach = lambda k, r: r["reported_cut"] != "" and int(r["reported_cut"]) >= tgt[k]   # noqa: E731
    for rid, name in [("2026-11-27_sa_qvsc-baselines", "SA"), ("2026-11-27_tabu_qvsc-baselines", "Tabu"),
                      ("2026-11-27_bm_qvsc-baselines", "BM"), ("2026-11-27_cpsat_qvsc-baselines", "CPSAT"),
                      ("2026-11-27_greedy-ls_qvsc-baselines", "Greedy"), ("2026-11-27_exact_qvsc-baselines", "Exact")]:
        runs = by_instance(msub / rid / "results.csv")
        b, m = best_and_median(runs, cut_reach)
        check(f"MC{name}Hits", b, "best of R")
        check(f"MC{name}Med", m, "median run")
        check(f"MC{name}Runs", max(len(v) for v in runs.values()))
        if name == "CPSAT":
            check("MCCPSATAtt", len(runs))
            check("MCCPSATMaxN", max(int(C[k]["n"]) for k in runs))
        if name == "Exact":
            check("MCExactMaxN", max(int(C[k]["n"]) for k in runs))
    qv: dict[str, int] = defaultdict(lambda: -10 ** 18)       # best cut of any QvsC run (simulated rows included)
    for f in sorted(p for p in msub.iterdir() if p.is_dir()):
        for r in rows(f / "results.csv"):
            if r["reported_cut"]:
                qv[r["instance"]] = max(qv[r["instance"]], int(r["reported_cut"]))
    rep: dict[str, dict[str, int]] = {}
    for folder in ("ma-hao-moh", "benlic-hao-bls", "mqlib-best", "mqlib-burer2002"):
        rep[folder] = {r["instance"]: int(r["value"]) for r in rows(P / "maxcut/reference/literature" / folder / "results.csv")}
    fam = lambda *fs: [k for k, r in C.items() if r["family"] in fs]   # noqa: E731
    gset = fam("gset")
    check("MCgset", len(gset))
    check("MCbiqmac", len(fam("biqmac")))
    check("MCmqlib", len(fam("mqlib")))
    check("MCplanted", len(fam("planted")))
    check("MCgsetQvsC", sum(qv[k] >= tgt[k] for k in gset), "G-set at target, union of QvsC runs")
    sa_runs = by_instance(msub / "2026-11-27_sa_qvsc-baselines/results.csv")
    check("MCgsetSA", sum(any(cut_reach(k, r) for r in sa_runs[k]) for k in gset), "G-set at target, SA best of 10")

    def below(keys, with_reported: bool) -> int:
        n = 0
        for k in keys:
            hit = qv[k] >= tgt[k] or (with_reported and any(v.get(k, -1) >= tgt[k] for v in rep.values()))
            n += not hit
        return n
    for fams, name in [(("gset",), "gset"), (("gset", "biqmac", "mqlib"), "literature"), (("biqmac",), "biqmac"), (("mqlib",), "mqlib")]:
        check(f"MC{name}Below", below(fam(*fams), False), "no QvsC run at target")
        check(f"MC{name}BelowAll", below(fam(*fams), True), "no row at all at target")
    check("MCanyHit", sum(qv[k] >= tgt[k] for k in C))
    check("MCplantedMissed", below(fam("planted"), False))
    wish = [k for k in fam("planted") if k.startswith("planted-wishart-")]
    wmiss = [k for k in wish if qv[k] < tgt[k]]
    check("MCwishart", len(wish))
    check("MCwishartMissed", len(wmiss))
    check("MCwishartMissedMinN", min(int(C[k]["n"]) for k in wmiss))
    check("MCwishartMissedMaxN", max(int(C[k]["n"]) for k in wmiss))
    check("MCwishartMissedGate", sum(int(C[k]["n"]) <= int(M["MCgateQubits"]) for k in wmiss))
    loops = [k for k in fam("planted") if k.startswith("planted-loops-")]
    lmiss = [k for k in loops if qv[k] < tgt[k]]
    check("MCloops", len(loops))
    check("MCloopsMissed", len(lmiss))
    check("MCloopsMissedMinN", f"{min(int(C[k]['n']) for k in lmiss):,}")
    check("MCtargetLiterature", sum(1 for k in fam("gset", "biqmac", "mqlib") if C[k]["reference_value"]
                                    and int(C[k]["reference_value"]) > int(C[k]["best_known"] or -1)),
          "literature value above every verified cut")
    check("MCgsetAbove", sum(1 for k in gset if C[k]["reference_value"] and int(C[k]["reference_value"]) > int(C[k]["best_known"] or -1)))
    sg = [k for k in C if k.startswith("sg3dl")]
    check("MCsgThreeD", len(sg))
    check("MCsgAbove", sum(1 for k in sg if tgt[k] > int(C[k]["best_known"])))
    gate = [k for k, r in C.items() if "gate-scale" in r["tracks"].split(";")]
    check("MCgateQubits", max(int(C[k]["n"]) for k in gate), "largest graph of the gate-scale track")
    for folder, name in [("ma-hao-moh", "MOH"), ("benlic-hao-bls", "BLS"), ("mqlib-best", "MQbest"), ("mqlib-burer2002", "MQburer")]:
        v = rep[folder]
        check(f"MC{name}Inst", len(v), f"instances of {folder}")
        check(f"MC{name}Hits", sum(x >= tgt[k] for k, x in v.items()))
        check(f"MC{name}QvsC", sum(qv[k] >= tgt[k] for k in v), "QvsC at target on the same instances")
        check(f"MC{name}Higher", sum(x > qv[k] for k, x in v.items()), "published value above QvsC's best")
        check(f"MC{name}Lower", sum(x < qv[k] for k, x in v.items()), "QvsC's best above the published value")
    moh = rep["ma-hao-moh"]
    check("MCMOHgset", sum(1 for k, x in moh.items() if C[k]["family"] == "gset" and x >= tgt[k]))
    check("MCMOHsg", sum(1 for k, x in moh.items() if k.startswith("sg3dl") and x >= tgt[k]))
    mq = rows(P / "maxcut/reference/literature/mqlib-best/results.csv")
    check("MCMQlimitMedian", f"{statistics.median(float(r['limit_s']) for r in mq):.2f}")
    check("MCMQlimitMax", f"{max(float(r['limit_s']) for r in mq):.0f}")
    check("MCMQheuristics", "/".join(sorted({r["heuristics"] for r in mq})))
    # simulated annealing at 99% of the target, from the logged trajectories (time, cut) of each run
    base = msub / "2026-11-27_sa_qvsc-baselines/trajectories"
    nb = nm = nf = 0
    t_first = []
    for k in C:
        hit = []
        for run in range(1, 11):
            t99 = None
            with gzip.open(base / k / f"run-{run}.traj.gz", "rt", encoding="utf-8") as fh:
                for line in fh:
                    t, cut = line.split()
                    if int(cut) * 100 >= 99 * tgt[k]:
                        t99 = float(t)
                        break
            hit.append(t99)
        nb += any(h is not None for h in hit)
        nm += 2 * sum(h is not None for h in hit) >= len(hit)
        nf += hit[0] is not None
        if hit[0] is not None:
            t_first.append(hit[0])
    check("MCSAnineBest", nb, "SA at 99% of the target, best of 10")
    check("MCSAnineMed", nm, "median run")
    check("MCSAnineFirst", nf, "run 1")
    check("MCSAnineTime", f"{statistics.median(t_first):.3f}".rstrip("0"), "median time of run 1 to 99%")

    # ============================================================ K-SAT
    K = idx["ksat"]
    ks_n = {k: int(r["n"]) for k, r in K.items() if r["source"] == "pelofske2023"}
    check("KSpelofske", len(ks_n))
    check("KSpelMinN", min(ks_n.values()))
    check("KSpelMaxN", max(ks_n.values()))
    check("KSsatlib", f"{sum(1 for r in K.values() if r['tracks'] == 'satlib-uf20'):,}")
    hw = rows(P / "ksat/reference/pelofske2023/runs.csv.gz")
    pairs = {(r["device"], r["name"]) for r in hw}
    check("KStwinPairs", len(pairs), "(device, instance) pairs with hardware shots")
    check("KShwHits", len({(r["device"], r["name"]) for r in hw if int(r["optimal_shots"]) > 0}), "pairs with an optimal shot")
    for dev, key in [("IonQ Aria 1", "Aria"), ("IonQ Forte", "Forte"), ("IonQ Harmony", "Harmony"), ("Quantinuum H1-1", "Hone")]:
        mine = [r for r in hw if r["device"] == dev]
        check(f"KS{key}Att", len({r["name"] for r in mine}))
        check(f"KS{key}Hits", len({r["name"] for r in mine if int(r["optimal_shots"]) > 0}))
        check(f"KS{key}MaxN", max(int(r["n"]) for r in mine))
        check(f"KS{key}Shots", f"{sum(int(r['shots']) for r in mine):,}", "published shots, all depths")
        inst_ = {r["name"]: r for r in rows(P / "ksat/reference/pelofske2023/instances.csv")}
        tot = defaultdict(lambda: [0, 0])
        for r in mine:
            tot[r["name"]][0] += int(r["optimal_shots"])
            tot[r["name"]][1] += int(r["shots"])
        check(f"KS{key}AboveRandom", sum(h / s > int(inst_[k]["optimal_assignments"]) / 2 ** int(inst_[k]["n"])
                                         for k, (h, s) in tot.items()), "optimal-shot fraction above uniform guessing")
    th = 0
    for f in sorted((P / "ksat/submissions").glob("*twin*")):
        runs = by_instance(f / "results.csv")
        th += sum(any(int(r["shots_at_target"]) > 0 for r in rs) for rs in runs.values())
    check("KStwinHits", th, "noiseless twins, best of R")
    ex = [r for r in rows(P / "ksat/submissions/2026-11-27_exhaustive_qvsc-baselines/results.csv") if r["instance"] in ks_n]
    check("KSExhAtt", len(ex))
    check("KSExhTts", f"{statistics.median(float(r['time_to_solution_s']) for r in ex) * 1e6:.0f}", "median, microseconds")
    # the curve of exhaustive search is in the time that proves the optimum: the full enumeration
    check("KSExhMaxMs", f"{max(float(r['total_time_s']) for r in ex) * 1000:.1f}", "max time of the full enumeration")
    check("KSExhMaxN", max(ks_n[r["instance"]] for r in ex))
    above = sorted(ks_n[r["instance"]] for r in ex if float(r["total_time_s"]) >= 0.01)
    check("KSExhFitFrom", above[0], "first n with a time above the 10 ms floor")
    check("KSExhFitSizes", len(above))
    # Forte, depth 1: the shot files of the same instance pooled, S99 per instance, fit on the window
    pool: dict[tuple[str, int, str], list[int]] = defaultdict(lambda: [0, 0])
    for r in hw:
        g = pool[(r["device"], int(r["p"]), r["name"])]
        g[0] += int(r["optimal_shots"])
        g[1] += int(r["shots"])
    for p, nm_ in [(1, "One"), (2, "Two")]:
        insts = [(ks_n[name], h, s) for (dev, pp, name), (h, s) in pool.items() if dev == "IonQ Forte" and pp == p]
        b, pts, closed = fit_samples(insts)
        check(f"KSForteb{nm_}", b3(b), f"IonQ Forte p = {p}, S99 fit")
        if p == 1:
            check("KSFortebOneNmin", pts[0][0])
            check("KSFortebOneNmax", pts[-1][0])
        ideal = rows(P / "ksat/reference/pelofske2023/ideal.csv")
        same = [(int(r["n"]), s99(float(r["p_optimal_qvsc"]), 1.0)) for r in ideal
                if int(r["p"]) == p and pts[0][0] <= int(r["n"]) <= pts[-1][0]]
        check(f"KSForteb{nm_}Noiseless", b3(fit_costs(same)[0]), f"noiseless, same n, p = {p}")
    others = []
    for (dev, p) in {(d, pp) for d, pp, _ in pool}:
        insts = [(ks_n[name], h, s) for (d, pp, name), (h, s) in pool.items() if d == dev and pp == p]
        if dev == "IonQ Forte" or len(insts) < MIN_POINTS:      # a curve needs at least 5 sizes
            continue
        _, pts, closed = fit_samples(insts)
        if closed is not None:
            others.append(closed)
    check("KSotherClosedMin", min(others), "other devices: first size that closes the window")
    check("KSotherClosedMax", max(others))
    ideal = rows(P / "ksat/reference/pelofske2023/ideal.csv")
    for p, nm_ in [(1, "One"), (2, "Two"), (10, "Ten")]:
        hi = int(M[f"KSidealb{nm_}Nmax"])
        pts = [(int(r["n"]), s99(float(r["p_optimal_qvsc"]), 1.0)) for r in ideal if int(r["p"]) == p and int(r["n"]) <= hi]
        check(f"KSidealb{nm_}", b3(fit_costs(pts)[0]), f"noiseless p = {p}, n <= {hi}")
    # RandCSPBench, score S = solved / known satisfiable among the attempted instances
    rc = P / "ksat/reference/randcspbench"
    track_of = {k: r["tracks"] for k, r in K.items() if r["source"] == "randcspbench"}
    known = {k for k, r in K.items() if r["source"] == "randcspbench" and r["status"] == "sat-reported"}
    for k_, kname in [(3, "Three"), (4, "Four")]:
        for track, tn in [(f"{k_}sat", ""), (f"{k_}sat-ood", "OOD")]:
            check(f"KS{kname}{tn}Inst", f"{sum(1 for t in track_of.values() if t == track):,}")
            check(f"KS{kname}{tn}Known", f"{sum(1 for k in known if track_of[k] == track):,}")
            for fname, key in [("FMS_nsteps=100N^2", "FMS"), ("SimulatedAnnealing_nsteps=1000N^2", "SA"),
                               ("QuerySAT_niters=2N_Ntrain=256", "QuerySAT"),
                               ("NeuroSAT_unsupervised_niters=2N_Ntrain=256", "NeuroSAT"),
                               ("SurveyPropagation_frac-decimated=0.00125", "SP")]:
                rr = [r for r in rows(rc / f"{k_}SAT_{fname}.csv.gz") if track_of.get(r["name"]) == track]
                kn = [r for r in rr if r["name"] in known]
                check(f"KS{kname}{tn}{key}", f"{100 * sum(r['unsat'] == '0' for r in kn) / len(kn):.2f}", f"{fname}, {track}")

    # ============================================================ LABS
    L = idx["labs"]
    plain = {k: r for k, r in L.items() if r["family"] == "labs"}
    check("LABSplain", len(plain))
    check("LABSskew", len(L) - len(plain))
    check("LABSoptimal", sum(r["status"] == "optimal" for r in plain.values()))
    check("LABSmaxOptN", max(int(r["n"]) for r in plain.values() if r["status"] == "optimal"))
    check("LABSmaxN", max(int(r["n"]) for r in plain.values()))
    check("LABSminN", min(int(r["n"]) for r in plain.values()))
    lb = {k: int(r["best_known"]) for k, r in L.items()}
    lreach = lambda k, r: int(r["energy"]) <= lb[k]   # noqa: E731
    lsub = P / "labs/submissions"
    mts = by_instance(lsub / "2026-11-30_mts_qvsc-baselines/results.csv")
    opt = {k: v for k, v in mts.items() if k in plain and plain[k]["status"] == "optimal"}
    opn_ = {k: v for k, v in mts.items() if k in plain and plain[k]["status"] != "optimal"}
    b, m = best_and_median(opt, lreach)
    check("LABSmtsOptHits", b)
    check("LABSmtsOptMed", m)
    check("LABSmtsOptTotal", len(opt))
    check("LABSmtsOptRuns", max(len(v) for v in opt.values()))
    b, m = best_and_median(opn_, lreach)
    check("LABSmtsOpenHits", b)
    check("LABSmtsOpenMed", m)
    check("LABSmtsOpenTotal", len(opn_))
    check("LABSmtsOpenRuns", max(len(v) for v in opn_.values()))
    skew = by_instance(lsub / "2026-11-30_mts-skew_qvsc-baselines/results.csv")
    b, m = best_and_median(skew, lreach)
    check("LABSmtsSkewHits", b)
    check("LABSmtsSkewMed", m)
    check("LABSmtsSkewTotal", len(skew))
    ls = by_instance(lsub / "2026-11-30_ls_qvsc-baselines/results.csv")
    ls_opt = {k: v for k, v in ls.items() if k in plain and plain[k]["status"] == "optimal"}
    b, m = best_and_median(ls_opt, lreach)
    check("LABSlsOptHits", b)
    check("LABSlsOptMed", m)
    check("LABSlsAtt", len(ls_opt))
    check("LABSlsRuns", max(len(v) for v in ls_opt.values()))

    def mts_cost(col: str):
        out_ = []
        for k, rs in opt.items():
            c = [float(r[col]) if r["reached"] == "1" else math.inf for r in rs]
            out_.append((int(plain[k]["n"]), statistics.median(c)))
        return out_
    for col, unit, nm_ in [("evals_to_target", "evaluations", ""), ("time_to_target_s", "seconds", "Sec")]:
        for lo, hi, w in [(28, 66, "Wide"), (28, 40, "Narrow")]:
            b, pts, closed = fit_costs(mts_cost(col), lo, hi)
            check(f"LABSb{w}{nm_}", b3(b), f"MTS, {unit}, N {lo}-{hi}")
            check(f"LABSb{w}{nm_}Nmax", pts[-1][0])
            if w == "Wide" and nm_ == "":
                check("LABSbWideClosed", closed)
    lsc = []
    for k, rs in ls_opt.items():
        lsc.append((int(plain[k]["n"]), statistics.median(float(r["evals_to_target"]) if r["reached"] == "1" else math.inf for r in rs)))
    check("LABSlsbNarrow", b3(fit_costs(lsc, 28, 40)[0]), "steepest descent, evaluations, N 28-40")
    qk = rows(P / "labs/reference/qokit/fixed_parameters.csv.gz")
    for p, lo, hi, name in [(12, 28, 40, "LABSqokitTwelveWide"), (12, 10, 26, "LABSqokitTwelveSmall"), (1, 28, 40, "LABSqokitOneWide")]:
        pts = [(int(r["N"]), s99(float(r["p_opt_fixed"]), 1.0)) for r in qk if int(r["p"]) == p and lo <= int(r["N"]) <= hi]
        check(name, b3(fit_costs(pts)[0]), f"QOKit, fixed parameters, p = {p}, N {lo}-{hi}")
    sim = by_instance(lsub / "2026-12-10_qaoa-p12-sim_qvsc-baselines/results.csv")
    insts = [(int(L[k]["n"]), sum(int(r["shots_at_target"]) for r in rs), sum(int(r["shots"]) for r in rs)) for k, rs in sim.items()]
    check("LABSsimbTwelve", b3(fit_samples(insts, 10, 26)[0]), "QvsC's simulated p = 12, S99, N 10-26")
    for lo, hi, name in [(27, 37, "LABSsameNCadavid"), (27, 60, "LABSsameNIso")]:
        check(name, b3(fit_costs(mts_cost("evals_to_target"), lo, hi)[0]), f"QvsC's MTS, evaluations, N {lo}-{hi}")
    pl = tomllib.loads((P / "labs/reference/published_scaling.toml").read_text(encoding="utf-8"))

    def pubtxt(key: str) -> str:
        v = pl[key]
        return f"{v['b_evals']:.{v['decimals']}f}" if "decimals" in v else str(v["b_evals"])
    for key, name in [("lmats-odd", "LABSpubLmatsOdd"), ("lmats-even", "LABSpubLmatsEven"), ("cadavid-mts", "LABSpubCadavid"),
                      ("cadavid-qe-mts", "LABSpubQEMTS"), ("lau-gangat-n4", "LABSpubIso"),
                      ("sciorilli-pce-even", "LABSpubPCEeven"), ("sciorilli-pce-odd", "LABSpubPCEodd"),
                      ("shaydulin-qaoa-qmf", "LABSpubQMF")]:
        check(name, pubtxt(key), f"b_evals of [{key}] in published_scaling.toml")
    for key, name in [("cadavid-mts", "LABSpubCadavidRange"), ("cadavid-qe-mts", "LABSpubQEMTSRange"), ("lau-gangat-n4", "LABSpubIsoRange")]:
        check(name, "--".join(str(x) for x in pl[key]["window"]), f"window of [{key}]")

    # ============================================================ market split
    S = idx["marketsplit"]
    q = {k for k, r in S.items() if r["family"] == "qoblib"}
    hid = {k for k, r in S.items() if r["family"] == "hidden"}
    check("MSqoblib", len(q))
    check("MShidden", len(hid))
    check("MSqoblibMinM", min(int(S[k]["m"]) for k in q))
    check("MSqoblibMaxM", max(int(S[k]["m"]) for k in q))
    check("MShiddenMinM", min(int(S[k]["m"]) for k in hid))
    check("MShiddenMaxM", max(int(S[k]["m"]) for k in hid))
    msub_ = P / "marketsplit/submissions"

    def solved(rid: str) -> set[str]:
        return {k for k, rs in by_instance(msub_ / rid / "results.csv").items() if any(r["best_l1"] == "0" for r in rs)}
    sd = solved("2026-12-04_solvediophant_qvsc-baselines")
    ss = solved("2026-12-04_schroeppel-shamir-cpu_qvsc-baselines")
    sa = solved("2026-12-04_sa-qubo_qvsc-baselines")
    cps = solved("2026-12-04_cpsat_qvsc-baselines")
    check("MSsdHits", len(sd & q))
    check("MSsdHiddenHits", len(sd & hid))
    check("MSsdMaxM", max(int(S[k]["m"]) for k in sd))
    check("MSssHits", len(ss & q))
    check("MSssMaxM", max(int(S[k]["m"]) for k in ss))
    check("MSsaHits", len(sa & q))
    check("MScpHits", len(cps & q))
    check("MSsaMaxM", max(int(S[k]["m"]) for k in sa))
    check("MSsaMaxN", max(int(S[k]["n"]) for k in sa))
    check("MScpMaxN", max(int(S[k]["n"]) for k in cps))
    opn_ms = {k for k, r in S.items() if "open" in r["tracks"].split(";")}
    check("MSopen", len(opn_ms))
    check("MSsdOpenHits", len(sd & opn_ms))
    # instances that nobody solves: QvsC's runs and every published row with solution files or reported values
    anyone = set(sd | ss | sa | cps)
    for f in sorted(msub_.iterdir()):
        if (f / "results.csv").exists():
            anyone |= solved(f.name)
    for f in sorted((P / "marketsplit/reference/qoblib").iterdir()):
        for name in ("results.csv", "results.csv.gz"):
            if (f / name).exists():
                for r in rows(f / name):
                    if r.get("best_l1") == "0" or r.get("solved") in ("1", "True", "true") or r.get("at_target") == "1":
                        anyone.add(r["instance"])
    uns = sorted(opn_ms - anyone)
    check("MSopenUnsolved", len(uns), "open instances that no row solves")
    if uns:
        check("MSopenUnsolvedMinM", min(int(S[k]["m"]) for k in uns))
        check("MSopenUnsolvedMaxM", max(int(S[k]["m"]) for k in uns))
    check("MShiddenUnsolved", len(hid - anyone))

    # ============================================================ simulated rows and the protocol
    sims = [f for prob in ("mis", "maxcut", "ksat", "labs", "marketsplit") for f in sorted((P / prob / "submissions").glob("*-sim_qvsc-baselines"))]
    check("TOTALsimRows", len(sims), "QvsC's simulated rows")
    shots_per_run = set()
    for f in sims:
        if "twin" in f.name:
            continue
        for r in rows(f / "results.csv"):
            shots_per_run.add(int(r["shots"]))
    check("SIMshots", f"{shots_per_run.pop():,}" if len(shots_per_run) == 1 else sorted(shots_per_run), "shots per run")
    mx = 0
    for f in sims:
        prob = f.parent.parent.name
        n_col = {k: int(r["n"]) for k, r in idx[prob].items()}
        for r in rows(f / "results.csv"):
            mx = max(mx, n_col[r["instance"]])
    check("SIMmaxQubits", mx, "largest simulated instance (variables)")

    # ------------------------------------------------------------ report
    bad = 0
    norm = lambda v: v.replace("{,}", ",").replace("$", "").strip()   # noqa: E731
    for name, value, what in out:
        paper = norm(M.get(name, "MISSING"))
        ok = paper == norm(value)
        bad += not ok
        print(f"{'ok  ' if ok else 'DIFF'} {name:26s} paper {paper:>10s}  recomputed {value:>10s}  {what}")
    print(f"\n{len(out)} numbers recomputed from the raw files, {bad} different")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
