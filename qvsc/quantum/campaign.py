"""The simulated quantum rows of QvsC: noiseless QAOA on every instance with at most 26 qubits.

    python -m qvsc.quantum.campaign list                                  # methods, instances, qubits
    python -m qvsc.quantum.campaign run METHOD --out raw/ [--shard 1/4] [--limit 3]
                                   [--ksat-instances data/ksat] [--pelofske-dataset dataset/]
    python -m qvsc.quantum.campaign assemble --raw raw/ --date 2026-12-11 [--run-id ID]

`run` simulates each instance exactly (state vector, qvsc.quantum.statevector), stores the probability that
one shot is at the target, then draws R = 10 runs of 1,000 shots from the exact output distribution and
keeps, in each run, the best shot as measured: no repair and no local search (MIS: only shots that are
independent sets count). One JSON line per instance goes to raw/<method>[-<i>of<k>].jsonl. `assemble`
(qvsc/quantum/assemble.py) turns those lines into one submission folder per method under
problems/<track>/submissions/, in each track's usual format, with platform = "simulator".

The methods (METHODS below): two depths per track, with angles that are published, trained on other
instances, optimised per instance (p = 1 only) or not trained at all (linear ramp, LR-QAOA). One row per
way of choosing the angles, so that each row has one parameter_training (Max-Cut: four rows):

    mis-p1, mis-lr10                  MIS, 13 graphs with n <= 25: p = 1 optimised per instance; LR-QAOA p = 10
    maxcut-pub1, maxcut-pub10         Max-Cut, the 6 three-regular and SK graphs (n = 20): published angles at
                                      p = 1 and 10 (Wurtz & Lykov for 3-regular graphs, QOKit for SK graphs)
    maxcut-hh-p1, maxcut-hh-lr10      Max-Cut, the 2 heavy-hex graphs (n = 19): p = 1 optimised per instance;
                                      LR-QAOA p = 10 (delta = 0.75, native layout)
    ksat-uf20-p1, ksat-uf20-lr10      SATLIB uf20-91 (1000 formulas): p = 1 angles trained on 10 random
                                      formulas that are not in the benchmark; LR-QAOA p = 10
    ksat-twin                         Pelofske et al. (2023): the circuit of every published hardware run (same
                                      instance, depth, angles and number of shots), without noise
    labs-p1, labs-p12                 LABS N = 10-26: fixed parameters of Shaydulin et al. (2024), from QOKit
    marketsplit-p1, marketsplit-lr10  Market Split m = 3 (n = 20, 12 instances): p = 1 optimised per instance;
                                      LR-QAOA p = 10

Seeds: run k (k = 1..10) of an instance draws its shots with numpy.random.default_rng([k, crc32(name)]),
so every run can be redrawn from the stored angles. No instance of RandCSPBench is simulated.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import platform
import sys
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .problems import (MIS_PENALTY, cut_diagonal, ksat_poly, labs_diagonal, marketsplit_diagonals,
                       marketsplit_poly, maxcut_poly, mis_diagonals, mis_poly, unsat_diagonal)
from .schedules import default_delta, linear_ramp
from .statevector import probabilities, qaoa_state

ROOT = Path(__file__).resolve().parents[2]
MAX_QUBITS = 26
RUNS = 10
SHOTS = 1000
DEEP_P = 10

# Published angles, copied from QOKit (github.com/jpmorganchase/QOKit, Apache-2.0, Copyright JP Morgan
# Chase & Co, commit a00cc72): qokit/assets/maxcut_datasets/fixed_angles_for_regular_graphs.json, degree 3
# (Wurtz & Lykov, Phys. Rev. A 104, 052419 (2021), arXiv:2107.00677) and qokit/assets/best_SK_QAOA_parameters.json.
# Conventions, checked in tests/test_quantum.py: the Wurtz-Lykov angles give exactly the published p = 1
# approximation ratio 0.69245 on the cube graph with qaoa_state(-cut, gamma / 2, -beta); the SK angles are for
# H = sum_{i<j} w_ij Z_i Z_j / sqrt(n), circuit qaoa_state(H, gamma, -beta), the same as
# qaoa_state(-cut, 2 gamma / sqrt(n), -beta) since H = (W - 2 cut) / sqrt(n).
WL3 = {
    1: ([1.2310672582], [0.3926720292]),
    10: ([0.5334327348, 1.0896453962, 1.2199620491, 1.3125201703, 1.3914167145, 1.457514795, 1.547755164,
          1.7642227796, 2.0876020155, 2.2305184485],
         [0.6555835372, 0.5631814865, 0.5138881653, 0.4955842168, 0.4688948672, 0.4357432799, 0.3884706701,
          0.2911761897, 0.2105090454, 0.1123879449]),
}
SK = {
    1: ([0.5], [0.392699072731]),
    10: ([0.2086933036499295, 0.390477506890413, 0.4066203700804079, 0.43022711378667305, 0.4428116645937332,
          0.460858543510569, 0.4877889240485596, 0.5278157392593672, 0.5810304758017589, 0.6411628632839276],
         [0.624470149737008, 0.5035894678743348, 0.443008447502532, 0.40897277910100843, 0.3671569947448266,
          0.3246483460641082, 0.27590561598402813, 0.22064220964873615, 0.15719286427426704,
          0.08484289480993111]),
}


# ------------------------------------------------------------------ instances

@dataclass
class Task:
    """One instance as the simulator sees it. cost: the diagonal the circuit minimises. value: the problem
    value of every basis state (MIS: -1 outside the independent sets). ok: the basis states that count as an
    answer (MIS: independent sets; None = all). at_target: the basis states at the target. better: 'max' or
    'min' for value. spin_scale: largest |coefficient| of the cost in spin form (LR-QAOA divides by it)."""
    track: str
    name: str
    n: int
    cost: np.ndarray
    value: np.ndarray
    at_target: np.ndarray
    better: str
    family: str = ""
    target: float | int | None = None
    ok: np.ndarray | None = None
    spin_scale: float = 1.0
    extra: dict = field(default_factory=dict)


def _small(idx: dict, names=None):
    rows = [(name, row) for name, row in idx.items() if int(row["n"]) <= MAX_QUBITS and (names is None or name in names)]
    return sorted(rows, key=lambda kv: (int(kv[1]["n"]), kv[0]))


def mis_instances(names=None):
    from qvsc.mis.registry import load_index
    return [(n, int(r["n"])) for n, r in _small(load_index(), names)]


def mis_tasks(names=None):
    from qvsc.mis.graph import read_dimacs
    from qvsc.mis.registry import instance_path, load_index
    for name, row in _small(load_index(), names):
        g = read_dimacs(instance_path(row))
        size, viol = mis_diagonals(g)
        ok = viol == 0
        cost = -size.astype(np.float64) + MIS_PENALTY * viol
        best = int(row["best_known"])
        yield Task("mis", name, g.n, cost, np.where(ok, size, -1).astype(np.int32), ok & (size >= best), "max",
                   row["family"], best, ok, mis_poly(g).to_spin().max_abs_coefficient(), {"edges": len(g.edges)})


def maxcut_instances(names=None):
    from qvsc.maxcut.registry import load_index
    return [(n, int(r["n"])) for n, r in _small(load_index(), names)]


def maxcut_tasks(names=None):
    from qvsc.maxcut.graph import read_maxcut
    from qvsc.maxcut.registry import instance_path, load_index, target
    for name, row in _small(load_index(), names):
        g = read_maxcut(instance_path(row))
        cut = cut_diagonal(g)
        t = target(row)
        if t is None:
            raise SystemExit(f"{name}: no target")
        yield Task("maxcut", name, g.n, -cut.astype(np.float64), cut, cut >= t, "max", row["family"], int(t), None,
                   maxcut_poly(g).to_spin().max_abs_coefficient(), {"edges": len(g.edges)})


def ksat_instances(source: str, names=None):
    from qvsc.ksat.registry import load_index
    idx = {n: r for n, r in load_index().items() if r["source"] == source}
    return [(n, int(r["n"])) for n, r in _small(idx, names)]


def ksat_tasks(instances: Path, source: str, names=None):
    """K-SAT instances of one source (satlib or pelofske2023; never randcspbench)."""
    from qvsc.ksat.cnf import read_cnf
    from qvsc.ksat.registry import instance_file, load_index, target_unsat
    if source not in ("satlib", "pelofske2023"):
        raise ValueError("QvsC runs no baseline on RandCSPBench")
    idx = {n: r for n, r in load_index().items() if r["source"] == source}
    for name, row in _small(idx, names):
        f = read_cnf(instance_file(instances, row))
        unsat = unsat_diagonal(f)
        t = target_unsat(row)
        yield Task("ksat", name, f.n, unsat.astype(np.float64), unsat, unsat <= t, "min", row["source"], int(t),
                   None, ksat_poly(f).to_spin().max_abs_coefficient(), {"m": len(f.clauses)})


LABS_MIN_N = 10     # the fixed parameters of Shaydulin et al. start at N = 10 (below: parameters optimised per N)


def labs_instances(names=None):
    from qvsc.labs.registry import load_index, parse_name
    return [(n, int(r["n"])) for n, r in _small(load_index(), names)
            if not parse_name(n)[1] and int(r["n"]) >= LABS_MIN_N]


def labs_tasks(names=None):
    from qvsc.labs.registry import load_index, parse_name
    for name, row in _small(load_index(), names):
        n, skew = parse_name(name)
        if skew or n < LABS_MIN_N:
            continue         # skew-symmetric sequences are a subspace, not the 2^N states QAOA explores
        e = labs_diagonal(n)
        best = int(row["best_known"])
        yield Task("labs", name, n, e.astype(np.float64), e, e <= best, "min", "labs", best)


def marketsplit_instances(names=None):
    from qvsc.marketsplit.registry import load_index
    return [(n, int(r["n"])) for n, r in _small(load_index(), names)]


def marketsplit_tasks(names=None):
    from qvsc.marketsplit.instance import read_instance
    from qvsc.marketsplit.registry import instance_path, load_index
    for name, row in _small(load_index(), names):
        inst = read_instance(instance_path(name, row["family"]))
        l1, l2 = marketsplit_diagonals(inst)
        yield Task("marketsplit", name, inst.n, l2.astype(np.float64), l1, l1 == 0, "min", row["family"], 0, None,
                   marketsplit_poly(inst).to_spin().max_abs_coefficient(), {"m": len(inst.b)})


# ------------------------------------------------------------------ angles

def optimise_p1(objective, scale: float) -> tuple[float, float, int, float]:
    """(gamma, beta, evaluations, value) minimising objective(gamma, beta) for p = 1: a 10 x 10 grid (gamma
    log-spaced over [0.02, pi] / scale, beta over [-pi/2, pi/2), the period of the mixer up to a global
    phase), then a pattern search from the best grid point that halves its steps four times."""
    g_grid = np.geomspace(0.02, math.pi, 10) / scale
    b_grid = np.linspace(-math.pi / 2, math.pi / 2, 10, endpoint=False)
    evals, best = 0, (math.inf, 0.0, 0.0)
    for g in g_grid:
        for b in b_grid:
            e = objective(float(g), float(b))
            evals += 1
            if e < best[0]:
                best = (e, float(g), float(b))
    e0, g, b = best
    dg, db = g * 0.25, float(b_grid[1] - b_grid[0]) / 2
    for _ in range(4):
        moved = True
        while moved:
            moved = False
            for gg, bb in ((g + dg, b), (g - dg, b), (g, b + db), (g, b - db)):
                if gg <= 0:
                    continue
                e = objective(gg, bb)
                evals += 1
                if e < e0 - 1e-12:
                    e0, g, b, moved = e, gg, bb, True
        dg, db = dg / 2, db / 2
    return g, b, evals, e0


def expected_cost(task: Task, gammas, betas) -> float:
    return float(probabilities(qaoa_state(task.cost, gammas, betas)) @ task.cost)


def angles_per_instance(task: Task):
    g, b, evals, e = optimise_p1(lambda g, b: expected_cost(task, [g], [b]), task.spin_scale)
    return [g], [b], {"training": "per-instance",
                      "how": "p = 1 angles minimising the expected cost of this instance on the simulator: 10 x 10 "
                             "grid then pattern search", "evaluations": evals}


def angles_lr(task: Task, topology: str, p: int = DEEP_P):
    delta = default_delta(topology, task.n)
    g, b = linear_ramp(p, delta)
    s = task.spin_scale
    return [x / s for x in g], b, {"training": "none", "how": f"LR-QAOA linear ramp, delta = {delta} "
                                   f"({topology} rule of Montanez-Barrera et al.), cost divided by {s:g}",
                                   "delta": delta, "normalisation": s}


def random_3sat(n: int, m: int, seed: int):
    """A uniformly random 3-SAT formula: m clauses of 3 distinct variables with random signs."""
    from qvsc.ksat.cnf import CNF
    rng = np.random.default_rng(seed)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, size=3, replace=False) + 1
        sg = rng.integers(0, 2, size=3)
        clauses.append(tuple(int(v) if s else -int(v) for v, s in zip(vs, sg)))
    return CNF(n, clauses)


UF20_TRAIN_SEEDS = tuple(range(1, 11))


def train_uf20_p1():
    """p = 1 angles for uf20-91 trained on 10 random 3-SAT formulas with n = 20, m = 91 (random_3sat, seeds
    1..10; not SATLIB formulas, so no benchmark instance is used): the angles minimising the mean expected
    number of unsatisfied clauses, with the search of optimise_p1."""
    costs, scales = [], []
    for seed in UF20_TRAIN_SEEDS:
        f = random_3sat(20, 91, seed)
        costs.append(unsat_diagonal(f).astype(np.float64))
        scales.append(ksat_poly(f).to_spin().max_abs_coefficient())
    t0 = time.process_time()

    def mean_cost(g, b):
        return sum(float(probabilities(qaoa_state(c, [g], [b])) @ c) for c in costs) / len(costs)
    g, b, evals, e = optimise_p1(mean_cost, sum(scales) / len(scales))
    return [g], [b], {"training": "transferred",
                      "how": "p = 1 angles minimising the mean expected number of unsatisfied clauses of 10 random "
                             "3-SAT formulas with n = 20, m = 91 (qvsc.quantum.campaign.random_3sat, seeds 1-10), "
                             "not SATLIB formulas", "evaluations": evals, "training_mean_unsat": e,
                      "training_cpu_s": round(time.process_time() - t0, 1)}


def angles_labs(n: int, p: int):
    """The fixed parameters of Shaydulin et al. (2024) for N >= 10 (problems/labs/reference/qokit/, from QOKit
    QAOA_with_fixed_parameters_p_opt.json). QOKit's phase layer is exp(-i gamma E / 2), so gamma / 2 here."""
    ref = ROOT / "problems" / "labs" / "reference" / "qokit" / "fixed_parameters.csv.gz"
    with gzip.open(ref, "rt", encoding="utf-8") as fh:
        row = next(r for r in csv.DictReader(fh) if int(r["N"]) == n and int(r["p"]) == p)
    g = [float(x) / 2 for x in row["gamma"].split()]
    b = [float(x) for x in row["beta"].split()]
    return g, b, {"training": "transferred", "how": "fixed parameters of Shaydulin et al. (2024), QOKit "
                  "QAOA_with_fixed_parameters_p_opt.json", "p_target_published": float(row["p_opt_fixed"])}


