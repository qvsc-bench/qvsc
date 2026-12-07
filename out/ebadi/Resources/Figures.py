#! /usr/bin/env python
# -*- coding: utf-8 -*-
# file: Figures.py
#
# Copyright (c) 2016 Ahmed Omran <ahmed.omran@mpq.mpg.de>

"""
Standard module for creating and formatting matplotlib figures. 
"""

import numpy as np
from matplotlib import rcParams
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from mpl_toolkits.axes_grid1 import make_axes_locatable


### Standardised symbol style for data points ###
symbolStyle = {'marker':'o',
               'markersize':2.5,
               'markeredgewidth':0.5,
               'linestyle':'None'}



def setMPLParams(usetex=False, linewidth=0.7, majorticksize=3, minorticksize=1.5):
    """
    Sets default matplotlib parameters

    Parameters
    ----------
    usetex : bool
           Flag for rendering text with LaTeX

    Notes
    -------
    Latex should not be used if you do not intend to typeset a formula into
    your figure.
    
    If usetex is False and a formula is included into the figure, the font
    defaults to Computer Modern.  For switching to other fonts such as Times or
    Palatino A preamble entry is necessary, which only works if usetex is set
    to True.

    However, if usetex is True, all tick labels and axis labels are typeset in
    LaTeX as well, which makes it more difficult to change their font
    properties. In particular, Helvetica Neue doesn't work if latex or
    pdflatex, which forces you to use standard Helvetica instead. 

    If you insist on having full font flexibility with latex included, you can
    use xelatex or lualatex for typesetting, which gives much more flexibility
    in setting the font properties. But then, things start to get messy.
-    """
    
    if usetex:
        rcParams.update({
                'text.usetex':True,
                'font.sans-serif':'Helvetica',
                'text.latex.preamble':r'\usepackage{mathptmx}'})
    else:
        rcParams.update({
                'font.family':'sans-serif',
                'font.sans-serif':['Helvetica Neue'],
                'mathtext.fontset':'cm'})#,
                # 'mathtext.cal':'Helvetica Neue',
                # 'mathtext.rm':'sans',
                # 'mathtext.sf':'sans'})
    
    rcParams.update({'axes.linewidth':linewidth-0.2,
        'ytick.major.size':majorticksize,
        'xtick.major.size':majorticksize,
        'xtick.major.width':linewidth-0.2,
        'ytick.major.width':linewidth-0.2,
        'xtick.minor.size':minorticksize,
        'ytick.minor.size':minorticksize,
        'xtick.minor.width':linewidth-0.2,
        'ytick.minor.width':linewidth-0.2,
        'xtick.labelsize':7,
        'ytick.labelsize':7,
        'font.size':'7',
        'pdf.fonttype':42,        # Screws up kerning in MPL 2
        'axes.unicode_minus':False})
    


def newfig(scale, height_ratio = 0.65, width = 3.375):    # PRL
# def newfig(scale, height_ratio = 0.65, width = 2.25):      # Science
    """
    Create a new figure with a given size

    Parameters
    ----------
    scale : float
          Figure width relative to text column

    height_ratio : float
                 Height ratio relative to figure width

    width : float
               Text column width in inches

    Returns
    -------
    fig : Figure
        The figure container

    ax : Axes
       Axes container that fills the figure canvas
    """

    # width_pt = text_width                 # Text column width in pt
    # width_inch = (1./72.27) * width_pt    # Convert pt to inch
    fig_width = width * scale    # Width in inches

    fig_height = fig_width * height_ratio                # Height in inches
    
    fig = plt.figure(figsize = [fig_width, fig_height])
    ax = fig.add_subplot(111)
    return fig, ax



def savefig(filename,tight=False, dpi=300):
    """
    Saves current figure as PDF

    Parameters
    ----------
    filename : string
             Name of saved PDF

    tight : bool
          Flag for setting tight bounding box
    """

    if tight:
        plt.savefig('{}.pdf'.format(filename),bbox_inches='tight', dpi=dpi)
    else:
        plt.savefig('{}.pdf'.format(filename), dpi=dpi)


def makeRoundTicks(ax):
    """
    Changes capstyle of all tick marks to round

    Parameters
    ----------
    ax : Axes
       Axes container of interest

    Notes
    -----
    This feature works so far in matplotlib 1.5, however there are
    apparently plans to break this in later versions.
    
    Refer to http://stackoverflow.com/questions/32539867
    """
    for i in ax.xaxis.get_majorticklines():
        i._marker._capstyle = 'round'
    for i in ax.xaxis.get_minorticklines():
        i._marker._capstyle = 'round'
    for i in ax.yaxis.get_majorticklines():
        i._marker._capstyle = 'round'
    for i in ax.yaxis.get_minorticklines():
        i._marker._capstyle = 'round'


