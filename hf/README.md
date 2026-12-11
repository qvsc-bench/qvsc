---
pretty_name: "QvsC: Quantum vs Classical Optimization Benchmark"
license: other
license_name: qvsc-mixed
license_link: https://huggingface.co/datasets/qvsc-bench/qvsc/blob/main/LICENSES.md
language:
  - en
tags:
  - benchmark
  - combinatorial-optimization
  - quantum-computing
  - maximum-independent-set
  - max-cut
  - k-sat
  - labs
  - market-split
  - qaoa
  - quantum-annealing
  - qubo
size_categories:
  - 10K<n<100K
configs:
  - config_name: mis
    default: true
    data_files:
      - split: test
        path: mis/instances/index.csv
  - config_name: maxcut
    data_files:
      - split: test
        path: maxcut/instances/index.csv
  - config_name: ksat
    data_files:
      - split: test
        path: ksat/instances/index.csv.gz
  - config_name: labs
    data_files:
      - split: test
        path: labs/instances/index.csv
  - config_name: marketsplit
    data_files:
      - split: test
        path: marketsplit/instances/index.csv
  - config_name: mis-results
    data_files:
      - split: test
        path: mis/results.csv
  - config_name: maxcut-results
    data_files:
      - split: test
        path: maxcut/results.csv
  - config_name: ksat-results
    data_files:
      - split: test
        path: ksat/results.csv
  - config_name: labs-results
    data_files:
      - split: test
        path: labs/results.csv
  - config_name: marketsplit-results
    data_files:
      - split: test
        path: marketsplit/results.csv
---

# QvsC: Quantum vs Classical Optimization Benchmark

