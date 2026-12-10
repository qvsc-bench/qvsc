"""Noiseless QAOA by exact state-vector simulation.

The state of n qubits is a vector of 2^n complex amplitudes. Basis index i encodes one assignment
of the n binary variables: bit q of i (i >> q & 1) is variable q. A cost function that is diagonal in
this basis (every QvsC problem) is a real vector `cost` of length 2^n.

One QAOA layer with angles (gamma, beta) applies

    exp(-i gamma C)        phase separation, C = diag(cost)
    exp(-i beta X_q)       mixer, on every qubit q

to the uniform superposition |+>^n. Conventions differ between papers by factors (QOKit multiplies
the cost by 1/2, LR-QAOA divides it by its largest coefficient) and by signs: the caller scales
`cost` and the angles so that the circuit is exactly the published one (see the tests, which
reproduce published values).

Memory: 16 bytes per amplitude, so 1 GiB at n = 26 and 4 GiB at n = 28, plus the cost vector.
"""

from __future__ import annotations

import numpy as np

MAX_QUBITS = 30


def basis_index(n: int) -> np.ndarray:
    """0, 1, ..., 2^n - 1 as uint32 (n <= 32)."""
    if not 0 < n <= 32:
        raise ValueError(f"n = {n}: between 1 and 32 qubits")
    return np.arange(1 << n, dtype=np.uint32)


def bit(idx: np.ndarray, q: int) -> np.ndarray:
    """Variable q (0/1, uint8) in every basis state."""
    return ((idx >> np.uint32(q)) & np.uint32(1)).astype(np.uint8)


def apply_mixer(psi: np.ndarray, n: int, beta: float) -> np.ndarray:
    """exp(-i beta X) on every qubit, in place."""
    c, s = np.cos(beta), -1j * np.sin(beta)
    for q in range(n):
        v = psi.reshape(1 << (n - q - 1), 2, 1 << q)
        a = v[:, 0, :].copy()
        b = v[:, 1, :]
        v[:, 0, :] = c * a + s * b
        v[:, 1, :] = s * a + c * b       # b is still the old value: row 1 is written last
    return psi


def qaoa_state(cost: np.ndarray, gammas, betas) -> np.ndarray:
    """State after len(gammas) QAOA layers, starting from |+>^n."""
    cost = np.asarray(cost, dtype=np.float64)
    n = int(round(np.log2(cost.size)))
    if 1 << n != cost.size:
        raise ValueError("cost must have 2^n entries")
    if n > MAX_QUBITS:
        raise ValueError(f"{n} qubits: above the limit of {MAX_QUBITS}")
    if len(gammas) != len(betas):
        raise ValueError("gammas and betas must have the same length p")
    psi = np.full(cost.size, 1 / np.sqrt(cost.size), dtype=np.complex128)
    for g, b in zip(gammas, betas):
        psi *= np.exp(-1j * float(g) * cost)
        apply_mixer(psi, n, float(b))
    return psi


def probabilities(psi: np.ndarray) -> np.ndarray:
    p = np.abs(psi) ** 2
    return p / p.sum()          # removes the rounding drift of many layers (|1 - sum| ~ 1e-12)


def expectation(probs: np.ndarray, values: np.ndarray) -> float:
    return float(np.dot(probs, values))


def sample(probs: np.ndarray, shots: int, seed: int) -> np.ndarray:
    """`shots` basis indices drawn independently from `probs`, reproducibly from `seed`."""
    cdf = np.cumsum(probs)
    u = np.random.default_rng(seed).random(shots) * cdf[-1]
    return np.minimum(np.searchsorted(cdf, u, side="right"), probs.size - 1)


def bits_of(index: int, n: int) -> list[int]:
    """The n binary variables of one basis state (variable q first = bit q)."""
    return [(int(index) >> q) & 1 for q in range(n)]
