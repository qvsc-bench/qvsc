"""Every number quoted in the QvsC preprint, computed from the repository.

    python paper/scripts/make_numbers.py      # from the repository root

Reads the leaderboard data (docs/data/*.json, written by `python -m qvsc.<problem>.leaderboard`) and, where
a per-instance comparison is needed, the submission folders, directly or through the leaderboard modules.
Writes paper/generated/numbers.tex (one LaTeX macro per number) and paper/generated/tab_*.tex (table rows).
Nothing in the paper's text is typed by hand: if a leaderboard changes, rerun this script and rebuild.
"""

from __future__ import annotations

import csv
import gzip
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "paper" / "generated"
DATA = ROOT / "docs" / "data"

MACROS: dict[str, str] = {}

# The DOI of the release this paper describes. Zenodo assigns it when the release is published on GitHub;
# until it has been checked on doi.org it stays None and the text shows a visible placeholder.
VERSION = "0.3.0"
VERSION_DOI: str | None = "10.5281/zenodo.25081950"   # release 0.3.0, read from the Zenodo API on 2026-12-11
CONCEPT_DOI = "10.5281/zenodo.24590732"
PREVIOUS_DOI = "10.5281/zenodo.24947707"     # release 0.2.0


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
    assert name not in MACROS or MACROS[name] == str(value), f"{name} defined twice with different values"
    MACROS[name] = str(value)
    return str(value)


def num(n: int) -> str:
    """Thousands with a thin space, as in the text: 89{,}217."""
    return f"{n:,}".replace(",", "{,}")


def pct(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}"


def b3(x: float) -> str:
    return f"{x:.3f}"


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


def sci(s: str) -> str:
    """A number as the leaderboards print it ('7.1e-03', '0.420', '1,513.2') in LaTeX."""
    s = str(s).strip()
    if "e" in s:
        m, e = s.split("e")
        return f"${m}\\times10^{{{int(e)}}}$"
    return s.replace(",", "{,}")


def row(d: dict, track: str, rid: str) -> dict:
    for r in d["tracks"][track]:
        if r["id"] == rid:
            return r
    raise KeyError(f"{rid} not in track {track}")


def med(r: dict) -> int:
    """Instances at target with the median run (p >= 0.5); a row with one run has its own hits."""
    rb = r.get("robust")
    return rb["median_run_hits"] if rb else r["hits"]


def spec(d: dict, track: str, title: str) -> dict:
    """A table of the problem's own section, by the start of its title."""
    tabs = [t for t in d["specific"][track] if t["title"].startswith(title)]
    assert len(tabs) == 1, (track, title, [t["title"] for t in d["specific"][track]])
    return tabs[0]


def spec_rows(tab: dict) -> list[dict]:
    return [dict(zip(tab["head"], r)) for r in tab["rows"]]


def tex_escape(s: str) -> str:
    return (s.replace("&", "\\&").replace("%", "\\%").replace("_", "\\_").replace("#", "\\#")
             .replace("≤", "$\\le$").replace("≥", "$\\ge$").replace("×", "$\\times$").replace("–", "--")
             .replace("ž", "\\v{z}").replace("⁸⁷", "$^{87}$"))


def sim_table(d: dict, track: str) -> dict[str, dict]:
    """'Simulated quantum rows: probability of a shot at the target', by method."""
    return {r["Method"]: r for r in spec_rows(spec(d, track, "Simulated quantum rows"))}


def sizes_of(sub: dict, key: str) -> dict:
    """Values of a submission (MIS sizes, Max-Cut cuts), reported values included."""
    return {**{k: v for k, v in (sub.get("reported") or {}).items() if v is not None}, **sub.get(key, {})}


def is_qvsc_sim(r: dict) -> bool:
    return r["id"].endswith("-sim_qvsc-baselines") and r.get("platform") == "simulator"


# ===================================================================== MIS

MIS_ILS = "2026-11-25_arw_ils_qvsc-baselines"
MIS_REDU = "2026-12-03_kamis-redumis_qvsc-baselines"
MIS_BR = "2026-12-03_kamis-branch-reduce_qvsc-baselines"
MIS_LR = "2026-12-10_lr-qaoa-p10-sim_qvsc-baselines"
MIS_P1 = "2026-12-10_qaoa-p1-sim_qvsc-baselines"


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

    # main table, all instances: best of R (main table) and median run (robustness table)
    for rid, name in [(MIS_REDU, "Redumis"), (MIS_ILS, "ILS"),
                      ("2026-12-03_kamis-online-mis_qvsc-baselines", "Online"), (MIS_BR, "BR"),
                      ("2026-11-25_cpsat_qvsc-baselines", "CPSAT"), ("2026-11-25_greedy_qvsc-baselines", "Greedy")]:
        r = row(d, "all", rid)
        macro(f"MIS{name}Hits", r["hits"])
        macro(f"MIS{name}Med", med(r))
        macro(f"MIS{name}Runs", r["n_runs"])
        macro(f"MIS{name}Gap", pct(r["gap"]))
    assert MACROS["MISILSRuns"] == MACROS["MISRedumisRuns"] == "10"
    r = row(d, "quantum-scale", MIS_ILS)
    macro("MISqsILSHits", r["hits"])
    macro("MISqsILSMed", med(r))
    macro("MISqsILSTotal", r["total"])
    r = row(d, "rydberg-udg", MIS_ILS)
    macro("MISryILSHits", r["hits"])
    macro("MISryILSMed", med(r))
    open_names = sorted((n for n, r in I.items() if r["status"] != "optimal"), key=lambda n: I[n]["n"])
    macro("MISopenNames", ", ".join(f"\\texttt{{{tex_escape(n)}}}" for n in open_names))
    macro("MISopenMinN", min(I[n]["n"] for n in open_names))
    macro("MISopenMaxN", num(max(I[n]["n"] for n in open_names)))
    # does any method at all reach the best known value of the open instances? (they are best known values)
    # quantum-scale: B&R proves every optimum; max time
    br = ROOT / f"problems/mis/submissions/{MIS_BR}/results.csv"
    br_rows: dict[str, float | None] = {}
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
    r = row(d, "rydberg-udg", MIS_BR)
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
    for rid, name in [("ref:literature/schuetz26-qaa-raw", "SchuetzRaw"), ("ref:literature/ebadi22-raw", "EbadiRaw"),
                      ("ref:literature/pelofske26-aquila", "PelAquila")]:
        att = sizes_of(d["submissions"][rid], "sizes")
        macro(f"MIS{name}MaxN", max(I[n]["n"] for n in att))
        macro(f"MIS{name}MinN", min(I[n]["n"] for n in att))
    # shot statistics (rydberg-udg)
    shots = {r["Method"]: r for r in spec_rows(spec(d, "rydberg-udg", "Shots of the published samples"))}
    for m, rv in shots.items():
        if m.startswith("Quantum annealing, raw shots"):
            macro("MISEbadiShots", str(rv["Shots"]).replace(",", "{,}"))
            macro("MISEbadiValid", str(rv["Valid shots"]).rstrip("%"))
            macro("MISEbadiPmis", str(rv["Median P_MIS"]).rstrip("%"))
        if m == "QAA on QuEra Aquila, raw shots":
            macro("MISSchuetzValid", str(rv["Valid shots"]).rstrip("%"))
        if m.startswith("Linear-ramp quantum annealing on QuEra Aquila"):
            macro("MISPelAquilaShots", str(rv["Shots"]).replace(",", "{,}"))
            macro("MISPelAquilaValid", str(rv["Valid shots"]).rstrip("%"))
    for k in ("MISEbadiShots", "MISSchuetzValid", "MISPelAquilaShots"):
        assert k in MACROS, k
    # all quantum / hybrid rows
    q = [r for r in d["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")]
    macro("MISqhRows", len(q))
    macro("MISquantumRows", sum(r["paradigm"] == "quantum" for r in q))
    macro("MIShybridRows", sum(r["paradigm"] == "hybrid" for r in q))
    macro("MISsimRowsPublished", sum(r["platform"] == "simulator" and not is_qvsc_sim(r) for r in q))
    qob = [r for r in d["tracks"]["all"] if r["id"].startswith("ref:qoblib/")]
    macro("MISqoblibSubs", len(qob))

    # head-to-head check: does any quantum/hybrid row reach a target that KaMIS B&R does not?
    subs = d["submissions"]
    brs = subs[MIS_BR]["sizes"]
    worse = []
    for sid, s in subs.items():
        if s["meta"].get("paradigm") not in ("quantum", "hybrid"):
            continue
        for n, v in sizes_of(s, "sizes").items():
            if v >= I[n]["best_known"] and brs.get(n, -1) < I[n]["best_known"]:
                worse.append((sid, n))
    macro("MISqhBeatsBR", len(worse))
    hw_inst = set()
    platform = {r["id"]: r["platform"] for r in d["tracks"]["all"]}
    for hw_only, name in [(True, "HW"), (False, "All")]:
        qh_inst = set()
        for sid, s in subs.items():
            if s["meta"].get("paradigm") not in ("quantum", "hybrid"):
                continue
            if hw_only and platform.get(sid) != "hardware":
                continue
            qh_inst |= set(s["sizes"]) | set(s.get("reported") or {})
        macro(f"MISqh{name}Instances", len(qh_inst))
        if hw_only:
            hw_inst = qh_inst
        macro(f"MISqh{name}InstancesBR", sum(brs.get(n, -1) >= I[n]["best_known"] for n in qh_inst))
        macro(f"MISqh{name}MaxN", max(I[n]["n"] for n in qh_inst))
    macro("MISqhExperiments", sum(1 for r in d["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")
                                  and r["platform"] == "hardware"))
    # how long the classical references take on the instances with hardware results, by family
    def runs_of(rid):
        out: dict[str, list[dict]] = {}
        with open(ROOT / f"problems/mis/submissions/{rid}/results.csv", newline="", encoding="utf-8") as fh:
            for rr in csv.DictReader(fh):
                out.setdefault(rr["instance"], []).append(rr)
        return out
    br_runs, cp_runs, ils_runs = runs_of(MIS_BR), runs_of("2026-11-25_cpsat_qvsc-baselines"), runs_of(MIS_ILS)
    fams = {I[n]["family"] for n in hw_inst}
    assert fams == {"qoblib", "rydberg-udg"}, fams
    q_hw = [n for n in hw_inst if I[n]["family"] == "qoblib"]
    ry_hw = [n for n in hw_inst if I[n]["family"] == "rydberg-udg"]
    macro("MISqhQoblibInst", len(q_hw))
    macro("MISqhRydbergInst", len(ry_hw))
    for n in q_hw:   # CP-SAT proves the optimum of every QOBLIB graph with a hardware result
        (c,) = cp_runs[n]
        assert int(c["reported_size"]) == int(c["upper_bound"]) == I[n]["best_known"], n
    macro("MISqhCPSATmaxS", f"{max(float(cp_runs[n][0]['total_time_s']) for n in q_hw):.1f}")
    macro("MISqhBRmaxS", f"{max(float(br_runs[n][0]['total_time_s']) for n in q_hw):.0f}")
    ils_med = []
    for n in q_hw:
        t = [float(x["time_to_best_s"]) for x in ils_runs[n] if int(x["reported_size"]) >= I[n]["best_known"]]
        assert len(t) == len(ils_runs[n]), n   # every run reaches the target
        ils_med.append(statistics.median(t))
    macro("MISqhILSmedMaxMs", f"{max(ils_med) * 1000:.0f}")

    # QvsC's noiseless QAOA rows (Phase C)
    st = sim_table(d, "all")
    for rid, name in [(MIS_LR, "LR"), (MIS_P1, "Pone")]:
        r = row(d, "all", rid)
        att = list(subs[rid]["sizes"])
        macro(f"MISsim{name}Hits", r["hits"])
        macro(f"MISsim{name}Med", med(r))
        macro(f"MISsim{name}Att", r["attempted"])
        macro(f"MISsim{name}Runs", r["n_runs"])
        macro(f"MISsim{name}MinN", min(I[n]["n"] for n in att))
        macro(f"MISsim{name}MaxN", max(I[n]["n"] for n in att))
        t = st[r["method"]]
        assert t["Instances"] == r["attempted"]
        macro(f"MISsim{name}P", sci(t["p, median"]))
        macro(f"MISsim{name}Pk", str(t["Instances with p ≥ 0.001"]).split("/")[0])
    cv = {(c["id"], c["family"], c["unit"]): c for c in d["curves"]}
    for rid, fam, name in [("ref:literature/schuetz26-qaa-raw", "kings-schuetz", "SchuetzRaw"),
                           ("ref:literature/schuetz26-qaa-fixup", "kings-schuetz", "SchuetzFix"),
                           ("ref:literature/ebadi22-postprocessed", "kings-ebadi", "EbadiPost"),
                           ("ref:literature/rava25-aquila-qaa", "dugg-rava", "RavaAqQAA"),
                           ("ref:literature/rava25-fresnel-qaa", "dugg-rava", "RavaFrQAA"),
                           ("ref:literature/rava25-aquila-qaoa", "dugg-rava", "RavaAqQAOA"),
                           ("ref:literature/rava25-fresnel-qaoa", "dugg-rava", "RavaFrQAOA"),
                           (MIS_LR, "dugg-rava", "simLR"), (MIS_P1, "dugg-rava", "simPone")]:
        c = cv[(rid, fam, "shots (S99)")]
        f = c["fits"]["all"]
        macro(f"MISb{name}", b3(f["b"]))
        macro(f"MISb{name}Nmin", f["n_min"])
        macro(f"MISb{name}Nmax", f["n_max"])
        if c.get("closed_at"):
            macro(f"MISb{name}Closed", c["closed_at"])
    c = cv[("ref:literature/ebadi22-raw", "kings-ebadi", "shots (S99)")]
    assert not (c.get("fits") or {}).get("all")
    macro("MISbEbadiRawClosed", c["closed_at"])
    return d, worse


