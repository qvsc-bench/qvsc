"""Import the Rydberg-atom MIS experiments of the literature into QvsC (family `rydberg-udg`).

    python problems/mis/scripts/import_rydberg.py \
        --ebadi EBADI_DIR --qredumis QREDUMIS_CHECKOUT --juelich JUELICH_CHECKOUT

Sources (each pinned; see problems/mis/instances/SOURCES.md and problems/mis/README.md):

* Ebadi et al., Science 376, 1209 (2022): data and code of the paper, Zenodo record 6462687
  (CC BY 4.0). EBADI_DIR is the folder where Figure3_and_S15.zip and Figure4_and_5_and_S18.zip were
  extracted. Figure3_and_S15/<L>x<L>_quera/seq_*.npz hold every shot of the experiment (raw Rydberg
  populations, and the same shots after the paper's post-processing) and the atom coordinates;
  Figure4_and_5_and_S18/exp_hard_graphs/*.npz hold, for the "hard" graphs of Fig. 4, the graph (a mask
  on the L x L lattice) and the probability of observing a maximum independent set (P_MIS) after the
  paper's post-processing, but no shots.
* Schuetz et al. (qReduMIS), Phys. Rev. Research 8, 033296 (2026): github.com/jpmorganchase/qredumis
  (Apache-2.0), commit QREDUMIS_COMMIT. QuEra Aquila shots (after discarding shots with atom-loading
  errors) for 39 union-jack graphs and the four 137-vertex graphs of Table I, and the P_MIS of qReduMIS.
* Rava, Michielsen & Montanez-Barrera, arXiv:2511.22967 (2025):
  github.com/alejomonbar/Benchmarking-neutral-atom-QPUs, commit JUELICH_COMMIT. Every sample of the QAA
  and QAOA runs on QuEra Aquila and Pasqal Fresnel. The repository has no licence: QvsC does not copy its
  graphs (problems/mis/scripts/fetch_rydberg.py downloads them and checks their hashes); it publishes
  only its own analysis of the samples (the best independent set of each run).

* Pelofske, arXiv:2611.40254 (2026): Zenodo record 24664711 (CC BY 4.0), optional --pelofske folder where
  graph_instances.tar.gz and Aquila_JSON_results.tar.gz were extracted. Nine unit-disk graphs (edge lists,
  no atom positions) and every Aquila shot; the D-Wave samples (10.9 GB) are not read: Table I values.

Graphs: atoms on a square lattice (unit spacing), edge between two atoms when they are nearest or
diagonal neighbours (the "King's" or union-jack graph, blockade radius between sqrt(2) and 2 lattice
spacings). This is the graph of all three papers; QvsC checks it against their own data (Ebadi: every
post-processed shot is an independent set of it; qReduMIS: their maximum independent sets; Rava et al.:
the edge lists they publish).

Rows written to problems/mis/reference/literature/<id>/ (meta.toml + results.csv), one row per instance:
`solution` = the largest independent set among the shots (1-based vertices of the QvsC graph) and
`size_counts` = histogram "size:shots" of the shots that are independent sets; `shots` = all shots,
`valid_shots` = shots that are independent sets. Paradigm "quantum" = shots used as they are (QvsC only
discards invalid shots and keeps the best); "hybrid" = shots corrected by a classical routine.
"""

from __future__ import annotations

import argparse
import collections
import csv
import glob
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from qvsc.mis.graph import Graph, graph_hash, write_dimacs  # noqa: E402
from qvsc.mis.registry import INDEX, PROBLEM_DIR, load_index, save_index  # noqa: E402

QREDUMIS_COMMIT = "see --qredumis checkout"   # replaced by the real commit at import time
FAMILY = "rydberg-udg"
INST_DIR = PROBLEM_DIR / "instances" / FAMILY
REF_DIR = PROBLEM_DIR / "reference" / "literature"
TRACKS = ["all", FAMILY]

