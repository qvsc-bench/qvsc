# KaMIS: the classical reference for the MIS track

[KaMIS](https://github.com/KarlsruheMIS/KaMIS) (Karlsruhe Maximum Independent Sets) is an open-source
(MIT) collection of state-of-the-art algorithms for maximum independent set, developed at Karlsruhe and
Heidelberg. QvsC uses it as the classical reference for the MIS track, for two jobs:

1. **set the bar** that a quantum or hybrid method has to clear, with two strong heuristics
   (ReduMIS and OnlineMIS);
2. **certify optima** with an exact solver (branch-and-reduce), so that the leaderboard can say on which
   instances the best-known value is proven optimal and on which it is only the best found so far.

Everything needed to repeat the runs is in this repository: the KaMIS source code at a fixed commit
([`third_party/KaMIS`](../../../third_party/README.md)), the build script, the run script, the
GitHub Actions workflow that produced the submitted results, and a notebook that rebuilds the tables
and figures from the submission folders ([`notebooks/mis_kamis.ipynb`](../../../notebooks/mis_kamis.ipynb)).

## The three programs

| Program | Submission | What it is | Paper |
|:--|:--|:--|:--|
| `redumis` | `*_kamis-redumis_qvsc-baselines` | evolutionary algorithm that applies exact reductions, then evolves a population of solutions of the reduced graph (graph-partitioning-based crossovers); heuristic | Lamm, Sanders, Schulz, Strash, Werneck, *Finding near-optimal independent sets at scale*, J. Heuristics 23 (2017), [doi:10.1007/s10732-017-9337-x](https://doi.org/10.1007/s10732-017-9337-x) |
| `online_mis` | `*_kamis-online-mis_qvsc-baselines` | the ARW iterated local search, accelerated by removing high-degree vertices and applying simple reductions on the fly; heuristic | Dahlum, Lamm, Sanders, Schulz, Strash, Werneck, *Accelerating local search for the maximum independent set problem*, SEA 2016, [doi:10.1007/978-3-319-38851-9_9](https://doi.org/10.1007/978-3-319-38851-9_9) |
| `branch_reduce` (upstream name `weighted_branch_reduce`) | `*_kamis-branch-reduce_qvsc-baselines` | exact branch-and-reduce for maximum *weight* independent set, run with every weight equal to 1; proves optimality when it finishes | Lamm, Schulz, Strash, Williger, Zhang, *Exactly solving the maximum weight independent set problem on large real-world graphs*, ALENEX 2019, [arXiv:1810.10834](https://arxiv.org/abs/1810.10834) |

KaMIS was designed for large sparse graphs. Several MIS instances of QvsC are small and dense (they are
complements of clique benchmarks), where reductions remove little; the results below should be read with
that in mind. KaMIS also contains the unweighted exact solver *struction* and the weighted MMWIS; QvsC does
not use them (they live in the `mmwis/` part of KaMIS, which depends on a git submodule and is not
copied here).

## Protocol of the reference runs

The exact commands are in [`.github/workflows/mis-kamis.yml`](../../../.github/workflows/mis-kamis.yml).

* **Hardware.** GitHub-hosted `ubuntu-latest` runners (the CPU model is recorded in each
  `submission.toml`). Every program is single-threaded; two instances run at the same time on a runner.
* **Input.** Each DIMACS graph is converted to the METIS format KaMIS reads
  (`qvsc.mis.graph.write_metis`: 1-based, sorted adjacency lists).
* **Budget.** ReduMIS and OnlineMIS: 600 s per instance, seed 1. Branch-and-reduce: 3600 s per instance,
  run twice, once with the reductions for sparse graphs (`--reduction_style=normal`) and once with those
  for dense graphs (`--reduction_style=dense`), because neither setting works on every family. An instance
  counts as solved when either run finishes; column `config` of `results.csv` says which. Each process
  is killed at 1.1 × time limit + 60 s, since branch-and-reduce does not always stop on time; a killed
  run leaves no solution file.
* **Times.** `time_to_best_s` is the time at which ReduMIS/OnlineMIS found their final set, as they print
  it; for branch-and-reduce it is the time to prove optimality (empty on a time-out). `total_time_s` is
  the wall-clock time of the process measured by the run script, including reading the graph.
  `status` is `time limit` (heuristics always use the full budget), `optimal`, `timeout`, `killed`
  or `error`.
* **Checking.** As for every submission, the leaderboard recomputes the size of every set from the
  solution file. Optimality proofs cannot be checked the same way: an `upper_bound` in `results.csv` of an
  exact submission is accepted because the solver is exact. As a safeguard, `qvsc.mis.leaderboard` fails if
  a claimed bound is smaller than any verified solution, and the `bound_source` column of
  `instances/index.csv` lists every independent source of each bound (construction of the EVIL graphs,
  QOBLIB, CP-SAT, KaMIS), so a reader can see which optima are confirmed by more than one method.

## Results of the reference runs (3 December 2026)

Tables and figures: [`notebooks/mis_kamis.ipynb`](../../../notebooks/mis_kamis.ipynb); per-instance values:
the `results.csv` of each submission folder and [`../LEADERBOARD.md`](../LEADERBOARD.md).

* **Exact solver.** Branch-and-reduce proves the optimum of 98 of the 143 instances within one hour:
  all 78 instances of the quantum-scale track (at most 12 s each, median 0.005 s), all 8 `codes` and
  `dimacs-comp` graphs, 58 of the 85 EVIL graphs (none of the 27 unsolved ones has fewer than 180 vertices)
  and 32 of the 50 QOBLIB graphs. The dense-graph reductions solve every instance the sparse-graph ones
  solve, plus 3 more; on the 95 instances both solve, the two optima agree (`all_runs.csv`).
* **Agreement with the other sources.** Every optimum proved by KaMIS equals the value already known
  from construction, QOBLIB or CP-SAT: no conflict. For `p_hat1500-1` KaMIS is the first proof in QvsC
  besides QOBLIB's report.
* **No new records.** KaMIS does not improve any best-known value, and the 10 open instances stay open.
* **Heuristics.** ReduMIS (600 s) reaches the best-known value on 133 of 143 instances, OnlineMIS (600 s)
  on 128, against 132 for the QvsC ARW local search with 10 s. ReduMIS finds larger sets than ARW on
  `frb59-26-2`, `frb100-40`, `R_500_005_1` and `sorrell4`, smaller ones on `R_1000_005_1` and `sorrell7`.
  Where ReduMIS misses the best-known value (10 instances, all among the larger QOBLIB graphs) it is
  short by 1 to 3 vertices.

**Caveat on times.** GitHub assigns runners with different CPU models (AMD EPYC 7763, 9V45, 9V74; Intel
Xeon 6973P-C, 6975P-C, Platinum 8370C and 8573C); column `cpu` of `results.csv` gives the one used for
each instance, and two instances shared a 4-vCPU runner. Times are therefore indicative: good enough to
separate milliseconds from minutes, not for a fine comparison between solvers or instances. For the
same reason, the heuristics, which stop on wall-clock time, may find different sets on other machines.

## Running it yourself

```bash
problems/mis/kamis/build.sh                      # cmake >= 3.10 and a C++11 compiler; ~1 minute
python problems/mis/kamis/run_kamis.py redumis --time 600 --jobs 2 --out runs/redumis
python problems/mis/kamis/run_kamis.py branch_reduce --time 3600 --reduction-style normal --out runs/br-normal
python problems/mis/kamis/run_kamis.py branch_reduce --time 3600 --reduction-style dense --out runs/br-dense
python problems/mis/kamis/run_kamis.py --merge runs/br-normal runs/br-dense --into runs/branch-reduce
python problems/mis/kamis/run_kamis.py redumis --time 10 --only karate C125-9     # a quick test
```

KaMIS compiles with `-march=native`: build it on the machine that runs it. Running times depend on the
hardware; solution sizes may also differ on other hardware with the same seed, because the heuristics
stop on wall-clock time.

## Citing

If you use these results, cite the KaMIS papers above and the KaMIS repository, as well as QvsC.