def mis_head_to_head_table(d: dict) -> list[dict]:
    """Rows of the cross-problem table for MIS, grouped by experiment (all tracks)."""
    I = instances(d)
    subs = d["submissions"]
    br = subs[MIS_BR]["sizes"]
    ils = subs[MIS_ILS]["sizes"]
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
            "source": r["source"], "platform": r["platform"], "technology": r.get("technology", ""),
        })
    return out


# ===================================================================== Max-Cut

MC_SA = "2026-11-27_sa_qvsc-baselines"
MC_SIM = [("2026-12-10_qaoa-p1-published-sim_qvsc-baselines", "PonePub"),
          ("2026-12-10_qaoa-p10-published-sim_qvsc-baselines", "PtenPub"),
          ("2026-12-10_lr-qaoa-p10-sim_qvsc-baselines", "LR"),
          ("2026-12-10_qaoa-p1-sim_qvsc-baselines", "Pone")]


def maxcut_99(I: dict) -> dict[str, int | str]:
    """Simulated annealing at 99% of the target, from the logged trajectories (time, cut) of its 10 runs."""
    base = ROOT / f"problems/maxcut/submissions/{MC_SA}/trajectories"
    best = median = first = 0
    times = []
    for name, r in I.items():
        target = r["target"]
        hit = []
        t_first = None
        for k in range(1, 11):
            f = base / name / f"run-{k}.traj.gz"
            t99 = None
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                for line in fh:
                    t, cut = line.split()
                    if int(cut) >= 0.99 * target:
                        t99 = float(t)
                        break
            hit.append(t99 is not None)
            if k == 1:
                t_first = t99
        best += any(hit)
        median += sum(hit) >= 5          # the median run reaches it: at least half of the 10 runs
        first += hit[0]
        if t_first is not None:
            times.append(t_first)
    return {"best": best, "median": median, "first": first, "time": statistics.median(times)}


GATE_QUBITS = 156


