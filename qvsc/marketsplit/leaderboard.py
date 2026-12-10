"""Validate every Market Split submission and build the static leaderboard.

    python -m qvsc.marketsplit.leaderboard --check   # CI on pull requests: validate only
    python -m qvsc.marketsplit.leaderboard           # also write LEADERBOARD.md + docs/data/marketsplit.json

Two kinds of rows:

* **QvsC submissions**: problems/marketsplit/submissions/<YYYY-MM-DD>_<method>_<team>/ with
  submission.toml, solutions/<instance>.sol (the best x found) or solutions/<instance>/run-<k>.sol (one per
  run, R > 1: the best run counts, the others feed the robustness table) and, optionally, results.csv with
  instance,time_to_target_s,total_time_s (plus seed = k with several runs; self-reported;
  time_to_target_s empty if not reached). An
  instance listed in results.csv without a solution file counts as attempted and not at target, with
  unknown gap (exact solvers give no x when they do not finish); the row then has no mean gap.
* **QOBLIB submissions**: imported by problems/marketsplit/scripts/import_qoblib.py into
  problems/marketsplit/reference/qoblib/. Where QOBLIB has the solutions, QvsC recomputes every
  residual ("published solutions, rechecked"); where it has none, the rows are "reported (QOBLIB)".

Target: a solution with A x = b (every instance is feasible). Main table: see qvsc/table.py, with
gap of an instance = sum_i |b_i - (Ax)_i| / sum_i b_i (0 exactly at the target).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import statistics
import sys
import tomllib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .. import instances, protocol, table
from .instance import Instance, read_instance, read_solution
from .registry import (INDEX, PROBLEM_DIR, REFERENCE_DIR, ROOT, TRACKS, instance_path, load_hidden,
                       load_index)
from . import curves as ms_curves
from .verify import Verdict, verify

PARADIGMS = protocol.PARADIGMS
BANDS = [(3, 7), (8, 11), (12, 15)]


@dataclass
class Entry:
    id: str
    meta: dict
    source: str = "verified"
    verdicts: dict[str, Verdict] = field(default_factory=dict)   # recomputed from a solution
    reported: dict[str, bool] = field(default_factory=dict)     # reported solved, no solution
    tts: dict[str, float] = field(default_factory=dict)         # time to target (s), self-reported
    runs: dict[str, tuple[int, int]] = field(default_factory=dict)  # (runs at target, runs), reported
    qpu: dict[str, float] = field(default_factory=dict)
    total: dict[str, float] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def attempted(self) -> set[str]:
        return set(self.verdicts) | set(self.reported)

    def at_target(self, name: str) -> bool:
        v = self.verdicts.get(name)
        return v.feasible if v is not None else self.reported.get(name, False)


@lru_cache(maxsize=None)
def instance(name: str) -> Instance:
    return read_instance(instance_path(name))


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- QOBLIB submissions

def load_qoblib(idx: dict) -> list[Entry]:
    out = []
    for d in sorted((REFERENCE_DIR / "qoblib").glob("*/")):
        meta = tomllib.loads((d / "meta.toml").read_text(encoding="utf-8"))["submission"]
        meta = {**meta, "time_limit_s": meta.get("budget", "")}
        e = Entry(f"qoblib:{d.name}", meta, source=meta["source"])
        with gzip.open(d / "results.csv.gz", "rt", encoding="ascii") as fh:
            for r in csv.DictReader(fh):
                name = r["instance"]
                if name not in idx:
                    e.errors.append(f"unknown instance {name}")
                    continue
                if r["solution"]:
                    x = [int(c) for c in r["solution"]]
                    v = verify(instance(name), x)
                    if not v.valid:
                        e.errors.append(f"{name}: " + "; ".join(v.errors))
                        continue
                    e.verdicts[name] = v
                else:
                    e.reported[name] = (_float(r["successful_runs"]) or 0) > 0
                runs, succ = _float(r["runs"]), _float(r["successful_runs"])
                if runs:
                    e.runs[name] = (int(succ or 0), int(runs))
                t, q = _float(r["time_s"]), _float(r["qpu_s"])
                if t is not None and e.at_target(name):
                    e.tts[name] = t
                if t is not None:
                    e.total[name] = t
                if q is not None:
                    e.qpu[name] = q
        out.append(e)
    qp, err = protocol.load_quantum_protocol(REFERENCE_DIR / "quantum_protocol.toml")
    err += protocol.match_quantum_protocol(qp, {e.id.replace("qoblib:", "qoblib/"): e for e in out})
    if err:
        raise SystemExit("problems/marketsplit/reference/quantum_protocol.toml: " + "; ".join(err))
    for e in out:
        e.meta = protocol.attach_quantum_protocol(e.meta, qp.get(e.id.replace("qoblib:", "qoblib/")))
    return out


# ---------------------------------------------------------------- QvsC submissions

def load_submission(folder: Path, idx: dict) -> Entry:
    e = Entry(folder.name, {})
    p = folder / "submission.toml"
    if not p.exists():
        e.errors.append("missing submission.toml")
        return e
    try:
        e.meta = tomllib.loads(p.read_text(encoding="utf-8")).get("submission", {})
    except tomllib.TOMLDecodeError as err:
        e.errors.append(f"submission.toml: {err}")
        return e
    err, warn = protocol.check_meta(e.meta, folder)
    e.errors += err
    e.warnings += warn
    e.source = protocol.source(e.meta)
    files = protocol.solution_files(folder)
    if not files:
        e.errors.append("no solutions/*.sol files")
    by_run: dict[str, dict[int, Verdict]] = {}     # several runs: solutions/<instance>/run-<k>.sol
    for name, by_seed in files.items():
        if name not in idx:
            e.errors.append(f"solutions/{name}: unknown instance '{name}'")
            continue
        if len(by_seed) > 1 and None in by_seed:
            e.errors.append(f"solutions/{name}: both {name}.sol and {name}/run-<k>.sol")
            continue
        inst = instance(name)
        for seed, s in sorted(by_seed.items(), key=lambda kv: kv[0] or 0):
            try:
                v = verify(inst, read_solution(s, inst.n))
            except ValueError as err:
                e.errors.append(f"{s.name}: {err}")
                continue
            if not v.valid:
                e.errors.append(f"{s.name}: " + "; ".join(v.errors))
                continue
            if seed is not None:
                by_run.setdefault(name, {})[seed] = v
            if name not in e.verdicts or (v.l1, v.l2) < (e.verdicts[name].l1, e.verdicts[name].l2):
                e.verdicts[name] = v       # best of the runs (METRICS.md, best of R)
    R = e.meta.get("runs_per_instance")
    for name, vs in by_run.items():
        e.runs[name] = (sum(v.feasible for v in vs.values()), len(vs))
        if isinstance(R, int) and len(vs) > R:
            e.errors.append(f"{name}: {len(vs)} runs, runs_per_instance = {R}")
    res = folder / "results.csv"
    if res.exists():
        for r in csv.DictReader(open(res, encoding="utf-8")):
            name = r.get("instance", "")
            if name not in idx:
                e.errors.append(f"results.csv: unknown instance '{name}'")
                continue
            if name not in e.verdicts:
                e.reported[name] = False  # attempted, no x submitted (exact solver that did not finish)
            seed = int(r["seed"]) if (r.get("seed") or "").strip() and name in by_run else None
            t = _float(r.get("time_to_target_s"))
            if t is not None:
                ok = by_run[name][seed].feasible if seed in by_run.get(name, {}) else e.at_target(name)
                if not ok:
                    e.errors.append(f"results.csv {name}: time_to_target_s given but the solution of that run "
                                    "does not satisfy A x = b")
                    continue
                e.tts[name] = min(t, e.tts.get(name, t))
            tt = _float(r.get("total_time_s"))
            if tt is not None:
                e.total[name] = tt
            q = _float(r.get("qpu_time_s"))
            if q is not None:
                e.qpu[name] = q
    return e


# ---------------------------------------------------------------- tables

def summarize(entries: list[Entry], idx: dict, track: str) -> list[dict]:
    names = [n for n, r in idx.items() if track in r["tracks"]]
    rows = []
    for e in entries:
        att = [n for n in names if n in e.attempted()]
        if not att:
            continue
        hit = [n for n in att if e.at_target(n)]
        # gap: recomputed where there is a solution; 0 for a reported success; unknown for a reported
        # failure without a solution (then the row has no mean gap)
        gaps, unknown = [], False
        for n in att:
            if n in e.verdicts:
                gaps.append(e.verdicts[n].l1 / sum(instance(n).b))
            elif e.reported[n]:
                gaps.append(0.0)
            else:
                unknown = True
        misses = [e.verdicts[n] for n in att if n in e.verdicts and not e.verdicts[n].feasible]
        bands = {}
        for lo, hi in BANDS:
            bn = [n for n in names if lo <= idx[n]["m"] <= hi]
            if bn:
                bands[f"{lo}-{hi}"] = (sum(1 for n in hit if lo <= idx[n]["m"] <= hi),
                                       sum(1 for n in att if lo <= idx[n]["m"] <= hi), len(bn))
        rs = [e.runs[n] for n in att if n in e.runs]
        extra = dict(bands=bands,
                     miss_l2=statistics.fmean(v.l2 for v in misses) if misses else None,
                     miss_rows=statistics.fmean(v.violated for v in misses) if misses else None,
                     runs_ok=sum(a for a, _ in rs), runs_all=sum(b for _, b in rs),
                     qpu=statistics.median(e.qpu[n] for n in att if n in e.qpu) if any(n in e.qpu for n in att) else None,
                     note=e.meta.get("note", ""), reference=e.meta.get("reference", ""),
                     time_resolution=e.meta.get("time_resolution"))
        runs = {n: [(True, None)] * e.runs[n][0] + [(False, None)] * (e.runs[n][1] - e.runs[n][0])
                for n in att if n in e.runs and e.runs[n][1] > 0}
        if e.id.startswith("qoblib:"):
            label = e.meta.get("runs_label") or (
                "best reported" if not rs else
                (f"{min(b for _, b in rs)}" if min(b for _, b in rs) == max(b for _, b in rs) else
                 f"{min(b for _, b in rs)}–{max(b for _, b in rs)}"))
            if label[0].isdigit():
                label = "1 run" if label == "1" else f"best of {label} runs"
        else:
            label = protocol.runs_label(e.meta, [b for _, b in rs] or [1])
        timing = {k: [d[n] for n in att if n in d] for k, d in (("qpu", e.qpu), ("total", e.total))}
        rows.append(table.row(id=e.id, meta=e.meta, attempted=att, total=len(names), with_target=len(names),
                              hit=hit, gaps=[] if unknown else gaps,
                              times=[e.tts[n] for n in hit if n in e.tts], source=e.source,
                              verified=e.source.startswith("verified"), runs=runs or None, runs_label=label,
                              timing={k: v for k, v in timing.items() if v}, **extra))
    return table.rank(rows)


def specific(entries, idx, track) -> list[dict]:
    rows = summarize(entries, idx, track)
    if not rows:
        return []
    bands = [b for b in (f"{lo}-{hi}" for lo, hi in BANDS) if any(b in r["bands"] for r in rows)]
    head = ["Method"] + [f"At target, m = {b.replace('-', '–')}" for b in bands] + \
        ["Misses: mean violated rows", "Misses: mean Σ r²", "Runs with A x = b", "Median QPU time (s)"]

    def band(r, b):
        if b not in r["bands"]:
            return "–"
        h, a, t = r["bands"][b]
        return f"{h}/{t}" + (f" ({a} attempted)" if a != t else "")

    return [{"title": "Specific to Market Split",
             "note": "At target per range of m (instances at target / instances of the range). For the attempted "
                     "instances not at target: mean number of violated rows and mean Σ_i r_i², with r = b − A x "
                     "(the objective of the QUBO model of QOBLIB). Runs with A x = b: over all runs, as reported "
                     "by the submitters (QOBLIB columns '# Successful Runs' / '# Runs'). QPU time: median over the "
                     "attempted instances, as reported.",
             "head": head,
             "rows": [[r["method"]] + [band(r, b) for b in bands] +
                      ["–" if r["miss_rows"] is None else f"{r['miss_rows']:.2f}",
                       "–" if r["miss_l2"] is None else f"{r['miss_l2']:.1f}",
                       f"{r['runs_ok']}/{r['runs_all']}" if r["runs_all"] else "–",
                       "–" if r["qpu"] is None else f"{r['qpu']:.3g}"] for r in rows]}] + \
        table.common_specific(rows) + \
        table.simulator_specific(rows, [n for n, r in idx.items() if track in r["tracks"]], PROBLEM_DIR / "submissions") + \
        protocol.quantum_protocol_table(
            (e.meta.get("method", e.id), e.meta) for e in entries if any(r["id"] == e.id for r in rows))


def link(r) -> str:
    if r["id"].startswith("qoblib:"):
        sub = r["id"].split(":", 1)[1]
        return (f"[QOBLIB {sub}](https://github.com/ZIB-AOPT/QOBLIB/tree/main/01-marketsplit/submissions/{sub})")
    return f"[{r['id']}](submissions/{r['id']})"


def write_markdown(entries, idx, path: Path, curves: dict | None = None):
    L = ["# QvsC leaderboard: Market Split", "",
         "> Auto-generated by `python -m qvsc.marketsplit.leaderboard` — do not edit by hand.",
         "> **Target** = a binary x with A x = b (every instance is feasible: QOBLIB checked it, and the hidden",
         "> instances are feasible by construction). Gap of an instance = Σ_i |b_i − (Ax)_i| / Σ_i b_i.",
         ">", *table.LEGEND,
         ">", "> How to read these numbers, and where each row comes from: [README.md](README.md).", ""]
    for track, title in TRACKS:
        rows = summarize(entries, idx, track)
        if not rows:
            continue
        L += [f"## {title}", ""] + table.markdown(rows, link) + [""]
        for spec in specific(entries, idx, track):
            L += table.specific_markdown(spec) + [""]
        notes = [f"* **{r['method']}**: {r['note']}" for r in rows if r.get("note")]
        if notes:
            L += ["Notes:", ""] + notes + [""]
    L += ms_curves.markdown(ms_curves.curves(entries, idx) if curves is None else curves) + [""]
    L += ["## Per-instance results", "",
          "✓ = A x = b; a number = Σ|b − A x| of the submitted x (lower is better); R = reported solved, no "
          "solution published; ✗ = reported not solved, no solution published; empty = not attempted.", ""]
    cols = [e for e in entries if e.attempted()]
    L += ["| Instance | m | n | D | Track | " + " | ".join(e.meta.get("method", e.id) for e in cols) + " |",
          "|:--|--:|--:|--:|:--|" + ":-:|" * len(cols)]
    for name in sorted(idx, key=lambda n: (idx[n]["family"] != "qoblib", n)):
        r = idx[name]
        cells = []
        for e in cols:
            if name in e.verdicts:
                v = e.verdicts[name]
                cells.append("✓" if v.feasible else str(v.l1))
            elif name in e.reported:
                cells.append("R" if e.reported[name] else "✗")
            else:
                cells.append("")
        L.append(f"| {name} | {r['m']} | {r['n']} | {r['D']} | {r['tracks'][-1]} | " + " | ".join(cells) + " |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def target_status(r: dict) -> str:
    """How a solution of A x = b is known: found by the solvers of QOBLIB (random instances, m <= 7), planted
    and also found by those solvers, planted only (QOBLIB publishes the planted vector), or planted and kept
    secret (hidden instances, hash in hidden.csv)."""
    if r["family"] == "hidden":
        return "planted, secret"
    if r["generator"] == "random":
        return "found by solvers"
    return "planted, also found by solvers" if r.get("blind") == "yes" else "planted only"


def families(entries, idx) -> dict[str, dict]:
    """Per-group summary for INSTANCES.md (qvsc/instances.py): QOBLIB random, QOBLIB planted, hidden.
    Size = m (rows); n = 10 (m - 1). No proof column: the target is a solution, so reaching it is the proof."""
    return instances.families(idx, lambda sub, track: summarize(entries, sub, track),
                              lambda r: [f"{r['family']}/{r['generator']}" if r["family"] == "qoblib" else r["family"]],
                              size_of=lambda r: r["m"], status_of=target_status)


def write_site(entries, idx, folder: Path, curves: dict | None = None):
    folder.mkdir(parents=True, exist_ok=True)
    data = {"problem": "marketsplit", "title": "Market Split",
            "track_titles": dict(TRACKS),
            "tracks": {t: summarize(entries, idx, t) for t, _ in TRACKS},
            "specific": {t: specific(entries, idx, t) for t, _ in TRACKS},
            "families": families(entries, idx),
            "curves": (ms_curves.curves(entries, idx) if curves is None else curves)["curves"],
            "curves_left_out": (ms_curves.curves(entries, idx) if curves is None else curves)["left_out"],
            "instances": idx}
    (folder / "marketsplit.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def check_index(idx: dict) -> list[str]:
    errs = []
    hidden = load_hidden()
    for name, r in idx.items():
        p = instance_path(name, r["family"])
        if not p.exists():
            errs.append(f"missing instance file {p.relative_to(ROOT)}")
            continue
        inst = instance(name)
        if (inst.m, inst.n) != (r["m"], r["n"]):
            errs.append(f"{name}: index says {r['m']}x{r['n']}, file is {inst.m}x{inst.n}")
        if r["family"] == "hidden" and name not in hidden:
            errs.append(f"{name}: hidden instance without a row in hidden.csv")
    # a submitted file that is a planted hidden solution must be declared in hidden.csv (found_by),
    # and a declared one must be there
    planted = {h["solution_sha256"]: n for n, h in hidden.items()}
    for sol in sorted((PROBLEM_DIR / "submissions").glob("*/solutions/msh_*.sol")):
        name = planted.get(hashlib.sha256(sol.read_bytes()).hexdigest())
        if name and hidden[name].get("found_by") != sol.parent.parent.name:
            errs.append(f"{sol.relative_to(ROOT)} is the planted solution of {name}: set found_by in hidden.csv")
    for name, h in hidden.items():
        f = h.get("found_by")
        if f:
            sol = PROBLEM_DIR / "submissions" / f / "solutions" / f"{name}.sol"
            if not sol.exists() or hashlib.sha256(sol.read_bytes()).hexdigest() != h["solution_sha256"]:
                errs.append(f"hidden.csv: {name} found_by {f}, but that submission has no such solution")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args(argv)
    idx = load_index(INDEX)
    errs = check_index(idx)
    for err in errs:
        print("[INVALID]", err)
    entries = load_qoblib(idx)
    folders = sorted(f for f in (PROBLEM_DIR / "submissions").iterdir() if f.is_dir()) \
        if (PROBLEM_DIR / "submissions").exists() else []
    entries += [load_submission(f, idx) for f in folders]
    for e in entries:
        hits = sum(1 for n in e.attempted() if e.at_target(n))
        print(f"[{'INVALID' if e.errors else 'ok'}] {e.id}: {len(e.attempted())} instances, {hits} with A x = b")
        for err in e.errors:
            print("    -", err)
        for w in e.warnings:
            print("    warning:", w)
    if errs or any(e.errors for e in entries):
        return 1
    if a.check:
        return 0
    curves = ms_curves.curves(entries, idx)
    write_markdown(entries, idx, PROBLEM_DIR / "LEADERBOARD.md", curves)
    write_site(entries, idx, ROOT / "docs" / "data", curves)
    print("wrote problems/marketsplit/LEADERBOARD.md and docs/data/marketsplit.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
