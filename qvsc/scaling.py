"""Scaling of the cost to reach the target with the size N of the instances, common to every track.

    from qvsc import scaling
    insts = [scaling.Instance(n=28, runs=(1.2, 3.4, math.inf)), ...]   # one per instance
    sc = scaling.fit(insts, 28, 66)          # exponential base b, power-law degree k, 95% intervals
    pts = scaling.curve(insts)               # median and quartiles of the cost at every N (for plots)

METRICS.md, "Scaling with N", explains everything below in words.

A curve is the median cost to reach the target as a function of N, inside ONE family of instances (N
grows at fixed structure: the LABS lengths, the King's graphs of Ebadi et al., one gadget of the evil
family) and in ONE unit (seconds, energy evaluations, shots). The caller never mixes families or units in
one curve; this module refuses to mix kinds of data.

Cost of an instance, by kind of data
    runs      R independent runs of a solver: median over the runs of the cost to target. A run that did
              not reach the target costs +inf, so the median is +inf when half of the runs or more did not.
    samples   a sampler (a quantum device, a simulated circuit) with `hits` of its `shots` at the target:
              S99 = ln(0.01) / ln(1 - p) shots with p = hits / shots, the shots needed to see the target at
              least once with probability 0.99; 1 when p >= 0.99, +inf when p = 0.
    exact     one deterministic value per instance (an exact probability turned into a cost, a published
              number): the value itself, never resampled.

Points    per N, the median over the instances of that N, with inclusive quartiles (curve()).
Window    the fit takes the N of [lo, hi] in increasing order and closes at the first N that fails
              runs, exact   the median over the instances of that N is finite;
              samples       more than half of the instances of that N have at least MIN_HITS shots at
                            the target (with fewer, the bootstrap keeps drawing zero hits there).
          Skipping such an N and fitting larger, easier ones would bias b downwards, so the window stops
          there and reports it (closed_at). A non-positive cost cannot go on a log scale and is left out.
Fit       least squares of ln C(N) = a + N ln b (exponential, the headline) and of ln C(N) = a' + k ln N
          (power law, a check) on the points of the window; at least MIN_POINTS points.
Interval  two-level percentile bootstrap, BOOT_N resamples, fixed seed (those of qvsc/table.py): inside
          each N the instances are resampled with replacement, then the runs of each instance (runs) or
          its shots (samples: hits redrawn from Binomial(shots, hits / shots), which is what resampling
          the shots gives). Exact costs have no interval. A resample in which the median of some N of the
          window is infinite is discarded and counted (failed); when more than UNSTABLE of the resamples
          fail, the interval is flagged unstable.
Binomial check (samples only, binomial_fit())
          maximum-likelihood logistic fit of the shots at target over every N of [lo, hi] and every
          instance, the instances without any shot at target included: logit p(N) = a - N ln b_bin.
          b_bin is the factor per unit of N by which the odds of a shot at target fall, close to the
          factor of S99 when p is small. Interval: the same two-level bootstrap.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from . import table

BOOT_N = table.BOOT_N
BOOT_SEED = table.BOOT_SEED
MIN_POINTS = 5
MIN_HITS = 5
UNSTABLE = 0.05
LEVEL = 0.95
RUNS, SAMPLES, EXACT = "runs", "samples", "exact"
FLOOR_S = 0.01            # seconds: below this a classical time is start-up and timer resolution, not search
OVERHEAD_FACTOR = 10      # and a fitted time is at least 10 x the row's smallest finite cost (its start-up cost)
_LN_001 = math.log(0.01)


@dataclass(frozen=True)
class Instance:
    """One instance of size n, with exactly one of: runs (cost to target of each run, +inf when the run
    did not reach it), hits + shots (a sampler), value (an exact cost)."""
    n: int
    name: str = ""
    runs: tuple[float, ...] | None = None
    hits: int | None = None
    shots: int | None = None
    value: float | None = None

    @property
    def kind(self) -> str:
        if self.runs is not None:
            return RUNS
        if self.shots is not None:
            return SAMPLES
        if self.value is not None:
            return EXACT
        raise ValueError(f"instance {self.name or self.n}: give runs, hits and shots, or value")


def s99(hits: int, shots: int) -> float:
    """Shots needed to see the target at least once with probability 0.99, from hits out of shots."""
    if not shots or hits <= 0:
        return math.inf
    return s99_p(hits / shots)


def s99_p(p: float) -> float:
    """The same from a probability p of a shot at target (an exact one, from a noiseless simulation)."""
    if p <= 0:
        return math.inf
    return 1.0 if p >= 0.99 else _LN_001 / math.log1p(-p)


def quantile(sorted_values: list[float], q: float) -> float:
    """Inclusive quantile (linear interpolation, as numpy and qvsc/table.py) of sorted values that may
    contain +inf: an interpolation that touches +inf is +inf. q = 0.5 is the usual median."""
    m = len(sorted_values)
    if m == 0:
        return math.inf
    h = (m - 1) * q
    j = int(math.floor(h))
    d = h - j
    a = sorted_values[j]
    if d == 0:
        return a
    b = sorted_values[min(j + 1, m - 1)]
    if math.isinf(a) or math.isinf(b):
        return math.inf
    return a + (b - a) * d


def cost(inst: Instance) -> float:
    """Cost to target of one instance (+inf when it is not reached)."""
    kind = inst.kind
    if kind == RUNS:
        return quantile(sorted(inst.runs), 0.5)
    if kind == SAMPLES:
        return s99(inst.hits or 0, inst.shots)
    return float(inst.value)


def by_size(instances) -> tuple[str, dict[int, list[Instance]]]:
    """The common kind of the instances and the instances grouped by N, in increasing N."""
    instances = list(instances)
    kinds = {i.kind for i in instances}
    if len(kinds) > 1:
        raise ValueError(f"one curve takes one kind of data, got {sorted(kinds)}")
    groups: dict[int, list[Instance]] = {}
    for i in instances:
        groups.setdefault(i.n, []).append(i)
    return (kinds.pop() if kinds else RUNS), dict(sorted(groups.items()))


def _finite(x: float) -> float | None:
    return None if math.isinf(x) else x


def curve(instances) -> list[dict]:
    """Median and quartiles of the cost at every N (None = infinite), for plots and tables."""
    kind, groups = by_size(instances)
    out = []
    for n, group in groups.items():
        c = sorted(cost(i) for i in group)
        out.append(dict(n=n, median=_finite(quantile(c, 0.5)), q1=_finite(quantile(c, 0.25)),
                        q3=_finite(quantile(c, 0.75)), instances=len(group),
                        not_reached=sum(1 for x in c if math.isinf(x)),
                        **({"with_min_hits": sum(1 for i in group if (i.hits or 0) >= MIN_HITS)}
                           if kind == SAMPLES else {})))
    return out


def window(kind: str, groups: dict[int, list[Instance]], lo: int, hi: int) -> tuple[list[tuple[int, float]], int | None]:
    """Points (N, median cost) of the fit window and the N where the window closed (None if it did not)."""
    pts = []
    for n, group in groups.items():
        if not lo <= n <= hi:
            continue
        c = sorted(cost(i) for i in group)
        if kind == SAMPLES:
            ok = 2 * sum(1 for i in group if (i.hits or 0) >= MIN_HITS) > len(group)
        else:
            ok = not math.isinf(quantile(c, 0.5))
        if not ok:
            return pts, n
        m = quantile(c, 0.5)
        if m > 0:
            pts.append((n, m))
    return pts, None


def _slope(xs: list[float], ys: list[float]) -> float:
    mx, my = math.fsum(xs) / len(xs), math.fsum(ys) / len(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    return math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def exp_base(points: list[tuple[int, float]]) -> float:
    """b of the least-squares fit ln C = a + N ln b."""
    return math.exp(_slope([n for n, _ in points], [math.log(c) for _, c in points]))


def exp_intercept(points: list[tuple[int, float]]) -> float:
    """a of the least-squares fit ln C = a + N ln b (to draw the fitted line: C = e^a b^N)."""
    xs, ys = [n for n, _ in points], [math.log(c) for _, c in points]
    return math.fsum(ys) / len(ys) - _slope(xs, ys) * math.fsum(xs) / len(xs)


def power_degree(points: list[tuple[int, float]]) -> float:
    """k of the least-squares fit ln C = a' + k ln N."""
    return _slope([math.log(n) for n, _ in points], [math.log(c) for _, c in points])