EBADI_DOI = "https://doi.org/10.1126/science.abo6587"
EBADI_DATA = "https://doi.org/10.5281/zenodo.6462687"
SCHUETZ_DOI = "https://doi.org/10.1103/nh3b-1wv5"
RAVA_URL = "https://arxiv.org/abs/2511.22967"


# ---------------------------------------------------------------- graphs

def king_edges(coords):
    idx = {c: i for i, c in enumerate(coords)}
    edges = set()
    for i, (x, y) in enumerate(coords):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                j = idx.get((x + dx, y + dy))
                if j is not None and j != i:
                    edges.add((min(i, j), max(i, j)))
    return sorted(edges)


def canon(coords):
    """Translation-invariant key of a set of lattice sites."""
    mx, my = min(x for x, _ in coords), min(y for _, y in coords)
    return tuple(sorted((x - mx, y - my) for x, y in coords))


class Registry:
    """The rydberg-udg instances: one per distinct graph (same sites up to translation)."""

    def __init__(self):
        self.by_key: dict[tuple, str] = {}
        self.coords: dict[str, list[tuple[int, int]]] = {}
        self.meta: dict[str, dict] = {}
        self.graphs: dict[str, Graph] = {}

    def add(self, name, coords, origin, license_, comment, redistribute=True):
        coords = [(int(x), int(y)) for x, y in coords]
        key = canon(coords)
        if key in self.by_key:
            return self.by_key[key]
        self.by_key[key] = name
        self.coords[name] = coords
        self.meta[name] = dict(origin=origin, license=license_, comment=comment, redistribute=redistribute)
        return name

    def add_graph(self, name, g, origin, license_, comment):
        """A graph published as an edge list only (no atom positions)."""
        self.graphs[name] = g
        self.meta[name] = dict(origin=origin, license=license_, comment=comment, redistribute=True)
        return name

    def mapping(self, name, coords):
        """Index of each given site in the registered graph `name` (same graph, maybe another order or offset)."""
        ref = self.coords[name]
        rx, ry = min(x for x, _ in ref), min(y for _, y in ref)
        cx, cy = min(int(x) for x, _ in coords), min(int(y) for _, y in coords)
        pos = {(x - rx, y - ry): i for i, (x, y) in enumerate(ref)}
        return [pos[(int(x) - cx, int(y) - cy)] for x, y in coords]

    def graph(self, name) -> Graph:
        if name in self.graphs:
            return self.graphs[name]
        c = self.coords[name]
        return Graph(len(c), king_edges(c))


def is_independent(nodes, edge_set_adj):
    s = set(nodes)
    return all(not (edge_set_adj[v] & s) for v in s)


def adjacency(g: Graph):
    adj = [set() for _ in range(g.n)]
    for u, v in g.edges:
        adj[u].add(v)
        adj[v].add(u)
    return adj


class Tally:
    """Shots of one method on one instance."""

    def __init__(self):
        self.shots = 0
        self.valid = 0
        self.sizes = collections.Counter()
        self.best: list[int] = []

    def add(self, nodes, count, adj):
        self.shots += count
        if is_independent(nodes, adj):
            self.valid += count
            self.sizes[len(nodes)] += count
            if len(nodes) > len(self.best):
                self.best = sorted(nodes)

    def row(self, name):
        return dict(instance=name, solution=" ".join(str(v + 1) for v in self.best), size=len(self.best) if self.best else "",
                    shots=self.shots, valid_shots=self.valid,
                    size_counts=";".join(f"{k}:{v}" for k, v in sorted(self.sizes.items(), reverse=True)))


# ---------------------------------------------------------------- the paper's fixup (qReduMIS)

