import numpy as np
import networkx as nx
import random
import matplotlib.pyplot as plt
from itertools import combinations


def max_degree(graph):
    """
    :param graph: non-null and non-oriented networkx type graph to analyze.
    :return: list of nodes of this graph with maximum degree; 0 if the graph has no nodes; -1 if the graph is disconnected;
    """
    if len(graph.nodes) == 0:
        return 0
    # graph.degree -> [(<node>, <grade>), ...]
    max_grade = max(graph.degree, key=lambda x: x[1])[1]

    return [node[0] for node in graph.degree if node[1] == max_grade]


def greedy_remove(graph, IScandidate):
    """ Greedily remove IS violations (by descending order of nodes involved 
    in most number of violations, breaking ties randomly)

    :param graph: Graph for which the MIS problem is defined
    :param IScandidate: a list of nodes in the graph as a candidate for IS
    :return: a set of nodes corresponding to a valid independent set
    """
    input_graph = graph.subgraph(IScandidate).copy()
    n_removed = 0
    while input_graph.number_of_edges() > 0:
        maxdegnodes = max_degree(input_graph)
        v = random.choice(maxdegnodes)
        input_graph.remove_node(v)
        n_removed += 1

    IS = set(input_graph.nodes)

    return IS


def greedy_remove_and_add(graph, IScandidate):
    """ Greedily remove IS violations (by descending order of nodes involved 
    in most number of violations), and greedily adding nodes back into the IS

    :param graph: Graph for which the MIS problem is defined
    :param IScandidate: a list of nodes in the graph as a candidate for IS
    :return: a set of nodes corresponding to a valid independent set
    :return: number of nodes removed in the greedy removal
    :return: number of nodes added in the final step of greedy addition
    """
    input_graph = graph.subgraph(IScandidate).copy()
    n_removed = 0
    while input_graph.number_of_edges() > 0:
        maxdegnodes = max_degree(input_graph)
        v = random.choice(maxdegnodes)
        input_graph.remove_node(v)
        n_removed += 1
    IS = set(input_graph.nodes)
    ISc = [v for v in graph.nodes if v not in IS]
    ISc = sorted(ISc, key=lambda x: graph.degree(x))
    n_added = 0
    for v in ISc:
        if len(IS.intersection(graph.neighbors(v))) == 0:
            IS.add(v)
            n_added += 1
    return IS, n_removed, n_added


def graph_from_xy(xy, B=863300 / 4.47 ** 6 / 11, alpha=6, threshold=1e-8,
                  label_node_by_xy=True, visualize=False):
    """ Create a networkx.Graph object from xy-coordinates
    where the edge weights correspond to
            B / ||r_i - r_j||^alpha
    
    Arguments:
        xy = an n-by-2 matrix of xy-coordinates
        B = Blockade interaction at unit distance. We take V0, divide by 1/r**6, and divide by 11 (final detuning)
        alpha = power parameter in interaction strength.
                Reduces to unit step function if alpha = float('inf')
        threshold = the minimum value of a edge
                weight to be counted as an edge (default: 1e-8)
        label_node_by_xy = True if the nodes are labelled by their (x,y)
                coordinates, or False if nodes are indexed by integers
        
    Returns:
        graph = a networkx.Graph
        pos = a position dictionary {node: xy(node)}
    """
    n, d = xy.shape
    assert d == 2  # should be 2D coordinates

    def interaction(displacement):
        distnorm = np.linalg.norm(displacement)
        if alpha < float('inf'):
            return B / distnorm ** alpha
        elif distnorm <= 1:
            return B
        else:
            return 0

    if label_node_by_xy:
        nodelist = [(xy[i, 0], xy[i, 1]) for i in range(n)]
        pos = {v: v for v in nodelist}
    else:
        nodelist = np.arange(n)
        pos = {i: (xy[i, 0], xy[i, 1]) for i in nodelist}

    graph = nx.Graph()
    graph.add_nodes_from(nodelist)
    for i in range(n - 1):
        for j in range(i + 1, n):
            temp = interaction(xy[i] - xy[j])
            if temp >= threshold:
                graph.add_edge(nodelist[i], nodelist[j], weight=temp)
    if visualize:
        plt.figure(figsize=(7, 7))
        nx.draw_networkx(graph, pos=pos,
                         labels={}, node_size=20, node_color='r')
        plt.show()

    return graph, pos