def angles_maxcut(task: Task, p: int):
    """Published angles: Wurtz-Lykov for 3-regular graphs, QOKit's SK angles for SK graphs."""
    if task.family == "reg3":
        g, b = WL3[p]
        return [x / 2 for x in g], [-x for x in b], {
            "training": "transferred", "how": "fixed angles of Wurtz & Lykov (2021) for 3-regular graphs, QOKit "
                                              "fixed_angles_for_regular_graphs.json"}
    if task.family == "sk":
        g, b = SK[p]
        return [x * 2 / math.sqrt(task.n) for x in g], [-x for x in b], {
            "training": "transferred", "how": "angles for the Sherrington-Kirkpatrick model, QOKit "
                                              "best_SK_QAOA_parameters.json"}
    raise ValueError(f"{task.name}: no published angles for family {task.family}")


# ------------------------------------------------------------------ methods

@dataclass
class Method:
    key: str
    track: str            # mis | maxcut | ksat | labs | marketsplit
    folder: str           # submission folder: <date>_<folder>_qvsc-baselines
    p: str                # depth, as shown
    method: str           # submission.toml method
    angles: str           # how angles_for() chooses them
    tuning: str           # literature | none (BASELINES.md)
    training: str         # parameter_training of [submission.quantum]
    instances: str        # which instances
    families: tuple = ()  # only these families (empty: all)


