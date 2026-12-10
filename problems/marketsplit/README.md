# QvsC track: Market Split (multi-dimensional subset sum)

The fifth problem of [QvsC](../../README.md). Given a matrix A of non-negative integers with m rows and
n columns and a vector b, find a binary vector x with

**A x = b**, x ∈ {0, 1}^n.

Each row is a subset-sum problem, and all m must hold at once. The name comes from a company that
wants to split its retailers between two divisions so that each division gets exactly half of the
market for each of m products (Cornuéjols & Dawande, see below). It is a feasibility problem: an x
either satisfies all m equations or it does not.

Why Market Split?

* **Small and very hard for standard solvers.** G. Cornuéjols and M. Dawande, *A class of hard small
  0–1 programs*, IPCO 1998 ([doi:10.1007/3-540-69346-7_22](https://doi.org/10.1007/3-540-69346-7_22);
  journal version INFORMS J. Computing 11(2), 1999,
  [doi:10.1287/ijoc.11.2.205](https://doi.org/10.1287/ijoc.11.2.205)) proposed instances with
  n = 10(m − 1) columns, random coefficients and b_i = ⌊Σ_j a_ij / 2⌋. Few x (often none) satisfy all
  the rows, and the linear-programming relaxation gives branch-and-bound almost no guidance, so it must
  explore a very large tree. In the
  QOBLIB baseline Gurobi 11 needs about 40 minutes for m = 7 (n = 60) with coefficients up to 200, and
  Kempke & Koch report that it runs out of memory on every instance larger than that
  ([arXiv:2507.05045](https://arxiv.org/abs/2507.05045)).
* **The classical state of the art is lattice reduction.** Writing A x = b as a lattice problem and
  reducing the lattice basis (LLL, BKZ) turns the instances into a short-vector search: K. Aardal,
  R. E. Bixby, C. A. J. Hurkens, A. K. Lenstra and J. W. Smeltink, *Market split and basis reduction:
  towards a solution of the Cornuéjols–Dawande instances*, INFORMS J. Computing 12(3), 2000
  ([doi:10.1287/ijoc.12.3.192.12635](https://doi.org/10.1287/ijoc.12.3.192.12635)). The best results on
  the QOBLIB instances today are a lattice enumeration (A. Wassermann,
  [arXiv:2508.08702](https://arxiv.org/abs/2508.08702)) and a GPU implementation of the Schroeppel–Shamir
  meet-in-the-middle algorithm (N.-C. Kempke and T. Koch,
  [arXiv:2507.05045](https://arxiv.org/abs/2507.05045)). Both are in the leaderboard.
* **It is in QOBLIB, and quantum hardware has been tried on it.** Market Split is problem 01 of the
  Quantum Optimization Benchmarking Library (T. Koch et al.,
  [arXiv:2504.03832](https://arxiv.org/abs/2504.03832); Nature Computational Science 2026,
  [doi:10.1038/s43588-026-00991-1](https://doi.org/10.1038/s43588-026-00991-1)). QOBLIB contains two
  submissions run on IBM quantum processors (ParityQC; Verma et al., IBM), shown here next to the
  classical methods.

**A note on cryptography.** Lattice basis reduction (LLL, BKZ) and lattice enumeration, the tools that
solve Market Split best, are also the main tools of lattice cryptanalysis: they were used to attack the
knapsack (subset-sum) public-key cryptosystems of the 1980s (J. C. Lagarias and A. M. Odlyzko, *Solving
low-density subset sum problems*, J. ACM 32(1), 1985), and the security levels of today's lattice-based
post-quantum standards, such as ML-KEM (NIST FIPS 203, 2024), are estimated from the cost of BKZ. This
makes the track a natural place to watch how lattice methods, classical and hybrid, progress. It does
not measure the security of any cryptographic scheme: Market Split instances are not cryptographic
instances, and nothing here should be read as a statement about one.

## Instances

All instances are in [`instances/`](instances) (gzipped QOBLIB `.dat` format), indexed in
[`instances/index.csv`](instances/index.csv). Sources and licences:
[`instances/SOURCES.md`](instances/SOURCES.md).
Why each family is here and how hard it is: [INSTANCES.md](../../INSTANCES.md#market-split).

| Family | m | n = 10(m − 1) | Coefficient range D | # | How they were made |
|:--|:--|:--|:--|--:|:--|
| `qoblib` | 3 – 7 | 20 – 60 | 50, 100, 200 | 60 | random (Cornuéjols–Dawande type); QOBLIB kept seeds whose instance is feasible |
| `qoblib` | 8 – 15 | 70 – 140 | 50, 100, 200 | 96 | generated around a random x (the *planted* solution), then checked feasible |
| `hidden` | 10 – 15 | 90 – 140 | 50, 100, 200 | 72 | same recipe as the QOBLIB m ≥ 8 instances, from a secret seed |

Every instance is feasible, so every instance has the same target: an x with A x = b.

**The planted solutions of QOBLIB are public.** For m ≥ 8 QOBLIB publishes the planted x
(`instances/instance_gen_set/` of QOBLIB), and writes it in a comment at the end of each instance file.
QvsC keeps the files byte for byte as in QOBLIB, so the solution is in them too: the solvers of the
QvsC baselines get the instance without its comments. Of the 156 QOBLIB instances, **115** have a
solution in QOBLIB's `solutions/` folder found by a solver (`blind = yes` in the index: all of m = 3–11
and 7 of m = 12); for the other **41** (m = 12–15) the only known solution is the planted one.

**The hidden instances** follow the same recipe, ported to Python in
[`qvsc/marketsplit/generators.py`](../../qvsc/marketsplit/generators.py) (the QOBLIB generator is in
Rust; the distribution is the same, the random-number generator is not). Their seed is secret and their
planted solution is not published: [`instances/hidden.csv`](instances/hidden.csv) gives only its
SHA-256, so that it can be published later and checked against a value fixed today. A solution found on
a hidden instance was therefore found without knowing the planted one (it may also be a different
solution: any x with A x = b counts).

### Tracks

| Track | Instances | What it is for |
|:--|:--|:--|
| `qoblib` | all 156 QOBLIB instances | comparison with QOBLIB |
| `solved` | the 115 solved by a published method | where every method can be checked against known solutions |
| `open` | the 41 not yet solved by a published method (m = 12–15) | the frontier. A solution here is checked like any other, but since the planted solution is public, QvsC cannot tell how it was found: say how in the submission |
| `hidden` | the 72 hidden instances | the frontier, with no solution in public |

## How the leaderboard works

Every residual is recomputed from the submitted x by
[`qvsc/marketsplit/verify.py`](../../qvsc/marketsplit/verify.py). Each track opens with the main table
that every problem of QvsC shares (columns, definitions and examples: [METRICS.md](../../METRICS.md)).
For Market Split:

| Column | Meaning for Market Split |
|:--|:--|
| **At target** | instances where some run's x satisfies A x = b (best of the R runs) / instances of the track (all of them have a solution) |
| **Attempted** | instances with a result from this method / instances of the track |
| **Runs** | R, the runs per instance: 1 for QvsC's baselines (exact solvers, and SA and CP-SAT for their cost), 10 for the simulated rows; published rows show what their source reports (runs, shots, or "best reported") ([METRICS.md, Runs per instance](../../METRICS.md#runs-per-instance)) |
| **Mean gap** | mean over the attempted instances of Σ_i \|b_i − (Ax)_i\| / Σ_i b_i, in %. 0% = A x = b everywhere. `–` when some attempted instance has no x (an exact solver that did not finish, or a reported failure): its gap is unknown |
| **Median time to target** | median over the instances at target of the time to the first x with A x = b, as reported |
| **Budget**, **Hardware** | as declared |

Below it, specific to Market Split: instances at target per range of m (3–7, 8–11, 12–15); for the
attempted instances not at target, the mean number of violated rows and the mean of Σ_i r_i² with
r = b − A x (the objective of QOBLIB's QUBO model, which most quantum methods minimise); the runs that
reached A x = b out of all runs, where the submitter reports several runs; and the median QPU time where
reported.

### Where the rows come from

* **QOBLIB submissions** are imported by [`scripts/import_qoblib.py`](scripts/import_qoblib.py) into
  [`reference/qoblib/`](reference/qoblib) (QOBLIB commit `55384509`, 10 Nov 2026). Where QOBLIB has the
  submitted solutions, QvsC recomputes every residual: Source = *published solutions, rechecked* (the
  times stay as reported). Where it has none (Kempke & Koch; the Gurobi baseline), Source =
  *reported (QOBLIB)*. One QOBLIB submission is not imported: Arvak (one instance, no feasible x),
  which its author marked as withdrawn.
* **QvsC submissions** are folders in [`submissions/`](submissions), checked on every pull request.

How to read the QOBLIB rows:

* **Hardware and budgets differ by orders of magnitude.** Wassermann's times are on one core of a
  desktop Xeon, with no time limit (up to 1.3 million seconds on one instance); Kempke & Koch use an
  NVIDIA GH200; the quantum submissions report times of a few minutes per instance with part of the work
  excluded (below). Compare *At target* first, and times only on the same instances.
* **The IBM submission is hybrid.** Verma et al. (IBM) first apply a lattice reduction (fpylll) to the
  problem, then sample with a variational circuit on `ibm_aachen`, then post-process classically. QOBLIB
  lists it as "Quantum Hardware"; QvsC lists it as *hybrid*, because the classical lattice step is the
  same tool that solves these instances on its own. Its reported times are averages over the successful
  runs and exclude hyperparameter tuning and the search for the lattice basis (authors' README). It
  attempted 16 instances, m = 7–10 with D = 200; the QvsC lattice baseline is run on the same instances.
* **ParityQC** runs QAOA with one layer on `ibm_boston` (100,000 shots) followed by classical
  post-processing, on the QUBO model. QOBLIB lists it as "Quantum Hardware"; QvsC lists it as *hybrid*,
  because the reported solutions are the classically post-processed samples (the post-processing is not
  described, so its contribution cannot be separated) and most of the time to solution is CPU time. It reached A x = b on 3 of its 10 instances (all with m = 3), in 15
  of its 50 runs; the other residuals are rechecked from the published x.

## Quick start

```bash
python -m qvsc.marketsplit.verify problems/marketsplit/instances/qoblib/ms_03_050_002.dat.gz my.sol
python -m qvsc.marketsplit.leaderboard --check     # validate every submission
```

A solution file is n characters 0/1 on one line (spaces allowed), or one value per line, or the
`x#j v` lines of QOBLIB/Gurobi. To submit, see [CONTRIBUTING.md](../../CONTRIBUTING.md#market-split-submissions).

## Baselines

Built by [`baselines/build.sh`](baselines/build.sh) and run on every instance (QOBLIB and hidden) by
[`scripts/run_baselines.py`](scripts/run_baselines.py), on GitHub-hosted runners (4 vCPU, 16 GB),
with **3,600 s per instance**:

* **solvediophant** (A. Wassermann; [`third_party/solvediophant`](../../third_party/solvediophant),
  BSD licence), with the options of the author's own QOBLIB runs: BKZ with block size 40, then
  depth-first and limited-discrepancy enumeration in parallel; the first solution wins. This reruns,
  on common hardware and with a time limit, the method that holds most QOBLIB solutions.
* **Schroeppel–Shamir, CPU build** (Kempke & Koch; [`third_party/MarketShareGpu`](../../third_party/MarketShareGpu),
  MIT licence), compiled without CUDA. The authors report the CPU-only variant about 10 times slower
  than with the GPU.
* **CP-SAT** (OR-Tools), on the model a_i·x + p_i − q_i = b_i, minimise Σ(p_i + q_i): a general-purpose
  solver, which also gives a best x (and so a gap) when it does not reach A x = b.
* **Simulated annealing on the QUBO model** ([`baselines/sa_qubo.cpp`](baselines/sa_qubo.cpp)):
  E(x) = Σ_i (b_i − a_i·x)², the penalty model that QUBO-based quantum methods use; single-bit flips,
  restarts until the time limit. It shows what a classical heuristic does on the same model as the
  quantum rows.

## Results of the baseline campaign (December 2026)

One run per instance, 3,600 s, on GitHub-hosted runners (4 vCPU, 16 GB; the CPU model varies from job to
job and is recorded per instance in each `results.csv`). Every x was rechecked by the verifier. Tables:
[LEADERBOARD.md](LEADERBOARD.md); every number below is rebuilt by
[`notebooks/marketsplit.ipynb`](../../notebooks/marketsplit.ipynb).

| Method | QOBLIB (156) | of which `solved` (115) | `open` (41) | `hidden` (72) |
|:--|--:|--:|--:|--:|
| solvediophant, QvsC rerun | 102 | 100 | 2 | 19 |
| Schroeppel–Shamir, CPU build | 71 | 71 | 0 | 0 |
| SA on the QUBO model | 30 | 30 | 0 | 0 |
| CP-SAT | 28 | 28 | 0 | 0 |

* **The lattice method goes furthest.** The rerun of solvediophant solves every QOBLIB instance up to
  m = 9, then 8, 4, 4 and 2 of the 12 instances with m = 10, 11, 12 and 13, and none with m = 14–15. On
  the 99 instances that both solved, it takes about 1.5 times as long as the author's own runs (median
  ratio over the instances where his time is at least 1 s), which is consistent with a different machine
  and two processes sharing it. The 15 instances that Wassermann solved and the rerun did not all took him
  more than 2,500 s, up to 1.3 million seconds.
* **Two open QOBLIB instances solved.** `ms_13_050_001` (417 s) and `ms_13_050_003` (273 s). The
  solver received the instances without the comment that holds the planted solution, and both
  solutions differ from the planted one (in 58 and 61 of the 120 variables), so these instances have
  more than one solution. No solution found by a solver was in QOBLIB for them (commit `55384509`).
* **Hidden instances.** solvediophant solves 19 of 72: 9, 6, 3, 1, 0, 0 for m = 10…15, mostly with
  D = 50. Four of the 19 solutions are the planted one (their SHA-256 matches `hidden.csv`); the other 15
  are different solutions. No other baseline solves a hidden instance.
* **Schroeppel–Shamir on CPU** solves everything up to m = 7, 10 of 12 with m = 8 and 1 with m = 9. Its
  memory is capped at 6 GB per process on the runners; from m = 10 the program aborts within about a
  minute (status `exit -6`), so these rows say nothing about its reach at m ≥ 10. The authors' GPU version
  (QOBLIB row) solves 96 instances, up to m = 11.
* **General-purpose methods stop at m = 5.** CP-SAT and simulated annealing on the QUBO model solve all
  instances with m = 3–4 and 4 (CP-SAT) or 6 (SA) of the 12 with m = 5, then none. Their best x is close
  in total (mean gap of the misses between 0.03% and 0.4% of Σ b, depending on m) but violates almost every row. A small residual says little about
  the distance to a solution, which is why the tables rank by *at target* first.
* **The IBM instances.** On the 16 instances of the IBM hybrid submission (m = 7–10, D = 200), the rerun
  of the lattice solver alone solves 13 within the hour (all of m = 7–9 and `ms_10_200_002`), and on 11 of
  the 12 with m = 7–9 its time is below the runtime reported by IBM. IBM reached A x = b on all 16, in 65
  of its 80 runs; Wassermann's runs, with no time limit, also solved all 16. The IBM times exclude
  hyperparameter tuning and the basis search, and the hardware differs, so this comparison is indicative
  only.

These results do not show that no quantum method can do better: they set the classical bar that a
quantum or hybrid submission should be compared with, on the same instances.

## Scaling with m

The section "Scaling of the time to a solution with m" of [LEADERBOARD.md](LEADERBOARD.md) gives, for every
row and family, the median time to a solution over the 12 instances of each number of rows m, and the fit
time ∝ b^m where there is one (b per row; n = 10 (m − 1) variables, so b^(1/10) per variable; method:
[METRICS.md](../../METRICS.md#scaling-with-n); code: [`qvsc/marketsplit/curves.py`](../../qvsc/marketsplit/curves.py);
figure: [`docs/figures/marketsplit-scaling.svg`](../../docs/figures/marketsplit-scaling.svg); step by step:
part 4 of [`notebooks/scaling.ipynb`](../../notebooks/scaling.ipynb)).

* **Families are not pooled**: QOBLIB random (m = 3–7), QOBLIB planted (m = 8–15) and hidden (m = 10–15)
  come from three generators (QOBLIB's two, and QvsC's own for the hidden instances). An unsolved instance counts as an infinite time, so a curve stops at the first m
  where half of the instances or more are unsolved; a published QOBLIB row counts only up to the first m
  where it does not report every instance with its time.
* **One fit.** Each family has 5 to 8 values of m, and a fit needs 5 consecutive ones above the row's floor.
  Only the CPU build of Schroeppel–Shamir, run by QvsC on QOBLIB random, has them: b = 3.09 [2.23, 4.20] per
  row on m = 3–7, 1.12 per variable. Every other row either stops after 1 to 4 values of m (CP-SAT and SA at
  m = 5, solvediophant at m = 11 on the planted and hidden instances) or has fewer than 5 values above its
  floor (Gurobi reports under 1 s up to m = 5; every median of the GPU Schroeppel–Shamir of Kempke and Koch on
  QOBLIB random is under its 1.6 s floor).
* **Timer resolution.** QvsC's solvediophant runs are timed by a loop that checks the two solver processes
  every 50 ms, so their times up to m = 5 (about 51 ms) are start-up and polling; their submission now states
  `time_resolution = 0.05` and their floor is 0.5 s. Wassermann's QOBLIB times, like Gurobi's, are whole
  seconds (`time_resolution = 1`).
* **Hybrid rows** ran 1 to 4 of the 12 instances per m (IBM: 4 per m on m = 7–10; Parity: 3 at m = 3 and 4,
  one at m = 5–8): no median, so no curve. The simulated QAOA rows (m = 3) solve no instance.

## Layout

```
problems/marketsplit/
├── README.md, LEADERBOARD.md
├── instances/      qoblib/*.dat.gz, hidden/*.dat.gz, index.csv, hidden.csv, SOURCES.md
├── reference/      qoblib/<submission>/ meta.toml + results.csv.gz (imported from QOBLIB)
├── baselines/      sa_qubo.cpp, cpsat.py, build.sh
├── scripts/        import_qoblib.py, build_hidden.py (maintainers, needs the secret), run_baselines.py, merge_runs.py
└── submissions/    one folder per submission
qvsc/marketsplit/   instance.py, verify.py, generators.py, registry.py, leaderboard.py
```
