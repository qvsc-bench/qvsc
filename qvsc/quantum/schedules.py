"""QAOA angles that need no training on the instance.

Linear-ramp QAOA (LR-QAOA), Montanez-Barrera & Michielsen, arXiv:2405.09169; the angles are those of
`lrqaoa/schedule.py` in github.com/alejomonbar/LR-QAOA-QPU-Benchmarking (MIT licence):

    gamma_k = k * delta / p,    beta_k = (p - k + 1) * delta / p,    k = 1, ..., p,

with the cost Hamiltonian divided by its largest coefficient (in that code, Max-Cut edge weights
divided by max |w|). The phase layer is exp(-i gamma_k H / max|c|) and the mixer exp(-i beta_k X),
the conventions of `statevector.qaoa_state`. Without measurement noise the ramp is a discretised
quantum anneal: it needs no parameter search, which is why QvsC uses it where no published angles
exist for an instance family.
"""

from __future__ import annotations


def linear_ramp(p: int, delta: float) -> tuple[list[float], list[float]]:
    """(gammas, betas) of LR-QAOA with p layers and slope delta / p."""
    if p < 1:
        raise ValueError("p >= 1")
    gammas = [k * delta / p for k in range(1, p + 1)]
    betas = [(p - k + 1) * delta / p for k in range(1, p + 1)]
    return gammas, betas
