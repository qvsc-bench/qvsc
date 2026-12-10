# Changelog

Every release of QvsC is archived on Zenodo with its own DOI; the concept DOI
[10.5281/zenodo.24590732](https://doi.org/10.5281/zenodo.24590732) covers all versions and resolves to the latest.
Numbers below are those of the leaderboards at the time of the release; the leaderboards keep
changing between releases as submissions are merged.

## Unreleased

### MIS scaling curves (Phase D, third part)

* LEADERBOARD.md of MIS has a new section, "Scaling of the cost to target": 51 curves, one per row and family
  of graphs, never pooled across families. Rydberg graphs by set (King's lattice with 80% filling, from
  Ebadi et al. and from Schuetz et al.; dugg graphs of Rava et al.; unit-disk graphs of Pelofske), in shots
  (S99) for the hardware, hybrid and simulated rows and in seconds for the classical solvers; EVIL graphs by
  gadget (chv12, myc5, myc11, myc23, s3m25), in seconds. Code: [`qvsc/mis/curves.py`](qvsc/mis/curves.py).
* Hardware, per vertex: Schuetz et al. raw QAA 1.0491 [1.0401, 1.0581] on N 7–97; Rava et al. QAA on Aquila
  1.0800 on N 11–30 (binomial check over N 11–102: 1.1338); Ebadi et al. raw: window closes after 4 sizes,
  binomial check 1.0323 on N 80–289; Pelofske: no optimal shot in 40,000 per graph, S99 > 61,400.
* Classical times enter a fit only from 10 ms and 10 times the solver's start-up cost: on the Rydberg graphs
  no classical curve qualifies (branch-and-reduce proves every optimum in at most 8 ms). On the EVIL graphs
  branch-and-reduce grows as 1.076–1.112 per vertex up to its 3,600 s limit, while ARW stays under 10 ms on
  four gadgets of five.
* Published exponents of Andrist et al. 2023 (branch and bound 2^(0.0045 N), simulated annealing
  2^(0.0128 N), random King's-lattice graphs, hardest 2%) in `problems/mis/reference/published_scaling.toml`.
* Figure [`docs/figures/mis-scaling.svg`](docs/figures/mis-scaling.svg) (six panels: shots on top, seconds
  below); part 2 of [`notebooks/scaling.ipynb`](notebooks/scaling.ipynb); README of MIS, "Scaling with N".
* METRICS.md: the sampler window rule now says what the code does (it closes when half of the instances or
  more have fewer than 5 shots at target), and the floor for classical times is described.

### LABS scaling curves and the published exponents (Phase D, second part)

* LEADERBOARD.md of LABS has a new section, "Scaling of the cost to target": one curve per row, family and
  unit, with its fits. Classical rows in seconds and in evaluations (all sequences, N 28–40 and 28–66;
  skew-symmetric, N 29–119); QAOA rows in shots (S99): the two rows simulated by QvsC (N 10–26) and the exact
  probabilities published with QOKit (N 10–40). The sampled p = 12 row gives b = 1.369 [1.355, 1.389] on
  N 10–26 against 1.370 from the exact probabilities; the same exact curve gives 1.461 on N 28–40.
* A figure, [`docs/figures/labs-scaling.svg`](docs/figures/labs-scaling.svg), drawn from `docs/data/labs.json`
  by [`scripts/make_scaling_figures.py`](scripts/make_scaling_figures.py) (matplotlib, pinned in
  docker/requirements.lock); CI redraws it on every push to main. One panel per family and unit, colours by
  paradigm.
* "Published scaling exponents" gains Cadavid et al. 2025 (memetic tabu search 1.37 and QE-MTS 1.24, both on
  N 27–37; the hybrid one simulated and without the cost of the quantum samples), Sciorilli et al. 2025 (PCE,
  simulated, 1.330 and 1.325), Lau & Gangat 2026 (1.333 on N 27–60, 1.433 on N 28–40) and the 1.21 of
  Shaydulin et al. 2024 for QAOA with quantum minimum finding, marked as a projection, not a measurement.
  Where a paper fits every N of a range, QvsC's memetic tabu search is refitted on the same N: 1.483
  [1.377, 1.599] on 27–37, 1.393 [1.362, 1.414] on 27–60. In
  `published_scaling.toml`, `paradigm` is now required; `decimals`, `unit` and `projection` are new optional
  fields.
* [`notebooks/scaling.ipynb`](notebooks/scaling.ipynb) redoes every step by hand (median, window, fit,
  bootstrap, S99, same-N refits) and checks the result against `docs/data/labs.json`.
* README of LABS: new sections "Scaling curves" and "Our exponent and the published ones"; the intervals
  quoted in the READMEs updated to the 10,000-resample values.

### Scaling with N, one computation for every track (Phase D, first part)

* [`qvsc/scaling.py`](qvsc/scaling.py): the cost to target as a function of N, common to every track. One
  curve per family of instances and per unit; cost of an instance = median over its runs, S99 in shots for a
  sampler, or an exact value; median over the instances of each N; exponential fit (b) and power-law fit (k,
  a check); two-level bootstrap (instances within N, then runs or shots), 10,000 resamples, fixed seed; the
  window stops at the first N whose median is not usable; a maximum-likelihood binomial fit that also uses
  the instances without any shot at target, as a check for samplers. METRICS.md, "Scaling with N", explains it.
* LABS now uses it. Every exponent b is unchanged; the intervals move in the third decimal (10,000 resamples
  instead of 1,000). New in the scaling table of LABS: k, and the share of bootstrap resamples left out
  because the median of some N was no longer defined. For the steepest descent on N = 28–66 that share is
  31%, so its interval is now marked *unstable* (it was computed the same way before, without saying so).

### Simulated quantum rows (Phase C, first part)

* [`qvsc/quantum/`](qvsc/quantum): a noiseless QAOA simulator (exact state vector, numpy, up to about 28 qubits)
  and the cost function of each problem as a polynomial over binary or spin variables. Nothing in it runs on
  quantum hardware, and no leaderboard row changes yet.
* The simulator reproduces published noiseless results: the probability of the optimal LABS sequence that
  QOKit gives for the fixed parameters of Shaydulin et al. (2024), on all 297 (N, p) pairs with N <= 18
  (largest relative difference 5e-8; three of them are unit tests), and the ideal approximation ratios of
  Pelofske et al. (2023) for their MAX 3-SAT instances with n = 6-20, on all 259 (instance, p) pairs, to the
  4 published decimals (checked in CI: `python -m qvsc.quantum.published`). For n = 21 and 22 the published
  ratios (8 pairs) differ from the exact simulation by 4e-4 to 9e-3, although the formulas and their optima
  match: the paper does not say how those were computed.
* `python -m qvsc.quantum.export` writes instances as the Hamiltonian a quantum device would minimise (JSON:
  binary and spin forms, target value, atom positions for the Rydberg graphs).
* New required field `platform` (`hardware` or `simulator`) for every quantum and hybrid row: in
  `[submission.quantum]`, and in `reference/quantum_protocol.toml` for the published rows (MIS 25 hardware and
  4 simulator, K-SAT 4 hardware, Market Split 2 hardware). A simulated row reads `quantum (simulator)` or
  `hybrid (simulator)` in the Paradigm column and has no time to target: its time measured the classical
  computer that ran the simulation. The website never shows it as the best quantum entry of a track.
  Consequence on the leaderboards: the four MIS rows from QOBLIB simulators keep their values; two of them
  (CVaR-VQE and Arvak PCE) leave the time breakdown table, where they showed simulation times. No other number
  changes. METRICS.md, "Simulated quantum rows", explains the rule.
* MIS reference rows: the descriptive field `platform` of `meta.toml` ("neutral atoms (Rydberg)",
  "superconducting (IBM)", ...) is renamed `technology`, so that `platform` has one meaning across QvsC.
* CI: `python -m qvsc.ksat.fetch` now reuses the Zenodo and SATLIB archives restored from the Actions cache
  instead of downloading them again on every run, and retries server errors (Zenodo answered 504 twice on
  2026-12-10) up to three times, after 15, 45 and 90 s.
* Published noiseless QAOA results, in the problems' own tables (no main-table row, no run):
  * LABS: the data of Shaydulin et al. (2024) published in QOKit (Apache-2.0), copied to
    `problems/labs/reference/qokit/` (fixed parameters and probability of an optimal shot, N = 10–40,
    p = 1–33). New table under the proven-optimum track (P(optimal) at p = 1 and 12, shots to 99%) and two
    rows in "Scaling of the time to target": 1 / P(optimal) at p = 12 fits b = 1.461 on N = 28–40 (the
    paper's 1.46) and 1.361 on N = 10–26.
  * K-SAT: every hardware run of Pelofske et al. (2023) next to the noiseless simulation of the same circuit
    (`reference/pelofske2023/runs.csv.gz`, `ideal.csv`): approximation ratio and optimal shots per device and
    depth p. Measured from the published shots, the approximation ratio of IonQ Harmony and Aria 1 stays within
    0.03 of a uniformly random assignment at every depth, IonQ Forte is 0.01–0.03 above it, Quantinuum H1-1
    0.03–0.05 above it up to p = 8 and 0.00–0.02 above it from p = 9 to 20; the noiseless circuits are
    0.06–0.12 above it.

### Simulated quantum rows on every track (Phase C)

* 16 new rows, `platform = "simulator"`, shown as "quantum (simulator)", without times: noiseless QAOA on the
  instances with at most 26 qubits, 10 runs × 1,000 shots per instance (run k: seed `[k, crc32(instance)]`).
  * MIS (13 instances, 7–25 qubits) and Market Split (12 instances with m = 3, n = 20): QAOA p = 1 with angles
    optimised per instance, and LR-QAOA p = 10 (linear ramp, no training).
  * Max-Cut: four rows, so that each row has one kind of angles: p = 1 and p = 10 with the published angles
    (Wurtz–Lykov for 3-regular graphs, QOKit for SK graphs; 6 instances); p = 1 optimised per instance and
    LR-QAOA p = 10 on the two heavy-hex graphs with 19 qubits.
  * K-SAT: the 1,000 SATLIB uf20-91 instances, QAOA p = 1 with one pair of angles trained on 10 other random
    3-SAT instances, and LR-QAOA p = 10; RandCSPBench is not simulated. Four noiseless twins of the hardware
    rows of Pelofske et al. (2023), one per device: every published run, same circuit, same number of shots.
  * LABS (N = 10–26): QAOA p = 1 and p = 12 with the fixed parameters of Shaydulin et al.; the exact
    probabilities match QOKit's to 4e-7.
* Results (best of 10 at target / median run): MIS 12/13 and 7 (p = 1), 12/13 and 10 (LR); Max-Cut 6/6 and 5
  (published p = 1), 6/6 and 6 (p = 10), 2/2 on heavy-hex for both; K-SAT uf20 985/1000 and 715 (p = 1),
  1000/1000 and 973 (LR); LABS 14/17 and 9 (p = 1), 17/17 and 17 (p = 12); Market Split 0/12 for both (a
  shot is feasible with probability 3–21 × 10⁻⁶). Twins against hardware, instances at the optimum: IonQ
  Aria 1 11 vs 5 of 15, IonQ Forte 17 vs 14 of 17, IonQ Harmony 6 vs 5 of 6, Quantinuum H1-1 15 vs 11 of 15.
* New table in each problem section, "Simulated quantum rows: probability of a shot at the target", from the
  exact output distribution (`quantum.csv` in the submission folder), not from the runs.
* Multi-run submissions on K-SAT (`solutions.txt.gz` lines `<instance> <run> <bits>`, `run` column in
  `results.csv`) and Market Split (`solutions/<instance>/run-<k>.sol`, `seed` column; the best run is the
  feasible one, else the smallest residual), with the robustness table as on the other tracks.
* Simulator: `linear_ramp` (LR-QAOA, not used by any row before) returned the mixer angles with the wrong sign
  for the convention of `qaoa_state` (the authors' code applies exp(+iβX)); the mixer is applied to 5 qubits at a time (about 8× faster at 24 qubits, same
  result to machine precision, unit test).
* Runs: GitHub Actions workflow `quantum-sim.yml` on the service branch `quantum-sim-runs`, smoke test
  48552463455 and full campaign 48553127780 (11 jobs, about 25 CPU-minutes of simulation); raw output on the
  branch `quantum-sim-results`. Analysis: [`notebooks/quantum-sim.ipynb`](notebooks/quantum-sim.ipynb).

### Quantum hardware teams (Phase C)

* [`QUANTUM.md`](QUANTUM.md): a guide for teams with quantum devices: which instances fit each kind of device
  (neutral atoms, superconducting gate-based, trapped ions, annealers), how to get them as Hamiltonians, what
  to send (bit strings of at least 10 runs, raw and post-processed results as separate rows, protocol fields,
  times), and how a row is checked and shown.
* Issue form "Quantum results" (`.github/ISSUE_TEMPLATE/quantum-results.yml`), for results the maintainers
  import from a link to the data, without a pull request. README and CONTRIBUTING.md point to both.

### Reproducibility (Phase B)

* Container image ([`Dockerfile`](Dockerfile), published as `ghcr.io/qvsc-bench/qvsc`): Ubuntu 24.04 by digest,
  compilers and libraries of Ubuntu 24.04 listed inside the image, Python packages by version and hash ([`docker/requirements.lock`](docker/requirements.lock)).
* [`scripts/build_all.sh`](scripts/build_all.sh) compiles every baseline and third-party solver with the flags of
  the published runs, on the machine that runs them, and logs them in `build/compilers.txt`.
* `python -m qvsc.env` writes `environment.json` (CPU, memory, OS, toolchain, packages, commit, image, Actions
  run); submissions may carry them in `environment/`, checked by CI. Existing runs are unchanged.

### Classical baselines (Phase B)

* [`BASELINES.md`](BASELINES.md): for every track, the classical state of the art, whether QvsC re-runs it,
  reports it or lacks it, the budget per run, how the parameters were chosen, and the known gaps.
* New `submission.toml` fields `tuning`, `tuning_budget`, `parameters`, filled for all 20 QvsC baselines from
  their code (nothing re-run) and required on QvsC's own submissions. One baseline is tuned (Max-Cut tabu
  search, on a few G-set graphs, budget not recorded).

### Max-Cut: published state of the art (Phase B)

* Reported rows from the literature, taken as printed and never used as records
  (`problems/maxcut/reference/literature/`): MOH (Ma & Hao, 71 G-set + 20 3D spin glasses), BLS (Benlic & Hao,
  71 G-set), and MQLib's published results (best of 37 heuristics, and BURER2002) on the 283 literature
  instances. A new table compares each published row with QvsC's runs on exactly the instances it reports.
* Targets of 12 3D spin glasses (sg3dl) raised to the larger cuts published by MOH. QvsC's simulated
  annealing goes from 322 to 312 of 401 instances at target, tabu search from 276 to 267.
### LABS: published scaling exponents (Phase B)

* `problems/labs/reference/published_scaling.toml`: the exponents of Bošković, Brglez & Brest (2017) for lMAts
  (1.3421^N odd, 1.3464^N even) and lssOrel_8 (skew-symmetric, 1.1504^N in seconds), shown in a table under the
  LABS main tables; not re-run.
* `problems/labs/scripts/scaling_conventions.py`: QvsC's memetic tabu search re-fitted with the paper's
  conventions from the existing runs (b = 1.389–1.412 in every variant); the README explains what remains.

## v0.2.0 (2026-12-07)

Five problems are live, up from two. All main tables now share the same columns.

### New problems

* **K-SAT** ([problems/ksat](problems/ksat/README.md), #4): 89,217 instances indexed from
  RandCSPBench (Skenderi et al., [arXiv:2602.18419](https://arxiv.org/abs/2602.18419)), SATLIB uf20-91 and
  the MAX 3-SAT instances of the trapped-ion QAOA experiment of Pelofske et al.
  ([arXiv:2306.03238](https://arxiv.org/abs/2306.03238)). The formulas are not redistributed:
  `python -m qvsc.ksat.fetch` downloads them from their publishers and checks their hashes. The
  per-instance results of the paper are the reference rows, plus an exhaustive-search baseline for the
  small instances.
* **LABS**, low-autocorrelation binary sequences ([problems/labs](problems/labs/README.md), #6, #12):
  one instance per length N = 3–128 (proven optima up to N = 66) plus a skew-symmetric track. Reference
  memetic tabu search and steepest descent; the leaderboard reports the scaling exponent of the time to
  solution, to compare with the QAOA scaling study of Shaydulin et al.
  ([arXiv:2308.02342](https://arxiv.org/abs/2308.02342)).
* **Market Split** ([problems/marketsplit](problems/marketsplit/README.md), #13): the 156 instances of
  QOBLIB ([arXiv:2504.03832](https://arxiv.org/abs/2504.03832)) plus 72 hidden instances with a secret
  planted solution. Classical references rerun by QvsC (lattice reduction with solvediophant,
  Schroeppel–Shamir, CP-SAT, simulated annealing on the QUBO model) and the QOBLIB submissions,
  including the runs on IBM quantum processors, rechecked where solutions are published.

### Maximum Independent Set

* **KaMIS** as classical reference ([problems/mis/kamis](problems/mis/kamis/README.md), #10): ReduMIS,
  OnlineMIS and the exact branch-and-reduce solver, vendored at a fixed commit in `third_party/` and run
  on every instance. Proven optima now come from independent sources (construction, QOBLIB, CP-SAT,
  KaMIS branch-and-reduce).
* **New family and track `rydberg-udg`** (#14): 256 unit-disk graphs of published neutral-atom
  experiments (Ebadi et al. 2022; Schuetz et al. 2026 / Finžgar et al. 2024; Rava et al. 2025;
  Pelofske 2026), all with a proven optimum. The MIS index grows from 143 to 399 instances.
* **Quantum and hybrid results from the literature** (#14): rows from the papers above and from the 20
  MIS submissions to QOBLIB, each labelled *quantum* (raw hardware samples) or *hybrid* (any classical
  correction or post-processing), with a link to the page and table or figure each value comes from.
  Where the samples are published, QvsC rechecks them; otherwise the value is marked as reported.
  Two extra tables compare each quantum or hybrid row with KaMIS and the ILS baseline on the same
  instances, and summarise the published shots.

### Max-Cut

* **G-set reference values corrected** (#7): until 1 December 2026 they came from a table that listed,
  for 68 of the 71 graphs, the cut reached by the Toshiba Simulated Bifurcation Machine in 10 s rather
  than the best known value; 25 values were too low, by 1 to 73. Every value is now taken from the
  original papers ([problems/maxcut/instances/SOURCES.md](problems/maxcut/instances/SOURCES.md)).

### Common to all problems

* **One main table for every problem** ([METRICS.md](METRICS.md), `qvsc/table.py`, #11): instances at
  target, instances attempted, mean gap from the target, median time to target, budget and hardware.
  What only makes sense for one problem is shown below it.
* **Hugging Face copy** of the data at
  [huggingface.co/datasets/qvsc-bench/qvsc](https://huggingface.co/datasets/qvsc-bench/qvsc), rebuilt
  after every merge on `main` (#8, #9).
* **Notebooks** (`notebooks/`) that rebuild the KaMIS, MIS-quantum and Market Split analyses from the
  submission folders.
* README: Zenodo DOI badge (#3), one "Current leaderboard" section per problem, this changelog.

## v0.1.0 (2026-11-27)

First release. DOI [10.5281/zenodo.24590733](https://doi.org/10.5281/zenodo.24590733).

* **Maximum Independent Set**: 143 instances (QOBLIB, EVIL, coding-theory graphs, DIMACS complements),
  checker, leaderboard, three classical baselines (minimum-degree greedy, ARW iterated local search,
  OR-Tools CP-SAT).
* **Max-Cut**: 401 instances (G-set, Biq Mac, MQLib, D-Wave and IBM hardware graphs, QAOA families, and
  planted instances with a known optimum), checker, leaderboard, six classical baselines.
* Citation metadata (`CITATION.cff`, `.zenodo.json`).
