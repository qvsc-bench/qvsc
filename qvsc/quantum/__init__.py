"""Quantum algorithms simulated exactly on a classical computer, for the simulated rows of QvsC.

Nothing here runs on quantum hardware. The package computes the exact, noiseless state of a QAOA
circuit (state vector of 2^n complex amplitudes, n qubits), samples shots from it, and writes each
instance as the polynomial cost function that a quantum device would minimise. It needs numpy
(`pip install qvsc[quantum]`); the rest of QvsC does not.

Modules
    statevector   QAOA state, probabilities, shots (bit q of a basis index = variable q)
    hamiltonian   polynomial cost functions over binary variables, their Ising (spin) form
    problems      the cost function of each QvsC problem, as a polynomial and as a fast diagonal
    schedules     QAOA angles that need no training (linear ramp)
    export        `python -m qvsc.quantum.export`: write instances as Hamiltonians (JSON)
"""
