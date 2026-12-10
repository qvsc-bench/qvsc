# QvsC: Quantum vs Classical Optimization Benchmark

**An open, verifiable benchmark where quantum, hybrid and classical solvers compete on the same instances.**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24590732.svg)](https://doi.org/10.5281/zenodo.24590732)

[Leaderboard](https://qvsc-bench.github.io/qvsc/) · [Dataset on Hugging Face](https://huggingface.co/datasets/qvsc-bench/qvsc) · [Submit results](CONTRIBUTING.md) · [MIS track](problems/mis/README.md) · [Max-Cut track](problems/maxcut/README.md) · [K-SAT track](problems/ksat/README.md) · [LABS track](problems/labs/README.md) · [Market Split track](problems/marketsplit/README.md) · [Changelog](CHANGELOG.md)

Claims of quantum advantage in combinatorial optimisation are hard to check. Instances differ
between papers, classical baselines are often weak, and reported numbers can rarely be reproduced.
QvsC is a small, transparent fix:

* **fixed, versioned instances** with content hashes, sources and best-known values;
* **reference classical baselines**, simple and open, that anyone can rerun; stronger classical
  solvers are welcome as submissions and raise the bar;
* **a solution checker**: every solution value on the leaderboard is recomputed from the submitted
  solution file (running times cannot be checked the same way: QvsC measures those of its own runs,
  the other submitters declare theirs);
* **a public leaderboard** that grows through pull requests. No accounts, no server, no fees.

The question QvsC answers is simple: *on this instance, with this budget, does the quantum method
beat the best classical result submitted so far?* If it does, the leaderboard shows it. If it does not,
it shows that too.

## Problems

| Problem | Status | Instances | Why it matters for quantum |
|:--|:--|--:|:--|
| [Maximum Independent Set](problems/mis/README.md) | **live** | 399 | native problem of Rydberg-atom processors on unit-disk graphs; one-line QUBO for annealers and QAOA. Includes the 256 graphs of published neutral-atom experiments, with their quantum and hybrid results |
| [Max-Cut](problems/maxcut/README.md) | **live** | 401 | the standard QAOA benchmark; a zero-field Ising ground state, native for annealers on their hardware graph |
| [K-SAT](problems/ksat/README.md) | **live** | 89,217 | random 3- and 4-SAT around the satisfiability threshold from RandCSPBench (Skenderi et al. 2026), plus SATLIB uf20-91 and the MAX 3-SAT instances run with QAOA on trapped-ion hardware; one qubit per variable |
| [LABS](problems/labs/README.md) (low-autocorrelation binary sequences) | **live** | 189 | one instance per length N = 3–128 (proven optima up to 66) plus a skew-symmetric track; the problem of the QAOA scaling study of Shaydulin et al. (2024). The leaderboard reports the scaling exponent of the time to solution |
| [Market Split](problems/marketsplit/README.md) (multi-dimensional subset sum) | **live** | 228 | the 156 instances of QOBLIB (41 not yet solved by any published method) plus 72 hidden ones with a secret planted solution; tiny for branch-and-bound to state, yet hard for it. The classical reference is lattice reduction, and QOBLIB already has runs on IBM quantum processors |

Why each family of instances is there, how hard it is in QvsC's runs and in the literature, and what the
instances cannot show (they are small where quantum results exist, chosen after the hardware, with no
industrial instance): [INSTANCES.md](INSTANCES.md).

## How results are presented

Every track of every problem opens with the same main table: instances **at target** (the best value known
for each instance), instances **attempted**, **runs** per instance, **mean gap** from the target (0% =
always at target, lower is better, for maximisation and minimisation alike), **median time to target**,
budget and hardware. The protocol asks for at least 10 runs per instance of a stochastic method, and rows
with fewer show how many they have; the main table counts an instance at target when the best of the R
runs reaches it, as published quantum results count the best shot, and the robustness table below it shows
the median run of the rows with several runs. Gap and time carry 95% bootstrap intervals. What only makes
sense for one problem (proven optima for MIS, the paper's score S for K-SAT, the scaling exponent for
LABS) is shown below the main table. Definitions and examples: [METRICS.md](METRICS.md).

## Current leaderboard (MIS)

On all 78 MIS instances of the quantum-scale track (graphs with at most 128 vertices, the size used in
current quantum-hardware experiments), a 250-line classical local search reaches the optimum, and the
exact branch-and-reduce solver of [KaMIS](problems/mis/kamis/README.md) proves it on one CPU thread in at
most 12 s per instance (median 0.005 s). The bar a quantum claim has to clear is therefore
**speed and scale**, not solution quality on small graphs. The same holds on the 256 unit-disk graphs of
the published Rydberg-atom experiments (up to 289 vertices): KaMIS branch-and-reduce proves the optimum of
every one of them, with a median time below 1 ms, while the raw hardware shots reach the optimum on
90 of 115 graphs (Ebadi et al. 2022) and on 19 of 43 (QuEra Aquila, Schuetz et al. 2026); the hybrid rows,
which add classical post-processing or reductions, reach 112 of 115 and 43 of 43 (qReduMIS, as reported in the paper). Over all 399 instances, 389 have a proven
optimum, most of them confirmed by two or three independent sources; 10 are still open. Full tables:
[web](https://qvsc-bench.github.io/qvsc/) or [problems/mis/LEADERBOARD.md](problems/mis/LEADERBOARD.md).

## Current leaderboard (Max-Cut)

With 10 runs of 10 seconds per instance on one CPU core, simple simulated annealing reaches the best
known value on 312 of 401 instances with its best run (257 with its median run), and on average its best
cuts are 0.14% below it. The published state of the art is shown beside it as reported rows: on the 71
G-set graphs, MOH reaches the target on 57 and BLS on 48 (best of 20 runs per instance, as published),
QvsC's runs on 34. The open cases are where quantum claims should aim: on 11 of the 28 planted instances,
whose optimum is known by construction, no run of QvsC finds the optimum (this includes complete graphs
with only 100–156 vertices), and on 37 G-set graphs QvsC's runs stay below the best values published in
the literature. Full tables: [web](https://qvsc-bench.github.io/qvsc/)
or [problems/maxcut/LEADERBOARD.md](problems/maxcut/LEADERBOARD.md); how to read them:
[problems/maxcut/README.md](problems/maxcut/README.md#how-the-leaderboard-works).

## Current leaderboard (K-SAT)

The K-SAT track takes its instances and reference results from RandCSPBench
([Skenderi et al. 2026](https://arxiv.org/abs/2602.18419)), which compares classical algorithms with
graph neural networks on random 3- and 4-SAT. QvsC reproduces the paper's scores from its
per-instance results: on 3-SAT with N ≤ 256, Focused Metropolis Search solves 99.99% of the instances
known to be satisfiable, simulated annealing 98.75%, the best GNN (QuerySAT) 92.39%; on 4-SAT the
figures are 95.15%, 82.62% and 66.57%. The quantum reference is the QAOA experiment of
[Pelofske et al. (2023)](https://arxiv.org/abs/2306.03238) on trapped-ion devices: pooling all its
published shots, IonQ Forte reaches the optimum on 14 of 17 instances with 6 to 22 variables, sizes
that exhaustive search solves in under 0.1 s. Full tables:
[problems/ksat/LEADERBOARD.md](problems/ksat/LEADERBOARD.md); how to read them:
[problems/ksat/README.md](problems/ksat/README.md#how-the-leaderboard-works).

## Current leaderboard (LABS)

On LABS the question is how fast the time to solution grows with the sequence length N, not only which
method finds the best sequence. The reference memetic tabu search (one CPU thread, 16 runs per N) reaches
the proven optimum at every length N = 3–66 (64 of 64 at target) and its median cost to the optimum grows
as **1.399^N** (95% interval [1.368, 1.422], energy evaluations, N = 28–60), slightly above the 1.34^N
reported in the literature for the original implementation. For comparison,
[Shaydulin et al. (2024)](https://arxiv.org/abs/2308.02342) report 1.46^N for QAOA at depth p = 12 in
noiseless simulation, and 1.21^N only when QAOA is combined with quantum minimum finding, which needs a
fault-tolerant computer. Beyond the proven optima (N = 67–128) short single-thread runs reach the
best-known energy at 2 of 62 lengths (mean gap 25.5%): those records come from much longer runs on many
cores or GPUs. Full tables: [problems/labs/LEADERBOARD.md](problems/labs/LEADERBOARD.md); how to read them:
[problems/labs/README.md](problems/labs/README.md#how-the-leaderboard-works).

## Current leaderboard (Market Split)

Market Split asks for a 0/1 vector x with A x = b; QvsC has the 156 instances of
[QOBLIB](https://github.com/ZIB-AOPT/QOBLIB) and 72 hidden ones whose solution is kept secret. Lattice
methods lead: rerun by QvsC with one hour per instance on a 4-vCPU runner, A. Wassermann's lattice
solver reaches A x = b on 102 of the 156 QOBLIB instances, including 2 of the 41 that no published
solver had solved, and on 19 of the 72 hidden ones (up to m = 13 rows). General-purpose methods stop
much earlier: CP-SAT and simulated annealing on the QUBO model that quantum methods use solve nothing
beyond m = 5 (n = 40 variables), although their best x misses b by only 0.1–0.3% on average. The published
runs on IBM quantum processors are a QAOA experiment that solved 3 instances with m = 3, and a hybrid
method that solved 16 instances with m = 7–10 after a classical lattice reduction, the same tool that
solves 13 of those 16 on its own within the hour. Full tables:
[problems/marketsplit/LEADERBOARD.md](problems/marketsplit/LEADERBOARD.md); how to read them:
[problems/marketsplit/README.md](problems/marketsplit/README.md#how-the-leaderboard-works).

**Simulated quantum rows.** Every track also has rows of noiseless QAOA, simulated exactly on a classical computer
and labelled "quantum (simulator)", on the instances with at most 26 qubits: depth 1 and the linear-ramp LR-QAOA at
depth 10 (MIS 13 instances, Max-Cut 8, the 1,000 SATLIB uf20-91 K-SAT instances, LABS 17, Market Split 12), the
published depths for LABS (p = 12) and Max-Cut (p = 10), and a noiseless twin of every K-SAT hardware run of
Pelofske et al. (2023). With 10 runs of 1,000 shots, LR-QAOA satisfies all 1,000 uf20 formulas and QAOA at p = 12
finds the optimal LABS sequence at all 17 lengths N = 10–26, but no shot of either Market Split row is feasible:
without noise a shot solves A x = b with probability 3–21 in a million. Over the 53 (instance, device) pairs of that
experiment, the twins reach the optimum on 49, the hardware on 35. These rows bound from above what the same circuits
can do on a device, and they have no times: [notebooks/quantum-sim.ipynb](notebooks/quantum-sim.ipynb).

No quantum hardware submission yet on Max-Cut and LABS, and none on MIS, K-SAT and Market Split beyond the published runs on quantum hardware.
**Teams with quantum hardware:** [QUANTUM.md](QUANTUM.md) lists the instances that fit each kind of device, what to
send and how it is checked. Results can come as a pull request ([CONTRIBUTING.md](CONTRIBUTING.md)) or through the
[Quantum results](https://github.com/qvsc-bench/qvsc/issues/new?template=quantum-results.yml) issue form.

## Quick start

```bash
git clone https://github.com/qvsc-bench/qvsc && cd qvsc     # Python ≥ 3.11, no dependencies

# MIS: check a solution
python -m qvsc.mis.verify problems/mis/instances/qoblib/karate.gph.gz my_karate.sol

# MIS: run the classical baselines
python problems/mis/baselines/greedy.py problems/mis/instances/qoblib/karate.gph.gz --out karate.sol
g++ -O2 -std=c++17 -o problems/mis/baselines/arw_ils problems/mis/baselines/arw_ils.cpp
zcat problems/mis/instances/qoblib/frb45-21-3.gph.gz | problems/mis/baselines/arw_ils - --time 10 --out frb.sol

# Max-Cut: check a cut (the vertices of one side), run simulated annealing
python -m qvsc.maxcut.verify problems/maxcut/instances/gset/G1.mc.gz my_G1.sol
g++ -O3 -std=c++17 -o problems/maxcut/baselines/maxcut_heur problems/maxcut/baselines/maxcut_heur.cpp
zcat problems/maxcut/instances/gset/G1.mc.gz | problems/maxcut/baselines/maxcut_heur sa - --time 10 --out G1.sol

# K-SAT: download the instances from their sources (Hugging Face, Zenodo, SATLIB), check an assignment
python -m qvsc.ksat.fetch --out data/ksat --check
python -m qvsc.ksat.verify data/ksat/3SAT/test/N256_M1075_id3.cnf my.sol

# validate every submission, as CI does
python -m qvsc.mis.leaderboard --check
python -m qvsc.maxcut.leaderboard --check
python -m qvsc.ksat.leaderboard --check --instances data/ksat
```

## Data on Hugging Face

The same data is copied to [huggingface.co/datasets/qvsc-bench/qvsc](https://huggingface.co/datasets/qvsc-bench/qvsc)
after every merge on `main`, for anyone who prefers `huggingface_hub` or 🤗 Datasets:

```python
from huggingface_hub import snapshot_download
path = snapshot_download("qvsc-bench/qvsc", repo_type="dataset", allow_patterns="maxcut/*")
```

The copy holds the MIS and Max-Cut graphs, the LABS reference sequences, the Market Split instances, the indexes, all submissions
and the leaderboard data; for K-SAT only the index and the results, since the formulas stay with their
publishers. This repository remains the reference: submissions are pull requests here. How the copy is
built: [hf/SETUP.md](hf/SETUP.md).

## Submitting results

Open a pull request that adds one folder under `problems/<problem>/submissions/`.
CI verifies every solution; on merge the leaderboard and best-known values update automatically.
Quantum and hybrid submissions report device, shots, device time and any classical post-processing,
so that comparisons stay fair. Details: [CONTRIBUTING.md](CONTRIBUTING.md); for teams with quantum hardware,
[QUANTUM.md](QUANTUM.md).
To rerun QvsC's own baselines with pinned compilers and Python packages (the container image of Phase B), see [REPRODUCE.md](REPRODUCE.md).
[BASELINES.md](BASELINES.md) states, for every track, the classical state of the art, whether QvsC has it, and how
the parameters of each baseline were chosen.

## Repository layout

```
qvsc/                Python package: one subpackage per problem (qvsc.mis, qvsc.maxcut, qvsc.ksat, qvsc.labs, qvsc.marketsplit: I/O, checker, leaderboard); qvsc/table.py: the main results table shared by all problems
problems/mis/        instances, baselines, submissions and leaderboard for Maximum Independent Set
problems/maxcut/     the same for Max-Cut (plus instance generators in qvsc.maxcut.generators)
problems/ksat/       K-SAT: instance index (files are downloaded from their sources), reference results, submissions
problems/labs/       LABS: targets and reference sequences, baselines, submissions
problems/marketsplit/ Market Split: QOBLIB and hidden instances, QOBLIB submissions (reference/), baselines, submissions
hf/                  dataset card and setup of the Hugging Face copy (built by qvsc/hf_export.py)
docs/                landing page and leaderboard (GitHub Pages); docs/data/*.json is generated
notebooks/           notebooks that rebuild the analyses from the submission folders
third_party/         external solvers copied at a fixed commit (KaMIS, solvediophant, MarketShareGpu), so that every result can be rerun
qvsc/quantum/        noiseless QAOA simulation and export of instances as Hamiltonians (needs numpy: pip install qvsc[quantum])
tests/               unit tests
Dockerfile, docker/  the container image for rerunning QvsC's baselines (pinned toolchain and Python packages); REPRODUCE.md explains it
scripts/build_all.sh compile every baseline and third-party solver
BASELINES.md         classical state of the art per track, budgets and tuning of QvsC's baselines
INSTANCES.md         why each family of instances is there, how hard it is, what it cannot show (tables written by scripts/instances_report.py)
```

## Citing

If you use QvsC, please cite the benchmark itself (GitHub's "Cite this repository" button gives APA and BibTeX
from [`CITATION.cff`](CITATION.cff); every release also gets a Zenodo DOI; [10.5281/zenodo.24590732](https://doi.org/10.5281/zenodo.24590732)
covers all versions and points to the latest, the DOI of each release is on its Zenodo page; and [CHANGELOG.md](CHANGELOG.md)
lists what each release contains), the review that defines the MIS
quantum track, and the instance sources listed in [`problems/mis/instances/SOURCES.md`](problems/mis/instances/SOURCES.md),
[`problems/maxcut/instances/SOURCES.md`](problems/maxcut/instances/SOURCES.md),
[`problems/ksat/instances/SOURCES.md`](problems/ksat/instances/SOURCES.md),
[`problems/labs/instances/SOURCES.md`](problems/labs/instances/SOURCES.md) and
[`problems/marketsplit/instances/SOURCES.md`](problems/marketsplit/instances/SOURCES.md). For the K-SAT track, cite the RandCSPBench paper:

```bibtex
@software{qvsc,
  title   = {{QvsC}: Quantum vs Classical Optimization Benchmark},
  author  = {Marino, Raffaele},
  year    = {2026},
  version = {0.3.0},
  doi     = {10.5281/zenodo.24590732},
  url     = {https://github.com/qvsc-bench/qvsc}
}

@article{marino2026clique,
  title   = {A short review on the maximum clique problem algorithms with classical, AI, and quantum methods},
  author  = {Marino, Raffaele and Buffoni, Lorenzo and Zavalnij, Bogdan},
  journal = {Communications Physics},
  volume  = {9},
  pages   = {239},
  year    = {2026},
  doi     = {10.1038/s42005-026-02606-7}
}

@article{skenderi2026benchmarking,
  title   = {Benchmarking Graph Neural Networks in Solving Hard Constraint Satisfaction Problems},
  author  = {Skenderi, Geri and Buffoni, Lorenzo and D'Amico, Francesco and Machado, David and Marino, Raffaele and Negri, Matteo and Ricci-Tersenghi, Federico and Lucibello, Carlo and Angelini, Maria Chiara},
  journal = {arXiv preprint arXiv:2602.18419},
  year    = {2026}
}
```

## Licence

Code: MIT. Instances taken from other benchmarks keep the licences of their sources; instances
generated by QvsC are CC-BY-4.0 (see each problem's `instances/SOURCES.md`). The K-SAT instances are not
redistributed here: `qvsc.ksat.fetch` downloads them from their publishers.