def maxcut():
    d = load("maxcut")
    I = instances(d)
    macro("MCinstances", len(I))
    fam: dict[str, int] = {}
    for r in I.values():
        fam[r["family"]] = fam.get(r["family"], 0) + 1
    macro("MCgset", fam["gset"])
    macro("MCbiqmac", fam["biqmac"])
    macro("MCmqlib", fam["mqlib"])
    macro("MCliterature", fam["gset"] + fam["biqmac"] + fam["mqlib"])
    macro("MChardware", fam["pegasus"] + fam["zephyr"] + fam["heavyhex"])
    macro("MCqaoa", fam["reg3"] + fam["sk"])
    macro("MCplanted", fam["planted"])
    macro("MCgenerated", fam["pegasus"] + fam["zephyr"] + fam["heavyhex"] + fam["reg3"] + fam["sk"] + fam["planted"])
    macro("MCmaxN", num(max(r["n"] for r in I.values())))
    for rid, name in [(MC_SA, "SA"), ("2026-11-27_tabu_qvsc-baselines", "Tabu"),
                      ("2026-11-27_bm_qvsc-baselines", "BM"), ("2026-11-27_cpsat_qvsc-baselines", "CPSAT"),
                      ("2026-11-27_greedy-ls_qvsc-baselines", "Greedy"),
                      ("2026-11-27_exact_qvsc-baselines", "Exact")]:
        r = row(d, "all", rid)
        macro(f"MC{name}Hits", r["hits"])
        macro(f"MC{name}Med", med(r))
        macro(f"MC{name}Runs", r["n_runs"])
        macro(f"MC{name}Gap", pct(r["gap"]))
        if r["tts"] is not None:
            macro(f"MC{name}Tts", fmt_s(r["tts"]))
    macro("MCCPSATAtt", row(d, "all", "2026-11-27_cpsat_qvsc-baselines")["attempted"])
    subs = d["submissions"]
    macro("MCCPSATMaxN", max(I[n]["n"] for n in subs["2026-11-27_cpsat_qvsc-baselines"]["cuts"]))
    macro("MCExactMaxN", max(I[n]["n"] for n in subs["2026-11-27_exact_qvsc-baselines"]["cuts"]))
    gate = [r for r in I.values() if "gate-scale" in r["tracks"]]
    assert max(r["n"] for r in gate) == GATE_QUBITS   # the gate-scale track stops at the qubits of IBM Heron
    for track, name in [("planted", "Planted"), ("gate-scale", "Gate"), ("hardware-native", "HW"),
                        ("qaoa", "QAOA"), ("literature", "Lit")]:
        best = max((r for r in d["tracks"][track] if r["source"] == "verified, re-run"), key=lambda r: r["hits"])
        macro(f"MC{name}BestHits", best["hits"])
        macro(f"MC{name}BestMed", med(best))
        macro(f"MC{name}Total", best["total"])
    subs = d["submissions"]
    qv = {k: s for k, s in subs.items() if s["source"] == "verified, re-run"}      # QvsC's own runs
    rep = {k: s for k, s in subs.items() if k not in qv}                              # reported rows

    def reached(n, group):
        return any(sizes_of(s, "cuts").get(n, -1) >= I[n]["target"] for s in group.values())

    # instances that no QvsC run reaches, and those that no row at all (reported values included) reaches
    planted_missed = [n for n, r in I.items() if r["family"] == "planted" and not reached(n, qv)]
    macro("MCplantedMissed", len(planted_missed))
    wishart = [n for n in I if n.startswith("planted-wishart-")]
    wishart_missed = [n for n in planted_missed if n in wishart]
    macro("MCwishart", len(wishart))
    macro("MCwishartMissed", len(wishart_missed))
    macro("MCwishartMissedMinN", min(I[n]["n"] for n in wishart_missed))
    macro("MCwishartMissedMaxN", max(I[n]["n"] for n in wishart_missed))
    # 156 = qubits of the IBM Heron processors used by published rows (problems/*/reference/quantum_protocol.toml)
    macro("MCgateQubits", GATE_QUBITS)
    macro("MCwishartMissedGate", sum(I[n]["n"] <= GATE_QUBITS for n in wishart_missed))
    loops_missed = [n for n in planted_missed if n.startswith("planted-loops-")]
    macro("MCloops", sum(n.startswith("planted-loops-") for n in I))
    macro("MCloopsMissed", len(loops_missed))
    macro("MCloopsMissedMinN", num(min(I[n]["n"] for n in loops_missed)))
    for fams, name in [(("gset",), "gset"), (("gset", "biqmac", "mqlib"), "literature"), (("biqmac",), "biqmac"),
                       (("mqlib",), "mqlib")]:
        below_q = [n for n, r in I.items() if r["family"] in fams and not reached(n, qv)]
        below_all = [n for n in below_q if not reached(n, rep)]
        macro(f"MC{name}Below", len(below_q))
        macro(f"MC{name}BelowAll", len(below_all))
    gset = [n for n, r in I.items() if r["family"] == "gset"]
    macro("MCgsetQvsC", sum(reached(n, qv) for n in gset))
    macro("MCgsetSA", sum(subs[MC_SA]["cuts"].get(n, -1) >= I[n]["target"] for n in gset))
    any_hit = [n for n in I if reached(n, qv)]
    macro("MCanyHit", len(any_hit))
    status: dict[str, int] = {}
    for r in I.values():
        status[r["status"]] = status.get(r["status"], 0) + 1
    macro("MCoptimal", status.get("optimal", 0))
    macro("MCbelowReference", status.get("below-reference", 0))
    # targets set by a published value that no verified QvsC cut reaches
    # targets set by a published value that no verified cut reaches (the planted optima are not literature values)
    macro("MCtargetLiterature", sum(1 for r in I.values() if r["target"] > r["best_known"]
                                    and r["family"] in ("gset", "biqmac", "mqlib")))
    sg = [r for n, r in I.items() if n.startswith("sg3dl")]
    macro("MCsgThreeD", len(sg))
    moh_v = sizes_of(subs["ref:literature/ma-hao-moh"], "cuts")
    sg_above = [r for r in sg if r["target"] > r["best_known"]]
    assert all(moh_v.get(r["name"]) == r["target"] for r in sg_above)      # every raised target is a value of MOH
    macro("MCsgAbove", len(sg_above))
    macro("MCgsetAbove", sum(1 for r in I.values() if r["family"] == "gset" and r["target"] > r["best_known"]))

    # published state of the art against QvsC's runs, on the instances each publication reports
    pub = {r["Published method"]: r for r in spec_rows(spec(d, "all", "Published methods against QvsC"))}
    keys = {"BLS": "BLS, breakout", "MOH": "MOH, multiple", "MQbest": "MQLib: best", "MQburer": "MQLib: BURER2002"}
    sota = []
    for k, prefix in keys.items():
        (m, r), = [(m, r) for m, r in pub.items() if m.startswith(prefix)]
        a, b = str(r["Published at target"]).split("/")
        q = str(r["QvsC at target"]).split("/")[0]
        macro(f"MC{k}Inst", r["Instances"])
        macro(f"MC{k}Hits", a)
        macro(f"MC{k}QvsC", q)
        macro(f"MC{k}Higher", r["Published higher"])
        macro(f"MC{k}Lower", r["QvsC higher"])
        sota.append((k, m, r))
    # the budgets of the published MQLib runs (instance-specific limits)
    with open(ROOT / "problems/maxcut/reference/literature/mqlib-best/results.csv", newline="", encoding="utf-8") as fh:
        mq_rows = list(csv.DictReader(fh))
    lim = [float(x["limit_s"]) for x in mq_rows]
    (nh,) = {x["heuristics"] for x in mq_rows}
    macro("MCMQheuristics", nh)
    macro("MCMQlimitMedian", f"{statistics.median(lim):.2f}")
    macro("MCMQlimitMax", f"{max(lim):.0f}")
    # the MOH row: G-set and 3D spin glasses
    moh = subs["ref:literature/ma-hao-moh"]
    mv = sizes_of(moh, "cuts")
    macro("MCMOHgset", sum(1 for n in mv if I[n]["family"] == "gset" and mv[n] >= I[n]["target"]))
    macro("MCMOHsg", sum(1 for n in mv if n.startswith("sg3dl") and mv[n] >= I[n]["target"]))
    macro("MCMOHsgInst", sum(1 for n in mv if n.startswith("sg3dl")))
    bls = sizes_of(subs["ref:literature/benlic-hao-bls"], "cuts")
    assert all(I[n]["family"] == "gset" for n in bls)
    assert int(MACROS["MCMOHgset"]) + int(MACROS["MCMOHsg"]) == int(MACROS["MCMOHHits"])
    assert MACROS["MCMOHsg"] == MACROS["MCMOHsgInst"]

    # 99% of the target: simulated annealing, from the trajectories
    m99 = maxcut_99(I)
    macro("MCSAnineBest", m99["best"])
    macro("MCSAnineMed", m99["median"])
    macro("MCSAnineFirst", m99["first"])
    macro("MCSAnineTime", f"{m99['time']:.3f}".rstrip("0"))

    # QvsC's noiseless QAOA rows
    st = sim_table(d, "all")
    for rid, name in MC_SIM:
        r = row(d, "all", rid)
        att = list(subs[rid]["cuts"])
        macro(f"MCsim{name}Hits", r["hits"])
        macro(f"MCsim{name}Med", med(r))
        macro(f"MCsim{name}Att", r["attempted"])
        macro(f"MCsim{name}MinN", min(I[n]["n"] for n in att))
        macro(f"MCsim{name}MaxN", max(I[n]["n"] for n in att))
        t = st[r["method"]]
        assert t["Instances"] == r["attempted"]
        macro(f"MCsim{name}P", sci(t["p, median"]))
        macro(f"MCsim{name}Pk", str(t["Instances with p ≥ 0.001"]).split("/")[0])
    simi = set()
    for rid, _ in MC_SIM:
        simi |= set(subs[rid]["cuts"])
    macro("MCsimInstances", len(simi))
    macro("MCsimMinN", min(I[n]["n"] for n in simi))
    macro("MCsimMaxN", max(I[n]["n"] for n in simi))
    return d, sota


# ===================================================================== K-SAT

KS_DEV = [("IonQ Aria 1", "Aria", "ionq-aria-1"), ("IonQ Forte", "Forte", "ionq-forte"),
          ("IonQ Harmony", "Harmony", "ionq-harmony"), ("Quantinuum H1-1", "Hone", "quantinuum-h1-1")]