def fixup_remove_with_check_and_add(edges, nodes):
    """Port of qReduMIS fixer.remove_with_check_and_add (Apache-2.0, Amazon Web Services / JPMC):
    for each edge with both ends in the set, remove its first end if both are still in; then add, by
    increasing degree, every vertex with no neighbour in the set."""
    s = set(nodes)
    for a, b in [(a, b) for a, b in edges if a in s and b in s]:
        if a in s and b in s:
            s.discard(a)
    nb = collections.defaultdict(list)
    for a, b in edges:
        nb[a].append(b)
        nb[b].append(a)
    cand = sorted((len(nb[v]), v) for v in nb if v not in s and not any(w in s for w in nb[v]))
    for _, v in cand:
        if not any(w in s for w in nb[v]):
            s.add(v)
    return sorted(s)


# ---------------------------------------------------------------- sources

def load_ebadi(base: Path, reg: Registry, rows: dict):
    import numpy as np
    fig3 = base / "Figure3_and_S15"
    for f in sorted(glob.glob(str(fig3 / "*_quera" / "seq_*_MIS_independent_set_sizes.npz"))):
        d = np.load(f)
        L = int(Path(f).parent.name.split("x")[0])
        seq = Path(f).name.split("_")[1]
        coords = list(zip(d["xs"].tolist(), d["ys"].tolist()))
        name = reg.add(f"ebadi22-L{L}-seq{seq}", coords, EBADI_DATA, "CC BY 4.0",
                       f"Ebadi et al. 2022, Fig. 3 data, {Path(f).parent.name}/{Path(f).name}")
        perm = reg.mapping(name, coords)
        adj = adjacency(reg.graph(name))
        for key, rid in (("rydberg_populations", "ebadi22-raw"), ("rydberg_populations_added", "ebadi22-postprocessed")):
            P = d[key]
            t = rows[rid].setdefault(name, Tally())
            for s in range(P.shape[1]):
                t.add([perm[i] for i in np.flatnonzero(P[:, s])], 1, adj)
    # Fig. 4: hard graphs, P_MIS only (no shots)
    fig4 = base / "Figure4_and_5_and_S18" / "exp_hard_graphs"
    for f in sorted(glob.glob(str(fig4 / "exp_*_opt_added_loss_rearrangement.npz"))):
        d = np.load(f)
        L = int(Path(f).name.split("_")[1].split("x")[0])
        for k, gi in enumerate(d["graph_indices"].tolist()):
            mask = d["graph_masks"][k]
            coords = [(i, j) for i in range(mask.shape[0]) for j in range(mask.shape[1]) if mask[i, j] > 0.5]
            assert len(coords) == int(d["number_of_nodes"][k]), f
            name = reg.add(f"ebadi22-L{L}-g{gi}", coords, EBADI_DATA, "CC BY 4.0",
                           f"Ebadi et al. 2022, Fig. 4 data, exp_hard_graphs/{Path(f).name}, graph {gi}")
            p = float(d["probs"][k].max())
            mis = int(d["MIS_sizes"][k])
            rows["ebadi22-fig4"][name] = dict(instance=name, solution="", size=mis if p > 0 else "",
                                              p_mis_reported=round(p, 5), mis_reported=mis)


