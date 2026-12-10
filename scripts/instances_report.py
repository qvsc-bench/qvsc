"""Write the generated tables of INSTANCES.md: for every family of instances of every track, what it is, why it
is in QvsC, how its target is known, how hard it is in QvsC's own runs, and the indicators of the literature.

    python scripts/instances_report.py           # rewrite the generated blocks of INSTANCES.md
    python scripts/instances_report.py --check   # exit 1 if INSTANCES.md is not what the script would write

Nothing is computed from the instances here. The numbers come from:

* docs/data/<track>.json, key "families" (MIS, Max-Cut, LABS, Market Split): the main-table rows of each
  family, written by the leaderboard with its own summarize() (qvsc/instances.py), so they are the numbers of
  LEADERBOARD.md restricted to the family;
* docs/data/ksat.json, key "tracks" (K-SAT, whose tracks are its families) and problems/ksat/instances/index.csv.gz;
* the published exponents of problems/labs/reference/published_scaling.toml and
  problems/mis/reference/published_scaling.toml.

The text of the families (what they are, why they are here) is in TRACKS below; the rest of INSTANCES.md is
written by hand, outside the blocks <!-- BEGIN generated: <name> --> ... <!-- END generated: <name> -->.
The leaderboards rewrite docs/data on main, and this script runs right after them (validate.yml).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qvsc import table  # noqa: E402

DATA = ROOT / "docs" / "data"
DOC = ROOT / "INSTANCES.md"

# The criteria of selection, by tag (INSTANCES.md, "Why these instances").
CRITERIA = [
    ("same", "Same instances as a quantum experiment",
     "the instances a published quantum or hybrid result was obtained on, so that classical solvers run on exactly "
     "what the device saw"),
    ("ensemble", "Same random ensemble as the quantum literature",
     "the random families on which quantum algorithms are analysed and their parameters published "
     "(3-regular graphs and SK for QAOA, random 3-SAT and 4-SAT near the threshold)"),
    ("native", "Native topology of a device",
     "graphs that a device runs without embedding (King's lattice of neutral atoms, D-Wave Pegasus and Zephyr, "
     "IBM heavy-hex)"),
    ("library", "Standard classical library",
     "the benchmark sets classical solvers are tuned and compared on, with published best values"),
    ("planted", "Planted or hidden solution",
     "a solution built into the instance, so that the target is known without trusting any solver; where the "
     "solution or its seed is also kept secret, the target cannot be fitted to published answers"),
    ("hard", "Hard by construction or by size",
     "instances built to defeat exact solvers, or sizes beyond the reach of today's best methods"),
]

# Per track: data file, size label, and its groups of instances in display order: (key, label, what it is and
# why it is here, criteria tags). A key with a "/" is part of the group before it and is shown indented.
TRACKS = {
    "mis": dict(
        title="Maximum Independent Set (MIS)", short="MIS", readme="problems/mis/README.md",
        sources="problems/mis/instances/SOURCES.md", leaderboard="problems/mis/LEADERBOARD.md",
        size="vertices", groups=[
            ("rydberg-udg", "`rydberg-udg`", "Unit-disk graphs that neutral-atom devices ran in published "
             "experiments (one row per publication below).", ["same", "native"]),
            ("rydberg-udg/ebadi22", "`ebadi22-*`", "Ebadi et al., Science 2022: King's-lattice graphs with 80% of "
             "the sites filled, up to 289 atoms.", ["same", "native"]),
            ("rydberg-udg/qredumis", "`qredumis-*`", "Schuetz et al. 2026 (qReduMIS), QuEra Aquila: graphs of the "
             "same kind.", ["same", "native"]),
            ("rydberg-udg/aquila137", "`aquila137-*`", "Four 137-vertex graphs run on QuEra Aquila by Perseguers "
             "(2025) and Schuetz et al. (2026), three of them from Finžgar et al. (2024); they span the hardness "
             "parameter HP (indicators below).", ["same", "native"]),
            ("rydberg-udg/juelich25", "`juelich25-*`", "Rava et al. 2025: graphs run on QuEra Aquila and Pasqal "
             "Fresnel.", ["same", "native"]),
            ("rydberg-udg/pelofske26", "`pelofske26-*`", "Pelofske 2026: unit-disk graphs run on QuEra Aquila and, "
             "minor-embedded, on D-Wave Advantage2.", ["same", "native"]),
            ("qoblib", "`qoblib`", "The MIS problem of QOBLIB (DIMACS, BHOSLIB, network, Steiner and coding-theory "
             "graphs), the library where quantum and hybrid results are collected.", ["same", "library"]),
            ("evil", "`evil`", "EVIL graphs of Szabó and Zaválnij: copies of small gadgets, built to be very hard "
             "for exact clique search (complemented into MIS). Optimum known by construction.", ["hard"]),
            *[(f"evil/{g}", f"gadget `{g}`", "", ["hard"]) for g in
              ("chv12", "myc5", "myc11", "myc23", "s3m25", "g136", "g150", "g32559", "g32565", "g33896", "g33918",
               "g33920", "g50634")],
            ("codes", "`codes`", "Single-error-correcting code graphs (OEIS A265032), from the quantum benchmark "
             "set of Marino, Buffoni and Zavalnij (2026).", ["library"]),
            ("dimacs-comp", "`dimacs-comp`", "Complements of DIMACS clique graphs, from the same set.", ["library"]),
        ]),
    "maxcut": dict(
        title="Max-Cut", short="Max-Cut", readme="problems/maxcut/README.md", sources="problems/maxcut/instances/SOURCES.md",
        leaderboard="problems/maxcut/LEADERBOARD.md", size="vertices", groups=[
            ("gset", "`gset`", "G-set (Helmberg and Ye): the reference set of Max-Cut heuristics, best values from "
             "the papers.", ["library"]),
            ("biqmac", "`biqmac`", "Max-Cut part of the Biq Mac library (Wiegele 2007). The library lists optimal "
             "values: QvsC uses them as targets but does not count them as proven.", ["library"]),
            ("mqlib", "`mqlib`", "The other Max-Cut instances of the MQLib standard library: DIMACS tori and 3D "
             "spin glasses.", ["library"]),
            ("pegasus", "`pegasus`", "D-Wave Pegasus graphs up to the Advantage size, random ±1 weights.",
             ["native"]),
            ("zephyr", "`zephyr`", "D-Wave Zephyr graphs up to the Advantage2 size, random ±1 weights.", ["native"]),
            ("heavyhex", "`heavyhex`", "IBM heavy-hex coupling maps, random ±1 weights. Planar, so Max-Cut on "
             "them is solvable in polynomial time: here because IBM hardware runs them natively, not because they "
             "are hard.", ["native"]),
            ("reg3", "`reg3`", "Random 3-regular graphs, unit weights: the family of the published fixed QAOA "
             "angles.", ["ensemble"]),
            ("sk", "`sk`", "Sherrington–Kirkpatrick: complete graphs, random ±1 weights; stops at 2,000 vertices "
             "because the number of edges grows as n².", ["ensemble"]),
            ("planted", "`planted`", "Frustrated loops on hardware graphs (Hen et al. 2015) and integer Wishart "
             "instances on complete graphs (after Hamze et al. 2020): the optimum is known by construction and "
             "the seeds are secret.", ["planted", "native"]),
        ]),
    "ksat": dict(
        title="K-SAT", short="K-SAT", readme="problems/ksat/README.md", sources="problems/ksat/instances/SOURCES.md",
        leaderboard="problems/ksat/LEADERBOARD.md", size="variables", groups=[
            ("3sat", "RandCSPBench 3-SAT", "The test set of the RandCSPBench paper (Skenderi et al. 2026): "
             "random 3-SAT across the satisfiability threshold. No QvsC run: the rows are those of the paper.",
             ["ensemble", "library"]),
            ("3sat-ood", "RandCSPBench 3-SAT (out of distribution)", "The same, at larger N.",
             ["ensemble", "library"]),
            ("4sat", "RandCSPBench 4-SAT", "Random 4-SAT across its threshold, test set of the same paper.",
             ["ensemble", "library"]),
            ("4sat-ood", "RandCSPBench 4-SAT (out of distribution)", "The same, at larger N.",
             ["ensemble", "library"]),
            ("qaoa-hardware", "Pelofske et al. 2023", "The random MAX 3-SAT instances on which Pelofske et al. ran "
             "high-depth QAOA on IonQ and Quantinuum devices (one per N, clause density 4).", ["same"]),
            ("satlib-uf20", "SATLIB uf20-91", "The classical small random 3-SAT set (all satisfiable), also used "
             "in HamLib.", ["library"]),
        ]),
    "labs": dict(
        title="LABS (low-autocorrelation binary sequences)", short="LABS", readme="problems/labs/README.md",
        sources="problems/labs/instances/SOURCES.md", leaderboard="problems/labs/LEADERBOARD.md",
        size="length N", groups=[
            ("labs/optimum-known", "`labs` (optimum known)", "One instance per length; the lengths whose optimum "
             "is proven (Packebusch and Mertens 2016). Most published quantum LABS results are at these lengths.",
             ["same", "library"]),
            ("labs/open", "`labs` (open)", "Lengths beyond the proven optima: the target is the best published "
             "sequence.", ["library", "hard"]),
            ("labs-skew", "`labs-skew`", "Skew-symmetric sequences (odd N only): about half the free bits, so "
             "solvers reach larger N; the target is the best sequence among them.", ["library"]),
        ]),
    "marketsplit": dict(
        title="Market Split", short="Market Split", readme="problems/marketsplit/README.md",
        sources="problems/marketsplit/instances/SOURCES.md", leaderboard="problems/marketsplit/LEADERBOARD.md",
        size="rows m", groups=[
            ("qoblib/random", "QOBLIB random (m ≤ 7)", "Cornuéjols–Dawande instances of QOBLIB problem 01, "
             "n = 10(m − 1) columns; the library has quantum and hybrid submissions on them.",
             ["same", "library"]),
            ("qoblib/planted", "QOBLIB planted (m ≥ 8)", "Instances generated around a planted 0/1 vector, "
             "published with the instances.", ["same", "library", "planted", "hard"]),
            ("hidden", "hidden", "Generated by QvsC with the QOBLIB generator from a secret seed; only the hash "
             "of each planted solution is published.", ["planted", "hard"]),
        ]),
}

# K-SAT: status of index.csv.gz, in words; thresholds quoted by the RandCSPBench paper (problems/ksat/README.md).
KSAT_STATUS = {"optimum-proven": "optimum proved by exhaustive search (QvsC run)",
               "sat-verified": "satisfiable: solution verified by QvsC",
               "sat-reported": "satisfiable: solution reported by the paper", "open": "satisfiability not proven"}
KSAT_THRESHOLDS = {3: dict(alpha_d=3.86, alpha_c=3.86, alpha_s=4.267), 4: dict(alpha_d=9.38, alpha_c=9.547, alpha_s=9.931)}
KSAT_EXACT = "Exhaustive search"   # the QvsC exact solver of K-SAT (enumerates all 2^N assignments)


# ------------------------------------------------------------------------------------------------ formatting

def num(x: int) -> str:
    return f"{x:,}"


def seconds(t, resolution=None) -> str:
    """A time in seconds as in LEADERBOARD.md (0 = below the timer resolution), without exponent notation."""
    if t is None:
        return "–"
    if t == 0:
        return table.fmt_time(t, resolution) + " s"
    if t >= 100:
        return f"{t:,.0f} s"
    digits = max(0, 2 - math.floor(math.log10(t)))
    return f"{t:.{digits}f}".rstrip("0").rstrip(".") + " s"


def frac(a: int, b: int) -> str:
    return f"{num(a)}/{num(b)}"


def short(method: str) -> str:
    """Method name without a final parenthesis (e.g. "(exact)"), for the solvers of the proof column."""
    return re.sub(r" \([^()]*\)$", "", method)


def label(track: str, key: str) -> str:
    for k, lab, *_ in TRACKS[track]["groups"]:
        if k == key:
            return ("↳ " if "/" in k and any(g[0] == k.split("/")[0] for g in TRACKS[track]["groups"]) else "") + lab
    return key


def status_cell(status: dict) -> str:
    return "; ".join(f"{num(v)} {k}" for k, v in sorted(status.items(), key=lambda kv: -kv[1]))


def size_cell(size: list) -> str:
    lo, hi = size
    return num(lo) if lo == hi else f"{num(lo)} – {num(hi)}"


def classical_cell(r: dict | None) -> str:
    if not r:
        return "no QvsC run"
    t = seconds(r["tts"], r.get("time_resolution")) if r["hits"] else "–"
    return f"{r['method']}: {frac(r['hits'], r['with_target'])} · {t}"


def reported_cell(r: dict | None) -> str:
    if not r:
        return "–"
    return f"{r['method']}: {frac(r['hits'], r['with_target'])}, *{r['source']}*"


def proof_cell(p: dict | None, n: int, note: str = "") -> str:
    """Instances proved / instances; median and largest time of the fastest proof; then each exact solver."""
    if p is None:
        return note or "–"
    if not p["proved"]:
        return f"0/{num(n)}"
    out = f"{frac(p['proved'], n)}: median {seconds(p['median'])}"
    if p.get("max") is not None:
        out += f", max {seconds(p['max'])}"
    solvers = p.get("solvers") or {}
    if len(solvers) > 1:
        out += "; " + "; ".join(f"{short(m)} {num(v['proved'])}, max {seconds(v['max'])}" for m, v in solvers.items())
    elif solvers:
        out += f" ({short(next(iter(solvers)))})"
    return out


def quantum_cell(rows: list[dict]) -> str:
    """Rows on hardware (quantum, hybrid) and simulated rows: how many, and the one with most instances at target."""
    if not rows:
        return "none"
    parts = []
    for kind, pick in (("quantum hardware", lambda r: r["paradigm_label"] == "quantum"),
                       ("hybrid", lambda r: r["paradigm_label"] == "hybrid"),
                       ("simulated", lambda r: r["paradigm_label"].endswith("(simulator)"))):
        rs = [r for r in rows if pick(r)]
        if rs:
            b = max(rs, key=lambda r: (r["hits"], -r["attempted"]))
            parts.append(f"{len(rs)} {kind}, best {frac(b['hits'], b['attempted'])}")
    return "; ".join(parts)


def tags_cell(tags: list[str]) -> str:
    return ", ".join(f"`{t}`" for t in tags)


def alpha(x: float) -> str:
    """A clause density with at least one decimal (3.0, 4.267)."""
    s = f"{x:.3f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


# ------------------------------------------------------------------------------------------------ data

def load(track: str) -> dict:
    return json.loads((DATA / f"{track}.json").read_text(encoding="utf-8"))


def ksat_groups() -> dict[str, dict]:
    """K-SAT: every track is one family; the summary is built from the track rows of ksat.json and the index."""
    from qvsc.ksat.registry import load_index
    data, idx = load("ksat"), load_index()
    out = {}
    for t, rows in data["tracks"].items():
        names = [r for r in idx.values() if t in r["tracks"]]
        ns, alphas = [r["n"] for r in names], [r["alpha"] for r in names]
        measured = [r for r in rows if r["paradigm"] == "classical" and r["measured"]]
        exact = next((r for r in measured if r["method"].startswith(KSAT_EXACT)), None)
        # exhaustive search proves the optimum of every instance it completes; ksat.json has the median total time
        proof = None if exact is None else dict(
            proved=exact["hits"], median=(exact.get("timing") or {}).get("total"), max=None,
            solvers={exact["method"]: dict(proved=exact["hits"])})
        out[t] = dict(instances=len(names), size=[min(ns), max(ns)], alpha=[min(alphas), max(alphas)],
                      k=sorted({r["k"] for r in names}),
                      status=dict(Counter(KSAT_STATUS.get(r["status"], r["status"]) for r in names)),
                      classical=next(iter(measured), None),
                      reported=next((r for r in rows if r["paradigm"] == "classical" and not r["measured"]), None),
                      classical_rows=len(measured), classical_all=sum(r["hits"] == r["with_target"] for r in measured),
                      quantum=[r for r in rows if r["paradigm"] in ("quantum", "hybrid")], proof=proof,
                      above_threshold=sum(r["alpha"] >= KSAT_THRESHOLDS[r["k"]]["alpha_s"] for r in names))
    return out


def groups(track: str) -> dict[str, dict]:
    return ksat_groups() if track == "ksat" else load(track)["families"]


# ------------------------------------------------------------------------------------------------ tables

def what_table(track: str, fam: dict) -> list[str]:
    cfg = TRACKS[track]
    L = [f"| Family | Instances | Size ({cfg['size']}) | Target known as | What it is, why it is here | Criteria |",
         "|:--|--:|--:|:--|:--|:--|"]
    for key, _, why, tags in cfg["groups"]:
        g = fam.get(key)
        if g is None:
            continue
        size = size_cell(g["size"])
        if track == "ksat":
            lo, hi = g["alpha"]
            size += f"; α = {alpha(lo)}" + (f" – {alpha(hi)}" if hi != lo else "")
        if track == "marketsplit":
            size += f" (n = {num(10 * (g['size'][0] - 1))} – {num(10 * (g['size'][1] - 1))})"
        L.append(f"| {label(track, key)} | {num(g['instances'])} | {size} | {status_cell(g['status'])} | {why} | "
                 f"{tags_cell(tags)} |")
    return L


PROOF_NOTE = {
    "labs": "no QvsC exact solver: the optima are those of the literature",
    "marketsplit": "not applicable: a solution of A x = b is its own proof",
}


def hard_table(track: str, fam: dict) -> list[str]:
    L = ["| Family | Best classical run of QvsC: at target · median time to target | QvsC classical rows at every "
         "target | Optimum proved by a QvsC exact run: instances, time | Best published classical row: at target | "
         "Quantum and hybrid rows: at target / attempted |",
         "|:--|:--|--:|:--|:--|:--|"]
    for key, *_ in TRACKS[track]["groups"]:
        g = fam.get(key)
        if g is None:
            continue
        rows = f"{g['classical_all']} of {g['classical_rows']}" if g["classical_rows"] else "–"
        L.append(f"| {label(track, key)} | {classical_cell(g['classical'])} | {rows} | "
                 f"{proof_cell(g['proof'], g['instances'], PROOF_NOTE.get(track, ''))} | {reported_cell(g['reported'])} | "
                 f"{quantum_cell(g['quantum'])} |")
    return L


def ksat_indicators(fam: dict) -> list[str]:
    L = ["| Family | K | α range | Thresholds quoted by RandCSPBench | Instances with α ≥ α_s | Instances with a known target |",
         "|:--|--:|:--|:--|--:|--:|"]
    for key, *_ in TRACKS["ksat"]["groups"]:
        g = fam[key]
        k = g["k"][0]
        th = KSAT_THRESHOLDS[k]
        ths = (f"α_d = α_c = {alpha(th['alpha_d'])}" if th["alpha_d"] == th["alpha_c"]
               else f"α_d = {alpha(th['alpha_d'])}, α_c = {alpha(th['alpha_c'])}") + f", α_s = {alpha(th['alpha_s'])}"
        known = sum(v for s, v in g["status"].items() if s != KSAT_STATUS["open"])
        lo, hi = g["alpha"]
        L.append(f"| {label('ksat', key)} | {k} | {alpha(lo)}" + (f" – {alpha(hi)}" if hi != lo else "") + f" | {ths} | "
                 f"{num(g['above_threshold'])} ({100 * g['above_threshold'] / g['instances']:.0f}%) | "
                 f"{num(known)} ({100 * known / g['instances']:.0f}%) |")
    return L


def marketsplit_indicators() -> list[str]:
    idx = load("marketsplit")["instances"]
    by_m: dict[int, list[dict]] = {}
    for r in idx.values():
        by_m.setdefault(r["m"], []).append(r)
    L = ["| m | n = 10(m − 1) | D | QOBLIB: solution found by solvers | QOBLIB: planted only | hidden |",
         "|--:|--:|:--|--:|--:|--:|"]
    for m in sorted(by_m):
        rs = by_m[m]
        q = [r for r in rs if r["family"] == "qoblib"]
        L.append(f"| {m} | {10 * (m - 1)} | {', '.join(str(d) for d in sorted({r['D'] for r in rs}))} | "
                 f"{sum(r.get('blind') == 'yes' for r in q)} | {sum(r.get('blind') == 'no' for r in q)} | "
                 f"{sum(r['family'] == 'hidden' for r in rs)} |")
    return L


def published_classical(entries: dict, b_key: str) -> list[str]:
    L = ["| Method | b (cost ∝ bᴺ) | Unit | Lengths | Source |", "|:--|--:|:--|:--|:--|"]
    for e in entries.values():
        if e["paradigm"] != "classical":
            continue
        b = e[b_key]
        d = e.get("decimals")
        b = f"{b:.{d}f}" if d else f"{b:g}"
        unit = e.get("unit") or ("energy evaluations" if b_key == "b_evals" else "")
        L.append(f"| {e['method']} | {b} | {unit} | {e['lengths']} | [{e['where']}]({e['link']}) |")
    return L


def mis_indicators() -> list[str]:
    from qvsc.mis import curves as mis_curves
    idx = load("mis")["instances"]
    L = ["Hardness parameter of Ebadi et al. (2022), HP = D_(|MIS|−1) / (|MIS| · D_|MIS|), with D_k the number "
         "of independent sets of size k. "
         "It is given only where a publication gives it for a graph of QvsC: the four `aquila137` graphs carry it "
         "in their names in the qReduMIS repository, and Perseguers (2025, Introduction) gives HP ≈ 1.4, 14, 126 "
         "and 1435 for them. Ebadi et al. plot it for their graphs, but those values are not transcribed here, "
         "and QvsC does not compute it.",
         "",
         "| Graph | Vertices | MIS size | HP in the name |", "|:--|--:|--:|--:|"]
    hp = []
    for name, r in idx.items():
        m = re.fullmatch(r"aquila137-hp([0-9.]+)", name)
        if m:
            hp.append((float(m.group(1)), name, r))
    for v, name, r in sorted(hp):
        L.append(f"| `{name}` | {r['n']} | {r['best_known']} | {m_fmt(v)} |")
    L += ["", "Exponents published for classical solvers on the same kind of graphs (King's lattice, 80% filling), "
          "reported, not re-run:", ""]
    L += published_classical(mis_curves.load_published()[0], "b")
    return L


def m_fmt(v: float) -> str:
    return f"{v:,.3f}".rstrip("0").rstrip(".") if v < 100 else f"{v:,.0f}"


def labs_indicators() -> list[str]:
    from qvsc.labs.leaderboard import load_published_scaling
    pub = load_published_scaling()[0]
    return (["Exponents published for classical LABS solvers, reported, not re-run (QvsC's own fits: "
             "[LEADERBOARD.md](problems/labs/LEADERBOARD.md), \"Scaling of the cost to target\"). The number of "
             "optimal sequences per length, another indicator of the literature, is not transcribed in QvsC.", ""]
            + published_classical(pub, "b_evals"))


INDICATORS = {"mis": mis_indicators, "ksat": lambda: ksat_indicators(ksat_groups()),
              "labs": labs_indicators, "marketsplit": marketsplit_indicators}


def track_block(track: str) -> list[str]:
    fam = groups(track)
    L = ["#### What is in it", ""] + what_table(track, fam) + ["", "#### How hard it is", ""] + hard_table(track, fam)
    if track in INDICATORS:
        L += ["", "#### Indicators from the literature", ""] + INDICATORS[track]()
    return L


def criteria_block() -> list[str]:
    L = ["| Tag | Criterion | What it means | Families |", "|:--|:--|:--|:--|"]
    for tag, name, what in CRITERIA:
        fams = []
        for cfg in TRACKS.values():
            labs = [lab for key, lab, _, tags in cfg["groups"]
                    if tag in tags and not ("/" in key and any(g[0] == key.split("/")[0] for g in cfg["groups"]))]
            if labs:
                fams.append(f"{cfg['short']}: {', '.join(labs)}")
        L.append(f"| `{tag}` | {name} | {what} | {'; '.join(fams)} |")
    return L


def blocks() -> dict[str, list[str]]:
    out = {"criteria": criteria_block()}
    for t in TRACKS:
        out[t] = track_block(t)
    return out


# ------------------------------------------------------------------------------------------------ document

BEGIN, END = "<!-- BEGIN generated: {} -->", "<!-- END generated: {} -->"


def render(text: str, content: dict[str, list[str]]) -> str:
    """Replace the body of every generated block of text; a block in content but not in text is an error."""
    for name, lines in content.items():
        b, e = BEGIN.format(name), END.format(name)
        i, j = text.find(b), text.find(e)
        if i < 0 or j < i:
            raise SystemExit(f"INSTANCES.md has no block '{name}' ({b} ... {e})")
        text = text[:i + len(b)] + "\n" + "\n".join(lines) + "\n" + text[j:]
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="exit 1 if INSTANCES.md is not up to date")
    a = ap.parse_args(argv)
    old = DOC.read_text(encoding="utf-8")
    new = render(old, blocks())
    if a.check:
        if new != old:
            print("INSTANCES.md is not up to date: run python scripts/instances_report.py")
            return 1
        print("INSTANCES.md is up to date")
        return 0
    DOC.write_text(new, encoding="utf-8")
    print("wrote INSTANCES.md" if new != old else "INSTANCES.md unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