def ksat():
    d = load("ksat")
    c = d["track_counts"]
    total = sum(v["instances"] for v in c.values())
    macro("KSinstances", num(total))
    macro("KSrandTotal", num(sum(c[t]["instances"] for t in ("3sat", "3sat-ood", "4sat", "4sat-ood"))))
    for t, name in [("3sat", "Three"), ("3sat-ood", "ThreeOOD"), ("4sat", "Four"), ("4sat-ood", "FourOOD")]:
        macro(f"KS{name}Inst", num(c[t]["instances"]))
        macro(f"KS{name}Known", num(c[t]["known_sat"]))
        for rowv in spec(d, t, "Specific to K-SAT")["rows"]:
            key = {"Focused Metropolis Search (FMS)": "FMS", "Simulated annealing (SA)": "SA",
                   "QuerySAT": "QuerySAT", "NeuroSAT (unsupervised)": "NeuroSAT",
                   "Survey propagation + decimation (SP)": "SP"}.get(rowv[0])
            if key:
                macro(f"KS{name}{key}", rowv[2].rstrip("%"))
    macro("KSpelofske", c["qaoa-hardware"]["instances"])
    pts = next(cv for cv in d["curves"] if cv["id"] == "pelofske2023:ideal-p1")["points"]
    assert sum(pt["instances"] for pt in pts) == c["qaoa-hardware"]["instances"]
    macro("KSpelMinN", min(pt["n"] for pt in pts))
    macro("KSpelMaxN", max(pt["n"] for pt in pts))
    macro("KSsatlib", num(c["satlib-uf20"]["instances"]))
    rows = {r["id"]: r for r in d["tracks"]["qaoa-hardware"]}
    exh = rows["2026-11-27_exhaustive_qvsc-baselines"]
    macro("KSExhHits", exh["hits"])
    macro("KSExhAtt", exh["attempted"])
    macro("KSExhTts", f"{exh['tts'] * 1e6:.0f}")
    tw_h = tw_t = tw_n = 0
    for dev, key, slug in KS_DEV:
        hw = rows[f"pelofske2023:{dev}"]
        tw = rows[f"2026-12-10_qaoa-twin-{slug}-sim_qvsc-baselines"]
        assert hw["paradigm"] == "quantum" and hw["platform"] == "hardware" and tw["platform"] == "simulator"
        assert hw["attempted"] == tw["attempted"]
        macro(f"KS{key}Hits", hw["hits"])
        macro(f"KS{key}Att", hw["attempted"])
        macro(f"KS{key}TwinHits", tw["hits"])
        macro(f"KS{key}TwinMed", med(tw))
        tw_h += hw["hits"]
        tw_t += tw["hits"]
        tw_n += hw["attempted"]
    macro("KShwHits", tw_h)
    macro("KStwinHits", tw_t)
    macro("KStwinPairs", tw_n)
    ref = ROOT / "problems/ksat/reference/pelofske2023"
    inst = {r["name"]: r for r in csv.DictReader(open(ref / "instances.csv", encoding="utf-8"))}
    with gzip.open(ref / "devices.csv.gz", "rt", encoding="utf-8") as fh:
        drows = list(csv.DictReader(fh))
    maxn = {}
    for dev, key, _ in KS_DEV:
        mine = [r for r in drows if r["device"] == dev]
        above = sum(int(r["optimal_shots"]) / int(r["shots"]) > int(inst[r["name"]]["optimal_assignments"])
                    / 2 ** int(inst[r["name"]]["n"]) for r in mine)
        macro(f"KS{key}AboveRandom", above)
        macro(f"KS{key}Shots", num(sum(int(r["shots"]) for r in mine)))
        maxn[dev] = max(int(inst[r["name"]]["n"]) for r in mine)
        macro(f"KS{key}MaxN", maxn[dev])
    # hardware against noiseless twins at depth p = 1: approximation ratio and optimal-shot fraction
    ar = {r["p"]: r for r in spec_rows(spec(d, "qaoa-hardware", "QAOA hardware against the noiseless simulation of the same circuits: approximation"))}
    op = {r["p"]: r for r in spec_rows(spec(d, "qaoa-hardware", "QAOA hardware against the noiseless simulation of the same circuits: optimal"))}
    twins = []
    for dev, key, slug in KS_DEV:
        a = ar[1][dev]          # 'hardware / noiseless / random (instances)'
        hw_r, nl_r, rnd = [x.strip() for x in a.split("(")[0].split("/")]
        k1 = int(a.split("(")[1].rstrip(")"))
        o = op[1][dev]
        hw_o, nl_o = [x.strip() for x in o.split("(")[0].split("/")]
        assert int(o.split("(")[1].rstrip(")")) == k1
        for nm, v in [("ArHw", hw_r), ("ArNl", nl_r), ("ArRnd", rnd), ("OptHw", hw_o), ("OptNl", nl_o)]:
            macro(f"KS{key}{nm}", v)
        macro(f"KS{key}PoneInst", k1)
        assert float(rnd) < float(hw_r) < float(nl_r), (dev, "approximation ratio not between random and noiseless")
        assert float(hw_o) < float(nl_o), (dev, "optimal-shot fraction not below the noiseless one")
        twins.append((dev, key, slug, rows[f"pelofske2023:{dev}"], rows[f"2026-12-10_qaoa-twin-{slug}-sim_qvsc-baselines"],
                      hw_r, nl_r, rnd, hw_o, nl_o, k1))
    # SATLIB uf20-91: QvsC's noiseless QAOA rows
    st = sim_table(d, "satlib-uf20")
    for rid, name in [("2026-12-10_lr-qaoa-p10-sim_qvsc-baselines", "LR"), ("2026-12-10_qaoa-p1-sim_qvsc-baselines", "Pone")]:
        r = row(d, "satlib-uf20", rid)
        macro(f"KSsim{name}Hits", num(r["hits"]))
        macro(f"KSsim{name}Med", num(med(r)))
        macro(f"KSsim{name}Att", num(r["attempted"]))
        t = st[r["method"]]
        macro(f"KSsim{name}P", sci(t["p, median"]))
        macro(f"KSsim{name}Pk", num(int(str(t["Instances with p ≥ 0.001"]).split("/")[0])))
    tt = sim_table(d, "qaoa-hardware")
    for dev, key, slug in KS_DEV:
        t = [v for m, v in tt.items() if dev in m]
        assert len(t) == 1
        macro(f"KS{key}TwinP", sci(t[0]["p, median"]))
    # scaling of the shots to the optimum with n (Pelofske et al.: one instance per n)
    cur = {c["id"]: c for c in d["curves"]}
    f = cur["pelofske2023:IonQ Forte:p1"]
    macro("KSFortebOne", b3(f["fits"]["all"]["b"]))
    macro("KSFortebOneLo", b3(f["fits"]["all"]["ci"][0]))
    macro("KSFortebOneHi", b3(f["fits"]["all"]["ci"][1]))
    macro("KSFortebOneNmin", f["fits"]["all"]["n_min"])
    macro("KSFortebOneNmax", f["fits"]["all"]["n_max"])
    macro("KSFortebOneNoiseless", b3(f["noiseless_same_n"]))
    macro("KSFortebOneBinom", b3(f["binomial"]["all"]["b"]))
    f2 = cur["pelofske2023:IonQ Forte:p2"]
    macro("KSFortebTwo", b3(f2["fits"]["all"]["b"]))
    macro("KSFortebTwoNoiseless", b3(f2["noiseless_same_n"]))
    for p, nm in [(1, "One"), (2, "Two"), (10, "Ten")]:
        fi = cur[f"pelofske2023:ideal-p{p}"]["fits"]["all"]
        macro(f"KSidealb{nm}", b3(fi["b"]))
        macro(f"KSidealb{nm}Nmax", fi["n_max"])
    ex = cur["2026-11-27_exhaustive_qvsc-baselines"]
    assert not (ex.get("fits") or {}).get("all")
    macro("KSExhMaxMs", f"{max(p['median'] for p in ex['points'] if p['median'] is not None) * 1000:.1f}")
    macro("KSExhMaxN", max(p["n"] for p in ex["points"]))
    macro("KSExhFitFrom", ex["fit_from"])
    macro("KSExhFitSizes", ex["fit_sizes"])
    assert ex["fit_sizes"] < int(MACROS.get("SCminPoints", 5))
    closed = [c["closed_at"] for k, c in cur.items() if k.startswith("pelofske2023:") and "ideal" not in k
              and "Forte" not in k]
    macro("KSotherClosedMin", min(closed))
    macro("KSotherClosedMax", max(closed))
    return d, twins, maxn


# ===================================================================== LABS

