"""Validate every LABS submission and build the static leaderboard.

    python -m qvsc.labs.leaderboard --check   # CI on pull requests: validate only
    python -m qvsc.labs.leaderboard           # validate, update records, write LEADERBOARD.md + docs/data/labs.json

A submission is a folder problems/labs/submissions/<YYYY-MM-DD>_<method>_<team>/ with submission.toml,
solutions/<instance>.sol (the best sequence found for that instance) or solutions/<instance>/run-<k>.sol
(one per run), and results.csv with one row per independent run (instance, seed, energy, reached,
time_to_target_s, evals_to_target, ...). Energies are always recomputed from the solution files; the
other runs of results.csv are taken as logged (QvsC's own LABS runs keep only the best sequence).

Metrics, per track
    main table    common to every problem, see qvsc/table.py; gap = (E - E_best) / E_best
    merit ratio   mean over attempted instances of F / F_best = E_best / E (LABS-specific table)
    at target     the best of the R runs (the verified best sequence) reaches the target energy
    time          median over the hit instances of the per-instance median time to target over the runs
                  that reached it (the robustness table shows how many did)
Scaling (family labs, from results.csv)
    TTS(N)        median over runs of the time (or evaluations) to reach the best-known energy
    b             fit of log TTS(N) = a + N log b over a window of N; 95% interval from a bootstrap
                  that resamples the runs of each N. Windows: N = 28..40 (the range in which
                  Shaydulin et al., Sci. Adv. 10, eadm6761 (2024), reproduced the classical scaling)
                  and N = 28..66 (every N with a proven optimum).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import random
import statistics
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import protocol, table
from .registry import INDEX, PROBLEM_DIR, REFERENCES, ROOT, load_index, load_references, save_index
from .sequence import energy, parse, read_solution
from .verify import verify

PARADIGMS = protocol.PARADIGMS
TRACKS = [
    ("all", "All lengths (N = 3–128)"),
    ("optimum-known", "Proven optimum (N = 3–66)"),
    ("open", "Best known (N = 67–128)"),
    ("skew", "Skew-symmetric (odd N = 3–127)"),
]
WINDOWS = [(28, 40), (28, 66)]
SCALING_TRACKS = ("all", "optimum-known")  # tracks whose rows carry the scaling exponent b
UNITS = [("time_to_target_s", "s"), ("evals_to_target", "evals")]
MIN_POINTS = 5
SCALING_FIELDS = ["method", "family", "b_evals", "b_seconds", "model", "lengths", "statistic", "hardware", "where", "link"]
BOOT = 1000


@dataclass
class Submission:
    id: str
    meta: dict
    energies: dict[str, int] = field(default_factory=dict)
    runs: dict[str, list[dict]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source: str = "verified"


def check_references(idx: dict) -> list[str]:
    errs = []
    for r in load_references():
        try:
            v = verify(r["instance"], parse(r["sequence"]))
        except ValueError as e:
            errs.append(f"references.csv {r['instance']}: {e}")
            continue
        if not v.valid or v.energy != r["energy"]:
            errs.append(f"references.csv {r['instance']}: listed E={r['energy']}, recomputed "
                        f"{v.energy if v.valid else v.errors}")
        elif r["instance"] in idx and idx[r["instance"]]["best_known"] is not None \
                and v.energy < idx[r["instance"]]["best_known"]:
            errs.append(f"references.csv {r['instance']}: E={v.energy} below best_known in index.csv")
    return errs


def load_submission(folder: Path, idx: dict) -> Submission:
    s = Submission(folder.name, {})
    toml_path = folder / "submission.toml"
    if not toml_path.exists():
        s.errors.append("missing submission.toml")
        return s
    try:
        s.meta = tomllib.loads(toml_path.read_text(encoding="utf-8")).get("submission", {})
    except tomllib.TOMLDecodeError as e:
        s.errors.append(f"submission.toml: {e}")
        return s
    err, warn = protocol.check_meta(s.meta, folder)
    s.errors += err
    s.warnings += warn
    s.source = protocol.source(s.meta)
    files = protocol.solution_files(folder)
    if not files:
        s.errors.append("no solutions/*.sol files")
    for name, by_seed in files.items():
        if name not in idx:
            s.errors.append(f"solutions/{name}: unknown instance '{name}'")
            continue
        for p in by_seed.values():
            try:
                v = verify(name, read_solution(p))
            except ValueError as e:
                s.errors.append(f"{p.relative_to(folder)}: {e}")
                continue
            if not v.valid:
                s.errors.append(f"{p.relative_to(folder)}: " + "; ".join(v.errors[:3]))
                continue
            r = idx[name]
            if r["status"] == "optimal" and v.energy < r["best_known"]:
                s.errors.append(f"{p.relative_to(folder)}: E={v.energy} is below the proven optimum {r['best_known']} (please report!)")
                continue
            s.energies[name] = min(v.energy, s.energies.get(name, v.energy))
    res = folder / "results.csv"
    if res.exists():
        for row in csv.DictReader(open(res, encoding="utf-8")):
            name = row.get("instance", "")
            if name not in idx:
                s.errors.append(f"results.csv: unknown instance '{name}'")
                continue
            if row.get("reached") not in ("0", "1"):
                s.errors.append(f"results.csv {name}: 'reached' must be 0 or 1")
                continue
            if row["reached"] == "1" and name not in s.energies:
                s.errors.append(f"results.csv {name}: a run reached the target but there is no solutions/{name}.sol")
                continue
            s.runs.setdefault(name, []).append(row)
    return s


def update_records(subs: list[Submission], idx: dict) -> list[str]:
    changes = []
    for s in sorted(subs, key=lambda s: (str(s.meta.get("date")), s.id)):
        for name, e in s.energies.items():
            r = idx[name]
            if r["best_known"] is None or e < r["best_known"]:
                changes.append(f"{name}: {r['best_known']} -> {e} ({s.id})")
                r["best_known"], r["record_source"] = e, s.id
    return changes


def run_cost(row: dict, col: str) -> float:
    """Cost to target of one run; +inf if the run did not reach the target."""
    if row.get("reached") != "1" or row.get(col) in (None, ""):
        return math.inf
    return float(row[col])


def median_cost(rows: list[dict], col: str) -> float | None:
    if not rows:
        return None
    m = statistics.median(sorted(run_cost(r, col) for r in rows))
    return None if math.isinf(m) else m


def _fit(points: list[tuple[int, float]]) -> float:
    xs = [n for n, _ in points]
    ys = [math.log(c) for _, c in points]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return math.exp(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx)


def scaling(s: Submission, idx: dict, lo: int, hi: int, col: str, seed: int = 0) -> dict | None:
    """Exponential base b of the median cost to target over N in [lo, hi] (family labs)."""
    per_n = {}
    for name, rows in s.runs.items():
        r = idx[name]
        if r["family"] == "labs" and lo <= r["n"] <= hi and any(x.get(col) not in (None, "") for x in rows):
            per_n[r["n"]] = rows
    # Use N in increasing order and stop at the first N whose median is not defined (fewer than half of
    # the runs reached the optimum): skipping such an N and fitting the larger, easier ones would bias b
    # downwards. The N where the fit stops is reported as censored_at.
    pts, censored_at = [], None
    for n, rows in sorted(per_n.items()):
        c = median_cost(rows, col)
        if c is None:
            censored_at = n
            break
        if c > 0:
            pts.append((n, c))
    if len(pts) < MIN_POINTS:
        return None
    b = _fit(pts)
    rng = random.Random(seed)
    boots, skipped = [], 0
    for _ in range(BOOT):
        bp = []
        for n, _c in pts:
            rows = per_n[n]
            m = statistics.median(sorted(run_cost(rng.choice(rows), col) for _ in rows))
            bp.append((n, m))
        if any(math.isinf(m) or m <= 0 for _, m in bp):
            skipped += 1
            continue
        boots.append(_fit(bp))
    boots.sort()
    ci = (boots[int(0.025 * len(boots))], boots[min(len(boots) - 1, int(0.975 * len(boots)))]) if len(boots) >= 100 else None
    ns = [n for n, _ in pts]
    return dict(b=b, ci=ci, n_min=min(ns), n_max=max(ns), points=len(pts),
                runs=min(len(per_n[n]) for n in ns), window=f"{lo}-{hi}", skipped=skipped,
                censored_at=censored_at)


def headline_unit(s: Submission) -> tuple[str, str]:
    """Unit of the exponent shown in the main tables: scaling_unit in submission.toml
    ("seconds", the default, or "evaluations"). Use evaluations when runs ran on different hardware."""
    return ("evals_to_target", "evals") if s.meta.get("scaling_unit") == "evaluations" else ("time_to_target_s", "s")


def summarize(subs, idx, track):
    """Main table of a track (definitions in qvsc/table.py): gap scale = target energy. The LABS-specific
    metrics (merit ratio, scaling exponent b) are kept in the row and shown by specific()."""
    names = [n for n, r in idx.items() if track in r["tracks"]]
    rows = []
    for s in subs:
        att = [n for n in names if n in s.energies]
        if not att:
            continue
        hit = [n for n in att if s.energies[n] <= idx[n]["best_known"]]
        gaps = [max(0, s.energies[n] - idx[n]["best_known"]) / idx[n]["best_known"] for n in att]
        runs = {n: [(x.get("reached") == "1", None if math.isinf(c := run_cost(x, "time_to_target_s")) else c)
                    for x in s.runs[n]] for n in att if s.runs.get(n)}
        times = [statistics.median(ts) for n in hit if (ts := [t for ok, t in runs.get(n, []) if ok and t is not None])]
        extra = dict(ratio=100 * sum(idx[n]["best_known"] / s.energies[n] for n in att) / len(att))
        if track in SCALING_TRACKS:
            col, unit = headline_unit(s)
            for lo, hi in WINDOWS:
                sc = scaling(s, idx, lo, hi, col)
                extra[f"b_{lo}_{hi}"] = None if sc is None else {**sc, "unit": unit}
        rows.append(table.row(id=s.id, meta=s.meta, attempted=att, total=len(names), with_target=len(names),
                              hit=hit, gaps=gaps, times=times, source=s.source, runs=runs or None,
                              runs_label=protocol.runs_label(s.meta, (len(v) for v in runs.values())),
                              **extra))
    return table.rank(rows)


def specific(subs, idx, track) -> list[dict]:
    """LABS-specific table of a track: merit ratio and, on the tracks with proven optima, the exponent b."""
    rows = summarize(subs, idx, track)
    if not rows:
        return []
    common = table.common_specific(rows) + \
        table.simulator_specific(rows, [n for n, r in idx.items() if track in r["tracks"]], PROBLEM_DIR / "submissions") + \
        protocol.quantum_protocol_table((s.meta.get("method", s.id), s.meta) for s in subs)
    pub, _ = load_published_scaling()
    fam = "labs" if track in SCALING_TRACKS else "labs-skew" if track == "skew" else None
    common += published_scaling_table(pub, fam) if fam else []
    common += qokit_table(idx) if track == "optimum-known" else []
    scal = track in SCALING_TRACKS
    head = ["Method", "Merit ratio"] + (["b, N 28–40", "b, N 28–66"] if scal else [])
    return [{"title": "Specific to LABS",
             "note": "Merit ratio = mean over the attempted lengths of F / F_best = E_best / E (higher is better)."
                     + (" b = base of the fit TTS ∝ b^N of the median cost to the optimum, 95% bootstrap interval,"
                        " N range covered and unit (all fits: section 'Scaling of the time to target' of LEADERBOARD.md)." if scal else ""),
             "head": head,
             "rows": [[r["method"], f"{r['ratio']:.2f}%"]
                      + ([_fmt_b(r.get("b_28_40")), _fmt_b(r.get("b_28_66"))] if scal else []) for r in rows]}] + common


def load_published_scaling(path=None) -> tuple[dict[str, dict], list[str]]:
    """Scaling exponents published for classical solvers (reference/published_scaling.toml), shown next to
    QvsC's fits and never used for anything else. Returns ({key: fields}, errors)."""
    path = Path(path or PROBLEM_DIR / "reference" / "published_scaling.toml")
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
        missing = [k for k in SCALING_FIELDS if k not in q]
        if missing:
            err.append(f"{path.name}: [{key}] missing fields {missing}")
        if q.get("family") not in ("labs", "labs-skew"):
            err.append(f"{path.name}: [{key}] family must be labs or labs-skew")
        for k in ("b_evals", "b_seconds"):
            v = q.get(k)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 < v < 3):
                err.append(f"{path.name}: [{key}] {k} must be a number between 1 and 3")
        out[key] = dict(q)
    return out, err


