"""Merge extra independent runs (one folder per seed) into an existing MIS or Max-Cut submission.

    python scripts/merge_seed_runs.py mis    RUN_DIR [RUN_DIR ...] --into problems/mis/submissions/<name> --note "..."
    python scripts/merge_seed_runs.py maxcut RUN_DIR [RUN_DIR ...] --into problems/maxcut/submissions/<name> --note "..."

Each RUN_DIR is the output of one seed (problems/<problem>/scripts/run_baselines.py, or
problems/mis/kamis/run_kamis.py, possibly split in shards of the same seed): results.csv, solutions/<instance>.sol
and, for Max-Cut, trajectories/<instance>.traj, plus cpu.txt (the CPU model of the machine that ran it).

The submission is rewritten to the layout of several runs per instance (METRICS.md, The evaluation protocol):

    solutions/<instance>/seed-<k>.sol.gz         every run, gzipped (the existing run becomes its own seed, 1)
    trajectories/<instance>/seed-<k>.traj.gz     Max-Cut
    results.csv                                  one row per run, with a column cpu

Nothing is recomputed here: the leaderboard verifies every file afterwards.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import shutil
from pathlib import Path


def gz_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    if src.suffix == ".gz":
        data = gzip.decompress(data)
    with gzip.GzipFile(dst, "wb", mtime=0) as fh:   # mtime=0: the same run gives the same bytes
        fh.write(data)


def seed_of(rows: list[dict]) -> int:
    seeds = {int(r["seed"]) for r in rows if (r.get("seed") or "").strip()}
    if len(seeds) != 1:
        raise SystemExit(f"expected one seed per run folder, found {sorted(seeds)}")
    return seeds.pop()


def to_seed_layout(sub: Path, kinds: list[tuple[str, str]]) -> None:
    """Move flat files <instance><ext> to <instance>/seed-<k><ext>.gz, k from results.csv."""
    rows = list(csv.DictReader(open(sub / "results.csv", encoding="utf-8")))
    seed = {r["instance"]: int(r["seed"]) if (r.get("seed") or "").strip() else 1 for r in rows}
    for folder, ext in kinds:
        d = sub / folder
        if not d.is_dir():
            continue
        for p in sorted(d.glob(f"*{ext}")):
            name = p.name[: -len(ext)]
            gz_copy(p, d / name / f"seed-{seed.get(name, 1)}{ext}.gz")
            p.unlink()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("problem", choices=["mis", "maxcut"])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--into", type=Path, required=True)
    ap.add_argument("--note", default="", help="comment line added to submission.toml")
    a = ap.parse_args(argv)
    kinds = [("solutions", ".sol")] + ([("trajectories", ".traj")] if a.problem == "maxcut" else [])

    sub = a.into
    old = list(csv.DictReader(open(sub / "results.csv", encoding="utf-8")))
    fields = list(old[0].keys())
    if "cpu" not in fields:
        fields.append("cpu")
    to_seed_layout(sub, kinds)
    have = {(r["instance"], r.get("seed")) for r in old}
    new = []
    for run in a.runs:
        rows = list(csv.DictReader(open(run / "results.csv", encoding="utf-8")))
        if not rows:
            continue
        k = seed_of(rows)
        cpu = (run / "cpu.txt").read_text().strip() if (run / "cpu.txt").exists() else ""
        for r in rows:
            if (r["instance"], str(k)) in have:
                raise SystemExit(f"{run}: {r['instance']} seed {k} is already in {sub}")
            r = {f: r.get(f, "") for f in fields}
            r["cpu"] = r.get("cpu") or cpu
            new.append(r)
            for folder, ext in kinds:
                src = run / folder / f"{r['instance']}{ext}"
                if src.exists():
                    gz_copy(src, sub / folder / r["instance"] / f"seed-{k}{ext}.gz")
    rows = old + new
    rows.sort(key=lambda r: (r["instance"].lower(), int(r["seed"] or 0)))
    with open(sub / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    if a.note:
        toml = sub / "submission.toml"
        toml.write_text(toml.read_text(encoding="utf-8").rstrip("\n") + f"\n# {a.note}\n", encoding="utf-8")
    print(f"{sub}: {len(old)} runs kept, {len(new)} runs added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
