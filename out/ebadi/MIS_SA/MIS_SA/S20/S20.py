from scipy.optimize import curve_fit
import numpy as np
import matplotlib.pyplot as plt
import scipy.optimize
import scipy.ndimage
import matplotlib as mpl

mpl.rcParams['axes.linewidth'] = 1.5
tex_fonts = {
    # Use LaTeX to write all text
    "text.usetex": True,
    "font.family": 'sans-serif',  # Helvetica Neue',
    'font.sans-serif': "Helvetica",
    # Use 10pt font in plots, to match 10pt font in document
    "axes.labelsize": 14,
    "font.size": 12,
    # Make the legend/label fonts a little smaller
    "legend.fontsize": 12,
    "xtick.labelsize": 12,
    "ytick.labelsize": 12
}

plt.rcParams.update(tex_fonts)


def dtprob(probs, depths, threshold):
    """Depth to approximation ratio set by threshold. Uses a linear interpolation."""
    dtprob_g = np.inf
    err = np.inf
    probs[np.isnan(probs)] = 0
    if np.min(probs) <= threshold <= np.max(probs):
        # First we want to take our ratios, and cut off the "uptick" at the end due to noise so our solution isn't in
        # that range of depths.
        # cutoff = np.argmax(probs) + 1
        # probs = probs[:cutoff]
        # depths = depths[:cutoff]
        # depths_interp = np.linspace(np.min(depths), np.max(depths), 10000)
        # dtprob_g = depths_interp[np.argmin(np.abs(np.interp(depths_interp, depths, probs - threshold)))]
        # return mean value
        ind = np.argmax(probs > threshold)
        dtprob_g = (depths[ind] + depths[ind - 1]) / 2
        err = (depths[ind] - depths[ind - 1]) / 2
        # dtprob_g = np.logical_and(, probs <=threshold)
        # dtprob_g = depths_interp[np.argmin(np.abs(np.interp(depths_interp, depths, probs - threshold)))]
    return dtprob_g, err


