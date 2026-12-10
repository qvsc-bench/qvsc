"""Evaluation protocol shared by every problem of QvsC: what a submission must declare, how its runs
are laid out on disk, and which Source label its row gets. METRICS.md explains the rules in words;
CONTRIBUTING.md shows a complete submission.toml.

A submission folder:

    submission.toml                     [submission], [submission.environment], [submission.quantum]
    results.csv                         one row per run: instance, seed, value, times
    solutions/<instance>.sol            one run per instance (R = 1), or
    solutions/<instance>/run-<k>.sol   one file per run (R > 1); every file may be gzipped (.sol.gz)

Published results (problems/<problem>/reference/...) are not submissions: they keep their meta.toml,
whose fields are shown as they are; a protocol field not transcribed from the paper reads "–".
"""

from __future__ import annotations

import tomllib
import re
from pathlib import Path

PARADIGMS = {"classical", "quantum", "hybrid"}
REQUIRED = ["method", "authors", "paradigm", "date", "hardware", "time_limit_s", "runs_per_instance",
            "deterministic", "code"]
ENVIRONMENT = ["threads"]                            # [submission.environment], plus cpu or gpu (at least one);
                                                     # ram_gb, os, compiler optional
QUANTUM = ["platform", "device", "shots_per_run", "schedule", "error_mitigation", "parameter_training",
           "classical_preprocessing", "classical_postprocessing"]   # [submission.quantum], quantum and hybrid
PLATFORMS = {"hardware", "simulator"}                # platform: a quantum device, or a classical computer
                                                     # simulating one (METRICS.md, Simulated quantum rows)
PARAMETER_TRAINING = {"per-instance", "transferred", "none"}
TUNING = {"none", "literature", "tuned"}              # how the parameters of a method were chosen
TUNING_FIELDS = ["tuning", "tuning_budget", "parameters"]   # required on QvsC's own runs, optional otherwise
MIN_RUNS = 10                                        # stochastic methods: below this the row says so
MAINTAINERS = ("QvsC maintainers", "QvsC baselines")   # author names of QvsC's own runs

def check_meta(meta: dict, folder: Path | None = None) -> tuple[list[str], list[str]]:
    """Errors and warnings of the [submission] table of a submission.toml (and, given the submission
    folder, of its optional environment/*.json files: check_environment)."""
    err, warn = [], []
    if folder is not None:
        err += check_environment(folder)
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
        if "cpu" not in env and "gpu" not in env:
            err.append("submission.toml: [submission.environment] needs 'cpu' or 'gpu' (the processor that ran it)")
    if meta.get("paradigm") in ("quantum", "hybrid"):
        q = meta.get("quantum")
        if not isinstance(q, dict):
            err.append("submission.toml: quantum and hybrid submissions need a [submission.quantum] table")
        else:
            for k in QUANTUM:
                if k not in q:
                    err.append(f"submission.toml: [submission.quantum] missing field '{k}'")
            if "platform" in q and q["platform"] not in PLATFORMS:
                err.append(f"submission.toml: [submission.quantum] platform must be one of {sorted(PLATFORMS)}")
            if "parameter_training" in q and q["parameter_training"] not in PARAMETER_TRAINING:
                err.append(f"submission.toml: parameter_training must be one of {sorted(PARAMETER_TRAINING)}")
    t_run = meta.get("sampler_run_s")
    if t_run is not None and (isinstance(t_run, bool) or not isinstance(t_run, (int, float)) or t_run <= 0):
        err.append("submission.toml: sampler_run_s (duration of one run of a fixed-length sampler) must be a "
                   "number > 0")
    err += check_tuning(meta)
    if meta.get("rerun_by_qvsc") and not (isinstance(meta.get("authors"), list) and len(meta["authors"]) == 1
                                          and meta["authors"][0] in MAINTAINERS):
        err.append("submission.toml: rerun_by_qvsc is set by the maintainers, only on their own runs")
    return err, warn