def published_scaling_table(pub: dict[str, dict], family: str) -> list[dict]:
    rows = [[q["method"], f"{q['b_evals']:.4f}", f"{q['b_seconds']:.4f}", q["lengths"], q["statistic"],
             q["hardware"], f"{q['where']} ({q['link']})"] for q in pub.values() if q.get("family") == family]
    if not rows:
        return []
    return [{"title": "Published scaling exponents of classical solvers (reported, not re-run)",
             "note": "From Bošković, Brglez & Brest, Appl. Soft Comput. 56 (2017), arXiv:1406.5301. Their b fits the "
                     "mean cost over 100 runs per N on the hardest lengths only; QvsC's b fits the median on every N "
                     "of the window. Probes = energy evaluations, the unit of QvsC's evals. Why QvsC's memetic tabu "
                     "search gives a larger b: README.md, 'Our exponent and the published one'.",
             "head": ["Solver", "b, evaluations", "b, seconds", "Lengths of the fit", "Statistic", "Hardware", "Where"],
             "align": [":--", "--:", "--:", ":--", ":--", ":--", ":--"],
             "rows": rows}]


QOKIT_DIR = PROBLEM_DIR / "reference" / "qokit"
QOKIT_P = (1, 12)          # depths shown: p = 1 and the p = 12 of the paper's scaling study
QOKIT_WINDOWS = [(28, 40), (10, 26)]


