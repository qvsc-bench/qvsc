"""Validate every K-SAT submission and build the static leaderboard.

    python -m qvsc.ksat.leaderboard --check [--instances data/ksat]   # CI on pull requests: validate only
    python -m qvsc.ksat.leaderboard [--instances data/ksat]           # also write LEADERBOARD.md + docs/data/ksat.json

Two kinds of rows:

* **Reported (paper)**: the per-instance results of Skenderi et al. (2026), imported from
  RandCSPBench into problems/ksat/reference/. The paper did not publish assignments, so QvsC
  cannot check them; they are shown as reported.
* **Verified (QvsC)**: submissions in problems/ksat/submissions/<YYYY-MM-DD>_<method>_<team>/ with
  submission.toml and assignments in solutions.txt.gz (one line "<instance> <bit string>", or
  "<instance> <run> <bit string>" for several runs per instance) and/or solutions/<instance>.sol. The
  number of unsatisfied clauses is always recomputed here from the assignment and the CNF file
  (downloaded with `python -m qvsc.ksat.fetch`); with several runs the best one counts (best of R, METRICS.md)
  and the others feed the robustness table. Optional results.csv (instance,time_to_solution_s,total_time_s,
  plus run for several runs) gives the self-reported times.

Metrics, per track (definitions of the paper, Sec. 2.3)
    solved             instances where the assignment satisfies every clause
    score S            solved / known satisfiable, in % ; an instance is known satisfiable if at least
                       one algorithm of the paper or one verified QvsC submission solved it
    residual energy    mean of (unsatisfied clauses / M) over the attempted instances the method did not solve
    time to solution   median over the solved instances of the run time to the first satisfying assignment
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import statistics
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import protocol, table
from . import curves as ksat_curves
from .cnf import parse_assignment, read_cnf
from .registry import (INDEX, PROBLEM_DIR, REFERENCE_DIR, ROOT, TRACKS, instance_file, load_index,
                       refresh_status, save_index, target_known, target_unsat)
from .verify import unsat_clauses

PARADIGMS = protocol.PARADIGMS
DEFAULT_INSTANCES = ROOT / "data" / "ksat"


@dataclass
class Entry:
    id: str
    meta: dict
    verified: bool
    source: str = ""
    unsat: dict[str, int] = field(default_factory=dict)       # instance -> unsatisfied clauses
    tts: dict[str, float] = field(default_factory=dict)       # instance -> time to solution (s)
    runs: dict[str, list] = field(default_factory=dict)       # instance -> [(solved, time)] of every run (R > 1)
    total: dict[str, float] = field(default_factory=dict)     # instance -> total run time (s)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- reference results of the paper

def load_reference(idx: dict) -> list[Entry]:
    meta_path = REFERENCE_DIR / "randcspbench" / "algorithms.toml"
    if not meta_path.exists():
        return []
    algos = tomllib.loads(meta_path.read_text(encoding="utf-8"))["algorithms"]
    out = []
    for key, m in algos.items():
        e = Entry(f"paper:{key}", {**m, "paradigm": "classical", "authors": ["Skenderi et al. 2026"],
                                    "hardware": "AMD Threadripper PRO 5975WX (paper, Table 3)",
                                    "time_limit_s": m.get("budget", ""),
                                    "runs_label": "best reported"}, verified=False,
                  source="reported (paper)")
        for k in (3, 4):
            p = REFERENCE_DIR / "randcspbench" / f"{k}SAT_{key}.csv.gz"
            if not p.exists():
                continue
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if r["name"] in idx:
                        e.unsat[r["name"]] = int(r["unsat"])
                        if r["time_s"] and int(r["unsat"]) == 0:
                            e.tts[r["name"]] = float(r["time_s"])
        out.append(e)
    return out


def load_pelofske(idx: dict) -> list[Entry]:
    """QAOA runs of Pelofske et al. (2023): best measured assignment per device and instance.

    The unsatisfied clauses are recomputed by QvsC from the published measurement bit strings
    (problems/ksat/scripts/import_extra.py), so these rows are checked, but that the bit strings
    came from the devices is the authors' statement."""
    p = REFERENCE_DIR / "pelofske2023" / "devices.csv.gz"
    if not p.exists():
        return []
    by_dev: dict[str, Entry] = {}
    with gzip.open(p, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["name"] not in idx:
                continue
            dev = r["device"]
            if dev not in by_dev:
                by_dev[dev] = Entry(f"pelofske2023:{dev}", {
                    "method": f"QAOA on {dev}", "kind": "QAOA (hardware)", "paradigm": "quantum",
                    "authors": ["Pelofske, Bärtschi, Golden & Eidenbenz 2023"], "hardware": dev,
                    "time_limit_s": "best of all measured shots, all depths p",
                    "runs_label": "best of all shots"}, verified=False,
                    source="published samples, rechecked")
            by_dev[dev].unsat[r["name"]] = int(r["unsat"])
    out = list(by_dev.values())
    qp, err = protocol.load_quantum_protocol(REFERENCE_DIR / "quantum_protocol.toml")
    err += protocol.match_quantum_protocol(qp, {"pelofske2023/" + e.meta["hardware"]: e for e in out})
    if err:
        raise SystemExit("problems/ksat/reference/quantum_protocol.toml: " + "; ".join(err))
    for e in out:
        e.meta = protocol.attach_quantum_protocol(e.meta, qp.get("pelofske2023/" + e.meta["hardware"]))
    return out


# ---------------------------------------------------------------- submissions

def read_bulk(path: Path):
    """(instance, run or None, bit string) of every line of solutions.txt.gz."""
    with gzip.open(path, "rt", encoding="ascii") as fh:
        for ln, line in enumerate(fh, 1):
            s = line.split("#", 1)[0].split()
            if not s:
                continue
            if len(s) == 2:
                yield s[0], None, s[1]
            elif len(s) == 3 and s[1].isdigit() and int(s[1]) >= 1:
                yield s[0], int(s[1]), s[2]
            else:
                raise ValueError(f"{path.name}:{ln}: expected '<instance> <bit string>' or "
                                 "'<instance> <run> <bit string>' (run = 1, 2, ...)")


def load_submission(folder: Path, idx: dict, instances: Path, cache: dict) -> Entry:
    e = Entry(folder.name, {}, verified=True)
    tp = folder / "submission.toml"
    if not tp.exists():
        e.errors.append("missing submission.toml")
        return e
    try:
        e.meta = tomllib.loads(tp.read_text(encoding="utf-8")).get("submission", {})
    except tomllib.TOMLDecodeError as err:
        e.errors.append(f"submission.toml: {err}")
        return e
    err, warn = protocol.check_meta(e.meta, folder)
    e.errors += err
    e.warnings += warn
    e.source = protocol.source(e.meta)
    items: list[tuple[str, int | None, str]] = []
    if (folder / "solutions.txt.gz").exists():
        try:
            items += list(read_bulk(folder / "solutions.txt.gz"))
        except (ValueError, OSError) as err:
            e.errors.append(str(err))
    for p in sorted((folder / "solutions").glob("*.sol")):
        items.append((p.stem, None, p.read_text(encoding="ascii")))
    if not items:
        e.errors.append("no assignments (solutions.txt.gz or solutions/*.sol)")
    per_run: dict[str, dict[int | None, int]] = {}
    for name, run, text in items:
        if name not in idx:
            e.errors.append(f"unknown instance '{name}'")
            continue
        seen = per_run.setdefault(name, {})
        if run in seen or (seen and (run is None) != (None in seen)):
            e.errors.append(f"{name}: assignment given twice, or runs mixed with a single assignment")
            continue
        if name not in cache:
            cache[name] = read_cnf(instance_file(instances, idx[name]))
        f = cache[name]
        try:
            seen[run] = unsat_clauses(f, parse_assignment(text, f.n))
        except ValueError as err:
            e.errors.append(f"{name}: {err}")
    times: dict[tuple[str, int | None], dict] = {}
    res = folder / "results.csv"
    if res.exists():
        for r in csv.DictReader(open(res, encoding="utf-8")):
            run = int(r["run"]) if (r.get("run") or "").strip() else None
            times[(r.get("instance"), run)] = r
    R = e.meta.get("runs_per_instance")
    for name, by_run in per_run.items():
        if not by_run:
            continue
        tgt = target_unsat(idx[name])

        def t_of(run, col):
            v = times.get((name, run), {}).get(col)
            return float(v) if v not in (None, "") else None
        best = min(by_run, key=lambda k: (by_run[k], t_of(k, "time_to_solution_s") or 0.0))
        e.unsat[name] = by_run[best]
        if e.unsat[name] <= tgt and (t := t_of(best, "time_to_solution_s")) is not None:
            e.tts[name] = t
        if (t := t_of(best, "total_time_s")) is not None:
            e.total[name] = t
        if None not in by_run:
            e.runs[name] = [(u <= tgt, t_of(k, "time_to_solution_s") if u <= tgt else None)
                            for k, u in sorted(by_run.items())]
            if isinstance(R, int) and len(by_run) > R:
                e.errors.append(f"{name}: {len(by_run)} runs, runs_per_instance = {R}")
    return e


def update_records(subs: list[Entry], idx: dict) -> list[str]:
    changes = []
    for s in sorted(subs, key=lambda s: (str(s.meta.get("date")), s.id)):
        for name, u in s.unsat.items():
            r = idx[name]
            if r["optimum_unsat"] is not None and u < r["optimum_unsat"]:
                raise SystemExit(f"{s.id}: {name} has {u} unsatisfied clauses, below the proven optimum "
                                 f"{r['optimum_unsat']}: the index is wrong, please report it")
            if u <= target_unsat(r) and not r["sat_source"]:
                r["sat_source"] = s.id
                if not r["paper_solved"] and r["optimum_unsat"] is None:
                    changes.append(f"{name}: first satisfying assignment ({s.id})")
    for r in idx.values():
        refresh_status(r)
    return changes


# ---------------------------------------------------------------- metrics

def track_names(idx: dict, track: str) -> list[str]:
    return [n for n, r in idx.items() if track in r["tracks"]]


def known_sat(idx: dict) -> set[str]:
    return {n for n, r in idx.items() if target_known(r)}


def summarize(entries: list[Entry], idx: dict, track: str, ks: set[str], by_n: bool = False):
    """Main table of a track (definitions in qvsc/table.py): target = proven optimum, else 0 unsatisfied
    clauses on instances known to be satisfiable; gap scale = M. The K-SAT-specific metrics of the
    paper (score S, residual energy, score by N) are kept in the row and shown by specific()."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    with_target = sum(n in ks for n in names)
    rows = []
    for e in entries:
        att = [n for n in names if n in e.unsat]
        if not att:
            continue
        solved = [n for n in att if e.unsat[n] <= target_unsat(idx[n])]
        known = [n for n in att if n in ks]
        unsolved = [n for n in att if e.unsat[n] > target_unsat(idx[n])]
        gaps = [max(0, e.unsat[n] - target_unsat(idx[n])) / idx[n]["m"] for n in known]
        times = [e.tts[n] for n in solved if n in e.tts]
        extra = dict(kind=e.meta.get("kind", ""), in_table1=e.meta.get("in_table1"),
                     solved=len(solved), known_sat=len(known),
                     score=100 * len(solved) / len(known) if known else None,
                     residual=(statistics.fmean(e.unsat[n] / idx[n]["m"] for n in unsolved) if unsolved else None))
        if by_n:
            extra["by_n"] = {}
            for N in sorted({idx[n]["n"] for n in att}):
                kn = [n for n in known if idx[n]["n"] == N]
                sv = [n for n in solved if idx[n]["n"] == N]
                extra["by_n"][N] = 100 * len(sv) / len(kn) if kn else None
        runs = {n: e.runs[n] for n in att if n in e.runs}
        rows.append(table.row(id=e.id, meta=e.meta, attempted=att, total=len(names), with_target=with_target,
                              hit=solved, gaps=gaps, times=times, source=e.source or "verified",
                              verified=e.verified, runs=runs or None,
                              runs_label=e.meta.get("runs_label") or protocol.runs_label(
                                  e.meta, [len(v) for v in runs.values()] or [1]),
                              timing={"total": [t for n in att if (t := e.total.get(n)) is not None]}, **extra))
    return table.rank(rows)


def specific(rows: list[dict], entries=(), names=()) -> list[dict]:
    """K-SAT-specific table of a track: the metrics of Skenderi et al. (2026), Sec. 2.3, then the
    tables common to every problem (robustness, time breakdown, simulated rows, protocol of the quantum
    rows). names: the instances of the track (for the simulated rows)."""
    if not rows:
        return []
    common = table.common_specific(rows) + table.simulator_specific(rows, names, PROBLEM_DIR / "submissions") + \
        protocol.quantum_protocol_table(
        (e.meta.get("method", e.id), e.meta) for e in entries if any(r["id"] == e.id for r in rows))
    Ns = sorted({N for r in rows for N in r.get("by_n", {})})
    return [{"title": "Specific to K-SAT (metrics of the RandCSPBench paper)",
             "note": "Score S = solved / known satisfiable among the attempted instances; residual energy = mean "
                     "unsatisfied clauses / M over the attempted instances the method did not solve; then the "
                     "score S (%) by number of variables N.",
             "head": ["Method", "Kind", "Score S", "Residual energy"] + [f"N={N}" for N in Ns],
             "align": [":--", ":--"] + ["--:"] * (2 + len(Ns)),
             "rows": [[r["method"], r["kind"] or r.get("paradigm_label", r["paradigm"]), f"{_f(r['score'], '.2f')}%",
                       _f(r["residual"], ".4f")] + [_f(r.get("by_n", {}).get(N), ".1f") for N in Ns]
                      for r in rows]}] + common


def _f(x, fmt):
    return "–" if x is None else format(x, fmt)


def write_markdown(entries, idx, ks, path: Path, curves: list[dict] | None = None):
    L = ["# QvsC leaderboard: K-SAT", "",
         "> Auto-generated by `python -m qvsc.ksat.leaderboard`: do not edit by hand.",
         "> Instances and reference results: RandCSPBench, Skenderi et al. (2026),",
         "> [arXiv:2602.18419](https://arxiv.org/abs/2602.18419). **Target** of an instance = its proven optimum",
         "> (unsatisfied clauses) if known, else 0 unsatisfied clauses; it is known when the optimum is proven or",
         "> any algorithm of the paper or any verified submission satisfied the formula. Gap of an instance =",
         "> (unsatisfied clauses − target) / M. *Reported* rows come from the paper (no assignments published);",
         "> *verified* rows are recomputed by QvsC from the submitted assignments.",
         ">", *table.LEGEND,
         ">",
         "> Below each main table, specific to K-SAT (definitions of the paper): **score S** = solved / known",
         "> satisfiable among the attempted instances, **residual energy** = mean unsatisfied clauses / M over the",
         "> instances the method did not solve, and the score S by number of variables N.",
         "> How to read these numbers: [README.md](README.md#how-the-leaderboard-works).", ""]
    for track, title in TRACKS:
        rows = summarize(entries, idx, track, ks, by_n=True)
        if not rows:
            continue
        names = [n for n, r in idx.items() if track in r["tracks"]]
        nk = sum(n in ks for n in names)
        has_opt = any(idx[n]["optimum_unsat"] is not None for n in names)
        what = "with a proven optimum or a known satisfying assignment" if has_opt else "known satisfiable"
        L += [f"## {title}", "", f"{len(names)} instances, {nk} {what}.", ""]
        L += table.markdown(rows, lambda r: f"[{r['id']}](submissions/{r['id']})" if r["verified"]
                            else "Pelofske et al." if r["id"].startswith("pelofske") else "RandCSPBench") + [""]
        for spec in specific(rows, entries, track_names(idx, track)) + (pelofske_vs_ideal() if track == "qaoa-hardware" else []):
            L += table.specific_markdown(spec) + [""]
    L += ksat_curves.markdown(ksat_curves.curves() if curves is None else curves) + [""]
    L += pelofske_detail(idx)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def pelofske_detail(idx: dict) -> list[str]:
    """Shots that reached the optimum on each device, against uniform random guessing."""
    dev_p = REFERENCE_DIR / "pelofske2023" / "devices.csv.gz"
    inst_p = REFERENCE_DIR / "pelofske2023" / "instances.csv"
    if not (dev_p.exists() and inst_p.exists()):
        return []
    inst = {r["name"]: r for r in csv.DictReader(open(inst_p, encoding="utf-8"))}
    with gzip.open(dev_p, "rt", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    devices = sorted({r["device"] for r in rows})
    cell = {(r["device"], r["name"]): r for r in rows}
    L = ["## QAOA hardware runs in detail (Pelofske et al. 2023)", "",
         "For each instance and device: shots that reached the optimum / all shots, pooled over every published",
         "run (all QAOA depths p). **Random** is the probability that one uniformly random assignment is optimal",
         "(optimal assignments / 2ⁿ, counted by exhaustive search). A device beats random guessing on an",
         "instance when its fraction of optimal shots is above that probability.", "",
         "| Instance | n | m | Optimum (unsat) | Random | " + " | ".join(devices) + " |",
         "|:--|--:|--:|--:|--:|" + "--:|" * len(devices)]
    for name in sorted(inst, key=lambda n: int(inst[n]["n"])):
        r = inst[name]
        n = int(r["n"])
        pr = int(r["optimal_assignments"]) / 2 ** n
        cells = []
        for d in devices:
            c = cell.get((d, name))
            if c is None:
                cells.append("")
                continue
            o, s = int(c["optimal_shots"]), int(c["shots"])
            cells.append(f"{o}/{s} ({o / s:.2g})" if o else f"0/{s}")
        L.append(f"| {name} | {n} | {r['m']} | {r['optimum_unsat']} | {pr:.2g} | " + " | ".join(cells) + " |")
    L.append("")
    return L


def pelofske_vs_ideal() -> list[dict]:
    """Specific tables of the QAOA hardware track: each published hardware run of Pelofske et al. (2023)
    against the noiseless simulation of the same circuit (reference/pelofske2023/runs.csv.gz and ideal.csv,
    written by problems/ksat/scripts/import_pelofske_ideal.py). Per device and depth p, means over the
    instances run at that depth (each instance counts once; its files are pooled shot by shot)."""
    base = REFERENCE_DIR / "pelofske2023"
    if not ((base / "runs.csv.gz").exists() and (base / "ideal.csv").exists() and (base / "instances.csv").exists()):
        return []
    inst = {r["name"]: r for r in csv.DictReader(open(base / "instances.csv", encoding="utf-8"))}
    ideal = {(r["name"], int(r["p"])): r for r in csv.DictReader(open(base / "ideal.csv", encoding="utf-8"))}
    pool: dict[tuple[str, int, str], list[float]] = {}
    with gzip.open(base / "runs.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            g = pool.setdefault((r["device"], int(r["p"]), r["name"]), [0, 0.0, 0])
            shots = int(r["shots"])
            g[0] += shots
            g[1] += shots * float(r["mean_ratio"])
            g[2] += int(r["optimal_shots"])
    rnd = {n: 7 * int(r["m"]) / (8 * (int(r["m"]) - int(r["optimum_unsat"]))) for n, r in inst.items()}
    devices = sorted({d for d, _, _ in pool})
    depths = sorted({p for _, p, _ in pool})
    cell_r, cell_o = {}, {}
    for d in devices:
        for p in depths:
            names = [n for dd, pp, n in pool if dd == d and pp == p and (n, p) in ideal]
            if not names:
                continue
            g = [pool[(d, p, n)] for n in names]
            hw = statistics.fmean(x[1] / x[0] for x in g)
            hw_opt = statistics.fmean(x[2] / x[0] for x in g)
            idl = statistics.fmean(float(ideal[(n, p)]["ratio_qvsc"]) for n in names)
            idl_opt = statistics.fmean(float(ideal[(n, p)]["p_optimal_qvsc"]) for n in names)
            rn = statistics.fmean(rnd[n] for n in names)
            cell_r[(d, p)] = f"{hw:.3f} / {idl:.3f} / {rn:.3f} ({len(names)})"
            cell_o[(d, p)] = f"{hw_opt:.3f} / {idl_opt:.3f} ({len(names)})"
    off = sorted({int(r["n"]) for r in ideal.values() if abs(float(r["ratio_published"]) - float(r["ratio_qvsc"])) > 5e-5})
    src = ("Hardware: every published shot of Pelofske, Bärtschi, Golden & Eidenbenz, IEEE QCE 2023, arXiv:2306.03238 "
           "(Zenodo 10.5281/zenodo.8201693), recomputed by QvsC from the bit strings. Noiseless: exact state-vector "
           "simulation by QvsC (qvsc.quantum) of the same circuits, with the published angles; it reproduces the "
           "ideal ratios published by the authors to their 4 decimals")
    src += (f", except n = {', '.join(map(str, off))}, where the published values differ by up to 0.009 "
            "(reference/pelofske2023/ideal.csv keeps both)." if off else ".")
    head = ["p"] + devices
    return [{"title": "QAOA hardware against the noiseless simulation of the same circuits: approximation ratio",
             "note": "Mean over the instances run at depth p on each device of the approximation ratio (mean satisfied "
                     "clauses / maximum satisfiable clauses): hardware / noiseless / uniformly random assignment "
                     "(instances). The random value is exact: 7/8 of the clauses (3 distinct variables each) over the "
                     "maximum. " + src,
             "head": head, "align": ["--:"] * len(head),
             "rows": [[p] + [cell_r.get((d, p), "") for d in devices] for p in depths]},
            {"title": "QAOA hardware against the noiseless simulation of the same circuits: optimal shots",
             "note": "Mean over the instances run at depth p on each device of the fraction of shots that are optimal "
                     "assignments: hardware / noiseless probability (instances). The noiseless probability is computed "
                     "by QvsC; the authors publish the ratio only. Uniform random guessing: column Random of the "
                     "table 'QAOA hardware runs in detail' of LEADERBOARD.md.",
             "head": head, "align": ["--:"] * len(head),
             "rows": [[p] + [cell_o.get((d, p), "") for d in devices] for p in depths]}]


def write_site(entries, idx, ks, folder: Path, curves: list[dict] | None = None):
    folder.mkdir(parents=True, exist_ok=True)
    counts = {}
    for t, _ in TRACKS:
        names = [n for n, r in idx.items() if t in r["tracks"]]
        counts[t] = {"instances": len(names), "known_sat": sum(n in ks for n in names)}
    data = {"problem": "ksat", "title": "K-SAT",
            "source": "RandCSPBench, Skenderi et al. (2026), arXiv:2602.18419",
            "track_titles": dict(TRACKS), "track_counts": counts,
            "tracks": {t: summarize(entries, idx, t, ks, by_n=True) for t, _ in TRACKS}}
    data["specific"] = {t: specific(rows, entries, track_names(idx, t)) + (pelofske_vs_ideal() if t == "qaoa-hardware" else [])
                        for t, rows in data["tracks"].items()}
    data["curves"] = ksat_curves.curves() if curves is None else curves
    (folder / "ksat.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("--instances", type=Path, default=Path(os.environ.get("QVSC_KSAT_INSTANCES", DEFAULT_INSTANCES)),
                    help="folder where kSAT.zip was extracted (python -m qvsc.ksat.fetch --out ...)")
    a = ap.parse_args(argv)
    idx = load_index()
    sub_dir = PROBLEM_DIR / "submissions"
    folders = sorted(f for f in sub_dir.iterdir() if f.is_dir()) if sub_dir.exists() else []
    cache: dict = {}
    subs = []
    for f in folders:
        try:
            subs.append(load_submission(f, idx, a.instances, cache))
        except FileNotFoundError as err:
            print(f"[INVALID] {f.name}: {err}")
            return 1
    bad = False
    for s in subs:
        print(f"[{'INVALID' if s.errors else 'ok'}] {s.id}: {len(s.unsat)} assignments, "
              f"{sum(u <= target_unsat(idx[n]) for n, u in s.unsat.items())} at the target")
        for err in s.errors[:20]:
            print("    -", err)
        bad |= bool(s.errors)
    if bad:
        return 1
    for c in update_records(subs, idx):
        print("record:", c)
    ref = load_reference(idx) + load_pelofske(idx)
    print(f"reference: {len(ref)} rows from published results")
    if a.check:
        return 0
    ks = known_sat(idx)
    entries = ref + subs
    save_index(idx, INDEX)
    curves = ksat_curves.curves()
    write_markdown(entries, idx, ks, PROBLEM_DIR / "LEADERBOARD.md", curves)
    write_site(entries, idx, ks, ROOT / "docs" / "data", curves)
    print("wrote problems/ksat/LEADERBOARD.md and docs/data/ksat.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
