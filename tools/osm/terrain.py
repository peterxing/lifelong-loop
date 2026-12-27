#!/usr/bin/env python3
"""Step 2 of the map: Singapore's bare ground as a 50 m height grid.

    py tools\\osm\\terrain.py --sg sg.pkl --cache <folder> --out terrain.npz

Source: Mapzen/AWS Terrain Tiles ("terrarium", mostly NASA SRTM). Radar sees the tops of
buildings and trees, so this filters them out where OpenStreetMap says there are buildings.
"""
import argparse
import io
import math
import pickle
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pyproj
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

X0, Y0, X1, Y1 = -26000, -18000, 30000, 16000  # world bounds in metres, matches build_city.py
CELL = 50
Z = 13
E0, N0 = 28001.642, 38744.572
BACK = pyproj.Transformer.from_crs(3414, 4326, always_xy=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sg", required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    fine = 25
    xs, ys = np.arange(X0, X1 + 1, fine), np.arange(Y0, Y1 + 1, fine)
    gx, gy = np.meshgrid(xs, ys)
    lon, lat = BACK.transform(gx + E0, gy + N0)
    n = 2 ** Z
    px = (lon + 180) / 360 * n
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
    tx0, tx1, ty0, ty1 = int(px.min()), int(px.max()), int(py.min()), int(py.max())

    def tile(xy):
        f = a.cache / f"{Z}-{xy[0]}-{xy[1]}.png"
        for i in range(4):
            if f.exists():
                break
            try:
                f.write_bytes(urllib.request.urlopen(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{xy[0]}/{xy[1]}.png", timeout=40).read())
            except OSError:
                time.sleep(2 + i)
        im = np.asarray(Image.open(io.BytesIO(f.read_bytes())).convert("RGB")).astype(np.float32)
        return xy, im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768

    dem = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256), np.float32)
    todo = [(x, y) for x in range(tx0, tx1 + 1) for y in range(ty0, ty1 + 1)]
    with ThreadPoolExecutor(8) as pool:
        for (x, y), h in pool.map(tile, todo):
            dem[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = h
    h = ndi.map_coordinates(dem, [(py - ty0) * 256 - 0.5, (px - tx0) * 256 - 0.5], order=1, mode="nearest")
    print(f"{len(todo)} elevation tiles, raw range {h.min():.0f} to {h.max():.0f} m")

    d = pickle.load(open(a.sg, "rb"))
    size = (len(xs), len(ys))

    def raster(polys):
        im = Image.new("L", size, 0)
        dr = ImageDraw.Draw(im)
        for p in polys:
            dr.polygon([((x - X0) / fine, (y - Y0) / fine) for x, y in p.exterior.coords], fill=1)
            for r in p.interiors:
                dr.polygon([((x - X0) / fine, (y - Y0) / fine) for x, y in r.coords], fill=0)
        return np.asarray(im).astype(np.float32)

    land = raster(d["land"])
    built = raster([p for _, ps, _ in d["buildings"] for p in ps if p.area > 60])
    wood = raster([p for _, ps, t in d["areas"] if t.get("natural") == "wood" or t.get("landuse") == "forest" for p in ps])
    water = raster([p for _, ps, t in d["areas"] if t.get("natural") == "water" for p in ps])

    h = np.where(land > 0, np.maximum(h, 0), 0)
    density = ndi.gaussian_filter(built, 5)
    town = np.clip(density * 6, 0, 1)
    opened = ndi.gaussian_filter(ndi.grey_opening(h, size=(13, 13)), 3)
    low = ndi.percentile_filter(h, 20, size=(9, 9))
    ground = h * (1 - town) + np.minimum(opened + 1.5, low) * town
    canopy = np.clip(ndi.gaussian_filter(wood, 2), 0, 1)
    ground -= canopy * np.clip(ground - 6, 0, 7)  # SRTM reads about 7 m up into dense forest
    # Average only over land, so the coast isn't dragged down by the sea.
    w = np.maximum(ndi.gaussian_filter(land, 3.2), 1e-3)
    ground = ndi.gaussian_filter(ground * land, 3.2) / w
    # Lakes and reservoirs are flat.
    lab, k = ndi.label(water > 0)
    if k:
        level = ndi.labeled_comprehension(ground, lab, np.arange(1, k + 1), lambda v: np.percentile(v, 25), np.float32, 0)
        flat = np.concatenate([[0], level])[lab]
        soft = np.clip(ndi.gaussian_filter((water > 0).astype(np.float32), 1.2) * 1.6, 0, 1)
        near = ndi.maximum_filter(flat, size=5)
        ground = np.where(lab > 0, flat, ground * (1 - soft) + np.where(near > 0, near, ground) * soft)
    shore = ndi.distance_transform_edt(land > 0) * fine
    ground = np.maximum(ground, 2.2)
    ground = 2.2 + (ground - 2.2) * np.clip(shore / 220, 0, 1)
    ground = np.where(land > 0, ground, 2.2)
    ground = ndi.gaussian_filter(ground, 1.0)

    step = CELL // fine
    out = ground[::step, ::step].astype(np.float32)
    np.savez_compressed(a.out, h=out, x0=X0, y0=Y0, cell=CELL)

    def at(x, y):
        return out[int(round((y - Y0) / CELL)), int(round((x - X0) / CELL))]

    print("grid", out.shape, f"max {out.max():.0f} m")
    for name, x, y, want in (("Bukit Timah Hill", -6370, -1230, 163), ("Mount Faber", -1700, -10650, 94), ("Ang Mo Kio", 2000, 300, 20), ("Toa Payoh", 1500, -3700, 12), ("Punggol", 8000, 4400, 8), ("NUS Kent Ridge", -6300, -7900, 40), ("NTU", -16700, -2100, 35), ("Marina Bay", 3000, -9000, 3)):
        window = out[max(0, int((y - Y0) / CELL) - 8):int((y - Y0) / CELL) + 9, max(0, int((x - X0) / CELL) - 8):int((x - X0) / CELL) + 9]
        print(f"  {name}: {at(x, y):.0f} m at the point, {window.max():.0f} m highest within 400 m (map: about {want} m)")


if __name__ == "__main__":
    main()
