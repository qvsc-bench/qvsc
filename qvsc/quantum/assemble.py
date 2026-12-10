"""Turn the raw output of `python -m qvsc.quantum.campaign run` into submission folders.

    python -m qvsc.quantum.campaign assemble --raw raw/ --date 2026-12-11 [--run-id 123]

One folder per method, problems/<track>/submissions/<date>_<name>_qvsc-baselines/ (the noiseless twins of
Pelofske et al.: one folder per device), holding what every submission of that track holds, so that the
leaderboard checks the shots like any other answer:

    submission.toml     the method, with [submission.quantum] platform = "simulator"
    solutions/          the best measured shot of every run (K-SAT: solutions.txt.gz, one line per run)
    results.csv         one row per run: run (= seed column), value of the best shot, shots at the target
    quantum.csv         per instance: exact probability of a shot at the target (p_target), the same for a
                        uniformly random bit string, shots for 99% (ln 0.01 / ln(1 - p_target)), angles

Times are left empty: a simulator's time measures the classical computer (METRICS.md, Simulated quantum
rows). The run index k is the `seed` column; the shots of run k were drawn with
numpy.random.default_rng([k, crc32(instance)]) from the exact distribution of quantum.csv's angles.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

from .campaign import METHODS, ROOT, RUNS, SHOTS, UF20_TRAIN_SEEDS

CODE = "https://github.com/qvsc-bench/qvsc/blob/main/qvsc/quantum/campaign.py"
QAOA = "https://arxiv.org/abs/1411.4028"
LRQAOA = "https://arxiv.org/abs/2405.09169"
DEVICE = ("none: noiseless simulation, exact amplitudes (qvsc.quantum.statevector, numpy complex128), all-to-all "
          "connectivity, no noise model, shots drawn from the exact distribution")
POST = "none: the best measured shot of each run, as measured"

TEXT = {
    "mis-p1": dict(
        schedule="QAOA p = 1, cost -|S| + 2 x (edges inside S), mixer sum X, start |+>^n",
        parameters="p = 1; (gamma, beta) minimising the expected cost on each instance: 10 × 10 grid (gamma "
                   "log-spaced over [0.02, pi] / max|spin coefficient|, beta over [-pi/2, pi/2)), then a pattern "
                   "search halving its steps 4 times; 10 runs × 1,000 shots",
        description="Textbook QAOA at depth 1 on the penalty QUBO of MIS, with the angles optimised on each "
                    "instance by exact simulation; each run keeps the largest independent set among its 1,000 "
                    "shots (shots that are not independent sets are discarded, not repaired).",
        pre="penalty QUBO: -sum x_v + 2 sum over edges x_u x_v (any penalty > 1 keeps the maximum sets optimal)",
        post="none: the largest independent set among the measured shots of each run (other shots discarded, "
             "not repaired)", reference=QAOA),
    "mis-lr10": dict(
        schedule="LR-QAOA p = 10: gamma_k = k delta / p, beta_k = (p - k + 1) delta / p, delta = 0.75, cost divided "
                 "by its largest spin coefficient",
        parameters="p = 10, delta = 0.75 (rule of Montanez-Barrera et al. for sparse native-layout graphs), no "
                   "training; 10 runs × 1,000 shots",
        description="Linear-ramp QAOA (a discretised quantum anneal, no parameter search) at depth 10 on the "
                    "penalty QUBO of MIS; each run keeps the largest independent set among its 1,000 shots.",
        pre="penalty QUBO: -sum x_v + 2 sum over edges x_u x_v",
        post="none: the largest independent set among the measured shots of each run (other shots discarded, "
             "not repaired)", reference=LRQAOA),
    "maxcut-pub1": dict(
        schedule="QAOA p = 1 with published angles: Wurtz & Lykov fixed angles (3-regular graphs), QOKit SK-model "
                 "angles with weights / sqrt(n) (SK graphs)",
        parameters="p = 1; angles published for the graph family, not trained on these instances (QOKit, "
                   "commit a00cc72, Apache-2.0); 10 runs × 1,000 shots",
        description="QAOA at depth 1 with angles published for the family of the graph (3-regular: Wurtz & Lykov "
                    "2021; Sherrington-Kirkpatrick: QOKit), so no training on the instance; each run keeps its best "
                    "measured cut.", pre="none", post=POST, reference="https://doi.org/10.1103/PhysRevA.104.052419"),
    "maxcut-pub10": dict(
        schedule="QAOA p = 10 with published angles: Wurtz & Lykov fixed angles (3-regular graphs), QOKit SK-model "
                 "angles with weights / sqrt(n) (SK graphs)",
        parameters="p = 10; angles published for the graph family, not trained on these instances (QOKit, "
                   "commit a00cc72, Apache-2.0); 10 runs × 1,000 shots",
        description="QAOA at depth 10 with angles published for the family of the graph (3-regular: Wurtz & Lykov "
                    "2021; Sherrington-Kirkpatrick: QOKit), so no training on the instance; each run keeps its best "
                    "measured cut.", pre="none", post=POST, reference="https://doi.org/10.1103/PhysRevA.104.052419"),
    "maxcut-hh-p1": dict(
        schedule="QAOA p = 1, cost -cut, mixer sum X, start |+>^n",
        parameters="p = 1; (gamma, beta) minimising the expected cost on each instance: 10 × 10 grid then pattern "
                   "search (as for MIS); 10 runs × 1,000 shots",
        description="Textbook QAOA at depth 1 on the heavy-hex graphs, with the angles optimised on each instance by "
                    "exact simulation; each run keeps its best measured cut.", pre="none", post=POST, reference=QAOA),
    "maxcut-hh-lr10": dict(
        schedule="LR-QAOA p = 10: gamma_k = k delta / p, beta_k = (p - k + 1) delta / p, delta = 0.75, cost divided "
                 "by its largest spin coefficient",
        parameters="p = 10, delta = 0.75 (rule of Montanez-Barrera et al. for the native heavy-hex layout), no "
                   "training; 10 runs × 1,000 shots",
        description="Linear-ramp QAOA (a discretised quantum anneal, no parameter search) at depth 10 on the heavy-hex "
                    "graphs, the native layout of the devices of the LR-QAOA benchmark; each run keeps its best "
                    "measured cut.", pre="none", post=POST, reference=LRQAOA),
    "ksat-uf20-p1": dict(
        schedule="QAOA p = 1, cost = number of unsatisfied clauses (terms up to degree 3), mixer sum X",
        parameters="p = 1; one (gamma, beta) for all 1000 formulas, minimising the mean expected number of "
                   "unsatisfied clauses of 10 random 3-SAT formulas with n = 20, m = 91 (seeds "
                   f"{UF20_TRAIN_SEEDS[0]}-{UF20_TRAIN_SEEDS[-1]}, not SATLIB formulas); 10 runs × 1,000 shots",
        description="Textbook QAOA at depth 1 with angles trained on other random formulas of the same size and "
                    "transferred unchanged to the 1000 SATLIB uf20-91 formulas; each run keeps its best measured "
                    "assignment.", pre="none", post=POST, reference=QAOA),
    "ksat-uf20-lr10": dict(
        schedule="LR-QAOA p = 10: gamma_k = k delta / p, beta_k = (p - k + 1) delta / p, delta = 0.3, cost divided "
                 "by its largest spin coefficient",
        parameters="p = 10, delta = 0.3 (rule of Montanez-Barrera et al. for fully connected problems with 18-45 "
                   "qubits), no training; 10 runs × 1,000 shots",
        description="Linear-ramp QAOA (a discretised quantum anneal, no parameter search) at depth 10 on the "
                    "number of unsatisfied clauses; each run keeps its best measured assignment.", pre="none",
        post=POST, reference=LRQAOA),
    "ksat-twin": dict(
        schedule="the circuits of Pelofske et al. (2023): QAOA p = 1-20 with the authors' angles for each p, "
                 "phase exp(-i gamma C), C = satisfied clauses",
        parameters="the published angles and the published number of shots of every hardware run of this device; "
                   "one run per published run",
        description="The noiseless twin of a hardware row: for every QAOA run that Pelofske et al. (2023) published "
                    "for this device (instance, depth p, number of shots), the same circuit simulated without noise "
                    "and sampled with the same number of shots. The row is the best shot of all its runs, like the "
                    "hardware row it mirrors.", pre="none", post="none: the best measured shot of all runs (as in "
                    "the hardware row)", reference="https://arxiv.org/abs/2306.03238"),
    "labs-p1": dict(
        schedule="QAOA p = 1 on E(s) (terms of degree 2 and 4), mixer sum X, phase exp(-i gamma E / 2) as in QOKit",
        parameters="p = 1; the fixed parameters of Shaydulin et al. (2024) for each N (QOKit, commit a00cc72, "
                   "Apache-2.0), not trained on these runs; 10 runs × 1,000 shots",
        description="QAOA with the fixed parameters published by Shaydulin et al. (Sci. Adv. 2024) for LABS, at "
                    "depth 1; each run keeps its lowest measured energy. The exact probability of an optimal shot "
                    "equals the published one (quantum.csv).", pre="none", post=POST,
        reference="https://doi.org/10.1126/sciadv.adm6761"),
    "labs-p12": dict(
        schedule="QAOA p = 12 on E(s), mixer sum X, phase exp(-i gamma E / 2) as in QOKit",
        parameters="p = 12; the fixed parameters of Shaydulin et al. (2024) for each N (QOKit, commit a00cc72, "
                   "Apache-2.0), not trained on these runs; 10 runs × 1,000 shots",
        description="QAOA with the fixed parameters published by Shaydulin et al. (Sci. Adv. 2024) for LABS, at "
                    "depth 12; each run keeps its lowest measured energy. The exact probability of an optimal shot "
                    "equals the published one (quantum.csv).", pre="none", post=POST,
        reference="https://doi.org/10.1126/sciadv.adm6761"),
    "marketsplit-p1": dict(
        schedule="QAOA p = 1 on the squared residual sum_i (b_i - (A x)_i)^2, mixer sum X",
        parameters="p = 1; (gamma, beta) minimising the expected squared residual on each instance: 10 × 10 grid "
                   "then pattern search (as for MIS); 10 runs × 1,000 shots",
        description="Textbook QAOA at depth 1 on the squared residual (no slack variables), angles optimised on "
                    "each instance by exact simulation; each run keeps the measured x with the smallest residual "
                    "sum_i |b_i - (A x)_i|.", pre="squared residual sum_i (b_i - (A x)_i)^2, no slack variables",
        post="none: the measured x with the smallest residual of each run", reference=QAOA),
    "marketsplit-lr10": dict(
        schedule="LR-QAOA p = 10: gamma_k = k delta / p, beta_k = (p - k + 1) delta / p, delta = 0.3, cost divided "
                 "by its largest spin coefficient",
        parameters="p = 10, delta = 0.3 (rule of Montanez-Barrera et al. for fully connected problems with 18-45 "
                   "qubits), no training; 10 runs × 1,000 shots",
        description="Linear-ramp QAOA (a discretised quantum anneal, no parameter search) at depth 10 on the squared "
                    "residual; each run keeps the measured x with the smallest residual.",
        pre="squared residual sum_i (b_i - (A x)_i)^2, no slack variables",
        post="none: the measured x with the smallest residual of each run", reference=LRQAOA),
}
assert set(TEXT) == set(METHODS)


def _q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)     # a TOML basic string


def shots_99(p: float) -> float | None:
    """Shots for a 99% chance of at least one shot at the target: ln(0.01) / ln(1 - p)."""
    if p <= 0:
        return None
    if p >= 1:
        return 1.0
    return math.log(0.01) / math.log1p(-p)


def bits(index: int, n: int) -> list[int]:
    return [(index >> q) & 1 for q in range(n)]


def submission_toml(key: str, date: str, runs: int, cpus: list[str], run_id: str, device: str = "") -> str:
    m, t = METHODS[key], TEXT[key]
    method = m.method if not device else f"QAOA circuits of Pelofske et al. on {device}, without noise (noiseless simulator)"
    hw = ("no quantum device: noiseless state-vector simulation on a classical computer, "
          + "; ".join(sorted(set(cpus))) + ", 1 thread")
    shots = "as many as the hardware run it mirrors" if key == "ksat-twin" else SHOTS
    budget = ("the shots of every published hardware run, all depths p" if key == "ksat-twin"
              else f"{RUNS} runs × {SHOTS:,} shots")
    lines = [
        "[submission]",
        f"method = {_q(method)}",
        'authors = ["QvsC maintainers"]',
        'paradigm = "quantum"   # classical | quantum | hybrid',
        f'date = "{date}"',
        f"hardware = {_q(hw)}",
        f"time_limit_s = {_q(budget)}   # no time budget: each circuit is simulated exactly, then sampled",
        f"runs_per_instance = {runs}",
        'technology = "simulator (noiseless state vector, classical CPU)"',
        "deterministic = false",
        "rerun_by_qvsc = true   # QvsC ran the code (the times are those of the simulator and are not shown)",
        f'tuning = "{m.tuning}"   # none | literature | tuned (BASELINES.md)',
        'tuning_budget = "none"',
        f"parameters = {_q(t['parameters'])}",
        f'code = "{CODE}"',
        f"description = {_q(t['description'])}",
        f'reference = "{t["reference"]}"',
    ]
    if key == "ksat-twin":
        lines.append('runs_label = "best of all shots"   # like the hardware row it mirrors')
    if run_id:
        lines.append(f"# GitHub Actions run {run_id} (workflow quantum-sim.yml), raw output on branch quantum-sim-results")
    lines += [
        "",
        "[submission.quantum]",
        'platform = "simulator"',
        f"device = {_q(DEVICE)}",
        f"shots_per_run = {_q(shots) if isinstance(shots, str) else shots}",
        f"schedule = {_q(t['schedule'])}",
        'error_mitigation = "none"',
        f'parameter_training = "{m.training}"',
        f"classical_preprocessing = {_q(t['pre'])}",
        f"classical_postprocessing = {_q(t['post'])}",
        "",
        "[submission.environment]",
        f"cpu = {_q('; '.join(sorted(set(cpus))))}",
        "threads = 1",
        "",
    ]
    return "\n".join(lines)


def _write_csv(path: Path, head: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(["" if x is None else x for x in r] for r in rows)


def _fmt(x, nd=6):
    return "" if x is None else f"{x:.{nd}g}"


def quantum_rows(recs: list[dict]) -> tuple[list[str], list[list]]:
    head = ["instance", "n", "p", "p_target", "p_target_uniform", "shots_99", "p_ok", "expected_cost",
            "training", "gammas", "betas"]
    rows = []
    for r in recs:
        rows.append([r["name"], r["n"], r["p"], _fmt(r["p_target"]), _fmt(r["p_target_uniform"]),
                     _fmt(shots_99(r["p_target"])), _fmt(r.get("p_ok")), _fmt(r["expected_cost"], 8),
                     r["angles"]["training"], " ".join(f"{x:.10g}" for x in r["gammas"]),
                     " ".join(f"{x:.10g}" for x in r["betas"])])
    return head, rows


def write_mis(folder: Path, recs: list[dict]) -> None:
    rows = []
    for r in recs:
        for run in r["runs"]:
            k = run["run"]
            if run["best"] is not None:
                vs = [q + 1 for q, b in enumerate(bits(run["best"], r["n"])) if b]
                p = folder / "solutions" / r["name"] / f"run-{k}.sol"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f"# {r['method']} run {k}: largest independent set among {run['shots']} shots, "
                             f"size {run['value']}\n" + "".join(f"{v}\n" for v in vs), encoding="utf-8")
            rows.append([r["name"], run["value"], "", "", k, "", r["cpu"], run["shots"], run["shots_at_target"]])
    _write_csv(folder / "results.csv", ["instance", "reported_size", "time_to_best_s", "total_time_s", "seed",
                                        "upper_bound", "cpu", "shots", "shots_at_target"], rows)


def write_maxcut(folder: Path, recs: list[dict]) -> None:
    rows = []
    for r in recs:
        for run in r["runs"]:
            k = run["run"]
            side = [q + 1 for q, b in enumerate(bits(run["best"], r["n"])) if b]
            p = folder / "solutions" / r["name"] / f"run-{k}.sol"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# cut = {run['value']} ({r['method']} run {k}, best of {run['shots']} shots)\n"
                         + "".join(f"{v}\n" for v in side), encoding="utf-8")
            rows.append([r["name"], run["value"], "", "", k, "", r["cpu"], run["shots"], run["shots_at_target"]])
    _write_csv(folder / "results.csv", ["instance", "reported_cut", "time_to_best_s", "total_time_s", "seed",
                                        "upper_bound", "cpu", "shots", "shots_at_target"], rows)


def write_labs(folder: Path, recs: list[dict]) -> None:
    rows = []
    for r in recs:
        for run in r["runs"]:
            k = run["run"]
            seq = "".join("-" if b else "+" for b in bits(run["best"], r["n"]))      # s_q = 1 - 2 x_q
            p = folder / "solutions" / r["name"] / f"run-{k}.sol"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# E = {run['value']} ({r['method']} run {k}, best of {run['shots']} shots)\n{seq}\n",
                         encoding="utf-8")
            reached = int(run["value"] <= r["target"])
            rows.append([r["name"], k, run["value"], r["target"], reached, "", "", "", "", run["shots"],
                         run["shots_at_target"], run["first_at_target"] or "", r["cpu"]])
    _write_csv(folder / "results.csv", ["instance", "seed", "energy", "target", "reached", "time_to_target_s",
                                        "evals_to_target", "total_time_s", "total_evals", "shots",
                                        "shots_at_target", "first_at_target", "cpu"], rows)


def write_ksat(folder: Path, recs: list[dict]) -> None:
    lines, rows = [], []
    for r in recs:
        for run in r["runs"]:
            k = run["run"]
            lines.append(f"{r['name']} {k} {''.join(map(str, bits(run['best'], r['n'])))}\n")
            rows.append([r["name"], k, "", "", run["value"], run["shots"], run["shots_at_target"],
                         run.get("p", r.get("p", "")), run.get("shots_label", ""), r["cpu"]])
    with gzip.open(folder / "solutions.txt.gz", "wt", encoding="ascii", compresslevel=9) as fh:
        fh.write("# <instance> <run> <assignment: variable 1 first>; best measured shot of each run\n")
        fh.writelines(lines)
    _write_csv(folder / "results.csv", ["instance", "run", "time_to_solution_s", "total_time_s", "unsat", "shots",
                                        "shots_at_target", "p", "shots_label", "cpu"], rows)


def write_marketsplit(folder: Path, recs: list[dict]) -> None:
    rows = []
    for r in recs:
        for run in r["runs"]:
            k = run["run"]
            p = folder / "solutions" / r["name"] / f"run-{k}.sol"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("".join(map(str, bits(run["best"], r["n"]))) + "\n", encoding="utf-8")
            rows.append([r["name"], k, "solved" if run["value"] == 0 else "not solved", "", "", run["value"],
                         r["cpu"], run["shots"], run["shots_at_target"]])
    _write_csv(folder / "results.csv", ["instance", "seed", "status", "time_to_target_s", "total_time_s", "best_l1",
                                        "cpu", "shots", "shots_at_target"], rows)


WRITERS = {"mis": write_mis, "maxcut": write_maxcut, "labs": write_labs, "ksat": write_ksat,
           "marketsplit": write_marketsplit}


def load_raw(raw: Path) -> dict[str, list[dict]]:
    by_method: dict[str, list[dict]] = defaultdict(list)
    for p in sorted(raw.glob("*.jsonl")):
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    by_method[r["method"]].append(r)
    return by_method


def assemble(raw: Path, date: str, run_id: str = "", root: Path = ROOT) -> int:
    by_method = load_raw(raw)
    if not by_method:
        raise SystemExit(f"no *.jsonl in {raw}")
    for key, recs in sorted(by_method.items()):
        m = METHODS[key]
        names = [r["name"] for r in recs]
        groups = {"": recs}
        if key == "ksat-twin":
            groups = defaultdict(list)
            for r in recs:
                groups[r["device"]].append(r)
        elif len(set(names)) != len(names):
            raise SystemExit(f"{key}: an instance appears twice in {raw}")
        for device, rs in sorted(groups.items()):
            rs = sorted(rs, key=lambda r: (r["n"], r["name"]))
            slug = m.folder if not device else f"qaoa-twin-{device.lower().replace(' ', '-')}-sim"
            folder = root / "problems" / m.track / "submissions" / f"{date}_{slug}_qvsc-baselines"
            if folder.exists():
                raise SystemExit(f"{folder} exists: remove it first")
            folder.mkdir(parents=True)
            runs = max(len(r["runs"]) for r in rs)
            (folder / "submission.toml").write_text(
                submission_toml(key, date, runs, [r["cpu"] for r in rs], run_id, device), encoding="utf-8")
            WRITERS[m.track](folder, rs)
            if key == "ksat-twin":
                head = ["instance", "n", "run", "p", "shots", "p_target", "p_target_uniform", "shots_99"]
                rows = [[r["name"], r["n"], run["run"], run["p"], run["shots"], _fmt(r["by_p"][str(run["p"])]["p_target"]),
                         _fmt(r["p_target_uniform"]), _fmt(shots_99(r["by_p"][str(run["p"])]["p_target"]))]
                        for r in rs for run in r["runs"]]
            else:
                head, rows = quantum_rows(rs)
            _write_csv(folder / "quantum.csv", head, rows)
            print(f"wrote {folder.relative_to(root)}: {len(rs)} instances, up to {runs} runs each")
    return 0