METHODS = {m.key: m for m in [
    Method("mis-p1", "mis", "qaoa-p1-sim", "1", "QAOA p = 1, angles optimised per instance (noiseless simulator)",
           "per-instance", "none", "per-instance", "mis"),
    Method("mis-lr10", "mis", "lr-qaoa-p10-sim", "10", "LR-QAOA p = 10, linear ramp (noiseless simulator)",
           "lr:NL", "literature", "none", "mis"),
    Method("maxcut-pub1", "maxcut", "qaoa-p1-published-sim", "1", "QAOA p = 1, published angles for 3-regular and "
           "SK graphs (noiseless simulator)", "maxcut:1", "literature", "transferred", "maxcut", ("reg3", "sk")),
    Method("maxcut-pub10", "maxcut", "qaoa-p10-published-sim", "10", "QAOA p = 10, published angles for 3-regular "
           "and SK graphs (noiseless simulator)", "maxcut:10", "literature", "transferred", "maxcut", ("reg3", "sk")),
    Method("maxcut-hh-p1", "maxcut", "qaoa-p1-sim", "1", "QAOA p = 1, angles optimised per instance (noiseless "
           "simulator)", "per-instance", "none", "per-instance", "maxcut", ("heavyhex",)),
    Method("maxcut-hh-lr10", "maxcut", "lr-qaoa-p10-sim", "10", "LR-QAOA p = 10, linear ramp (noiseless simulator)",
           "lr:NL", "literature", "none", "maxcut", ("heavyhex",)),
    Method("ksat-uf20-p1", "ksat", "qaoa-p1-sim", "1", "QAOA p = 1, transferred angles (noiseless simulator)",
           "uf20", "none", "transferred", "satlib"),
    Method("ksat-uf20-lr10", "ksat", "lr-qaoa-p10-sim", "10", "LR-QAOA p = 10, linear ramp (noiseless simulator)",
           "lr:FC", "literature", "none", "satlib"),
    Method("ksat-twin", "ksat", "qaoa-twin-sim", "1-20", "QAOA circuits of Pelofske et al. without noise "
           "(noiseless simulator)", "pelofske", "literature", "per-instance", "pelofske2023"),
    Method("labs-p1", "labs", "qaoa-p1-sim", "1", "QAOA p = 1, fixed parameters of Shaydulin et al. (noiseless "
           "simulator)", "labs:1", "literature", "transferred", "labs"),
    Method("labs-p12", "labs", "qaoa-p12-sim", "12", "QAOA p = 12, fixed parameters of Shaydulin et al. "
           "(noiseless simulator)", "labs:12", "literature", "transferred", "labs"),
    Method("marketsplit-p1", "marketsplit", "qaoa-p1-sim", "1", "QAOA p = 1, angles optimised per instance "
           "(noiseless simulator)", "per-instance", "none", "per-instance", "marketsplit"),
    Method("marketsplit-lr10", "marketsplit", "lr-qaoa-p10-sim", "10", "LR-QAOA p = 10, linear ramp (noiseless "
           "simulator)", "lr:FC", "literature", "none", "marketsplit"),
]}


