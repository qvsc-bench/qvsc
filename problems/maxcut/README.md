# QvsC track: Max-Cut

The second problem of [QvsC](../../README.md). Given a graph with integer edge weights, split the
vertices into two sides so that the total weight of the edges between the sides is as large as possible.

Why Max-Cut? It is the standard benchmark of quantum optimisation. It is the textbook QAOA problem,
and it is equivalent to finding the ground state of a zero-field Ising spin glass, which is what
quantum annealers sample natively on their own hardware graph (other graphs need minor embedding).
Many quantum-optimisation demonstrations use it. It also has some of the strongest classical
heuristics and exact solvers, so it is where a fair comparison matters most.

Equivalence used throughout: with spins s_i = ±1 and weights w_ij, the cut value is
(W − Σ w_ij s_i s_j) / 2, where W is the sum of all weights. Maximising the cut is minimising the
Ising energy H(s) = Σ w_ij s_i s_j.

## Instances

401 instances in four groups. Sources, licences and how optima are known: [`instances/SOURCES.md`](instances/SOURCES.md).
Why each family is here and how hard it is: [INSTANCES.md](../../INSTANCES.md#max-cut).

| Group | Families | # | n (vertices) | What they are |
|:--|:--|--:|--:|:--|
| Literature | `gset`, `biqmac`, `mqlib` | 283 | 60 – 20,000 | the classical Max-Cut benchmarks: G-set, the Biq Mac library (optimal values published), DIMACS tori and 3D spin glasses from MQLib. Each comes with the best value reported in the literature |
| Hardware-native | `pegasus`, `zephyr`, `heavyhex` | 40 | 19 – 5,640 | the qubit connectivity graphs of D-Wave (Pegasus, Zephyr) and IBM (Eagle, Heron and generic heavy-hex), with random ±1 weights. On the ideal device graph they run with no embedding (annealers) and no SWAP gates (QAOA); real devices miss a few qubits and couplers |
| QAOA | `reg3`, `sk` | 50 | 20 – 10,000 | random 3-regular graphs and Sherrington–Kirkpatrick ±1 instances, the families used in many QAOA papers |
| Planted | `planted` | 28 | 32 – 5,640 | new to QvsC: instances built so that the optimum is known by construction (frustrated loops on hardware graphs, integer Wishart ensemble on complete graphs). Several are not solved by any baseline |

### Tracks

The leaderboard is computed separately on six subsets of instances, so a method can be compared on the
instances it was designed for:

| Track | Instances | Who it is for |
|:--|:--|:--|
| `all` | all 401 | general comparison |
| `literature` | G-set, Biq Mac, MQLib | comparison with decades of classical results |
| `hardware-native` | Pegasus, Zephyr, heavy-hex, and the planted instances on those graphs | quantum annealers and QAOA on the native qubit graph |
| `qaoa` | 3-regular and SK, all sizes | QAOA and its classical competitors |
| `planted` | the 28 planted instances | anyone who wants a certified answer: here the optimum is known |
| `gate-scale` | every instance with n ≤ 156 | gate-based devices with one qubit per vertex (156 = IBM Heron r2). Dense graphs of this size still need SWAP routing |

## How the leaderboard works

### The target of an instance

Every instance has a **target**, the value a method is measured against:

* for planted instances, the optimum, known by construction;
* otherwise, the larger of two numbers: the best cut **verified in this repository** (a solution file
  that CI has checked) and the best value **reported in the literature**.

Literature values are used as targets but never treated as verified: if nobody here can reproduce
one, the instance is marked `below-reference`. The `best_known` column changes only when a
solution file reaches a higher value.

### The columns

Each track shows the main table that every problem of QvsC shares (columns, definitions and examples:
[METRICS.md](../../METRICS.md)). For Max-Cut:

| Column | Meaning for Max-Cut |
|:--|:--|
| **At target** | instances where the best cut of the R runs is at least the target / instances in the track |
| **Attempted** | instances with a solution file in the submission / instances in the track |
| **Runs** | R, the runs per instance: 10 for QvsC's cheap stochastic baselines and simulated rows, 1 for exact or deterministic ones; published rows show what their source reports (runs, or "best reported") ([METRICS.md, Runs per instance](../../METRICS.md#runs-per-instance)) |
| **Mean gap** | average of (target − cut) / target over the attempted instances, cut of the best run (see below) |
| **Median time to target** | per instance, the median over the runs that reach the target of the wall-clock time at which the run first reached it; then the median over the instances at target |
| **Budget** | the time limit per run declared by the submitter |

Rows are sorted by instances at target, then mean gap, then time. There is no Max-Cut-specific table:
the usual cut / target ratio is contained in the gap.

### How to read the mean gap

For each attempted instance we take the distance of the verified cut from the instance's target,
divided by the target, then average. Example: the target of G39 is 2,408. A run that finds a cut of
2,390 has a gap of (2408 − 2390) / 2408 = 0.75% on G39. Papers on Max-Cut often quote the ratio
cut / target instead (99.25% here): the mean gap is exactly 100% minus the mean ratio. A mean gap of
0.24% means that the method's cuts are, on average, 0.24% below the best values known.

Three caveats:

1. **It is relative to the target, not to the true optimum.** Where the optimum is not known,
   0% means "as good as the best value known", not "optimal". The target is certainly the optimum
   only for planted instances, for instances with status `optimal`, and (on the authors' word) for
   the Biq Mac optimal values.
2. **It looks small.** On Max-Cut even trivial methods cut most of the weight (the greedy baseline
   has a mean gap of about 11%), so the difference between 0.8% and 0.2% is large in practice.
   Read the mean gap together with the instances at target.
3. **It moves with the target.** When a submission raises a best-known value, the target goes up
   and every other submission's gap on that instance grows. This is intended: the leaderboard
   always measures the distance from the best value known.

The ratio cut / target is not the approximation ratio of approximation-algorithm theory (cut / optimum,
guaranteed in the worst case, e.g. 0.878 for Goemans–Williamson): it is an empirical average over a
fixed set of instances.

### How to read the time to target

Time-to-target (also called time-to-solution) is the usual way to compare a fast method with a slow
one: not "how good is the final answer" but "how long until the answer reaches the target". It is
computed only on the instances the method hits; on the others it never reached the target.

Why not a looser threshold such as 99% of the target? On Max-Cut it does not discriminate: the
reference simulated annealing reaches 99% of the target on 391 of 401 instances with the best of its
10 runs (377 with the median run, 368 with run 1 alone), with a median time of about 0.01 s. Only
reaching the target itself separates good methods from very good ones.

* It is computed from the submission's trajectory files (`trajectories/<instance>.traj`, one line
  `time_s cut` per improvement), so it is recomputed against the current target whenever the target
  moves. Without trajectories, the `time_to_best_s` column of `results.csv` is used.
* It is a median over the instances the method hits, which are not the same instances for every
  method: compare times between two methods only together with their hits.
* Times of QvsC's own runs are **measured by QvsC** (upright in the tables); the times of other rows are
  **declared** by the submitter or the paper (italics). Either way they come from different machines:
  budgets and hardware are in each `submission.toml`, and the reference baselines are documented in
  [REPRODUCE.md](REPRODUCE.md).

### Status of an instance

In `instances/index.csv` and in the per-instance table of `LEADERBOARD.md`:

| Status | Meaning |
|:--|:--|
| `optimal` | a verified solution reaches a proven upper bound (exhaustive search, CP-SAT, or the planted optimum) |
| `best-known` | the verified best is at least the literature value, but optimality is not proven here |
| `below-reference` | no solution in this repository reaches the literature value (or the planted optimum) yet |
| `open` | no solution yet |

## Quick start

From the repository root (Python ≥ 3.11, no dependencies):

```bash
# check a solution (the vertices of one side of the cut, one per line, 1-based)
python -m qvsc.maxcut.verify problems/maxcut/instances/gset/G1.mc.gz my_G1.sol

# run the baselines
g++ -O3 -std=c++17 -o problems/maxcut/baselines/maxcut_heur problems/maxcut/baselines/maxcut_heur.cpp
zcat problems/maxcut/instances/gset/G1.mc.gz | problems/maxcut/baselines/maxcut_heur sa - --time 10 --out G1.sol --trajectory G1.traj
python problems/maxcut/baselines/greedy_ls.py problems/maxcut/instances/reg3/reg3-n100-s1.mc.gz --out r.sol
pip install ortools && python problems/maxcut/baselines/cpsat.py problems/maxcut/instances/biqmac/g05_60.0.mc.gz --time 30

# run a baseline on every instance (writes a submission folder)
python problems/maxcut/scripts/run_baselines.py tabu --time 10 --jobs 4
```

A quantum sampler usually returns spins or bits. To write a solution file from a bit string `x`
(one character per vertex): `print("\n".join(str(i + 1) for i, b in enumerate(x) if b == "1"))`.

## Baselines

| Baseline | What it is | Why it is here |
|:--|:--|:--|
| `greedy_ls` | greedy placement + 1-flip local search, pure Python | the floor |
| `sa` | simulated annealing, Metropolis 1-flip moves, restarts with doubled length (C++) | the classical analogue of quantum annealing |
| `tabu` | 1-flip tabu search with incremental gains and perturbation restarts (C++) | tabu search is the core of the best Max-Cut heuristics (e.g. breakout local search) |
| `bm` | Burer–Monteiro low-rank SDP (mixing method) + Goemans–Williamson rounding + local search (C++) | Goemans–Williamson is the classical algorithm QAOA is most often compared with |
| `cpsat` | Google OR-Tools CP-SAT on the XOR formulation | a free exact solver: finds solutions and proves upper bounds on small instances |
| `exact` | Gray-code enumeration of all cuts, n ≤ 32 (C++) | certifies the optimum of the smallest instances, the size of many QAOA experiments |

These are deliberately simple, readable reference implementations (a few hundred lines in total),
not the state of the art: a quantum method that beats them has cleared the first bar, not the last.
Stronger classical solvers (Biq Mac/BiqBin, McSparse, simulated bifurcation, parallel tempering) are
welcome as ordinary submissions, and raise the bar for everyone.

### Published results (reported rows)

The state of the art on the literature instances is shown with its published results, not re-run
([BASELINES.md](../../BASELINES.md)). Each row is a folder of `reference/literature/` with `meta.toml`
(source, page, machine, budget) and `results.csv`; values are taken as printed, never set a best-known value,
and are shown in italics where they give a time.

| Row | Instances | What it is |
|:--|--:|:--|
| MOH (Ma & Hao) | 71 G-set + 20 sg3dl | best of 20 runs of up to 30–240 min, Xeon E5440; arXiv:1510.09156v1, Table 1 |
| BLS (Benlic & Hao) | 71 G-set | best of 20 runs of 200,000 n iterations, Xeon E5440; Table 2 |
| MQLib, best of 37 heuristics | 283 | best final value of 37 heuristics × 5 seeds at MQLib's short per-instance limits (median 0.27 s) |
| MQLib, BURER2002 | 283 | the same, Burer–Monteiro–Zhang heuristic only |

The table "Published methods against QvsC's own runs" under each main table compares every published row
with QvsC's runs on exactly the instances it reports. The MQLib rows are rebuilt by
`scripts/import_mqlib.py` from `data/results.zip` of the [MQLib repository](https://github.com/MQLib/MQLib).

On 12 of the 20 3D spin glasses (sg3dl, n = 1000 and 2744) MOH reports a larger cut than any found here,
so since December 2026 their target is the MOH value (instances `3dl*` of the paper, same names and sizes).

## Layout

```
instances/      graphs (*.mc.gz) by family, index.csv, references.csv, planted.csv, topologies/, SOURCES.md
baselines/      maxcut_heur.cpp (sa, tabu, bm, exact), greedy_ls.py, cpsat.py
scripts/        import_sources.py (rebuild instances), run_baselines.py, import_mqlib.py (MQLib rows)
submissions/    one folder per submitted method
reference/      published results (reported rows), one folder per publication
LEADERBOARD.md  generated, do not edit
```

How the reference baselines were run (machine, versions, seeds, budgets): [REPRODUCE.md](REPRODUCE.md).

Submitting: see [CONTRIBUTING.md](../../CONTRIBUTING.md).
