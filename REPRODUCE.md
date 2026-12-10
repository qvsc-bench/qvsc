# Reproducing QvsC's own runs

Every baseline in QvsC was run by the maintainers with code that is in this repository: the baselines in
`problems/<track>/baselines/`, the third-party solvers in [`third_party/`](third_party/README.md). Each track
has its own page with the exact commands and budgets:
[MIS](problems/mis/README.md), [Max-Cut](problems/maxcut/REPRODUCE.md), [K-SAT](problems/ksat/REPRODUCE.md),
[LABS](problems/labs/README.md), [Market Split](problems/marketsplit/README.md). This page says how to get the
same software those runs used.

## The container image

Since Phase B (December 2026), one container image fixes the software for rerunning QvsC's baselines, and new
runs of QvsC's compiled baselines are to execute inside it:

```bash
docker pull ghcr.io/qvsc-bench/qvsc:main        # or build it: docker build -t qvsc .
docker run --rm -it -v "$PWD:/work" -e QVSC_IMAGE=ghcr.io/qvsc-bench/qvsc:main ghcr.io/qvsc-bench/qvsc:main bash
# inside the container, from the repository root:
scripts/build_all.sh                            # compile every baseline and third_party solver
python -m unittest discover -s tests
python -m qvsc.env                              # what this machine and image are
```

What the image fixes:

| Layer | How it is fixed |
|:--|:--|
| Base system | `ubuntu:24.04` by digest (see the `FROM` line of the [`Dockerfile`](Dockerfile)) |
| Compilers and libraries (gcc, cmake, GMP, Python 3.12) | the Ubuntu 24.04 versions of the day the image was built, listed in `/opt/qvsc/apt-packages.txt`. They are fixed by the published image: pulling it by digest gives exactly these versions, while rebuilding the Dockerfile later may pick up newer Ubuntu updates |
| Python packages (OR-Tools, numpy, pandas, matplotlib, nbconvert, ipykernel) | version and SHA-256 of every package in [`docker/requirements.lock`](docker/requirements.lock), installed with `pip --require-hashes` |

What it does not fix: the processor. The image contains no compiled solver: `scripts/build_all.sh` compiles
them on the machine that runs them, with the flags of the earlier runs. Some of those flags depend on the CPU:
KaMIS, the LABS heuristics, `sa_qubo` and `markshare_main` use `-march=native`, solvediophant `-march=skylake`;
the MIS ARW, Max-Cut and K-SAT baselines use none. Each run from Phase B on records its machine in
`environment/<job>.json` ([METRICS.md](METRICS.md#machine-and-software-of-each-run)).

Git inside the container: the image marks every directory as safe for git, so that `python -m qvsc.env`
can record the commit of a repository mounted from the host.

The [`container image`](.github/workflows/docker.yml) workflow builds the image when the Dockerfile, the lock,
`scripts/build_all.sh` or `qvsc/env.py` change, compiles every solver inside it and runs the unit tests; on
`main` and on version tags it also publishes the image, tagged with the commit SHA, and prints its digest in
the run summary. The first publication creates the package as private: a maintainer makes it public once in
the package settings on GitHub, after which `docker pull` works for anyone.

**Which published runs used it: none so far.** The image was published on 10 December 2026, after the last
campaign of compiled baselines. The only QvsC campaign since then, the noiseless QAOA simulations of Phase C
([`quantum-sim.yml`](.github/workflows/quantum-sim.yml), Actions run 48553127780), needs no compiled solver and
ran on GitHub-hosted runners outside the image, with Python 3.12 and numpy 2.5.5 (the version of the lock); its
machines are recorded by `python -m qvsc.env` in `raw/48553127780/env-*.json` on the branch
`quantum-sim-results`, and the CPU of each row is in its `submission.toml`.

## Runs made before the container

Runs made before Phase B (those of QvsC v0.1 and v0.2, and the extra seeds of Phase A, Actions run 48273037539)
ran either on GitHub-hosted runners or on the maintainers'
development machine (for example the Max-Cut CP-SAT, exhaustive and greedy runs, and seed 1 of SA, tabu and
Burer-Monteiro), with the compile commands listed in each track's README. They are not rerun. Their processor
is in `submission.toml` (`hardware` and `[submission.environment] cpu`) and, where present, in the column
`cpu` of `results.csv`; not every `results.csv` has that column.

## Updating the pinned versions

```bash
# Python packages: edit docker/requirements.in, then
uv pip compile docker/requirements.in --generate-hashes --python-version 3.12 \
    --python-platform x86_64-manylinux_2_28 -o docker/requirements.lock
# apt packages: rebuilding the image takes the Ubuntu 24.04 updates of that day
```

Every rebuild is a new image with a new digest: runs made with it name that digest. Ubuntu's snapshot archive
(snapshot.ubuntu.com) would pin the apt packages by date too, but it failed the CI build on 2026-12-09 (repeated
502/503 errors), so it is not used.
