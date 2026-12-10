"""Hardware runs of Pelofske et al. (2023) and the noiseless simulation of the same circuits.

    python problems/ksat/scripts/import_pelofske_ideal.py --pelofske-dataset <unzipped Zenodo 8201693>/dataset

Writes two files next to devices.csv.gz (problems/ksat/scripts/import_extra.py):

problems/ksat/reference/pelofske2023/runs.csv.gz
    one row per published hardware file (device, instance, depth p): shots, mean approximation ratio
    (mean satisfied clauses / maximum satisfiable clauses, recomputed here from the measured bit
    strings) and shots that reached the optimum. Every number is recomputed from the published shots.
problems/ksat/reference/pelofske2023/ideal.csv
    one row per (instance, p) with published angles: the noiseless approximation ratio published by the
    authors (problems.md, "scores"), the same ratio recomputed by QvsC by exact state-vector simulation of
    the published angles (qvsc.quantum), and the probability that one noiseless shot is optimal, which
    the authors do not publish. Convention: exp(-i gamma C) with C = satisfied clauses, then
    exp(-i beta X); angles = [beta_1..beta_p, gamma_1..gamma_p] (qvsc/quantum/published.py).

For n = 21 and 22 (p = 1-4) the published ratios differ from the simulation by 4e-4 to 9e-3 although
the formulas and their optima match: both columns are kept, and the leaderboard says so.

Needs numpy (pip install numpy, or the container image). Runs in about a minute on one core.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from qvsc.ksat.registry import REFERENCE_DIR  # noqa: E402
from qvsc.ksat.sources import parse_pelofske_problems, pelofske_samples  # noqa: E402
from qvsc.ksat.verify import unsat_clauses  # noqa: E402
from qvsc.quantum.published import check_pelofske  # noqa: E402

OUT = REFERENCE_DIR / "pelofske2023"


def gz_write(path: Path, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    with open(path, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode("utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pelofske-dataset", required=True, type=Path, help="the dataset/ folder of Zenodo 8201693")
    a = ap.parse_args(argv)
    probs = parse_pelofske_problems((a.pelofske_dataset / "problems.md").read_text(encoding="utf-8"))

    runs = []
    for dev, p, n, label, samples in pelofske_samples(a.pelofske_dataset):
        d = probs[n]
        f, m, best = d["cnf"], d["cnf"].m, d["max_obj"]
        shots = sat_sum = opt = 0
        for b, c in sorted(samples.items()):
            if len(b) != n or set(b) - {"0", "1"}:
                raise SystemExit(f"{dev} p={p} n={n}: bad bit string {b!r}")
            sat = m - unsat_clauses(f, [ch == "1" for ch in b])
            shots += c
            sat_sum += c * sat
            opt += c if sat == best else 0
        runs.append((dev, f"pelofske_k3_n{n}", n, p, label or "", shots, f"{sat_sum / (shots * best):.6f}", opt))
    runs.sort(key=lambda r: (r[0], r[2], r[3], r[4]))
    gz_write(OUT / "runs.csv.gz", ["device", "name", "n", "p", "shots_label", "shots", "mean_ratio", "optimal_shots"],
             runs)

    rows = check_pelofske(probs)
    with open(OUT / "ideal.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["name", "n", "p", "ratio_published", "ratio_qvsc", "p_optimal_qvsc"])
        for n, p, pub, ratio, popt, _ok in rows:
            w.writerow([f"pelofske_k3_n{n}", n, p, f"{pub:.4f}", f"{ratio:.6f}", f"{popt:.6g}"])
    off = [(n, p) for n, p, *_r, ok in rows if not ok]
    print(f"runs.csv.gz: {len(runs)} hardware files; ideal.csv: {len(rows)} (instance, p) pairs, "
          f"{len(off)} where the published ratio differs from the simulation by more than 5e-5: {off}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
