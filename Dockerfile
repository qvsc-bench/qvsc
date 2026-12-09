# QvsC container image: the fixed toolchain in which QvsC's own runs are made (from Phase B on).
#
#   docker build -t qvsc .                          # or: docker pull ghcr.io/qvsc-bench/qvsc:<tag>
#   docker run --rm -it -v "$PWD:/work" qvsc bash
#   (inside) scripts/build_all.sh && python -m unittest discover -s tests
#
# What is fixed, and how:
#   * the base image, by digest (Ubuntu 24.04 "noble");
#   * every apt package, by installing from the Ubuntu snapshot archive of one date (UBUNTU_SNAPSHOT):
#     rebuilding the image later installs exactly the same package versions;
#   * every Python package, by version and hash (docker/requirements.lock, pip --require-hashes).
# What is not fixed: the CPU. The solvers are compiled inside the container on the machine that runs
# them (scripts/build_all.sh; KaMIS and some baselines use -march=native, as in every earlier QvsC run),
# and each job records its machine with `python -m qvsc.env` (environment.json). REPRODUCE.md explains.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ARG UBUNTU_SNAPSHOT=20261208T000000Z
ENV DEBIAN_FRONTEND=noninteractive \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    QVSC_UBUNTU_SNAPSHOT=${UBUNTU_SNAPSHOT}

# apt from the snapshot of UBUNTU_SNAPSHOT (Ubuntu's snapshot service, https://snapshot.ubuntu.com,
# read by apt's own --snapshot option). The service is https-only, so ca-certificates comes first from
# the ordinary archive: it is the one package whose version is not fixed by the snapshot date.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && apt-get update --snapshot "${UBUNTU_SNAPSHOT}" \
 && apt-get install -y --no-install-recommends --snapshot "${UBUNTU_SNAPSHOT}" \
        build-essential cmake git curl unzip xz-utils \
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
RUN { echo "ubuntu_snapshot=${UBUNTU_SNAPSHOT}"; \
      echo "gcc=$(gcc -dumpfullversion)"; \
      echo "cmake=$(cmake --version | head -1 | awk '{print $3}')"; \
      echo "python=$(python --version | awk '{print $2}')"; } > /opt/qvsc/image.txt \
 && pip freeze > /opt/qvsc/pip-freeze.txt \
 && mv /opt/apt-packages.txt /opt/qvsc/apt-packages.txt

WORKDIR /work
CMD ["bash"]