LABS_MTS = "2026-11-30_mts_qvsc-baselines"
LABS_LS = "2026-11-30_ls_qvsc-baselines"
LABS_SIM = [("2026-12-10_qaoa-p12-sim_qvsc-baselines", "Ptwelve"), ("2026-12-10_qaoa-p1-sim_qvsc-baselines", "Pone")]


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
    macro("LABSminN", min(r["n"] for r in plain))
    macro("LABSskewMaxOptN", max(r["n"] for r in skew if r["status"] == "optimal"))
    sc = d["scaling"][LABS_MTS]
    for key, name in [("28-66/evals", "Wide"), ("28-40/evals", "Narrow"), ("28-66/s", "WideSec"),
                      ("28-40/s", "NarrowSec")]:
        s = sc[key]
        macro(f"LABSb{name}", b3(s["b"]))
        macro(f"LABSb{name}Lo", b3(s["ci"][0]))
        macro(f"LABSb{name}Hi", b3(s["ci"][1]))
        macro(f"LABSb{name}Nmin", s["n_min"])
        macro(f"LABSb{name}Nmax", s["n_max"])
        macro(f"LABSb{name}Runs", s["runs"])
    macro("LABSbWideClosed", sc["28-66/evals"]["closed_at"])
    s = d["scaling"][LABS_LS]["28-40/evals"]
    macro("LABSlsbNarrow", b3(s["b"]))
    macro("LABSlsbNarrowLo", b3(s["ci"][0]))
    macro("LABSlsbNarrowHi", b3(s["ci"][1]))
    for track, name in [("optimum-known", "Opt"), ("open", "Open"), ("skew", "Skew")]:
        for r in d["tracks"][track]:
            if r["id"] == LABS_MTS or (track == "skew" and "skew" in r["id"]):
                macro(f"LABSmts{name}Hits", r["hits"])
                macro(f"LABSmts{name}Med", med(r))
                macro(f"LABSmts{name}Total", r["total"])
                macro(f"LABSmts{name}Gap", pct(r["gap"], 1))
    import re
    import tomllib
    meta = tomllib.loads((ROOT / f"problems/labs/submissions/{LABS_MTS}/submission.toml").read_text(encoding="utf-8"))
    macro("LABSmtsLimit", meta["submission"]["time_limit_s"] if "submission" in meta else meta["time_limit_s"])
    m = re.search(r"(\d+) s for N = (\d+)-(\d+) \((\d+) runs\)", meta.get("submission", meta)["parameters"])
    assert m, "open-length budget not found in the MTS parameters"
    macro("LABSmtsOpenLimit", m.group(1))
    assert int(m.group(4)) == row(d, "open", LABS_MTS)["n_runs"]
    macro("LABSmtsOpenRuns", row(d, "open", LABS_MTS)["n_runs"])
    macro("LABSmtsOptRuns", row(d, "optimum-known", LABS_MTS)["n_runs"])
    r = row(d, "optimum-known", LABS_LS)
    macro("LABSlsOptHits", r["hits"])
    macro("LABSlsOptMed", med(r))
    macro("LABSlsRuns", r["n_runs"])
    macro("LABSlsAtt", r["attempted"])
    merit = {x["Method"]: x for x in spec_rows(spec(d, "optimum-known", "Specific to LABS"))}
    macro("LABSlsMerit", f"{float(merit['Steepest descent with restarts']['Merit ratio'].rstrip('%')):.1f}")
    # QvsC's noiseless QAOA rows (fixed parameters of Shaydulin et al.)
    st = sim_table(d, "optimum-known")
    subs = d["submissions"]
    for rid, name in LABS_SIM:
        r = row(d, "optimum-known", rid)
        att = list(subs[rid]["energies"])
        macro(f"LABSsim{name}Hits", r["hits"])
        macro(f"LABSsim{name}Med", med(r))
        macro(f"LABSsim{name}Att", r["attempted"])
        macro(f"LABSsim{name}MinN", min(I[n]["n"] for n in att))
        macro(f"LABSsim{name}MaxN", max(I[n]["n"] for n in att))
        t = st[r["method"]]
        macro(f"LABSsim{name}P", sci(t["p, median"]))
        macro(f"LABSsim{name}Pk", str(t["Instances with p ≥ 0.001"]).split("/")[0])
    cur = {(c["id"], c["unit"]): c for c in d["curves"]}
    q12 = cur[("qokit-p12", "shots (S99)")]["fits"]
    q1 = cur[("qokit-p1", "shots (S99)")]["fits"]
    macro("LABSqokitTwelveWide", b3(q12["28-40"]["b"]))
    macro("LABSqokitTwelveSmall", b3(q12["10-26"]["b"]))
    for key, name in [("28-40", "Wide"), ("10-26", "Small")]:
        macro(f"LABSqokitTwelve{name}Nmin", q12[key]["n_min"])
        macro(f"LABSqokitTwelve{name}Nmax", q12[key]["n_max"])
    macro("LABSqokitOneWide", b3(q1["28-40"]["b"]))
    pub = spec_rows(spec(d, "optimum-known", "Published scaling exponents"))

    def pubb(start, end=""):
        rs = [r for r in pub if r["Method"].startswith(start) and r["Method"].endswith(end)]
        assert len(rs) == 1, (start, end)
        return rs[0]
    first = lambda x: str(x).split("[")[0].split("(")[0].strip()
    macro("LABSpubLmatsOdd", first(pubb("lMAts", "odd N")["b, evaluations [interval]"]))
    macro("LABSpubLmatsEven", first(pubb("lMAts", "even N")["b, evaluations [interval]"]))
    r = pubb("Memetic tabu search, run by Cadavid")
    macro("LABSpubCadavid", first(r["b, evaluations [interval]"]))
    macro("LABSpubCadavidRange", fit_range(str(r["Lengths of the fit"])))
    macro("LABSpubQEMTSRange", fit_range(str(pubb("QE-MTS")["Lengths of the fit"])))
    macro("LABSsameNCadavid", first(r["QvsC, same N"]))
    macro("LABSpubQEMTS", first(pubb("QE-MTS")["b, evaluations [interval]"]))
    r = pubb("Isolated four-spin subsystems with exact enumeration (IsoSubsys_MS, n = 4)", "n = 4)")
    macro("LABSpubIso", first(r["b, evaluations [interval]"]))
    macro("LABSpubIsoRange", fit_range(str(r["Lengths of the fit"])))
    macro("LABSsameNIso", first(r["QvsC, same N"]))
    macro("LABSpubPCEeven", first(pubb("PCE", "even N")["b, evaluations [interval]"]))
    macro("LABSpubPCEodd", first(pubb("PCE", "odd N")["b, evaluations [interval]"]))
    macro("LABSpubQMF", first(pubb("QAOA p = 12 with fixed parameters, combined")["b, evaluations [interval]"]))
    f = cur[("2026-12-10_qaoa-p12-sim_qvsc-baselines", "shots (S99)")]["fits"]["10-26"]
    macro("LABSsimbTwelve", b3(f["b"]))
    macro("LABSsimbTwelveLo", b3(f["ci"][0]))
    macro("LABSsimbTwelveHi", b3(f["ci"][1]))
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
        macro(f"MS{name}MaxN", max(idx[n]["n"] for n in hits(e, q + hid)))
    assert MACROS["MSsaMaxM"] == MACROS["MScpMaxM"]   # the text gives one m for both
    macro("MSssMaxM", max(idx[n]["m"] for n in hits(ss, q + hid)))
    macro("MSqoblibMinM", min(idx[n]["m"] for n in q))
    macro("MSqoblibMaxM", max(idx[n]["m"] for n in q))
    macro("MShiddenMinM", min(idx[n]["m"] for n in hid))
    macro("MShiddenMaxM", max(idx[n]["m"] for n in hid))
    macro("MSsdMaxM", max(idx[n]["m"] for n in hits(sd, q + hid)))
    sd_open = sorted(hits(sd, op))
    macro("MSsdOpenNames", ", ".join(f"\\texttt{{{tex_escape(n)}}}" for n in sd_open))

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
    macro("MSopenUnsolvedMinM", min(idx[n]["m"] for n in unsolved_open))
    macro("MSopenUnsolvedMaxM", max(idx[n]["m"] for n in unsolved_open))
    macro("MSopenUnsolvedMinVars", min(idx[n]["n"] for n in unsolved_open))
    macro("MSopenUnsolvedMaxVars", max(idx[n]["n"] for n in unsolved_open))
    unsolved_hidden = [n for n in hid if not any(n in e.attempted() and e.at_target(n) for e in entries)]
    macro("MShiddenUnsolved", len(unsolved_hidden))
    rows = []
    trk = {r["id"]: r for r in d["tracks"]["qoblib"]}
    for e, name in [(vm, "Verma"), (pt, "Parity")]:
        att = sorted(e.attempted())
        h = hits(e, att)
        macro(f"MS{name}Att", len(att))
        macro(f"MS{name}Hits", len(h))
        macro(f"MS{name}Med", med(trk[e.id]))
        macro(f"MS{name}Runs", trk[e.id]["n_runs"])
        assert trk[e.id]["hits"] == len(h)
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
    # QvsC's noiseless QAOA rows: no shot satisfies Ax = b
    st = sim_table(d, "qoblib")
    for rid, name in [("2026-12-10_lr-qaoa-p10-sim_qvsc-baselines", "LR"), ("2026-12-10_qaoa-p1-sim_qvsc-baselines", "Pone")]:
        r = trk[rid]
        e = E[rid]
        macro(f"MSsim{name}Hits", r["hits"])
        macro(f"MSsim{name}Med", med(r))
        macro(f"MSsim{name}Att", r["attempted"])
        macro(f"MSsim{name}N", "--".join(sorted({str(idx[n]["n"]) for n in e.attempted()})))
        macro(f"MSsim{name}M", "--".join(sorted({str(idx[n]["m"]) for n in e.attempted()})))
        t = st[r["method"]]
        macro(f"MSsim{name}P", sci(t["p, median"]))
        macro(f"MSsim{name}Pk", str(t["Instances with p ≥ 0.001"]).split("/")[0])
    cur = [c for c in d["curves"] if c["id"] == "2026-12-04_schroeppel-shamir-cpu_qvsc-baselines" and (c.get("fits") or {}).get("all")]
    assert len(cur) == 1
    f = cur[0]["fits"]["all"]
    macro("MSssb", f"{f['b']:.2f}")
    macro("MSssbLo", f"{f['ci'][0]:.2f}")
    macro("MSssbHi", f"{f['ci'][1]:.2f}")
    macro("MSssbMmin", f["n_min"])
    macro("MSssbMmax", f["n_max"])
    return d, E, idx, rows, cur[0]


# ===================================================================== tables

def write(name: str, lines: list[str]) -> None:
    (OUT / name).write_text("\n".join(["% generated by paper/scripts/make_numbers.py -- do not edit"] + lines) + "\n",
                            encoding="utf-8")


