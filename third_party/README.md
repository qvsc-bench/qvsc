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
