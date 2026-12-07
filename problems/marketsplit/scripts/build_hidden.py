"""Generate the hidden Market Split instances (maintainers only).

    QVSC_MS_SECRET=... python problems/marketsplit/scripts/build_hidden.py --private DIR

72 instances msh_<m>_<D>_<k>: m = 10..15, n = 10(m-1), D = 50, 100, 200, k = 000..003, generated with
qvsc/marketsplit/generators.py (the recipe QOBLIB used for its instances with m >= 8). The seed of
each instance is int(SHA-256(secret + ":" + name)); the secret lives outside the repository.

Writes problems/marketsplit/instances/hidden/<name>.dat.gz and hidden.csv (with the SHA-256 of each
planted solution file, so that the solution can be published and checked later), adds the rows to
index.csv, and writes the planted solutions to DIR/<name>.sol, which must NOT be committed.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from qvsc.marketsplit.generators import planted  # noqa: E402
from qvsc.marketsplit.instance import format_instance, format_solution  # noqa: E402
from qvsc.marketsplit.registry import HIDDEN, INDEX, INSTANCE_DIR, ROOT, load_hidden, load_index, save_index, tracks_for  # noqa: E402

MS = range(10, 16)
DS = (50, 100, 200)
K = 4


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--private", required=True, type=Path, help="folder for the planted solutions (outside the repo)")
    a = ap.parse_args(argv)
    secret = os.environ.get("QVSC_MS_SECRET")
    if not secret:
        sys.exit("QVSC_MS_SECRET is not set")
    if ROOT in a.private.resolve().parents:
        sys.exit("--private must be outside the repository")
    a.private.mkdir(parents=True, exist_ok=True)
    out = INSTANCE_DIR / "hidden"
    out.mkdir(parents=True, exist_ok=True)
    idx = load_index() if INDEX.exists() else {}
    found = {n: r.get("found_by", "") for n, r in load_hidden().items()}   # kept across rebuilds
    rows = []
    for m in MS:
        for D in DS:
            for k in range(K):
                name = f"msh_{m:02d}_{D:03d}_{k:03d}"
                seed = int(hashlib.sha256(f"{secret}:{name}".encode()).hexdigest(), 16)
                n = 10 * (m - 1)
                inst, x = planted(m, n, D, random.Random(seed))
                text = format_instance(inst, [
                    f"QvsC hidden Market Split instance {name}: m = {m}, n = {n}, D = {D}.",
                    "Generated with qvsc/marketsplit/generators.py (QOBLIB recipe for m >= 8) from a secret seed.",
                    "Feasible by construction; the planted solution is secret (SHA-256 in hidden.csv).",
                    "License: CC BY 4.0, QvsC (github.com/qvsc-bench/qvsc)."])
                raw = text.encode("ascii")
                with gzip.GzipFile(out / f"{name}.dat.gz", "wb", mtime=0) as fh:
                    fh.write(raw)
                sol = format_solution(x).encode("ascii")
                (a.private / f"{name}.sol").write_bytes(sol)
                rows.append(dict(name=name, m=m, n=n, D=D, solution_sha256=hashlib.sha256(sol).hexdigest(),
                                 found_by=found.get(name, "")))
                idx[name] = dict(name=name, family="hidden", m=m, n=n, D=D, tracks=tracks_for("hidden", ""),
                                 generator="planted", blind="", blind_source="",
                                 sha256=hashlib.sha256(raw).hexdigest())
    with open(HIDDEN, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    save_index(idx)
    print(f"wrote {len(rows)} hidden instances; planted solutions in {a.private}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
