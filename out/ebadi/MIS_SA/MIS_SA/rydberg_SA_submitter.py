from simulated_annealing import SimulatedAnnealingMIS, graph_from_xy
import numpy as np


def load_configurations(n, index, suboptimal):
    """
    Loads the MIS configurations or the MIS-1 configurations
    :param n: linear dimension of system
    :param index: graph index (0-999)
    :param suboptimal: True if returning MIS-1 configurations, False if MIS configurations
    :return: a NumPy array of shape (# configurations, number of nodes)
    """
    graph = np.reshape(np.loadtxt("configurations/mis_degeneracy_L%d.dat" % n)[index, 3:], (n, n), order='F')[::-1, ::-1]
    nv = int(np.sum(graph))
    C = int(np.ceil(nv / 64))
    if suboptimal:
        arr = np.fromfile("configurations/configurations_suboptimal_%dx%d_%s.dat" % (n, n, index), dtype="uint8")
    else:
        arr = np.fromfile("configurations/configurations_%dx%d_%s.dat" % (n, n, index), dtype="uint8")
    # the following two axes should be transformed to little endian
    # bit vector -> uint64 conversion is big endian
    # uint64 -> uint8 conversion is big endian
    res = np.unpackbits(arr).reshape(-1, C, 8, 8)[:, ::-1, ::-1, :].reshape(-1, C * 64)[:, (64 * C - nv):]
    sizes = res.sum(axis=1)
    np.testing.assert_allclose(sizes, sizes[0])
    return res  # in little endian format


def loadfile(graph_index, size):
    """Loads the graph format (mask), MIS size, MIS degeneracy, and other graph attributes into a dictionary."""
    graph_mask = np.reshape(np.loadtxt("configurations/mis_degeneracy_L%d.dat" % size)[graph_index, 3:],
                            (size, size), order='F')[::-1, ::-1].T.astype(bool)
    MIS_size = np.loadtxt("configurations/mis_degeneracy_L%d.dat" % size)[graph_index, 0].astype(int)
    degeneracy = np.loadtxt("configurations/mis_degeneracy_L%d.dat" % size)[graph_index, 1].astype(int)
    graph_data = {'graph_index': graph_index, 'MIS_size': MIS_size, 'degeneracy': degeneracy,
                  'side_length': size,
                  'graph_mask': graph_mask, 'number_of_nodes': int(np.sum(graph_mask))}
    return graph_data


if __name__ == '__main__':
    # Which graph we want to look at
    import sys
    # set graph size and index, depths to look at, and schedule type
    size = int(sys.argv[1])
    graph_index = int(sys.argv[2])
    depths = np.unique((10 ** np.linspace(.4, 4.0, 50)).astype(int))
    schedule = 'exp'

    graph_data = loadfile(graph_index, size)
    # Edges between 2NN, soft constraint
    graph, pos = graph_from_xy(np.argwhere(graph_data['graph_mask']), threshold=1e-6, label_node_by_xy=False,
                               visualize=False, B=863300 / (4.47) ** 6 / 11)
    graph_true, pos_true = graph_from_xy(np.argwhere(graph_data['graph_mask']), threshold=1,
                                         label_node_by_xy=False, visualize=False)
    # Collect data until we hit the time limit
    count = 0
    try:
        # Try to load configurations to compute Hamming distances
        configurations = load_configurations(size, graph_index, False)
        has_configurations = True
    except:
        has_configurations = False

    SA = SimulatedAnnealingMIS(graph, b=1, a=-1, use_weights=True, MIS_problem_graph=graph_true)
    while True:
        for (d, depth) in enumerate(depths):
            if count == 5:
                count = 0
                break
            postprocessed_IS, final_IS, final_depth, run_data = SA.anneal(
                depth_target=depth, update_rule=SA.step_rydberg,
                cool_after_sweep=False,
                return_run_data=True, Ti=0.31622776601683794, Tf=0.0610540229658533,
                greedy_add=True, schedule=schedule)
            energy = len(postprocessed_IS)
            ratio = energy / graph_data['MIS_size']
            prob = (energy == graph_data['MIS_size'])
            if has_configurations:
                # Try to compute Hamming distance to closest MIS
                solution = np.zeros(graph_data['number_of_nodes'], dtype=bool)
                for i in postprocessed_IS:
                    solution[i] = True
                hd = np.min(np.sum(np.logical_xor(configurations, solution), axis=-1)) / graph_data['number_of_nodes']
                print(size, graph_index, depth, ratio, prob, hd)
            else:
                print(size, graph_index, depth, ratio, prob)

            if prob == 1:
                count += 1
            else:
                count = 0
