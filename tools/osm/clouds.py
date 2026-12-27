#!/usr/bin/env python3
"""Paint the tiling cloud picture used by the sky dome.

    py tools\\osm\\clouds.py --out Art\\textures

T_Clouds: red = big cumulus shapes, green = small puffs and torn edges, blue = high thin streaks.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

N = 2048
rng = np.random.default_rng(12)


def norm(a, lo=1, hi=99):
    p, q = np.percentile(a, (lo, hi))
    return np.clip((a - p) / (q - p), 0, 1)


def cells(count, size=512):
    """1 near a random point, 0 between points; tiles in both directions."""
    p = rng.random((count, 2))
    near = np.vstack([p + (i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    y, x = np.mgrid[0:size, 0:size] / size
    d, _ = cKDTree(near).query(np.column_stack([x.ravel(), y.ravel()]))
    d = d.reshape(size, size)
    a = 1 - d / d.max()
    return ndi.zoom(np.pad(a, 4, mode="wrap"), N / size, order=3)[4 * N // size:4 * N // size + N, 4 * N // size:4 * N // size + N]


def waves(power, stretch=1.0):
    """Smooth random hills: many frequencies, the big ones strongest."""
    f = np.fft.fftn(rng.standard_normal((N, N)))
    ky, kx = np.fft.fftfreq(N)[:, None] * N, np.fft.fftfreq(N)[None, :] * N
    k = np.hypot(kx * stretch, ky)
    k[0, 0] = 1
    f *= k ** -power
    f[0, 0] = 0
    return norm(np.fft.ifftn(f).real)


ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, required=True)
a = ap.parse_args()
puffs = norm(cells(26) * 0.50 + cells(110) * 0.30 + cells(420) * 0.20)
big = norm(waves(1.75) * 0.60 + puffs * 0.52)
small = norm(cells(900) * 0.36 + cells(3400) * 0.26 + waves(1.35) * 0.6)
high = norm(waves(1.55, 5.0)) ** 1.6
Image.fromarray((np.dstack([big, small, high]) * 255).astype(np.uint8), "RGB").save(a.out / "T_Clouds.png")
print("clouds painted")
