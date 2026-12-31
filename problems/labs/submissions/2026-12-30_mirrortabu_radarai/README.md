# MirrorTabu v1 on open LABS lengths

RadarAI (yangyuwen-bri) used an AI-generated C++17 search on one Apple M2 CPU thread per run. The [method and executable instructions](code/README.md) include the search constraints and energy accounting.

## Coverage

Before the first benchmark run we selected every odd length from 67 through 127 and seeds 1 through 10. The search visits skew-symmetric sequences. Each returned sequence is scored against the unrestricted target for its length. Several of these targets lie below the optimum possible in our subspace. Runs that stop at such an optimum count as misses.

Of the 62 open lengths, 31 were attempted. At least one run matched the open target on 20 lengths. Of all 310 independent runs, 174 reached their open target and 136 missed it. Of the misses, 110 reached a proven skew optimum above the open target and 26 ran to the search time cap. All 310 returned sequences and measurements are included. No failed run was dropped. We did not attempt even lengths or claim a scaling fit.

## Budget

The wall-clock limit was 90 seconds per run. The runner charges each run the full 0.498663625 seconds taken by the one-time build, plus launch, search, output handling and direct energy verification. Each first-hit time includes all measured overhead, so it is conservative. Total charged time was 4894.390 seconds. Counting the build once, all measured runs took 4740.303 seconds in total, excluding breaks between foreground sessions. The longest charged run was 89.506905 seconds.

Each initial point and each neighbour scored by a tabu step count as one energy evaluation. The evaluation count excludes consistency checks. Empty target-time and target-evaluation fields indicate a miss. Other work ran concurrently on the machine. Times are measured wall-clock observations on this hardware.

The public index used in this experiment had SHA-256 `3dfc5995e037d175ed061754ad4827abfaccc669d748ade0b0162192f1bf3429`.