def load_qokit(folder: Path | None = None) -> dict[tuple[int, int], float]:
    """Published noiseless QAOA results for LABS (reference/qokit, written by scripts/import_qokit.py from
    QOKit, Shaydulin et al. 2024): {(N, p): probability that one shot with the fixed parameters is optimal}."""
    f = Path(folder or QOKIT_DIR) / "fixed_parameters.csv.gz"
    if not f.exists():
        return {}
    with gzip.open(f, "rt", encoding="utf-8") as fh:
        return {(int(r["N"]), int(r["p"])): float(r["p_opt_fixed"]) for r in csv.DictReader(fh)}


def shots_to_99(p_opt: float) -> float:
    """Shots needed to see an optimal sequence at least once with probability 0.99."""
    return 1.0 if p_opt >= 0.99 else math.log(0.01) / math.log1p(-p_opt)


def qokit_scaling(q: dict, p: int, lo: int, hi: int) -> dict | None:
    """Base b of the fit 1 / P(optimal) = a * b^N at depth p over N in [lo, hi] (Shaydulin et al.'s TTS)."""
    pts = [(n, 1 / q[(n, p)]) for n in range(lo, hi + 1) if q.get((n, p))]
    if len(pts) < MIN_POINTS:
        return None
    return dict(b=_fit(pts), n_min=pts[0][0], n_max=pts[-1][0], points=len(pts))


