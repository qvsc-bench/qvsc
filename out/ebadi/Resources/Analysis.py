#! /usr/bin/python
#
# Copyright (c) 2020 Ahmed Omran <aomran@fas.harvard.edu>
#
# Distributed under terms of the MIT license.

"""
Useful analysis functions
"""

import os
import scipy.stats
import numpy as np

def get_data_files(date, seq_number, path_dir):
    prefix = os.path.join(path_dir, "Data", date, "seq_%03d"%seq_number)
    data_summary = prefix + "_datasummary.npz"
    parameter_data = prefix + "_parameter_sweep_data.npz"
    config_file = prefix + "_config.txt"
    return data_summary, parameter_data, config_file

def load_parameters(filename):
    sweep_data = np.load(filename, allow_pickle=True)
    parameters = sweep_data["params"]
    return parameters

def load_config(filename):
    config_dict = {}
    with open(filename) as f:
        for line in f:
            (key, value) = line.split()
            try:
                config_dict[key] = eval(value)
            except:
                config_dict[key] = value
    return config_dict

def load_atom_presences(filename, config):
    data_summary = np.load(filename, allow_pickle=True)
    data = data_summary["data"]
    presences = data[()]["atoms_present"]

    num_cols = config["num_cols"]
    num_rows = config["num_rows"]
    num_images_per_sequence = config["num_images_per_sequence"]
    num_repetitions = np.shape(presences)[2]

    presences_reshaped = presences.reshape(num_cols, num_rows,
                                           num_images_per_sequence,
                                           num_repetitions)
    return presences_reshaped

def get_rydberg_populations(presences):
    rydberg_populations = presences[:, :, -2, :] * (1 - presences[:, :, -1, :])
    return rydberg_populations

def get_desired_filling(presences):
    post_rearrangement = presences[:, :, -2, :]
    desired_filling = np.round(np.mean(post_rearrangement, axis=2)).astype(int)
    return desired_filling

def get_rydberg_per_parameter(presences, parameters, postselect=False):

    rydberg_populations = get_rydberg_populations(presences)
    desired_filling = get_desired_filling(presences)
    rydberg_populations_target = rydberg_populations[desired_filling > 0]
    
    num_repetitions = np.shape(presences)[-1]
    repetitions_per_parameter = int(num_repetitions / len(parameters))

    rearrangement_success = np.zeros(num_repetitions)
    for repetition in range(num_repetitions):
        if postselect:
            rearrangement_success[repetition] = presences[:, :, -2, :][desired_filling > 0 , repetition].all()
        else:
            rearrangement_success[repetition] = 1

    rydberg_per_parameter = np.zeros([len(rydberg_populations_target), len(parameters)])
    rydberg_per_parameter_error = np.zeros([len(rydberg_populations_target), len(parameters), 2])

    successful_repetitions_per_parameter = np.zeros(len(parameters))
    
    for ind in range(len(parameters)):
        presences_for_this_parameter =\
            presences[:, :, -2, ind * repetitions_per_parameter : (ind + 1) * repetitions_per_parameter]
        rydberg_for_this_parameter =\
            rydberg_populations[:, :, ind * repetitions_per_parameter : (ind + 1) * repetitions_per_parameter]
        successful_repetitions_for_this_parameter =\
            (rearrangement_success[ind * repetitions_per_parameter : (ind + 1) *\
                repetitions_per_parameter]).astype(bool)

        successful_repetitions_per_parameter[ind] = np.sum(successful_repetitions_for_this_parameter)

        total_starting_atoms_for_this_parameter = np.sum(presences_for_this_parameter)
        rydberg_for_this_parameter_postselect = rydberg_for_this_parameter[:, :, successful_repetitions_for_this_parameter][desired_filling > 0, :]

        rydberg_per_parameter[:, ind] = np.mean(rydberg_for_this_parameter_postselect, axis=1)
        rydberg_per_parameter_error[:, ind, :] =\
            clopper_pearson_intervals(np.sum(rydberg_for_this_parameter_postselect),
                                      total_starting_atoms_for_this_parameter)

    return rydberg_per_parameter, rydberg_per_parameter_error

def clopper_pearson_intervals(k, n, alpha=0.32):
    lo = scipy.stats.beta.ppf(alpha / 2, k, n - k + 1)
    hi = scipy.stats.beta.ppf(1 - alpha / 2, k + 1, n - k)
    if np.isnan(lo):
        lo = 0.
    if np.isnan(hi):
        hi = 1.
    average = k/n
    return [average-lo, hi-average]

def get_trap_coordinates(presences):
    desired_filling = get_desired_filling(presences)
    trap_coordinates = np.array(np.nonzero(desired_filling)).T.astype(float)
    return trap_coordinates

