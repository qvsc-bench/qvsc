"""Validate every Max-Cut submission and build the static leaderboard.

    python -m qvsc.maxcut.leaderboard --check   # CI on pull requests: validate only
    python -m qvsc.maxcut.leaderboard           # validate, update records, write LEADERBOARD.md + docs/data/maxcut.json

A submission is a folder problems/maxcut/submissions/<YYYY-MM-DD>_<method>_<team>/ with
submission.toml, solutions/<instance>.sol (one run) or solutions/<instance>/run-<k>.sol (one file per run),
results.csv (one row per run) and optionally trajectories/<instance>.traj or
trajectories/<instance>/run-<k>.traj (one "time_s cut" line per improvement of the best cut; files may be gzipped).
Cut values are always recomputed from the solution files: reported numbers are never trusted.

Published results (problems/maxcut/reference/literature/<name>/: meta.toml + results.csv with columns
instance, value and optionally runs, time_to_best_s) are shown as rows with source "reported (...)": no
solution is published, so their values are taken as printed, never set a best-known value, and must not
exceed a proven upper bound. Their time counts as time to target only when the value reaches the target.

Metrics, per track
    at target   instances where the best of the R runs reaches the target (best verified or literature value)
    mean gap    mean of (target - cut) / target of the best run over the attempted instances
    time        per instance, median over the runs that reach the target of the first time the run reached
                it (from the trajectory if there is one, else from time_to_best_s); median over the hits
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import statistics
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import instances, protocol, table
from .graph import read_maxcut, read_solution
from .registry import INDEX, PROBLEM_DIR, ROOT, instance_path, load_index, refresh_status, save_index, target
from .verify import verify

PARADIGMS = protocol.PARADIGMS
REFERENCE_DIR = PROBLEM_DIR / "reference"
TRACKS = [
    ("all", "All instances"),
    ("literature", "Literature (G-set, Biq Mac, MQLib)"),
    ("hardware-native", "Hardware-native graphs (Pegasus, Zephyr, heavy-hex)"),
    ("qaoa", "QAOA families (3-regular, SK)"),
    ("planted", "Planted (optimum known by construction)"),
    ("gate-scale", "Gate-scale (n ≤ 156)"),
]


@dataclass
class Submission:
    id: str
    meta: dict
    cuts: dict[str, int] = field(default_factory=dict)
    times: dict[str, dict] = field(default_factory=dict)
    traj: dict[str, list[tuple[float, int]]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    runs: dict[str, list[dict]] = field(default_factory=dict)   # per instance: {seed, cut, traj, row} of every run
    source: str = "verified"
    reported: dict[str, int] = field(default_factory=dict)   # published rows: value as printed, no solution
    extra: dict[str, dict] = field(default_factory=dict)     # published rows: the results.csv row

    @property
    def is_reference(self) -> bool:
        return self.id.startswith("ref:")

    def value(self, name: str) -> int | None:
        return self.cuts[name] if name in self.cuts else self.reported.get(name)


def read_trajectory(path: Path) -> list[tuple[float, int]]:
    out = []
    fh = gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else open(path, encoding="utf-8")
    for line in fh:
        s = line.split("#", 1)[0].split()
        if len(s) >= 2:
            out.append((float(s[0]), int(float(s[1]))))
    return out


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
    trajs: dict[tuple[str, int | None], Path] = {}
    tdir = folder / "trajectories"
    if tdir.is_dir():
        for p in sorted(tdir.iterdir()):
            if p.is_file() and p.name.endswith((".traj", ".traj.gz")):
                trajs[(p.name.split(".traj")[0], None)] = p
            elif p.is_dir():
                for f in sorted(p.glob("run-*.traj*")):
                    trajs[(p.name, int(f.name[4:].split(".")[0]))] = f
    files = protocol.solution_files(folder)
    if not files:
        s.errors.append("no solutions/*.sol files")
    for name, by_seed in files.items():
        if name not in idx:
            s.errors.append(f"solutions/{name}: unknown instance '{name}'")
            continue
        if name not in graphs:
            graphs[name] = read_maxcut(instance_path(idx[name]))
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
            if ub is not None and v.cut > ub:
                s.errors.append(f"{p.relative_to(folder)}: cut {v.cut} exceeds the proven upper bound {ub} (please report!)")
                continue
            r = rows.get((name, seed))
            if r is None and seed is None:
                r = next((x for (n, _), x in rows.items() if n == name), None)
            traj = None
            if (name, seed) in trajs:
                try:
                    traj = read_trajectory(trajs[(name, seed)])
                except ValueError as e:
                    s.errors.append(f"{trajs[(name, seed)].relative_to(folder)}: {e}")
            s.runs.setdefault(name, []).append(dict(seed=seed, cut=v.cut, traj=traj, row=r or {}))
        if s.runs.get(name):
            best = max(s.runs[name], key=lambda x: x["cut"])
            s.cuts[name] = best["cut"]
            s.times[name] = dict(best["row"])
            if best["traj"] is not None:
                s.traj[name] = best["traj"]
            R = s.meta.get("runs_per_instance")
            if isinstance(R, int) and len(s.runs[name]) > R:
                s.errors.append(f"{name}: {len(s.runs[name])} runs, runs_per_instance = {R}")
    return s


def _num(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def load_reference(folder: Path, idx: dict) -> Submission:
    """A published result: meta.toml + results.csv (see the module docstring)."""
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
    for r in csv.DictReader(open(folder / "results.csv", encoding="utf-8")):
        name = r["instance"]
        if name not in idx:
            s.errors.append(f"unknown instance '{name}'")
            continue
        v = _num(r.get("value"))
        if v is None or v != int(v):
            s.errors.append(f"{name}: value must be an integer cut")
            continue
        ub = idx[name]["upper_bound"]
        if ub is not None and v > ub:
            s.errors.append(f"{name}: reported cut {int(v)} exceeds the proven upper bound {ub}")
            continue
        s.reported[name] = int(v)
        s.extra[name] = r
    return s


def load_references(idx: dict) -> list[Submission]:
    return [load_reference(d, idx) for d in sorted(REFERENCE_DIR.glob("*/*/")) if (d / "meta.toml").exists()]


def update_records(subs: list[Submission], idx: dict) -> list[str]:
    """Raise best-known values from verified cuts (earliest submission wins ties); take proven bounds."""
    changes = []
    for s in sorted(subs, key=lambda s: (str(s.meta.get("date")), s.id)):
        for name, cut in s.cuts.items():
            r = idx[name]
            if r["best_known"] is None or cut > r["best_known"]:
                changes.append(f"{name}: {r['best_known']} -> {cut} ({s.id})")
                r["best_known"], r["record_source"] = cut, s.id
        if s.meta.get("exact"):  # proven bounds from exact solvers (maintainer-reviewed)
            for name, t in s.times.items():
                ub = t.get("upper_bound")
                if name in idx and ub:
                    r, ub = idx[name], int(ub)
                    if r["upper_bound"] is None or ub < r["upper_bound"]:
                        r["upper_bound"] = ub
                        changes.append(f"{name}: upper bound {ub} ({s.id})")
    for r in idx.values():
        before = r["status"]
        refresh_status(r)
        if r["status"] == "optimal" and before != "optimal":
            changes.append(f"{r['name']}: proven optimal")
    return changes


def run_time_to_target(run: dict, tgt: int) -> float | None:
    """First time one run reached the target (None if its final cut does not reach it)."""
    if tgt is None or run["cut"] < tgt:
        return None
    if run["traj"] is not None:
        return next((t for t, c in run["traj"] if c >= tgt), None)
    v = run["row"].get("time_to_target_s") or run["row"].get("time_to_best_s")
    return float(v) if v not in (None, "") else None


def time_to_target(s: Submission, name: str, tgt: int) -> float | None:
    """Median over the runs that reach the target of the first time they reached it. Published rows: the
    declared time to reach the reported value, when that value reaches the target."""
    if s.is_reference:
        v, t = s.reported.get(name), _num((s.extra.get(name) or {}).get("time_to_best_s"))
        return t if v is not None and v >= tgt else None
    ts = [t for t in (run_time_to_target(r, tgt) for r in s.runs.get(name, [])) if t is not None]
    return statistics.median(ts) if ts else None


def timing(s: Submission, att: list[str]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for n in att:
        r = s.times.get(n) or {}
        for k, col in (("qpu", "qpu_time_s"), ("pre", "pre_time_s"), ("post", "post_time_s"), ("total", "total_time_s")):
            try:
                out.setdefault(k, []).append(float(r[col]))
            except (KeyError, TypeError, ValueError):
                pass
    return {k: v for k, v in out.items() if v}


def summarize(subs, idx, track):
    """Main table of a track (definitions in qvsc/table.py): gap scale = target; best of the R runs."""
    names = [n for n, r in idx.items() if track in r["tracks"] and (target(r) or 0) > 0]
    rows = []
    for s in subs:
        att = [n for n in names if s.value(n) is not None]
        if not att:
            continue
        tg = {n: target(idx[n]) for n in att}
        hit = [n for n in att if s.value(n) >= tg[n]]
        gaps = [max(0, tg[n] - s.value(n)) / tg[n] for n in att]
        times = [t for t in (time_to_target(s, n, tg[n]) for n in hit) if t is not None]
        runs = {n: [(r["cut"] >= tg[n], run_time_to_target(r, tg[n])) for r in s.runs[n]] for n in att
                if s.runs.get(n)}
        label = (s.meta.get("runs_label", "best reported") if s.is_reference
                 else protocol.runs_label(s.meta, (len(v) for v in runs.values())))
        rows.append(table.row(id=s.id, meta=s.meta, attempted=att, total=len(names), with_target=len(names),
                              hit=hit, gaps=gaps, times=times, source=s.source,
                              verified=s.source.startswith("verified"), runs=runs or None, runs_label=label,
                              timing=timing(s, att), link=s.meta.get("link", ""), where=s.meta.get("where", ""),
                              note=s.meta.get("note", "")))
    return table.rank(rows)


def published_vs_qvsc(subs, idx, track) -> list[dict]:
    """Each published row against the best of QvsC's own runs on exactly the instances it reports."""
    names = {n for n, r in idx.items() if track in r["tracks"] and (target(r) or 0) > 0}
    own = [s for s in subs if not s.is_reference]
    rows = []
    for x in (s for s in subs if s.is_reference):
        att = sorted(n for n in x.reported if n in names)
        if not att:
            continue
        best = {n: max((s.cuts[n] for s in own if n in s.cuts), default=None) for n in att}
        tg = {n: target(idx[n]) for n in att}
        pub = sum(x.reported[n] >= tg[n] for n in att)
        mine = sum(best[n] is not None and best[n] >= tg[n] for n in att)
        higher = sum(best[n] is None or x.reported[n] > best[n] for n in att)
        lower = sum(best[n] is not None and x.reported[n] < best[n] for n in att)
        rows.append([x.meta.get("method", x.id), len(att), f"{pub}/{len(att)}", f"{mine}/{len(att)}", higher, lower])
    return [{"title": "Published methods against QvsC's own runs, on the instances each publication reports",
             "note": "QvsC = the best run of all QvsC submissions on that instance (mostly 10 s per run). The "
                     "budgets of the published methods differ, from fractions of a second (MQLib) to hours "
                     "(MOH, BLS): see the Budget column. Published values are taken as printed, not rechecked.",
             "head": ["Published method", "Instances", "Published at target", "QvsC at target",
                      "Published higher", "QvsC higher"],
             "rows": rows}] if rows else []


