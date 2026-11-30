"""Merge partial LABS submission folders (e.g. the artifacts of the labs-baselines workflow).

    python problems/labs/scripts/merge_runs.py PART_DIR [PART_DIR ...] --out problems/labs/submissions

Every PART_DIR contains submission folders with the same names; results.csv rows are concatenated and
solutions/<instance>.sol keeps the lowest-energy sequence. submission.toml is taken from the first part.
"""

from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from qvsc.labs.sequence import energy, read_solution  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for part in a.parts:
        for sub in sorted(p for p in part.iterdir() if p.is_dir()):
            dst = a.out / sub.name
            (dst / "solutions").mkdir(parents=True, exist_ok=True)
            if not (dst / "submission.toml").exists():
                shutil.copy(sub / "submission.toml", dst / "submission.toml")
            res = sub / "results.csv"
            if res.exists():
                rows = list(csv.DictReader(open(res, encoding="utf-8")))
                out = dst / "results.csv"
                new = not out.exists()
                with open(out, "a", newline="", encoding="utf-8") as fh:
                    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else [], lineterminator="\n")
                    if new and rows:
                        w.writeheader()
                    w.writerows(rows)
            for sol in (sub / "solutions").glob("*.sol"):
                d = dst / "solutions" / sol.name
                if not d.exists() or energy(read_solution(sol)) < energy(read_solution(d)):
                    shutil.copy(sol, d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