def write_cross_table(misrows, ks, ms):
    """Every published quantum or hybrid hardware result in QvsC next to the classical reference."""
    d_ks, twins, ks_maxn = ks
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
        "ref:literature/ebadi22-fig4": "optimised sweep + post-proc., hard graphs$^{\\dagger}$",
        "ref:literature/schuetz26-qaa-raw": "QAA, raw shots",
        "ref:literature/schuetz26-qaa-fixup": "QAA + greedy fix-up",
        "ref:literature/schuetz26-qredumis": "qReduMIS (reductions + QAA)$^{\\dagger}$",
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
    used = set()
    body = ["\\multicolumn{8}{l}{\\textit{Maximum independent set}: (a) KaMIS branch-and-reduce, exact, 3600\\,s; "
            "(b) iterated local search, best of 10 runs of 10\\,s}\\\\"]
    for exp, plat, ids in groups:
        first = True
        for rid in ids:
            r = by_id[rid]
            assert r["platform"] == "hardware", rid
            assert ("reported" in r["source"]) == ("dagger" in short[rid]), rid
            used.add(rid)
            body.append(" & ".join([
                exp if first else "", plat if first else "", short[rid],
                "Q" if r["paradigm"] == "quantum" else "H",
                str(r["maxn"]), f"{r['hits']}/{r['att']}", f"{r['br']}/{r['att']}", f"{r['ils']}/{r['att']}",
            ]) + "\\\\")
            first = False
    qob = [r for r in misrows if r["id"].startswith("ref:qoblib/") and r["platform"] == "hardware"]
    assert all(r["technology"] == "superconducting (IBM)" and r["paradigm"] == "hybrid" for r in qob)
    used |= {r["id"] for r in qob}
    missing = [r["id"] for r in misrows if r["platform"] == "hardware" and r["id"] not in used]
    assert not missing, f"hardware rows missing from the cross table: {missing}"
    att = sum(r["att"] for r in qob)
    body.append(" & ".join([f"QOBLIB submissions~\\cite{{qoblib}} ({len(qob)})", "IBM Heron, Nighthawk", "various, all hybrid", "H",
                            str(max(r["maxn"] for r in qob)),
                            f"{sum(r['hits'] for r in qob)}/{att}", f"{sum(r['br'] for r in qob)}/{att}",
                            f"{sum(r['ils'] for r in qob)}/{att}"]) + "\\\\")
    macro("MISqoblibHW", len(qob))
    macro("MISqoblibHWHits", sum(r["hits"] for r in qob))
    macro("MISqoblibHWAtt", att)
    body.append("\\hline")
    body.append("\\multicolumn{8}{l}{\\textit{MAX 3-SAT}: (a) exhaustive search; (b) not needed}\\\\")
    first = True
    for dev, key, slug, hw, tw, *_ in twins:
        body.append(" & ".join([
            "Pelofske et al.~\\cite{pelofske2023}" if first else "", dev, "QAOA $p{=}1$--20, raw shots", "Q",
            str(ks_maxn[dev]), f"{hw['hits']}/{hw['attempted']}", f"{hw['attempted']}/{hw['attempted']}",
            "--"]) + "\\\\")
        first = False
    body.append("\\hline")
    body.append("\\multicolumn{8}{l}{\\textit{Market split}: (a) lattice reduction (solvediophant), published QOBLIB "
                "runs, no time limit; (b) the same solver rerun by \\qvsc, 1\\,h}\\\\")
    d_ms, E, idx, msrows, _ = ms
    sd_pub = E["qoblib:20250715_Lattice_Wassermann"]
    sdr = E["2026-12-04_solvediophant_qvsc-baselines"]
    for e, name, att, h in msrows:
        label = {"Verma": ("Verma et al.~(IBM)~\\cite{qoblib}", "IBM Heron", "lattice + variational sampling"),
                 "Parity": ("ParityQC~\\cite{qoblib}", "IBM Heron", "QAOA $p{=}1$ + post-processing")}[name]
        mmax = max(idx[n]["m"] for n in att)
        nmax = max(idx[n]["n"] for n in att)
        sdp = sum(1 for n in att if n in sd_pub.attempted() and sd_pub.at_target(n))
        sdq = sum(1 for n in att if n in sdr.attempted() and sdr.at_target(n))
        body.append(" & ".join([label[0], label[1], label[2], "H", f"{nmax} ($m{{=}}{mmax}$)",
                                f"{len(h)}/{len(att)}", f"{sdp}/{len(att)}", f"{sdq}/{len(att)}"]) + "\\\\")
    write("tab_cross_rows.tex", body)


SIM_LABEL = {
    "QAOA p = 1, angles optimised per instance (noiseless simulator)": "QAOA $p{=}1$, angles optimised per instance",
    "LR-QAOA p = 10, linear ramp (noiseless simulator)": "LR-QAOA $p{=}10$, linear ramp, no training",
    "QAOA p = 1, published angles for 3-regular and SK graphs (noiseless simulator)": "QAOA $p{=}1$, published angles",
    "QAOA p = 10, published angles for 3-regular and SK graphs (noiseless simulator)": "QAOA $p{=}10$, published angles",
    "QAOA p = 1, transferred angles (noiseless simulator)": "QAOA $p{=}1$, transferred angles",
    "QAOA p = 12, fixed parameters of Shaydulin et al. (noiseless simulator)": "QAOA $p{=}12$, fixed parameters~\\cite{shaydulin2024}",
    "QAOA p = 1, fixed parameters of Shaydulin et al. (noiseless simulator)": "QAOA $p{=}1$, fixed parameters~\\cite{shaydulin2024}",
}


def write_sim_table():
    """QvsC's noiseless QAOA rows of every track (the twins of the K-SAT hardware runs are in their own table)."""
    body = []
    specs = [
        ("Maximum independent set", "mis", "all", "MISsim", [("LR", MIS_LR), ("Pone", MIS_P1)], "MIS"),
        ("Max-Cut", "maxcut", "all", "MCsim", [(n, rid) for rid, n in MC_SIM], "MC"),
        ("MAX 3-SAT (SATLIB uf20-91)", "ksat", "satlib-uf20", "KSsim",
         [("LR", "2026-12-10_lr-qaoa-p10-sim_qvsc-baselines"), ("Pone", "2026-12-10_qaoa-p1-sim_qvsc-baselines")], "KS"),
        ("LABS", "labs", "optimum-known", "LABSsim", [(n, rid) for rid, n in LABS_SIM], "LABS"),
        ("Market split ($m{=}3$)", "marketsplit", "qoblib", "MSsim",
         [("LR", "2026-12-10_lr-qaoa-p10-sim_qvsc-baselines"), ("Pone", "2026-12-10_qaoa-p1-sim_qvsc-baselines")], "MS"),
    ]
    count = 0
    biggest = 0
    for title, prob, track, pre, rids, short in specs:
        d = load(prob)
        first = True
        for name, rid in rids:
            r = row(d, track, rid)
            assert is_qvsc_sim(r), rid
            count += 1
            if prob == "ksat":
                nrange = "20"
            elif prob == "marketsplit":
                nrange = MACROS[f"MSsim{name}N"]
            else:
                lo, hi = MACROS[f"{pre}{name}MinN"], MACROS[f"{pre}{name}MaxN"]
                nrange = lo if lo == hi else f"{lo}--{hi}"
            biggest = max(biggest, int(str(nrange).split("--")[-1]))
            body.append(" & ".join([
                title if first else "", SIM_LABEL[r["method"]], nrange, MACROS[f"{pre}{name}Att"],
                f"{MACROS[f'{pre}{name}Hits']} / {MACROS[f'{pre}{name}Med']}",
                MACROS[f"{pre}{name}P"], MACROS[f"{pre}{name}Pk"],
            ]) + "\\\\")
            first = False
    macro("SIMtableRows", count)
    macro("SIMmaxQubits", biggest)
    write("tab_sim_rows.tex", body)


def write_twins_table(twins, maxn):
    body = []
    for dev, key, slug, hw, tw, hw_r, nl_r, rnd, hw_o, nl_o, k1 in twins:
        body.append(" & ".join([
            dev, f"6--{maxn[dev]}", str(hw["attempted"]), str(hw["hits"]), str(tw["hits"]),
            f"{hw_r} / {nl_r} / {rnd}", f"{hw_o} / {nl_o}", str(k1)]) + "\\\\")
    body.append("\\hline")
    body.append(" & ".join(["All devices", "", MACROS["KStwinPairs"], MACROS["KShwHits"], MACROS["KStwinHits"], "", "", ""]) + "\\\\")
    write("tab_twins_rows.tex", body)


def write_sota_table(sota):
    label = {"MOH": "MOH, Ma \\& Hao~\\cite{ma2017}", "BLS": "BLS, Benlic \\& Hao~\\cite{benlic2013}",
             "MQbest": f"MQLib, best of {MACROS['MCMQheuristics']} heuristics~\\cite{{dunning2018}}",
             "MQburer": "MQLib, BURER2002~\\cite{burer2002,dunning2018}"}
    body = []
    for k in ("MOH", "BLS", "MQbest", "MQburer"):
        body.append(" & ".join([label[k], MACROS[f"MC{k}Inst"], MACROS[f"MC{k}Hits"], MACROS[f"MC{k}QvsC"],
                                MACROS[f"MC{k}Higher"], MACROS[f"MC{k}Lower"]]) + "\\\\")
    write("tab_sota_rows.tex", body)


