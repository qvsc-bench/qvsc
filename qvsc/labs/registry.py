"""The LABS instance registry: problems/labs/instances/index.csv.

An instance is a sequence length. Two families:
    labs-N        the full problem, N = 3..128
    labs-skew-N   the skew-symmetric subproblem (odd N only), N = 3..127

Columns
    best_known        lowest energy backed by a sequence in this repository (references.csv or a
                      submission; verified by CI)
    status            optimal (proven in the literature) | best-known
    optimum_source    who proved optimality (empty for best-known)
    record_source     where the best-known sequence comes from
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBLEM_DIR = ROOT / "problems" / "labs"
INDEX = PROBLEM_DIR / "instances" / "index.csv"
REFERENCES = PROBLEM_DIR / "instances" / "references.csv"
FIELDS = ["name", "family", "n", "tracks", "best_known", "merit_factor", "status",
          "optimum_source", "record_source"]


def instance_name(n: int, skew: bool = False) -> str:
    return f"labs-skew-{n}" if skew else f"labs-{n}"


def parse_name(name: str) -> tuple[int, bool]:
    """'labs-64' -> (64, False); 'labs-skew-65' -> (65, True). Raises ValueError otherwise."""
    parts = name.split("-")
    if len(parts) == 2 and parts[0] == "labs" and parts[1].isdigit():
        return int(parts[1]), False
    if len(parts) == 3 and parts[:2] == ["labs", "skew"] and parts[2].isdigit():
        return int(parts[2]), True
    raise ValueError(f"not a LABS instance name: {name!r}")


def load_index(path: Path = INDEX) -> dict[str, dict]:
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            r["n"] = int(r["n"])
            r["best_known"] = int(r["best_known"]) if r["best_known"] else None
            r["tracks"] = r["tracks"].split(";") if r["tracks"] else []
            out[r["name"]] = r
    return out


def save_index(rows: dict[str, dict], path: Path = INDEX) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for name in sorted(rows, key=lambda s: (rows[s]["family"], rows[s]["n"])):
            r = dict(rows[name])
            r["tracks"] = ";".join(r["tracks"])
            r["best_known"] = "" if r["best_known"] is None else r["best_known"]
            r["merit_factor"] = "" if r["best_known"] == "" else f"{r['n'] ** 2 / (2 * int(r['best_known'])):.4f}"
            w.writerow({k: r.get(k, "") for k in FIELDS})


def load_references(path: Path = REFERENCES) -> list[dict]:
    """One row per literature sequence: instance, energy, sequence ('+-'), source."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["energy"] = int(r["energy"])
    return rows