def S20():
    markers = ['o', 's', '^', 'D']
    sizes = [7, 8, 9, 10]
    target = 0.6
    target_depth = 100
    fig, axs = plt.subplot_mosaic([['b', 'c'], ['d', 'e']], constrained_layout=True,
                                  figsize=(7, 5))
    xs_annealing_dt = []
    ys_annealing_dt = []
    xs_annealing_pmis = []
    ys_annealing_pmis = []
    ys_err = []
    ys_err_pmis = []
    for (i, size) in enumerate(sizes):
        annealing_data = np.load(
            'data/annealing_{}x{}_{}_se.npz'.format(sizes[i], sizes[i], 'vanilla'))
        for (j, graph_index) in enumerate(annealing_data['graph_indices']):
            mis, misminusone = annealing_data['degeneracies'][j], annealing_data['misminusone_degeneracies'][j]
            ratio = misminusone / (mis * annealing_data['MIS_sizes'][j])
            target_ind_annealing = np.argmin(np.abs(annealing_data['depths'] - target_depth))
            dt, err = dtprob(annealing_data['probs'][j], annealing_data['depths'], target)
            if not np.isinf(dt):
                xs_annealing_dt.append(ratio)
                ys_annealing_dt.append(dt)

                ys_err.append(err)
                axs['b'].errorbar(ratio, dt, yerr=err, markersize=6, mew=1.5, alpha=.7,
                                  color='#4BC0D9', markeredgecolor='#1D7387', marker=markers[i], zorder=0.7)
            prob = np.nanmax(annealing_data['probs'][j][:target_ind_annealing + 1])
            if not np.isnan(prob):
                prob_index = np.argmax(annealing_data['probs'][j][:target_ind_annealing + 1])
                xs_annealing_pmis.append(ratio)
                ys_annealing_pmis.append(prob)
                ys_err_pmis.append(
                    (annealing_data['probs_ue'][j, prob_index]))
                axs['d'].errorbar(ratio, -np.log(1 - prob), yerr=np.array(
                    [[annealing_data['probs_le'][j, prob_index]], [annealing_data['probs_ue'][j, prob_index]]]),
                                  markersize=6, mew=1.5, alpha=.7,
                                  color='#DA3E52', markeredgecolor='#AB2133', marker=markers[i], zorder=0.7)
    xs_annealing_dt = np.array(xs_annealing_dt)
    ys_annealing_dt = np.array(ys_annealing_dt)

    res_annealing, err_annealing = scipy.optimize.curve_fit(lambda x, a, b: b * x ** a, xs_annealing_dt,
                                                            ys_annealing_dt,
                                                            absolute_sigma=False,
                                                            p0=[1, 1.2],
                                                            sigma=ys_err)
    # print(np.round(res_annealing[0], 2), np.round(np.sqrt(err_annealing[0, 0]), 3))
    xs_annealing_dt = np.concatenate([[5, 6, 7], xs_annealing_pmis])
    fit_b, = axs['b'].plot(xs_annealing_dt, res_annealing[1] * xs_annealing_dt ** res_annealing[0],
                           label=r'$\mathcal{HP}^{1.01(3)}$',
                           linewidth=1.2, color='#124854', zorder=1000)
    res_annealing, err_annealing = scipy.optimize.curve_fit(lambda x, a, b: 1 - np.e ** (-a * x ** b),
                                                            xs_annealing_pmis,
                                                            ys_annealing_pmis, p0=[3 * target_depth, -1],
                                                            absolute_sigma=False,
                                                            sigma=ys_err_pmis)

    xs_annealing_pmis = np.sort(xs_annealing_pmis)
    xs_annealing_pmis = np.concatenate([[5, 6, 7], xs_annealing_pmis])
    # print(np.round(res_annealing[1], 2), np.round(np.sqrt(err_annealing[1, 1]), 3))
    fit_d, = axs['d'].plot(xs_annealing_pmis, res_annealing[0] * xs_annealing_pmis ** res_annealing[1],
                           label=r'$1/\mathcal{HP}^{1.19(6)}$',
                           linewidth=1.2, color='#AB2133')

    axs['b'].loglog()
    axs['d'].loglog()
    axs['b'].set_ylabel(r'Depth to $P_\mathrm{MIS}=0.6$')
    axs['d'].set_ylabel(r'$-\log(1-P_\mathrm{MIS})$ at Depth ' + str(target_depth))
    thresholds = np.linspace(0.05, .8, 20)

    for target in thresholds:
        xs_annealing = []
        ys_annealing = []
        ys_err = []
        for (i, size) in enumerate(sizes):
            annealing_data = np.load(
                'data/annealing_{}x{}_{}_se.npz'.format(sizes[i], sizes[i], 'vanilla'))
            for (j, graph_index) in enumerate(annealing_data['graph_indices']):
                mis, misminusone = annealing_data['degeneracies'][j], annealing_data['misminusone_degeneracies'][j]

                ratio = misminusone / (mis * annealing_data['MIS_sizes'][j])

                dt, err = dtprob(annealing_data['probs'][j], annealing_data['depths'], target)
                if not np.isinf(dt):
                    xs_annealing.append(ratio)
                    ys_annealing.append(dt)
                    ys_err.append(err)

        xs_annealing = np.array(xs_annealing)
        ys_annealing = np.array(ys_annealing)
        res_annealing, err_annealing = scipy.optimize.curve_fit(lambda x, a, b: b * x ** a, xs_annealing,
                                                                ys_annealing,
                                                                absolute_sigma=False,
                                                                p0=[1, 1.2],
                                                                sigma=ys_err)
        axs['c'].errorbar(target, res_annealing[0], yerr=np.sqrt(err_annealing[0, 0]), color='#124854', marker='o')

    times = np.array([2, 3, 4, 5, 6, 8, 9, 11, 13,
                      16, 19, 22, 26, 31, 37, 44, 52, 62,
                      74, 87, 103, 122, 145, 172, 204, 241, 286,
                      339, 401, 475, 563, 667, 790, 936, 1108, 1313,
                      1555, 1842, 2181, 2583, 3059, 3623, 4291, 5083, 6019,
                      7129, 8443, 10000])[10:-24]

    sizes = [7, 8, 9, 10]
    for (t, time) in enumerate(times):
        xs_annealing = []
        ys_annealing = []
        ys_err = []
        for (i, size) in enumerate(sizes):
            target_depth = time
            annealing_data = np.load(
                'data/annealing_{}x{}_{}_se.npz'.format(sizes[i], sizes[i], 'vanilla'))
            target_ind_annealing = np.argmin(np.abs(annealing_data['depths'] - target_depth))
            for (j, graph_index) in enumerate(annealing_data['graph_indices']):
                mis, misminusone = annealing_data['degeneracies'][j], annealing_data['misminusone_degeneracies'][j]

                ratio = misminusone / (mis * annealing_data['MIS_sizes'][j])
                prob = np.max(annealing_data['probs'][j][:target_ind_annealing + 1])
                prob_index = np.argmax(annealing_data['probs'][j][:target_ind_annealing + 1])
                xs_annealing.append(ratio)
                ys_annealing.append(prob)
                ys_err.append(
                    (annealing_data['probs_ue'][j, prob_index]))
        xs_annealing = np.array(xs_annealing)
        ys_annealing = np.array(ys_annealing)
        fnew = lambda x, a, b: 1 - np.exp(-a * x ** b)
        res_annealing, err_annealing = scipy.optimize.curve_fit(fnew, xs_annealing,
                                                                ys_annealing, p0=[3 * target_depth, -1],
                                                                absolute_sigma=False,
                                                                sigma=np.array(ys_err))
        print(-res_annealing[1])
        axs['e'].errorbar(time, -res_annealing[1], yerr=np.sqrt(err_annealing[1, 1]), marker='o', color='#AB2133')

    axs['e'].semilogx()

    axs['c'].set_ylabel(r'Fitted Exponent on $\mathcal{HP}$')
    axs['e'].set_ylabel(r'Fitted Exponent on $\mathcal{HP}$')
    axs['b'].set_xlabel(r'Hardness Parameter $\mathcal{HP}$')
    axs['d'].set_xlabel(r'Hardness Parameter $\mathcal{HP}$')
    axs['c'].set_xlabel(r'Threshold $P_\mathrm{MIS}$ for Fit')
    axs['e'].set_xlabel(r'Threshold Depth for Fit')
    axs['b'].tick_params(direction="inout", which='major', length=6)
    axs['b'].tick_params(direction="inout", which='minor', length=4)
    axs['c'].tick_params(direction="inout", which='major', length=6)
    axs['c'].tick_params(direction="inout", which='minor', length=4)
    axs['d'].tick_params(direction="inout", which='major', length=6)
    axs['d'].tick_params(direction="inout", which='minor', length=4)
    axs['e'].tick_params(direction="inout", which='major', length=6)
    axs['e'].tick_params(direction="inout", which='minor', length=4)
    axs['c'].set_ylim(.62, 1.35)
    axs['e'].set_ylim(.62, 1.35)
    axs['c'].axhline(1, linestyle='dashed', color='k')
    axs['e'].axhline(1, linestyle='dashed', color='k')
    axs['c'].legend(frameon=False, loc='lower right', prop={'size': 9})
    axs['e'].legend(frameon=False, loc='upper left', prop={'size': 9})

    labels = [39, 51, 65, 80]
    size, = axs['b'].plot([], [], ' ', label="Graph size")
    handles_a = [fit_b, size]
    for i in [3, 2, 1, 0]:
        hand_a = axs['b'].scatter([], [], s=60, label=labels[i], color='#4BC0D9', edgecolor='#1D7387',
                                  marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    axs['b'].legend(frameon=False, handles=handles_a, loc='lower right',
                    markerscale=0.7, handlelength=1.3, handletextpad=0.5, fontsize=11)

    labels = [39, 51, 65, 80]
    size, = axs['d'].plot([], [], ' ', label="Graph size")
    handles_a = [fit_d, size]
    for i in [3, 2, 1, 0]:
        hand_a = axs['d'].scatter([], [], s=60, label=labels[i], color='#DA3E52', edgecolor='#AB2133',
                                  marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    axs['d'].legend(frameon=False, handles=handles_a, loc='upper right',
                    markerscale=0.7, handlelength=1.3, handletextpad=0.5, fontsize=11)
    plt.show()


S20()