def load_qredumis(base: Path, reg: Registry, rows: dict):
    exp = base / "results_experiments" / "quantum_informed_mis"
    hw = exp / "raw_results" / "QAA" / "QAA_hardware"
    jobs = []
    for d in sorted((hw / "testbed_instances_hardware").glob("atoms_*")) + \
            sorted((hw / "testbed_instances_hardware_hard").glob("atoms_*")):
        info = next(d.glob("*/info_problem_instance"))
        jobs.append((d.name, info, d / "counts_postprocessed.json"))
    for d in sorted(hw.glob("atoms_BMW2023_*")):
        sub = next(d.glob("*/"))
        jobs.append((d.name, sub / "info_problem_instance", sub / "results_postprocessed.json"))
    seen = set()
    for raw_name, info_p, counts_p in jobs:
        if not counts_p.exists():
            continue
        info = json.loads(info_p.read_text())
        info = json.loads(info) if isinstance(info, str) else info
        coords = [tuple(p) for p in info["atom_positions"]]
        if raw_name.startswith("atoms_BMW2023_"):
            nice = "aquila137-hp" + raw_name.split("_HP")[1]
            comment = f"Finzgar et al., PRR 6, 023063 (2024), graph {raw_name} as published by Schuetz et al. (qReduMIS)"
        else:
            L, seed = raw_name.split("_")[1][1:], raw_name.split("seed")[1]
            nice = f"qredumis-L{L}-s{seed}"
            comment = f"Schuetz et al. (qReduMIS) testbed graph {raw_name}"
        name = reg.add(nice, coords, "https://github.com/jpmorganchase/qredumis", "Apache-2.0", comment)
        if (name, raw_name) in seen:
            continue
        seen.add((name, raw_name))
        perm = reg.mapping(name, coords)
        g = reg.graph(name)
        adj = adjacency(g)
        data = json.loads(counts_p.read_text())
        sols = data["postprocessed_sols"] if isinstance(data, dict) else data
        # the fixup acts on the graph in the paper's own vertex order
        own_edges = king_edges(coords)
        t_raw = rows["schuetz26-qaa-raw"].setdefault(name, Tally())
        t_fix = rows["schuetz26-qaa-fixup"].setdefault(name, Tally())
        for s in sols:
            nodes, c = list(s["nodes"]), int(s["count"])
            t_raw.add([perm[v] for v in nodes], c, adj)
            t_fix.add([perm[v] for v in fixup_remove_with_check_and_add(own_edges, nodes)], c, adj)
        rows.setdefault("_raw_names", {})[name] = raw_name
    # qReduMIS P_MIS (reported): extensive benchmark (39 graphs) and Table I (4 graphs, P_MIS = 1.0)
    names = rows["_raw_names"]
    by_raw = {v: k for k, v in names.items()}
    for line in (exp / "main_results_extensive" / "extensive_benchmark_hardware.json").read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        raw = f"atoms_L{r['L']}_seed{r['seed']}"
        if raw not in by_raw:
            continue
        name = by_raw[raw]
        p = float(r["PMIS qReduMIS mean"])
        mis = json.loads((exp / "baseline_results" / f"{raw}.json").read_text())["|MIS|"]
        rows["schuetz26-qredumis"][name] = dict(instance=name, solution="", size="" if p == 0 else mis,
                                                p_mis_reported=p, mis_reported=mis,
                                                quantum_calls=r["quantum calls mean"])
    # Table I: qReduMIS reaches P_MIS = 1.0 on the four 137-vertex graphs; their independence numbers are
    # published by Perseguers (github.com/Gradiom/quantum, data/MIS_4_large_graphs.json)
    alpha137 = {"1.478": 45, "14.12": 47, "125": 46, "1435": 45}
    for raw, name in by_raw.items():
        if raw.startswith("atoms_BMW2023_"):
            mis = alpha137[raw.split("_HP")[1]]
            rows["schuetz26-qredumis"][name] = dict(instance=name, solution="", size=mis, p_mis_reported=1.0,
                                                    mis_reported=mis, quantum_calls="")


def load_juelich(base: Path, reg: Registry, rows: dict):
    probs = {}
    for f in sorted((base / "Data" / "Problems").glob("*.json")):
        p = json.loads(f.read_text())
        n = int(f.stem)
        probs[n] = p
    runs = {("quera_aquila", "QAA"): "rava25-aquila-qaa", ("quera_aquila", "QAOA"): "rava25-aquila-qaoa",
            ("pasqal_fresnel", "QAA"): "rava25-fresnel-qaa", ("pasqal_fresnel", "QAOA"): "rava25-fresnel-qaoa"}
    for (dev, proto), rid in runs.items():
        for f in sorted(glob.glob(str(base / "Data" / dev / proto / "*" / "*.json"))):
            n = int(Path(f).name.split("_")[0].split(".")[0])
            p = probs[n]
            coords = [tuple(c) for c in p["pos"]]
            assert sorted(map(tuple, (sorted(e) for e in p["edges"]))) == king_edges(coords), f"edges of {n}"
            name = reg.add(f"juelich25-dugg-{n}", coords, "https://github.com/alejomonbar/Benchmarking-neutral-atom-QPUs",
                           "no licence: not redistributed (fetched)",
                           f"Rava, Michielsen & Montanez-Barrera 2025, Data/Problems/{n}.json", redistribute=False)
            perm = reg.mapping(name, coords)
            adj = adjacency(reg.graph(name))
            d = json.loads(Path(f).read_text())
            if not d.get("samples"):  # a few files hold a job id with no result (e.g. Fresnel 17_t_3e-06)
                continue
            t = rows[rid].setdefault(name, Tally())
            for bits, c in d["samples"].items():
                t.add([perm[i] for i, ch in enumerate(bits) if ch == "1"], int(c), adj)