def instances_for(m: Method) -> list[tuple[str, int]]:
    out = {"mis": mis_instances, "maxcut": maxcut_instances, "labs": labs_instances,
           "marketsplit": marketsplit_instances}.get(m.instances, lambda: ksat_instances(m.instances))()
    if m.families:
        from qvsc.maxcut.registry import load_index
        fam = {n: r["family"] for n, r in load_index().items()}
        out = [(n, q) for n, q in out if fam[n] in m.families]
    return out


def tasks_for(m: Method, ksat_dir: Path | None, names=None):
    if m.instances in ("satlib", "pelofske2023"):
        if ksat_dir is None:
            raise SystemExit(f"{m.key}: give --ksat-instances (the folder of python -m qvsc.ksat.fetch --out)")
        return ksat_tasks(ksat_dir, m.instances, names)
    return {"mis": mis_tasks, "maxcut": maxcut_tasks, "labs": labs_tasks,
            "marketsplit": marketsplit_tasks}[m.instances](names)


def angles_for(m: Method, task: Task, cache: dict):
    a = m.angles
    if a == "per-instance":
        return angles_per_instance(task)
    if a.startswith("lr:"):
        return angles_lr(task, a[3:])
    if a.startswith("labs:"):
        return angles_labs(task.n, int(a[5:]))
    if a.startswith("maxcut:"):
        return angles_maxcut(task, int(a[7:]))
    if a == "uf20":
        if "uf20" not in cache:
            cache["uf20"] = train_uf20_p1()
        g, b, info = cache["uf20"]
        return g, b, dict(info)
    raise ValueError(a)


