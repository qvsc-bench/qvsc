"""Validate every submission and build the static leaderboard.

    python -m qvsc.mis.leaderboard --check      # CI on pull requests: validate only
    python -m qvsc.mis.leaderboard              # validate, update records, write LEADERBOARD.md + docs/data/mis.json

A submission is a folder problems/mis/submissions/<YYYY-MM-DD>_<method>_<team>/ containing
submission.toml, solutions/<instance>.sol (one run) or solutions/<instance>/run-<k>.sol (one file per
run, R > 1), and results.csv (one row per run: seed, reported size, times). Sizes are always recomputed from
the solution files: reported numbers are never trusted. The protocol (fields of submission.toml, runs,
Source labels) is in qvsc/protocol.py and METRICS.md.

Published results (problems/mis/reference/<collection>/<id>/: meta.toml + results.csv[.gz]) are shown
next to the submissions. A row of results.csv with a `solution` (1-based vertices, space-separated) is
checked like a submitted solution ("published solutions, rechecked"); a row without one keeps the
reported size (source "reported (...)"), which is never used as a record and must not exceed a proven
upper bound. meta.toml gives `link` (where the numbers come from) and, for papers, `where` (page and
table or figure of the paper).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import gzip
import re
import statistics
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import instances, protocol, table
from . import curves as mis_curves
from .graph import read_dimacs, read_solution
from .registry import INDEX, PROBLEM_DIR, ROOT, instance_path, load_index, save_index
from .verify import verify

PARADIGMS = protocol.PARADIGMS
TRACKS = [
    ("all", "All instances"),
    ("quantum-scale", "Quantum-scale (n ≤ 128)"),
    ("review-qbench", "Quantum benchmark set of Marino, Buffoni & Zavalnij (2026)"),
    ("review-evil", "EVIL set"),
    ("rydberg-udg", "Rydberg-native unit-disk graphs (quantum hardware literature)"),
]
REFERENCE_DIR = PROBLEM_DIR / "reference"


@dataclass
class Submission:
    id: str
    meta: dict
    sizes: dict[str, int] = field(default_factory=dict)
    times: dict[str, dict] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    source: str = "verified"
    reported: dict[str, int | None] = field(default_factory=dict)  # reported size, no solution (None: unknown)
    extra: dict[str, dict] = field(default_factory=dict)            # per-instance numbers of published results
    runs: dict[str, list[dict]] = field(default_factory=dict)       # per instance: {seed, size, time} of every run
    warnings: list[str] = field(default_factory=list)

    @property
    def is_reference(self) -> bool:
        return self.id.startswith("ref:")

    def attempted(self) -> set[str]:
        return set(self.sizes) | set(self.reported)

    def size(self, name: str) -> int | None:
        return self.sizes[name] if name in self.sizes else self.reported.get(name)


def load_submission(folder: Path, idx: dict, graphs: dict) -> Submission:
    s = Submission(folder.name, {})
    toml_path = folder / "submission.toml"
    if not toml_path.exists():
        s.errors.append("missing submission.toml")
        return s
    try:
        s.meta = tomllib.loads(toml_path.read_text(encoding="utf-8")).get("submission", {})
    except tomllib.TOMLDecodeError as e:
        s.errors.append(f"submission.toml: {e}")
        return s
    err, warn = protocol.check_meta(s.meta, folder)
    s.errors += err
    s.warnings += warn
    s.source = protocol.source(s.meta)
    rows: dict[tuple[str, int | None], dict] = {}
    res = folder / "results.csv"
    if res.exists():
        for r in csv.DictReader(open(res, encoding="utf-8")):
            seed = int(r["seed"]) if (r.get("seed") or "").strip() else None
            rows[(r["instance"], seed)] = r
    files = protocol.solution_files(folder)
    if not files:
        s.errors.append("no solutions/*.sol files")
    for name, by_seed in files.items():
        if name not in idx:
            s.errors.append(f"solutions/{name}: unknown instance '{name}'")
            continue
        if name not in graphs:
            graphs[name] = read_dimacs(instance_path(idx[name]))
        for seed, p in by_seed.items():
            try:
                v = verify(graphs[name], read_solution(p))
            except ValueError as e:
                s.errors.append(str(e))
                continue
            if not v.valid:
                s.errors.append(f"{p.relative_to(folder)}: " + "; ".join(v.errors[:3]))
                continue
            ub = idx[name]["upper_bound"]
            if ub is not None and v.size > ub:
                s.errors.append(f"{p.relative_to(folder)}: size {v.size} exceeds the proven upper bound {ub} (please report!)")
                continue
            r = rows.get((name, seed))
            if r is None and seed is None:   # flat file: the single row of this instance, whatever its seed
                r = next((x for (n, _), x in rows.items() if n == name), None)
            t = None
            if r and r.get("time_to_best_s") not in (None, "") and _num(r.get("reported_size")) == v.size:
                t = _num(r["time_to_best_s"])  # the time refers to the solution that was verified
            s.runs.setdefault(name, []).append(dict(seed=seed if seed is not None else _num((r or {}).get("seed")),
                                                    size=v.size, time=t, row=r or {}))
    # a run listed in results.csv without a solution file (killed, crashed) is a failed run: it counts in R
    for (name, seed), r in rows.items():
        if name in idx and seed is not None and name in s.runs and all(x["seed"] != seed for x in s.runs[name]):
            s.runs[name].append(dict(seed=seed, size=None, time=None, row=r))
    for name in list(s.runs):
        if s.runs.get(name):
            best = max((x for x in s.runs[name] if x["size"] is not None),
                       key=lambda x: (x["size"], -(x["time"] if x["time"] is not None else 1e18)))
            s.sizes[name] = best["size"]
            s.times[name] = dict(best["row"])
            R = s.meta.get("runs_per_instance")
            if isinstance(R, int) and len(s.runs[name]) > R:
                s.errors.append(f"{name}: {len(s.runs[name])} runs, runs_per_instance = {R}")
    return s


def _num(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def load_reference(folder: Path, idx: dict, graphs: dict) -> Submission:
    """A published result: meta.toml + results.csv(.gz); see the module docstring."""
    s = Submission(f"ref:{folder.parent.name}/{folder.name}", {})
    try:
        s.meta = tomllib.loads((folder / "meta.toml").read_text(encoding="utf-8"))["submission"]
    except (OSError, KeyError, tomllib.TOMLDecodeError) as e:
        s.errors.append(f"meta.toml: {e}")
        return s
    s.meta.setdefault("time_limit_s", s.meta.get("budget", ""))
    s.source = s.meta.get("source", "reported (paper)")
    if s.meta.get("paradigm") not in PARADIGMS:
        s.errors.append(f"meta.toml: paradigm must be one of {sorted(PARADIGMS)}")
    p = folder / "results.csv.gz"
    fh = gzip.open(p, "rt", encoding="utf-8") if p.exists() else open(folder / "results.csv", encoding="utf-8")
    with fh:
        for r in csv.DictReader(fh):
            name = r["instance"]
            if name not in idx:
                s.errors.append(f"unknown instance '{name}'")
                continue
            s.extra[name] = r
            sol = (r.get("solution") or "").split()
            if sol:
                if name not in graphs:
                    graphs[name] = read_dimacs(instance_path(idx[name]))
                v = verify(graphs[name], [int(x) for x in sol])
                if not v.valid:
                    s.errors.append(f"{name}: " + "; ".join(v.errors[:3]))
                    continue
                s.sizes[name] = v.size
            elif _num(r.get("shots")):
                s.reported[name] = 0   # published shots, none of them an independent set
            else:
                size = _num(r.get("size") or r.get("reported_value"))
                s.reported[name] = None if size is None else int(abs(size))
                ub = idx[name]["upper_bound"]
                if s.reported[name] is not None and ub is not None and s.reported[name] > ub:
                    s.errors.append(f"{name}: reported size {s.reported[name]} exceeds the proven upper bound {ub}")
            t = _num(r.get("time_to_target_s"))
            if t is not None:
                s.times[name] = {"reported_size": s.size(name), "time_to_best_s": t}
    return s


def reference_runs_label(s: Submission) -> str:
    """Runs column of a published row: the shots or runs the best value was taken from."""
    if s.meta.get("runs_label"):
        return s.meta["runs_label"]
    shots = [_num(r.get("shots")) for r in s.extra.values() if _num(r.get("shots"))]
    if shots:
        lo, hi = min(shots), max(shots)
        return f"best of {lo:,.0f} shots" if lo == hi else f"best of {lo:,.0f}–{hi:,.0f} shots"
    runs = [_num(r.get("runs")) for r in s.extra.values() if _num(r.get("runs"))]
    if runs:
        lo, hi = min(runs), max(runs)
        if hi == 1:
            return "1 run"
        return f"best of {lo:g} runs" if lo == hi else f"best of {lo:g}–{hi:g} runs"
    return "best reported"


def timing(s: Submission, att: list[str]) -> dict[str, list[float]]:
    """Per-instance times by kind for the time breakdown table (results.csv columns qpu_time_s,
    pre_time_s, post_time_s, total_time_s; QOBLIB summaries: qpu_s, time_s)."""
    out: dict[str, list[float]] = {}
    for n in att:
        r = s.extra.get(n) or s.times.get(n) or {}
        for k, cols in (("qpu", ("qpu_time_s", "qpu_s")), ("pre", ("pre_time_s",)), ("post", ("post_time_s",)),
                        ("total", ("total_time_s", "time_s"))):
            v = next((_num(r.get(c)) for c in cols if _num(r.get(c)) is not None), None)
            if v is not None and not (k == "qpu" and v == 0 and s.meta.get("paradigm") == "classical"):
                out.setdefault(k, []).append(v)
    return out


def load_references(idx: dict, graphs: dict) -> list[Submission]:
    refs = [load_reference(d, idx, graphs) for d in sorted(REFERENCE_DIR.glob("*/*/")) if (d / "meta.toml").exists()]
    qp, err = protocol.load_quantum_protocol(REFERENCE_DIR / "quantum_protocol.toml")
    err += protocol.match_quantum_protocol(qp, {s.id.removeprefix("ref:"): s for s in refs})
    if err:
        raise SystemExit("problems/mis/reference/quantum_protocol.toml: " + "; ".join(err))
    for s in refs:
        s.meta = protocol.attach_quantum_protocol(s.meta, qp.get(s.id.removeprefix("ref:")))
    return refs


def update_records(subs: list[Submission], idx: dict) -> list[str]:
    """Raise best-known values from verified solutions; earliest submission wins ties."""
    changes = []
    for s in sorted(subs, key=lambda s: (str(s.meta.get("date")), s.id)):
        for name, size in s.sizes.items():
            r = idx[name]
            if size > r["best_known"]:
                changes.append(f"{name}: {r['best_known']} -> {size} ({s.id})")
                r["best_known"], r["record_source"] = size, s.id
                r["status"] = "optimal" if r["upper_bound"] == size else "best-known"
        if s.meta.get("exact"):  # proven bounds from exact solvers (maintainer-reviewed)
            for name, t in s.times.items():
                ub = t.get("upper_bound")
                if name not in idx or not ub:
                    continue
                r, ub = idx[name], int(ub)
                if r["upper_bound"] is None or ub < r["upper_bound"]:
                    r["upper_bound"], r["bound_source"] = ub, [s.id]
                    changes.append(f"{name}: upper bound {ub} ({s.id})")
                elif ub == r["upper_bound"] and s.id not in r["bound_source"]:
                    r["bound_source"].append(s.id)  # an independent confirmation of the same bound
                if r["best_known"] == r["upper_bound"] and r["status"] != "optimal":
                    r["status"] = "optimal"
                    changes.append(f"{name}: proven optimal ({s.id})")
    return changes


def bound_conflicts(subs: list[Submission], idx: dict) -> list[str]:
    """A proven upper bound below a verified solution means an exact solver is wrong: report it."""
    out = []
    for s in subs:
        if not s.meta.get("exact"):
            continue
        for name, t in s.times.items():
            if name in idx and t.get("upper_bound") and int(t["upper_bound"]) < idx[name]["best_known"]:
                out.append(f"{s.id}: {name}: claimed upper bound {t['upper_bound']} is below the verified "
                           f"solution of size {idx[name]['best_known']} ({idx[name]['record_source']})")
    return out


def certification_summary(idx: dict) -> dict:
    """How many instances have a proven optimum, and from which kind of source."""
    def kind(src):
        return src if src in ("construction", "qoblib") else src.split("_", 2)[1] if src.count("_") >= 2 else src
    opt = [r for r in idx.values() if r["status"] == "optimal"]
    by_kind: dict[str, int] = {}
    for r in opt:
        for k in sorted({kind(x) for x in r["bound_source"]}):
            by_kind[k] = by_kind.get(k, 0) + 1
    return {"instances": len(idx), "optimal": len(opt), "open": len(idx) - len(opt), "by_source": by_kind}


def time_to_target(s: Submission, name: str, target: int) -> float | None:
    """Time to target of an instance. Submissions: median of time_to_best_s over the runs that reached the
    target (each time is used only when the run's reported size is its verified one). Published rows:
    time_to_target_s of results.csv, when the size is at target."""
    if s.runs.get(name):
        ts = [r["time"] for r in s.runs[name] if r["time"] is not None and (r["size"] or 0) >= target]
        return statistics.median(ts) if ts else None
    t = s.times.get(name) or {}
    try:
        if int(t.get("reported_size") or -1) != s.size(name) or t.get("time_to_best_s") in (None, ""):
            return None
        return float(t["time_to_best_s"])
    except ValueError:
        return None


def summarize(subs, idx, track):
    """Main table of a track (definitions in qvsc/table.py): target = best-known size, gap scale = target.
    Several runs per instance: the best run counts (best of R); the runs feed the robustness table."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    rows = []
    for s in subs:
        att = [n for n in names if n in s.attempted()]
        if not att:
            continue
        hit = [n for n in att if (s.size(n) or 0) >= idx[n]["best_known"]]
        known = all(s.size(n) is not None for n in att)  # a reported failure without a size: gap unknown
        gaps = [(idx[n]["best_known"] - s.size(n)) / idx[n]["best_known"] for n in att] if known else []
        times = [t for t in (time_to_target(s, n, idx[n]["best_known"]) for n in hit) if t is not None]
        runs = {n: [((r["size"] or 0) >= idx[n]["best_known"], r["time"]) for r in s.runs[n]] for n in att if s.runs.get(n)}
        label = (protocol.runs_label(s.meta, (len(v) for v in runs.values()))
                 if not s.is_reference else reference_runs_label(s))
        rows.append(table.row(id=s.id, meta=s.meta, attempted=att, total=len(names), with_target=len(names),
                              hit=hit, gaps=gaps, times=times, source=s.source, verified=s.source.startswith("verified"),
                              runs=runs or None, runs_label=label, timing=timing(s, att),
                              link=s.meta.get("link", ""), where=s.meta.get("where", ""),
                              technology=s.meta.get("technology", ""), note=s.meta.get("note", "")))
    return table.rank(rows)


def specific(idx, track, subs=()) -> list[dict]:
    """MIS-specific tables of a track: how many targets are proven optima; for each quantum or hybrid
    row, the classical rows on exactly the same instances; for published samples, how often the
    device returned the target."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    opt = sum(idx[n]["status"] == "optimal" for n in names)
    out = [{"title": "Targets of this track", "head": ["Target", "Instances"],
            "rows": [["proven optimum (best known = proven upper bound)", opt],
                     ["best known, optimality open", len(names) - opt]]}]
    rows = summarize(subs, idx, track)
    out += table.common_specific(rows)
    out += table.simulator_specific(rows, names, PROBLEM_DIR / "submissions")
    out += head_to_head(subs, idx, names)
    out += sample_statistics(subs, idx, names)
    out += protocol.quantum_protocol_table(
        (s.meta.get("method", s.id), s.meta) for s in subs if any(n in s.attempted() for n in names))
    return [t for t in out if t["rows"]]


# classical rows compared with every quantum or hybrid row on its own instances
HEAD_TO_HEAD = ["2026-12-03_kamis-redumis_qvsc-baselines", "2026-12-03_kamis-branch-reduce_qvsc-baselines",
                "2026-11-25_arw_ils_qvsc-baselines"]


def head_to_head(subs, idx, names) -> list[dict]:
    ref = {s.id: s for s in subs if s.id in HEAD_TO_HEAD}
    qs = [s for s in subs if s.meta.get("paradigm") in ("quantum", "hybrid")]
    rows = []
    for q in sorted(qs, key=lambda s: s.meta.get("method", s.id)):
        att = [n for n in names if n in q.attempted()]
        if not att:
            continue
        cells = [q.meta.get("method", q.id), protocol.paradigm_label(q.meta), q.meta.get("technology", ""), len(att),
                 sum((q.size(n) or 0) >= idx[n]["best_known"] for n in att)]
        for cid in HEAD_TO_HEAD:
            c = ref.get(cid)
            if c is None:
                cells.append("–")
                continue
            hit = [n for n in att if (c.size(n) or 0) >= idx[n]["best_known"]]
            ts = [t for t in (time_to_target(c, n, idx[n]["best_known"]) for n in hit) if t is not None]
            med = table.fmt_time(statistics.median(ts)) if ts else "–"
            cells.append(f"{len(hit)} (median {med} s)")
        rows.append(cells)
    return [{"title": "Quantum and hybrid rows against the classical reference, on the same instances",
             "note": "For each quantum or hybrid row: the instances it attempted on this track, how many it solved "
                     "to the target, and how many of the same instances KaMIS ReduMIS (600 s budget), KaMIS "
                     "branch-and-reduce (exact, 3600 s) and the ILS baseline (10 s) solved to the target, with their "
                     "median time to target. The quantum rows' times are in the main table and the notes.",
             "head": ["Method", "Paradigm", "Technology", "Instances", "At target",
                      "KaMIS ReduMIS", "KaMIS B&R (exact)", "ILS baseline"],
             "align": [":--", ":--", ":--", "--:", "--:", "--:", "--:", "--:"],
             "rows": rows}]


def sample_statistics(subs, idx, names) -> list[dict]:
    """Published shot statistics (results.csv columns shots, valid_shots, shots_at_target)."""
    def at_target(n, r):  # shots whose independent set reaches the current target
        counts = [c.split(":") for c in (r.get("size_counts") or "").split(";") if c]
        return sum(int(k) for s, k in counts if int(s) >= idx[n]["best_known"])

    rows = []
    for s in subs:
        ex = [(n, s.extra[n]) for n in names if n in s.extra and _num(s.extra[n].get("shots"))]
        if not ex:
            continue
        shots = sum(_num(r["shots"]) for _, r in ex)
        valid = sum(_num(r.get("valid_shots")) or 0 for _, r in ex)
        p = [at_target(n, r) / _num(r["shots"]) for n, r in ex]
        rows.append([s.meta.get("method", s.id), len(ex), f"{shots:,.0f}", f"{100 * valid / shots:.1f}%",
                     f"{100 * statistics.median(p):.2f}%", f"{sum(x > 0 for x in p)}/{len(ex)}"])
    return [{"title": "Shots of the published samples",
             "note": "Over the instances of this track for which the authors published every shot: shots, share of "
                     "shots that are independent sets (no blockade violation, no loading error), median over the "
                     "instances of the share of shots that are maximum independent sets (P_MIS), and instances where "
                     "at least one shot is a maximum independent set.",
             "head": ["Method", "Instances", "Shots", "Valid shots", "Median P_MIS", "Instances with P_MIS > 0"],
             "rows": rows}]


def source_cell(r: dict) -> str:
    """Source column in Markdown: published results link to where the numbers are (page and table)."""
    txt = r["source"] + (f", {r['where']}" if r.get("where") else "")
    return f"[{txt}]({r['link']})" if r.get("link") else txt


def link(r) -> str:
    if r["id"].startswith("ref:"):
        coll, sub = r["id"][4:].split("/", 1)
        return f"[{coll}/{sub}](reference/{coll}/{sub})"
    return f"[{r['id']}](submissions/{r['id']})"


def write_markdown(subs, idx, path: Path, curves: list[dict] | None = None):
    L = ["# QvsC leaderboard: Maximum Independent Set", "",
         "> Auto-generated by `python -m qvsc.mis.leaderboard` — do not edit by hand.",
         "> **Target** of an instance = its best-known independent-set size (proven optimal for most instances,",
         "> see below). Gap of an instance = (target − size) / target. Times to target = `time_to_best_s` of",
         "> results.csv for the instances at target.",
         ">", *table.LEGEND,
         "> How to read these numbers: [README.md](README.md#how-the-leaderboard-works).", ""]
    cs = certification_summary(idx)
    for track, title in TRACKS:
        rows = summarize(subs, idx, track)
        if not rows:
            continue
        L += [f"## {title}", ""] + table.markdown([dict(r, source=source_cell(r)) for r in rows], link) + [""]
        for spec in specific(idx, track, subs):
            L += table.specific_markdown(spec) + [""]
        notes = [f"* **{r['method']}**: {r['note']}" for r in rows if r.get("note")]
        if notes:
            L += ["Notes on the published rows:", ""] + notes + [""]
    L += ["## Specific to MIS: proven optima", "",
          f"{cs['optimal']} of {cs['instances']} instances have a proven optimum (best known = proven upper bound); "
          f"{cs['open']} are open. Sources of the proofs (an instance proved by several sources counts once for each):", "",
          "| Source | Instances |", "|:--|--:|"]
    L += [f"| {k} | {v} |" for k, v in sorted(cs["by_source"].items(), key=lambda kv: -kv[1])]
    L.append("")
    curves = mis_curves.curves(subs, idx) if curves is None else curves
    L += mis_curves.markdown(curves, mis_curves.load_published()[0]) + [""]
    pubs = [x for x in subs if x.is_reference]
    subs = [x for x in subs if not x.is_reference]
    L += ["## Per-instance results", "",
          "| Instance | Family | n | m | Best known | Status | Upper bound from | " + " | ".join(s.meta.get("method", s.id) for s in subs) + " |",
          "|:--|:--|--:|--:|--:|:--|:--|" + "--:|" * len(subs)]
    for name in sorted(idx, key=lambda n: (idx[n]["family"], idx[n]["n"], n.lower())):
        r = idx[name]
        cells = []
        for s in subs:
            v = s.sizes.get(name)
            cells.append("" if v is None else (f"**{v}**" if v >= r["best_known"] else str(v)))
        bound = ", ".join(r["bound_source"]) if r["upper_bound"] is not None else ""
        L.append(f"| {name} | {r['family']} | {r['n']} | {r['m']} | {r['best_known']} | {r['status']} | {bound} | " + " | ".join(cells) + " |")
    L += ["", "## Per-instance results of published methods", "",
          "Size of the set found; **bold** = at target; R = reported in the publication, no solution published "
          "(not rechecked); ? = attempted, size not reported.", "",
          "| Instance | n | Best known | Method | Paradigm | Size | Source |", "|:--|--:|--:|:--|:--|--:|:--|"]
    for name in sorted(idx, key=lambda n: (idx[n]["family"], idx[n]["n"], n.lower())):
        r = idx[name]
        for x in sorted((x for x in pubs if name in x.attempted()), key=lambda x: x.meta.get("method", "")):
            v = x.size(name)
            cell = "?" if v is None else (f"**{v}**" if v >= r["best_known"] else str(v))
            if name not in x.sizes:
                cell += " R"
            src = source_cell(dict(source=x.source, where=x.meta.get("where", ""), link=x.meta.get("link", "")))
            L.append(f"| {name} | {r['n']} | {r['best_known']} | {x.meta.get('method', x.id)} | "
                     f"{protocol.paradigm_label(x.meta)} | {cell} | {src} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def groups_of(r: dict) -> list[str]:
    """Groups of INSTANCES.md: the family of index.csv, and for rydberg-udg the source (prefix of the name:
    ebadi22, qredumis, aquila137, juelich25, pelofske26) and for evil the gadget (evil-N<n>-p<p>-<gadget>x<k>)."""
    fam = r["family"]
    if fam == "rydberg-udg":
        return [fam, f"{fam}/{r['name'].split('-')[0]}"]
    if fam == "evil":
        m = re.fullmatch(r"evil-N\d+-p\d+-(.+?)x\d+", r["name"])
        return [fam, f"{fam}/{m.group(1) if m else 'other'}"]
    return [fam]


def exact_proofs(subs, idx) -> dict[str, dict[str, float]]:
    """Optimality proofs of each instance by the QvsC exact runs (exact = true, verified, re-run). A run
    proves the optimum when KaMIS reports status optimal, or when its proven upper bound equals the size it
    found (CP-SAT, no status column); the time is its total_time_s. Instance -> {method: seconds}."""
    out: dict[str, dict[str, float]] = {}
    for s in subs:
        if not s.meta.get("exact") or not s.source.startswith("verified, re-run"):
            continue
        for name, runs in s.runs.items():
            for run in runs:
                r, size = run["row"], run["size"]
                if size is None or size != idx[name]["best_known"]:
                    continue
                status = (r.get("status") or "").strip()
                proved = status == "optimal" or (not status and _num(r.get("upper_bound")) == size)
                t = _num(r.get("total_time_s"))
                if proved and t is not None:
                    m = s.meta.get("method", s.id)
                    out.setdefault(name, {})[m] = min(t, out.get(name, {}).get(m, t))
    return out


def target_status(r: dict) -> str:
    """How the target of an instance is known (bound_source of index.csv)."""
    if r["status"] != "optimal":
        return "best known"
    if "construction" in r["bound_source"]:
        return "optimum by construction"
    if "qoblib" in r["bound_source"]:
        return "optimum from QOBLIB"
    return "optimum proved by a QvsC exact run"


def families(subs, idx) -> dict[str, dict]:
    """Per-group summary for INSTANCES.md (qvsc/instances.py)."""
    return instances.families(idx, lambda sub, track: summarize(subs, sub, track), groups_of,
                              status_of=target_status, proofs=exact_proofs(subs, idx))


def write_site(subs, idx, folder: Path, curves: list[dict] | None = None):
    """Write the data the landing page (docs/index.html) renders, and the scaling curves that
    scripts/make_scaling_figures.py draws. The page itself is static."""
    folder.mkdir(parents=True, exist_ok=True)
    data = {"problem": "mis",
            "title": "Maximum Independent Set",
            "track_titles": dict(TRACKS),
            "certification": certification_summary(idx),
            "tracks": {t: summarize(subs, idx, t) for t, _ in TRACKS},
            "specific": {t: specific(idx, t, subs) for t, _ in TRACKS},
            "curves": mis_curves.curves(subs, idx) if curves is None else curves,
            "families": families(subs, idx),
            "instances": idx,
            "submissions": {s.id: {"meta": s.meta, "sizes": s.sizes, "reported": s.reported, "source": s.source}
                            for s in subs}}
    (folder / "mis.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args(argv)
    idx = load_index()
    graphs: dict = {}
    subs = [load_submission(f, idx, graphs) for f in sorted((PROBLEM_DIR / "submissions").iterdir()) if f.is_dir()]
    subs += load_references(idx, graphs)
    pub_errors = mis_curves.load_published()[1]
    for e in pub_errors:
        print("[INVALID]", e)
    bad = [s for s in subs if s.errors] + pub_errors
    for s in subs:
        status = "INVALID" if s.errors else "ok"
        nruns = sum(len(v) for v in s.runs.values())
        print(f"[{status}] {s.id}: {len(s.sizes)} instances, {nruns or len(s.sizes)} verified solutions")
        for err in s.errors:
            print("    -", err)
        for w in s.warnings:
            print("    warning:", w)
    if bad:
        return 1
    changes = update_records(subs, idx)
    for c in changes:
        print("record:", c)
    conflicts = bound_conflicts(subs, idx)
    for c in conflicts:
        print("CONFLICT:", c)
    if conflicts:
        return 1
    if a.check:
        return 0
    save_index(idx, INDEX)
    curves = mis_curves.curves(subs, idx)
    write_markdown(subs, idx, PROBLEM_DIR / "LEADERBOARD.md", curves)
    write_site(subs, idx, ROOT / "docs" / "data", curves)
    print("wrote problems/mis/LEADERBOARD.md and docs/data/mis.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