def get_sublattice_indices(trap_coordinates, geometry):
    """ 'geometry' refers to functions like OneD, Honeycomb, etc"""
    coordinates = geometry(trap_coordinates)
    sublattice_A_index = (coordinates == 0)
    sublattice_B_index = (coordinates != 0)
    return sublattice_A_index, sublattice_B_index

def get_sublattice_populations(presences, parameters, geometry):
    trap_coordinates = get_trap_coordinates(presences)
    rydberg_per_parameter, rydberg_per_parameter_error =\
        get_rydberg_per_parameter(presences, parameters)
    
    sublattice_A_index, sublattice_B_index = get_sublattice_indices(trap_coordinates, geometry)
    sublattice_A = np.mean(rydberg_per_parameter[sublattice_A_index].T, axis=-1)
    sublattice_B = np.mean(rydberg_per_parameter[sublattice_B_index].T, axis=-1)
    sublattice_A_error = np.mean(rydberg_per_parameter_error[sublattice_A_index].T, axis=-1)
    sublattice_B_error = np.mean(rydberg_per_parameter_error[sublattice_B_index].T, axis=-1)
    return sublattice_A, sublattice_B, sublattice_A_error, sublattice_B_error


def oneD(trap_coordinates):
    coordinates = np.copy(trap_coordinates)
    coordinates[:, 0] -= np.mean(coordinates[:, 0])
    coordinates[:, 1] -= np.mean(coordinates[:, 1])
    if (np.mod(coordinates[:, 0], 2) == 0).all():
        coordinates[:, 0] /= 2

    output = np.mod(coordinates[:, 0], 2)
    return output

def square(trap_coordinates):
    coordinates = np.copy(trap_coordinates)
    coordinates[:, 0] -= np.mean(coordinates[:, 0])
    coordinates[:, 0] /= 2
    coordinates[:, 1] -= np.mean(coordinates[:, 1])

    output = np.mod(coordinates[:, 0] + coordinates[:, 1], 2)
    return output

def lieb(trap_coordinates):
    return np.mod(square(trap_coordinates) + 1, 2)

def honeycomb(trap_coordinates):
    coordinates = np.copy(trap_coordinates)
    coordinates[:, 0] /= 2
    coordinates[:, 1] *= np.sqrt(3)/2
    coordinates = coordinates - coordinates[0, :]

    a1 = np.array([3/2, np.sqrt(3)/2])
    a2 = np.array([3/2, -np.sqrt(3)/2])

    tau = -np.array([1, 0])
    coordinates_plus_tau = coordinates + tau

    a1a2 = np.matmul(a1, a2)
    a1a1 = np.matmul(a1, a1)
    a2a2 = np.matmul(a2, a2)

    a1v = np.matmul(a1, coordinates.T)
    a2v = np.matmul(a2, coordinates.T)
    a1v_plus_tau = np.matmul(a1, coordinates_plus_tau.T)
    a2v_plus_tau = np.matmul(a2, coordinates_plus_tau.T)

    n1 = (a1v * a2a2 - a2v * a1a2) / (a1a1 * a2a2 - a1a2**2)
    n2 = (a2v * a1a1 - a1v * a1a2) / (a1a1 * a2a2 - a1a2**2)
    n1_plus_tau = (a1v_plus_tau * a2a2 - a2v_plus_tau * a1a2) / (a1a1 * a2a2 - a1a2**2)
    n2_plus_tau = (a2v_plus_tau * a1a1 - a1v_plus_tau * a1a2) / (a1a1 * a2a2 - a1a2**2)

    coordinates_n1n2 = np.round(np.array([n1, n2, np.zeros(len(n1))]).T, 6)
    coordinates_n1n2_plus_tau = np.round(np.array([n1_plus_tau, n2_plus_tau, np.ones(len(n1))]).T, 6)

    bool_n1n2 = (np.remainder(coordinates_n1n2, 1) < 1e-5)
    bool_n1n2_plus_tau = (np.remainder(coordinates_n1n2_plus_tau, 1) < 1e-5)
    add_site = np.array([bool_n1n2[:, 0]]*3).T
    add_site_plus_tau = np.array([bool_n1n2_plus_tau[:, 0]]*3).T
    coordinates_n1n2_total = np.round(add_site * coordinates_n1n2 +\
        add_site_plus_tau * coordinates_n1n2_plus_tau).astype(int)

    coordinates_n1n2_pos = np.array(coordinates_n1n2_total)

    output = coordinates_n1n2_pos[:, 2]
    return output

def decorated_honeycomb(trap_coordinates):
    coordinates = np.copy(trap_coordinates)
    coordinates[:, 0] -= np.mean(coordinates[:, 0])
    coordinates[:, 0] /= 2
    coordinates[:, 1] -= np.mean(coordinates[:, 1])

    coordinates_int = coordinates / 1.5
    output = np.round(np.mod(coordinates_int[:, 0], 1), 2)
    # coordinates_int[:, 1] *= np.sqrt(3)/2
    return output