def is_maintainer_run(meta: dict) -> bool:
    """True for a submission run by QvsC itself (its authors are the maintainers)."""
    a = meta.get("authors")
    return isinstance(a, list) and len(a) >= 1 and all(x in MAINTAINERS for x in a)


def check_tuning(meta: dict) -> list[str]:
    """Errors of the tuning fields (BASELINES.md): `tuning` (none | literature | tuned), `tuning_budget`
    (what was spent choosing the parameters) and `parameters` (the settings of the runs). Required on QvsC's
    own runs, so that a reader can see how hard the classical side was pushed; optional on external
    submissions, but checked when present."""
    present = [k for k in TUNING_FIELDS if k in meta]
    if not present and not is_maintainer_run(meta):
        return []
    err = [f"submission.toml: missing field '{k}' (BASELINES.md, tuning fields)" for k in TUNING_FIELDS
           if k not in meta]
    t = meta.get("tuning")
    if t is not None and t not in TUNING:
        err.append(f"submission.toml: tuning must be one of {sorted(TUNING)}")
    for k in ("tuning_budget", "parameters"):
        v = meta.get(k)
        if v is not None and not (isinstance(v, str) and v.strip()):
            err.append(f"submission.toml: {k} must be a non-empty string")
    b = meta.get("tuning_budget")
    if t == "tuned" and isinstance(b, str) and b.strip().lower() in ("", "none", "0"):
        err.append("submission.toml: a tuned method states its tuning_budget (instances and CPU time used, "
                   "or 'not recorded' with what is known)")
    if t in ("none", "literature") and isinstance(b, str) and b.strip().lower() != "none":
        err.append("submission.toml: tuning_budget is 'none' unless tuning = 'tuned'")
    return err


def check_environment(folder: Path) -> list[str]:
    """Errors of the environment/*.json files of a submission (optional; QvsC's own runs from Phase B
    on have one per job, written by `python -m qvsc.env`). An optional results.csv column `env` names,
    for each run, the file of the job that ran it, as a bare file name (`mis-arw-03.json`)."""
    import csv
    import json
    from qvsc import env as _env
    err = []
    d = Path(folder) / "environment"
    names = set()
    if d.is_dir():
        for f in sorted(d.glob("*.json")):
            names.add(f.name)
            try:
                data = json.loads(f.read_text())
            except (OSError, ValueError) as e:
                err.append(f"environment/{f.name}: not valid JSON ({e})")
                continue
            err += [e.replace("environment.json", f"environment/{f.name}") for e in _env.check(data)]
    res = Path(folder) / "results.csv"
    if res.exists():
        with open(res, newline="") as fh:
            rows = csv.DictReader(fh)
            if rows.fieldnames and "env" in rows.fieldnames:
                missing = sorted({r["env"] for r in rows if r["env"] and r["env"] not in names})
                if missing:
                    err.append("results.csv: column env names files not in environment/ (give bare file "
                               f"names): {', '.join(missing[:5])}")
    return err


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
                m = re.match(rf"^run-(\d+){re.escape(suffix)}(\.gz)?$", f.name)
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


def load_quantum_protocol(path) -> tuple[dict[str, dict], list[str]]:
    """The protocol fields of a track's published quantum and hybrid rows, kept by hand in
    problems/<track>/reference/quantum_protocol.toml (one table per row key, with a `source`), so that
    re-running an import script cannot erase them. Returns ({key: fields}, errors)."""
    path = Path(path)
    if not path.exists():
        return {}, []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        return {}, [f"{path.name}: {e}"]
    out, err = {}, []
    for key, q in data.items():
        if not isinstance(q, dict):
            err.append(f"{path.name}: [{key}] must be a table")
            continue
        unknown = sorted(set(q) - set(QUANTUM) - {"source"})
        missing = [k for k in QUANTUM + ["source"] if not str(q.get(k, "")).strip()]
        if unknown:
            err.append(f"{path.name}: [{key}] unknown fields {unknown}")
        if missing:
            err.append(f"{path.name}: [{key}] missing fields {missing}")
        if "platform" in q and q["platform"] not in PLATFORMS:
            err.append(f"{path.name}: [{key}] platform must be one of {sorted(PLATFORMS)}")
        pt = str(q.get("parameter_training", ""))
        if pt and not pt.startswith(tuple(PARAMETER_TRAINING) + ("not stated",)):
            err.append(f"{path.name}: [{key}] parameter_training must start with one of "
                       f"{sorted(PARAMETER_TRAINING) + ['not stated']}")
        out[key] = dict(q)
    return out, err


