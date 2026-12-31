# MirrorTabu v1

RadarAI (yangyuwen-bri) developed this AI-generated, single-threaded C++17 solver for odd-length LABS. It searches the skew-symmetric subspace and evaluates its outputs against the unrestricted open targets. The only benchmark inputs are the lengths and energy targets in the public index. No known sequences, other entrants' code, hidden inputs, or precomputed starting points are used.

## Search

For a length 2m + 1 write the sequence around its centre, with s[-h] = (−1)^h s[h]. The odd-lag correlations vanish. Global sign reversal and alternating modulation preserve all squared correlations, so s[0] and s[1] can be fixed to +1. The remaining m − 1 variables each flip a reflected pair of signs.

For lag 2k a move at h changes the correlation by −4 s[h] z, where z is the sum of its two neighbours at that lag, ignoring the reflected partner and positions outside the sequence. Thus the change of energy divided by eight is the sum over k of 2z² − s[h] z C[2k]. The implementation accumulates the norm and dot products in contiguous arrays and corrects the partner term for k = h. It checks the final energy from scratch. The test mode independently checks 19,520 changes of random sign vectors against direct correlation.

Each restart runs a short tabu search. Starts are either independent random points or mutations, crossovers and block reversals of good points kept so far. The population admits up to 60 sufficiently separated individuals and is occasionally reset. This belongs to the memetic tabu search family described in the [LABS benchmark notes](../../../README.md). No benchmark results were used to tune the parameters.

## Reproduction

Use Python 3.11 or newer and Apple Clang with C++17 on ARM64. The commands below run from the QvsC repository root. They create a separate directory and leave the submitted measurements unchanged.

```sh
S=problems/labs/submissions/2026-12-30_mirrortabu_radarai
D=$(mktemp -d)
mkdir -p "$D/official/problems/labs/instances" "$D/code"
cp problems/labs/instances/index.csv "$D/official/problems/labs/instances/"
cp "$S/code/run.py" "$S/code/mirror.cpp" "$D/code/"
python3 -B "$D/code/run.py" build
python3 -B "$D/code/run.py" run 30000
```

The argument to `run` bounds the foreground session in seconds, checked between complete trials. Repeating it continues the fixed plan in seed-major order. Individual runs have a 90 s wall-clock limit. The runner refuses to start a second attempt at any trial with a start marker but no completed record. The original search used several foreground segments. No state is shared between trials. Seeds 1 through 10 are combined with 1,000,003 times the length in the C++ random engine. Reaching a target may vary between machines when runs are limited by wall time.

The plan freezes every odd length from 67 through 127. Each run stops at the unrestricted target, at a proven skew-symmetric optimum if this makes the unrestricted target unattainable in the chosen subspace, or at the time cap. The latter two cases count as misses when the achieved energy exceeds the unrestricted target. All attempts are recorded, including every miss.

For conservative timing each run is charged the entire one-time build cost. Launch overhead, output handling and independent energy verification are charged to both total and first-hit times. The search reserves a further 0.5 s inside the limit for that overhead. An evaluation means one full initial energy or one candidate energy in a scored neighbourhood, including tabu candidates. Final consistency checks are outside this count.
