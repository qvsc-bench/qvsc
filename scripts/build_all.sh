#!/usr/bin/env bash
# Compile every QvsC baseline and every solver in third_party/, with the same compiler flags that
# QvsC's published runs used (problems/<track>/README.md and REPRODUCE.md list them per track).
# Meant to run inside the QvsC container (Dockerfile), on the machine that will run the solvers:
# KaMIS, the LABS heuristics and the Market Split baselines use -march=native, so binaries are not
# portable between CPU models and are rebuilt on each machine. Writes build/compilers.txt (compiler
# and flags of each binary), which `python -m qvsc.env` copies into environment.json.
#
#   scripts/build_all.sh            # everything
#   scripts/build_all.sh mis labs   # only some tracks: mis maxcut ksat labs marketsplit
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
tracks=("$@")
[ ${#tracks[@]} -eq 0 ] && tracks=(mis maxcut ksat labs marketsplit)
mkdir -p build
log=build/compilers.txt
: > "$log"
cxx="$(g++ -dumpfullversion)"

compile() {   # compile <output> <flags...> <source>
    local out="$1"; shift
    g++ "$@" -o "$out"
    echo "$out: g++ $cxx $*" >> "$log"
}

for t in "${tracks[@]}"; do
    case "$t" in
        mis)
            compile problems/mis/baselines/arw_ils -O2 -std=c++17 problems/mis/baselines/arw_ils.cpp
            problems/mis/kamis/build.sh
            echo "problems/mis/kamis/bin/*: KaMIS CMake Release (-O3 -march=native), g++ $cxx" >> "$log" ;;
        maxcut)
            compile problems/maxcut/baselines/maxcut_heur -O3 -std=c++17 problems/maxcut/baselines/maxcut_heur.cpp ;;
        ksat)
            compile problems/ksat/baselines/exhaustive -O3 -std=c++17 problems/ksat/baselines/exhaustive.cpp ;;
        labs)
            compile problems/labs/baselines/labs_heur -O3 -march=native -std=c++17 problems/labs/baselines/labs_heur.cpp ;;
        marketsplit)
            problems/marketsplit/baselines/build.sh
            echo "problems/marketsplit/baselines/bin/*: problems/marketsplit/baselines/build.sh (sa_qubo, markshare_main: -O3 -march=native; sd2: upstream Makefile, -O3 -march=skylake -mavx2), g++ $cxx" >> "$log" ;;
        *) echo "unknown track: $t (mis maxcut ksat labs marketsplit)" >&2; exit 2 ;;
    esac
done
echo "built tracks: ${tracks[*]}; compiler log: $log"
