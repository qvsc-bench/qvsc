#!/usr/bin/env bash
# Build the three KaMIS programs QvsC uses from the copy in third_party/KaMIS.
#   problems/mis/kamis/build.sh            -> problems/mis/kamis/bin/{redumis,online_mis,branch_reduce}
# Needs cmake >= 3.10, a C++11 compiler and (optionally) OpenMP. KaMIS compiles with -march=native,
# so binaries built on one machine may not run on an older CPU: rebuild on each machine.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
SRC="$ROOT/third_party/KaMIS"
BUILD="$ROOT/problems/mis/kamis/build"
BIN="$ROOT/problems/mis/kamis/bin"
cmake -S "$SRC" -B "$BUILD" -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD" --parallel "$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)" \
      --target redumis online_mis branch_reduce
mkdir -p "$BIN"
cp "$BUILD/redumis" "$BUILD/online_mis" "$BIN/"
cp "$BUILD/wmis/branch_reduce" "$BIN/branch_reduce"
echo "built: $(ls "$BIN" | tr '\n' ' ')"
