"""Add the results of new runs (same program, same settings) to an existing MIS submission folder.

    python problems/mis/scripts/append_runs.py --into problems/mis/submissions/<folder> \
        --from runs/merged-folder --note "rydberg-udg instances: GitHub Actions run 123, 2026-12-07"

Used when new instances join the benchmark: the reference programs are run on them with exactly the
settings of the original submission (time limit, seed, configuration) and their results are appended,
so that each program keeps one row in the tables. Instances already in the folder are left untouched.
The submission.toml keeps its date and gains a comment line saying which instances were added, when and
where, and its hardware line also names the machine of the added runs.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--into", type=Path, required=True)
    ap.add_argument("--from", dest="src", type=Path, required=True)
    ap.add_argument("--note", required=True)
    a = ap.parse_args(argv)
    old = list(csv.DictReader(open(a.into / "results.csv", encoding="utf-8")))
    fields = list(old[0].keys())
    have = {r["instance"] for r in old}
    new = [r for r in csv.DictReader(open(a.src / "results.csv", encoding="utf-8")) if r["instance"] not in have]
    for r in new:
        sol = a.src / "solutions" / f"{r['instance']}.sol"
        if sol.exists():
            shutil.copy(sol, a.into / "solutions" / sol.name)
    rows = old + [{k: r.get(k, "") for k in fields} for r in new]
    with open(a.into / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    toml = (a.into / "submission.toml").read_text(encoding="utf-8")
    if "cpu" in fields:
        cpus = sorted({r["cpu"] for r in rows if r.get("cpu")})
        if len(cpus) > 1:
            toml = re.sub(r'^hardware = "[^,"]*(,?)', lambda m: f'hardware = "{len(cpus)} CPU models, see column cpu of results.csv{m.group(1)}',
                          toml, count=1, flags=re.M)
    else:
        src_toml = (a.src / "submission.toml").read_text(encoding="utf-8")
        hw = re.search(r'^hardware = "(.*)"$', src_toml, re.M)
        old_hw = re.search(r'^hardware = "(.*)"$', toml, re.M)
        if hw and old_hw and hw.group(1) != old_hw.group(1):
            toml = toml.replace(old_hw.group(0), f'hardware = "{old_hw.group(1)}; added instances: {hw.group(1)}"')
    toml = toml.rstrip("\n") + f"\n# {a.note}\n"
    (a.into / "submission.toml").write_text(toml, encoding="utf-8")
    print(f"{a.into.name}: +{len(new)} instances")
    return 0


if __name__ == "__main__":
    sys.exit(main())