# ------------------------------------------------------------------ simulation and sampling

def seed_for(name: str, k: int) -> list[int]:
    return [k, zlib.crc32(name.encode())]


def draw(cum: np.ndarray, shots: int, rng) -> np.ndarray:
    """`shots` basis indices from the cumulative distribution cum."""
    u = rng.random(shots) * cum[-1]
    return np.minimum(np.searchsorted(cum, u, side="right"), cum.size - 1)


def run_record(task: Task, idx: np.ndarray, k: int) -> dict:
    """One run: its best shot that counts (basis index, or None when no shot counts), the value of that
    shot, the shots at the target and the first of them (1-based), as measured."""
    at = task.at_target[idx]
    cand = idx if task.ok is None else idx[task.ok[idx]]
    best = None
    if cand.size:
        v = task.value[cand]
        best = int(cand[int(np.argmax(v)) if task.better == "max" else int(np.argmin(v))])
    return {"run": k, "shots": int(idx.size), "best": best, "value": None if best is None else int(task.value[best]),
            "shots_at_target": int(at.sum()), "first_at_target": int(np.argmax(at)) + 1 if at.any() else None}


def simulate(task: Task, gammas, betas, info: dict, runs: int = RUNS, shots: int = SHOTS) -> dict:
    t0 = time.process_time()
    pr = probabilities(qaoa_state(task.cost, gammas, betas))
    cum = np.cumsum(pr)
    rec = {"track": task.track, "name": task.name, "n": task.n, "family": task.family, "target": task.target,
           "p": len(gammas), "gammas": [float(x) for x in gammas], "betas": [float(x) for x in betas],
           "angles": info, "p_target": float(pr[task.at_target].sum()),
           "p_target_uniform": float(task.at_target.sum()) / task.at_target.size,
           "expected_cost": float(pr @ task.cost)}
    if task.ok is not None:
        rec["p_ok"] = float(pr[task.ok].sum())
    rec["runs"] = [run_record(task, draw(cum, shots, np.random.default_rng(seed_for(task.name, k))), k)
                   for k in range(1, runs + 1)]
    rec["sim_cpu_s"] = round(time.process_time() - t0, 3)
    rec.update(task.extra)
    return rec


