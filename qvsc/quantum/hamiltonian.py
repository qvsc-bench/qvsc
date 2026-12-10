"""Polynomial cost functions of binary or spin variables.

A `Poly` is  offset + sum_S c_S prod_{q in S} v_q  over n variables, where S is a set of variable
indices (0-based) and v_q is either binary (x_q in {0, 1}, so x_q^2 = x_q) or a spin (z_q in {+1, -1},
so z_q^2 = 1). Every QvsC problem is written as a Poly to be *minimised*; `problems.py` builds them.

Spin convention, used everywhere in QvsC:  z_q = 1 - 2 x_q,  i.e. z = +1 for x = 0, the eigenvalue
of Pauli Z on |0>. A quantum device minimising  offset + sum_S c_S prod Z_q  therefore minimises
the same function as the binary form.

Coefficients are floats; every coefficient QvsC produces is an integer or an integer divided by a
small power of two, so they are exact in double precision.
"""

from __future__ import annotations

from itertools import combinations

BINARY, SPIN = "binary", "spin"


class Poly:
    def __init__(self, n: int, domain: str = BINARY, offset: float = 0.0, terms: dict | None = None):
        if domain not in (BINARY, SPIN):
            raise ValueError(f"domain must be {BINARY!r} or {SPIN!r}")
        self.n, self.domain, self.offset = n, domain, float(offset)
        self.terms: dict[tuple[int, ...], float] = {}
        for s, c in (terms or {}).items():
            self.add(c, s)

    # -- building ------------------------------------------------------------------------------
    def _key(self, vars_) -> tuple[int, ...]:
        vs = list(vars_)
        for q in vs:
            if not 0 <= q < self.n:
                raise ValueError(f"variable {q} out of range 0..{self.n - 1}")
        if self.domain == BINARY:                   # x^2 = x
            return tuple(sorted(set(vs)))
        odd = set()                                 # z^2 = 1: keep the variables that appear an odd number of times
        for q in vs:
            odd ^= {q}
        return tuple(sorted(odd))

    def add(self, coef: float, vars_=()) -> "Poly":
        coef = float(coef)
        if coef == 0:
            return self
        key = self._key(vars_)
        if not key:
            self.offset += coef
            return self
        c = self.terms.get(key, 0.0) + coef
        if c == 0:
            self.terms.pop(key, None)
        else:
            self.terms[key] = c
        return self

    def copy(self) -> "Poly":
        return Poly(self.n, self.domain, self.offset, dict(self.terms))

    def __add__(self, other: "Poly") -> "Poly":
        self._same(other)
        out = self.copy()
        out.offset += other.offset
        for s, c in other.terms.items():
            out.add(c, s)
        return out

    def __mul__(self, other) -> "Poly":
        if isinstance(other, (int, float)):
            return Poly(self.n, self.domain, self.offset * other, {s: c * other for s, c in self.terms.items()})
        self._same(other)
        out = Poly(self.n, self.domain)
        a = [((), self.offset)] + list(self.terms.items())
        b = [((), other.offset)] + list(other.terms.items())
        for sa, ca in a:
            for sb, cb in b:
                out.add(ca * cb, sa + sb)
        return out

    __rmul__ = __mul__

    def _same(self, other: "Poly") -> None:
        if not isinstance(other, Poly) or other.n != self.n or other.domain != self.domain:
            raise ValueError("polynomials over different variables")

    # -- reading -------------------------------------------------------------------------------
    @property
    def degree(self) -> int:
        return max((len(s) for s in self.terms), default=0)

    def max_abs_coefficient(self) -> float:
        """Largest |c_S| over the non-constant terms (LR-QAOA divides the cost by it)."""
        return max((abs(c) for c in self.terms.values()), default=0.0)

    def evaluate(self, x) -> float:
        """Value at one point: x is a list of n values, 0/1 (binary) or +1/-1 (spin)."""
        if len(x) != self.n:
            raise ValueError(f"expected {self.n} values")
        tot = self.offset
        for s, c in self.terms.items():
            v = c
            for q in s:
                v *= x[q]
            tot += v
        return tot

    def diagonal(self):
        """Value in every basis state, as a numpy vector of 2^n floats (bit q of the index = x_q;
        for a spin polynomial z_q = 1 - 2 x_q). Slow for many terms: meant for checks, n <= ~20."""
        import numpy as np
        from .statevector import basis_index, bit
        idx = basis_index(self.n)
        out = np.full(idx.size, self.offset, dtype=np.float64)
        for s, c in self.terms.items():
            t = np.full(idx.size, c, dtype=np.float64)
            for q in s:
                b = bit(idx, q)
                t *= b if self.domain == BINARY else (1 - 2 * b.astype(np.int8))
            out += t
        return out

    # -- conversions ---------------------------------------------------------------------------
    def to_spin(self) -> "Poly":
        """Same function in spin variables: x_q = (1 - z_q) / 2."""
        if self.domain == SPIN:
            return self.copy()
        out = Poly(self.n, SPIN, self.offset)
        for s, c in self.terms.items():          # prod_{q in S} (1 - z_q)/2 = 2^-|S| sum_{T in S} (-1)^|T| z_T
            f = c / (1 << len(s))
            for k in range(len(s) + 1):
                for t in combinations(s, k):
                    out.add(f * (-1) ** k, t)
        return out

    def to_binary(self) -> "Poly":
        """Same function in binary variables: z_q = 1 - 2 x_q."""
        if self.domain == BINARY:
            return self.copy()
        out = Poly(self.n, BINARY, self.offset)
        for s, c in self.terms.items():          # prod_{q in S} (1 - 2 x_q) = sum_{T in S} (-2)^|T| x_T
            for k in range(len(s) + 1):
                for t in combinations(s, k):
                    out.add(c * (-2) ** k, t)
        return out

    def to_json(self) -> dict:
        def num(c):
            return int(c) if float(c).is_integer() else c
        terms = sorted(self.terms.items(), key=lambda t: (len(t[0]), t[0]))
        return {"domain": self.domain, "offset": num(self.offset),
                "terms": [[num(c), list(s)] for s, c in terms]}