def changeTickFonts(ax):
    """
    Changes font of tick labels 

    Parameters
    ----------
    ax : Axes
       Axes container of interest
    """
    font = {'family':'Helvetica Neue',
            'style':'normal',
            'weight':'normal',
            'stretch':'normal'}

    ax.set_xticklabels(ax.get_xticks(), **font)
    ax.set_yticklabels(ax.get_yticks(), **font)

def alignYAxis(ax1, v1, ax2, v2):
    """adjust ax2 ylimit so that v2 in ax2 is aligned to v1 in ax1"""
    _, y1 = ax1.transData.transform((0, v1))
    _, y2 = ax2.transData.transform((0, v2))
    inv = ax2.transData.inverted()
    _, dy = inv.transform((0, 0)) - inv.transform((0, y1-y2))
    miny, maxy = ax2.get_ylim()
    ax2.set_ylim(miny+dy, maxy+dy)

def colorbar(mappable, side='right', size=5):
    """
    Inserts a colorbar to a figure

    Parameters
    ----------
    mappable :
        For example "im" in "im = ax.imshow()"
    side : String
        "top", "bottom", "left" or "right"
    """
    ax = mappable.axes
    fig = ax.figure
    divider = make_axes_locatable(ax)
    cax = divider.append_axes(side, size=str(size)+ "%", pad=0.025)
    if side=='top' or side=='bottom':
        return fig.colorbar(mappable, cax=cax, orientation='horizontal')
    else:
        return fig.colorbar(mappable, cax=cax)

def format_number(x):
    output_string = "{:g}".format(x)
    return output_string

def format_axis_numbers(ax):
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: format_number(x)))
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: format_number(x)))

def format_x_axis_numbers(ax):
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: format_number(x)))

def format_y_axis_numbers(ax):
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: format_number(x)))


def makeRoundErrorBars(ax,xdata,ydata,yerr=[],xerr=[],upper_err=[],lower_err=[],
        left_err=[],right_err=[],linecolor='k',linewidth=0.8, alpha=None):
    """
    Draw error bars with round caps

    Parameters
    ----------
    ax : Axes
       Axes container of interest

    xdata : list or array
          Argument values

    ydata : list or array
          Data values

    yerr : list or array
         Standard deviation errors of the data values

    upper_err : list or array
        Upper deviation 

    lower_err : list or array
        Lower deviation 

    linecolor : string
              Matplotlib color or HTML representation '#0123AE'

    linewidth : float
              Width of error bar lines

    Notes
    -----
    Could not find a way to change the cap style of error bars. This is a
    simple workaround that draws the error bar lines as simple lines going from
    y - sigma_y to y + sigma_y for each x value.

    TODO: Include support for asymmetric error bars
    """

    if yerr!=[]:
        for i in range(len(xdata)):
            ax.plot([xdata[i], xdata[i]],
                    [ydata[i] + yerr[i],
                    ydata[i]-yerr[i]],
                    solid_capstyle='round',
                    color=linecolor, lw=linewidth, alpha=alpha)
    elif upper_err!=[] or lower_err!=[]:
        for i in range(len(xdata)):
            ax.plot([xdata[i], xdata[i]],
                    [ydata[i] + upper_err[i],
                    ydata[i]-lower_err[i]],
                    solid_capstyle='round',
                    color=linecolor, lw=linewidth, alpha=alpha)
    if xerr!=[]:
        for i in range(len(xdata)):
            ax.plot([xdata[i]-xerr[i],
                    xdata[i]+xerr[i]],
                    [ydata[i],ydata[i]],
                    solid_capstyle='round',
                    color=linecolor, lw=linewidth, alpha=alpha)
    elif left_err!=[] or right_err!=[]:
        for i in range(len(xdata)):
            ax.plot([xdata[i]-left_err[i],
                    xdata[i]+right_err[i]],
                    [ydata[i],ydata[i]],
                    solid_capstyle='round',
                    color=linecolor, lw=linewidth, alpha=alpha)
    else: pass


def setInwardTicks(ax):
    ax.get_xaxis().set_tick_params(which='major', direction='in')
    ax.get_xaxis().set_tick_params(which='minor', direction='in')
    ax.get_yaxis().set_tick_params(which='major', direction='in')
    ax.get_yaxis().set_tick_params(which='minor', direction='in')

def setInOutTicks(ax):
    ax.get_xaxis().set_tick_params(which='major', direction='inout')
    ax.get_xaxis().set_tick_params(which='minor', direction='inout')
    ax.get_yaxis().set_tick_params(which='major', direction='inout')
    ax.get_yaxis().set_tick_params(which='minor', direction='inout')


def setBothTickSides(ax):
    ax.get_xaxis().set_ticks_position('both')
    ax.get_yaxis().set_ticks_position('both')

def setMinorTicks(ax, x=2, y=2, z=None):
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(x))
    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(y))
    if z:
        ax.zaxis.set_minor_locator(ticker.AutoMinorLocator(z))