An open, verifiable benchmark where quantum, hybrid and classical solvers compete on the same
combinatorial optimization instances. This dataset is a **read-only copy** of
[github.com/qvsc-bench/qvsc](https://github.com/qvsc-bench/qvsc) (built from commit
[`$commit`](https://github.com/qvsc-bench/qvsc/tree/$commit)), rebuilt
automatically after every change to its `main` branch. Code, documentation, the solution checkers and
the submission process are on GitHub; the leaderboard is at
[qvsc-bench.github.io/qvsc](https://qvsc-bench.github.io/qvsc/).

DOI to cite QvsC: [10.5281/zenodo.24590732](https://doi.org/10.5281/zenodo.24590732) (all versions, resolves to the latest release; the DOI of each release is on its Zenodo page).

## What is here

| Problem | Instances | Instance files in this dataset | Submissions (result rows) |
|:--|--:|:--|--:|
| Maximum Independent Set (`mis`) | $mis_instances | yes: every graph | $mis_submissions ($mis_results) |
| Max-Cut (`maxcut`) | $maxcut_instances | yes: every graph | $maxcut_submissions ($maxcut_results) |
| K-SAT (`ksat`) | $ksat_instances | **no**: index and reference results only (see below) | $ksat_submissions ($ksat_results) |
| LABS (`labs`) | $labs_instances | none needed: an instance is a sequence length N | $labs_submissions ($labs_results) |
| Market Split (`marketsplit`) | $marketsplit_instances | yes: every A, b (QOBLIB and hidden) | $marketsplit_submissions ($marketsplit_results) |

The dataset viewer shows one table per problem (the instance index) and one per problem with the
results of every submission (`*-results`). The files themselves are organised as on GitHub, without
the `problems/` prefix:

```
mis/instances/index.csv            instance index: size, best known value, status, bound, origin, licence, hash
mis/instances/<family>/<name>.gph.gz
mis/submissions/<submission>/      submission.toml, results.csv, solutions/<name>.sol
mis/results.csv                    all results.csv concatenated, with submission, method, paradigm, platform, date
maxcut/instances/index.csv         (+ references.csv, planted.csv, topologies/)
maxcut/instances/<family>/<name>.mc.gz
maxcut/submissions/ ...            maxcut/results.csv
ksat/instances/index.csv.gz        index of the instances, with the hash of each formula
ksat/reference/                    per-instance results of RandCSPBench and of Pelofske et al. (2023)
ksat/submissions/ ...              ksat/results.csv
labs/instances/index.csv           one row per length N (+ references.csv: a sequence for each reference energy)
labs/reference/                    the published tables the reference sequences were read from
labs/submissions/ ...              labs/results.csv
marketsplit/instances/index.csv    one row per instance (+ hidden.csv: SHA-256 of each hidden planted solution)
marketsplit/instances/<family>/<name>.dat.gz
marketsplit/reference/qoblib/      QOBLIB submissions: meta.toml, results.csv.gz (with the published solutions)
marketsplit/submissions/ ...       marketsplit/results.csv
leaderboard/<problem>.json         the data behind the web leaderboard
```

Each `instances/SOURCES.md` documents where every family comes from, what was done to it, its
licence and the meaning of every column of the index. Please read it before using a family.

### What is not here

* **K-SAT formulas.** QvsC does not redistribute them. The 88,200 RandCSPBench formulas are in
  `kSAT.zip` of [CarloLucibello/CSPBenchmarks](https://huggingface.co/datasets/CarloLucibello/CSPBenchmarks)
  (the `path` column gives the file inside the archive); the 17 instances of Pelofske et al. are in
  [Zenodo 10.5281/zenodo.8201693](https://doi.org/10.5281/zenodo.8201693); the 1,000 SATLIB
  `uf20-91` formulas are on the [SATLIB site](https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html).
  `python -m qvsc.ksat.fetch` (from the GitHub repository) downloads them from these sources and
  checks each formula against the `cnf_sha256` column.
* **The planted solutions of the 72 hidden Market Split instances**, for the same reason: only their
  SHA-256 is published, in `marketsplit/instances/hidden.csv`.
* **The planted Max-Cut solutions and the secret they are generated from.** The 28 planted graphs are
  here, with their optimum value. The hidden optimal cut of each one is not published: `planted.csv`
  holds only its SHA-256, so that it can be revealed later and checked against a value fixed in
  advance. The script that builds this dataset refuses to export any file with one of those hashes.
* Code (solvers, checkers, generators, scripts): on GitHub, MIT licence.

## Usage

Download everything (about $size_mb MB):

```python
from huggingface_hub import snapshot_download
path = snapshot_download("qvsc-bench/qvsc", repo_type="dataset")
```

or only one problem, e.g. `allow_patterns="maxcut/*"`. Index tables with 🤗 Datasets:

```python
from datasets import load_dataset
mis = load_dataset("qvsc-bench/qvsc", "mis", split="test")          # one row per graph
sa = load_dataset("qvsc-bench/qvsc", "maxcut-results", split="test")
```

Formats (details in each `SOURCES.md` and problem README on GitHub):

* **MIS graphs** (`.gph.gz`): gzip DIMACS, `c` comment lines, `p edge n m`, then one edge `e u v` per
  line, 1-based.
* **Max-Cut graphs** (`.mc.gz`): rudy / G-set format, `n m` then `u v w` per edge, 1-based, integer
  weights, `#` comment lines on top.
* **Solutions** (`.sol`, `#` comment lines allowed): for MIS, the vertices of the independent set; for
  Max-Cut, the vertices on one side of the cut (both 1-based, one per line); for LABS, the sequence as
  `+`/`-` characters. K-SAT submissions put all their assignments in one `solutions.txt.gz`
  (instance name, then the bit string).

The column `split` is called `test` because the instances are meant for evaluation, not training.

## How to read the numbers

* `best_known` in an index is backed by a solution file in this dataset, recomputed by the checker
  on GitHub. Values taken from the literature are kept apart (`reference_value` in Max-Cut,
  `references.csv` in LABS) and are not trusted until a solution reaches them.
* `status = optimal` means the best known value meets a proven bound (exact solver, exhaustive search,
  a published proof, or the planted construction), as explained in each `SOURCES.md`.
* Running times cannot be checked the same way: QvsC measures those of its own runs, the other
  submitters declare theirs; `submission.toml` gives the hardware and time budget of each submission.
* The K-SAT reference results (`ksat/reference/randcspbench`) are those published by the authors of
  RandCSPBench: their assignments were not published, so these rows are reported, not verified.

## Contributing

Results are submitted through pull requests on GitHub, not here: see
[CONTRIBUTING.md](https://github.com/qvsc-bench/qvsc/blob/main/CONTRIBUTING.md). A merged submission
appears in this dataset automatically.

## Licences

The QvsC code, the indexes and the instances generated by QvsC are released by QvsC (MIT for code,
CC-BY-4.0 for the generated Max-Cut instances). Instances and results taken from third parties keep
their original terms. The `license` column of the MIS and Max-Cut indexes gives the terms of each
graph; [LICENSES.md](LICENSES.md) summarises them by family.

## Citation

If you use this dataset, cite QvsC and the original source of every instance family you use (listed
in `instances/SOURCES.md` and in `CITATION.cff`):

```bibtex
@software{qvsc,
  author    = {Marino, Raffaele},
  title     = {{QvsC: Quantum vs Classical Optimization Benchmark}},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24590732},
  url       = {https://github.com/qvsc-bench/qvsc}
}
```
