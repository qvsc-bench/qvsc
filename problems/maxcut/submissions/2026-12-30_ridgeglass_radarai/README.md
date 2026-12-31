# RidgeGlass v1 on hardware-native Max-Cut

RadarAI (yangyuwen-bri) used an AI-generated single-threaded C++17 heuristic on all 51 hardware-native graphs at QvsC commit [4afc5a1](https://github.com/qvsc-bench/qvsc/tree/4afc5a1545e46427789f5f9121ae5371f5159341). The inputs and the unweighted device topologies used for development are credited to [QvsC](https://github.com/qvsc-bench/qvsc/tree/4afc5a1545e46427789f5f9121ae5371f5159341/problems/maxcut/instances) under CC BY 4.0. The development tests used new synthetic edge signs or independent small weighted graphs. The official weighted graphs were fetched after fixing the source, run order, targets and seeds. The solver uses only weighted edges, a numeric stopping target, the seed and a time limit. It never loads reference cuts or a graph generator.

## Results against the frozen index

We matched or exceeded the original targets on 51/51 instances, with 510/510 runs reaching their original target. We improved 6 best-known values. With those targets raised to our best cuts, 458/510 runs would reach their target and 45/51 instances would have at least five successful runs. All 510 runs are included. These are local checks against the pinned index.

| Instance | Original target | Best observed cut | Change | Runs reaching new target |
| --- | ---: | ---: | ---: | ---: |
| zephyr-Z12-pm1-s1 | 7744 | 7750 | +6 | 1/10 |
| zephyr-Z12-pm1-s2 | 7597 | 7608 | +11 | 1/10 |
| pegasus-P16-pm1-s1 | 7808 | 7829 | +21 | 1/10 |
| pegasus-P16-pm1-s2 | 8134 | 8154 | +20 | 1/10 |
| zephyr-Z6-pm1-s2 | 2059 | 2063 | +4 | 3/10 |
| pegasus-P8-pm1-s2 | 1722 | 1725 | +3 | 1/10 |

## Algorithm

One unsigned 64-bit word holds a spin at one vertex for each of 64 simultaneous candidates. These candidates interact and form **one** stochastic run. We use ten separately initialized runs for each instance. Integer-weight edges contribute their absolute weight to a bit-sliced count of violated local preferences. For weighted degree `d` and count `b`, flipping improves the cut by `2b - d`. A precomputed table of 512 random thresholds per degree and temperature approximates single-site heat-bath updates. Thresholds may be reused, so this is an optimization heuristic without a claim of unbiased sampling.

Every fifth cycle starts from independent random candidate words. Other cycles reheat states drawn from an archive, with some lanes restricted to a graph neighborhood or to vertices where a pair of states disagrees. Each cycle ends with twelve low-temperature sweeps. We orient a second state to minimize Hamming distance and traverse the connected components of the disagreement graph. Flipping an entire component changes only its boundary contribution. No edge joins two such components, so their gains add. We keep profitable flips and randomly accept some neutral ones. Archive diversity is enforced up to the global sign symmetry. Every 40 cycles we start a new archive, seeding every fourth one from a longer-lived pool.

The implementation accepts simple normalized graphs of at most 65,535 vertices and weighted degree at most 254. Search is heuristic. No upper bound or optimality certificate is claimed.

## Reproduction

Start at the QvsC repository root with the pinned instance index and the graph files from the commit above. Python 3.11 and Apple clang 21 were used.

```sh
here=problems/maxcut/submissions/2026-12-30_ridgeglass_radarai/code
python3.11 -B "$here/run.py" build ridge-output
python3.11 -B "$here/run.py" run ridge-output
python3.11 -B -m qvsc.maxcut.leaderboard --check
```

The first two commands write a separate local directory. Each run produces a start record, a log containing successive best cuts and full bit strings, a stderr file and a JSON result. A one in position `j - 1` means vertex `j` is listed in the submitted solution. The optional `--seconds N` argument to `run` finishes the current run before the next segment. Repeating the command resumes at the first untouched pair. The final command verifies the submitted files.

The native solver reads a plain-text graph with a header `n m`, followed by one 1-based edge `u v w` per line with `u < v`. Its arguments are the seed, target and remaining seconds. The separate `check.cpp` compares packed updates against scalar updates using identical thresholds.

## Timing

The Apple M2 runs used one search thread, no GPU or QPU, and the same 900-second cap throughout. Each run stops after the first complete cycle at or above the frozen target. Two seconds are reserved for shutdown and validation. Recorded times include process launch, loading and normalizing the graph, the full one-time compilation cost of 2.771277542 seconds charged to each run, search, output handling and verification of the reported improvements. The cost outside the timed C++ search is added to every trajectory timestamp. Archival packaging and subsequent independent checks are separate.
