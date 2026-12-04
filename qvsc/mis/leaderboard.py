"""Validate every submission and build the static leaderboard.

    python -m qvsc.mis.leaderboard --check      # CI on pull requests: validate only
    python -m qvsc.mis.leaderboard              # validate, update records, write LEADERBOARD.md + docs/data/mis.json

A submission is a folder problems/mis/submissions/<YYYY-MM-DD>_<method>_<team>/ containing
submission.toml, solutions/<instance>.sol and optionally results.csv (timings).
Sizes are always recomputed from the solution files: reported numbers are never trusted.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import table
from .graph import read_dimacs, read_solution
from .registry import INDEX, PROBLEM_DIR, ROOT, instance_path, load_index, save_index
from .verify import verify

REQUIRED = ["method", "authors", "paradigm", "date", "hardware", "time_limit_s"]
PARADIGMS = {"classical", "quantum", "hybrid"}
TRACKS = [
    ("all", "All instances"),
    ("quantum-scale", "Quantum-scale (n ≤ 128)"),
    ("review-qbench", "Quantum benchmark set of Marino, Buffoni & Zavalnij (2026)"),
    ("review-evil", "EVIL set"),
]


@dataclass
class Submission:
    id: str
    meta: dict
    sizes: dict[str, int] = field(default_factory=dict)
    times: dict[str, dict] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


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
    for k in REQUIRED:
        if k not in s.meta:
            s.errors.append(f"submission.toml: missing field '{k}'")
    if s.meta.get("paradigm") not in PARADIGMS:
        s.errors.append(f"submission.toml: paradigm must be one of {sorted(PARADIGMS)}")
    sols = sorted((folder / "solutions").glob("*.sol"))
    if not sols:
        s.errors.append("no solutions/*.sol files")
    for p in sols:
        name = p.stem
        if name not in idx:
            s.errors.append(f"{p.name}: unknown instance '{name}'")
            continue
        if name not in graphs:
            graphs[name] = read_dimacs(instance_path(idx[name]))
        try:
            v = verify(graphs[name], read_solution(p))
        except ValueError as e:
            s.errors.append(str(e))
            continue
        if not v.valid:
            s.errors.append(f"{p.name}: " + "; ".join(v.errors[:3]))
            continue
        ub = idx[name]["upper_bound"]
        if ub is not None and v.size > ub:
            s.errors.append(f"{p.name}: size {v.size} exceeds the proven upper bound {ub} (please report!)")
            continue
        s.sizes[name] = v.size
    res = folder / "results.csv"
    if res.exists():
        for r in csv.DictReader(open(res, encoding="utf-8")):
            s.times[r["instance"]] = r
    return s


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


def time_to_target(s: Submission, name: str) -> float | None:
    """time_to_best_s of results.csv, used only when the reported size is the verified one (the time
    then refers to the solution that reached the target)."""
    t = s.times.get(name) or {}
    try:
        if int(t.get("reported_size") or -1) != s.sizes[name] or t.get("time_to_best_s") in (None, ""):
            return None
        return float(t["time_to_best_s"])
    except ValueError:
        return None


def summarize(subs, idx, track):
    """Main table of a track (definitions in qvsc/table.py): target = best-known size, gap scale = target."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    rows = []
    for s in subs:
        att = [n for n in names if n in s.sizes]
        if not att:
            continue
        hit = [n for n in att if s.sizes[n] >= idx[n]["best_known"]]
        gaps = [(idx[n]["best_known"] - s.sizes[n]) / idx[n]["best_known"] for n in att]
        times = [t for t in (time_to_target(s, n) for n in hit) if t is not None]
        rows.append(table.row(id=s.id, meta=s.meta, attempted=att, total=len(names), with_target=len(names),
                              hit=hit, gaps=gaps, times=times))
    return table.rank(rows)


def specific(idx, track) -> list[dict]:
    """MIS-specific table of a track: how many targets are proven optima."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    opt = sum(idx[n]["status"] == "optimal" for n in names)
    return [{"title": "Targets of this track", "head": ["Target", "Instances"],
             "rows": [["proven optimum (best known = proven upper bound)", opt],
                      ["best known, optimality open", len(names) - opt]]}]


def write_markdown(subs, idx, path: Path):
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
        L += [f"## {title}", ""] + table.markdown(rows, lambda r: f"[{r['id']}](submissions/{r['id']})") + [""]
        for spec in specific(idx, track):
            L += table.specific_markdown(spec) + [""]
    L += ["## Specific to MIS: proven optima", "",
          f"{cs['optimal']} of {cs['instances']} instances have a proven optimum (best known = proven upper bound); "
          f"{cs['open']} are open. Sources of the proofs (an instance proved by several sources counts once for each):", "",
          "| Source | Instances |", "|:--|--:|"]
    L += [f"| {k} | {v} |" for k, v in sorted(cs["by_source"].items(), key=lambda kv: -kv[1])]
    L.append("")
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
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_site(subs, idx, folder: Path):
    """Write the data the landing page (docs/index.html) renders. The page itself is static."""
    folder.mkdir(parents=True, exist_ok=True)
    data = {"problem": "mis",
            "title": "Maximum Independent Set",
            "track_titles": dict(TRACKS),
            "certification": certification_summary(idx),
            "tracks": {t: summarize(subs, idx, t) for t, _ in TRACKS},
            "specific": {t: specific(idx, t) for t, _ in TRACKS},
            "instances": idx,
            "submissions": {s.id: {"meta": s.meta, "sizes": s.sizes} for s in subs}}
    (folder / "mis.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args(argv)
    idx = load_index()
    graphs: dict = {}
    subs = [load_submission(f, idx, graphs) for f in sorted((PROBLEM_DIR / "submissions").iterdir()) if f.is_dir()]
    bad = [s for s in subs if s.errors]
    for s in subs:
        status = "INVALID" if s.errors else "ok"
        print(f"[{status}] {s.id}: {len(s.sizes)} verified solutions")
        for err in s.errors:
            print("    -", err)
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
    write_markdown(subs, idx, PROBLEM_DIR / "LEADERBOARD.md")
    write_site(subs, idx, ROOT / "docs" / "data")
    print("wrote problems/mis/LEADERBOARD.md and docs/data/mis.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
