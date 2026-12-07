#!/usr/bin/env bash
# Build the Market Split baselines into problems/marketsplit/baselines/bin/:
#   sa_qubo         simulated annealing on the QUBO model (QvsC, sa_qubo.cpp)
#   sd2             solvediophant, lattice reduction + enumeration (third_party/solvediophant, needs GMP:
#                   apt install libgmp-dev; the Makefile targets x86-64 with AVX2)
#   markshare_main  Schroeppel-Shamir of Kempke & Koch, CPU-only build (third_party/MarketShareGpu, OpenMP)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
bin="$here/bin"
mkdir -p "$bin"
g++ -O3 -march=native -std=c++17 -o "$bin/sa_qubo" "$here/sa_qubo.cpp"
# solvediophant: upstream Makefile, sd2 target only (the default target also needs ctags and cweave)
tmp="$(mktemp -d)"
cp -r "$root/third_party/solvediophant/." "$tmp/"
mkdir -p "$tmp/bin"
make -C "$tmp" bin/sd2 >/dev/null
cp "$tmp/bin/sd2" "$bin/sd2"
rm -rf "$tmp"
# MarketShareGpu without CUDA: the same compile line as its CMakeLists.txt with USE_CUDA=OFF
g++ -O3 -march=native -std=c++17 -fopenmp -Wall -Wextra \
    -I "$root/third_party/MarketShareGpu/external/argparse/include/argparse" \
    -o "$bin/markshare_main" "$root/third_party/MarketShareGpu/src/main.cpp"
echo "built: $(ls "$bin")"
