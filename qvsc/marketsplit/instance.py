"""Market Split instances and solutions.

An instance is a matrix A (m rows, n columns, non-negative integers) and a right-hand side b; a
solution is a binary vector x of length n, and it reaches the target when A x = b exactly.

File formats
    instance  the QOBLIB ``.dat`` format (optionally gzipped): lines starting with '#' are comments;
              the first other line is "m n"; then the m rows, each with n coefficients followed by
              b_i (a row may be wrapped over several lines: the values are read as one stream).
    solution  any of: a string of n characters 0/1 (spaces allowed); one value per line; or the
              QOBLIB/Gurobi form "x#j v" (1-based j). Lines starting with '#' or '%' are comments.
"""

from __future__ import annotations

import gzip
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Instance:
    A: tuple[tuple[int, ...], ...]
    b: tuple[int, ...]

    @property
    def m(self) -> int:
        return len(self.b)

    @property
    def n(self) -> int:
        return len(self.A[0]) if self.A else 0

    def residual(self, x) -> list[int]:
        """b_i - (A x)_i for every row."""
        return [bi - sum(a for a, xi in zip(row, x) if xi) for row, bi in zip(self.A, self.b)]


def _open(path):
    path = Path(path)
    return gzip.open(path, "rt", encoding="ascii") if path.suffix == ".gz" else open(path, encoding="ascii")


def parse_instance(text: str) -> Instance:
    toks = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        toks += s.split()
    if len(toks) < 2:
        raise ValueError("empty instance")
    m, n = int(toks[0]), int(toks[1])
    vals = [int(t) for t in toks[2:]]
    if len(vals) != m * (n + 1):
        raise ValueError(f"expected {m} rows of {n}+1 values, found {len(vals)} values")
    if any(v < 0 for v in vals):
        raise ValueError("negative coefficient")
    rows = [vals[i * (n + 1):(i + 1) * (n + 1)] for i in range(m)]
    return Instance(tuple(tuple(r[:n]) for r in rows), tuple(r[n] for r in rows))


def read_instance(path) -> Instance:
    with _open(path) as fh:
        return parse_instance(fh.read())


def format_instance(inst: Instance, header: list[str] = ()) -> str:
    L = [f"# {h}" if h else "#" for h in header]
    L.append(f"{inst.m} {inst.n}")
    for row, bi in zip(inst.A, inst.b):
        L.append(" ".join(f"{a:4d}" for a in row) + f" {bi:6d}")
    return "\n".join(L) + "\n"


_XJ = re.compile(r"^x#?(\d+)\s+([01])(?:\.0*)?$")


def parse_solution(text: str, n: int | None = None) -> list[int]:
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith(("#", "%"))]
    if lines and all(_XJ.match(ln) for ln in lines):
        pairs = [(int(m.group(1)), int(m.group(2))) for m in map(_XJ.match, lines)]
        size = n if n is not None else max(j for j, _ in pairs)
        x = [0] * size
        for j, v in pairs:
            if not 1 <= j <= size:
                raise ValueError(f"variable x#{j} out of range 1..{size}")
            x[j - 1] = v
        return x
    s = "".join(lines).replace(" ", "").replace("\t", "").replace(",", "")
    if not s or set(s) - {"0", "1"}:
        raise ValueError("a solution must contain only 0/1 values")
    return [int(c) for c in s]


def read_solution(path, n: int | None = None) -> list[int]:
    with _open(path) as fh:
        return parse_solution(fh.read(), n)


def format_solution(x) -> str:
    return "".join("1" if v else "0" for v in x) + "\n"
