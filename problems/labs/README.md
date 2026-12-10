# QvsC track: LABS (low-autocorrelation binary sequences)

The fourth problem of [QvsC](../../README.md). Find a sequence of N signs s_i = ±1 whose aperiodic
autocorrelations

C_k = Σ_{i=1}^{N−k} s_i s_{i+k},  k = 1, …, N−1

are as small as possible. Formally, minimise the energy **E = Σ_k C_k²**, or equivalently maximise the
**merit factor F = N² / (2E)** ([Packebusch & Mertens 2016](https://arxiv.org/abs/1512.02475), eqs. 1–3).

Why LABS?

* **It is hard and has no hidden structure.** E/N is the energy of N Ising spins with long-range
  four-spin interactions (the Bernasconi model, J. Physique 48, 559 (1987)). The model has no disorder,
  yet its ground states look random and it shows glassy dynamics. The best exact algorithm proves the
  optimum in time Θ(N·1.729^N), and optima are known only up to **N = 66** (Packebusch & Mertens 2016).
  The best heuristics also scale exponentially: about 1.34^N for memetic tabu search
  (Bošković, Brglez & Brest, [arXiv:1406.5301](https://arxiv.org/abs/1406.5301)).
* **It has real applications.** Low-autocorrelation sequences are used as modulation pulses in radar
  and sonar ranging (Packebusch & Mertens 2016, introduction).
* **It is the problem of a well-known quantum scaling study.** Shaydulin et al.,
  *Evidence of scaling advantage for the quantum approximate optimization algorithm on a classically
  intractable problem*, Sci. Adv. 10, eadm6761 (2024), [arXiv:2308.02342](https://arxiv.org/abs/2308.02342).
  What that paper reports (Table 1), stated precisely: QAOA at fixed depth p = 12 has a time to solution
  growing as **1.46^N**, slower than memetic tabu search (1.34^N in the literature, 1.35^N reproduced). The
  value **1.21^N** is for QAOA combined with quantum minimum finding, a Grover-type routine that needs a
  fault-tolerant computer. All exponents come from noiseless simulation; the classical scaling was
  reproduced for N ≤ 40; the experiments on Quantinuum hardware used p = 1 and N ≤ 18. The authors
  themselves note that small-N behaviour "may not be predictive" of large N.

  This is why this track reports the **scaling exponent** of the time to solution, not just which
  method finds the best sequence: it is the quantity quantum claims on LABS are about.

  The paper's noiseless data are published in [QOKit](https://github.com/jpmorganchase/QOKit) (Apache-2.0)
  and copied in [`reference/qokit/`](reference/qokit) (converted to CSV by
  [`scripts/import_qokit.py`](scripts/import_qokit.py)). Under the track "Proven optimum", the table
  "Noiseless QAOA with fixed parameters" gives, for N = 10–40, the probability that one shot is optimal at
  p = 1 and p = 12 and the shots needed to see the optimum with probability 0.99. Fitting 1 / P(optimal) at
  p = 12 on N = 28–40 gives b = 1.461, the 1.46 of the paper; the same data on N = 10–26 give 1.361. These
  rows are a simulation (`quantum (simulator)` in QvsC's terms): no device was involved and there is no time.

## Instances

An instance is a length N. There is nothing to download: [`instances/index.csv`](instances/index.csv)
lists the target energy of each N, and [`instances/references.csv`](instances/references.csv) a
sequence that attains it (verified by CI). Sources: [`instances/SOURCES.md`](instances/SOURCES.md).
Why each family is here and how hard it is: [INSTANCES.md](../../INSTANCES.md#labs).

| Family | N | # | Target | Status |
|:--|:--|--:|:--|:--|
| `labs-N` | 3 – 66 | 64 | optimum | proven (Packebusch & Mertens 2016) |
| `labs-N` | 67 – 128 | 62 | best known | Knauer list (2004), Bošković et al., Zhang et al. (2025) |
| `labs-skew-N` | odd 3 – 119 | 59 | optimum among skew-symmetric sequences | proven (Packebusch & Mertens 2016) |
| `labs-skew-N` | odd 121 – 127 | 4 | best known | Bošković et al. |

**Skew-symmetric sequences.** For odd N = 2n − 1, a sequence is skew-symmetric if
s_{n+l} = (−1)^l s_{n−l}. Then C_k = 0 for every odd k and only about N/2 signs are free, so the search
space shrinks from 2^N to about 2^{N/2}. Many record sequences are skew-symmetric, but not all: for
20 of the 58 lengths studied by Packebusch & Mertens the best skew-symmetric sequence is not optimal.
The two problems are therefore kept apart: `labs-skew-N` accepts only skew-symmetric sequences, and its
target is the best skew-symmetric energy.

### Tracks

| Track | Instances | Who it is for |
|:--|:--|:--|
| `all` | `labs-3` … `labs-128` | general comparison |
| `optimum-known` | N = 3 – 66 | anyone who wants a certified answer; this is where the scaling exponent is measured |
| `open` | N = 67 – 128 | beating a record. 128 covers the qubit counts of current gate-based devices (one qubit per spin, plus ancillas for the quartic terms where needed) |
| `skew` | `labs-skew-N` | methods that exploit the skew-symmetric reduction |

## How the leaderboard works

Every energy is recomputed from the submitted sequence. A sequence below a proven optimum is rejected
(and would be worth a bug report).

Each track opens with the main table that every problem of QvsC shares (columns, definitions and
examples: [METRICS.md](../../METRICS.md)). For LABS:

| Column | Meaning for LABS |
|:--|:--|
| **At target** | lengths where the best of the R runs reaches the target energy (verified sequence) / lengths in the track |
| **Attempted** | lengths with a solution file / lengths in the track |
| **Runs** | R, the runs per instance: 16 (memetic tabu search, N ≤ 66), 4 (N 67–128 and skew-symmetric), 10 (steepest descent and the simulated rows) ([METRICS.md, Runs per instance](../../METRICS.md#runs-per-instance)) |
| **Mean gap** | mean over the attempted lengths of (E − E_target) / E_target. 0% = every sequence at the target |
| **Median time to target** | for each length at target, the median wall-clock time to the target over the runs that reach it; then the median over those lengths |
| **Budget** | the time limit declared by the submitter (see its `submission.toml`) |

Below it, specific to LABS:

| Column | Meaning |
|:--|:--|
| **Merit ratio** | mean over the attempted lengths of F / F_best = E_best / E (the merit factor is F = N² / 2E). 100% = every sequence at the target |
| **b, N 28–40** and **b, N 28–66** | the scaling exponent, below (on the tracks with proven optima) |

### The scaling exponent

For each N, the submission's `results.csv` gives several independent runs. The **time to solution**
TTS(N) is the median over runs of the time at which a run first reached the target (the proven
optimum). A run that never reached it counts as infinitely long, so the median exists only if at least
half of the runs succeeded. We then fit

  log TTS(N) = a + N · log b

by least squares and report **b**: TTS grows as b^N. The 95% interval comes from a bootstrap that
resamples the runs of each N 10,000 times and refits. A resample in which the median of some N is no
longer defined (half of the resampled runs or more missed the optimum) is left out and counted: when
more than 5% are left out, the interval is marked *unstable*, because the resamples that remain are the
lucky ones. [LEADERBOARD.md](LEADERBOARD.md) also gives **k**, the degree of a power-law fit
log TTS = a' + k log N on the same points, as a check of the exponential form. The computation is the
one shared by every track ([`qvsc/scaling.py`](../../qvsc/scaling.py), explained in
[METRICS.md](../../METRICS.md#scaling-with-n)).

Two windows are reported:

* **N = 28 – 40**, the range in which Shaydulin et al. (2024) reproduced the classical scaling, for a
  direct comparison with their numbers;
* **N = 28 – 66**, every length with a proven optimum.

The leaderboard prints, next to b, the N range actually covered by the submission: a fit on 28–44 is
not a fit on 28–66.

Read b with care:

1. **Units matter.** The fit is computed both in wall-clock seconds and in a hardware-independent cost
   (`evals_to_target`: energy evaluations for classical methods, shots for quantum ones). The two give
   different b, and an exponent in seconds is not comparable with one in shots. The site shows seconds;
   [LEADERBOARD.md](LEADERBOARD.md) shows both.
2. **Small N mislead.** At small N fixed overheads dominate and the fitted b depends on the window.
   That is why the window is stated.
3. **Simulation is not hardware.** An exponent measured by noiseless simulation, or one that assumes a
   fault-tolerant routine, says how an algorithm would scale, not what a device does today. Quantum
   submissions say which it is.

### Scaling curves

The section "Scaling of the cost to target" of [LEADERBOARD.md](LEADERBOARD.md) lists, for every row, the
median cost per N and its fits, and [`docs/figures/labs-scaling.svg`](../../docs/figures/labs-scaling.svg)
draws them (by [`scripts/make_scaling_figures.py`](../../scripts/make_scaling_figures.py), from
`docs/data/labs.json`; [`notebooks/scaling.ipynb`](../../notebooks/scaling.ipynb) recomputes them step by
step). Classical rows are drawn in energy evaluations, all sequences and skew-symmetric sequences in separate
panels; QAOA rows in shots, as S99 = ln 0.01 / ln(1 − p), the shots needed to see the optimum with
probability 0.99. For the probabilities published with QOKit, p is exact (N 10–40); for the rows sampled by
QvsC it is estimated from 10 × 1,000 shots (N 10–26). The window of a sampled row closes at the first N with
fewer than 5 optimal shots, because there the estimate of p, and so of S99, is mostly noise.

What the curves show, at the time of writing (the numbers are in LEADERBOARD.md):

* **The sampled rows agree with the exact ones.** QAOA p = 12 sampled by QvsC gives b = 1.369
  [1.355, 1.389] on N 10–26 against 1.370 from the exact probabilities on the same N; p = 1 gives 1.510
  [1.451, 1.601] on N 10–18 (the window closes at N = 19) against 1.542 exact.
* **Small N flatten the quantum curve.** At p = 12 the exact probabilities give 1.370 on N 10–26 and 1.461
  on N 28–40 (Shaydulin et al.: 1.46). The QvsC simulations stop at 26 qubits, so their exponent is a check
  of the simulator, not a scaling result.
* **The classical windows close before N = 66.** The memetic tabu search covers N 28–60 (b = 1.399
  [1.368, 1.422] in evaluations): at N = 61 half or more of its runs missed the optimum within the time
  limit, and the window closes there. Steepest descent covers 28–50, and its interval is unstable (31% of
  the bootstrap resamples lose a median). The skew-symmetric search covers N 29–93 (1.166 [1.146, 1.179])
  with 4 runs per N, also unstable.
* **Units differ between panels.** One shot of a quantum circuit and one energy evaluation of a classical
  search are not the same cost, so a QAOA exponent in shots and a classical exponent in evaluations say how
  each cost grows, not which method is faster.

## Quick start

```bash
# check a sequence
python -m qvsc.labs.verify labs-13 my.sol            # my.sol contains e.g. +++++--++-+-+

# the baselines
g++ -O3 -march=native -std=c++17 -o problems/labs/baselines/labs_heur problems/labs/baselines/labs_heur.cpp
problems/labs/baselines/labs_heur --n 40 --algo mts --seed 1 --time 60 --target 108 --out labs-40.sol

# run a baseline campaign (writes a submission folder)
python problems/labs/scripts/run_baselines.py --algo mts --nmin 3 --nmax 50 --runs 16 --time 1800

# rebuild the reference table from the literature
python problems/labs/scripts/build_references.py

# validate everything, as CI does
python -m qvsc.labs.leaderboard --check
```

## Baselines

Both in [`baselines/labs_heur.cpp`](baselines/labs_heur.cpp) (one file, no dependencies). A move flips
one free variable (a spin, or a mirrored pair in the skew-symmetric subspace) and is evaluated exactly in
O(N) by updating the C_k.

* **Memetic tabu search** (`--algo mts`), the method used as classical reference by Shaydulin et al.,
  in the style of Gallardo, Cotta & Fernández, Applied Soft Computing 9, 1252 (2009): population of 100,
  tournament selection, one-point crossover (probability 0.9), mutation with rate 1/N, and a tabu search
  of N/2 – 3N/2 steps on every child. These parameter values are ours; we do not claim they reproduce the
  original implementation exactly.
* **Steepest descent with restarts** (`--algo ls`): a deliberately simple floor.

### Results of the reference campaign (30 Nov 2026)

Run on GitHub-hosted runners, one thread per run
([LEADERBOARD.md](LEADERBOARD.md); the CPU of each job is in the submission's `notes`).

* **Memetic tabu search, N = 3–66, 16 runs per N, at most 4,800 s per run.** It reached the proven optimum
  of every N at least once (64/64). The median time to solution stays below 4,800 s up to N = 60. At
  N = 61, 63, 64 and 66 fewer than half of the runs reached the optimum (5, 6, 4 and 3 of 16), so the median
  there is only known to exceed 4,800 s; N = 62 (12/16) and 65 (11/16) were easier.
* **Scaling exponent of the memetic tabu search**, in energy evaluations (the runs used five CPU types,
  so seconds are not comparable across N): **b = 1.399, 95% interval [1.368, 1.422], on N = 28–60** (the fit
  stops at 61, see above); **b = 1.546 [1.446, 1.641] on N = 28–40**. The value on 28–60 is somewhat above the
  1.34 reported in the literature for the original implementation (Bošković et al., arXiv:1406.5301; Shaydulin
  et al. 2024); see "Our exponent and the published ones" below. Our parameters are not tuned, so this baseline
  is a conservative reference: a quantum claim should be compared with the literature value as well. On 28–40 the fit is dominated by fixed costs at small
  N (the population of 100 is built before any search), which is why b is larger there: small-N exponents
  depend strongly on the implementation, for classical and quantum methods alike.
* **Steepest descent with restarts**, 4 runs of 60 s per N: optimum on 50 of 64 lengths, mean merit ratio 97.3%.
  Since v0.3 it has 10 runs per N (evaluation protocol, seeds 5–10 added): optimum on 53 of 64 lengths with the
  best run and 49 with the median run, mean merit ratio 98.0%.
* **N = 67–128** (memetic tabu search, 4 runs of 600 s per N): the best-known energy was matched at 2 of 62
  lengths; mean merit ratio 80.4%. These records come from long runs on many cores or GPUs (Zhang et al. used up
  to 48 hours on an A100), so a short single-thread run is not expected to reach them.
* **Skew-symmetric track** (memetic tabu search restricted to skew-symmetric sequences, 4 runs of 300 s per N):
  the target on 56 of 63 lengths, mean merit ratio 99.1%.

### Our exponent and the published ones

The memetic tabu search here gives b = 1.399 in energy evaluations on N = 28–60; Bošković, Brglez & Brest
(Appl. Soft Comput. 56, 2017, [arXiv:1406.5301](https://arxiv.org/abs/1406.5301), Eqs. 22–25) report 1.3421
(odd N) and 1.3464 (even N) for lMAts, their instrumented version of the original memetic tabu search, in
"probes", which are energy evaluations too. Their fits differ from ours in three ways: the mean over 100 runs
instead of the median over 16, odd and even N fitted separately, and only the hardest lengths (Eqs. 22–23).
Re-fitting our existing runs with each of these conventions
([`scripts/scaling_conventions.py`](scripts/scaling_conventions.py), nothing re-run) gives:

| Lengths | Statistic | b (evaluations) | Lengths used | Left out (a run did not reach the optimum) |
|:--|:--|--:|--:|:--|
| all N 28–60 (QvsC) | median | 1.399 | 33 | – |
| all N 28–60 (QvsC) | mean | 1.398 | 30 | 57, 58, 60 |
| odd N 28–60 | median | 1.399 | 16 | – |
| odd N 28–60 | mean | 1.390 | 15 | 57 |
| even N 28–60 | median | 1.399 | 17 | – |
| even N 28–60 | mean | 1.405 | 15 | 58, 60 |
| odd N of Eq. 22, ≤ 57 | median | 1.389 | 8 | – |
| odd N of Eq. 22, ≤ 57 | mean | 1.398 | 7 | 57 |
| even N of Eq. 23, ≤ 60 | median | 1.397 | 15 | – |
| even N of Eq. 23, ≤ 60 | mean | 1.412 | 13 | 58, 60 |

Every variant stays between 1.389 and 1.412, so the statistics and the choice of lengths do not explain the
difference. What remains is the code and the range of N: ours is a re-implementation "in the style of"
Gallardo et al. with the paper's parameters, not tuned, and their fits extend to N = 87 (odd) and 86 (even),
where fixed costs per run may weigh less. We have not run the authors' code to separate the two. Until then, a
quantum claim on LABS should be compared with the published 1.34 as well as with our 1.40; the leaderboard
shows both (table "Published scaling exponents" under the main tables). The same paper gives lssOrel_8,
1.1435^N in evaluations and 1.1504^N in seconds, for skew-symmetric sequences only; it is shown under the
skew-symmetric track.

Two later papers fit the median, like QvsC, on every N of a range, so the leaderboard refits our memetic
tabu search on exactly their lengths (column *QvsC, same N* of "Published scaling exponents"):

| Paper | Method | Published b, evaluations [interval] | N | QvsC memetic tabu search, same N |
|:--|:--|--:|:--|--:|
| Cadavid et al. 2025, [arXiv:2511.04553](https://arxiv.org/abs/2511.04553), Table 1 | memetic tabu search (their classical reference) | 1.37 [1.36, 1.37] | 27–37 | 1.483 [1.377, 1.599] |
| Cadavid et al. 2025, Table 1 | QE-MTS: the same search seeded with samples of a simulated quantum circuit (hybrid) | 1.24 [1.23, 1.25] | 27–37 | 1.483 [1.377, 1.599] |
| Lau & Gangat 2026, [arXiv:2610.14361](https://arxiv.org/abs/2610.14361), Table II | isolated four-spin subsystems, exact enumeration | 1.333 [1.300, 1.366] | 27–60 | 1.393 [1.362, 1.414] |
| Lau & Gangat 2026, Table II | the same, on N 28–40 | 1.433 [1.320, 1.555] | 28–40 | 1.546 [1.446, 1.641] |

On the same lengths and with the same statistic, our memetic tabu search is again steeper than the published
classical solvers: by about 0.11 against the memetic tabu search of Cadavid et al. (the intervals do not
overlap) and by about 0.06 against Lau & Gangat on N 27–60 (the intervals barely overlap). This supports
the reading above: the gap comes from our implementation, not from the median or the choice of lengths. One
caveat on units: each paper counts "evaluations" its own way (QvsC counts every candidate move whose energy
is computed; Lau & Gangat count two global energies per subsystem move). A count that differs by a factor N
moves b by about 3% on N 27–37 and 2% on N 27–60, enough to matter at this precision. A quantum or hybrid
claim on LABS should therefore be compared with the best published classical exponent on its own lengths,
not only with ours.

Two quantum exponents are listed for context, and neither comes from a quantum device. Cadavid et al.'s
QE-MTS (1.24) counts the classical evaluations only, without the cost of the quantum samples, and its
circuits ran on a GPU simulator. Sciorilli et al. 2025 ([arXiv:2506.17391](https://arxiv.org/abs/2506.17391),
Table I) report 1.330 (even N 20–44) and 1.325 (six odd N) for PCE, a variational circuit simulated
classically. The 1.21 of Shaydulin et al. 2024 for QAOA with quantum minimum finding is a projection: it
halves the exponent of the noiseless 1.46 fit, assuming a fault-tolerant computer, and its unit is runs of
the QAOA circuit, not energy evaluations. The table marks it "projection, not a measurement".

## Layout

```
problems/labs/
├── README.md, LEADERBOARD.md
├── instances/      index.csv (targets), references.csv (sequences), SOURCES.md
├── reference/      tables transcribed from the papers, used by build_references.py; qokit/ (noiseless
│                   QAOA data of Shaydulin et al. 2024, Apache-2.0)
├── baselines/      labs_heur.cpp
├── scripts/        build_references.py, run_baselines.py, import_qokit.py
└── submissions/    one folder per submission
qvsc/labs/          sequence.py (energy, parsing), verify.py, registry.py, leaderboard.py
```
