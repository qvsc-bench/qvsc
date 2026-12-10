"""QAOA angles that need no training on the instance.

Linear-ramp QAOA (LR-QAOA), Montanez-Barrera & Michielsen, arXiv:2405.09169; the angles are those of
`lrqaoa/schedule.py` in github.com/alejomonbar/LR-QAOA-QPU-Benchmarking (MIT licence):

    gamma_k = k * delta / p,    beta_k = (p - k + 1) * delta / p,    k = 1, ..., p,

with the cost Hamiltonian divided by its largest coefficient (in that code, Max-Cut edge weights
divided by max |w|; here: the largest |coefficient| of the cost in spin form, Poly.to_spin()). That code
applies rzz(2 gamma w) = exp(-i gamma w ZZ) and rx(-2 beta) = exp(+i beta X); `statevector.qaoa_state`
applies exp(-i beta X), so linear_ramp returns the betas with a minus sign: the same circuit, a
discretised quantum anneal from the ground state of -sum X to the minimum of the cost. (Checked: on the
Max-Cut instances heavyhex-d3-pm1-s1 and reg3-n20-s1, p = 10, delta = 0.75, the minus sign gives an
expected cut of 0.88 and 0.94 of the optimum, the plus sign a negative or near-random one.) Without
noise the ramp needs no parameter search, which is why QvsC uses it where no published angles exist.

default_delta is the slope of the paper for each family (lrqaoa/schedule.py of the same code): fully
connected problems 0.63 up to 17 qubits, 0.3 up to 45, 0.2 beyond; a 1D chain 1.0; a native layout
(sparse, hardware-shaped) 0.75.
"""

from __future__ import annotations


def linear_ramp(p: int, delta: float) -> tuple[list[float], list[float]]:
    """(gammas, betas) of LR-QAOA with p layers and slope delta / p, in the convention of qaoa_state
    (betas negative: see the module docstring)."""
    if p < 1:
        raise ValueError("p >= 1")
    gammas = [k * delta / p for k in range(1, p + 1)]
    betas = [-(p - k + 1) * delta / p for k in range(1, p + 1)]
    return gammas, betas


def default_delta(topology: str, n_qubits: int) -> float:
    """Slope of LR-QAOA used by Montanez-Barrera et al. for a family: "FC" (fully connected), "1D" or
    "NL" (native layout, sparse)."""
    if topology == "FC":
        return 0.63 if n_qubits <= 17 else 0.3 if n_qubits <= 45 else 0.2
    if topology == "1D":
        return 1.0
    if topology == "NL":
        return 0.75
    raise ValueError(f"unknown topology {topology!r}")
