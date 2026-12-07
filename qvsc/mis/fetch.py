"""Download the MIS instances that QvsC indexes but does not redistribute.

    python -m qvsc.mis.fetch            # write the missing files, check every hash

The graphs of Rava, Michielsen & Montanez-Barrera (arXiv:2511.22967) come from a repository without a
licence, so QvsC does not copy them: this script downloads each problem file at a pinned commit,
rebuilds the graph exactly as problems/mis/scripts/import_rydberg.py does (square-lattice sites, edges
between nearest and diagonal neighbours, checked against the edge list of the file) and checks it
against the hash in problems/mis/instances/rydberg-udg/FETCH.csv.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request

from .graph import Graph, graph_hash, write_dimacs
from .registry import PROBLEM_DIR

JUELICH_REPO = "alejomonbar/Benchmarking-neutral-atom-QPUs"
JUELICH_COMMIT = "5a2d68444d0dd21e9394209e436a58cf718fb8fb"
FOLDER = PROBLEM_DIR / "instances" / "rydberg-udg"


def king_edges(coords):
    idx = {c: i for i, c in enumerate(coords)}
    edges = set()
    for i, (x, y) in enumerate(coords):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                j = idx.get((x + dx, y + dy))
                if j is not None and j != i:
                    edges.add((min(i, j), max(i, j)))
    return sorted(edges)


def juelich_graph(n: int) -> tuple[Graph, list]:
    url = f"https://raw.githubusercontent.com/{JUELICH_REPO}/{JUELICH_COMMIT}/Data/Problems/{n}.json"
    with urllib.request.urlopen(url, timeout=60) as r:
        p = json.loads(r.read())
    coords = [tuple(c) for c in p["pos"]]
    edges = king_edges(coords)
    if sorted(tuple(sorted(e)) for e in p["edges"]) != edges:
        raise SystemExit(f"{url}: the edge list is not the nearest/diagonal-neighbour graph of the sites")
    return Graph(len(coords), edges), coords


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="download even when the file exists")
    a = ap.parse_args(argv)
    rows = list(csv.DictReader(open(FOLDER / "FETCH.csv", encoding="utf-8")))
    for r in rows:
        path = FOLDER / f"{r['name']}.gph.gz"
        if path.exists() and not a.force:
            continue
        n = int(r["name"].rsplit("-", 1)[1])
        g, coords = juelich_graph(n)
        if graph_hash(g) != r["sha256"]:
            raise SystemExit(f"{r['name']}: hash mismatch (upstream file changed?)")
        write_dimacs(g, path, [f"Rava, Michielsen & Montanez-Barrera 2025, Data/Problems/{n}.json",
                               f"source: https://github.com/{JUELICH_REPO} (commit {JUELICH_COMMIT})",
                               "licence: none stated upstream; downloaded by python -m qvsc.mis.fetch, not redistributed",
                               "graph: square-lattice sites, edges between nearest and diagonal neighbours",
                               "sites (vertex x y): " + " ".join(f"{i + 1}:{x},{y}" for i, (x, y) in enumerate(coords))])
        print(f"fetched {r['name']}")
    print(f"{len(rows)} instances checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