# Pelofske, arXiv:2611.40254v1, Table I (p. 5): density -> (MIS, D-Wave Advantage2_system1 largest valid
# independent set, D-Wave valid proportion, D-Wave valid count); 90,000 samples per instance
PELOFSKE_TABLE1 = {
    0.95: (64, 64, 0.1678, 10185), 0.85: (63, 63, 0.7719, 61225), 0.8: (62, 62, 0.9968, 83137),
    0.75: (62, 62, 0.9873, 85632), 0.7: (60, 60, 0.9977, 88036), 0.65: (60, 60, 0.9422, 82910),
    0.6: (56, 56, 0.9989, 87299), 0.55: (54, 54, 0.9997, 89200), 0.5: (53, 53, 0.9982, 89492)}


def load_pelofske(base: Path, reg: Registry, rows: dict):
    """graph_instances/256_1_<dropout>.graph (header "n,m,...", then 1-based edges "u,v") and
    Aquila_JSON_results/MIS_unit_disk_sampling_<T>_prob1_<dropout>_rep<k>[_rerun_2].json (Braket results:
    pre_sequence = atom loaded, post_sequence = 0 when the atom was excited to the Rydberg state)."""
    for f in sorted((base / "graph_instances").glob("256_1_*.graph")):
        drop = f.stem.split("_")[-1]
        dens = round(1 - float(drop), 2)
        lines = f.read_text().split()
        n = int(lines[0].split(",")[0])
        edges = sorted({tuple(sorted(int(x) - 1 for x in l.split(","))) for l in lines[1:]})
        assert len(edges) == int(lines[0].split(",")[1]), f
        name = reg.add_graph(f"pelofske26-n{n}-d{dens:g}", Graph(n, edges),
                             "https://doi.org/10.5281/zenodo.24664711", "CC BY 4.0",
                             f"Pelofske, arXiv:2611.40254 (2026), unit-disk graph of density {dens:g} "
                             f"(Zenodo 24664711, graph_instances/{f.name})")
        adj = adjacency(reg.graph(name))
        t = rows["pelofske26-aquila"].setdefault(name, Tally())
        for jf in sorted((base / "Aquila_JSON_results").glob(f"MIS_unit_disk_sampling_*_prob1_{drop}_rep*.json")):
            for shot in json.loads(jf.read_text())["shot_outputs"]:
                pre, post = shot["pre_sequence"], shot["post_sequence"]
                assert len(pre) == n, jf
                if not all(pre):          # an atom failed to load: the shot is not a sample of this graph
                    t.shots += 1
                    continue
                t.add([i for i in range(n) if post[i] == 0], 1, adj)
        mis, dw, prop, cnt = PELOFSKE_TABLE1[dens]
        rows["pelofske26-dwave"][name] = dict(instance=name, solution="", size=dw, mis_reported=mis,
                                              valid_share_reported=prop, valid_count_reported=cnt)


# ---------------------------------------------------------------- output