def _binomial(rng: random.Random, n: int, p: float) -> int:
    if p <= 0:
        return 0
    if p >= 1:
        return n
    draw = getattr(rng, "binomialvariate", None)          # Python >= 3.12 (CI and the Docker image)
    if draw is not None:
        return draw(n, p)
    if p > 0.5:                                            # Python 3.11: exact waiting-time method
        return n - _binomial(rng, n, 1 - p)
    k, pos, lq = 0, 0, math.log1p(-p)
    while True:
        pos += int(math.log(1.0 - rng.random()) / lq) + 1
        if pos > n:
            return k
        k += 1


def _resampled_cost(rng: random.Random, inst: Instance, kind: str) -> float:
    if kind == RUNS:
        r = inst.runs
        return quantile(sorted(rng.choices(r, k=len(r))), 0.5) if r else math.inf
    if kind == SAMPLES:
        return s99(_binomial(rng, inst.shots, (inst.hits or 0) / inst.shots), inst.shots) if inst.shots else math.inf
    return cost(inst)


def percentile_interval(values: list[float], level: float = LEVEL) -> tuple[float, float] | None:
    """Percentile interval of bootstrap estimates, with the index convention of table.bootstrap_ci."""
    n = len(values)
    if n < 100:
        return None
    v = sorted(values)
    return v[int(math.floor((1 - level) / 2 * n))], v[min(n - 1, int(math.ceil((1 + level) / 2 * n)) - 1)]