def ci_text(f: dict) -> str:
    if not f.get("ci"):
        return f"{f['b']:.3f}"
    u = "$^{u}$" if f.get("unstable") else ""
    return f"{f['b']:.3f} [{f['ci'][0]:.3f}, {f['ci'][1]:.3f}]{u}"


def fit_range(text: str) -> str:
    """The lengths of a published fit, from the text of published_scaling.toml: '{13, 21, ..., 87}' or '27–37'."""
    import re
    parity = "odd $N$, " if text.startswith("odd") else "even $N$, " if text.startswith("even") else ""
    if "{" in text:
        ns = [int(x) for x in re.findall(r"\d+", text[text.index("{"):text.index("}")])]
        return f"{parity}{min(ns)}--{max(ns)}"
    m = re.search(r"(\d+)\s*[–-]\s*(\d+)", text)
    assert m, text
    return f"{parity}{m.group(1)}--{m.group(2)}"


def write_scaling_table(d_mis, d_ks, d_labs, ms_curve):
    """The exponents b of C(N) ~ b^N: every fit of QvsC's curves that the paper discusses, and published ones."""
    body = []

    def head(text):
        body.append(f"\\multicolumn{{6}}{{l}}{{\\textit{{{text}}}}}\\\\")

    def line(method, data, unit, f, note=""):
        rng = f"{f['n_min']}--{f['n_max']}"
        body.append(" & ".join([method, data, unit, rng, ci_text(f), note]) + "\\\\")

    lc = {(c["id"], c["unit"]): c for c in d_labs["curves"]}
    runs = lambda d, track, rid: f"{row(d, track, rid)['n_runs']} runs"   # noqa: E731
    head("LABS: one sequence per length $N$")
    mts = lc[(LABS_MTS, "evals")]["fits"]
    line("Memetic tabu search (\\qvsc)", "C, " + runs(d_labs, "optimum-known", LABS_MTS), "evaluations", mts["28-66"])
    line("", "", "evaluations", mts["28-40"])
    line("Steepest descent (\\qvsc)", "C, " + runs(d_labs, "optimum-known", LABS_LS), "evaluations",
         lc[(LABS_LS, "evals")]["fits"]["28-40"])
    sk = lc[("2026-11-30_mts-skew_qvsc-baselines", "evals")]["fits"]["29-119"]
    line("Memetic tabu search, skew-symmetric (\\qvsc)", "C, " + runs(d_labs, "skew", "2026-11-30_mts-skew_qvsc-baselines"),
         "evaluations", sk)
    q12 = lc[("qokit-p12", "shots (S99)")]["fits"]
    line("QAOA $p{=}12$, fixed parameters~\\cite{shaydulin2024}", "Q sim, exact", "shots", q12["28-40"])
    line("", "", "shots", q12["10-26"])
    line("", "Q sim, " + runs(d_labs, "optimum-known", "2026-12-10_qaoa-p12-sim_qvsc-baselines"), "shots",
         lc[("2026-12-10_qaoa-p12-sim_qvsc-baselines", "shots (S99)")]["fits"]["10-26"], "\\qvsc{} sampled shots")
    q1 = lc[("qokit-p1", "shots (S99)")]["fits"]
    line("QAOA $p{=}1$, fixed parameters~\\cite{shaydulin2024}", "Q sim, exact", "shots", q1["28-40"])
    # published exponents, as printed in the papers
    pub = spec_rows(spec(d_labs, "optimum-known", "Published scaling exponents"))
    want = [("lMAts", "odd N", "lMAts, odd $N$~\\cite{boskovic2017}", "C, reported"),
            ("lMAts", "even N", "lMAts, even $N$~\\cite{boskovic2017}", "C, reported"),
            ("Memetic tabu search, run by Cadavid", "", "Memetic tabu search~\\cite{cadavid2025}", "C, reported"),
            ("QE-MTS", "", "QE-MTS: MTS seeded by simulated DCQO~\\cite{cadavid2025}", "H sim, reported"),
            ("Isolated four-spin subsystems with exact enumeration (IsoSubsys_MS, n = 4)", "", "IsoSubsys~\\cite{lau2026}", "C, reported"),
            ("PCE", "even N", "PCE, even $N$~\\cite{sciorilli2025}", "Q sim, reported"),
            ("QAOA p = 12 with fixed parameters, combined", "", "QAOA $p{=}12$ + quantum minimum finding~\\cite{shaydulin2024}", "projection"),
            ]
    for start, extra, label, data in want:
        rs = [r for r in pub if r["Method"].startswith(start) and (not extra or r["Method"].endswith(extra))]
        if start.startswith("Isolated"):
            rs = [r for r in pub if r["Method"] == start]
        assert len(rs) == 1, (start, extra, [r["Method"] for r in pub])
        r = rs[0]
        b = str(r["b, evaluations [interval]"]).replace("(projected runs of the QAOA circuit, not energy evaluations)", "").strip()
        unit = "circuit runs" if data == "projection" else "evaluations"
        rng = fit_range(str(r["Lengths of the fit"]))
        same = str(r["QvsC, same N"])
        note = "" if same in ("–", "-", "") else f"\\qvsc{{}} MTS, same $N$: {same.split('(')[0].strip()}"
        body.append(" & ".join([label, data, unit, rng, b, note]) + "\\\\")
    body.append("\\hline")
    head("Maximum independent set, King's-lattice graphs of Rydberg-atom experiments: $N$ = vertices")
    mc = {(c["id"], c["family"], c["unit"]): c for c in d_mis["curves"]}
    S = "shots (S99)"
    line("QAA, raw shots, QuEra Aquila~\\cite{schuetz2026}", "Q hw", "shots",
         mc[("ref:literature/schuetz26-qaa-raw", "kings-schuetz", S)]["fits"]["all"])
    line("QAA + greedy fix-up~\\cite{schuetz2026}", "H hw", "shots",
         mc[("ref:literature/schuetz26-qaa-fixup", "kings-schuetz", S)]["fits"]["all"])
    line("Annealing + post-processing~\\cite{ebadi2022}", "H hw", "shots",
         mc[("ref:literature/ebadi22-postprocessed", "kings-ebadi", S)]["fits"]["all"])
    import re
    import tomllib
    andrist = tomllib.loads((ROOT / "problems/mis/reference/published_scaling.toml").read_text(encoding="utf-8"))
    assert set(andrist) == {"andrist-bnb", "andrist-sa"}
    for key, label, unit in [("andrist-bnb", "Branch and bound (CPLEX)~\\cite{andrist2023}", "CPU seconds"),
                             ("andrist-sa", "Simulated annealing~\\cite{andrist2023}", "seconds (TTS99)")]:
        q = andrist[key]
        assert q["family"] == "kings" and q["paradigm"] == "classical"
        m = re.search(r"about (\d+) vertices", q["lengths"])
        rng = f"up to $\\approx${m.group(1)}" if m else "not stated"
        b = f"{q['b']:.{q.get('decimals', 3)}f}"
        macro("MISandrist" + ("BnB" if key.endswith("bnb") else "SA"), b)
        body.append(" & ".join([label, "C, reported", unit, rng, b, "other graphs; hardest 2\\% per $N$"]) + "\\\\")
    body.append("\\hline")
    head("Maximum independent set, unit-disk graphs of Rava et al.~\\cite{rava2025}: $N$ = vertices")
    for rid, lab in [("ref:literature/rava25-aquila-qaa", "QAA, QuEra Aquila~\\cite{rava2025}"),
                     ("ref:literature/rava25-fresnel-qaa", "QAA, Pasqal Fresnel~\\cite{rava2025}"),
                     ("ref:literature/rava25-aquila-qaoa", "QAOA, QuEra Aquila~\\cite{rava2025}"),
                     ("ref:literature/rava25-fresnel-qaoa", "QAOA, Pasqal Fresnel~\\cite{rava2025}")]:
        line(lab, "Q hw", "shots", mc[(rid, "dugg-rava", S)]["fits"]["all"])
    line("LR-QAOA $p{=}10$, noiseless (\\qvsc)", "Q sim, " + runs(d_mis, "rydberg-udg", MIS_LR), "shots",
         mc[(MIS_LR, "dugg-rava", S)]["fits"]["all"])
    line("QAOA $p{=}1$, noiseless (\\qvsc)", "Q sim, " + runs(d_mis, "rydberg-udg", MIS_P1), "shots",
         mc[(MIS_P1, "dugg-rava", S)]["fits"]["all"])
    # classical solvers on the EVIL gadgets (on the Rydberg graphs their times stay below the 10 ms floor)
    brf = [c["fits"]["all"] for c in d_mis["curves"] if c["id"] == MIS_BR and c["family"].startswith("evil")
           and (c.get("fits") or {}).get("all")]
    br = [f["b"] for f in brf]
    rd = [c["fits"]["all"]["b"] for c in d_mis["curves"] if c["id"] == MIS_REDU and c["family"].startswith("evil")
          and (c.get("fits") or {}).get("all")]
    macro("MISevilBRbMin", b3(min(br)))
    macro("MISevilBRbMax", b3(max(br)))
    macro("MISevilBRfits", len(br))
    macro("MISevilRedubMin", b3(min(rd)))
    macro("MISevilRedubMax", b3(max(rd)))
    macro("MISevilRedufits", len(rd))
    ry_classical = [c for c in d_mis["curves"] if c["family"] in ("kings-ebadi", "kings-schuetz", "dugg-rava", "udg-pelofske")
                    and c.get("paradigm") == "classical"]
    assert ry_classical and not any((c.get("fits") or {}).get("all") for c in ry_classical)
    body.append("\\hline")
    head("Maximum independent set, EVIL graphs~\\cite{szabo2019}: $N$ = vertices")
    body.append(" & ".join(["KaMIS branch-and-reduce (\\qvsc)", "C, exact", "seconds",
                            f"{min(f['n_min'] for f in brf)}--{max(f['n_max'] for f in brf)}",
                            f"{min(br):.3f}--{max(br):.3f}", f"{len(br)} gadget families"]) + "\\\\")
    body.append("\\hline")
    head("MAX 3-SAT of Pelofske et al.~\\cite{pelofske2023}: one formula per number of variables $n$")
    kc = {c["id"]: c for c in d_ks["curves"]}
    for p in (1, 2):
        c = kc[f"pelofske2023:IonQ Forte:p{p}"]
        line(f"QAOA $p{{=}}{p}$, IonQ Forte", "Q hw", "shots", c["fits"]["all"],
             f"noiseless, same $n$: {c['noiseless_same_n']:.3f}")
    for p in (1, 2, 10):
        line(f"QAOA $p{{=}}{p}$, noiseless (exact)", "Q sim, exact", "shots", kc[f"pelofske2023:ideal-p{p}"]["fits"]["all"])
    body.append("\\hline")
    head("Market split, QOBLIB random instances: $N$ = rows $m$")
    line("Schroeppel--Shamir, CPU (\\qvsc)", "C, 1 run", "seconds", ms_curve["fits"]["all"], "per added row")
    write("tab_scaling_rows.tex", body)


