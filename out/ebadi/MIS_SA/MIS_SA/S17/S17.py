import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import scipy.optimize
from matplotlib import rc
import matplotlib as mpl

stat_alpha = 0.32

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

rc('text.latex', preamble=r'\renewcommand{\rmdefault}{helvet}')
plt.rcParams.update(tex_fonts)


def S17():
    to_plot = [(7.0, 173), (7.0, 661), (7.0, 901), (7.0, 870), (7.0, 965), (8.0, 100), (8.0, 72), (8.0, 168),
               (8.0, 970), (8.0, 91), (8.0, 316), (8.0, 747), (8.0, 216), (8.0, 852), (9.0, 805), (9.0, 560),
               (9.0, 234), (9.0, 442), (9.0, 408), (9.0, 866), (9.0, 263), (9.0, 873), (9.0, 210), (10.0, 983),
               (10.0, 828), (10.0, 61), (10.0, 222), (10.0, 417), (10.0, 269), (10.0, 309)]
    mpl.rcParams['axes.linewidth'] = 1.
    fig, ax = plt.subplots(1, 2)
    depths_ryd = np.unique((10 ** np.linspace(.38, 4.0, 20)).astype(int))
    depths = [2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 17, 20, 23, 27, 32, 38, 45, 53, 63, 74, 87, 102, 121, 142, 168, 197, 233,
              274, 323, 380, 448, 527, 621, 731, 861, 1014, 1194, 1406, 1656, 1950, 2297, 2704, 3185, 3750, 4416, 5200,
              6124, 7211, 8492, 10000]

    ratios_const_8_188 = [0.1256089980512063, 0.10598876083596531, 0.0936292503863988, 0.0847945786573483,
                          0.07863529836704519, 0.07416231268059947, 0.07090312311000602, 0.06621593810899806,
                          0.06330429742624821, 0.06146155332302938, 0.05959675929037023, 0.058586662522679966,
                          0.05770571534171087, 0.05711666722666486, 0.056271315289887935, 0.05542815382289201,
                          0.054749844597886566, 0.05379643163147019, 0.0532157737345228, 0.05206268270555425,
                          0.050883301691839855, 0.04958877295562614, 0.047967851981312815, 0.046355042016806736,
                          0.04432192632941612, 0.042302758852721056, 0.03994619672296784, 0.03712021526055642,
                          0.03436881627682786, 0.03126912029640705, 0.02805928038087413, 0.024490812965851982,
                          0.02107443683530641, 0.017400996890433507, 0.014131416167204591, 0.011051561919696251,
                          0.008002751662462781, 0.00575283902023882, 0.0037206276999607324, 0.002274863294600138,
                          0.001323815014869223, 0.0007049995220341776, 0.00045582628874518694, 8.347245409012771e-05,
                          0.0, 0.0, 0.0, 0.0, 0.0, np.nan]

    ax[1].plot([], [], color='k', label='MIS SA', linewidth=2)
    ax[1].plot([], [], color='k', label='Rydberg SA', linestyle='dotted', linewidth=2)
    ax[1].plot([], [], color='#F25757', label='Constant')
    ax[1].plot([], [], color='#75BBA7', label='Exponential')
    ax[1].plot([], [], color='#205D61', label='Linear')
    ax[1].plot(depths, ratios_const_8_188, color='#F25757', linewidth=2)
    data = pd.read_csv('data/rydberg_exponential.out', sep=' ',
                       header=None,
                       names=['sizes', 'graph_indices', 'ti', 'tf', 'schedule', 'depths', 'ratios', 'probs'])
    probs = np.ones_like(depths_ryd, dtype=float)
    ratios = np.ones_like(depths_ryd, dtype=float)
    for (d, depth) in enumerate(depths_ryd):
        ratios[d] = 1 - np.mean(data['ratios'][data['depths'] == depth])
        probs[d] = np.mean(data['probs'][data['depths'] == depth])

    ax[1].plot(depths_ryd, ratios, color='#75BBA7', linewidth=2,
               linestyle='dotted')

    data = pd.read_csv('data/rydberg_linear.out', sep=' ',
                       header=None,
                       names=['sizes', 'graph_indices', 'ti', 'tf', 'schedule', 'depths', 'ratios', 'probs'])
    probs = np.ones_like(depths_ryd, dtype=float)
    ratios = np.ones_like(depths_ryd, dtype=float)
    for (d, depth) in enumerate(depths_ryd):
        ratios[d] = 1 - np.mean(data['ratios'][data['depths'] == depth])
        probs[d] = np.mean(data['probs'][data['depths'] == depth])
    ax[1].plot(depths_ryd, ratios, color='#205D61', linestyle='dotted',
               linewidth=2)


    data = pd.read_csv('data/rydberg_constant.out', sep=' ',
                       header=None,
                       names=['sizes', 'graph_indices', 'ti', 'tf', 'schedule', 'depths', 'ratios', 'probs'])
    probs = np.ones_like(depths_ryd, dtype=float)
    ratios = np.ones_like(depths_ryd, dtype=float)
    for (d, depth) in enumerate(depths_ryd):
        ratios[d] = 1 - np.mean(data['ratios'][data['depths'] == depth])
        probs[d] = np.mean(data['probs'][data['depths'] == depth])
    ax[1].plot(depths_ryd, ratios, color='#F25757', linestyle='dotted',
               linewidth=2)


    data = pd.read_csv('data/vanilla_linear.out', sep=' ',
                       header=None,
                       names=['sizes', 'graph_indices', 'ti', 'tf', 'schedules', 'depths', 'ratios', 'probs'])
    probs = np.ones_like(depths_ryd, dtype=float)
    ratios = np.ones_like(depths_ryd, dtype=float)
    for (d, depth) in enumerate(depths_ryd):
        ratios[d] = 1 - np.mean(data['ratios'][data['depths'] == depth])
        probs[d] = np.mean(data['probs'][data['depths'] == depth])

    ax[1].plot(depths_ryd, ratios, linewidth=2, color='#205D61')

    data = pd.read_csv('data/vanilla_exponential.out', sep=' ',
                       header=None,
                       names=['sizes', 'graph_indices', 'ti', 'tf', 'schedules', 'depths', 'ratios', 'probs'])
    probs = np.ones_like(depths_ryd, dtype=float)
    ratios = np.ones_like(depths_ryd, dtype=float)
    for (d, depth) in enumerate(depths_ryd):
        ratios[d] = 1 - np.mean(data['ratios'][data['depths'] == depth])
        probs[d] = np.mean(data['probs'][data['depths'] == depth])
    ax[1].plot(depths_ryd, ratios, color='#75BBA7', linewidth=2)

    sizes = [7, 8, 9, 10]
    markers = ['o', 's', '^', 'D']
    ys_old = []
    ys_new = []
    xs_old = []
    xs_new = []

    errs_old = []
    errs_new = []
    for (s, size) in enumerate(sizes):
        threshold_depth = 32
        file = np.load('data/annealing_{}x{}_vanilla.npz'.format(size, size))
        for (g, graph_index) in enumerate(file['graph_indices']):
            depth_index = np.argmin(np.abs(file['depths'] - threshold_depth))

            mis, misminusone = file['degeneracies'][g], file['misminusone_degeneracies'][g]
            ratio = misminusone / (mis * file['MIS_sizes'][g])
            index = np.argmax(file['probs'][g, 0:depth_index + 1])
            if (size, graph_index) in to_plot:
                ax[0].errorbar(ratio, -np.log(1 - file['probs'][g, index]),
                               yerr=[[file['probs_le'][g, index]], [file['probs_ue'][g, index]]], marker=markers[s],
                               color='#75BBA7', ecolor='#368B8C', markersize=7, markeredgecolor='#368B8C', alpha=.5)
                ys_old.append(file['probs'][g, index])
                xs_old.append(ratio)
                errs_old.append(file['probs_ue'][g, index])
        file = np.load('data/annealing_{}x{}_vanilla_se.npz'.format(size, size))

        for (g, graph_index) in enumerate(file['graph_indices']):
            depth_index = np.argmin(np.abs(file['depths'] - threshold_depth))
            mis, misminusone = file['degeneracies'][g], file['misminusone_degeneracies'][g]
            ratio = misminusone / (mis * file['MIS_sizes'][g])
            index = np.argmax(file['probs'][g, 0:depth_index + 1])

            if (size, graph_index) in to_plot:
                ax[0].errorbar(ratio, -np.log(1 - file['probs'][g, index]),
                               yerr=[[file['probs_le'][g, index]], [file['probs_ue'][g, index]]],
                               color='#F25757', markeredgecolor='#EE1B1B', ecolor='#EE1B1B', marker=markers[s],
                               alpha=.5, markersize=7)
                ys_new.append(np.max(file['probs'][g, depth_index + 1]))
                xs_new.append(ratio)
                errs_new.append(file['probs_ue'][g, index])

    f = lambda x, a, b: 1 - np.e ** (-a * x ** (-b))
    fplot = lambda x, a, b: a * x ** (-b)
    res, err = scipy.optimize.curve_fit(f, xs_old, ys_old, sigma=errs_old, absolute_sigma=False, p0=[225, 1])
    xs_old = np.sort(xs_old)

    fit1, = ax[0].plot(xs_old, [fplot(x, res[0], res[1]) for x in xs_old], color='#368B8C', linewidth=2,
                       label=r'$\mathcal{{HP}}^{{{b}(9)}}, \alpha=1, \epsilon=1$'.format(const='const', HP='HP',
                                                                                         b=np.round(-res[1], 2)),
                       zorder=1000)
    res, err = scipy.optimize.curve_fit(f, xs_new, ys_new, sigma=errs_new, absolute_sigma=False, p0=[36, 1])
    xs_new = np.sort(xs_new)
    fit2, = ax[0].plot(xs_new, [fplot(x, res[0], res[1]) for x in xs_new], color='#EE1B1B', linewidth=2,
                       label=r'$\mathcal{{HP}}^{{{b}(5)}}, \alpha=100, \epsilon=.001$'.format(const='const', HP='HP',
                                                                                              b=np.round(-res[1], 2)),
                       zorder=1000)
    ax[0].loglog()
    ax[1].loglog()
    ax[1].set_ylim(.5e-2, 2e-1)
    ax[1].set_xlabel('Depth')
    ax[1].set_ylabel('$1-R$')
    ax[0].set_xlabel('Hardness parameter $\mathcal{HP}$')
    ax[0].set_ylabel('$-\log(1-P_\mathrm{MIS})$ at Depth ' + str(threshold_depth))

    ax[1].legend(frameon=False, loc='lower left',
                 markerscale=0.7, handlelength=1.3, handletextpad=0.5)

    ax[1].tick_params(axis="y", direction="inout", which='both')
    ax[1].tick_params(axis="x", direction="inout", which='both')
    ax[0].tick_params(axis="y", direction="inout", which='both')
    ax[0].tick_params(axis="x", direction="inout", which='both')
    ax[1].tick_params(direction="inout", which='major', length=6)
    ax[1].tick_params(direction="inout", which='minor', length=4)
    ax[0].tick_params(direction="inout", which='major', length=6)
    ax[0].tick_params(direction="inout", which='minor', length=4)
    labels = [39, 51, 65, 80]
    handles_a = []
    size, = ax[0].plot([], [], ' ', label="Graph size")
    handles_a.append(size)
    for i in [3, 2, 1, 0]:
        hand_a = ax[0].scatter([], [], s=60, label=labels[i], color='k',
                               marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    handles_a.append(fit1)
    handles_a.append(fit2)

    ax[0].legend(frameon=False, handles=handles_a, loc='lower left',
                 markerscale=0.7, handlelength=1.3, handletextpad=0.5)
    plt.show()


S17()
