#!/usr/bin/env python3
"""Paint the wall textures: how each kind of Singapore building looks, bay by bay and floor by floor.

    py tools\\osm\\facades.py --out Art\\textures

Each texture covers 4 bays by 4 floors and tiles in both directions. Everything is drawn as flat
shapes at different depths; the normal map and the shading come from those depths.

  T_<name>_C  base colour; alpha says how much of the building's own paint colour shows (1 = all)
  T_<name>_N  normal map (DirectX style, green down)
  T_<name>_M  red = roughness, green = ambient occlusion, blue = glass (also lights up at night)
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

N = 1024


def srgb(hexa):
    return np.array([int(hexa[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


class Wall:
    """A 4 x 4 cell canvas. Coordinates are in cells: u right, v up, both 0 to 4, wrapping."""

    def __init__(self, bay, floor, base="FFFFFF", rough=0.8, seed=1):
        self.bay, self.floor = bay, floor
        self.d = np.zeros((N, N), np.float32)  # metres towards the viewer
        self.c = np.ones((N, N, 3), np.float32) * srgb(base)
        self.t = np.ones((N, N), np.float32)
        self.r = np.full((N, N), rough, np.float32)
        self.g = np.zeros((N, N), np.float32)
        self.rng = np.random.default_rng(seed)

    def rect(self, u0, v0, u1, v1, depth=None, color=None, tint=0.0, rough=None, glass=None, add=False):
        s = N / 4
        x0, x1 = int(round(u0 * s)), int(round(u1 * s))
        y0, y1 = int(round((4 - v1) * s)), int(round((4 - v0) * s))
        if x1 <= x0 or y1 <= y0:
            return
        ix, iy = np.arange(x0, x1) % N, np.arange(y0, y1) % N
        sel = np.ix_(iy, ix)
        if depth is not None:
            self.d[sel] = self.d[sel] + depth if add else depth
        if color is not None:
            self.c[sel] = srgb(color) if isinstance(color, str) else color
            self.t[sel] = tint
        if rough is not None:
            self.r[sel] = rough
        if glass is not None:
            self.g[sel] = glass

    def every(self, fn):
        for i in range(4):
            for j in range(4):
                fn(i, j)

    def window(self, u, v, w, h, panes=2, frame="E9E6DE", glass="33505C", deep=0.14, sill=True, lit=1.0, bars=False):
        """Window with its lower left corner at (u, v); sizes in cells."""
        fu, fv = 0.05 / self.bay, 0.05 / self.floor
        self.rect(u - fu, v - fv, u + w + fu, v + h + fv, -deep * 0.3, frame, 0, 0.5)
        tone = 0.92 + self.rng.random() * 0.16
        self.rect(u, v, u + w, v + h, -deep, np.clip(srgb(glass) * tone, 0, 1), 0, 0.12, lit)
        if self.rng.random() < 0.45:  # half-drawn curtains
            cw = w * (0.18 + self.rng.random() * 0.3)
            col = srgb(["D9CDB8", "C9D3D6", "E2D7C6", "BFC8B4", "D8C0B4"][self.rng.integers(5)])
            self.rect(u, v, u + cw, v + h, -deep - 0.02, col * 0.8, 0, 0.6, lit * 0.8)
        for k in range(1, panes):
            x = u + w * k / panes
            self.rect(x - fu * .5, v, x + fu * .5, v + h, -deep * 0.5, frame, 0, 0.5, 0)
        if bars:
            for k in range(1, 6):
                y = v + h * k / 6
                self.rect(u, y - 0.004, u + w, y + 0.004, -deep * 0.3, frame, 0, 0.5, 0)
        if sill:
            self.rect(u - fu * 2, v - fv * 2.4, u + w + fu * 2, v - fv, 0.07, None)

    def save(self, folder, name, dirt=0.05):
        px = self.bay * 4 / N
        py = self.floor * 4 / N
        d = self.d
        # Shading: how much deeper a point is than its surroundings, at three sizes, plus a soft shadow under ledges.
        ao = np.ones_like(d)
        for m, k in ((0.12, 1.5), (0.35, 0.9), (0.9, 0.42)):
            blur = ndi.gaussian_filter(d, (m / py, m / px), mode="wrap")
            ao -= np.clip(blur - d, 0, 0.6) * k
        shade = np.zeros_like(d)
        for k in range(1, 12):
            off = int(k * 0.05 / py)
            shade = np.maximum(shade, np.clip(np.roll(d, off, 0) - d - k * 0.045, 0, 0.3) * (1 - k / 14))
        ao = np.clip(ao - shade * 1.5, 0.25, 1)
        gx = (np.roll(d, -1, 1) - np.roll(d, 1, 1)) / (2 * px)
        gy = (np.roll(d, -1, 0) - np.roll(d, 1, 0)) / (2 * py)
        grain = ndi.gaussian_filter(self.rng.standard_normal(d.shape).astype(np.float32), 1.1, mode="wrap")
        gx, gy = np.clip(gx, -2.2, 2.2) + grain * 0.02, np.clip(gy, -2.2, 2.2)
        n = np.stack([-gx, -gy, np.ones_like(d)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        streak = ndi.gaussian_filter(self.rng.standard_normal(d.shape).astype(np.float32), (90, 2.4), mode="wrap")
        streak /= np.abs(streak).max()
        patch = ndi.gaussian_filter(self.rng.standard_normal(d.shape).astype(np.float32), 60, mode="wrap")
        patch /= np.abs(patch).max()
        c = self.c * (1 - dirt * np.clip(streak, 0, 1) * (1 - self.g) + 0.035 * patch)[..., None]
        c = np.clip(c * (0.72 + 0.28 * ao)[..., None], 0, 1)
        rgba = np.dstack([c, self.t])
        Image.fromarray((rgba * 255 + .5).astype(np.uint8), "RGBA").save(folder / f"T_{name}_C.png")
        Image.fromarray(((n * 0.5 + 0.5) * 255 + .5).astype(np.uint8), "RGB").save(folder / f"T_{name}_N.png")
        Image.fromarray((np.dstack([self.r, ao, self.g]) * 255 + .5).astype(np.uint8), "RGB").save(folder / f"T_{name}_M.png")


def hdb_windows():
    w = Wall(3.3, 2.8, seed=11)
    w.every(lambda i, j: (w.rect(i, j - 0.03, i + 1, j + 0.03, 0.05, None), w.rect(i - 0.02, j, i + 0.02, j + 1, 0.03, None)))

    def cell(i, j):
        if i % 2 == 0:
            w.window(i + 0.14, j + 0.36, 0.66, 0.44, 3)
            if (i + j) % 3:  # air-con unit on its ledge
                w.rect(i + 0.2, j + 0.06, i + 0.52, j + 0.1, 0.42, None)
                w.rect(i + 0.24, j + 0.1, i + 0.46, j + 0.29, 0.36, "DEDCD4", 0, 0.6)
                w.rect(i + 0.27, j + 0.13, i + 0.38, j + 0.26, 0.33, "8C8F8E", 0, 0.7)
        else:
            w.window(i + 0.1, j + 0.36, 0.5, 0.44, 2)
            w.window(i + 0.72, j + 0.52, 0.17, 0.24, 1, glass="5B7177")
            # bamboo pole sockets with the day's washing
            if (i * 3 + j) % 4 == 1:
                for k in range(5):
                    col = ["E9E4D6", "D9604C", "4E86B0", "E8B64A", "7BA07A"][k]
                    w.rect(i + 0.1 + k * 0.1, j + 0.05, i + 0.18 + k * 0.1, j + 0.28, 0.3, col, 0, 0.9)
                w.rect(i + 0.06, j + 0.28, i + 0.64, j + 0.3, 0.34, "C9A873", 0, 0.7)
    w.every(cell)
    return w


def hdb_corridor():
    w = Wall(3.3, 2.8, seed=12)
    for j in range(4):
        w.rect(0, j + 0.40, 4, j + 0.93, -1.2, "8E8980", 0.25, 0.85)
        w.rect(0, j, 4, j + 0.40, 0.0, "FFFFFF", 1.0, 0.8)
        w.rect(0, j + 0.37, 4, j + 0.405, 0.06, "D8D4CA", 0.4, 0.6)
        w.rect(0, j + 0.93, 4, j + 1.0, 0.05, None)
        for i in range(4):
            w.rect(i + 0.10, j + 0.40, i + 0.36, j + 0.86, -1.24, ["7A5B45", "5C6E79", "8A6A50", "6B7A63"][(i * 7 + j * 5) % 4], 0, 0.6)
            w.rect(i + 0.48, j + 0.50, i + 0.84, j + 0.80, -1.26, "3E545C", 0, 0.2, 0.9)
            for k in range(4):
                w.rect(i + 0.48, j + 0.55 + k * 0.07, i + 0.84, j + 0.557 + k * 0.07, -1.2, "C9C5BB", 0, 0.5, 0)
            if (i * 5 + j * 3) % 4 == 0:  # potted plants on the parapet
                w.rect(i + 0.42, j + 0.40, i + 0.56, j + 0.52, -0.02, "4F8A42", 0, 0.9)
                w.rect(i + 0.62, j + 0.40, i + 0.72, j + 0.49, -0.02, "6BA350", 0, 0.9)
            if i % 2 == 0:
                w.rect(i - 0.04, j, i + 0.04, j + 1, 0.04, None)
    return w


def hdb_end():
    w = Wall(3.3, 2.8, seed=13)
    w.every(lambda i, j: w.rect(i, j - 0.012, i + 1, j + 0.012, -0.03, None))
    for i in range(4):
        w.rect(i - 0.006, 0, i + 0.006, 4, -0.03, None)
    return w


def condo():
    w = Wall(3.6, 3.1, seed=14, rough=0.6)

    def cell(i, j):
        if i % 2 == 0:  # balcony with a glass rail
            w.rect(i + 0.04, j + 0.04, i + 0.96, j + 0.96, -1.1, "6F6A62", 0.2, 0.8)
            w.rect(i + 0.12, j + 0.06, i + 0.88, j + 0.82, -1.16, "2F4853", 0, 0.1, 1.0)
            w.rect(i + 0.49, j + 0.06, i + 0.51, j + 0.82, -1.1, "D7D2C6", 0, 0.5, 0)
            w.rect(i + 0.02, j - 0.02, i + 0.98, j + 0.05, 0.25, "EFEBE2", 0.5, 0.6)
            w.rect(i + 0.04, j + 0.05, i + 0.96, j + 0.36, 0.2, "7FA3AC", 0, 0.08, 0.35)
            w.rect(i + 0.04, j + 0.35, i + 0.96, j + 0.375, 0.24, "D7D2C6", 0, 0.4, 0)
        else:
            w.window(i + 0.12, j + 0.2, 0.76, 0.62, 3, glass="38545F", sill=False)
            w.rect(i + 0.04, j - 0.02, i + 0.96, j + 0.05, 0.12, None)
    w.every(cell)
    return w


def house():
    w = Wall(3.2, 3.2, seed=15)

    def cell(i, j):
        w.window(i + 0.2, j + 0.3, 0.6, 0.45, 2 + (i % 2), glass="3C555D", bars=(i + j) % 2 == 0)
        w.rect(i + 0.14, j + 0.8, i + 0.86, j + 0.85, 0.4, "E3DED2", 0.5, 0.7)
    w.every(cell)
    for j in range(4):
        w.rect(0, j - 0.02, 4, j + 0.03, 0.06, "F1EDE3", 0.6, 0.7)
    return w


def shophouse():
    w = Wall(2.4, 3.8, seed=16)

    def cell(i, j):
        w.rect(i + 0.18, j + 0.14, i + 0.82, j + 0.8, -0.1, "F4EFE4", 0.3, 0.7)
        for k in (0, 1):  # louvred timber shutters
            x = i + 0.21 + k * 0.3
            w.rect(x, j + 0.16, x + 0.28, j + 0.68, -0.05, "5E8F86", 0.35, 0.6)
            for s in range(9):
                w.rect(x + 0.02, j + 0.18 + s * 0.055, x + 0.26, j + 0.2 + s * 0.055, -0.09, "3F6E67", 0.3, 0.7)
        w.rect(i + 0.21, j + 0.7, i + 0.79, j + 0.79, -0.12, "3A525A", 0, 0.15, 0.9)
        w.rect(i - 0.07, j, i + 0.07, j + 1, 0.12, "FBF6EA", 0.55, 0.7)
        w.rect(i - 0.1, j + 0.88, i + 0.1, j + 0.95, 0.2, "FBF6EA", 0.4, 0.7)
        w.rect(i + 0.3, j + 0.84, i + 0.7, j + 0.93, 0.08, "F3C98B", 0.4, 0.7)
    w.every(cell)
    for j in range(4):
        w.rect(0, j + 0.96, 4, j + 1.04, 0.22, "F7F1E4", 0.5, 0.7)
    return w


def shopfront():
    w = Wall(3.6, 3.6, seed=17, rough=0.7)

    def cell(i, j):
        w.rect(i + 0.03, j + 0.02, i + 0.97, j + 0.72, -1.4, "5C564E", 0, 0.8)
        w.rect(i + 0.06, j + 0.04, i + 0.94, j + 0.7, -1.44, ["3B5059", "7A6A54", "4A5A50", "6B4F47"][(i + 2 * j) % 4], 0, 0.25, 0.9)
        for k in range(5):
            w.rect(i + 0.1 + k * 0.17, j + 0.08, i + 0.21 + k * 0.17, j + 0.3 + 0.05 * ((i + k) % 3), -1.3, ["D9604C", "E8B64A", "6BA39A", "D8C6A6", "8FB06A"][(i + k + j) % 5], 0, 0.7, 0.5)
        w.rect(i + 0.02, j + 0.74, i + 0.98, j + 0.95, 0.12, ["D9503C", "2F7F78", "E3A336", "33557F"][(i * 3 + j) % 4], 0, 0.5, 0.55)
        w.rect(i - 0.05, j, i + 0.05, j + 1, 0.05, None)
    w.every(cell)
    return w


def office():
    w = Wall(3.0, 4.0, base="C9CED0", seed=18, rough=0.35)

    def cell(i, j):
        tone = 0.9 + 0.2 * w.rng.random()
        w.rect(i, j, i + 1, j + 0.26, -0.03, np.clip(srgb("6F8C99") * tone, 0, 1), 0.7, 0.22, 0.15)
        w.rect(i, j + 0.26, i + 1, j + 0.97, -0.05, np.clip(srgb("4E7288") * tone, 0, 1), 0.6, 0.07, 1.0)
        w.rect(i - 0.03, j, i + 0.03, j + 1, 0.14, "E4E6E5", 0.75, 0.3, 0)
    w.every(cell)
    for j in range(4):
        w.rect(0, j - 0.02, 4, j + 0.02, 0.05, "D3D7D8", 0.5, 0.3, 0)
        w.rect(0, j + 0.25, 4, j + 0.27, 0.03, "C3C9CB", 0.4, 0.3, 0)
    return w


def mall():
    w = Wall(4.0, 4.6, seed=19, rough=0.55)

    def cell(i, j):
        w.rect(i + 0.02, j + 0.03, i + 0.98, j + 0.97, 0.03, None)
        if j % 2 == 0:
            w.rect(i + 0.05, j + 0.1, i + 0.95, j + 0.78, -0.12, "3A5663", 0, 0.08, 1.0)
            for k in (1, 2):
                w.rect(i + 0.05 + 0.3 * k - 0.006, j + 0.1, i + 0.05 + 0.3 * k + 0.006, j + 0.78, -0.02, "C9CCCB", 0, 0.4, 0)
        elif i % 2:
            w.rect(i + 0.08, j + 0.12, i + 0.92, j + 0.9, 0.12, ["E2725B", "F0B64D", "4FA39B", "6F7FB8"][(i + j) % 4], 0.1, 0.5, 0.35)
    w.every(cell)
    return w


def industrial():
    w = Wall(5.0, 5.0, seed=20, rough=0.7)
    for k in range(80):
        w.rect(k * 0.05, 0, k * 0.05 + 0.025, 4, 0.04, None)

    def cell(i, j):
        w.rect(i + 0.04, j + 0.62, i + 0.96, j + 0.82, -0.06, "48616A", 0, 0.2, 0.8)
        for k in range(1, 5):
            w.rect(i + 0.04 + 0.184 * k - 0.006, j + 0.62, i + 0.04 + 0.184 * k + 0.006, j + 0.82, 0.02, "BFC3C2", 0, 0.5, 0)
        w.rect(i, j + 0.96, i + 1, j + 1.02, 0.1, "D5D2C8", 0.6, 0.7)
    w.every(cell)
    return w


def school():
    w = Wall(3.4, 3.6, seed=21)
    accents = ["E8664F", "F2B441", "3E9C94", "4C82B8"]
    for j in range(4):
        w.rect(0, j + 0.32, 4, j + 0.92, -1.3, "A7A196", 0.3, 0.85)
        w.rect(0, j, 4, j + 0.32, 0.0, "FFFFFF", 1.0, 0.8)
        w.rect(0, j + 0.31, 4, j + 0.335, 0.06, "E5E1D6", 0.3, 0.6)
        w.rect(0, j + 0.92, 4, j + 1.0, 0.1, "FAF6EC", 0.6, 0.7)
        for i in range(4):
            w.rect(i + 0.08, j + 0.42, i + 0.62, j + 0.84, -1.34, "4A6670", 0, 0.15, 1.0)
            for k in range(1, 4):
                w.rect(i + 0.08 + 0.135 * k - 0.006, j + 0.42, i + 0.08 + 0.135 * k + 0.006, j + 0.84, -1.28, "E9E6DE", 0, 0.5, 0)
            w.rect(i + 0.7, j + 0.32, i + 0.92, j + 0.84, -1.34, accents[(i + j) % 4], 0, 0.6)
            if i % 2 == 0:
                w.rect(i - 0.05, j, i + 0.05, j + 1, 0.08, "FAF6EC", 0.7, 0.8)
            else:
                w.rect(i + 0.30, j + 0.06, i + 0.70, j + 0.26, 0.05, accents[(i // 2 + j) % 4], 0.15, 0.6)
    return w


def public():
    w = Wall(4.0, 4.0, seed=22, rough=0.7)

    def cell(i, j):
        for k in range(6):  # vertical fins over glass
            w.rect(i + 0.1 + k * 0.14, j + 0.1, i + 0.13 + k * 0.14, j + 0.9, 0.3, "F3EEE2", 0.5, 0.6)
        w.rect(i, j - 0.03, i + 1, j + 0.05, 0.12, "F3EEE2", 0.7, 0.7)
    w.rect(0, 0, 4, 4, -0.1, "3B5560", 0, 0.12, 0.9)
    for j in range(4):
        w.rect(0, j, 4, j + 0.1, 0.05, "FFFFFF", 1.0, 0.8, 0)
        w.rect(0, j + 0.9, 4, j + 1.0, 0.05, "FFFFFF", 1.0, 0.8, 0)
    w.every(cell)
    for i in range(4):
        w.rect(i - 0.07, 0, i + 0.07, 4, 0.08, "FFFFFF", 1.0, 0.8, 0)
    return w


def generic():
    w = Wall(3.4, 3.3, seed=23)
    w.every(lambda i, j: (w.window(i + 0.16, j + 0.32, 0.68, 0.42, 2 + (i + j) % 2), w.rect(i, j - 0.015, i + 1, j + 0.015, 0.05, None)))
    return w


def carpark():
    w = Wall(5.0, 2.9, seed=24)
    for j in range(4):
        w.rect(0, j + 0.36, 4, j + 0.95, -2.2, "3A3B3C", 0, 0.9, 0.12)
        w.rect(0, j, 4, j + 0.36, 0.0, "FFFFFF", 1.0, 0.8)
        for k in range(16):  # planter box greenery
            if (k * 7 + j * 3) % 5 < 3:
                w.rect(k * 0.25 + 0.02, j + 0.3, k * 0.25 + 0.24, j + 0.44 + 0.03 * ((k + j) % 3), 0.1, ["4F8A42", "6BA350", "3E7A3C"][(k + j) % 3], 0, 0.9)
    for i in range(4):
        w.rect(i - 0.05, 0, i + 0.05, 4, 0.02, "FFFFFF", 0.9, 0.8, 0)
    return w


def voiddeck():
    """The wall you see at the back of a void deck: letterboxes, lift doors, a mural and notices."""
    w = Wall(4.0, 3.6, seed=25)

    def cell(i, j):
        k = (i + j * 2) % 4
        w.rect(i, j, i + 1, j + 0.14, 0.03, "B9705A", 0.1, 0.6)
        if k == 0:
            w.rect(i + 0.15, j + 0.2, i + 0.85, j + 0.62, 0.12, "9FA7A8", 0, 0.35)
            for a in range(9):
                for b in range(5):
                    w.rect(i + 0.17 + a * 0.075, j + 0.22 + b * 0.078, i + 0.235 + a * 0.075, j + 0.285 + b * 0.078, 0.14, "7F898B", 0, 0.35)
        elif k == 1:
            for a in (0, 1):
                w.rect(i + 0.12 + a * 0.42, j + 0.02, i + 0.46 + a * 0.42, j + 0.66, -0.08, "8E9698", 0, 0.25)
                w.rect(i + 0.285 + a * 0.42, j + 0.02, i + 0.295 + a * 0.42, j + 0.66, -0.12, "4E5557", 0, 0.5)
            w.rect(i + 0.12, j + 0.72, i + 0.88, j + 0.78, 0.04, "E3A336", 0, 0.5, 0.6)
        elif k == 2:
            for a, col in enumerate(("E8664F", "F2B441", "3E9C94", "4C82B8", "8C6BB1", "7BB661")):
                w.rect(i + 0.06 + a * 0.15, j + 0.2, i + 0.2 + a * 0.15, j + 0.45 + 0.06 * ((a * 5) % 4), 0.01, col, 0.05, 0.7)
        else:
            w.rect(i + 0.2, j + 0.3, i + 0.8, j + 0.7, 0.06, "3F6F62", 0, 0.7)
            for a in range(6):
                w.rect(i + 0.23 + (a % 3) * 0.19, j + 0.33 + (a // 3) * 0.19, i + 0.38 + (a % 3) * 0.19, j + 0.49 + (a // 3) * 0.19, 0.07, ["F4F0E4", "F7D98B", "D7E6EA"][a % 3], 0, 0.8)
    w.every(cell)
    return w


def digits(folder):
    """Block numbers, as painted on HDB gable ends: white letters on a clear background."""
    from PIL import ImageDraw, ImageFont
    font = None
    for f in ("bahnschrift.ttf", "arialbd.ttf", "segoeuib.ttf"):
        try:
            font = ImageFont.truetype(f, 236)
            break
        except OSError:
            continue
    im = Image.new("L", (2048, 1280), 0)
    d = ImageDraw.Draw(im)
    for k, ch in enumerate("0123456789ABCDEFGHJKLMNPQRSTUVWXYZ-/ "):
        x, y = (k % 8) * 256, (k // 8) * 256
        b = d.textbbox((0, 0), ch, font=font)
        d.text((x + 128 - (b[0] + b[2]) / 2, y + 128 - (b[1] + b[3]) / 2), ch, 255, font=font)
    im.save(folder / "T_Number.png")


def ground_details(folder):
    """Small tiling patterns that keep the ground interesting underfoot. RGB = grass, paving, asphalt; alpha unused."""
    rng = np.random.default_rng(5)

    def noise(s, sy=None):
        n = ndi.gaussian_filter(rng.standard_normal((N, N)).astype(np.float32), (sy or s, s), mode="wrap")
        return (n - n.min()) / (n.max() - n.min())
    grass = np.clip(0.5 + (noise(1.4, 3.2) - 0.5) * 1.1 + (noise(14) - 0.5) * 0.5, 0, 1)
    asphalt = np.clip(0.5 + (noise(0.8) - 0.5) * 0.7 + (noise(40) - 0.5) * 0.35, 0, 1)
    yy, xx = np.mgrid[0:N, 0:N]
    tile = N // 8
    row = yy // tile
    joint = ((yy % tile) < 5) | (((xx + (row % 2) * tile // 2) % tile) < 5)
    each = rng.random((8, 8))[row % 8, ((xx + (row % 2) * tile // 2) // tile) % 8]
    paving = np.where(joint, 0.22, 0.5 + (each - 0.5) * 0.22 + (noise(2) - 0.5) * 0.25)
    Image.fromarray((np.dstack([grass, paving, asphalt]) * 255).astype(np.uint8), "RGB").save(folder / "T_GroundDetail.png")
    waves = np.zeros((N, N), np.float32)
    for _ in range(46):
        k = rng.integers(-9, 10, 2)
        if not k.any():
            continue
        amp = 1 / (1 + np.hypot(*k)) ** 1.1
        waves += amp * np.sin(2 * np.pi * (k[0] * xx + k[1] * yy) / N + rng.random() * 6.28)
    gx, gy = (np.roll(waves, -1, 1) - np.roll(waves, 1, 1)) * 9, (np.roll(waves, -1, 0) - np.roll(waves, 1, 0)) * 9
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * .5 + .5) * 255).astype(np.uint8), "RGB").save(folder / "T_Waves_N.png")
    tn = noise(3) * 0.6 + noise(12) * 0.4
    Image.fromarray((np.dstack([tn, noise(24), noise(70)]) * 255).astype(np.uint8), "RGB").save(folder / "T_Noise.png")


WALLS = dict(HDB_Win=hdb_windows, HDB_Cor=hdb_corridor, HDB_End=hdb_end, Condo=condo, House=house, Shophouse=shophouse, Shopfront=shopfront, Office=office, Mall=mall,
             Industrial=industrial, School=school, Public=public, Generic=generic, Carpark=carpark, VoidDeck=voiddeck)
# bay width and floor height in metres; build_city.py reads these
SIZES = dict(HDB_Win=(3.3, 2.8), HDB_Cor=(3.3, 2.8), HDB_End=(3.3, 2.8), Condo=(3.6, 3.1), House=(3.2, 3.2), Shophouse=(2.4, 3.8), Shopfront=(3.6, 3.6), Office=(3.0, 4.0), Mall=(4.0, 4.6),
             Industrial=(5.0, 5.0), School=(3.4, 3.6), Public=(4.0, 4.0), Generic=(3.4, 3.3), Carpark=(5.0, 2.9), VoidDeck=(4.0, 3.6))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for name, fn in WALLS.items():
        fn().save(a.out, name)
    digits(a.out)
    ground_details(a.out)
    names = list(WALLS)
    sheet = Image.new("RGB", (5 * 400, 3 * 400))
    for k, name in enumerate(names):
        im = Image.open(a.out / f"T_{name}_C.png").convert("RGB").resize((396, 396), Image.LANCZOS)
        sheet.paste(im, ((k % 5) * 400 + 2, (k // 5) * 400 + 2))
    prev = a.out.resolve().parents[2] / "_ll-cache" / "previews"
    prev.mkdir(parents=True, exist_ok=True)
    sheet.save(prev / "facades.png")
    print(len(names), "wall textures;", round(sum(f.stat().st_size for f in a.out.glob("*.png")) / 1e6), "MB")
