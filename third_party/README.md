# Third-party code

Code written by others that QvsC needs to reproduce its own results. It is copied here, not linked
as a git submodule, for one reason: the archive that GitHub and Zenodo make of each QvsC release
contains only the files of this repository. A submodule would appear there as an empty folder, and
the release would no longer contain everything needed to rerun the analysis.

Each copy is unmodified except for the files listed as removed, keeps its own licence, and records
the exact upstream commit it was taken from, so that anyone can compare it with the original.

| Folder | Upstream | Commit | Licence | Used by |
|:--|:--|:--|:--|:--|
| [`KaMIS/`](KaMIS) | [KarlsruheMIS/KaMIS](https://github.com/KarlsruheMIS/KaMIS) (v3.2) | [`2e4b386`](https://github.com/KarlsruheMIS/KaMIS/commit/2e4b3861b8063f05e8520434b97ce59e21ca49e7) (30 Sep 2026) | MIT ([`KaMIS/LICENSE`](KaMIS/LICENSE)); bundled argtable3: BSD ([`KaMIS/extern/argtable3-3.0.3/LICENSE`](KaMIS/extern/argtable3-3.0.3/LICENSE)); bundled KaHIP sources: MIT, same authors' group | MIS reference solver: [`problems/mis/kamis/`](../problems/mis/kamis/README.md) |
| [`solvediophant/`](solvediophant) | [alfredwassermann/solvediophant](https://github.com/alfredwassermann/solvediophant) | [`4aee1a0`](https://github.com/alfredwassermann/solvediophant/commit/4aee1a0ad3ec7fb2beef16eeb55463be8d120d74) (27 Feb 2026) | BSD 2-clause ([`solvediophant/LICENSE`](solvediophant/LICENSE)) | Market Split lattice baseline: [`problems/marketsplit/`](../problems/marketsplit/README.md#baselines) |
| [`MarketShareGpu/`](MarketShareGpu) | [NCKempke/MarketShareGpu](https://github.com/NCKempke/MarketShareGpu) | [`d7707fb`](https://github.com/NCKempke/MarketShareGpu/commit/d7707fb24e445462443f8d773ec67b2a0d38e300) (20 Oct 2026) | MIT ([`MarketShareGpu/LICENSE`](MarketShareGpu/LICENSE)); bundled argparse header: MIT ([`MarketShareGpu/external/argparse/LICENSE`](MarketShareGpu/external/argparse/LICENSE)) | Market Split Schroeppel–Shamir baseline (CPU build): [`problems/marketsplit/`](../problems/marketsplit/README.md#baselines) |

## KaMIS

Copied from commit `2e4b3861b8063f05e8520434b97ce59e21ca49e7` with
`git archive 2e4b3861b8063f05e8520434b97ce59e21ca49e7`, then the following were removed because QvsC
does not build or use them:

* `mmwis/`: the weighted solvers MMWIS and struction, which need the KaHIP git submodule; QvsC
  only solves unweighted MIS;
* `docs/` (the user guide PDF) and `img/` (README pictures);
* `.github/`, `.travis.yml`, `.gitmodules`, `.gitignore` (upstream CI and git configuration).

No source file was changed. To check:

```bash
git clone https://github.com/KarlsruheMIS/KaMIS /tmp/KaMIS && git -C /tmp/KaMIS checkout 2e4b386
diff -r /tmp/KaMIS third_party/KaMIS     # lists only the removed files above, plus .git
```

How QvsC builds and runs it: [`problems/mis/kamis/README.md`](../problems/mis/kamis/README.md).
If you use the KaMIS results, cite the KaMIS papers listed there as well as QvsC.

## solvediophant

Copied from commit `4aee1a0ad3ec7fb2beef16eeb55463be8d120d74` with `git archive`, then the following
were removed because QvsC does not build or use them: `Tests/`, `Bench/`, `CWEB/` (literate-programming
sources and documentation), `QOBLIB/` (the author's copy of the QOBLIB instances and run scripts: QvsC
has the instances in `problems/marketsplit/instances/` and reproduces the run options in
`problems/marketsplit/scripts/run_baselines.py`), `bin/` (helper scripts), `dotests`, `profiledmake.sh`,
`TODO.md`, `.gitattributes`. No source file was changed. `problems/marketsplit/baselines/build.sh` runs
the upstream `Makefile` (target `bin/sd2`, needs GMP). If you use these results, cite A. Wassermann,
*Search for combinatorial objects using lattice algorithms – revisited*, IWOCA 2021
(doi:10.1007/978-3-030-79987-8_2), and [arXiv:2508.08702](https://arxiv.org/abs/2508.08702).

## MarketShareGpu

Copied from commit `d7707fb24e445462443f8d773ec67b2a0d38e300` with `git archive`; `.gitignore` and
`.gitmodules` removed. Its git submodule `external/argparse` (p-ranav/argparse, commit `d924b84`) is
replaced by the single header it uses, `external/argparse/include/argparse/argparse.hpp`, with its MIT
licence. No source file was changed. QvsC compiles it without CUDA, with the compile line of its
`CMakeLists.txt` for `USE_CUDA=OFF` (see `problems/marketsplit/baselines/build.sh`). If you use these
results, cite N.-C. Kempke and T. Koch, [arXiv:2507.05045](https://arxiv.org/abs/2507.05045).
