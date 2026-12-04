# How QvsC presents results

Every track of every problem (MIS, Max-Cut, K-SAT, LABS, Market Split) opens with the **same main table**: same
columns, same definitions, same order. What makes sense for one problem only is shown **below** the
main table, in a table titled "Specific to ...". The code is in [`qvsc/table.py`](qvsc/table.py) and is
shared by the four leaderboards (`LEADERBOARD.md` of each problem, the web page, `docs/data/*.json`).

## The target of an instance

Each instance has a **target**, the value a method is asked to reach. How it is set depends on the
problem, and each problem's README explains it in detail:

| Problem | Target | Direction |
|:--|:--|:--|
| MIS | best-known independent-set size (proven optimal for most instances) | maximise |
| Max-Cut | larger of the best cut verified in QvsC and the best value in the literature; for planted instances, the optimum known by construction | maximise |
| K-SAT | proven optimum (unsatisfied clauses) if known; otherwise 0 unsatisfied clauses, on the instances known to be satisfiable | minimise |
| LABS | best-known energy (proven optimal for N ≤ 66, and for skew-symmetric N ≤ 119) | minimise |
| Market Split | A x = b exactly (every instance is feasible), i.e. residual Σ\|b − A x\| = 0 | minimise the residual |

The target is the best value *known*, not always the proven optimum, and it moves when a submission
finds a better solution. On K-SAT an instance that nobody has satisfied (and whose optimum is not
proven) has no known target: it may be unsatisfiable.

## The main table

| Column | Meaning |
|:--|:--|
| **Method**, **Paradigm** | as declared in `submission.toml` (paradigm: classical, quantum or hybrid) |
| **Source** | `verified`: QvsC recomputed every value from the submitted solutions. Rows imported from a paper say how, for example `reported (paper)` (no solutions published, values taken as published) or `published samples, rechecked` |
| **At target** | X / Y: X instances where the solution reaches the target, out of the Y instances of the track that have a known target (for MIS, Max-Cut and LABS, Y is the number of instances of the track) |
| **Attempted** | instances with a solution from this method / instances of the track |
| **Mean gap** | mean, over the attempted instances with a known target, of \|value − target\| / scale, in % |
| **Median time to target (s)** | median, over the instances at target, of the time at which the run first reached the target |
| **Budget** | time limit per instance, or the budget stated by the authors (steps, iterations, shots) |
| **Hardware** | as declared by the submitter |

Rows are ranked by instances at target, then mean gap, then median time to target.

### The mean gap

The gap of one instance is the distance between the value found and the target, divided by a scale:

| Problem | Gap of an instance | Scale |
|:--|:--|:--|
| MIS | (target − size) / target | target |
| Max-Cut | (target − cut) / target | target |
| LABS | (E − E_target) / E_target | target |
| Market Split | Σ_i \|b_i − (Ax)_i\| / Σ_i b_i | Σ_i b_i (the target residual is 0, so it cannot be the scale) |
| K-SAT | (unsatisfied clauses − target) / M | number of clauses M (the target is usually 0, so it cannot be the scale) |

So the gap is never negative, it is 0 exactly at the target, and **lower is better** whether the
problem is a maximisation or a minimisation. A mean gap of 0% means the method reached the target on
every instance it attempted.

Examples. MIS: target 50, a set of size 49: gap 2%. Max-Cut: target 2,408 on G39, a cut of 2,390:
gap 0.75% (Max-Cut papers often quote the ratio cut / target = 99.25%; mean gap = 100% − mean ratio).
LABS: target energy 100, a sequence with energy 108: gap 8%. K-SAT: 3 clauses left unsatisfied out of
M = 1,000 on a satisfiable formula: gap 0.3%.

Two caveats:

1. **Gaps of different problems are not comparable.** 1% of a cut and 1% of an energy are different
   things: compare gaps only within one table.
2. **Read it together with "At target" and "Attempted".** The mean is over the instances a method
   attempted, which are not the same for every method: a method that only attempts the easy
   instances can have a small gap.

### The median time to target

For each instance at target, the time at which the run first reached it; then the median over those
instances. Times are **reported by the submitter**, not measured by QvsC, and the hardware differs
between rows. The median is taken over the instances each method reaches, which differ between
methods: compare times only together with "At target". `< 0.001` means a median of 0, below the
resolution of the submitted times (QvsC baselines round times to 0.1 ms or 1 ms). `–` means no time
was submitted. Where the times come from:

| Problem | Source of the time to target |
|:--|:--|
| MIS | `time_to_best_s` of `results.csv`, when the final solution is the one at target |
| Max-Cut | first point at or above the target in `trajectories/<instance>.traj`, else `time_to_best_s` |
| K-SAT | run time to the first satisfying (or optimal) assignment, as reported |
| LABS | median over the independent runs of `results.csv`, when at least half of them reached the target |
| Market Split | time to the first x with A x = b, as reported (`results.csv`, or the QOBLIB summary files) |

QvsC does not use a looser threshold such as "time to 99% of the target": on these instances it does
not discriminate between methods (on Max-Cut simulated annealing reaches 99% of the target on 368 of
401 instances in about 0.01 s).

## What is specific to each problem

Shown below the main table of each track:

| Problem | Specific tables |
|:--|:--|
| MIS | how many targets of the track are proven optima; the sources of the proofs |
| Max-Cut | none: the mean gap already contains the usual cut / target ratio |
| K-SAT | the metrics of the RandCSPBench paper: score S (solved / known satisfiable among the attempted instances), residual energy (unsatisfied clauses / M on the instances *not* solved), score S by N; the shots of the QAOA hardware runs |
| LABS | merit ratio F / F_best; scaling exponent b of the time to solution (fit TTS ∝ b^N) |
| Market Split | instances at target per range of m; for the misses, violated rows and Σ r² (the QUBO objective); runs with A x = b out of all runs; QPU time |