META = {
    "ebadi22-raw": dict(
        method="Quantum annealing, raw shots (Harvard/QuEra Rydberg array)", paradigm="quantum",
        authors=["S. Ebadi et al. (Harvard, MIT, QuEra)"], hardware="289-atom ⁸⁷Rb Rydberg array (Harvard/QuEra), 2021",
        budget="all shots of all sweeps of the graph", source="published samples, rechecked",
        link="https://arxiv.org/pdf/2202.09372v1#page=4", where="Fig. 3, p. 4 (arXiv v1); shots: Zenodo 10.5281/zenodo.6462687, Figure3_and_S15/*_quera",
        technology="neutral atoms (Rydberg)", reference=EBADI_DOI,
        note="Every measured configuration of the experiment of Fig. 3, as published, without the paper's "
             "post-processing: QvsC keeps the shots that are independent sets and reports the largest. A graph "
             "measured with several sweeps pools all of them."),
    "ebadi22-postprocessed": dict(
        method="Quantum annealing + the paper's classical post-processing (Harvard/QuEra)", paradigm="hybrid",
        authors=["S. Ebadi et al. (Harvard, MIT, QuEra)"], hardware="289-atom ⁸⁷Rb Rydberg array (Harvard/QuEra), 2021",
        budget="all shots of all sweeps of the graph", source="published samples, rechecked",
        link="https://arxiv.org/pdf/2202.09372v1#page=14", where="Fig. 3, p. 4; post-processing: Supplementary, Fig. S2 and text, pp. 13–14 (arXiv v1)",
        technology="neutral atoms (Rydberg)",
        note="The same shots after the paper's post-processing (array rydberg_populations_added: vertices in "
             "conflict removed, then free vertices added greedily). QvsC rechecks every corrected set."),
    "ebadi22-fig4": dict(
        method="Quantum annealing, optimised sweep + post-processing (Harvard/QuEra), hard graphs", paradigm="hybrid",
        authors=["S. Ebadi et al. (Harvard, MIT, QuEra)"], hardware="289-atom ⁸⁷Rb Rydberg array (Harvard/QuEra), 2021",
        budget="7 sweep durations", source="reported (paper)",
        link="https://arxiv.org/pdf/2202.09372v1#page=6", where="Fig. 4, p. 6 (arXiv v1); P_MIS: Zenodo 10.5281/zenodo.6462687, exp_hard_graphs/*_opt_added_loss_rearrangement",
        technology="neutral atoms (Rydberg)",
        note="No shots published for these graphs: at target when the published P_MIS (post-processed, best "
             "sweep duration) is above 0; otherwise the size reached is not known, so the row has no mean gap."),
    "schuetz26-qaa-raw": dict(
        method="QAA on QuEra Aquila, raw shots", paradigm="quantum",
        authors=["M. J. A. Schuetz et al. (AWS, JPMorgan Chase)"], hardware="QuEra Aquila (Amazon Braket)",
        budget="1,000 shots per graph", source="published samples, rechecked",
        link="https://arxiv.org/pdf/2503.12551v3#page=5", where="Table I, p. 5, and Fig. 3, p. 6 (arXiv v3); shots: github.com/jpmorganchase/qredumis, raw_results/QAA/QAA_hardware",
        technology="neutral atoms (Rydberg)",
        note="Shots with an atom-loading error are discarded by the authors; QvsC keeps the remaining shots that "
             "are independent sets and reports the largest."),
    "schuetz26-qaa-fixup": dict(
        method="QAA on QuEra Aquila + greedy fixup", paradigm="hybrid",
        authors=["M. J. A. Schuetz et al. (AWS, JPMorgan Chase)"], hardware="QuEra Aquila (Amazon Braket)",
        budget="1,000 shots per graph", source="published samples, rechecked",
        link="https://arxiv.org/pdf/2503.12551v3#page=5", where="Table I (QAA column), p. 5 (arXiv v3); fixup rule remove_with_check_and_add of the authors' code",
        technology="neutral atoms (Rydberg)",
        note="QvsC applies the authors' own fixup (remove one end of each conflicting edge, then add free vertices "
             "by increasing degree) to the published shots. On the four graphs of Table I this reproduces the "
             "published QAA P_MIS exactly (35.2%, 0.8%, 0.7%, 0%)."),
    "schuetz26-qredumis": dict(
        method="qReduMIS (reductions + QAA on QuEra Aquila)", paradigm="hybrid",
        authors=["M. J. A. Schuetz et al. (AWS, JPMorgan Chase)"], hardware="QuEra Aquila (Amazon Braket) + CPU",
        budget="20 classical shots", source="reported (paper)",
        link="https://arxiv.org/pdf/2503.12551v3#page=5", where="Table I, p. 5, and Fig. 3, p. 6 (arXiv v3); values: main_results_extensive/extensive_benchmark_hardware.json",
        technology="neutral atoms (Rydberg)",
        note="Exact classical reductions interleaved with Aquila runs that choose which vertices to fix. At target "
             "when the reported P_MIS is above 0. On 30 of the 39 graphs of the larger testbed the reductions "
             "alone solve the graph and the device is never called (quantum_calls = 0; Fig. 6, p. 13)."),
}
META["pelofske26-aquila"] = dict(
    method="Linear-ramp quantum annealing on QuEra Aquila, raw samples", paradigm="quantum",
    authors=["E. Pelofske (Los Alamos National Laboratory)"], hardware="QuEra Aquila",
    budget="40,000 shots per graph (4 annealing times × 10 × 1,000)", source="published samples, rechecked",
    link="https://arxiv.org/pdf/2611.40254v1#page=5", where="Table I, p. 5 (arXiv v1); shots: Zenodo 10.5281/zenodo.24664711, Aquila_JSON_results",
    reference="https://arxiv.org/abs/2611.40254", technology="neutral atoms (Rydberg)",
    note="Every published shot. Shots with an atom missing at loading or with two excited neighbours are not "
         "independent sets of the graph and are discarded; QvsC reports the largest of the rest. The paper uses "
         "no classical post-processing. Recomputed valid counts and largest sets equal Table I.")
