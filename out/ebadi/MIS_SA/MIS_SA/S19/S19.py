import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import scipy.optimize
import matplotlib as mpl

mpl.rcParams['axes.linewidth'] = 1.5
tex_fonts = {
    # Use LaTeX to write all text
    "text.usetex": True,
    "font.family": 'sans-serif',  # Helvetica Neue',
    'font.sans-serif': "Helvetica",
    # Use 10pt font in plots, to match 10pt font in document
    "axes.labelsize": 12,
    "font.size": 12,
    # Make the legend/label fonts a little smaller
    "legend.fontsize": 12,
    "xtick.labelsize": 12,
    "ytick.labelsize": 12
}

plt.rcParams.update(tex_fonts)


def S19():
    fig, ax = plt.subplots(1, 3)
    markers = ['o', 's', '^', 'D']
    gaps = [[0.008181978173004034, 0.006453278435329501, 0.008738129050262167, 0.00700158612724977,
             0.014485870415103963, 0.006511851916865208, 0.00878281505573808, 0.013150099019965444,
             0.012836654889935906, 0.011544229918184712, 0.009727605360156044, 0.012759120458075035,
             0.017402946712085088, 0.017336721271512312, 0.011511379586176429, 0.017415050231804896,
             0.014362169023321103, 0.01270984473010539, 0.011858540263641637, 0.01732555896379484],
            [0.001410534282469178, 0.0014345377426566719, 0.002611360512385197, 0.004061710138959729,
             0.003924724780736022, 0.006016683806528644, 0.005469311332091831, 0.0047546188662929145,
             0.00499194047318452, 0.006186403714474875, 0.006911653010920782, 0.006398503614686968,
             0.006332260403180134, 0.007263245134074059, 0.00990968246228685, 0.008731819130671004,
             0.006504363009784742, 0.00412585666408638, 0.007226978215006508, 0.00789282163288274],
            [0.00021114379623987656, 0.0009821059959003176, 0.0019667730347555645, 0.00129739826773001,
             0.0024888017364205206, 0.0013802915491706313, 0.0021137449457042656, 0.002836983880433186,
             0.00151511423819084, 0.0027872818261154286, 0.003337523652195973, 0.0025632012572751606,
             0.0032147797067094697, 0.003328949988221641, 0.00505604235787771, 0.003151001496196626,
             0.004227251112620123, 0.003512308452220947, 0.0030952870109768327, 0.003611790372910484],
            [0.00021137724210085196, 0.0008409277439103136, 0.0006864684906471297,0.0008254347931657691,
             0.0007674576595384508, 0.0008898392776135466, 0.0014608983223940442, 0.0013764150596795588,
             0.0014500436281661422, 0.0012114017446140934, 0.0006661668466012571, 0.00078460868280672,
             0.00104136091723106, 0.0013580190467710196, 0.0016324575123149998, 0.00261924051828899,
             0.002332459693255018, 0.001744043197922096, 0.0016460426866515832, 0.0017993670484717228]]
    hps = [[9.692307692307692, 8.952380952380953, 8.333333333333334, 8.08974358974359, 7.8076923076923075,
             7.6923076923076925, 6.717948717948718, 5.607142857142857, 5.980769230769231, 5.5, 5.5, 5.5,
             5.428571428571429, 5.066666666666666, 5.357142857142857, 5.285714285714286, 5.6923076923076925,
             5.285714285714286, 5.666666666666667, 5.214285714285714],
           [50.875, 49.1875, 18.9375, 14.552556818181818, 10.41875, 9.68125, 9.57986111111111, 8.658536585365853,
             8.555121527777779, 8.391477272727272, 8.305681818181819, 8.219072164948454, 8.133184523809524,
             8.047406462585034, 7.873655913978495, 7.6015625, 7.4453125, 7.282012195121951, 7.264583333333333,
             7.1059417040358746],
           [646.0, 64.4375, 27.727272727272727, 28.928571428571427, 27.022727272727273, 27.596638655462186,
             24.542857142857144, 21.970833333333335, 20.0, 17.82010582010582, 17.205357142857142, 16.551190476190477,
             15.380952380952381, 12.995454545454546, 13.523809523809524, 13.323809523809524, 13.941428571428572,
             12.740896358543417, 11.090909090909092, 10.651515151515152],
           [266.688, 69.24925430210325, 68.20821428571429,60.26166666666666, 52.54536585365854, 48.93373134328358,
            48.07389473684211, 44.19416666666667, 43.13428571428572, 40.75857142857143, 39.79555555555555, 37.855,
            29.936774193548388, 29.656666666666666, 27.895945945945947, 27.705958702064898, 27.4696, 27.008001207729468,
            24.415111111111113, 24.050799683293747]]

    sizes = [7, 8, 9, 10]
    colors = ['#FFC2B4', '#FB8F67', '#00C49A', '#156064']
    edgecolors = ['#FF7A5C', '#F95D24', '#008F70', '#0B3132']
    ax[0].loglog()
    selected_indices = [189, 188, 61, 805]
    hp_bounds = np.array([3.066666666666666, 800.0])
    ax[0].plot(hp_bounds, 2/hp_bounds, color='k')
    for (i, size) in enumerate(sizes):
        ax[0].scatter(hps[i], gaps[i], marker=markers[i], color='teal', alpha=.5, edgecolor='darkslategrey')
        annealing_data = np.load(
            'data/annealing_{}x{}_{}_se.npz'.format(sizes[i], sizes[i], 'vanilla'))

        for (j, graph_index) in enumerate(annealing_data['graph_indices']):
            if graph_index in selected_indices:
                probs = annealing_data['probs'][j]
                probs[np.isnan(probs)] = 1
                res, err = scipy.optimize.curve_fit(lambda x, a: 1 - np.exp(-a * x), annealing_data['depths'], probs)
                ax[1].plot(annealing_data['depths'], np.exp(-res[0] * annealing_data['depths']), color=edgecolors[i],
                           zorder=11)
                ax[1].errorbar(annealing_data['depths'], 1 - annealing_data['probs'][j],
                               yerr=[annealing_data['probs_le'][j], annealing_data['probs_ue'][j]], marker=markers[i],
                               markerfacecolor=colors[i], ecolor=edgecolors[i],
                               markeredgecolor=edgecolors[i], linestyle=' ')

            probs = annealing_data['probs'][j]
            where_nan = np.argwhere(np.logical_and(np.logical_not(np.isnan(probs)), np.logical_not(probs==1))).T[0]
            probs = probs[where_nan]
            errs = annealing_data['probs_ue'][j]
            errs = errs[where_nan]
            depths = annealing_data['depths'][where_nan]
            res, err = scipy.optimize.curve_fit(lambda x, a: 1 - np.exp(-a * x), depths, probs,
                                                sigma=errs, absolute_sigma=False)
            try:
                ax[2].errorbar(gaps[i][j], res[0], yerr=np.sqrt(err)[0,0], markeredgecolor='#601700', marker=markers[i],
                               markerfacecolor='#A32600', alpha=.5)
            except Exception as e:
                print(e)

    ax[1].set_ylim(7e-3, 1.5)
    ax[1].semilogy()
    ax[2].loglog()
    ax[1].set_ylim(7e-3, 1.5)
    ax[2].set_xlim(1.3e-4, .03)
    ax[2].set_ylim(5e-5, .3)
    ax[1].semilogy()
    ax[2].loglog()
    ax[1].set_ylabel('$1-P_\mathrm{MIS}$')
    ax[1].set_ylabel('$1-P_\mathrm{MIS}$')
    ax[2].set_ylabel('Fitted Decay Rate for $1-P_\mathrm{MIS}$')
    ax[2].set_xlabel('MIS SA Gap $\delta_\mathrm{min}^\mathrm{SA\ } (1/\mathrm{depth})$')
    ax[1].set_xlabel('Depth')
    ax[1].set_xlabel('Depth')
    labels = [39, 51, 65, 80]
    guide, = ax[2].plot([1e-4, .04], [1e-4, .04], color='k', label='$y=x$')
    size, = ax[2].plot([], [], ' ', label="Graph size")
    handles_a = [guide, size]
    for i in [3, 2, 1, 0]:
        hand_a = ax[2].scatter([], [], s=60, label=labels[i], color='k', marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    ax[2].legend(frameon=False, handles=handles_a, loc='upper left',
                 markerscale=0.7, handlelength=1.3, handletextpad=0.5, fontsize=10)
    fit, = ax[1].plot([], [], label="Fit", color='k')
    size, = ax[1].plot([], [], ' ', label="Graph size")
    handles_a = [fit, size]
    for i in [3, 2, 1, 0]:
        hand_a = ax[1].scatter([], [], s=60, label=labels[i], color=colors[i], edgecolor=edgecolors[i], marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    ax[1].legend(frameon=False, handles=handles_a, loc='lower right',
                 markerscale=0.7, handlelength=1.3, handletextpad=0.5, fontsize=10)

    size, = ax[1].plot([], [], ' ', label="Graph size")
    handles_a = [size]
    for i in [3, 2, 1, 0]:
        hand_a = ax[1].scatter([], [], s=60, label=labels[i], color='k', marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    labels = [39, 51, 65, 80]
    guide, = ax[0].plot(hp_bounds, 2/hp_bounds, color='k', label='Upper bound')
    size, = ax[0].plot([], [], ' ', label="Graph size")
    handles_a = [guide, size]
    for i in [3, 2, 1, 0]:
        hand_a = ax[0].scatter([], [], s=60, label=labels[i], color='k', marker=markers[i], zorder=0.7)
        handles_a.append(hand_a)
    ax[0].legend(frameon=False, handles=handles_a, loc='upper right',
                 markerscale=0.7, handlelength=1.3, handletextpad=0.5, fontsize=10)
    ax[0].set_ylabel('MIS SA Gap $\delta_\mathrm{min}^\mathrm{SA\ } (1/\mathrm{depth})$')
    ax[0].set_xlabel('Hardness Parameter $\mathcal{HP}$')
    ax[1].tick_params( direction="inout", which='major', length=6)
    ax[1].tick_params(direction="inout", which='minor', length=4)
    ax[0].tick_params(direction="inout", which='major', length=6)
    ax[0].tick_params(direction="inout", which='minor', length=4)
    ax[2].tick_params(direction="inout", which='major', length=6)
    ax[2].tick_params( direction="inout", which='minor', length=4)

    plt.show()


S19()
