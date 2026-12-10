"""LABS sequences: parsing, energy, merit factor, symmetries.

A sequence is a list of N spins s_i in {+1, -1}. With the aperiodic autocorrelations

    C_k(s) = sum_{i=1}^{N-k} s_i s_{i+k},    k = 1, ..., N-1,

the LABS energy is E(s) = sum_k C_k(s)^2 and the merit factor is F(s) = N^2 / (2 E(s))
(Packebusch & Mertens, J. Phys. A 49, 165001 (2016), eqs. 1-3).

Solution files (``.sol``) hold one sequence, written in any of these forms (whitespace and lines
starting with '#' are ignored):
    +--+-+++          '+' / '-' characters
    10010111          '1' = +1, '0' = -1
    1 -1 -1 1 ...     whitespace-separated +1 / -1 values
Because E is invariant under a global sign flip, the 0/1 convention does not matter.
"""

from __future__ import annotations

import gzip

from pathlib import Path


def energy(s: list[int]) -> int:
    n = len(s)
    return sum(sum(s[i] * s[i + k] for i in range(n - k)) ** 2 for k in range(1, n))


def merit_factor(s: list[int]) -> float:
    e = energy(s)
    return float("inf") if e == 0 else len(s) ** 2 / (2 * e)


def to_pm(s: list[int]) -> str:
    return "".join("+" if x > 0 else "-" for x in s)


def parse(text: str) -> list[int]:
    """Parse a sequence in '+-', '01' or '+1/-1' notation. Raises ValueError on anything else."""
    lines = [ln.split("#", 1)[0] for ln in text.splitlines()]
    body = " ".join(lines).strip()
    if not body:
        raise ValueError("empty solution")
    tokens = body.split()
    if len(tokens) > 1 and all(t in ("1", "-1", "+1") for t in tokens):
        return [1 if t in ("1", "+1") else -1 for t in tokens]
    chars = "".join(tokens)
    if set(chars) <= {"+", "-"}:
        return [1 if c == "+" else -1 for c in chars]
    if set(chars) <= {"0", "1"}:
        return [1 if c == "1" else -1 for c in chars]
    bad = sorted(set(chars) - set("+-01"))
    raise ValueError(f"unexpected characters {bad[:5]}: use '+-', '01' or whitespace-separated +1/-1")


def read_solution(path: str | Path) -> list[int]:
    p = Path(path)
    if p.suffix == ".gz":
        return parse(gzip.decompress(p.read_bytes()).decode("utf-8"))
    return parse(p.read_text(encoding="utf-8"))


def from_run_lengths(rl: str) -> list[int]:
    """Decode the run-length notation of Packebusch & Mertens (digits; a = 10, b = 11, ...)."""
    s, v = [], 1
    for ch in rl.strip():
        s += [v] * int(ch, 36)
        v = -v
    return s


def is_skew_symmetric(s: list[int]) -> bool:
    """N = 2n - 1 odd and s_{n+l} = (-1)^l s_{n-l} for l = 1..n-1 (1-based indices)."""
    if len(s) % 2 == 0:
        return False
    c = len(s) // 2  # 0-based centre
    return all(s[c + l] == (-1) ** l * s[c - l] for l in range(1, c + 1))


def symmetric_images(s: list[int]) -> list[list[int]]:
    """The 8 energy-preserving images: reversal, global sign flip, alternating sign flip."""
    out = []
    for base in (s, s[::-1]):
        alt = [x * (-1) ** i for i, x in enumerate(base)]
        for t in (base, alt):
            out += [t, [-x for x in t]]
    return out


def skew_form(s: list[int]) -> list[int] | None:
    """An equivalent image of s that is skew-symmetric, or None if there is none."""
    for t in symmetric_images(s):
        if is_skew_symmetric(t):
            return t
    return None
