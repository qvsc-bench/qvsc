"""Build problems/labs/instances/{references.csv,index.csv} from the literature.

    python problems/labs/scripts/build_references.py

Sources (every sequence is decoded and its energy recomputed; a mismatch with the published
energy aborts the build):
  1. Packebusch & Mertens 2016, Tables 1-3 (transcribed in ../reference/packebusch-mertens-2016.txt):
     all optimal sequences for N <= 66, optimal skew-symmetric sequences for odd N <= 119.
  2. Zhang, Shen, Kumar, Pistoia 2025, Table II (../reference/zhang-2025.txt): new records for
     N = 92..118.
  3. The list of merit factor records compiled by J. Knauer (2004), as archived by Boskovic,
     Brglez and Brest in github.com/borkob/git_labs (results-2016), and their skew-symmetric
     records (results-2018). Downloaded at a pinned commit, not copied into this repository.
"""

from __future__ import annotations

import csv
import html
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from qvsc.labs.registry import INDEX, REFERENCES, instance_name, save_index  # noqa: E402
from qvsc.labs.sequence import energy, from_run_lengths, is_skew_symmetric, skew_form, to_pm  # noqa: E402

REF = ROOT / "problems" / "labs" / "reference"
GIT_LABS = "https://raw.githubusercontent.com/borkob/git_labs/1aa123407636e48630174e0bf122037e369c1d68/"
N_MAX, OPT_MAX, SKEW_OPT_MAX = 128, 66, 119
PM = "Packebusch & Mertens 2016 (arXiv:1512.02475)"
SRC = {
    "T1": PM + ", Table 1", "T2": PM + ", Table 2", "T3": PM + ", Table 3",
    "zhang": "Zhang et al. 2025 (arXiv:2504.00987), Table II",
    "knauer": "Knauer 2004 merit factor records, archived in github.com/borkob/git_labs (results-2016)",
    "gitlabs": "Boskovic, Brglez, Brest, github.com/borkob/git_labs (results-2018, skew-symmetric)",
}


def fetch(path: str) -> str:
    with urllib.request.urlopen(GIT_LABS + path, timeout=60) as r:
        return r.read().decode("latin-1")


def read_pm():
    for line in open(REF / "packebusch-mertens-2016.txt", encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        t, n, e, rl = line.split()
        yield t, int(n), int(e), from_run_lengths(rl)


def read_zhang():
    for line in open(REF / "zhang-2025.txt", encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        n, e, hx = line.split()
        n = int(n)
        bits = "".join(f"{int(c, 16):04b}" for c in hx)[:n]
        yield int(n), int(e), [1 if b == "1" else -1 for b in bits]


def read_knauer():
    t = html.unescape(re.sub("<[^>]+>", " ", fetch("results-2016/2004-Knauer-original.html")))
    t = t[t.find("Length ( N )"):]
    for m in re.finditer(r"\n\s*(\d+)\*?\s+(\d+)\s+\d+(?:\.\d+)?\s+((?:\d+\s+)*\d+)\s*,", t):
        rl = [int(x) for x in m[3].split()]
        s, v = [], 1
        for r in rl:
            s += [v] * r
            v = -v
        yield int(m[1]), int(m[2]), s


def read_gitlabs_skew():
    for line in fetch("results-2018/2018-labs-skew.txt").splitlines()[1:]:
        p = line.split()
        if len(p) >= 4:
            yield int(p[0]), int(p[2]), [1 if b == "1" else -1 for b in p[3]]


def main() -> int:
    cands: list[tuple[int, int, list[int], str]] = []   # (n, E, seq, source key)
    bad = []

    def add(n, e, s, src):
        if len(s) != n or energy(s) != e:
            bad.append(f"{SRC[src]}: N={n} published E={e}, recomputed "
                       f"{energy(s) if len(s) == n else 'length ' + str(len(s))}")
            return
        cands.append((n, e, s, src))

    for t, n, e, s in read_pm():
        add(n, e, s, t)
    for n, e, s in read_zhang():
        add(n, e, s, "zhang")
    for n, e, s in read_knauer():
        if n > OPT_MAX:   # N <= 66 is covered (and proven) by Packebusch & Mertens
            add(n, e, s, "knauer")
    for n, e, s in read_gitlabs_skew():
        add(n, e, s, "gitlabs")
    if bad:
        print("energy mismatches:", *bad, sep="\n  ")
        return 1

    refs, idx = [], {}
    # full problem, N = 3..128
    for n in range(3, N_MAX + 1):
        pool = [c for c in cands if c[0] == n and c[3] != "T3"]
        if not pool:
            print(f"no sequence for N={n}")
            return 1
        e = min(c[1] for c in pool)
        best = [c for c in pool if c[1] == e]
        name = instance_name(n)
        seen = set()
        for _, _, s, src in best:
            key = (to_pm(s), src)
            if key not in seen:
                seen.add(key)
                refs.append(dict(instance=name, energy=e, sequence=to_pm(s), source=SRC[src]))
        opt = n <= OPT_MAX
        idx[name] = dict(name=name, family="labs", n=n,
                         tracks=["all", "optimum-known" if opt else "open"],
                         best_known=e, status="optimal" if opt else "best-known",
                         optimum_source=PM if opt else "",
                         record_source="; ".join(sorted({SRC[c[3]] for c in best})))
    # skew-symmetric subproblem, odd N = 3..127
    for n in range(3, N_MAX + 1, 2):
        pool = []
        for c in cands:
            if c[0] == n:
                t = c[2] if is_skew_symmetric(c[2]) else skew_form(c[2])
                if t is not None:
                    pool.append((n, c[1], t, c[3]))
        if not pool:
            print(f"no skew-symmetric sequence for N={n}")
            return 1
        e = min(c[1] for c in pool)
        best = [c for c in pool if c[1] == e]
        name = instance_name(n, skew=True)
        seen = set()
        for _, _, s, src in best:
            key = (to_pm(s), src)
            if key not in seen:
                seen.add(key)
                refs.append(dict(instance=name, energy=e, sequence=to_pm(s), source=SRC[src]))
        opt = n <= SKEW_OPT_MAX
        idx[name] = dict(name=name, family="labs-skew", n=n, tracks=["skew"], best_known=e,
                         status="optimal" if opt else "best-known",
                         optimum_source=PM + " (optimal among skew-symmetric sequences)" if opt else "",
                         record_source="; ".join(sorted({SRC[c[3]] for c in best})))

    REFERENCES.parent.mkdir(parents=True, exist_ok=True)
    with open(REFERENCES, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["instance", "energy", "sequence", "source"], lineterminator="\n")
        w.writeheader()
        w.writerows(refs)
    save_index(idx, INDEX)
    print(f"{len(idx)} instances, {len(refs)} reference sequences -> {REFERENCES.relative_to(ROOT)}, "
          f"{INDEX.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