def match_quantum_protocol(fields: dict, rows: dict) -> list[str]:
    """Errors: a key of quantum_protocol.toml that names no published row, or a published quantum or
    hybrid row (key -> object with .meta, or meta dict) that has no protocol fields."""
    meta = {k: getattr(v, "meta", v) for k, v in rows.items()}
    err = [f"[{k}] names no published row" for k in fields if k not in meta]
    err += [f"published {m.get('paradigm')} row {k} has no protocol fields" for k, m in meta.items()
            if m.get("paradigm") in ("quantum", "hybrid") and k not in fields]
    return err


def attach_quantum_protocol(meta: dict, fields: dict | None) -> dict:
    """meta with the hand-kept protocol fields of a published row (they win over a [submission.quantum]
    table left in its meta.toml)."""
    if not fields:
        return meta
    return {**meta, "quantum": {**(meta.get("quantum") or {}), **fields}}


def platform(meta: dict) -> str | None:
    """hardware or simulator for a quantum or hybrid row (field platform of [submission.quantum], or of
    reference/quantum_protocol.toml for a published row once attach_quantum_protocol has run); None for a
    classical row or when the field is missing."""
    if meta.get("paradigm") not in ("quantum", "hybrid"):
        return None
    return (meta.get("quantum") or {}).get("platform")


def is_simulator(meta: dict) -> bool:
    """True for a quantum or hybrid row whose circuits or anneals were simulated on a classical computer."""
    return platform(meta) == "simulator"


def paradigm_label(meta: dict) -> str:
    """Paradigm column: the declared paradigm, with " (simulator)" for simulated quantum and hybrid rows."""
    p = meta.get("paradigm", "?")
    return f"{p} (simulator)" if is_simulator(meta) else p


def quantum_protocol_rows(entries) -> list[list[str]]:
    """Rows of the 'Protocol of the quantum and hybrid rows' table from (method, meta) pairs: the fields of
    [submission.quantum] (submissions, source "submission.toml") or of the track's
    reference/quantum_protocol.toml (published rows, with the source they were transcribed from)."""
    rows = []
    for method, meta in entries:
        if meta.get("paradigm") not in ("quantum", "hybrid"):
            continue
        q = meta.get("quantum") or {}
        src = q.get("source") or ("submission.toml" if q else "–")
        rows.append([method, str(q.get("platform", "–")), q.get("device") or meta.get("hardware", "–")] +
                    [str(q.get(k, "–")) for k in QUANTUM[2:]] + [src])
    return rows


def quantum_protocol_table(entries) -> list[dict]:
    rows = quantum_protocol_rows(entries)
    if not rows:
        return []
    return [{"title": "Protocol of the quantum and hybrid rows",
             "note": "As declared in submission.toml, or as stated by the authors for published rows (paper or "
                     "QOBLIB README, column Source): \"not stated\" when the source was read and does not say, "
                     "– when it has not been transcribed yet. Schedule = annealing time or circuit depth; "
                     "parameter training = per-instance, transferred from other instances, or none. Platform = "
                     "hardware (a quantum device) or simulator (a classical computer simulating one).",
             "head": ["Method", "Platform", "Device", "Shots per run", "Schedule", "Error mitigation", "Parameter training",
                      "Classical pre-processing", "Classical post-processing", "Source"],
             "align": [":--"] * 10,
             "rows": rows}]