def fit(instances, lo: int, hi: int, n_boot: int = BOOT_N, seed: int = BOOT_SEED) -> dict | None:
    """Exponential and power-law fits of the median cost over the window [lo, hi], with 95% intervals.
    None when the window has fewer than MIN_POINTS points."""
    kind, groups = by_size(instances)
    pts, closed_at = window(kind, groups, lo, hi)
    if len(pts) < MIN_POINTS:
        return None
    ns = [n for n, _ in pts]
    per_inst = [len(i.runs) if kind == RUNS else (i.shots if kind == SAMPLES else 1) for n in ns for i in groups[n]]
    out = dict(kind=kind, b=exp_base(pts), a=exp_intercept(pts), k=power_degree(pts), ci=None, k_ci=None, n_min=ns[0], n_max=ns[-1],
               points=len(pts), instances=sum(len(groups[n]) for n in ns), runs=min(per_inst),
               window=f"{lo}-{hi}", closed_at=closed_at, resamples=0, failed=0, unstable=False)
    if kind == EXACT:
        return out
    rng = random.Random(seed)
    bs, ks, failed = [], [], 0
    for _ in range(n_boot):
        bp = []
        for n in ns:
            group = groups[n]
            pick = rng.choices(group, k=len(group)) if len(group) > 1 else group
            m = quantile(sorted(_resampled_cost(rng, i, kind) for i in pick), 0.5)
            if math.isinf(m) or m <= 0:
                break
            bp.append((n, m))
        else:
            bs.append(exp_base(bp))
            ks.append(power_degree(bp))
            continue
        failed += 1
    out.update(ci=percentile_interval(bs), k_ci=percentile_interval(ks), resamples=n_boot, failed=failed,
               unstable=failed > UNSTABLE * n_boot)
    return out