def run_twins(dataset: Path, ksat_dir: Path):
    """The noiseless twin of every published hardware run of Pelofske et al. (2023): same instance, same p,
    the published angles of that p (problems.md: beta_1..beta_p, gamma_1..gamma_p; phase exp(-i gamma C) with
    C = satisfied clauses, i.e. cost -unsat) and as many shots as the device file holds. One record per
    device and instance: every file of that device is one run (seed [k, crc32(device|instance)], k = the
    position of the file in the sorted list)."""
    from qvsc.ksat.sources import parse_pelofske_problems, pelofske_samples
    probs = parse_pelofske_problems((dataset / "problems.md").read_text(encoding="utf-8"))
    tasks = {t.n: t for t in ksat_tasks(ksat_dir, "pelofske2023")}
    files: dict[tuple[str, int], list] = {}
    for dev, p, n, label, samples in pelofske_samples(dataset):
        files.setdefault((dev, n), []).append((p, label or "", int(sum(samples.values()))))
    dist: dict[tuple[int, int], tuple] = {}
    for (dev, n), runs in sorted(files.items()):
        task = tasks[n]
        if (n, 0) not in dist:
            if not np.array_equal(unsat_diagonal(probs[n]["cnf"]), task.value):
                raise SystemExit(f"{task.name}: the instance file and dataset/problems.md differ")
            dist[(n, 0)] = None
        rec = {"track": "ksat", "name": task.name, "n": n, "family": "pelofske2023", "target": task.target,
               "device": dev, "angles": {"training": "per-instance", "how": "angles published by Pelofske et al. "
                                         "for each depth p (dataset/problems.md), the ones run on the device"},
               "runs": [], "by_p": {}}
        t0 = time.process_time()
        for k, (p, label, shots) in enumerate(sorted(runs), 1):
            if (n, p) not in dist:
                ang = probs[n]["angles"][p - 1]
                pr = probabilities(qaoa_state(-task.cost, ang[p:], ang[:p]))
                dist[(n, p)] = (pr, np.cumsum(pr))
            pr, cum = dist[(n, p)]
            r = run_record(task, draw(cum, shots, np.random.default_rng([k, zlib.crc32(f"{dev}|{task.name}".encode())])), k)
            r.update(p=p, shots_label=label)
            rec["runs"].append(r)
            rec["by_p"][str(p)] = {"p_target": float(pr[task.at_target].sum()), "expected_unsat": float(pr @ task.cost)}
        rec["p_target_uniform"] = float(task.at_target.sum()) / task.at_target.size
        rec["sim_cpu_s"] = round(time.process_time() - t0, 3)
        yield rec


