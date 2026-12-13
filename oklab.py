"""Colour conversions: sRGB to linear light, and linear light to OKLab
(Björn Ottosson, 2020, https://bottosson.github.io/posts/oklab/).

OKLab describes a colour with three numbers: L for lightness (0 black,
1 white), and a and b for hue. Equal distances in OKLab look like equal
differences in colour, which isn't true of red, green and blue.

Every function works on arrays shaped (..., 3), with values from 0 to 1.
"""

import numpy as np

_M1 = np.array([
    [0.4122214708, 0.5363325363, 0.0514459929],
    [0.2119034982, 0.6806995451, 0.1073969566],
    [0.0883024619, 0.2817188376, 0.6299787005],
])
_M2 = np.array([
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
])


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def linear_to_oklab(rgb):
    return np.cbrt(rgb @ _M1.T) @ _M2.T
