"""Every number quoted in the QvsC preprint, computed from the repository.

    python paper/scripts/make_numbers.py      # from the repository root

Reads the leaderboard data (docs/data/*.json, written by `python -m qvsc.<problem>.leaderboard`) and, where
a per-instance comparison is needed, the submission folders through the leaderboard modules themselves.
Writes paper/generated/numbers.tex (one LaTeX macro per number) and paper/generated/tab_*.tex (tables).
Nothing in the paper's text is typed by hand: if a leaderboard changes, rerun this script and rebuild.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "paper" / "generated"
DATA = ROOT / "docs" / "data"

MACROS: dict[str, str] = {}


def load(problem: str) -> dict:
    return json.loads((DATA / f"{problem}.json").read_text(encoding="utf-8"))


def instances(d: dict) -> dict:
    i = d["instances"]
    return dict(i) if isinstance(i, list) else i


def macro(name: str, value) -> str:
    """Register \\name = value (names: letters only, as LaTeX requires)."""
    assert name.isalpha(), name
    if isinstance(value, float):
        raise TypeError(f"{name}: format floats explicitly")
    MACROS[name] = str(value)
    return str(value)


def num(n: int) -> str:
    """Thousands with a thin space, as in the text: 89{,}217."""
    return f"{n:,}".replace(",", "{,}")


def pct(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}"


def fmt_s(t: float | None) -> str:
    if t is None:
        return "--"
    if t < 0.001:
        return "$<10^{-3}$"
    if t < 0.1:
        return f"{t:.3f}".rstrip("0")
    if t < 10:
        return f"{t:.2f}".rstrip("0").rstrip(".")
    return f"{t:.0f}"


def row(d: dict, track: str, rid: str) -> dict:
    for r in d["tracks"][track]:
        if r["id"] == rid:
            return r
    raise KeyError(f"{rid} not in track {track}")


def tex_escape(s: str) -> str:
    return (s.replace("&", "\\&").replace("%", "\\%").replace("_", "\\_").replace("#", "\\#")
             .replace("≤", "$\\le$").replace("×", "$\\times$").replace("–", "--").replace("ž", "\\v{z}")
             .replace("⁸⁷", "$^{87}$"))


# ===================================================================== MIS

def mis():
    d = load("mis")
    I = instances(d)
    cert = d["certification"]
    macro("MISinstances", num(cert["instances"]))
    macro("MISoptimal", num(cert["optimal"]))
    macro("MISopen", cert["open"])
    for k, name in [("cpsat", "MISproofCPSAT"), ("kamis-branch-reduce", "MISproofKaMIS"),
                    ("construction", "MISproofConstruction"), ("qoblib", "MISproofQOBLIB")]:
        macro(name, cert["by_source"].get(k, 0))
    fam: dict[str, int] = {}
    for r in I.values():
        fam[r["family"]] = fam.get(r["family"], 0) + 1
    macro("MISqoblib", fam["qoblib"])
    macro("MISevil", fam["evil"])
    macro("MIScodes", fam["codes"])
    macro("MISdimacs", fam["dimacs-comp"])
    macro("MISrydberg", fam["rydberg-udg"])
    ry = [r for r in I.values() if "rydberg-udg" in r["tracks"]]
    macro("MISrydbergMinN", min(r["n"] for r in ry))
    macro("MISrydbergMaxN", max(r["n"] for r in ry))
    macro("MISrydbergOptimal", sum(r["status"] == "optimal" for r in ry))
    qs = [r for r in I.values() if "quantum-scale" in r["tracks"]]
    macro("MISquantumScale", len(qs))
    macro("MISquantumScaleOptimal", sum(r["status"] == "optimal" for r in qs))
    opt_multi = sum(len(set(r["bound_source"])) >= 2 for r in I.values() if r["status"] == "optimal")
    macro("MISoptimalTwoSources", opt_multi)

    # main table, all instances
    for rid, name in [("2026-12-03_kamis-redumis_qvsc-baselines", "Redumis"),
                      ("2026-11-25_arw_ils_qvsc-baselines", "ILS"),
                      ("2026-12-03_kamis-online-mis_qvsc-baselines", "Online"),
                      ("2026-12-03_kamis-branch-reduce_qvsc-baselines", "BR"),
                      ("2026-11-25_cpsat_qvsc-baselines", "CPSAT"),
                      ("2026-11-25_greedy_qvsc-baselines", "Greedy")]:
        r = row(d, "all", rid)
        macro(f"MIS{name}Hits", r["hits"])
        macro(f"MIS{name}Gap", pct(r["gap"]))
    r = row(d, "quantum-scale", "2026-11-25_arw_ils_qvsc-baselines")
    macro("MISqsILSHits", r["hits"])
    macro("MISqsILSTotal", r["total"])
    r = row(d, "rydberg-udg", "2026-11-25_arw_ils_qvsc-baselines")
    macro("MISryILSHits", r["hits"])
    open_names = sorted((n for n, r in I.items() if r["status"] != "optimal"), key=lambda n: I[n]["n"])
    macro("MISopenNames", ", ".join(f"\\texttt{{{tex_escape(n)}}}" for n in open_names))
    macro("MISopenMinN", min(I[n]["n"] for n in open_names))
    # quantum-scale: B&R proves every optimum; max time
    br = ROOT / "problems/mis/submissions/2026-12-03_kamis-branch-reduce_qvsc-baselines/results.csv"
    br_rows = {}
    for r in csv.DictReader(open(br, encoding="utf-8")):
        # two configurations per instance (normal, dense): keep the faster proof
        t = float(r["total_time_s"]) if r["status"] == "optimal" else None
        if r["instance"] not in br_rows or (t is not None and (br_rows[r["instance"]] is None or t < br_rows[r["instance"]])):
            br_rows[r["instance"]] = t
    # total run time of the exact solver (reading the graph, reductions, search and proof)
    qs_t = [br_rows[r["name"]] for r in qs if br_rows.get(r["name"]) is not None]
    macro("MISqsBRproven", len(qs_t))
    macro("MISqsBRmax", f"{max(qs_t):.0f}")
    macro("MISqsBRmedianMs", f"{statistics.median(qs_t) * 1000:.0f}")
    ry_t = [br_rows[r["name"]] for r in ry if br_rows.get(r["name"]) is not None]
    macro("MISryBRproven", len(ry_t))
    macro("MISryBRmedianMs", f"{statistics.median(ry_t) * 1000:.0f}")
    macro("MISryBRmaxMs", f"{max(ry_t) * 1000:.0f}")
    r = row(d, "rydberg-udg", "2026-12-03_kamis-branch-reduce_qvsc-baselines")
    macro("MISryBRhits", r["hits"])

    # literature rows on rydberg-udg
    lit = {
        "ref:literature/ebadi22-raw": "EbadiRaw", "ref:literature/ebadi22-postprocessed": "EbadiPost",
        "ref:literature/ebadi22-fig4": "EbadiHard", "ref:literature/schuetz26-qaa-raw": "SchuetzRaw",
        "ref:literature/schuetz26-qaa-fixup": "SchuetzFix", "ref:literature/schuetz26-qredumis": "SchuetzRedu",
        "ref:literature/rava25-aquila-qaa": "RavaAqQAA", "ref:literature/rava25-aquila-qaoa": "RavaAqQAOA",
        "ref:literature/rava25-fresnel-qaa": "RavaFrQAA", "ref:literature/rava25-fresnel-qaoa": "RavaFrQAOA",
        "ref:literature/pelofske26-aquila": "PelAquila", "ref:literature/pelofske26-dwave": "PelDWave",
        "ref:literature/perseguers25-hlinear": "PersH", "ref:literature/perseguers25-linear": "PersL",
    }
    for rid, name in lit.items():
        r = row(d, "all", rid)
        macro(f"MIS{name}Hits", r["hits"])
        macro(f"MIS{name}Att", r["attempted"])
        if r["gap"] is not None:
            macro(f"MIS{name}Gap", pct(r["gap"]))
    # shot statistics (rydberg-udg)
    shots = {t["title"]: t for t in d["specific"]["rydberg-udg"]}["Shots of the published samples"]
    for rowv in shots["rows"]:
        if rowv[0].startswith("Quantum annealing, raw shots"):
            macro("MISEbadiShots", rowv[2].replace(",", "{,}"))
            macro("MISEbadiValid", rowv[3].rstrip("%"))
            macro("MISEbadiPmis", rowv[4].rstrip("%"))
        if rowv[0] == "QAA on QuEra Aquila, raw shots":
            macro("MISSchuetzValid", rowv[3].rstrip("%"))
        if rowv[0].startswith("Linear-ramp quantum annealing on QuEra Aquila"):
            macro("MISPelAquilaShots", rowv[2].replace(",", "{,}"))
            macro("MISPelAquilaValid", rowv[3].rstrip("%"))
    # all quantum / hybrid rows
    q = [r for r in d["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")]
    macro("MISqhRows", len(q))
    macro("MISquantumRows", sum(r["paradigm"] == "quantum" for r in q))
    macro("MIShybridRows", sum(r["paradigm"] == "hybrid" for r in q))
    qob = [r for r in d["tracks"]["all"] if r["id"].startswith("ref:qoblib/")]
    macro("MISqoblibSubs", len(qob))

    # head-to-head check: does any quantum/hybrid row reach a target that KaMIS B&R does not?
    subs = d["submissions"]
    brs = subs["2026-12-03_kamis-branch-reduce_qvsc-baselines"]["sizes"]
    worse = []
    for sid, s in subs.items():
        if s["meta"].get("paradigm") not in ("quantum", "hybrid"):
            continue
        sizes = {**{k: v for k, v in (s.get("reported") or {}).items() if v is not None}, **s["sizes"]}
        for n, v in sizes.items():
            if v >= I[n]["best_known"] and brs.get(n, -1) < I[n]["best_known"]:
                worse.append((sid, n))
    macro("MISqhBeatsBR", len(worse))
    platform = {r["id"]: r["platform"] for r in d["tracks"]["all"]}
    for hw_only, name in [(True, "HW"), (False, "All")]:
        qh_inst = set()
        for sid, s in subs.items():
            if s["meta"].get("paradigm") not in ("quantum", "hybrid"):
                continue
            if hw_only and platform.get(sid) == "simulator":
                continue
            qh_inst |= set(s["sizes"]) | set(s.get("reported") or {})
        macro(f"MISqh{name}Instances", len(qh_inst))
        macro(f"MISqh{name}InstancesBR", sum(brs.get(n, -1) >= I[n]["best_known"] for n in qh_inst))
        macro(f"MISqh{name}MaxN", max(I[n]["n"] for n in qh_inst))
    macro("MISqhExperiments", sum(1 for r in d["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")
                                  and r["platform"] != "simulator"))
    return d, worse


def mis_head_to_head_table(d: dict) -> list[list[str]]:
    """Rows of the cross-problem table for MIS, grouped by experiment (all tracks)."""
    I = instances(d)
    subs = d["submissions"]
    br = subs["2026-12-03_kamis-branch-reduce_qvsc-baselines"]["sizes"]
    ils = subs["2026-11-25_arw_ils_qvsc-baselines"]["sizes"]
    out = []
    for r in d["tracks"]["all"]:
        if r["paradigm"] not in ("quantum", "hybrid"):
            continue
        s = subs[r["id"]]
        att = set(s["sizes"]) | set(s.get("reported") or {})
        out.append({
            "id": r["id"], "method": r["method"], "paradigm": r["paradigm"], "hardware": r["hardware"],
            "att": len(att), "hits": r["hits"],
            "maxn": max(I[n]["n"] for n in att),
            "br": sum(br.get(n, -1) >= I[n]["best_known"] for n in att),
            "ils": sum(ils.get(n, -1) >= I[n]["best_known"] for n in att),
            "source": r["source"], "platform": r["platform"],
        })
    return out


# ===================================================================== Max-Cut

def maxcut():
    d = load("maxcut")
    I = instances(d)
    macro("MCinstances", len(I))
    fam: dict[str, int] = {}
    for r in I.values():
        fam[r["family"]] = fam.get(r["family"], 0) + 1
    macro("MCgset", fam["gset"])
    macro("MCliterature", fam["gset"] + fam["biqmac"] + fam["mqlib"])
    macro("MChardware", fam["pegasus"] + fam["zephyr"] + fam["heavyhex"])
    macro("MCqaoa", fam["reg3"] + fam["sk"])
    macro("MCplanted", fam["planted"])
    macro("MCmaxN", num(max(r["n"] for r in I.values())))
    for rid, name in [("2026-11-27_sa_qvsc-baselines", "SA"), ("2026-11-27_tabu_qvsc-baselines", "Tabu"),
                      ("2026-11-27_bm_qvsc-baselines", "BM"), ("2026-11-27_cpsat_qvsc-baselines", "CPSAT"),
                      ("2026-11-27_greedy-ls_qvsc-baselines", "Greedy"),
                      ("2026-11-27_exact_qvsc-baselines", "Exact")]:
        r = row(d, "all", rid)
        macro(f"MC{name}Hits", r["hits"])
        macro(f"MC{name}Gap", pct(r["gap"]))
        if r["tts"] is not None:
            macro(f"MC{name}Tts", fmt_s(r["tts"]))
    for track, name in [("planted", "Planted"), ("gate-scale", "Gate"), ("hardware-native", "HW"),
                        ("qaoa", "QAOA"), ("literature", "Lit")]:
        best = max(d["tracks"][track], key=lambda r: r["hits"])
        macro(f"MC{name}BestHits", best["hits"])
        macro(f"MC{name}Total", best["total"])
    # instances that no baseline reaches
    subs = d["submissions"]
    planted_missed = [n for n, r in I.items() if r["family"] == "planted"
                      and all(s["cuts"].get(n, -1) < r["target"] for s in subs.values())]
    macro("MCplantedMissed", len(planted_missed))
    wishart = [n for n in I if n.startswith("planted-wishart-")]
    wishart_missed = [n for n in planted_missed if n in wishart]
    macro("MCwishart", len(wishart))
    macro("MCwishartMissed", len(wishart_missed))
    macro("MCwishartMissedMinN", min(I[n]["n"] for n in wishart_missed))
    macro("MCwishartMissedMaxN", max(I[n]["n"] for n in wishart_missed))
    macro("MCwishartMissedGate", sum(I[n]["n"] <= 156 for n in wishart_missed))
    loops_missed = [n for n in planted_missed if n.startswith("planted-loops-")]
    macro("MCloops", sum(n.startswith("planted-loops-") for n in I))
    macro("MCloopsMissed", len(loops_missed))
    macro("MCloopsMissedMinN", num(min(I[n]["n"] for n in loops_missed)))
    gset_below = [n for n, r in I.items() if r["family"] == "gset"
                  and all(s["cuts"].get(n, -1) < r["target"] for s in subs.values())]
    macro("MCgsetBelow", len(gset_below))
    lit_below = [n for n, r in I.items() if r["family"] in ("gset", "biqmac", "mqlib")
                 and all(s["cuts"].get(n, -1) < r["target"] for s in subs.values())]
    macro("MCliteratureBelow", len(lit_below))
    any_hit = [n for n, r in I.items() if any(s["cuts"].get(n, -1) >= r["target"] for s in subs.values())]
    macro("MCanyHit", len(any_hit))
    status: dict[str, int] = {}
    for r in I.values():
        status[r["status"]] = status.get(r["status"], 0) + 1
    macro("MCoptimal", status.get("optimal", 0))
    return d


# ===================================================================== K-SAT

def ksat():
    d = load("ksat")
    c = d["track_counts"]
    total = sum(v["instances"] for v in c.values())
    macro("KSinstances", num(total))
    macro("KSrandTotal", num(sum(c[t]["instances"] for t in ("3sat", "3sat-ood", "4sat", "4sat-ood"))))
    for t, name in [("3sat", "Three"), ("3sat-ood", "ThreeOOD"), ("4sat", "Four"), ("4sat-ood", "FourOOD")]:
        macro(f"KS{name}Inst", num(c[t]["instances"]))
        macro(f"KS{name}Known", num(c[t]["known_sat"]))
        spec = d["specific"][t][0]["rows"]
        for rowv in spec:
            key = {"Focused Metropolis Search (FMS)": "FMS", "Simulated annealing (SA)": "SA",
                   "QuerySAT": "QuerySAT", "NeuroSAT (unsupervised)": "NeuroSAT",
                   "Survey propagation + decimation (SP)": "SP"}.get(rowv[0])
            if key:
                macro(f"KS{name}{key}", rowv[2].rstrip("%"))
    macro("KSpelofske", c["qaoa-hardware"]["instances"])
    macro("KSsatlib", num(c["satlib-uf20"]["instances"]))
    for r in d["tracks"]["qaoa-hardware"]:
        key = {"QAOA on IonQ Forte": "Forte", "QAOA on Quantinuum H1-1": "Hone", "QAOA on IonQ Harmony": "Harmony",
               "QAOA on IonQ Aria 1": "Aria", "Exhaustive search (Gray code)": "Exh"}[r["method"]]
        macro(f"KS{key}Hits", r["hits"])
        macro(f"KS{key}Att", r["attempted"])
        if key == "Exh":
            macro("KSExhTts", f"{r['tts'] * 1e6:.0f}")
    import gzip
    ref = ROOT / "problems/ksat/reference/pelofske2023"
    inst = {r["name"]: r for r in csv.DictReader(open(ref / "instances.csv", encoding="utf-8"))}
    with gzip.open(ref / "devices.csv.gz", "rt", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for dev, key in [("IonQ Forte", "Forte"), ("Quantinuum H1-1", "Hone"), ("IonQ Harmony", "Harmony"),
                     ("IonQ Aria 1", "Aria")]:
        mine = [r for r in rows if r["device"] == dev]
        above = sum(int(r["optimal_shots"]) / int(r["shots"]) > int(inst[r["name"]]["optimal_assignments"])
                    / 2 ** int(inst[r["name"]]["n"]) for r in mine)
        macro(f"KS{key}AboveRandom", above)
        macro(f"KS{key}Shots", num(sum(int(r["shots"]) for r in mine)))
    return d


# ===================================================================== LABS

def labs():
    d = load("labs")
    I = instances(d)
    plain = [r for r in I.values() if r["family"] == "labs"]
    skew = [r for r in I.values() if r["family"] != "labs"]
    macro("LABSinstances", len(I))
    macro("LABSplain", len(plain))
    macro("LABSskew", len(skew))
    macro("LABSoptimal", sum(r["status"] == "optimal" for r in plain))
    macro("LABSmaxOptN", max(r["n"] for r in plain if r["status"] == "optimal"))
    macro("LABSmaxN", max(r["n"] for r in plain))
    sc = d["scaling"]["2026-11-30_mts_qvsc-baselines"]
    for key, name in [("28-66/evals", "Wide"), ("28-40/evals", "Narrow"), ("28-66/s", "WideSec"),
                      ("28-40/s", "NarrowSec")]:
        s = sc[key]
        macro(f"LABSb{name}", f"{s['b']:.3f}")
        macro(f"LABSb{name}Lo", f"{s['ci'][0]:.3f}")
        macro(f"LABSb{name}Hi", f"{s['ci'][1]:.3f}")
        macro(f"LABSb{name}Nmax", s["n_max"])
        macro(f"LABSb{name}Runs", s["runs"])
    macro("LABSbWideCensored", sc["28-66/evals"]["censored_at"])
    for track, name in [("optimum-known", "Opt"), ("open", "Open"), ("skew", "Skew")]:
        for r in d["tracks"][track]:
            if r["id"] == "2026-11-30_mts_qvsc-baselines" or (track == "skew" and "skew" in r["id"]):
                macro(f"LABSmts{name}Hits", r["hits"])
                macro(f"LABSmts{name}Total", r["total"])
                macro(f"LABSmts{name}Gap", pct(r["gap"], 1))
    r = row(d, "optimum-known", "2026-11-30_ls_qvsc-baselines")
    macro("LABSlsOptHits", r["hits"])
    return d


# ===================================================================== Market Split

def marketsplit():
    from qvsc.marketsplit import leaderboard as L
    from qvsc.marketsplit.instance import read_solution
    from qvsc.marketsplit.registry import INDEX, PROBLEM_DIR, load_index

    d = load("marketsplit")
    I = instances(d)
    macro("MSinstances", len(I))
    macro("MSqoblib", sum(r["family"] == "qoblib" for r in I.values()))
    macro("MShidden", sum(r["family"] == "hidden" for r in I.values()))
    macro("MSblind", sum("solved" in r["tracks"] for r in I.values()))
    macro("MSopen", sum("open" in r["tracks"] for r in I.values()))

    idx = load_index(INDEX)
    entries = L.load_qoblib(idx)
    entries += [L.load_submission(f, idx) for f in sorted((PROBLEM_DIR / "submissions").iterdir()) if f.is_dir()]
    E = {e.id: e for e in entries}
    for e in entries:
        assert not e.errors, (e.id, e.errors)

    def hits(e, names):
        return [n for n in names if n in e.attempted() and e.at_target(n)]

    sd_pub = E["qoblib:20250715_Lattice_Wassermann"]
    sd = E["2026-12-04_solvediophant_qvsc-baselines"]
    ss = E["2026-12-04_schroeppel-shamir-cpu_qvsc-baselines"]
    sa = E["2026-12-04_sa-qubo_qvsc-baselines"]
    cp = E["2026-12-04_cpsat_qvsc-baselines"]
    q = [n for n, r in idx.items() if r["family"] == "qoblib"]
    op = [n for n, r in idx.items() if "open" in r["tracks"]]
    hid = [n for n, r in idx.items() if r["family"] == "hidden"]
    macro("MSsdPubHits", len(hits(sd_pub, q)))
    macro("MSsdHits", len(hits(sd, q)))
    macro("MSsdOpenHits", len(hits(sd, op)))
    macro("MSsdHiddenHits", len(hits(sd, hid)))
    macro("MSssHits", len(hits(ss, q)))
    macro("MSsaHits", len(hits(sa, q)))
    macro("MScpHits", len(hits(cp, q)))
    for e, name in [(sa, "sa"), (cp, "cp")]:
        ms = [idx[n]["m"] for n in hits(e, q + hid)]
        macro(f"MS{name}MaxM", max(ms))
    macro("MSsdMaxM", max(idx[n]["m"] for n in hits(sd, q + hid)))
    sd_open = sorted(hits(sd, op))
    macro("MSsdOpenNames", ", ".join(f"\\texttt{{{tex_escape(n)}}}" for n in sd_open))

    import gzip
    differ = 0
    for n in sd_open:
        text = gzip.open(ROOT / f"problems/marketsplit/instances/qoblib/{n}.dat.gz", "rt").read()
        planted = "".join(next(ln for ln in text.splitlines() if ln.startswith("# Solution:")).split(":")[1].split())
        x = "".join(str(v) for v in read_solution(ROOT / f"problems/marketsplit/submissions/2026-12-04_solvediophant_qvsc-baselines/solutions/{n}.sol", idx[n]["n"]))
        differ += x != planted
    macro("MSsdOpenDifferent", differ)
    vm = E["qoblib:20260826_QHybrid_Verma"]
    pt = E["qoblib:20260728_Parity_Twine_Optimizer"]
    macro("MSqhUnion", len(vm.attempted() | pt.attempted()))
    macro("MSqhUnionSdPub", len(hits(sd_pub, sorted(vm.attempted() | pt.attempted()))))
    unsolved_open = [n for n in op if not any(n in e.attempted() and e.at_target(n) for e in entries)]
    macro("MSopenUnsolved", len(unsolved_open))
    unsolved_hidden = [n for n in hid if not any(n in e.attempted() and e.at_target(n) for e in entries)]
    macro("MShiddenUnsolved", len(unsolved_hidden))
    rows = []
    for e, name in [(vm, "Verma"), (pt, "Parity")]:
        att = sorted(e.attempted())
        h = hits(e, att)
        macro(f"MS{name}Att", len(att))
        macro(f"MS{name}Hits", len(h))
        macro(f"MS{name}MinM", min(idx[n]["m"] for n in att))
        macro(f"MS{name}MaxM", max(idx[n]["m"] for n in att))
        macro(f"MS{name}HitMaxM", max(idx[n]["m"] for n in h))
        macro(f"MS{name}SdPub", len(hits(sd_pub, att)))
        macro(f"MS{name}Sd", len(hits(sd, att)))
        sd_t = [sd.tts[n] for n in hits(sd, att) if n in sd.tts]
        macro(f"MS{name}SdMedian", fmt_s(statistics.median(sd_t)))
        q_t = [e.tts[n] for n in h if n in e.tts]
        macro(f"MS{name}Median", fmt_s(statistics.median(q_t)))
        rows.append((e, name, att, h))
    return d, E, idx, rows


# ===================================================================== tables

def write_cross_table(misrows, ks, ms):
    """Every published quantum or hybrid hardware result in QvsC next to the classical reference."""
    d_ks = ks
    lines = []
    lines.append("% generated by paper/scripts/make_numbers.py -- do not edit")
    groups = [
        ("Ebadi et al.~\\cite{ebadi2022}", "Rydberg array (289 atoms)",
         ["ref:literature/ebadi22-raw", "ref:literature/ebadi22-postprocessed", "ref:literature/ebadi22-fig4"]),
        ("Schuetz et al.~\\cite{schuetz2026}", "QuEra Aquila",
         ["ref:literature/schuetz26-qaa-raw", "ref:literature/schuetz26-qaa-fixup", "ref:literature/schuetz26-qredumis"]),
        ("Rava et al.~\\cite{rava2025}", "QuEra Aquila",
         ["ref:literature/rava25-aquila-qaa", "ref:literature/rava25-aquila-qaoa"]),
        ("Rava et al.~\\cite{rava2025}", "Pasqal Fresnel",
         ["ref:literature/rava25-fresnel-qaa", "ref:literature/rava25-fresnel-qaoa"]),
        ("Pelofske~\\cite{pelofske2026}", "QuEra Aquila", ["ref:literature/pelofske26-aquila"]),
        ("Pelofske~\\cite{pelofske2026}", "D-Wave Advantage2", ["ref:literature/pelofske26-dwave"]),
        ("Perseguers~\\cite{perseguers2025}", "QuEra Aquila",
         ["ref:literature/perseguers25-hlinear", "ref:literature/perseguers25-linear"]),
        ("Angara et al.~\\cite{angara2026}", "IBM Heron",
         ["ref:literature/angara26-table1", "ref:literature/angara26-table2"]),
    ]
    by_id = {r["id"]: r for r in misrows}
    short = {
        "ref:literature/ebadi22-raw": "annealing, raw shots",
        "ref:literature/ebadi22-postprocessed": "annealing + post-processing",
        "ref:literature/ebadi22-fig4": "optimised sweep + post-proc., hard graphs",
        "ref:literature/schuetz26-qaa-raw": "QAA, raw shots",
        "ref:literature/schuetz26-qaa-fixup": "QAA + greedy fix-up",
        "ref:literature/schuetz26-qredumis": "qReduMIS (reductions + QAA)",
        "ref:literature/rava25-aquila-qaa": "QAA, raw samples",
        "ref:literature/rava25-aquila-qaoa": "QAOA, raw samples",
        "ref:literature/rava25-fresnel-qaa": "QAA, raw samples",
        "ref:literature/rava25-fresnel-qaoa": "QAOA, raw samples",
        "ref:literature/pelofske26-aquila": "linear-ramp annealing, raw shots",
        "ref:literature/pelofske26-dwave": "linear-ramp annealing, best sample$^{\\dagger}$",
        "ref:literature/perseguers25-hlinear": "adapted schedule + fix-up$^{\\dagger}$",
        "ref:literature/perseguers25-linear": "linear schedule + fix-up$^{\\dagger}$",
        "ref:literature/angara26-table1": "QAOA $p{=}1$ + mapping$^{\\dagger}$",
        "ref:literature/angara26-table2": "reductions + QAOA pipeline$^{\\dagger}$",
    }
    body = []
    body.append("\\multicolumn{8}{l}{\\textit{Maximum independent set}: (a) KaMIS branch-and-reduce, exact, 3600\\,s; (b) iterated local search, 10\\,s}\\\\")
    for exp, plat, ids in groups:
        first = True
        for rid in ids:
            r = by_id[rid]
            body.append(" & ".join([
                exp if first else "", plat if first else "", short[rid],
                "Q" if r["paradigm"] == "quantum" else "H",
                str(r["maxn"]), f"{r['hits']}/{r['att']}", f"{r['br']}/{r['att']}", f"{r['ils']}/{r['att']}",
            ]) + "\\\\")
            first = False
    qob = [r for r in misrows if r["id"].startswith("ref:qoblib/") and r["platform"] == "superconducting (IBM)"]
    att = sum(r["att"] for r in qob)
    body.append(" & ".join([f"QOBLIB submissions~\\cite{{qoblib}} ({len(qob)})", "IBM Heron", "various, all hybrid",
                            "H" if all(r["paradigm"] == "hybrid" for r in qob) else "Q/H",
                            str(max(r["maxn"] for r in qob)),
                            f"{sum(r['hits'] for r in qob)}/{att}", f"{sum(r['br'] for r in qob)}/{att}",
                            f"{sum(r['ils'] for r in qob)}/{att}"]) + "\\\\")
    macro("MISqoblibHW", len(qob))
    body.append("\\midrule")
    body.append("\\multicolumn{8}{l}{\\textit{MAX 3-SAT}: (a) exhaustive search}\\\\")
    import gzip
    maxn: dict[str, int] = {}
    with gzip.open(ROOT / "problems/ksat/reference/pelofske2023/devices.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            maxn[r["device"]] = max(maxn.get(r["device"], 0), len(r["best_assignment"]))
    exh = [r for r in d_ks["tracks"]["qaoa-hardware"] if r["paradigm"] == "classical"][0]
    assert exh["hits"] == exh["attempted"] == exh["total"]
    first = True
    for r in d_ks["tracks"]["qaoa-hardware"]:
        if r["paradigm"] == "classical":
            continue
        body.append(" & ".join([
            "Pelofske et al.~\\cite{pelofske2023}" if first else "", r["hardware"], "QAOA, raw shots", "Q",
            str(maxn[r["hardware"]]), f"{r['hits']}/{r['attempted']}", f"{r['attempted']}/{r['attempted']}",
            "--"]) + "\\\\")
        first = False
    body.append("\\midrule")
    body.append("\\multicolumn{8}{l}{\\textit{Market split}: (a) lattice reduction (solvediophant), published QOBLIB runs, no time limit; (b) the same solver rerun by QvsC, 1\\,h}\\\\")
    d_ms, E, idx, msrows = ms
    sd_pub = E["qoblib:20250715_Lattice_Wassermann"]
    for e, name, att, h in msrows:
        label = {"Verma": ("Verma et al.~(IBM)~\\cite{qoblib}", "IBM Heron", "lattice + variational sampling"),
                 "Parity": ("ParityQC~\\cite{qoblib}", "IBM Heron", "QAOA $p{=}1$ + post-processing")}[name]
        mmax = max(idx[n]["m"] for n in att)
        nmax = max(idx[n]["n"] for n in att)
        sdp = sum(1 for n in att if n in sd_pub.attempted() and sd_pub.at_target(n))
        sdr = E["2026-12-04_solvediophant_qvsc-baselines"]
        sdq = sum(1 for n in att if n in sdr.attempted() and sdr.at_target(n))
        body.append(" & ".join([label[0], label[1], label[2], "H", f"{nmax} ($m{{=}}{mmax}$)",
                                f"{len(h)}/{len(att)}", f"{sdp}/{len(att)}", f"{sdq}/{len(att)}"]) + "\\\\")
    lines += body
    (OUT / "tab_cross_rows.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def totals():
    t = 0
    for prob in ("mis", "maxcut", "labs", "marketsplit"):
        t += len(instances(load(prob)))
    t += sum(v["instances"] for v in load("ksat")["track_counts"].values())
    macro("TOTALinstances", num(t))
    hw = sum(1 for r in load("mis")["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")
             and r["platform"] != "simulator")
    hw += sum(1 for r in load("ksat")["tracks"]["qaoa-hardware"] if r["paradigm"] != "classical")
    hw += sum(1 for r in load("marketsplit")["tracks"]["qoblib"] if r["paradigm"] in ("quantum", "hybrid"))
    macro("TOTALhwRows", hw)


def write_macros():
    lines = ["% generated by paper/scripts/make_numbers.py -- do not edit"]
    for k in sorted(MACROS):
        lines.append(f"\\newcommand{{\\{k}}}{{{MACROS[k]}}}")
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    d_mis, worse = mis()
    if worse:
        print("WARNING: quantum/hybrid rows reaching targets that KaMIS B&R misses:", worse)
    misrows = mis_head_to_head_table(d_mis)
    maxcut()
    d_ks = ksat()
    labs()
    ms = marketsplit()
    write_cross_table(misrows, d_ks, ms)
    totals()
    write_macros()
    print(f"wrote {len(MACROS)} macros to {OUT / 'numbers.tex'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