# ------------------------------------------------------------------ CLI

def cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def cmd_run(a) -> int:
    m = METHODS[a.method]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    i, k = (int(x) for x in a.shard.split("/")) if a.shard else (1, 1)
    path = out / (f"{m.key}-{i}of{k}.jsonl" if k > 1 else f"{m.key}.jsonl")
    cpu = cpu_model()
    ksat_dir = Path(a.ksat_instances) if a.ksat_instances else None
    with open(path, "w", encoding="utf-8") as fh:
        if m.key == "ksat-twin":
            if not a.pelofske_dataset or ksat_dir is None:
                raise SystemExit("ksat-twin: give --pelofske-dataset and --ksat-instances")
            for rec in run_twins(Path(a.pelofske_dataset), ksat_dir):
                rec.update(method=m.key, cpu=cpu)
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                print(f"{m.key} {rec['device']} {rec['name']}: {len(rec['runs'])} runs, {rec['sim_cpu_s']} s", flush=True)
            print(f"wrote {path}")
            return 0
        names = [n for n, _ in instances_for(m)]
        if a.names:
            names = [n for n in names if n in a.names.split(",")]
        if a.limit:
            names = names[: a.limit]
        mine = set(names[i - 1::k])
        cache: dict = {}
        for task in tasks_for(m, ksat_dir, mine):
            t0, c0 = time.time(), time.process_time()
            g, b, info = angles_for(m, task, cache)
            rec = simulate(task, g, b, info)
            rec.update(method=m.key, cpu=cpu, wall_s=round(time.time() - t0, 2),
                       cpu_s=round(time.process_time() - c0, 2))
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            print(f"{m.key} {task.name} n={task.n} p={len(g)} P(target)={rec['p_target']:.4g} "
                  f"(uniform {rec['p_target_uniform']:.2g}) best={[r['value'] for r in rec['runs']]} "
                  f"{rec['wall_s']} s", flush=True)
    print(f"wrote {path}")
    return 0


def cmd_list(a) -> int:
    total = 0
    for m in METHODS.values():
        inst = instances_for(m)
        total += len(inst)
        ns = sorted({n for _, n in inst})
        print(f"{m.key:18s} {m.track:12s} {len(inst):5d} instances, n = {ns[0]}-{ns[-1]}, p = {m.p}: {m.method}")
    print(f"{total} instance-method pairs")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("method", choices=sorted(METHODS))
    r.add_argument("--out", required=True)
    r.add_argument("--shard", default="", help="i/k: the i-th of k interleaved shares of the instances")
    r.add_argument("--limit", type=int, default=0, help="only the first instances, by size (smoke test)")
    r.add_argument("--names", default="", help="only these instances (comma-separated)")
    r.add_argument("--ksat-instances", default="", help="folder of python -m qvsc.ksat.fetch --out")
    r.add_argument("--pelofske-dataset", default="", help="dataset/ folder of Zenodo record 8201693 (ksat-twin)")
    s = sub.add_parser("assemble")
    s.add_argument("--raw", required=True)
    s.add_argument("--date", required=True)
    s.add_argument("--run-id", default="")
    s.add_argument("--ksat-instances", default="", help="to check the K-SAT assignments")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        return cmd_list(a)
    if a.cmd == "run":
        return cmd_run(a)
    from .assemble import assemble
    return assemble(Path(a.raw), a.date, a.run_id)


if __name__ == "__main__":
    sys.exit(main())