def _logistic(data: list[tuple[int, int, int]]) -> float | None:
    """Slope s of the maximum-likelihood fit logit p = a + s (N - mean N) to (N, hits, shots) rows;
    None when it does not exist (no hits, or every shot a hit)."""
    hits, shots = sum(h for _, h, _ in data), sum(m for _, _, m in data)
    if hits == 0 or hits == shots or len({n for n, _, _ in data}) < 2:
        return None
    n0 = math.fsum(n for n, _, _ in data) / len(data)
    rows = [(n - n0, h, m) for n, h, m in data]

    def loglik(a: float, s: float) -> float:
        tot = 0.0
        for x, h, m in rows:
            eta = a + s * x
            tot += h * eta - m * (max(eta, 0.0) + math.log1p(math.exp(-abs(eta))))
        return tot

    a, s = math.log(hits / (shots - hits)), 0.0
    cur = loglik(a, s)
    for _ in range(100):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, h, m in rows:
            eta = a + s * x
            p = 1 / (1 + math.exp(-eta)) if eta >= 0 else math.exp(eta) / (1 + math.exp(eta))
            r, w = h - m * p, m * p * (1 - p)
            g0 += r
            g1 += r * x
            h00 += w
            h01 += w * x
            h11 += w * x * x
        det = h00 * h11 - h01 * h01
        if det <= 0:
            return None
        da, ds = (h11 * g0 - h01 * g1) / det, (h00 * g1 - h01 * g0) / det
        t = 1.0
        while True:
            new = loglik(a + t * da, s + t * ds)
            if new >= cur - 1e-12:
                break
            t /= 2
            if t < 1e-8:            # no step improves the likelihood: at the maximum
                return s
        a, s, cur = a + t * da, s + t * ds, new
        if abs(t * da) < 1e-10 and abs(t * ds) < 1e-12:
            break
    return s


def binomial_fit(instances, lo: int, hi: int, n_boot: int = BOOT_N, seed: int = BOOT_SEED) -> dict | None:
    """Check for samplers: logistic fit of every shot of every instance with lo <= N <= hi, zeros included.
    b_bin = exp(-slope), the factor per unit of N by which the odds of a shot at target fall."""
    kind, groups = by_size(i for i in instances if lo <= i.n <= hi)
    if kind != SAMPLES:
        raise ValueError("binomial_fit takes samplers (hits and shots)")
    data = [(n, i.hits or 0, i.shots) for n, g in groups.items() for i in g if i.shots]
    s = _logistic(data)
    if s is None:
        return None
    rng = random.Random(seed)
    bs, failed = [], 0
    for _ in range(n_boot):
        d = []
        for n, group in groups.items():
            pick = rng.choices(group, k=len(group)) if len(group) > 1 else group
            d += [(n, _binomial(rng, i.shots, (i.hits or 0) / i.shots), i.shots) for i in pick if i.shots]
        sb = _logistic(d)
        if sb is None:
            failed += 1
        else:
            bs.append(math.exp(-sb))
    ns = list(groups)
    return dict(kind="binomial", b=math.exp(-s), ci=percentile_interval(bs), n_min=ns[0], n_max=ns[-1],
                sizes=len(ns), instances=len(data), window=f"{lo}-{hi}", resamples=n_boot, failed=failed,
                unstable=failed > UNSTABLE * n_boot)


def floor_window(instances, floor: float, lo: int = 0, hi: int = 10 ** 6) -> tuple[int, int] | None:
    """Fit window of a curve in seconds: from the first N after which every median, up to where the window of
    [lo, hi] closes, is at least `floor`, to hi. None if no N qualifies."""
    kind, groups = by_size(instances)
    pts, _ = window(kind, groups, lo, hi)
    start = None
    for n, c in pts:
        if c < floor:
            start = None
        elif start is None:
            start = n
    return (start, hi) if start is not None else None


def overhead(instances) -> float:
    """Smallest finite cost of a row over all its instances: its start-up cost (0 below timer resolution)."""
    costs = [c for i in instances if math.isfinite(c := cost(i))]
    return min(costs) if costs else 0.0


def classical_floor(instances) -> float:
    """The smallest median a classical curve in seconds may fit: FLOOR_S, and OVERHEAD_FACTOR times the
    row's start-up cost, so that the fixed cost is under a tenth of every fitted point."""
    return max(FLOOR_S, OVERHEAD_FACTOR * overhead(instances))
