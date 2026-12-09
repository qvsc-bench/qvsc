"""Evaluation protocol shared by every problem of QvsC: what a submission must declare, how its runs
are laid out on disk, and which Source label its row gets. METRICS.md explains the rules in words;
CONTRIBUTING.md shows a complete submission.toml.

A submission folder:

    submission.toml                     [submission], [submission.environment], [submission.quantum]
    results.csv                         one row per run: instance, seed, value, times
    solutions/<instance>.sol            one run per instance (R = 1), or
    solutions/<instance>/seed-<k>.sol   one file per run (R > 1); every file may be gzipped (.sol.gz)

Published results (problems/<problem>/reference/...) are not submissions: they keep their meta.toml,
whose fields are shown as they are; a protocol field not transcribed from the paper reads "–".
"""

from __future__ import annotations

import re
from pathlib import Path

PARADIGMS = {"classical", "quantum", "hybrid"}
REQUIRED = ["method", "authors", "paradigm", "date", "hardware", "time_limit_s", "runs_per_instance",
            "deterministic", "code"]
ENVIRONMENT = ["cpu", "threads"]                     # [submission.environment]; gpu, ram_gb, os, compiler optional
QUANTUM = ["device", "shots_per_run", "schedule", "error_mitigation", "parameter_training",
           "classical_preprocessing", "classical_postprocessing"]   # [submission.quantum], quantum and hybrid
PARAMETER_TRAINING = {"per-instance", "transferred", "none"}
MIN_RUNS = 10                                        # stochastic methods: below this the row says so
MAINTAINERS = ("QvsC maintainers", "QvsC baselines")   # author names of QvsC's own runs

def check_meta(meta: dict) -> tuple[list[str], list[str]]:
    """Errors and warnings of the [submission] table of a submission.toml."""
    err, warn = [], []
    for k in REQUIRED:
        if k not in meta:
            err.append(f"submission.toml: missing field '{k}'")
    if meta.get("paradigm") not in PARADIGMS:
        err.append(f"submission.toml: paradigm must be one of {sorted(PARADIGMS)}")
    R = meta.get("runs_per_instance")
    if R is not None and (not isinstance(R, int) or R < 1):
        err.append("submission.toml: runs_per_instance must be an integer >= 1")
    det = meta.get("deterministic")
    if det is not None and not isinstance(det, bool):
        err.append("submission.toml: deterministic must be true or false")
    if det is True and isinstance(R, int) and R != 1:
        err.append("submission.toml: a deterministic method has runs_per_instance = 1")
    if det is False and isinstance(R, int) and R < MIN_RUNS:
        warn.append(f"stochastic method with {R} run(s) per instance (the protocol asks for at least {MIN_RUNS}): "
                    "the Runs column shows it")
    env = meta.get("environment")
    if not isinstance(env, dict):
        err.append("submission.toml: missing table [submission.environment]")
    else:
        for k in ENVIRONMENT:
            if k not in env:
                err.append(f"submission.toml: [submission.environment] missing field '{k}'")
    if meta.get("paradigm") in ("quantum", "hybrid"):
        q = meta.get("quantum")
        if not isinstance(q, dict):
            err.append("submission.toml: quantum and hybrid submissions need a [submission.quantum] table")
        else:
            for k in QUANTUM:
                if k not in q:
                    err.append(f"submission.toml: [submission.quantum] missing field '{k}'")
            if "parameter_training" in q and q["parameter_training"] not in PARAMETER_TRAINING:
                err.append(f"submission.toml: parameter_training must be one of {sorted(PARAMETER_TRAINING)}")
    if meta.get("rerun_by_qvsc") and not (isinstance(meta.get("authors"), list) and len(meta["authors"]) == 1
                                          and meta["authors"][0] in MAINTAINERS):
        err.append("submission.toml: rerun_by_qvsc is set by the maintainers, only on their own runs")
    return err, warn


def source(meta: dict) -> str:
    """Source label of a submission (published results carry their own, in meta.toml)."""
    return "verified, re-run" if meta.get("rerun_by_qvsc") else "verified"


def solution_files(folder: Path, suffix: str = ".sol") -> dict[str, dict[int | None, Path]]:
    """{instance: {seed: path}} of a submission's solutions/ folder. A flat <instance>.sol has seed None
    (the seed, if any, is in results.csv)."""
    out: dict[str, dict[int | None, Path]] = {}
    sol = folder / "solutions"
    if not sol.is_dir():
        return out
    for p in sorted(sol.iterdir()):
        if p.is_file() and (p.name.endswith(suffix) or p.name.endswith(suffix + ".gz")):
            name = p.name[: -len(suffix + ".gz")] if p.name.endswith(".gz") else p.name[: -len(suffix)]
            out.setdefault(name, {})[None] = p
        elif p.is_dir():
            for f in sorted(p.iterdir()):
                m = re.match(rf"^seed-(\d+){re.escape(suffix)}(\.gz)?$", f.name)
                if m:
                    out.setdefault(p.name, {})[int(m.group(1))] = f
    return out


def runs_label(meta: dict, counts) -> str:
    """Runs column of a submission: the runs per instance found in the folder (counts: one per instance)."""
    if meta.get("deterministic"):
        return "1 (deterministic)"
    counts = list(counts) or [1]
    lo, hi = min(counts), max(counts)
    return str(hi) if lo == hi else f"{lo}–{hi}"


def quantum_protocol_rows(entries) -> list[list[str]]:
    """Rows of the 'Protocol of the quantum and hybrid rows' table from (method, meta) pairs: the fields of
    [submission.quantum] (submissions) or of the [submission.quantum] table of a reference's meta.toml."""
    rows = []
    for method, meta in entries:
        if meta.get("paradigm") not in ("quantum", "hybrid"):
            continue
        q = meta.get("quantum") or {}
        rows.append([method, q.get("device") or meta.get("hardware", "–")] +
                    [str(q.get(k, "–")) for k in QUANTUM[1:]])
    return rows


def quantum_protocol_table(entries) -> list[dict]:
    rows = quantum_protocol_rows(entries)
    if not rows:
        return []
    return [{"title": "Protocol of the quantum and hybrid rows",
             "note": "As declared in submission.toml, or as stated in the paper for published rows: \"not stated\" "
                     "when the paper does not say, – when it has not been transcribed yet. Schedule = annealing time "
                     "or circuit depth; parameter training = per-instance, transferred from other instances, or none.",
             "head": ["Method", "Device", "Shots per run", "Schedule", "Error mitigation", "Parameter training",
                      "Classical pre-processing", "Classical post-processing"],
             "align": [":--"] * 8,
             "rows": rows}]
