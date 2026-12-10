# QvsC track: Maximum Independent Set

The first problem of [QvsC](../../README.md). Given a graph, find the largest set of vertices with no edge between them.

Why MIS? Maximum independent set is the native problem of Rydberg-atom quantum processors on unit-disk graphs
(other graphs need embedding gadgets),
has a one-line QUBO for annealers and QAOA, and is equivalent to Maximum Clique and Minimum
Vertex Cover, so decades of classical benchmarks carry over directly.

## Instances

| Family | # | Notes |
|:--|--:|:--|
| `qoblib` | 50 | The MIS problem of [QOBLIB](https://git.zib.de/qopt/qoblib-quantum-optimization-benchmarking-library): DIMACS, BHOSLIB (`frb*`), social and biological networks, Steiner and coding-theory graphs. 10 are still open. |
| `evil` | 85 | EVIL graphs (Szabó & Zaválnij), built to be very hard for exact clique search, complemented into MIS instances. Optimum known by construction. |
| `codes` | 4 | Single-error-correcting code graphs (OEIS A265032). |
| `dimacs-comp` | 4 | Complements of DIMACS clique graphs. |
| `rydberg-udg` | 256 | Unit-disk graphs of the published neutral-atom experiments: Ebadi et al. 2022 (187), Schuetz et al. 2026 / Finžgar et al. 2024 (43), Rava et al. 2025 (17, downloaded on demand), Pelofske 2026 (9). See [quantum and hybrid results from the literature](#quantum-and-hybrid-results-from-the-literature). |

Tracks on the leaderboard:

* **all** — every instance;
* **quantum-scale** — graphs with at most 128 vertices, the size of the graphs used in current quantum-hardware experiments (larger graphs fit on annealers through embedding and on the largest Rydberg arrays);
* **review-qbench** — the quantum benchmark set proposed in Marino, Buffoni & Zavalnij,
  [*A short review on the maximum clique problem algorithms with classical, AI, and quantum methods*](https://doi.org/10.1038/s42005-026-02606-7),
  Communications Physics 9, 239 (2026), rewritten as MIS;
* **review-evil** — the full EVIL test set.
* **rydberg-udg** — the graphs of the Rydberg-atom experiments, with the quantum and hybrid results published on them ([table on the site](https://qvsc-bench.github.io/qvsc/#mis/rydberg-udg), [per-instance table](LEADERBOARD.md)).

Graphs are in DIMACS format (`p edge n m`, then `e u v`, 1-based), gzip-compressed.
Sources, licences and column meanings: [`instances/SOURCES.md`](instances/SOURCES.md).
Why each family is here and how hard it is: [INSTANCES.md](../../INSTANCES.md#mis).

## How the leaderboard works

Each instance has a **best-known** value (`best_known` in `instances/index.csv`). It comes from one
of three places, recorded in the `record_source` column: the value reported by QOBLIB for its
instances (`qoblib:...`), the clique number known by construction for the EVIL graphs
(`construction ...`), or a submission to QvsC whose solution file CI has verified (the submission's
folder name). The best-known value is the **target** of the instance.

Each track opens with the main table that every problem of QvsC shares (columns, definitions and
examples: [METRICS.md](../../METRICS.md)). For MIS:

| Column | Meaning for MIS |
|:--|:--|
| **At target** | instances where the largest set of the R runs is as large as the best-known value / instances in the track |
| **Attempted** | instances with a solution file in the submission / instances in the track |
| **Runs** | R, the runs per instance: 10 for QvsC's cheap stochastic baselines and simulated rows, 1 for exact, deterministic or expensive ones (KaMIS OnlineMIS); published rows show what their source reports (runs, shots, or "best reported") ([METRICS.md, Runs per instance](../../METRICS.md#runs-per-instance)) |
| **Mean gap** | average of (best known − size) / best known over the attempted instances, size of the best run; 0% means best-known everywhere |
| **Median time to target** | per instance, the median of `time_to_best_s` (results.csv) over the runs that reach the target; then the median over the instances at target |
| **Budget** | the time limit per run declared by the submitter |

Rows are sorted by instances at target, then mean gap, then time. Example: if the best known on an
instance is 50 and a submission finds 49, its gap there is 2%. Below the main table, specific to MIS:
how many targets of the track are proven optima (and, at the end, the sources of the proofs).

The best-known value is not always the optimum. An instance is `optimal` when the best-known value
matches a proven upper bound (from an exact solver, or known by construction as for the EVIL graphs),
`best-known` otherwise. Column `bound_source` of `instances/index.csv` (and "Upper bound from" in the
per-instance table) lists every source that proves the upper bound: `construction` (EVIL graphs),
`qoblib` (reported optimal by QOBLIB) and the exact-solver submissions (CP-SAT, KaMIS branch-and-reduce)
that reach the same bound. An optimum confirmed by several independent sources is more trustworthy
than one resting on a single solver. When a submission finds a larger set, the best-known value moves to it and
every other submission's gap on that instance grows. Running times cannot be recomputed: QvsC measures those of
its own runs, the other submitters declare theirs.

The Max-Cut track goes one step further and keeps literature values in a separate column, so that
`best_known` there is always backed by a solution file in the repository.

## Quantum and hybrid results from the literature

Besides the submissions in `submissions/`, the tables contain rows taken from published quantum
experiments, kept in `reference/`. Each row links to the paper, opened at the page of the table or
figure the values come from (column **Source**), and says how QvsC obtained the numbers:

* **published samples, rechecked**: the authors published the measured bitstrings (or solution files).
  QvsC rebuilt the graph, checked every shot, and kept the largest independent set. These values count
  as verified and can set the best-known value of an instance.
* **reported (paper)** / **reported (QOBLIB)**: only the numbers in the paper or in the QOBLIB summary
  are available. They are shown as published and never change a best-known value.

**Quantum or hybrid.** A row is `quantum` only if its result comes from the raw measured samples, with
nothing more than discarding shots that are not independent sets (or that failed atom loading) and
keeping the best one. Any classical step that changes a sample or the problem is `hybrid`: the
"remove conflicts, then add free vertices" fixup of Ebadi et al., the reductions of qReduMIS, greedy
bit-flip repairs, classical mappings back from a reformulated problem. When a paper publishes the raw
shots and also a post-processed result, both rows are shown, so the effect of the classical step is visible.
Simulator results are `quantum (simulated)` or `hybrid` and are never mixed with hardware rows.

| Row(s) | Paper | Hardware | What is in the table |
|:--|:--|:--|:--|
| `ebadi22-raw`, `ebadi22-postprocessed`, `ebadi22-fig4` | S. Ebadi et al., *Quantum optimization of maximum independent set using Rydberg atom arrays*, [Science 376, 1209 (2022)](https://doi.org/10.1126/science.abo6587) | 289-atom Rb array (Harvard/QuEra) | raw shots and post-processed shots of the 115 graphs of Fig. 3 ([data, CC BY 4.0](https://doi.org/10.5281/zenodo.6462687)); P_MIS of the 72 hard graphs of Fig. 4 (post-processed, reported) |
| `schuetz26-qaa-raw`, `schuetz26-qaa-fixup`, `schuetz26-qredumis` | M. J. A. Schuetz et al., *qReduMIS*, [Phys. Rev. Research 8, 033296 (2026)](https://doi.org/10.1103/nh3b-1wv5), [arXiv:2503.12551](https://arxiv.org/abs/2503.12551) | QuEra Aquila | raw QAA shots on 43 graphs ([code and data, Apache-2.0](https://github.com/jpmorganchase/qredumis)); the same shots after the authors' fixup (applied by QvsC; it reproduces their Table I); qReduMIS as reported |
| `rava25-*` | A. Rava, K. Michielsen, J. A. Montañez-Barrera, [arXiv:2511.22967](https://arxiv.org/abs/2511.22967) | QuEra Aquila, Pasqal Fresnel | raw QAA and QAOA shots on 17 graphs ([data](https://github.com/alejomonbar/Benchmarking-neutral-atom-QPUs)) |
| `pelofske26-aquila`, `pelofske26-dwave` | E. Pelofske, *Benchmarking two analog quantum computer modalities with quantum annealing of maximum independent set problems*, [arXiv:2611.40254](https://arxiv.org/abs/2611.40254) | QuEra Aquila; D-Wave Advantage2_system1 (minor-embedded) | raw Aquila shots on 9 unit-disk graphs of 128–243 vertices ([data, CC BY 4.0](https://doi.org/10.5281/zenodo.24664711)), rechecked: valid counts and largest sets equal Table I; D-Wave best samples as reported in Table I (samples published, 10.9 GB, not rechecked yet). No post-processing in either |
| `perseguers25-*` | S. Perseguers, [Phys. Rev. Applied 23, 064023 (2025)](https://doi.org/10.1103/PhysRevApplied.23.064023) | QuEra Aquila | reported: which of the four 137-vertex graphs reach the MIS (Fig. 10), after greedy fixup |
| `angara26-*` | P. P. Angara et al., [arXiv:2604.25162](https://arxiv.org/abs/2604.25162) | IBM Heron (ibm_quebec) | reported best sizes of QAOA p = 1 on 11 and 10 QOBLIB graphs (Tables I and II), hybrid |
| `reference/qoblib/*` | the 20 MIS submissions to [QOBLIB](https://github.com/ZIB-AOPT/QOBLIB/tree/main/07-independentset/submissions) | various (IBM, IQM, simulators, CPUs, GPUs) | solution files rechecked by QvsC where published; classified one by one in each `meta.toml` |

Below the main table of the `rydberg-udg` and `quantum-scale` tracks there are two extra tables:
**head-to-head** (on the instances attempted by each quantum or hybrid row: how many it solves, and how
many KaMIS ReduMIS, KaMIS branch-and-reduce and ARW iterated local search solve, with their median time)
and **sample statistics** (shots, share of valid shots, median P_MIS, where samples were published).
Times of quantum rows are not comparable and are shown as "–": the budget column gives the shots.

Graphs of `rava25-*` (the `juelich25-*` instances) are published without a licence, so QvsC does
not redistribute them: `python -m qvsc.mis.fetch` downloads them from the authors' repository at a
pinned commit and checks their hashes.

Published experiments **not** in the table, and why:

* Wybo et al. (IQM), [arXiv:2601.21923](https://arxiv.org/abs/2601.21923), quantum-enhanced greedy on IQM Garnet; and
  Cazals et al. (Pasqal), [arXiv:2502.04291](https://arxiv.org/abs/2502.04291), on Orion Alpha: the graphs are not published,
  so their results cannot be placed on common instances.
* Kim et al., *Rydberg quantum wires for maximum independent set problems*, [Nature Physics 18, 755 (2022)](https://doi.org/10.1038/s41567-022-01629-5), and Byun et al., *Finding the maximum independent sets of Platonic graphs using Rydberg atoms*,
  [PRX Quantum 3, 030305 (2022)](https://doi.org/10.1103/PRXQuantum.3.030305): graphs below 30 vertices, solved instantly by any exact method.
* Kim et al. (KAIST), [Scientific Data 11, 111 (2024)](https://doi.org/10.1038/s41597-024-02926-9), a public dataset
  ([figshare](https://doi.org/10.25452/figshare.plus.c.6938829.v1)) of about 580,000 runs on King's-lattice graphs of up to 141 atoms:
  random atom loading makes almost every run a different graph, measured once, so there is no fixed instance on which to
  compare a solver with many shots. It could become a separate track ("one shot per graph"); not done yet.

Scripts: `scripts/import_rydberg.py` (graphs and literature rows from the published data),
`scripts/import_qoblib_submissions.py` (QOBLIB submissions). Analysis: [`notebooks/mis-quantum.ipynb`](../../notebooks/mis-quantum.ipynb).

## Scaling with N

The section "Scaling of the cost to target" of [LEADERBOARD.md](LEADERBOARD.md) gives, for every row and
family of graphs, the cost to reach a maximum independent set at each N and its exponential fit
cost ∝ b^N, with b per vertex; [`docs/figures/mis-scaling.svg`](../../docs/figures/mis-scaling.svg) draws the
curves and [`notebooks/scaling.ipynb`](../../notebooks/scaling.ipynb) recomputes them step by step. The method
is the one of every track ([METRICS.md](../../METRICS.md#scaling-with-n)); the MIS part is in
[`qvsc/mis/curves.py`](../../qvsc/mis/curves.py).

**Families.** N grows at fixed structure only inside a family, so curves are never pooled across families:
the King's-lattice graphs (80% of the sites of an L × L square lattice, edges between nearest and
next-nearest neighbours) of Ebadi et al. and, separately, of Schuetz et al.; the dugg graphs of Rava et al.;
the unit-disk graphs of Pelofske; and each EVIL gadget (copies of one gadget; the five gadgets with at least
5 sizes). The four 137-vertex Aquila graphs have one N and give no curve.

**Costs.** Quantum rows (hardware, hybrid and QvsC's noiseless simulations) in shots, S99 = ln 0.01 /
ln(1 − p), with p the share of all published shots of the graph that are a maximum independent set.
Classical rows in seconds: the median over 10 runs of the time to the optimum (ARW, ReduMIS), or the time to
prove the optimum (branch-and-reduce, CP-SAT; one run, so no interval). A time is used in a fit only if it
is at least 10 ms and at least 10 times the smallest median of that solver over all its graphs (its
start-up cost: about 30 ms for ReduMIS), because below that the clock measures start-up and timer
resolution, not search.

What the curves show, at the time of writing (numbers in LEADERBOARD.md):

* **Hardware, King's lattice.** Raw QAA shots of Schuetz et al. on Aquila: b = 1.0491 [1.0401, 1.0581] per
  vertex on N 7–97; at N = 115 fewer than half of the graphs have 5 optimal shots and the window closes. With
  the authors' fixup (hybrid): 1.0367 [1.0253, 1.0457] on N 7–135, an unstable interval (14% of the
  resamples lose a median). Raw shots of Ebadi et al.: the window closes at N = 180 after 4 sizes, so there
  is no fit; the binomial check over every size, N 80–289, gives 1.0323 [1.0276, 1.0365]. With the paper's
  post-processing (hybrid): 1.0298 [1.0166, 1.0356] on N 80–231.
* **Hardware, dugg graphs** (one graph per N, so the interval is shot noise only). QAA on Aquila: 1.0800
  [1.0751, 1.0850] on N 11–30, but the binomial check over N 11–102 gives 1.1338 [1.1291, 1.1389]: the
  median window stops where optimal shots become rare, and the larger N, which it leaves out, are steeper.
  QAA on Fresnel: 1.1337 on N 11–54. QAOA: 1.0907 (Aquila) and 1.1899 (Fresnel) on N 11–30.
* **Pelofske's graphs** (N 128–243): no optimal shot in 40,000 per graph, so only a bound, S99 > 61,400 shots
  at 95%.
* **QvsC's noiseless simulations** reach N = 25: on the dugg graphs (5 sizes) QAOA p = 1 with angles
  optimised per graph gives 1.4807 [1.4279, 1.5793] and LR-QAOA p = 10 gives 1.3691 [1.3462, 1.3986] on
  N 11–25; on the King's-lattice graphs there are 1–2 sizes, no fit. These are other algorithms than the
  hardware rows, on few qubits: not a hardware prediction.
* **Classical solvers on the same Rydberg graphs** need milliseconds at every N: branch-and-reduce proves the
  optimum of every graph in at most 8 ms up to N = 289, CP-SAT in at most 20 ms, and the median time of ARW
  to the optimum is at most 57 ms on every graph. So these graphs give no classical exponent in seconds. The classical scaling on this family comes from Andrist et
  al. (Phys. Rev. Research 5, 043277, 2023), on random King's-lattice (union-jack) graphs with 80% filling,
  1,000 per size, fitted on the hardest 2%: branch and bound (CPLEX) 2^(0.0045 N), b = 1.0031 per vertex,
  up to thousands of vertices; simulated annealing 2^(0.0128 N), b = 1.0089, up to about 500 vertices. Both
  are in seconds on other graphs and at larger N, so they are context, not a fit on the same points as the
  hardware curves (table under the curves).
* **EVIL graphs.** Branch-and-reduce, the exact solver, grows fast: b = 1.0759 per vertex (myc5, N 150–300),
  1.1121 (myc11, 55–154), 1.1049 (s3m25, 75–200) and 1.0931 (chv12, 60–120), then hits its 3,600 s limit.
  The median time of ARW to the optimum is under 10 ms on every graph of four gadgets (s3m25: at most
  0.21 s), and ReduMIS grows slowly, to 20–50 s at the largest N, with b = 1.002–1.005: these graphs are
  hard to prove, not hard to solve.
* **Units.** b in shots and b in seconds are not comparable numbers, and every hardware curve here uses a
  schedule that does not grow with N, which can make a curve flatter than the scaling of the best protocol
  (Rønnow et al., Science 345, 420, 2014).

## Quick start

Run from the repository root (Python ≥ 3.11, no dependencies):

```bash
# check a solution
python -m qvsc.mis.verify problems/mis/instances/qoblib/karate.gph.gz my_karate.sol

# run the baselines
python problems/mis/baselines/greedy.py problems/mis/instances/qoblib/karate.gph.gz --out karate.sol
g++ -O2 -std=c++17 -o problems/mis/baselines/arw_ils problems/mis/baselines/arw_ils.cpp
zcat problems/mis/instances/qoblib/frb45-21-3.gph.gz | problems/mis/baselines/arw_ils - --time 10 --out frb.sol
pip install ortools && python problems/mis/baselines/cpsat.py problems/mis/instances/evil/evil-N120-p98-myc5x24.gph.gz --time 30

# run a baseline on every instance (writes a submission folder)
python problems/mis/scripts/run_baselines.py arw_ils --time 10 --jobs 4
```

## Baselines

| Baseline | What it is | Why it is here |
|:--|:--|:--|
| `greedy` | minimum-degree greedy, one pass | the floor: any method should beat it |
| `arw_ils` | iterated local search with (1,2)-swaps (Andrade, Resende & Werneck 2012), ~250 lines of C++ | a strong, simple heuristic: the first bar a quantum claim should clear |
| `cpsat` | Google OR-Tools CP-SAT on the edge formulation | a widely used free exact solver; also certifies optima |

The baselines are deliberately simple. The classical **reference** is KaMIS (Karlsruhe Maximum
Independent Sets): its heuristics ReduMIS and OnlineMIS and its exact branch-and-reduce solver run on
every instance as three submissions, and the exact solver adds proven optima. The KaMIS source code is
copied in the repository at a fixed commit, so every number can be reproduced: see
[`kamis/README.md`](kamis/README.md). Other strong classical solvers (NuMVC, exact clique solvers, ...)
are welcome as ordinary submissions.

## Layout

```
instances/      graphs (*.gph.gz), index.csv (sizes, best known, hashes), SOURCES.md
baselines/      greedy.py, arw_ils.cpp, cpsat.py
kamis/          build.sh and run_kamis.py: the KaMIS reference runs (source code in third_party/KaMIS)
scripts/        import_sources.py (rebuild instances), run_baselines.py
submissions/    one folder per submitted method
LEADERBOARD.md  generated, do not edit
```

Submitting: see [CONTRIBUTING.md](../../CONTRIBUTING.md).
