# Quantum results in QvsC: a guide for hardware teams

QvsC puts quantum, hybrid and classical solvers on the same instances and checks every answer: the value of a
row is always recomputed from the submitted bit strings, never taken from a report. If you run optimisation
on a quantum device (gate-based, annealer, neutral atoms, trapped ions), this page says which instances fit
your device, what to send, how it is checked and how it is shown. Submitting costs nothing. QvsC is open (code
MIT, data under the licence of each source) and every release is archived on Zenodo with a DOI.

What a row in QvsC gives you:

* **A checked result.** Every bit string is verified against the instance. The source column says how:
  "verified" (QvsC recomputed the values from your bit strings), "published samples, rechecked" or
  "reported (paper)".
* **The classical reference on exactly the same instances**: exact solvers where the optimum is proven, and
  the state of the art otherwise ([BASELINES.md](BASELINES.md)). Every row gets the same statistics: best of
  R runs, median run, time to target, and confidence intervals ([METRICS.md](METRICS.md)).
* **The noiseless reference, where it exists.** Rows with `platform = "simulator"` (the same algorithm,
  simulated on a classical computer) are shown as `quantum (simulator)`. A hardware row is shown next to them,
  so a reader can see what the device's noise costs and what the algorithm itself reaches.

## Which instances

All instances are in this repository, or are downloaded from their publishers by a script (K-SAT). Counts are
from the instance indexes.

| Device | Instances that fit | Track |
|:--|:--|:--|
| Neutral atoms (Rydberg) | 256 unit-disk graphs from published neutral-atom experiments (n = 7 to 289 atoms). 247 files include the lattice positions of the atoms; the 9 graphs of Pelofske et al. (2026) do not | MIS [`rydberg-udg`](problems/mis/README.md) |
| Superconducting, gate-based (IBM, IQM, Rigetti, ...) | Max-Cut on heavy-hex graphs (IBM Eagle and Heron coupling graphs and generic heavy-hex lattices, random ±1 weights; 18 graphs, n = 19 to 547); 210 graphs with n ≤ 156 | Max-Cut [`hardware-native`, `gate-scale`](problems/maxcut/README.md) |
| | 78 MIS graphs with n ≤ 128 | MIS [`quantum-scale`](problems/mis/README.md) |
| | Market Split with m = 3 or 4 rows (n = 20 or 30 binary variables; 12 instances each) | [Market Split](problems/marketsplit/README.md) |
| Trapped ions, or any all-to-all device | the 17 MAX-3-SAT formulas of Pelofske et al. (2023), n = 6 to 22, and the 1000 SATLIB formulas uf20-91 (n = 20) | K-SAT [`qaoa-hardware`, `satlib-uf20`](problems/ksat/README.md) |
| | LABS sequences of length N with a proven optimum | LABS [`optimum-known`](problems/labs/README.md) |
| Quantum annealers | Max-Cut on Pegasus (12 graphs, n = 40 to 5640) and Zephyr (10, n = 160 to 4800) graphs, and the planted instances on those graphs, whose optimum is known by construction | Max-Cut [`hardware-native`, `planted`](problems/maxcut/README.md) |

If the instance you need is not here (another size, a graph that fits your device), open an issue before you
run: we would rather add instances than lose a result.

### The instances as Hamiltonians

```bash
pip install numpy
python -m qvsc.mis.fetch            # the MIS graphs that QvsC indexes but does not redistribute
python -m qvsc.quantum.export mis --track rydberg-udg --out mis-rydberg.json
python -m qvsc.quantum.export maxcut --track hardware-native --max-variables 156 --out maxcut-hw.json
python -m qvsc.quantum.export ksat --track qaoa-hardware --instances data/ksat --out ksat.json   # after python -m qvsc.ksat.fetch --out data/ksat
```

Each instance is written as the cost function a device minimises: linear, quadratic and higher-order terms
in binary and spin form, the constant, the encoding (MIS: penalty 2 per edge inside the set), the target value
and, for the Rydberg graphs, the atom positions. The spin convention is z = 1 − 2x (z = +1 on |0⟩). The
simulated rows of QvsC use exactly these Hamiltonians, so a hardware run on the same Hamiltonian compares with
them directly.

## What to send

1. **Bit strings.** For every instance and every run, at least the best measured bit string, in the format of
   the track ([CONTRIBUTING.md](CONTRIBUTING.md)). All measured shots are welcome too, because they give the
   sample statistics. A run is one independent execution (one job, or one sampling with its own seed of the
   parameters). The protocol asks for **at least 10 runs per instance**. With fewer, the row is shown with the
   number of runs it has.
2. **Raw and post-processed results as two rows.** Shots as measured make a `quantum` row. Shots after a
   classical step (repair of infeasible samples, local search, decoding) make a `hybrid` row. Send both if you
   have both: the difference is what the device contributed.
3. **The protocol fields** of `[submission.quantum]`: `platform = "hardware"`, the device, shots per run, the
   schedule (circuit depth or annealing time), error mitigation, how the parameters were trained (on the
   instance, transferred, or none), and the classical pre- and post-processing.
4. **Times, separately.** For each run, columns of `results.csv`: wall-clock time without the cloud queue
   (`total_time_s`), device time (`qpu_time_s`), and classical pre- and post-processing if you have them
   (`pre_time_s`, `post_time_s`). The main table uses the
   wall-clock time; device time alone is never used as the time to target.

## Two ways to submit

* **Pull request.** Add one folder under `problems/<track>/submissions/`, as in
  [CONTRIBUTING.md](CONTRIBUTING.md). CI checks every bit string and every field, and the leaderboard updates
  on merge.
* **Issue form "Quantum results"**, for teams that do not want to prepare a folder:
  [open one](https://github.com/qvsc-bench/qvsc/issues/new?template=quantum-results.yml). Give a link to the
  data (Zenodo, GitHub, supplementary material) and the protocol fields. The maintainers import the row as a
  published result, with the source "published samples, rechecked" when the bit strings are available and
  "reported (paper)" otherwise.

There is no embargo: a row enters QvsC when its pull request or issue is public. If you are waiting for your
paper, submit after it appears.

## How your row is shown

* **Main table of each track**: instances at target (best of the runs), mean gap to the target, median time to
  target, runs, budget and source. [METRICS.md](METRICS.md) has the definitions.
* **Robustness table**: the median run and every run, with Wilson intervals.
* **Time breakdown**: device, pre-processing, post-processing and total time.
* **Protocol table**: the fields of `[submission.quantum]`, as you declared them.
* On [the website](https://qvsc-bench.github.io/qvsc/), the best hardware row of each track is highlighted as
  its best quantum or hybrid entry. Simulated rows never are.

## Results that are already in QvsC

QvsC has imported the published quantum and hybrid results on its instances: on MIS, the experiments on
neutral-atom devices, a D-Wave annealer and IBM devices of Ebadi et al. (2022), Rava et al. (2025), Perseguers
et al. (2025), Schuetz et al. (2026), Pelofske et al. (2026) and Angara et al. (2026), and the QOBLIB
submissions; on K-SAT, the QAOA runs
of Pelofske et al. (2023) on IonQ and Quantinuum devices; on Market Split, the QOBLIB submissions run on IBM
devices. Their protocol fields are in each track's `reference/quantum_protocol.toml`, with the page they were
taken from. If you are an author, we welcome corrections, raw shots that the paper did not publish, and new
runs under the protocol.

## Questions

Open an issue (blank, or with the form). The rules behind every field are in
[METRICS.md, The evaluation protocol](METRICS.md#the-evaluation-protocol).
