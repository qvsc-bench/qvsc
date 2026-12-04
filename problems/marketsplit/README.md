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
| **At target** | instances where the submitted x satisfies A x = b / instances of the track (all of them have a solution) |
| **Attempted** | instances with a result from this method / instances of the track |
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
  post-processing, on the QUBO model. It reached A x = b on 3 of its 10 instances (all with m = 3), in 15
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

The analysis of the campaign is in [`notebooks/marketsplit.ipynb`](../../notebooks/marketsplit.ipynb).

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