class SimulatedAnnealingMIS():
    def __init__(self, graph, a=-1, b=1.01, thresh=1e9,
                 use_weights=False, MIS_problem_graph=None):
        self.graph = graph
        self.nodes = sorted(list(graph.nodes))
        self.N = len(self.nodes)

        # internal states of the annealing process
        self.IS = set()
        self.IS_bitarr = {}
        self.IS_length = 0
        self.obj = 0
        self.best_obj = 0
        self.free_nodes = set()

        # a = chemical potential (i.e. single-site energy)
        self.a = a

        # b = blockade energy
        self.b = b

        # maximum number of single spin updates to do
        self.thresh = thresh

        # whether or not the edge weights of the graph
        # are used for calculating the objective function
        # If True, then blockade energy = b * edge_weights
        self.use_weights = use_weights

        if MIS_problem_graph is None:
            MIS_problem_graph = graph

        self.MIS_problem_graph = MIS_problem_graph

        self.steps = None

    def compute_objective(self, IS):
        IS = set(IS).intersection(set(self.graph.nodes))
        objective = self.a * len(IS)

        for u, v in combinations(IS, 2):
            if self.graph.has_edge(u, v):
                if self.use_weights:
                    objective += self.b * self.graph[u][v]['weight']
                else:
                    objective += self.b
        return objective

    def step(self, T, node=None, save_step=False, step_number=None):
        """ perform a single spin update

        T = current temperature
        node = node to update (or None if wants to choose 
                               a node at random)
        """
        new_length = self.IS_length
        obj2 = self.obj

        if node is None:
            node = self.nodes[np.random.randint(0, len(self.nodes))]

        if self.IS_bitarr[node] == 0:
            self.IS_bitarr[node] = 1
            obj2 += self.a
            for q in self.graph.neighbors(node):
                if self.IS_bitarr[q] == 1:
                    if self.use_weights:
                        obj2 += self.b * self.graph[node][q]['weight']
                    else:
                        obj2 += self.b
            new_length += 1
        else:
            self.IS_bitarr[node] = 0
            new_length -= 1
            obj2 -= self.a
            for q in self.graph.neighbors(node):
                if self.IS_bitarr[q] == 1:
                    if self.use_weights:
                        obj2 -= self.b * self.graph[node][q]['weight']
                    else:
                        obj2 -= self.b

        delta = obj2 - self.obj

        if delta < 0:
            p_acc = 1
        else:
            p_acc = min(1, np.exp(-delta / T))

        accept = np.random.binomial(1, p_acc)

        if accept == 1:
            self.IS_length = new_length
            self.obj = obj2
        else:
            # Revert to previous configuration
            self.IS_bitarr[node] = 1 - self.IS_bitarr[node]

        if save_step:
            try:
                self.steps[step_number, 0] = node
                self.steps[step_number, 1] = accept
            except IndexError:
                self.steps = np.concatenate([self.steps, np.array([[node, accept]])], axis=0)

    def step_rydberg(self, T, node=None, save_step=False, step_number=None):
        """ perform a single spin update

        T = current temperature
        node = node to update (or None if wants to choose
                               a node at random)
        """
        verbose = False
        new_length = self.IS_length
        obj2 = self.obj
        candidates = []
        # we want a set

        # select a node to flip
        for node in self.IS_bitarr:
            if self.IS_bitarr[node] == 1:
                candidates.append(node)
            else:
                # Check if free
                free = True
                for u in self.MIS_problem_graph.neighbors(node):
                    if self.IS_bitarr[u] == 1:
                        free = False
                if free:
                    candidates.append(node)
        node = candidates[np.random.randint(0, len(candidates))]
        if self.IS_bitarr[node] == 0:
            # if not in the independent set, try to add spin
            self.IS_bitarr[node] = 1
            obj2 += self.a
            for q in self.graph.neighbors(node):
                if self.IS_bitarr[q] == 1:
                    if self.use_weights:
                        obj2 += self.b * self.graph[node][q]['weight']
                    else:
                        obj2 += self.b
            new_length += 1
            if verbose:
                print('attempting add', node)
        else:
            # try to spin exchange
            # first remove the node
            neighbors = list(self.MIS_problem_graph.neighbors(node))
            for neighbor in neighbors:
                # check if it is a valid spin exchange, if not then remove
                if self.IS_bitarr[neighbor] == 1:
                    neighbors.remove(neighbor)
                else:
                    for u in self.MIS_problem_graph.neighbors(neighbor):
                        if self.IS_bitarr[u] == 1 and u != node:
                            # remove from candidates
                            neighbors.remove(neighbor)
                            break
            while len(neighbors) > 6:
                neighbors.pop(np.random.randint(0, len(neighbors)))
            neighbors = neighbors + [None]*(6-len(neighbors))
            chosen_neighbor = np.random.choice(neighbors)
            if chosen_neighbor is not None:
                if self.IS_bitarr[chosen_neighbor] == 0:
                    if verbose:
                        print('attempting exchange', node, chosen_neighbor)
                    self.IS_bitarr[node] = 0
                    self.IS_bitarr[chosen_neighbor] = 1
                    # add blockade penalties from the new chosen node
                    for u in self.graph.neighbors(chosen_neighbor):
                        if self.IS_bitarr[u] == 1:
                            if self.use_weights:
                                obj2 += self.b * self.graph[chosen_neighbor][u]['weight']
                            else:
                                obj2 += self.b

                    # remove blockade penalties from the previous node
                    for u in self.graph.neighbors(node):
                        if self.IS_bitarr[u] == 1 and u != chosen_neighbor:
                            if self.use_weights:
                                obj2 -= self.b * self.graph[node][u]['weight']
                            else:
                                obj2 -= self.b
                else:
                    chosen_neighbor = None
                    # Try to remove the node
                    self.IS_bitarr[node] = 0
                    new_length -= 1
                    obj2 -= self.a
                    for q in self.graph.neighbors(node):
                        if self.IS_bitarr[q] == 1:
                            if self.use_weights:
                                obj2 -= self.b * self.graph[node][q]['weight']
                            else:
                                obj2 -= self.b
                    if verbose:
                        print('attempting removal', node)
            else:
                if verbose:
                    print('attempting removal', node)
                self.IS_bitarr[node] = 0
                new_length -= 1
                obj2 -= self.a
                for q in self.graph.neighbors(node):
                    if self.IS_bitarr[q] == 1:
                        if self.use_weights:
                            obj2 -= self.b * self.graph[node][q]['weight']
                        else:
                            obj2 -= self.b
        delta = obj2 - self.obj

        if delta < 0:
            p_acc = 1
        else:
            p_acc = min(1, np.exp(-delta / T))

        accept = np.random.binomial(1, p_acc)
        if verbose:
            print(accept, delta)
        if accept == 1:
            self.IS_length = new_length
            self.obj = obj2

        else:
            if self.IS_bitarr[node] == 0 and chosen_neighbor is not None:
                # we also need to flip back the chosen node
                self.IS_bitarr[chosen_neighbor] = 0
            # Revert to previous configuration
            self.IS_bitarr[node] = 1 - self.IS_bitarr[node]

        if save_step:
            try:
                self.steps[step_number, 0] = node
                self.steps[step_number, 1] = accept
            except IndexError:
                self.steps = np.concatenate([self.steps, np.array([[node, accept]])], axis=0)

    def step_spin_exchange(self, T, node=None, save_step=False, step_number=None):
        """ perform a single spin update

        T = current temperature
        node = node to update (or None if wants to choose
                               a node at random)
        """
        verbose = False
        new_length = self.IS_length
        obj2 = self.obj
        p_add = 1
        p_remove = 0#0.1
        no_move = False
        add = False
        remove = False
        if self.IS_bitarr[node] == 0:
            # with probability p_add, try to add a node
            add = np.random.binomial(1, p_add)
            if add:
                # if not in the independent set, try to add spin
                self.IS_bitarr[node] = 1
                obj2 += self.a
                for q in self.graph.neighbors(node):
                    if self.IS_bitarr[q] == 1:
                        if self.use_weights:
                            obj2 += self.b * self.graph[node][q]['weight']
                        else:
                            obj2 += self.b
                new_length += 1
                if verbose:
                    print('attempting add', node)
            else:
                if verbose:
                    print('failed add')
                # attempt spin exchange
                neighbors = list(self.MIS_problem_graph.neighbors(node))
                neighbors = neighbors + [None] * (8 - len(neighbors))
                chosen_neighbor = np.random.choice(neighbors)
                if chosen_neighbor is not None:
                    if self.IS_bitarr[chosen_neighbor] == 1:
                        # otherwise, we do nothing
                        if verbose:
                            print('attempting exchange', node, chosen_neighbor)
                        self.IS_bitarr[node] = 1
                        self.IS_bitarr[chosen_neighbor] = 0
                        # add blockade penalties for the current node
                        for u in self.graph.neighbors(node):
                            if self.IS_bitarr[u] == 1:
                                if self.use_weights:
                                    obj2 += self.b * self.graph[node][u]['weight']
                                else:
                                    obj2 += self.b

                        # remove blockade penalties from the chosen neighbor
                        for u in self.graph.neighbors(chosen_neighbor):
                            if self.IS_bitarr[u] == 1 and u != node:
                                if self.use_weights:
                                    obj2 -= self.b * self.graph[chosen_neighbor][u]['weight']
                                else:
                                    obj2 -= self.b
                else:
                    no_move = True
        else:
            # try to spin exchange
            # first remove the node
            remove = np.random.binomial(1, p_remove)
            if remove:
                print('remove')
                # if not in the independent set, try to add spin
                self.IS_bitarr[node] = 0
                obj2 -= self.a
                for q in self.graph.neighbors(node):
                    if self.IS_bitarr[q] == 1:
                        if self.use_weights:
                            obj2 -= self.b * self.graph[node][q]['weight']
                        else:
                            obj2 -= self.b
                new_length -= 1
                if verbose:
                    print('attempting removal', node)
            else:
                # attempt spin exchange
                neighbors = list(self.MIS_problem_graph.neighbors(node))
                neighbors = neighbors + [None]*(8-len(neighbors))
                chosen_neighbor = np.random.choice(neighbors)
                if chosen_neighbor is not None:
                    if self.IS_bitarr[chosen_neighbor] == 0:
                        # otherwise, we do nothing
                        if verbose:
                            print('attempting exchange', node, chosen_neighbor)
                        self.IS_bitarr[node] = 0
                        self.IS_bitarr[chosen_neighbor] = 1
                        # add blockade penalties from the new chosen node
                        for u in self.graph.neighbors(chosen_neighbor):
                            if self.IS_bitarr[u] == 1:
                                if self.use_weights:
                                    obj2 += self.b * self.graph[chosen_neighbor][u]['weight']
                                else:
                                    obj2 += self.b

                        # remove blockade penalties from the previous node
                        for u in self.graph.neighbors(node):
                            if self.IS_bitarr[u] == 1 and u != chosen_neighbor:
                                if self.use_weights:
                                    obj2 -= self.b * self.graph[node][u]['weight']
                                else:
                                    obj2 -= self.b
                else:
                    no_move = True
        if not no_move:
            delta = obj2 - self.obj

            if delta < 0:
                p_acc = 1
            else:
                p_acc = min(1, np.exp(-delta / T))

            accept = np.random.binomial(1, p_acc)
            #print(delta, accept)
            if verbose:
                print(accept, delta)
            if accept == 1:
                self.IS_length = new_length
                self.obj = obj2
                #print(self.IS_length)
            else:
                if add:
                    self.IS_bitarr[node] = 0
                elif remove:
                    self.IS_bitarr[node] = 1
                else:
                    # we have spin exchanged
                    self.IS_bitarr[node] = 1-self.IS_bitarr[node]
                    self.IS_bitarr[chosen_neighbor] = 1-self.IS_bitarr[chosen_neighbor]

            if save_step:
                try:
                    self.steps[step_number, 0] = node
                    self.steps[step_number, 1] = accept
                except IndexError:
                    self.steps = np.concatenate([self.steps, np.array([[node, accept]])], axis=0)

    def anneal(self, Ti=3, Tf=1e-3, depth_target=100, schedule='exp', track_depths=None, update_rule = None,
               cool_after_sweep=True, greedy_add=False, verbose=False, return_run_data=False, track_steps=False):
        """
        Arguments:
            Ti = initial temperature
            Tf = final temperature
            depth_target = target depth (i.e. # spin updates / system size)
            schedule = either 'exp' for exponential schedule, or linear otherwise
            cool_after_sweep = True (default) if temperature change only after each sweep
                across the system, False if temperature change after every single update
            greedy_add = True if using greedy_remove_and_add() for postprocessing,
                and False (default) if using greedy_remove() only
        """
        if update_rule is None:
            update_rule = self.step
        if track_steps:
            self.steps = np.ones((depth_target * self.N, 2), dtype=int)*np.nan

        # reset internal state
        self.IS = set()
        self.IS_length = 0
        self.IS_bitarr = {}
        x = lambda t: 1 if t in self.IS else 0
        self.IS_bitarr = {k: x(k) for k in self.nodes}

        # objective function (trying to minimize)
        self.obj = 0  # same as self.compute_objective(self.IS)
        self.best_obj = self.obj

        # Keep track of the number of attempted spin flips
        n_updates = 0  # number of single spin flip attempts

        if cool_after_sweep:
            alpha = np.exp(np.log(Tf / Ti) / (depth_target - 1))
            delta_T = (Ti - Tf) / (depth_target - 1)
        else:
            alpha = np.exp(np.log(Tf / Ti) / (depth_target * self.N-1))
            delta_T = (Ti - Tf) / (depth_target * self.N -1)

        if verbose:
            if schedule == 'exp':
                print('exponential anneal schedule:')
                print('   Ti = %0.2e, Tf = %0.2e, alpha=%0.6f'
                      % (Ti, Tf, alpha))
            if schedule == 'lin':
                print('linear anneal schedule:')
                print('   Ti = %0.2e, Tf = %0.2e, dT=%0.6f'
                      % (Ti, Tf, delta_T))

        mynodelist = self.nodes.copy()
        if schedule == 'const':
            assert Ti == Tf
        track_depths_states = []
        T = Ti

        for d in range(depth_target):
            if track_depths is not None:
                if d+1 in track_depths:
                    IS = [k for k in self.IS_bitarr if self.IS_bitarr[k] == 1]
                    if greedy_add:
                        IS, n_removed, n_added = greedy_remove_and_add(self.MIS_problem_graph, IS)
                    else:
                        IS = greedy_remove(self.MIS_problem_graph, IS)
                    track_depths_states.append(IS)
            np.random.shuffle(mynodelist)
            # perform a sweep
            for v in mynodelist:
                update_rule(T, node=v, save_step=track_steps, step_number=n_updates)

                n_updates += 1
                if self.obj < self.best_obj:
                    self.best_obj = self.obj

                if not cool_after_sweep:
                    if schedule == 'exp':
                        T *= alpha
                    elif schedule == 'lin':  # linear
                        T -= delta_T
                    elif schedule == 'const':
                        T = Tf
            if cool_after_sweep:
                if schedule == 'exp':
                    T *= alpha
                else:  # linear schedule
                    T -= delta_T

            if n_updates > self.thresh:
                break

        depth = n_updates / self.N

        # output the results
        self.IS = [k for k in self.IS_bitarr if self.IS_bitarr[k] == 1]
        IS_before_greedy = self.IS.copy()

        if greedy_add:
            self.IS, n_removed, n_added \
                = greedy_remove_and_add(self.MIS_problem_graph, self.IS)
            if verbose:
                print('Greedy postprocessing removed %d and added %d nodes'
                      % (n_removed, n_added))
        else:
            self.IS = greedy_remove(self.MIS_problem_graph, self.IS)
            n_removed = len(IS_before_greedy) - len(self.IS)
            if verbose:
                print('Greedy postprocessing removed %d nodes' % n_removed)

        if verbose:
            print('Final IS size = %d, final obj = %0.4f, best obj = %0.4f'
                  % (len(self.IS), self.obj, self.best_obj))
        if return_run_data:
            if greedy_add:
                post_processing = 'ra'
            else:
                post_processing = 'r'
            if schedule == 'exp':
                schedule = 'e'
            else:
                schedule = 'l'
            if track_steps:
                where_not_nan = np.argwhere(1 - np.isnan(self.steps)).T
                self.steps = self.steps[where_not_nan[0], where_not_nan[1]].reshape((-1, 2))

            else:
                self.steps= None

            run_data = {'depth': depth, 't_i': Ti, 't_f': Tf, 'updates': self.steps,
                        'schedule': schedule,
                        'final_state': np.array(IS_before_greedy, dtype=int),
                        'final_state_post_processed': np.sort([k for k in self.IS]),
                        'post_processing': post_processing, 'blockade_energy': self.b,
                        'cool_after_sweep': cool_after_sweep, 'track_depths_states': track_depths_states}
            return self.IS, IS_before_greedy, depth, run_data
        return self.IS, IS_before_greedy, depth

