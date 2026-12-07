# Maximum Independent Set (MIS) problem

In graph theory, an independent set is a collection of vertices in a graph such that no two are connected by an edge.

For the MIS problem on a graph with $N_q$ vertices and edge set $E$, the cost function is

$$C(\vec{x}) = \sum_{i = 1}^{N_q} x_i - \lambda_0 \sum_{(i,j) \in E} x_i x_j,$$

where $\lambda_0$ is a penalty coefficient to avoid solutions that do not fulfill the MIS constraints.

Here we specifically consider Unit-disk Graphs (UDGs), and in particular Diagonal-connected Unit-disk Grid Graphs (DUGGs), in which vertices are connected by an edge if they lie within a chosen distance $r$ of each other in a two-dimensional plane. In our case, since the vertices occupy positions on a square lattice with unit spacing $a$, the connectivity radius is $r = d = \sqrt2 a$.

Here an example of a DUGG graph we have considered:

![Alt text](images/DUGG.png)

Below an example of another DUGG graph where one of the MIS solutions have been highlighted:

![Alt text](images/MIS_sol_Graph-1.png)

In the work in [1], we have benchmarked neutral-atom quantum processors from Pasqal and QuEra by solving the MIS instances contained in this repository up to $\sim 80$ qubits. The performance of the two devices is compared using two metrics: the fraction of valid solutions and the approximation ratio,
$$
r = \frac{\sum_i^n C(\vec{x_i})-C_{\text{worst}}}{C_{\text{opt}}-C_{\text{worst}}}
$$ where $\vec x_i$ are the $n$ solutions obtained with the solver.

<img src="images/approx_ratio_comparison.jpg" width="300"/>

## Benchmark results

[`results/`](results/) archives QAA and QAOA runs on these instances on `quera_aquila`, `pasqal_fresnel` and `pasqal_jade`, up to 102 qubits.

<img src="results/plots/2026-03-23_all-QPUs_QAOA-r.png" width="400"/> <img src="results/plots/2026-03-23_all-QPUs_QAOA-probability.png" width="400"/>

See [results/README.md](results/README.md) for the archive layout, the CSV columns, and how to read the metrics.

# Quick Start
```
from juniqutils import load_ising_file

# Load problem definition into Python dictionary
problem = load_ising_file(...)

# Then submit the problem to the QPU
```

To see how the problems are generated, check [`source/generate-problems.ipynb`](source/generate-problems.ipynb). 

## References

1. A. B. Rava, K. Michielsen, J. A. Montanez-Barrera. _Benchmarking neutral atom-based quantum processors at scale_. arXiv:2511.22967 (2025)