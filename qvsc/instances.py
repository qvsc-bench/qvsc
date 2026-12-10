"""Per-family summary of the instances of a track: the numbers that INSTANCES.md tabulates.

Every leaderboard calls families() with its own summarize(), so the numbers of a family are those of the
main table of the leaderboard (same targets, best of R runs, median time to target over the instances at
target), computed on the instances of that family only. The result goes into docs/data/<track>.json under
"families"; scripts/instances_report.py turns it into the tables of INSTANCES.md.

A group is any set of instances: a family of index.csv, or a part of one (one source of the Rydberg graphs,
one EVIL gadget). groups_of(row) returns the groups of an instance, so an instance can be in several
(the whole family and its part).
"""
from __future__ import annotations

import statistics
from collections import Counter

ROW_KEYS = ("id", "method", "paradigm", "paradigm_label", "source", "measured", "hits", "attempted",
            "with_target", "tts", "tts_n", "runs", "n_runs", "time_resolution")


def compact(r: dict) -> dict:
    """The fields of a main-table row that INSTANCES.md uses."""
    return {k: r.get(k) for k in ROW_KEYS}


def best_classical(rows: list[dict], measured: bool) -> dict | None:
    """First classical row of a ranked main table (table.rank: most instances at target, then smallest gap,
    then shortest median time) whose times QvsC measured (measured=True: verified, re-run) or not
    (published rows and recomputed submissions)."""
    for r in rows:
        if r.get("paradigm") == "classical" and bool(r.get("measured")) == measured:
            return compact(r)
    return None


def proof_summary(names: list[str], proofs: dict[str, dict[str, float]]) -> dict:
    """Instances of a group whose optimum a QvsC exact run proved: how many, the median and largest time of the
    fastest proof of each instance, and the same for each exact solver (proofs: instance -> {method: seconds})."""
    def stats(ts):
        ts = sorted(ts)
        return dict(proved=len(ts), median=statistics.median(ts) if ts else None, max=ts[-1] if ts else None)
    got = {n: proofs[n] for n in names if proofs.get(n)}
    methods = sorted({m for v in got.values() for m in v})
    return dict(**stats([min(v.values()) for v in got.values()]),
                solvers={m: stats([v[m] for v in got.values() if m in v]) for m in methods})


def families(idx: dict, summarize, groups_of, size_of=lambda r: r["n"], status_of=lambda r: r.get("status", ""),
             proofs: dict[str, dict[str, float]] | None = None) -> dict[str, dict]:
    """Summary of every group of instances.

    summarize(sub_index, track) is the leaderboard's main-table function, called on a copy of the index
    restricted to the group (its only track is "group:<name>"). proofs maps an instance to {method: seconds}
    of the QvsC exact runs that proved its optimum, for the problems where proving is a separate step.
    """
    groups: dict[str, list[str]] = {}
    for name, r in idx.items():
        for g in groups_of(r):
            groups.setdefault(g, []).append(name)
    out = {}
    for g in sorted(groups):
        names = sorted(groups[g])
        key = "group:" + g
        rows = summarize({n: {**idx[n], "tracks": [key]} for n in names}, key)
        sizes = [size_of(idx[n]) for n in names]
        out[g] = dict(instances=len(names), size=[min(sizes), max(sizes)],
                      status=dict(sorted(Counter(status_of(idx[n]) for n in names).items())),
                      classical=best_classical(rows, True), reported=best_classical(rows, False),
                      classical_rows=sum(r.get("paradigm") == "classical" and bool(r.get("measured")) for r in rows),
                      classical_all=sum(r.get("paradigm") == "classical" and bool(r.get("measured"))
                                        and r["hits"] == r["with_target"] for r in rows),
                      quantum=[compact(r) for r in rows if r.get("paradigm") in ("quantum", "hybrid")],
                      proof=proof_summary(names, proofs) if proofs is not None else None)
    return out