def qokit_table(idx: dict, q: dict | None = None) -> list[dict]:
    """Specific table: the published noiseless probability of an optimal shot, N = 10-40."""
    q = load_qokit() if q is None else q
    if not q:
        return []
    ns = sorted({n for n, _ in q})
    rows = []
    for n in ns:
        cells = [n, idx.get(f"labs-{n}", {}).get("best_known", "–")]
        cells += [f"{q[(n, p)]:.3g}" if (n, p) in q else "–" for p in QOKIT_P]
        cells.append(f"{shots_to_99(q[(n, 12)]):,.0f}" if (n, 12) in q else "–")
        rows.append(cells)
    fits = {w: qokit_scaling(q, 12, *w) for w in QOKIT_WINDOWS}
    fit_txt = "; ".join(f"N {sc['n_min']}–{sc['n_max']}: b = {sc['b']:.3f}" for sc in fits.values() if sc)
    return [{"title": "Noiseless QAOA with fixed parameters: published simulation (reported, not a quantum device)",
             "note": "Shaydulin et al., Sci. Adv. 10, eadm6761 (2024), data published in QOKit (Apache-2.0, "
                     "reference/qokit/): probability that one shot of the noiseless QAOA state with the paper's fixed "
                     "parameters is an optimal sequence, at depth p = 1 and p = 12. A state-vector simulation, not a "
                     "quantum device: there is no time, and the cost is counted in shots. Shots to 99% = "
                     "ln(0.01) / ln(1 − P), to see an optimal sequence at least once with probability 0.99. QvsC's "
                     "simulator reproduces these probabilities (every p for N ≤ 18, and p = 12 for N = 20, 22, 24, 26; "
                     "relative difference < 1e-7: python -m qvsc.quantum.published --qokit). Fit 1 / P ∝ b^N at p = 12, recomputed here from the published values: "
                     f"{fit_txt} (paper, N 28–40: 1.46). The window moves b by about 0.1, so compare exponents only "
                     "on the same N; and one shot is not the same cost as one energy evaluation of a classical solver.",
             "head": ["N", "Target E", "P(optimal), p = 1", "P(optimal), p = 12", "Shots to 99%, p = 12"],
             "align": ["--:"] * 5,
             "rows": rows}]