META["pelofske26-dwave"] = dict(
    method="Linear-ramp quantum annealing on D-Wave Advantage2_system1 (minor-embedded), best sample", paradigm="quantum",
    authors=["E. Pelofske (Los Alamos National Laboratory)"], hardware="D-Wave Advantage2_system1 (Zephyr)",
    budget="90,000 samples per graph", source="reported (paper)",
    link="https://arxiv.org/pdf/2611.40254v1#page=5", where="Table I, p. 5 (arXiv v1)",
    reference="https://arxiv.org/abs/2611.40254", technology="quantum annealer (D-Wave)",
    note="Largest valid independent set sampled, as in Table I; samples with broken chains are discarded, with no "
         "other post-processing (p. 1 and p. 5). The samples are published (Zenodo 10.5281/zenodo.24664711, "
         "DWave_results, 10.9 GB) but QvsC has not rechecked them yet, so the row is reported.")
for dev, devname in (("aquila", "QuEra Aquila"), ("fresnel", "Pasqal Fresnel")):
    for proto, pname in (("qaa", "QAA"), ("qaoa", "QAOA")):
        META[f"rava25-{dev}-{proto}"] = dict(
            method=f"{pname} on {devname}, raw samples", paradigm="quantum",
            authors=["A. B. Rava, K. Michielsen, J. A. Montañez-Barrera (Jülich)"], hardware=devname,
            budget="all runs of the paper (3 days; 4 durations for QAA)", source="published samples, rechecked",
            link="https://arxiv.org/pdf/2511.22967v2#page=5", where="Table II, p. 5, and Figs. 4–5, p. 6 (arXiv v2); samples: github.com/alejomonbar/Benchmarking-neutral-atom-QPUs, Data/",
            technology="neutral atoms (Rydberg)",
            note="Every published sample, without the authors' greedy post-processing: QvsC keeps the samples that "
                 "are independent sets and reports the largest.")