def totals():
    t = 0
    for prob in ("mis", "maxcut", "labs", "marketsplit"):
        t += len(instances(load(prob)))
    t += sum(v["instances"] for v in load("ksat")["track_counts"].values())
    macro("TOTALinstances", num(t))
    hw = sum(1 for r in load("mis")["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")
             and r["platform"] == "hardware")
    hw += sum(1 for r in load("ksat")["tracks"]["qaoa-hardware"] if r["platform"] == "hardware")
    hw += sum(1 for r in load("marketsplit")["tracks"]["qoblib"] if r["platform"] == "hardware")
    macro("TOTALhwRows", hw)
    hw_rows = [r for r in load("mis")["tracks"]["all"] if r["paradigm"] in ("quantum", "hybrid")
               and r["platform"] == "hardware"]
    hw_rows += [r for r in load("ksat")["tracks"]["qaoa-hardware"] if r["platform"] == "hardware"]
    hw_rows += [r for r in load("marketsplit")["tracks"]["qoblib"] if r["platform"] == "hardware"]
    assert len(hw_rows) == hw
    macro("HWoneRunRows", sum(1 for r in hw_rows if r["n_runs"] == 1))
    macro("TOTALhwQuantum", sum(r["paradigm"] == "quantum" for r in hw_rows))
    macro("TOTALhwHybrid", sum(r["paradigm"] == "hybrid" for r in hw_rows))
    q_rows = [r for r in hw_rows if r["id"].startswith(("ref:qoblib/", "qoblib:"))]
    assert all(r["paradigm"] == "hybrid" for r in q_rows)      # every QOBLIB hardware row is hybrid by our rule
    macro("QOBLIBhwRows", len(q_rows))
    # instances with a published hardware result: MIS (all families), the MAX 3-SAT formulas, market split
    macro("TOTALhwInstances", int(MACROS["MISqhHWInstances"]) + int(MACROS["KSpelofske"]) + int(MACROS["MSqhUnion"]))
    sims = set()
    for prob in ("mis", "maxcut", "ksat", "labs", "marketsplit"):
        for t_rows in load(prob)["tracks"].values():
            for r in t_rows:
                if is_qvsc_sim(r):
                    sims.add((prob, r["id"]))
    macro("TOTALsimRows", len(sims))
    for prob, key in [("mis", "MIS"), ("maxcut", "MC"), ("ksat", "KS"), ("labs", "LABS"), ("marketsplit", "MS")]:
        macro(f"SIM{key.lower()}Rows", sum(1 for pr, _ in sims if pr == prob))
        hwp = set()
        for t_rows in load(prob)["tracks"].values():
            for r in t_rows:
                if r.get("platform") == "hardware" and r["paradigm"] in ("quantum", "hybrid"):
                    hwp.add(r["id"])
        macro(f"HW{key.lower()}Rows", len(hwp))
    import tomllib
    shots = set()
    for prob, rid in sims:
        if "twin" in rid:
            continue
        t = tomllib.loads((ROOT / f"problems/{prob}/submissions/{rid}/submission.toml").read_text(encoding="utf-8"))
        shots.add(int(t["submission"]["quantum"]["shots_per_run"]))
    assert len(shots) == 1, shots
    macro("SIMshots", num(shots.pop()))


def write_macros():
    lines = ["% generated by paper/scripts/make_numbers.py -- do not edit"]
    for k in sorted(MACROS):
        lines.append(f"\\newcommand{{\\{k}}}{{{MACROS[k]}}}")
    lines.append(f"\\newcommand{{\\qvscversion}}{{{VERSION}}}")
    lines.append(f"\\newcommand{{\\conceptdoi}}{{\\href{{https://doi.org/{CONCEPT_DOI}}}{{{CONCEPT_DOI}}}}}")
    lines.append(f"\\newcommand{{\\previousdoi}}{{\\href{{https://doi.org/{PREVIOUS_DOI}}}{{{PREVIOUS_DOI}}}}}")
    if VERSION_DOI:
        lines.append(f"\\newcommand{{\\versiondoi}}{{\\href{{https://doi.org/{VERSION_DOI}}}{{{VERSION_DOI}}}}}")
    else:
        lines.append("\\newcommand{\\versiondoi}{\\textcolor{red}{[DOI of release " + VERSION + ", assigned by Zenodo on publication]}}")
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_budgets():
    """The budgets the text states in words ("10 s per instance on one thread", "one hour per instance")."""
    import tomllib

    def sub(prob, rid):
        t = tomllib.loads((ROOT / f"problems/{prob}/submissions/{rid}/submission.toml").read_text(encoding="utf-8"))
        return t["submission"]
    for prob, rid, limit, threads in [
            ("mis", MIS_ILS, 10, 1),
            ("maxcut", "2026-11-27_sa_qvsc-baselines", 10, 1),
            ("maxcut", "2026-11-27_tabu_qvsc-baselines", 10, 1),
            ("maxcut", "2026-11-27_bm_qvsc-baselines", 10, 1),
            ("maxcut", "2026-11-27_cpsat_qvsc-baselines", 10, 4),
            ("marketsplit", "2026-12-04_solvediophant_qvsc-baselines", 3600, None),
            ("marketsplit", "2026-12-04_schroeppel-shamir-cpu_qvsc-baselines", 3600, None)]:
        t = sub(prob, rid)
        assert t["time_limit_s"] == limit, (rid, t["time_limit_s"])
        if threads is not None:
            assert t.get("environment", {}).get("threads") == threads, (rid, "threads")
    macro("MISILSLimit", sub("mis", MIS_ILS)["time_limit_s"])
    macro("MCSALimit", sub("maxcut", "2026-11-27_sa_qvsc-baselines")["time_limit_s"])


def protocol_numbers():
    from qvsc import protocol, table
    macro("PROTruns", protocol.MIN_RUNS)
    macro("PROTboot", num(table.BOOT_N))
    macro("PROTseed", table.BOOT_SEED)
    macro("PROTlargeN", num(table.BOOT_MAX))
    from qvsc import scaling
    macro("SCminPoints", scaling.MIN_POINTS)
    macro("SCminHits", scaling.MIN_HITS)
    macro("SCunstable", f"{scaling.UNSTABLE * 100:.0f}")
    macro("SCfloorMs", f"{scaling.FLOOR_S * 1000:.0f}")
    macro("SCfloorFactor", scaling.OVERHEAD_FACTOR)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    protocol_numbers()
    check_budgets()
    d_mis, worse = mis()
    if worse:
        print("WARNING: quantum/hybrid rows reaching targets that KaMIS B&R misses:", worse)
    misrows = mis_head_to_head_table(d_mis)
    d_mc, sota = maxcut()
    ks = ksat()
    d_labs = labs()
    ms = marketsplit()
    write_cross_table(misrows, ks, ms)
    write_sim_table()
    write_twins_table(ks[1], ks[2])
    write_sota_table(sota)
    write_scaling_table(d_mis, ks[0], d_labs, ms[4])
    totals()
    write_macros()
    print(f"wrote {len(MACROS)} macros to {OUT / 'numbers.tex'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
