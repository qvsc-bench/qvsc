# Reproducing QvsC's own runs

Every baseline in QvsC was run by the maintainers with code that is in this repository: the baselines in
`problems/<track>/baselines/`, the third-party solvers in [`third_party/`](third_party/README.md). Each track
has its own page with the exact commands and budgets:
[MIS](problems/mis/README.md), [Max-Cut](problems/maxcut/REPRODUCE.md), [K-SAT](problems/ksat/REPRODUCE.md),
[LABS](problems/labs/README.md), [Market Split](problems/marketsplit/README.md). This page says how to get the
same software those runs used.

## The container image

From Phase B (December 2026) on, QvsC's runs execute inside one container image:

```bash
docker pull ghcr.io/qvsc-bench/qvsc:main        # or build it: docker build -t qvsc .
docker run --rm -it -v "$PWD:/work" ghcr.io/qvsc-bench/qvsc:main bash
# inside the container, from the repository root:
scripts/build_all.sh                            # compile every baseline and third_party solver
python -m unittest discover -s tests
python -m qvsc.env                              # what this machine and image are
```

What the image fixes:

| Layer | How it is fixed |
|:--|:--|
| Base system | `ubuntu:24.04` by digest (see the `FROM` line of the [`Dockerfile`](Dockerfile)) |
| Compilers and libraries (gcc, cmake, GMP, Python 3.12) | apt packages from the Ubuntu snapshot archive of one date (`UBUNTU_SNAPSHOT`); the image lists them in `/opt/qvsc/apt-packages.txt` |
| Python packages (OR-Tools, PySAT, numpy, pandas, matplotlib, nbconvert) | version and SHA-256 of every package in [`docker/requirements.lock`](docker/requirements.lock), installed with `pip --require-hashes` |

What it does not fix: the processor. Solvers are compiled on the machine that runs them, and some use
`-march=native` (KaMIS, the LABS heuristics, the Market Split baselines), as all earlier runs did. Each run
records its machine in `environment/<job>.json` ([METRICS.md](METRICS.md#machine-and-software-of-each-run)),
so a time can always be traced to the CPU that produced it.

The [`container image`](.github/workflows/docker.yml) workflow builds the image on every change to it,
compiles every solver inside it and runs the unit tests; on `main` and on version tags it publishes the image
with the commit SHA as tag. A release names the digest of its image.

## Runs made before the container

Runs made before Phase B (QvsC v0.1 and v0.2) used the GitHub-hosted runner image of their day and the
compilers listed in each track's README. They are not rerun; the column `cpu` of each `results.csv` gives the
processor of every run.

## Updating the pinned versions

```bash
# Python packages: edit docker/requirements.in, then
uv pip compile docker/requirements.in --generate-hashes --python-version 3.12 \
    --python-platform x86_64-manylinux_2_28 -o docker/requirements.lock
# apt packages: change the default of UBUNTU_SNAPSHOT in the Dockerfile (format YYYYMMDDTHHMMSSZ)
```

A change of either is a new image: runs made with it name the new digest.