def toml_value(v):
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ebadi", type=Path, required=True)
    ap.add_argument("--qredumis", type=Path, required=True)
    ap.add_argument("--juelich", type=Path, required=True)
    ap.add_argument("--pelofske", type=Path, help="extracted Zenodo record 24664711 (optional)")
    ap.add_argument("--commits", default="", help="provenance line written to every meta.toml")
    a = ap.parse_args(argv)
    reg = Registry()
    rows: dict = collections.defaultdict(dict)
    load_ebadi(a.ebadi, reg, rows)
    load_qredumis(a.qredumis, reg, rows)
    load_juelich(a.juelich, reg, rows)
    if a.pelofske:
        load_pelofske(a.pelofske, reg, rows)

    # instances
    INST_DIR.mkdir(parents=True, exist_ok=True)
    idx = {k: v for k, v in load_index().items() if v["family"] != FAMILY}
    best = collections.defaultdict(int)       # largest independent set found in the published shots
    claimed = collections.defaultdict(int)    # independence number stated by a paper (no solution file)
    for rid, per in rows.items():
        if rid.startswith("_"):
            continue
        for name, t in per.items():
            if isinstance(t, Tally):
                best[name] = max(best[name], len(t.best))
            elif t.get("mis_reported"):
                claimed[name] = max(claimed[name], int(t["mis_reported"]))
    fetch_list = []
    for name in reg.meta:
        g = reg.graph(name)
        m = reg.meta[name]
        path = INST_DIR / f"{name}.gph.gz"
        head = [m["comment"], f"source: {m['origin']}", f"licence: {m['license']}"]
        if name in reg.coords:
            head += ["graph: square-lattice sites, edges between nearest and diagonal neighbours",
                     "sites (vertex x y): " + " ".join(f"{i + 1}:{x},{y}" for i, (x, y) in enumerate(reg.coords[name]))]
        else:
            head += ["graph: unit-disk graph as published (edge list; atom positions not published)"]
        write_dimacs(g, path, head)
        if not m["redistribute"]:
            fetch_list.append(dict(name=name, sha256=graph_hash(g)))
        # target: the larger of the best set in the shots and the independence number stated by the paper;
        # the exact solvers of QvsC (CP-SAT, KaMIS branch-and-reduce) then prove or correct it
        bk = max(best[name], claimed[name])
        src = "literature samples" if best[name] >= claimed[name] else "literature (stated independence number)"
        idx[name] = dict(name=name, family=FAMILY, tracks=list(TRACKS), n=g.n, m=g.m, best_known=bk,
                         status="best-known", upper_bound=None, bound_source=[], record_source=src,
                         sha256=graph_hash(g), origin=m["origin"], license=m["license"])
    save_index(idx, INDEX)
    with open(INST_DIR / "FETCH.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["name", "sha256"], lineterminator="\n")
        w.writeheader()
        w.writerows(fetch_list)
    print(f"{len(reg.meta)} rydberg-udg instances ({len(fetch_list)} not redistributed)")

    # reference rows
    for rid, meta in META.items():
        per = rows.get(rid, {})
        if not per:
            print(f"{rid}: no data")
            continue
        out = []
        for name in sorted(per):
            r = per[name]
            if isinstance(r, Tally):
                r = r.row(name)
            out.append(r)
        fields = []
        for r in out:
            fields += [k for k in r if k not in fields]
        od = REF_DIR / rid
        od.mkdir(parents=True, exist_ok=True)
        with open(od / "results.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows(out)
        lines = ["# Written by problems/mis/scripts/import_rydberg.py; do not edit by hand.",
                 f"# {a.commits}".rstrip(), "[submission]"]
        lines += [f"{k} = {toml_value(v)}" for k, v in meta.items()]
        (od / "meta.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{rid}: {len(out)} instances")
    return 0


if __name__ == "__main__":
    sys.exit(main())
