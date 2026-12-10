"""Import the published noiseless QAOA results for LABS (QOKit, Shaydulin et al. 2024).

    git clone https://github.com/jpmorganchase/QOKit /tmp/QOKit
    python problems/labs/scripts/import_qokit.py --qokit /tmp/QOKit

QOKit (github.com/jpmorganchase/QOKit, Apache-2.0, copyright JP Morgan Chase & Co) publishes, for
LABS, the data of Shaydulin et al., "Evidence of scaling advantage for the quantum approximate
optimization algorithm on a classically intractable problem", Sci. Adv. 10, eadm6761 (2024),
arXiv:2308.02342. Two files are converted here from JSON to CSV, nothing else is changed:

qokit/assets/QAOA_with_fixed_parameters_p_opt.json -> reference/qokit/fixed_parameters.csv.gz
    N = 10..40, p = 1..33 (N = 40 up to p = 22): the fixed parameters (gamma, beta) of the paper, the
    same for every instance of a given (N, p) up to the rescaling the paper describes, and
    p_opt_fixed = "overlap transferred", the probability that one shot of the noiseless QAOA state
    with those parameters is an optimal sequence; p_opt_optimized = "overlap", the same probability
    with parameters optimised for that N (those parameters are not in the file).
qokit/assets/best_LABS_QAOA_parameters_wrt_overlap.json -> reference/qokit/small_n_parameters.csv
    rows with N < 10 only (the fixed-parameter file starts at N = 10): parameters optimised for the
    probability of the optimum ("overlap"), and that probability.

Convention (checked by qvsc/quantum/published.py and tests/test_quantum.py): the phase layer is
exp(-i gamma E / 2) with E = sum_k C_k^2, the mixer exp(-i beta X) on every qubit, beta as in the file
(negative), starting from the uniform superposition.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "problems" / "labs" / "reference" / "qokit"
FIXED = "qokit/assets/QAOA_with_fixed_parameters_p_opt.json"
SMALL = "qokit/assets/best_LABS_QAOA_parameters_wrt_overlap.json"


def floats(xs) -> str:
    return " ".join(repr(float(x)) for x in xs)


def commit(repo: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--qokit", required=True, type=Path, help="a clone of github.com/jpmorganchase/QOKit")
    a = ap.parse_args(argv)
    fixed = json.loads((a.qokit / FIXED).read_text(encoding="utf-8"))
    small = json.loads((a.qokit / SMALL).read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["N", "p", "p_opt_fixed", "p_opt_optimized", "gamma", "beta"])
    rows = sorted(fixed.values(), key=lambda r: (r["N"], r["p"]))
    for r in rows:
        if len(r["gamma"]) != r["p"] or len(r["beta"]) != r["p"]:
            raise SystemExit(f"N = {r['N']}, p = {r['p']}: {len(r['gamma'])} gammas, {len(r['beta'])} betas")
        w.writerow([r["N"], r["p"], r["overlap transferred"], r["overlap"], floats(r["gamma"]), floats(r["beta"])])
    with open(OUT / "fixed_parameters.csv.gz", "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode("utf-8"))

    with open(OUT / "small_n_parameters.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["N", "p", "p_opt_optimized", "gamma", "beta"])
        for r in sorted((r for r in small.values() if r["N"] < 10), key=lambda r: (r["N"], r["p"])):
            w.writerow([r["N"], r["p"], r["overlap"], floats(r["gamma"]), floats(r["beta"])])

    shutil.copyfile(a.qokit / "LICENSE", OUT / "LICENSE")
    (OUT / "SOURCE.txt").write_text(
        f"github.com/jpmorganchase/QOKit, commit {commit(a.qokit)}\n"
        f"{FIXED} -> fixed_parameters.csv.gz\n{SMALL} (N < 10) -> small_n_parameters.csv\n"
        "Converted from JSON to CSV by problems/labs/scripts/import_qokit.py; values unchanged.\n"
        "Copyright : JP Morgan Chase & Co. Licensed under the Apache License 2.0 (LICENSE in this folder).\n",
        encoding="utf-8")
    print(f"wrote {len(rows)} (N, p) rows with fixed parameters and "
          f"{sum(r['N'] < 10 for r in small.values())} rows for N < 10 to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
