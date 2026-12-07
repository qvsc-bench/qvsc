#! /usr/bin/env python
# -*- coding: utf-8 -*-
# file: Colors.py
#
# Copyright (c) 2016 Ahmed Omran <ahmed.omran@mpq.mpg.de>

"""
Standard colours library for matplotlib figures.
Defines single colours, but also colourmaps.
These can be created from linear segments between
RGB values or by interpolation using the seaborn library.
"""


import numpy as np
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
import matplotlib.cm as cm
import matplotlib.pylab as plt
import numpy.random as rand
import seaborn as sns

def hex_to_rgb(value):
    value = value.lstrip('#')
    lv = len(value)
    return tuple(int(value[i:i + lv // 3], 16) for i in range(0, lv, lv // 3))

### Single colours ###
MyRed = '#B72525'
MyGreen = '#228922'
MyBlue = '#4A4AF3'
MyTurquoise = '#26A5B4'
MyGrey = '#8F8F8F'
MyGrey2 = '#4B4B4B'
MyRed2 = '#F10E09'
MyBlue2 = '#3257FE'
MyLightGrey = '#DFDFDF'
MyLightRed = '#EABDBD'
MyLightBlue = '#ADADFF'
MyLightGreen = '#BDEEBD'

BlueShade1 = '#1E3B6E'
BlueFace1 = '#3D80CC'

BlueShade2 = '#385A7A'
BlueFace2 = '#98B1C4'

BlueShade3 = '#778AAB'
BlueFace3 = '#D0D2D0'

BlueShade4 = '#A1C1F7'
BlueFace4 = '#D9DFED'

GreenShade1 = '#5F6C33'
GreenFace1 = '#60AA25'

GreenShade2 = '#569225'
GreenFace2 = '#BFD666'

GreenFace3 = '#E4F7D1'

RedShade1 = '#842525'
RedFace1 = '#D24F4F'

RedShade2 = '#C43737'
RedFace2 = '#ED9A9C'
RedFace2 = '#FF9C9F'

RedShade3 = '#DA7B7B'
RedFace3 = '#ECBDBD'

RedFace4 = '#FFDADA'

GreyShade = '#232630'
GreyFace = '#B1B2B3'

OrangeShade1 = '#ED8E0C'
OrangeFace1 = '#FFBE49'

OrangeShade2 = '#EF9D0A'
OrangeFace2 = '#FFCE75'

OrangeShade3 = '#FEB03C'
OrangeFace3 = '#FFE2BC'

PurpleShade1 = "#6900E2"
PurpleFace1 = "#BF88FF"

PurpleShade2 = "#9E49F3"
PurpleFace2 = "#D4AEFB"

########################


### Linear segmented colour map: Black via red to white ###
cm_dark_dict = {'blue': ((0.0, 0.0, 0.0),
                      (0.5, 0., 0.),
                      (1.0, 1., 1.)),
  
                'green': ((0.0, 0.0, 0.0),
                       (0.5, 0.0,  0.0),
                       (1, 1.0,  1.0)),

                'red': ((0.0, 0.0, 0.0),
                     (0.25, 0.322, 0.322),
                     (0.35, 0.678, 0.678),
                     (0.5, 1.0,  1.0),
                     (1, 1.0,  1.0))}

cm_dark = LinearSegmentedColormap('cmdark', cm_dark_dict, gamma=0.8)


### Linear segmented colour map: Black via blue to white ###
cm_blueFace_dict = {'blue': ((0.0, 0.85, 0.85),
                      (0.5, 0.85, 0.85),
                      (1.0, 0.85, 0.85)),
  
                'green': ((0.0, 0.5, 0.5),
                       (0.5, 0.75,  0.75),
                       (1, 0.9,  0.9)),

                'red': ((0.0, 0.2, 0.2),
                     (0.5, 0.5,  0.5),
                     (1, 0.9,  0.9))}
cm_blueFace = LinearSegmentedColormap('cmblue', cm_blueFace_dict, gamma=0.8)

cm_blueShade_dict = {'blue': ((0.0, 0.1, 0.1),
                      (0.5, 0.55, 0.55),
                      (1.0, 0.8, 0.8)),
  
                'green': ((0.0, 0.15, 0.15),
                       (0.5, 0.4,  0.4),
                       (1, 0.7,  0.7)),

                'red': ((0.0, 0.1, 0.1),
                     (0.5, 0.3,  0.3),
                     (1, 0.7,  0.7))}
cm_blueShade = LinearSegmentedColormap('cmblue', cm_blueShade_dict, gamma=0.8)



### Cubehelix colourmap with linear greyscale gradient ###
# cm_sns = sns.cubehelix_palette(n_colors=100, light=0.95, dark=0.15,
                               # start=1, rot= -1.5, as_cmap=True,
                               # reverse=True, hue=1)


### Modify existing colourmaps by changing gamma values ###
cm_pubugn = cm.get_cmap('PuBuGn')
cm_pubugn.set_gamma(0.9)

cm_reds = cm.get_cmap('Reds')
cm_reds.set_gamma(0.9)

cm_reds2 = cm.get_cmap('Reds')
cm_reds2.set_gamma(0.7)

cm_orrd = cm.get_cmap('OrRd')
cm_orrd.set_gamma(1.2)

cm_blues = cm.get_cmap('Blues')
cm_blues.set_gamma(1.5)

cm_afmhot = cm.get_cmap('afmhot')
cm_afmhot.set_gamma(1.3)

cm_plasma = cm.plasma(np.arange(cm.plasma.N))
cm_plasma[:,0:3] *= 0.7
cm_plasma = ListedColormap(cm_plasma)


### Create colourmaps by blending from one colour to another ###
# cm_plots = sns.blend_palette(('#2D2D55', '#364FA2', '#3781BA', '#5EBA7D', '#9ED8A4', '#D4ED9B', '#F4FAAE', '#FFFFFF'), as_cmap=True)
# cm_plots_r = sns.blend_palette(('#2D2D55', '#364FA2', '#3781BA', '#5EBA7D', '#9ED8A4', '#D4ED9B', '#F4FAAE', '#FFFFFF')[::-1], as_cmap=True)

# cm_BlueToLightBlue = sns.blend_palette((MyBlue,MyLightBlue),as_cmap=True)
# cm_BlueToRed = sns.blend_palette((MyBlue2,MyRed2),as_cmap=True)
# cm_TurquoiseToRed = sns.blend_palette((MyTurquoise,MyRed2),as_cmap=True)
# cm_LightBlueToRed = sns.blend_palette((MyLightBlue,MyRed2),as_cmap=True)
# cm_LightBlueToOrange = sns.blend_palette((MyLightBlue,MyOrange),as_cmap=True)

# cm_BlueShade = sns.blend_palette((BlueShade1,BlueShade2,BlueShade3),as_cmap=True)
# cm_BlueFace = sns.blend_palette((BlueFace1,BlueFace2,BlueFace3),as_cmap=True)

# cm_RedShade = sns.blend_palette((RedShade1,RedShade2,RedShade3),as_cmap=True)
# cm_RedFace = sns.blend_palette((RedFace1,RedFace2,RedFace3),as_cmap=True)
cm_TransToOrange = sns.blend_palette(('#FFFFFF00',OrangeShade1),as_cmap=True)
cm_WhiteToOrangeFace = sns.blend_palette(('#FFFFFF',OrangeFace1),as_cmap=True)
cm_WhiteToGrey = sns.blend_palette(('#FFFFFF','#DDDDDD'),as_cmap=True)
cm_WhiteToBlack = sns.blend_palette(('#FFFFFF','#000000'),as_cmap=True)
cm_BlackToGrey = sns.blend_palette(('#000000','#FFFFFF','#DDDDDD'),as_cmap=True)
cm_WhiteToRed = sns.blend_palette(('#FFFFFF00',RedShade1),as_cmap=True)
cm_WhiteToRedFace = sns.blend_palette(('#FFFFFF',"#E96F72"),as_cmap=True)
cm_WhiteToBlueFace = sns.blend_palette(('#FFFFFF',"#75B3E2"),as_cmap=True)
cm_WhiteToRed2 = sns.blend_palette(('#FFFFFF',RedShade2),as_cmap=True)
cm_WhiteToBlue = sns.blend_palette(('#FFFFFF',BlueFace1),as_cmap=True)
cm_BlueToRed = sns.blend_palette((BlueFace1,'#FFFFFF', RedShade2),as_cmap=True)
cm_RedToBlue = sns.blend_palette((RedShade2, BlueShade1),as_cmap=True)
cm_RedToLightBlue = sns.blend_palette((RedShade2, BlueFace1),as_cmap=True)
cm_RedToLightBlue = sns.blend_palette((OrangeShade1, RedShade2, BlueFace1),as_cmap=True)
cm_RedToLightBlue_r = sns.blend_palette((BlueFace1, RedShade2, OrangeShade1),as_cmap=True)
# cm_greens = sns.blend_palette(('#FFFFFF', Z2Shade), as_cmap=True)
# cm_purples = sns.blend_palette(('#FFFFFF', Z3Shade), as_cmap=True)
# cm_orrd = sns.blend_palette(('#FFFFFF', Z4Face), as_cmap=True)
cm_Z3Domains = sns.blend_palette(('#FFFFFF', '#d15749', # White, red
                                  '#FFFFFF','#77b242', # White, green
                                  '#FFFFFF', '#4c96c1', # White, blue
                                 ), as_cmap=True)

if __name__ == '__main__':
    ### Plot image of random data to test colour maps ###
    plt.figure()
    plt.imshow(rand.random((100,100)),cmap = cm_orrd)
    plt.colorbar()
    plt.show()
