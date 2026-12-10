"""Build the two reported MQLib rows of the Max-Cut leaderboard from MQLib's published results.

    python problems/maxcut/scripts/import_mqlib.py PATH/TO/results.csv

results.csv is the file inside data/results.zip of https://github.com/MQLib/MQLib (columns timestamp,
graphname, heuristic, seed, limit, objective: one row per heuristic, instance and seed, final objective
after the per-instance time limit). It is not redistributed here. Instances are matched through the column
mqlib_key of problems/maxcut/instances/references.csv. Writes

    reference/literature/mqlib-best/results.csv        best over all heuristics and seeds
    reference/literature/mqlib-burer2002/results.csv   best and mean of BURER2002 over its seeds

The meta.toml files of the two rows are kept by hand.
"""

from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

DIR = Path(__file__).resolve().parents[1]
OUT = DIR / "reference" / "literature"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", type=Path, help="results.csv from MQLib's data/results.zip")
    a = ap.parse_args(argv)
    names = {r["mqlib_key"]: r["name"] for r in csv.DictReader(open(DIR / "instances" / "references.csv",
                                                                       encoding="utf-8")) if r["mqlib_key"]}
    best: dict[str, tuple[int, str]] = {}
    burer: dict[str, list[int]] = defaultdict(list)
    limit: dict[str, str] = {}
    heur: dict[str, set] = defaultdict(set)
    for r in csv.DictReader(open(a.results, encoding="utf-8")):
        k = r["graphname"]
        if k not in names:
            continue
        v = int(float(r["objective"]))
        limit[k] = r["limit"]
        heur[k].add(r["heuristic"])
        if k not in best or v > best[k][0]:
            best[k] = (v, r["heuristic"])
        if r["heuristic"] == "BURER2002":
            burer[k].append(v)
    missing = sorted(set(names) - set(best))
    if missing:
        raise SystemExit(f"no MQLib result for {len(missing)} instances: {missing[:5]}")
    order = sorted(best, key=lambda k: names[k])
    with open(OUT / "mqlib-best" / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instance", "mqlib_key", "value", "best_heuristic", "heuristics", "runs", "limit_s"])
        for k in order:
            w.writerow([names[k], k, best[k][0], best[k][1], len(heur[k]), 5 * len(heur[k]), limit[k]])
    with open(OUT / "mqlib-burer2002" / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instance", "mqlib_key", "value", "mean", "runs", "limit_s"])
        for k in order:
            if burer[k]:
                w.writerow([names[k], k, max(burer[k]), round(statistics.fmean(burer[k]), 2), len(burer[k]), limit[k]])
    print(f"{len(order)} instances; median limit {statistics.median(float(x) for x in limit.values()):.3g} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