def _fmt_b(sc):
    if not sc:
        return "–"
    ci = f" [{sc['ci'][0]:.3f}, {sc['ci'][1]:.3f}]" if sc["ci"] else ""
    cov = f" (N {sc['n_min']}–{sc['n_max']}, {sc.get('unit', 's')})"
    return f"{sc['b']:.3f}{ci}{cov}"


def write_markdown(subs, idx, path: Path):
    L = ["# QvsC leaderboard: LABS", "",
         "> Auto-generated by `python -m qvsc.labs.leaderboard` — do not edit by hand.",
         "> **Target** = the best-known energy (proven optimal for N ≤ 66, and for skew-symmetric N ≤ 119).",
         "> Gap of an instance = (E − E_target) / E_target. Time to target of an instance = median over its runs",
         "> that reached the target (results.csv); the robustness table shows how many runs did.",
         ">", *table.LEGEND,
         ">",
         "> Below each main table, specific to LABS: **merit ratio** = mean F / F_best, and **b** = base of the",
         "> exponential fit TTS ∝ b^N of the median cost to target, with 95% bootstrap interval; in brackets the",
         "> N range actually covered and the unit (s = seconds, evals = energy evaluations or shots).",
         "> How to read these numbers: [README.md](README.md#how-the-leaderboard-works).", ""]
    for track, title in TRACKS:
        rows = summarize(subs, idx, track)
        if not rows:
            continue
        L += [f"## {title}", ""] + table.markdown(rows, lambda r: f"[{r['id']}](submissions/{r['id']})") + [""]
        for spec in specific(subs, idx, track):
            L += table.specific_markdown(spec) + [""]
    L += ["## Scaling of the time to target", "",
          "Fit of the median cost to reach the proven optimum, family `labs`, in two units: wall-clock seconds and",
          "energy evaluations (machine independent). Exponents in different units, or from different hardware, are not",
          "directly comparable: read the unit before comparing.", "",
          "The fit stops at the first N where fewer than half of the runs reached the optimum within the time",
          "limit (column *Stopped at*): the median time to solution there is only known to exceed the limit.", "",
          "| Submission | Window | Unit | b | 95% interval | N covered | Points | Runs per N | Stopped at |",
          "|:--|:--|:--|--:|:--|:--|--:|--:|--:|"]
    for s in subs:
        for lo, hi in WINDOWS:
            for col, unit in UNITS:
                sc = scaling(s, idx, lo, hi, col)
                if sc:
                    ci = f"[{sc['ci'][0]:.3f}, {sc['ci'][1]:.3f}]" if sc["ci"] else "–"
                    L.append(f"| {s.meta.get('method', s.id)} | {lo}–{hi} | {unit} | {sc['b']:.3f} | {ci} | "
                             f"{sc['n_min']}–{sc['n_max']} | {sc['points']} | {sc['runs']} | {sc['censored_at'] or '–'} |")
    q = load_qokit()
    for lo, hi in QOKIT_WINDOWS:
        sc = qokit_scaling(q, 12, lo, hi)
        if sc:
            L.append(f"| QAOA p = 12, fixed parameters, noiseless (Shaydulin et al. 2024, published in QOKit; "
                     f"quantum (simulator), reported) | {lo}–{hi} | shots (1 / P(optimal)) | {sc['b']:.3f} | – | "
                     f"{sc['n_min']}–{sc['n_max']} | {sc['points']} | exact | – |")
    L += ["", "## Per-instance results", "",
          "Energy of the best verified sequence of each submission (bold: at the target). Lower is better.", "",
          "| Instance | N | Target E | F | Status | " + " | ".join(s.meta.get("method", s.id) for s in subs) + " |",
          "|:--|--:|--:|--:|:--|" + "--:|" * len(subs)]
    for name in sorted(idx, key=lambda n: (idx[n]["family"], idx[n]["n"])):
        r = idx[name]
        cells = []
        for s in subs:
            v = s.energies.get(name)
            cells.append("" if v is None else (f"**{v}**" if v <= r["best_known"] else str(v)))
        L.append(f"| {name} | {r['n']} | {r['best_known']} | {r['n'] ** 2 / (2 * r['best_known']):.3f} | "
                 f"{r['status']} | " + " | ".join(cells) + " |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_site(subs, idx, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    data = {"problem": "labs", "title": "LABS",
            "track_titles": dict(TRACKS),
            "tracks": {t: summarize(subs, idx, t) for t, _ in TRACKS},
            "specific": {t: specific(subs, idx, t) for t, _ in TRACKS},
            "scaling": {s.id: {f"{lo}-{hi}/{unit}": scaling(s, idx, lo, hi, col)
                               for lo, hi in WINDOWS for col, unit in UNITS} for s in subs},
            "instances": idx,
            "submissions": {s.id: {"meta": s.meta, "energies": s.energies} for s in subs}}
    (folder / "labs.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args(argv)
    idx = load_index()
    errs = check_references(idx) + load_published_scaling()[1]
    for e in errs:
        print("[INVALID]", e)
    folders = sorted(f for f in (PROBLEM_DIR / "submissions").iterdir() if f.is_dir()) \
        if (PROBLEM_DIR / "submissions").exists() else []
    subs = [load_submission(f, idx) for f in folders]
    for s in subs:
        print(f"[{'INVALID' if s.errors else 'ok'}] {s.id}: {len(s.energies)} verified sequences, "
              f"{sum(len(v) for v in s.runs.values())} runs")
        for err in s.errors:
            print("    -", err)
        for w in s.warnings:
            print("    warning:", w)
    if errs or any(s.errors for s in subs):
        return 1
    for c in update_records(subs, idx):
        print("record:", c)
    if a.check:
        return 0
    save_index(idx, INDEX)
    write_markdown(subs, idx, PROBLEM_DIR / "LEADERBOARD.md")
    write_site(subs, idx, ROOT / "docs" / "data")
    print("wrote problems/labs/LEADERBOARD.md and docs/data/labs.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
