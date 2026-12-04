"""The Market Split instance registry: problems/marketsplit/instances/index.csv.

Two families
    qoblib   the 156 instances of QOBLIB (01-marketsplit), copied byte for byte (gzipped):
             m = 3..15 rows, n = 10(m-1) columns, coefficient range D = 50, 100, 200, 4 per (m, D).
             For m <= 7 they are random instances (Cornuejols-Dawande type) that QOBLIB checked to be
             feasible; for m >= 8 they were generated with a planted solution, which QOBLIB publishes
             (it is also written in the instance file).
    hidden   72 instances of QvsC (m = 10..15, D = 50, 100, 200, 4 per (m, D)) generated with the same
             recipe (qvsc/marketsplit/generators.py) from a secret seed: the planted solution is not
             public, only its SHA-256 (hidden.csv).

Every instance is feasible, so every instance has a target: a solution x with A x = b.

Columns
    name, family, m, n, D
    tracks        ';'-separated tracks the instance belongs to (see TRACKS)
    generator     random (QOBLIB m <= 7) | planted
    blind         for qoblib: 'yes' if a solution found without the planted one was published in
                  QOBLIB before QvsC imported it (QOBLIB/01-marketsplit/solutions), else 'no'
    blind_source  where that solution comes from
    sha256        SHA-256 of the uncompressed instance file
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBLEM_DIR = ROOT / "problems" / "marketsplit"
INSTANCE_DIR = PROBLEM_DIR / "instances"
INDEX = INSTANCE_DIR / "index.csv"
HIDDEN = INSTANCE_DIR / "hidden.csv"
REFERENCE_DIR = PROBLEM_DIR / "reference"
FIELDS = ["name", "family", "m", "n", "D", "tracks", "generator", "blind", "blind_source", "sha256"]

TRACKS = [
    ("qoblib", "QOBLIB, all 156 instances (m = 3–15)"),
    ("solved", "QOBLIB, solved blind (115 instances, m = 3–12)"),
    ("open", "QOBLIB, not yet solved blind (41 instances, m = 12–15)"),
    ("hidden", "Hidden planted (72 instances, m = 10–15, solution secret)"),
]


def instance_path(name: str, family: str | None = None) -> Path:
    family = family or ("hidden" if name.startswith("msh_") else "qoblib")
    return INSTANCE_DIR / family / f"{name}.dat.gz"


def tracks_for(family: str, blind: str) -> list[str]:
    if family == "hidden":
        return ["hidden"]
    return ["qoblib", "solved" if blind == "yes" else "open"]


def load_index(path: Path = INDEX) -> dict[str, dict]:
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            for k in ("m", "n", "D"):
                r[k] = int(r[k])
            r["tracks"] = r["tracks"].split(";") if r["tracks"] else []
            out[r["name"]] = r
    return out


def save_index(rows: dict[str, dict], path: Path = INDEX) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for name in sorted(rows, key=lambda s: (rows[s]["family"] != "qoblib", s)):
            r = dict(rows[name])
            r["tracks"] = ";".join(r["tracks"])
            w.writerow({k: r.get(k, "") for k in FIELDS})


def load_hidden(path: Path = HIDDEN) -> dict[str, dict]:
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["name"]: r for r in csv.DictReader(fh)}
