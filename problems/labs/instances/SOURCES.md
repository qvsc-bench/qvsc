# LABS: sources of the reference values

An instance is a sequence length N; there is nothing to download. What needs a source is the
reference energy of each N and a sequence that attains it. Every sequence in
[`references.csv`](references.csv) has been decoded and its energy recomputed by
[`scripts/build_references.py`](../scripts/build_references.py); CI recomputes them again on every pull request.

| Range | Status | Source |
|:--|:--|:--|
| N = 3 – 66 | **proven optimal** | T. Packebusch, S. Mertens, *Low autocorrelation binary sequences*, J. Phys. A 49, 165001 (2016), [arXiv:1512.02475](https://arxiv.org/abs/1512.02475), Tables 1–2. Optimality proven by branch-and-bound in time Θ(N·1.729^N). |
| skew-symmetric, odd N ≤ 119 | **proven optimal among skew-symmetric sequences** | same paper, Tables 1–3 |
| N = 67 – 128 | best known | lowest energy among: the list of merit-factor records compiled by J. Knauer (2004), as archived by B. Bošković, F. Brglez and J. Brest in [github.com/borkob/git_labs](https://github.com/borkob/git_labs) (`results-2016`); their skew-symmetric records (`results-2018`); and the 13 new records of Z. Zhang, J. Shen, N. Kumar, M. Pistoia, [arXiv:2504.00987](https://arxiv.org/abs/2504.00987) (2025), Table II, for N = 92–118. |
| skew-symmetric, odd N = 121 – 127 | best known | Bošković, Brglez, Brest, `results-2018` |

Notes

* The `git_labs` files (GPL-2.0) are **not copied** into this repository: `build_references.py` downloads
  them at a pinned commit (`1aa1234`, 15 Sep 2020) and keeps only the sequences, which are data.
* The "previous best" energies listed by Zhang et al. (2025) for N = 92–118 coincide, for every N, with the
  Knauer list: up to N = 118 the table is consistent with the state of the art those authors cite.
* For even N = 120 – 128 the values are those of the 2004 list. Later improvements we are not aware of
  may exist: a submission that beats them updates the record automatically.
* Nobody has proven optimality beyond N = 66 (checked in arXiv:2409.07222, 2504.00987 and 2607.09688,
  which all cite N ≤ 66 as the limit of exact methods).
* The PDF text of Zhang et al. contained spurious spaces in the sequences for N = 104 and 106; the
  energies recomputed after removing them match the paper. One entry of Table 3 of Packebusch & Mertens
  (N = 63) lost a leading `a` (run of length 10) in text extraction; with it the length and energy match.