def specific(subs, idx, track) -> list[dict]:
    rows = summarize(subs, idx, track)
    names = [n for n, r in idx.items() if track in r["tracks"]]
    return table.common_specific(rows) + published_vs_qvsc(subs, idx, track) + \
        table.simulator_specific(rows, names, PROBLEM_DIR / "submissions") + \
        protocol.quantum_protocol_table((s.meta.get("method", s.id), s.meta) for s in subs)


def row_link(r: dict) -> str:
    if r["id"].startswith("ref:"):
        rel = r["id"].removeprefix("ref:")
        return f"[{rel}](reference/{rel})" + (f" ([source]({r['link']}))" if r.get("link") else "")
    return f"[{r['id']}](submissions/{r['id']})"


def write_markdown(subs, idx, path: Path):
    L = ["# QvsC leaderboard: Max-Cut", "",
         "> Auto-generated by `python -m qvsc.maxcut.leaderboard` — do not edit by hand.",
         "> **Target** = the larger of the best cut verified in this repository and the best value reported in the",
         "> literature (for planted instances: the optimum known by construction). Gap of an instance =",
         "> (target − cut) / target (100% − the usual cut/target ratio). Times to target come from the trajectories.",
         ">", *table.LEGEND,
         "> How to read these numbers, with examples: [README.md](README.md#how-the-leaderboard-works).", ""]
    for track, title in TRACKS:
        rows = summarize(subs, idx, track)
        if not rows:
            continue
        L += [f"## {title}", ""] + table.markdown(rows, row_link) + [""]
        for spec in specific(subs, idx, track):
            L += table.specific_markdown(spec) + [""]
    pubs = [x for x in subs if x.is_reference]
    subs = [x for x in subs if not x.is_reference]
    L += ["## Per-instance results", "",
          "Bold: the cut reaches the target. Status: *optimal* (best known = proven bound), *best-known*,",
          "*below-reference* (no solution in this repository reaches the literature value yet), *open*.", "",
          "| Instance | Family | n | m | Weights | Target | Best verified | Upper bound | Status | "
          + " | ".join(s.meta.get("method", s.id) for s in subs) + " |",
          "|:--|:--|--:|--:|:--|--:|--:|--:|:--|" + "--:|" * len(subs)]
    for name in sorted(idx, key=lambda n: (idx[n]["family"], idx[n]["n"], n.lower())):
        r = idx[name]
        tg = target(r)
        cells = []
        for s in subs:
            v = s.cuts.get(name)
            cells.append("" if v is None else (f"**{v}**" if tg is not None and v >= tg else str(v)))
        L.append(f"| {name} | {r['family']} | {r['n']} | {r['m']} | {r['weights']} | {'' if tg is None else tg} | "
                 f"{'' if r['best_known'] is None else r['best_known']} | {'' if r['upper_bound'] is None else r['upper_bound']} | "
                 f"{r['status']} | " + " | ".join(cells) + " |")
    if pubs:
        L += ["", "## Per-instance results of published methods", "",
              "Cut as printed in the publication (no solution published, not rechecked); **bold** = at target.", "",
              "| Instance | n | Target | " + " | ".join(x.meta.get("method", x.id) for x in pubs) + " |",
              "|:--|--:|--:|" + "--:|" * len(pubs)]
        for name in sorted(idx, key=lambda n: (idx[n]["family"], idx[n]["n"], n.lower())):
            if not any(name in x.reported for x in pubs):
                continue
            tg = target(idx[name])
            cells = []
            for x in pubs:
                v = x.reported.get(name)
                cells.append("" if v is None else (f"**{v}**" if tg is not None and v >= tg else str(v)))
            L.append(f"| {name} | {idx[name]['n']} | {'' if tg is None else tg} | " + " | ".join(cells) + " |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def exact_proofs(subs, idx) -> dict[str, dict[str, float]]:
    """Optimality proofs of each instance by the QvsC exact runs (exact = true, verified, re-run): a run
    proves the optimum when the upper bound in its results.csv row equals the cut it found; the time is its
    total_time_s. Instance -> {method: seconds}."""
    out: dict[str, dict[str, float]] = {}
    for s in subs:
        if not s.meta.get("exact") or not s.source.startswith("verified, re-run"):
            continue
        for name, runs in s.runs.items():
            for run in runs:
                ub, t = _num(run["row"].get("upper_bound")), _num(run["row"].get("total_time_s"))
                if ub is not None and t is not None and run["cut"] >= ub:
                    m = s.meta.get("method", s.id)
                    out.setdefault(name, {})[m] = min(t, out.get(name, {}).get(m, t))
    return out


def target_status(r: dict) -> str:
    """How the target of an instance is known: the planted optimum, a proven upper bound reached by a cut,
    a cut with no proof, or a literature value that no cut in this repository reaches."""
    if "construction" in (r.get("reference_source") or ""):
        return "optimum by construction (planted)"
    return {"optimal": "optimum proved by a QvsC exact run", "best-known": "best known",
            "below-reference": "literature value, not reached here"}.get(r["status"], r["status"])


def families(subs, idx) -> dict[str, dict]:
    """Per-family summary for INSTANCES.md (qvsc/instances.py)."""
    return instances.families(idx, lambda sub, track: summarize(subs, sub, track), lambda r: [r["family"]],
                              status_of=target_status, proofs=exact_proofs(subs, idx))


def write_site(subs, idx, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    data = {"problem": "maxcut",
            "title": "Max-Cut",
            "track_titles": dict(TRACKS),
            "tracks": {t: summarize(subs, idx, t) for t, _ in TRACKS},
            "specific": {t: specific(subs, idx, t) for t, _ in TRACKS},
            "families": families(subs, idx),
            "instances": {n: {**r, "target": target(r)} for n, r in idx.items()},
            "submissions": {s.id: {"meta": s.meta, "cuts": s.cuts, "reported": s.reported, "source": s.source}
                            for s in subs}}
    (folder / "maxcut.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args(argv)
    idx = load_index()
    graphs: dict = {}
    folders = sorted(f for f in (PROBLEM_DIR / "submissions").iterdir() if f.is_dir()) \
        if (PROBLEM_DIR / "submissions").exists() else []
    subs = [load_submission(f, idx, graphs) for f in folders]
    subs += load_references(idx)
    bad = [s for s in subs if s.errors]
    for s in subs:
        status = "INVALID" if s.errors else "ok"
        if s.is_reference:
            print(f"[{status}] {s.id}: {len(s.reported)} reported cuts")
        else:
            print(f"[{status}] {s.id}: {len(s.cuts)} instances, {sum(len(v) for v in s.runs.values())} verified cuts")
        for err in s.errors:
            print("    -", err)
        for w in s.warnings:
            print("    warning:", w)
    if bad:
        return 1
    for c in update_records(subs, idx):
        print("record:", c)
    if a.check:
        return 0
    save_index(idx, INDEX)
    write_markdown(subs, idx, PROBLEM_DIR / "LEADERBOARD.md")
    write_site(subs, idx, ROOT / "docs" / "data")
    print("wrote problems/maxcut/LEADERBOARD.md and docs/data/maxcut.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
