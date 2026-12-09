# QvsC container image: the fixed toolchain in which QvsC's own runs are made (from Phase B on).
#
#   docker build -t qvsc .                          # or: docker pull ghcr.io/qvsc-bench/qvsc:<tag>
#   docker run --rm -it -v "$PWD:/work" qvsc bash
#   (inside) scripts/build_all.sh && python -m unittest discover -s tests
#
# What is fixed, and how:
#   * the base image, by digest (Ubuntu 24.04 "noble");
#   * every Python package, by version and hash (docker/requirements.lock, pip --require-hashes);
#   * the apt packages (compilers, cmake, GMP, Python) are the noble versions of the day the image is
#     built; /opt/qvsc/apt-packages.txt lists every installed version. The reproducible object is the
#     published image, named by digest (ghcr.io/qvsc-bench/qvsc@sha256:...): pulling it gives exactly
#     these packages, while rebuilding this file later may pick up newer noble updates.
#     (Ubuntu's snapshot archive would pin them by date, but on 09/12/2026 it failed the CI build with
#     repeated 502/503 errors after 33 minutes at 60 kB/s, so it is not used.)
# What is not fixed: the CPU. The image contains no compiled solver: scripts/build_all.sh compiles them
# inside the container on the machine that runs them (KaMIS, the LABS heuristics and two Market Split
# baselines use -march=native, solvediophant -march=skylake), and each job records its machine with
# `python -m qvsc.env` (environment.json). REPRODUCE.md explains.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

LABEL org.opencontainers.image.source=https://github.com/qvsc-bench/qvsc \
      org.opencontainers.image.description="QvsC: pinned toolchain for the benchmark's own runs" \
      org.opencontainers.image.licenses=MIT

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get -o Acquire::Retries=5 update \
 && apt-get install -y --no-install-recommends \
        ca-certificates build-essential cmake git curl unzip xz-utils \
        libgmp-dev \
        python3 python3-venv python3-dev \
 && dpkg-query -W -f '${Package}=${Version}\n' > /opt/apt-packages.txt \
 && rm -rf /var/lib/apt/lists/*

# Python packages, versions and hashes pinned
COPY docker/requirements.lock /opt/qvsc/requirements.lock
RUN python3 -m venv /opt/qvsc/venv \
 && /opt/qvsc/venv/bin/pip install --no-cache-dir --require-hashes -r /opt/qvsc/requirements.lock
ENV PATH=/opt/qvsc/venv/bin:$PATH

# The image records its own description; qvsc.env copies it into every environment.json.
RUN { echo "built=$(date -u +%Y-%m-%dT%H:%M:%SZ)"; \
      echo "gcc=$(gcc -dumpfullversion)"; \
      echo "cmake=$(cmake --version | head -1 | awk '{print $3}')"; \
      echo "python=$(python --version | awk '{print $2}')"; } > /opt/qvsc/image.txt \
 && pip freeze > /opt/qvsc/pip-freeze.txt \
 && mv /opt/apt-packages.txt /opt/qvsc/apt-packages.txt

# The repository is mounted from the host (another uid): let git read it, so that environment.json
# records the commit.
RUN git config --system --add safe.directory '*'

WORKDIR /work
CMD ["bash"]
