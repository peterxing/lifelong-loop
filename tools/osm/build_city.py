#!/usr/bin/env python3
"""Step 4 of the map: turn each 2 km tile into meshes, a ground picture and a list of trees.

    py tools\\osm\\build_city.py --tiles <folder> --terrain terrain.npz --out <folder> [--only 14_4 15_4] [--workers 4]

For each tile it writes:
  G_i_j.llm   the ground: roads, pavements, courts, water, banks (one piece, no overlaps)
  B_i_j.llm   buildings, flyovers, viaducts, covered walkways
  M_i_j.llm   road markings and painted block numbers (hidden beyond a few hundred metres)
  G_i_j.png   what the ground looks like from above; alpha is how much sky each spot sees
  V_i_j.npy   trees and shrubs: kind, x, y, z, turn, size
All coordinates in the .llm files are metres from the tile's south-west corner; z is metres above sea level.
"""
import argparse
import math
import os
import pickle
import struct
import sys
import time

# The maths library sets memory aside for every processor thread. One per worker is plenty here,
# and it saves more than a gigabyte each. This has to happen before numpy loads.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
import shapely
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box

sys.path.insert(0, str(Path(__file__).parent))
from facades import SIZES  # noqa: E402
from prepare import TILE, X0, Y0, Ground, num, seed, smooth  # noqa: E402

CELL = 50
KERB = 0.11
WALLS_ONLY = os.environ.get("LL_WALLS_ONLY") == "1"  # passed to the workers through the environment
GROUND_ONLY = os.environ.get("LL_GROUND_ONLY") == "1"


def lin(hexa):
    return np.array([int(hexa[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in getattr(g, "geoms", []) for p in polys(p)]


def clip(g, x0, y0, x1, y1):
    """Cut a shape to a rectangle: the quick way, or the careful way when the quick way trips on a sliver."""
    if g.is_empty:
        return g
    try:
        return shapely.clip_by_rect(g, x0, y0, x1, y1)
    except shapely.errors.GEOSException:
        g = g if g.is_valid else shapely.make_valid(g)
        return shapely.intersection(g, box(x0, y0, x1, y1), grid_size=0.005)


def sound(g):
    """The same shape, valid, with any stray lines and points left behind by earlier cuts removed."""
    if g.is_valid and g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    return MultiPolygon([p for p in polys(shapely.make_valid(g)) if p.area > 1e-4])


def both(a, b):
    try:
        return shapely.intersection(a, b)
    except shapely.errors.GEOSException:
        return shapely.intersection(sound(a), sound(b), grid_size=0.005)


def less(a, b):
    try:
        return shapely.difference(a, b)
    except shapely.errors.GEOSException:
        return shapely.difference(sound(a), sound(b), grid_size=0.005)


def ccw(p):
    return shapely.geometry.polygon.orient(p, 1.0)


def tri(p):
    """Triangulate a polygon: (points, triangles)."""
    rings = [np.asarray(p.exterior.coords)[:-1, :2]] + [np.asarray(h.coords)[:-1, :2] for h in p.interiors]
    v = np.vstack(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    t = earcut.triangulate_float64(v, ends).reshape(-1, 3)
    if len(t):
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        flip = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
        t[flip] = t[flip][:, ::-1]
    return v, t


class Mesh:
    """Triangles sorted by material."""

    def __init__(self):
        self.s = {}

    def add(self, mat, pos, tris, nrm, uv=None, col=(1, 1, 1, 1), uv1=(0, 0)):
        pos = np.asarray(pos, np.float64)
        n = len(pos)
        if not n or not len(tris):
            return
        s = self.s.setdefault(mat, dict(p=[], n=[], u=[], w=[], c=[], t=[], k=0))
        nrm, col, uv1 = np.asarray(nrm, np.float32), np.asarray(col, np.float32), np.asarray(uv1, np.float32)
        s["p"].append(pos)
        s["n"].append(np.broadcast_to(nrm, (n, 3)))
        s["u"].append(np.zeros((n, 2), np.float32) if uv is None else np.asarray(uv, np.float32))
        s["w"].append(np.broadcast_to(uv1, (n, 2)))
        if col.shape[-1] == 3:
            col = np.concatenate([col, np.ones((*col.shape[:-1], 1), np.float32)], -1)
        s["c"].append(np.broadcast_to(col, (n, 4)))
        s["t"].append(np.asarray(tris, np.int64) + s["k"])
        s["k"] += n

    def count(self):
        return sum(sum(len(t) for t in s["t"]) for s in self.s.values())

    def save(self, path, ox, oy):
        with open(path, "wb") as f:
            f.write(b"LLM1" + struct.pack("<I", len(self.s)))
            for mat, s in sorted(self.s.items()):
                p = np.concatenate(s["p"]) - (ox, oy, 0)
                t = np.concatenate(s["t"]).astype(np.uint32)
                f.write(mat.encode().ljust(32, b"\0") + struct.pack("<II", len(p), len(t)))
                f.write(p.astype("<f4").tobytes())
                f.write((np.clip(np.concatenate(s["n"]), -1, 1) * 127).round().astype(np.int8).tobytes())
                f.write(np.concatenate(s["u"]).astype("<f4").tobytes())
                f.write(np.concatenate(s["w"]).astype("<f4").tobytes())
                f.write((np.clip(np.concatenate(s["c"]), 0, 1) * 255).round().astype(np.uint8).tobytes())
                f.write(t.astype("<u4").tobytes())


def side_points(p, d):
    """Shift a polyline sideways: positive is to the left."""
    e = np.diff(p, axis=0)
    l = np.maximum(np.hypot(e[:, 0], e[:, 1]), 1e-6)
    n = np.stack([-e[:, 1] / l, e[:, 0] / l], 1)
    m = np.vstack([n[:1], n[:-1] + n[1:], n[-1:]])
    k = np.maximum(np.hypot(m[:, 0], m[:, 1]), 1e-6)
    m /= k[:, None]
    cos = np.clip(np.einsum("ij,ij->i", m, np.vstack([n[:1], n])), 0.35, 1)
    return p + m * (d / cos)[:, None]


def along(p):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


def at(p, s, q):
    """Points and directions at distances q along a polyline with cumulative length s."""
    i = np.clip(np.searchsorted(s, q, "right") - 1, 0, len(p) - 2)
    seg = np.maximum(s[i + 1] - s[i], 1e-6)
    t = ((q - s[i]) / seg)[:, None]
    d = (p[i + 1] - p[i]) / seg[:, None]
    return p[i] * (1 - t) + p[i + 1] * t, d


# Paint schemes seen on HDB estates: main wall, accent, second accent.
HDB = [("F3EFE6", "C9553D", "E9A13B"), ("F1E6D2", "8A5A3C", "C98F55"), ("EEF1F2", "3E78A8", "8DB8D6"), ("F6E2D0", "9C3F3C", "E3A08A"), ("EAF0E2", "5E8F55", "B9CF8E"), ("F7EFD2", "D8A12F", "8C6B2E"),
       ("E9ECEC", "2F8C86", "9ED0C6"), ("F4E4E1", "B65D74", "E3B5BE"), ("EDEAE2", "5A6472", "B8BEC6"), ("F5EBDC", "D9723E", "4E7F8C"), ("EFEDE8", "7A5C99", "C7B5DA"), ("F2EEDF", "3F6E52", "D3B15A")]
HOUSE = ["F4EFE4", "F1E7D6", "EFE3DA", "E8ECE8", "F3E6CF", "E5E0D6", "F0DCCB", "E1E8EA", "F6F1E6", "DDD5C8"]
SHOP = ["F2D7C4", "CFE2DC", "F4E3B2", "D7DDEB", "E9C6C0", "DCE8CF", "F6EFE0", "C9DDE8", "EFD3DF", "F3E9D2"]
TILES = ["B4583A", "A34E35", "C4704A", "8E4A38", "7C5A4A", "6E7F77", "5F6E78", "9A5B40"]
GREY = ["D9D5CB", "CFCBC1", "E2DED4", "C6C6C2", "D3CFC8", "DDD6C9"]

ZONES = {  # ground colour, tree density (0-255), kind of planting
    "residential": ("9FAE7C", 34, 3), "industrial": ("B3ADA0", 9, 3), "commercial": ("C2BBAD", 12, 3), "retail": ("C6BEAF", 10, 3), "construction": ("BE9B74", 0, 0), "military": ("93A56F", 40, 3), "religious": ("A9B086", 26, 3),
    "forest": ("47692F", 118, 1), "wood": ("456B30", 122, 1), "scrub": ("6F8A49", 52, 1), "grass": ("8CAB57", 14, 2), "grassland": ("95AE5C", 10, 2), "meadow": ("98B05F", 8, 2), "recreation_ground": ("8DAB5A", 16, 2), "village_green": ("8DAB5A", 16, 2),
    "park": ("86A653", 52, 2), "garden": ("80A152", 56, 2), "nature_reserve": ("55773A", 84, 1), "golf_course": ("8FB358", 22, 6), "sports_centre": ("A9B38C", 14, 3), "playground": ("C98E64", 10, 2), "beach": ("E6D3A6", 6, 5), "sand": ("E3D2A8", 4, 5),
    "wetland": ("5F7B45", 90, 4), "mud": ("8E8061", 0, 0), "cemetery": ("93A76D", 26, 2), "farmland": ("8FA55A", 4, 2), "plant_nursery": ("7F9C52", 20, 2), "allotments": ("8AA45A", 14, 2), "flowerbed": ("B0788A", 0, 0), "orchard": ("7C9A4E", 60, 2),
    "school": ("B9B79A", 20, 3), "college": ("A8AF86", 34, 3), "university": ("8FA865", 46, 3), "kindergarten": ("C4B79A", 12, 3), "hospital": ("B8B7A2", 20, 3), "parking": ("8D8C88", 8, 3), "aerodrome": ("9DAE72", 0, 0), "runway": ("6B6C6E", 0, 0), "taxiway": ("77787A", 0, 0), "apron": ("A3A29D", 0, 0),
    "fairway": ("9CC25F", 0, 6), "green": ("A9CF68", 0, 6), "bunker": ("EBDDB4", 0, 0), "rough": ("7F9F4C", 30, 6), "tee": ("A4CB66", 0, 6), "track": ("B5583F", 0, 0), "stadium": ("B7B5AC", 6, 3), "brownfield": ("B39C78", 6, 2), "greenfield": ("93AA60", 14, 2), "railway": ("A79E8F", 0, 0), "landfill": ("A5A070", 4, 2),
    "pedestrian": ("CFC6B4", 14, 3), "footway": ("CBC2B0", 6, 3), "marketplace": ("C9BFAE", 6, 3), "rock": ("8F8A80", 6, 2), "dog_park": ("93AA60", 18, 2), "water_park": ("BFCBBE", 10, 2), "depot": ("A9A498", 2, 3), "farmyard": ("A39A78", 6, 2), "garages": ("B1AB9F", 2, 3)}
ORDER = ["aerodrome", "military", "residential", "industrial", "commercial", "retail", "religious", "nature_reserve", "golf_course", "park", "recreation_ground", "college", "university", "school", "hospital", "kindergarten", "sports_centre", "stadium", "forest", "wood", "wetland", "scrub", "grassland", "meadow",
         "greenfield", "brownfield", "farmland", "allotments", "plant_nursery", "orchard", "cemetery", "railway", "depot", "garages", "farmyard", "landfill", "construction", "garden", "grass", "village_green", "dog_park", "rough", "fairway", "green", "tee", "bunker", "beach", "sand", "mud", "rock", "flowerbed", "water_park", "apron", "taxiway", "runway",
         "parking", "marketplace", "pedestrian", "footway", "playground", "track"]
COURT = dict(basketball="3F7F6E", tennis="3B7C9C", football="7FB24B", soccer="7FB24B", futsal="3D8B63", multi="C2603F", badminton="4B8F6B", volleyball="D8B06A", hockey="3C77A6", netball="4E7DA8", athletics="B5583F", cricket="8FBA58", rugby="7FB24B", skateboard="A9A7A2", table_tennis="4A7BA3", field_hockey="3C77A6", sepak_takraw="B4604A")

# Vegetation kinds, in the order the game expects.
VEG = ["RainTree_A", "RainTree_B", "RainTree_C", "Angsana_A", "Angsana_B", "YellowFlame_A", "Tabebuia_A", "Frangipani_A", "RoyalPalm_A", "CoconutPalm_A", "Forest_A", "Forest_B", "Forest_C", "Mangrove_A", "Shrub_A", "Shrub_B", "Shrub_C", "Bougainvillea_Planter"]
VI = {n: i for i, n in enumerate(VEG)}


def area_kind(t):
    for k in ("golf", "landuse", "natural", "leisure", "amenity", "aeroway"):
        v = t.get(k)
        if v in ZONES:
            return v
    if t.get("highway") in ("pedestrian", "footway") or t.get("area:highway") in ("footway", "pedestrian"):
        return "pedestrian"
    return None


class Tile:
    def __init__(self, path, ground, out):
        self.t = pickle.load(open(path, "rb"))
        self.i, self.j = self.t["ij"]
        self.x0, self.y0 = X0 + self.i * TILE, Y0 + self.j * TILE
        self.box = box(self.x0, self.y0, self.x0 + TILE, self.y0 + TILE)
        self.g, self.out = ground, Path(out)
        self.G, self.B, self.M = Mesh(), Mesh(), Mesh()
        self.rng = np.random.default_rng(self.i * 1000 + self.j)

    # -------------------------------------------------------------- maps drawn from above
    def draw(self, size, margin=0):
        k = size / (TILE + 2 * margin)
        ox, oy = self.x0 - margin, self.y0 - margin
        im = Image.new("RGB", (size, size))
        return im, ImageDraw.Draw(im), lambda c: [((x - ox) * k, size - (y - oy) * k) for x, y, *_ in c]

    def sky(self):
        """Share of the sky each 4 m square can see past the buildings around it."""
        m, r = 160, 4
        n = (TILE + 2 * m) // r
        im = Image.new("F", (n, n), 0)
        d = ImageDraw.Draw(im)
        xy = lambda c: [((x - self.x0 + m) / r, n - (y - self.y0 + m) / r) for x, y, *_ in c]
        for p, h, z0, cls in sorted(self.t.get("foot", []), key=lambda f: f[1]):
            if z0 < 3 and cls != "roof":
                d.polygon(xy(p.exterior.coords), fill=float(h))
        H = np.asarray(im)
        open_ = np.zeros_like(H)
        for k in range(16):
            a = k * math.tau / 16
            worst = np.zeros_like(H)
            for dist in (1, 2, 3, 5, 8, 13, 21, 34):
                worst = np.maximum(worst, ndi.shift(H, (math.sin(a) * dist, math.cos(a) * dist), order=0, mode="nearest") / (dist * r))
            open_ += 1 / (1 + worst ** 2)
        s = ndi.gaussian_filter(open_ / 16, 0.8)
        self.svf, self.svf_m, self.svf_r = s, m, r
        self.foot_h = H

    def ao(self, x, y):
        px = (np.asarray(x) - self.x0 + self.svf_m) / self.svf_r - 0.5
        py = self.svf.shape[0] - (np.asarray(y) - self.y0 + self.svf_m) / self.svf_r - 0.5
        v = ndi.map_coordinates(self.svf, [np.atleast_1d(py), np.atleast_1d(px)], order=1, mode="nearest")
        return v if np.ndim(x) else float(v[0])

    # -------------------------------------------------------------- ground
    def split_roads(self):
        """Roads on the ground, and the pieces that stand on bridges or ramps."""
        self.low, self.high = [], []
        for r in self.t.get("roads", []):
            z, p = r["z"], r["p"]
            up = np.maximum(z[:-1], z[1:]) > 0.28
            i = 0
            while i < len(up):
                k = i
                while k < len(up) and up[k] == up[i]:
                    k += 1
                (self.high if up[i] else self.low).append((r, p[i:k + 1], z[i:k + 1], i == 0, k == len(up)))
                i = k

    def ground_shapes(self):
        t = self.t
        asph, walk, cyc = [], [], []
        for r, p, z, _, _ in self.low:
            if r["covered"]:
                continue
            ln = LineString(p)
            asph.append(shapely.buffer(ln, r["w"] / 2, quad_segs=3))
            if 3 <= r["rank"] <= 7 and ln.length > 3 and r["svc"] == "":
                if r["one"]:
                    q = p[::-1] if r["rev"] else p
                    walk.append(shapely.buffer(LineString(q), r["w"] / 2 + 2.3, single_sided=True, quad_segs=2))
                else:
                    walk.append(shapely.buffer(ln, r["w"] / 2 + 2.1, quad_segs=2))
        for w in t.get("paths", []):
            up = np.maximum(w["z"][:-1], w["z"][1:]) > 0.3
            if up.all():
                continue
            segs = [w["p"]] if not up.any() else [w["p"][k:k + 2] for k in range(len(up)) if not up[k]]
            for s in segs:
                (cyc if w["cls"] == "cycleway" else walk).append(shapely.buffer(LineString(s), w["w"] / 2, quad_segs=2))
        water, pools, courts = [], [], []
        for p, tt in t.get("areas", []):
            if tt.get("natural") == "water" or tt.get("waterway") in ("riverbank", "dock"):
                water.append(p)
            elif tt.get("leisure") == "swimming_pool":
                pools.append(p)
            elif tt.get("leisure") == "pitch":
                sport, top = tt.get("sport", "").split(";")[0], tt.get("surface", "")
                # Big pitches with nothing more said about them are fields, not hard courts.
                field = "grass" in top or "turf" in top or (sport in ("", "multi") and not top and p.area > 1200)
                courts.append((p, "7FB24B" if field else COURT.get(sport, "B4704F"), tt.get("sport", "")))
            elif area_kind(tt) == "pedestrian":
                walk.append(p)
        for pts, kind, w in t.get("waterlines", []):
            if kind in ("river", "canal") or w >= 3:
                water.append(shapely.buffer(LineString(pts), w / 2, cap_style="flat", quad_segs=2))
        clean = lambda gs, tol: shapely.simplify(shapely.union_all([g for g in gs if g is not None and not g.is_empty]) if gs else Polygon(), tol)
        self.A, self.P, self.C, self.W = clean(asph, 0.06), clean(walk, 0.08), clean(cyc, 0.08), clean(water, 0.3)
        self.pools, self.courts = pools, courts
        self.land = t["land"]

    def surface(self, mesh, mat, piece, dz, col):
        """Lay one polygon on the terrain, cut so it follows every fold exactly."""
        for q in polys(piece):
            if q.area < 0.02:
                continue
            v, tr = tri(q)
            z = self.g(v[:, 0], v[:, 1]) + dz
            e = 6.0
            nx = -(self.g(v[:, 0] + e, v[:, 1]) - self.g(v[:, 0] - e, v[:, 1])) / (2 * e)
            ny = -(self.g(v[:, 0], v[:, 1] + e) - self.g(v[:, 0], v[:, 1] - e)) / (2 * e)
            n = np.stack([nx, ny, np.ones_like(nx)], 1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            uv = np.stack([(v[:, 0] - self.x0) / TILE, 1 - (v[:, 1] - self.y0) / TILE], 1)
            mesh.add(mat, np.column_stack([v, z]), tr, n, uv, col)

    def edge_wall(self, piece, cell, z_hi, z_lo, mat, col, only=None):
        """Vertical faces along a polygon's own edges (not where the cell grid cut it)."""
        x0, y0, x1, y1 = cell
        for q in polys(piece):
            q = ccw(q)
            for ring in [q.exterior, *q.interiors]:
                c = np.asarray(ring.coords)[:, :2]
                a, b = c[:-1], c[1:]
                keep = ~((np.abs(a[:, 0] - b[:, 0]) < 1e-6) & ((np.abs(a[:, 0] - x0) < 1e-6) | (np.abs(a[:, 0] - x1) < 1e-6)) | (np.abs(a[:, 1] - b[:, 1]) < 1e-6) & ((np.abs(a[:, 1] - y0) < 1e-6) | (np.abs(a[:, 1] - y1) < 1e-6)))
                a, b = a[keep], b[keep]
                if not len(a):
                    continue
                d = b - a
                l = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
                n = np.column_stack([d[:, 1] / l, -d[:, 0] / l, np.zeros(len(l))])
                za, zb = self.g(a[:, 0], a[:, 1]), self.g(b[:, 0], b[:, 1])
                v = np.stack([np.column_stack([a, za + z_lo]), np.column_stack([b, zb + z_lo]), np.column_stack([b, zb + z_hi]), np.column_stack([a, za + z_hi])], 1).reshape(-1, 3)
                k = np.arange(len(a))[:, None] * 4
                uv = np.stack([(v[:, 0] - self.x0) / TILE, 1 - (v[:, 1] - self.y0) / TILE], 1)
                self.G.add(mat, v, np.vstack([k + (0, 1, 2), k + (0, 2, 3)]), np.repeat(n, 4, 0), uv, col)

    def build_ground(self):
        B = 250
        court_u = shapely.union_all([p for p, *_ in self.courts]) if self.courts else Polygon()
        pool_u = shapely.union_all(self.pools) if self.pools else Polygon()
        full = [shapely.make_valid(g) if not g.is_valid else g for g in (self.land, self.A, self.P, self.C, self.W, court_u, pool_u)]
        rows = lambda g, x, y, s: clip(g, x, y, x + s, y + s)
        half = [[[rows(g, self.x0 + a * 500, self.y0 + b * 500, 500) for g in full] for b in range(4)] for a in range(4)]
        for a in range(TILE // B):
            for b in range(TILE // B):
                x, y = self.x0 + a * B, self.y0 + b * B
                land, A, P, C, W, K, S = (rows(g, x, y, B) for g in half[a // 2][b // 2])
                if land.is_empty:
                    continue
                try:
                    A = both(A, land.buffer(6))
                    P = less(both(P, land), A)
                    C = less(less(both(C, land), A), P)
                    W = both(W, land)
                    hard = shapely.union_all([A, P, C])
                    P, C = less(P, W), less(C, W)
                    K = less(less(K, hard), W)
                    S = less(S, hard)
                    dry = less(land, W)
                    T = less(less(less(dry, hard), K), S)
                except shapely.errors.GEOSException:
                    fix = lambda g: shapely.buffer(shapely.set_precision(g, 0.02), 0)
                    land, A, P, C, W, K, S = map(fix, (land, A, P, C, W, K, S))
                    hard = shapely.union_all([A, P, C])
                    P, C = P.difference(A), C.difference(A).difference(P)
                    K, S = K.difference(hard), S.difference(hard)
                    dry = land.difference(W)
                    T = dry.difference(hard).difference(K).difference(S)
                for u in range(B // CELL):
                    for v in range(B // CELL):
                        cx, cy = x + u * CELL, y + v * CELL
                        cell = (cx, cy, cx + CELL, cy + CELL)
                        z = self.g(np.array([cx, cx + CELL - .01, cx, cx + CELL - .01]), np.array([cy, cy, cy + CELL - .01, cy + CELL - .01]))
                        bend = abs(z[0] + z[3] - z[1] - z[2]) > 0.05
                        halves = [Polygon([(cx, cy), (cx + CELL, cy), (cx + CELL, cy + CELL)]), Polygon([(cx, cy), (cx + CELL, cy + CELL), (cx, cy + CELL)])] if bend else [None]
                        for g, mat, dz, col in ((T, "Ground", 0, (0, 0, 0, 1)), (A, "Ground", 0, (1, 0, 0, 1)), (P, "Ground", KERB, (0, 1, 0, 1)), (C, "Ground", 0.03, (0, 1, 1, 1)), (S, "Pool", -0.25, (0.35, 0.8, 0.86, 1)), (W, "Lake", -1.1, (1, 1, 1, 1))):
                            if g.is_empty:
                                continue
                            q = clip(g, *cell)
                            if q.is_empty:
                                continue
                            for h in halves:
                                self.surface(self.G, mat, q if h is None else both(q, h), dz, col)
                            if mat == "Ground" and col[1] == 1 and dz == KERB:
                                self.edge_wall(q, cell, KERB, -0.03, "Ground", (0, 1, 0, 0.6))
                        if not W.is_empty or land.area < B * B - 1:
                            q = clip(dry, *cell)
                            if not q.is_empty and q.area < CELL * CELL - 0.5:
                                self.edge_wall(q, cell, 0.0, -4.5, "Bank", (*lin("A79C88"), 0.8))
        for p, col, sport in self.courts:
            q = both(p, self.box)
            if q.is_empty:
                continue
            q = less(q, self.A) if q.intersects(self.A) else q
            for part in polys(q):
                b = part.bounds
                for cx in np.arange(math.floor(b[0] / CELL) * CELL, b[2], CELL):
                    for cy in np.arange(math.floor(b[1] / CELL) * CELL, b[3], CELL):
                        c = clip(part, cx, cy, cx + CELL, cy + CELL)
                        if not c.is_empty:
                            for h in (Polygon([(cx, cy), (cx + CELL, cy), (cx + CELL, cy + CELL)]), Polygon([(cx, cy), (cx + CELL, cy + CELL), (cx, cy + CELL)])):
                                self.surface(self.G, "Court", both(c, h), 0.0, (*lin(col), 1))
            self.court_lines(p, sport)

    # -------------------------------------------------------------- markings
    WHITE, YELLOW = (0.93, 0.92, 0.88, 1), (0.96, 0.75, 0.16, 1)

    def stripe(self, a, b, w, col, dz=0.025, mesh=None):
        """Painted stripes from points a to points b (arrays), w metres wide."""
        a, b = np.atleast_2d(a), np.atleast_2d(b)
        mid = (a + b) / 2
        ok = (mid[:, 0] >= self.x0) & (mid[:, 0] < self.x0 + TILE) & (mid[:, 1] >= self.y0) & (mid[:, 1] < self.y0 + TILE)
        a, b = a[ok], b[ok]
        if not len(a):
            return
        d = b - a
        l = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
        n = np.stack([-d[:, 1] / l, d[:, 0] / l], 1) * (w / 2)
        q = np.stack([a - n, b - n, b + n, a + n], 1).reshape(-1, 2)
        z = self.g(q[:, 0], q[:, 1]) + dz
        k = np.arange(len(a))[:, None] * 4
        (mesh or self.M).add("Mark", np.column_stack([q, z]), np.vstack([k + (0, 1, 2), k + (0, 2, 3)]), (0, 0, 1), None, col)

    def line_on(self, p, off, clear, w, col, dash=None, z=None):
        q = side_points(p, off) if off else p
        s = along(q)
        L = s[-1]
        if L < 4:
            return
        cuts = np.arange(0, L, dash[0] + dash[1]) if dash else np.arange(0, L, 7.0)
        lo, hi = cuts, np.minimum(cuts + (dash[0] if dash else 7.0), L)
        mid = (lo + hi) / 2 * (along(p)[-1] / L)
        ok = np.ones(len(lo), bool)
        for c0, c1 in clear:
            ok &= (mid < c0) | (mid > c1)
        lo, hi = lo[ok], hi[ok]
        if len(lo):
            self.stripe(at(q, s, lo)[0], at(q, s, hi)[0], w, col)

    def markings(self):
        degree = {}
        for r in self.t.get("roads", []):
            for k, n in enumerate(r["n"]):
                e = degree.setdefault(n, [0, 0, 0])
                e[0] += 1 if k in (0, len(r["n"]) - 1) else 2
                e[1] = max(e[1], r["w"] / 2)
                e[2] += r["rank"] >= 2
        for r, p, z, first, last in self.low:
            if r["rank"] < 3 or r["svc"]:
                continue
            s = along(p)
            clear = []
            k0 = next(k for k in range(len(r["p"])) if np.array_equal(r["p"][k], p[0]))
            for k in range(len(p)):
                e = degree.get(r["n"][k0 + k], (0, 0, 0))
                if e[0] > 2:
                    m = e[1] + (3.5 if e[2] > 2 else 1.0)
                    clear.append((s[k] - m, s[k] + m))
            q = p[::-1] if r["rev"] else p
            if r["rev"]:
                clear = [(s[-1] - b, s[-1] - a) for a, b in clear]
            w, n = r["w"], r["lanes"]
            main_ = r["rank"] >= 5
            if r["one"]:
                lw = (w - (0.9 if main_ else 0.3)) / n
                for k in range(1, n):
                    self.line_on(q, w / 2 - (0.45 if main_ else 0.15) - k * lw, clear, 0.13, self.WHITE, (3.0, 6.0))
            elif n >= 2:
                self.line_on(q, 0, clear, 0.13, self.WHITE, None if n >= 4 else (3.0, 3.0))
                for side in (-1, 1):
                    for k in range(1, n // 2):
                        self.line_on(q, side * k * (w / n), clear, 0.13, self.WHITE, (3.0, 6.0))
            if main_ or r["rank"] == 4:
                self.line_on(q, w / 2 - 0.28, clear, 0.1, self.YELLOW)
                self.line_on(q, w / 2 - 0.48, clear, 0.1, self.YELLOW)
                self.line_on(q, -(w / 2 - 0.28), clear, 0.1, self.WHITE if r["one"] else self.YELLOW)
                if r["bus"] and r["one"] and n >= 2:
                    self.line_on(q, w / 2 - 3.5, clear, 0.24, self.YELLOW)
        low = [(r, p) for r, p, *_ in self.low if r["rank"] >= 3]
        if low:
            lines = [LineString(p) for _, p in low]
            tree = shapely.STRtree(lines)
            for x, y, kind in self.t.get("crossings", []):
                k = tree.nearest(Point(x, y))
                ln = lines[k]
                if ln.distance(Point(x, y)) > 2.5:
                    continue
                r, p = low[k]
                c, d = at(p, along(p), np.array([ln.project(Point(x, y))]))
                c, d = c[0], d[0]
                n = np.array([-d[1], d[0]])
                hw = r["w"] / 2 - 0.3
                if kind in ("zebra", "uncontrolled", "marked", "unmarked") or r["rank"] <= 4:
                    o = np.arange(-hw + 0.3, hw, 1.0)
                    mid = c + n * o[:, None]
                    self.stripe(mid - d * 1.6, mid + d * 1.6, 0.5, self.WHITE, 0.03)
                else:
                    for off in (-1.9, 1.9):
                        o = np.arange(-hw, hw, 0.9)
                        self.stripe(c + d * off + n * o[:, None], c + d * off + n * (o + 0.5)[:, None], 0.16, self.WHITE, 0.03)
                    for sgn in ((-1,) if r["one"] and not r["rev"] else (1,) if r["one"] else (-1, 1)):
                        a, b = (-hw, hw) if r["one"] else ((0.15, hw) if sgn < 0 else (-hw, -0.15))
                        self.stripe(c + d * sgn * 3.4 + n * a, c + d * sgn * 3.4 + n * b, 0.32, self.WHITE, 0.03)
        for _, _, s in self.t.get("stops", []):
            u, left = np.array([s["dx"], s["dy"]]), np.array([-s["dy"], s["dx"]])
            c = np.array([s["x"], s["y"]]) + left * (s["half"] - 1.75)
            a, b, hw = c - u * 11, c + u * 7, 1.45
            for p, q in ((a - left * hw, b - left * hw), (a + left * hw, b + left * hw), (a - left * hw, a + left * hw), (b - left * hw, b + left * hw)):
                self.stripe(p, q, 0.16, self.YELLOW, 0.03)
            self.words("BUS", c + u * 1.2, u, left, 2.3)
            self.words("STOP", c - u * 5.2, u, left, 2.3)

    FONT = dict(B=("110", "101", "110", "101", "110"), U=("101", "101", "101", "101", "111"), S=("111", "100", "111", "001", "111"), T=("111", "010", "010", "010", "010"), O=("111", "101", "101", "101", "111"), P=("111", "101", "111", "100", "100"), L=("100", "100", "100", "100", "111"), W=("101", "101", "101", "111", "101"))

    def words(self, text, c, u, left, w):
        """Letters painted on the road, stretched so drivers can read them."""
        lw = w / (len(text) * 4 - 1)
        A, Bp = [], []
        for k, ch in enumerate(text):
            for row, bits in enumerate(self.FONT[ch]):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        x = (k * 4 + col + 0.5) * lw - w / 2
                        y = (4 - row) * 0.62
                        o = c - left * x + u * y
                        A.append(o)
                        Bp.append(o + u * 0.63)
        self.stripe(np.array(A), np.array(Bp), lw * 1.02, self.YELLOW, 0.03)

    def court_lines(self, p, sport):
        if p.area < 60 or not self.box.contains(p):
            return
        r = p.minimum_rotated_rectangle
        if r.geom_type != "Polygon" or p.area < 0.8 * r.area:
            return
        c = np.asarray(r.exterior.coords)[:4]
        mid = c.mean(0)
        c = mid + (c - mid) * (1 - 1.6 / max(6, math.sqrt(p.area)))
        if np.hypot(*(c[1] - c[0])) < np.hypot(*(c[2] - c[1])):
            c = np.roll(c, -1, 0)
        for k in range(4):
            self.stripe(c[k], c[(k + 1) % 4], 0.1, self.WHITE, 0.03)
        a, b = (c[0] + c[1]) / 2, (c[2] + c[3]) / 2
        self.stripe(a, b, 0.1, self.WHITE, 0.03)
        rad = min(9.15, np.hypot(*(b - a)) * 0.13)
        if "tennis" not in sport and "badminton" not in sport:
            th = np.linspace(0, math.tau, 25)
            ring = mid + np.stack([np.cos(th), np.sin(th)], 1) * rad
            self.stripe(ring[:-1], ring[1:], 0.1, self.WHITE, 0.03)
        ax = (c[1] - c[0]) / max(1e-6, np.hypot(*(c[1] - c[0])))
        for end, sg in ((np.array([c[0], c[3]]), 1), (np.array([c[1], c[2]]), -1)):
            m, h = end.mean(0), (end[1] - end[0]) * 0.27
            dep = ax * sg * np.hypot(*(c[1] - c[0])) * 0.15
            self.stripe(np.array([m - h, m + h, m - h + dep]), np.array([m - h + dep, m + h + dep, m + h + dep]), 0.1, self.WHITE, 0.03)

    # -------------------------------------------------------------- walls and roofs
    def wall(self, mat, ring, z0, z1, col, ao0=0.75, ao1=1.0, rnd=0.0, floors=None, closed=True, mesh=None, blank="HDB_End"):
        """Vertical wall around a ring of points (anticlockwise seen from above faces outwards)."""
        ring = np.asarray(ring, float)[:, :2]
        a = ring if closed else ring[:-1]
        b = np.roll(ring, -1, 0) if closed else ring[1:]
        d = b - a
        l = np.hypot(d[:, 0], d[:, 1])
        ok = l > 0.02
        a, b, d, l = a[ok], b[ok], d[ok], l[ok]
        if not len(a) or z1 - z0 < 0.01:
            return
        m = mesh or self.B
        size = SIZES.get(mat)
        n3 = np.column_stack([d[:, 1] / l, -d[:, 0] / l, np.zeros(len(l))])

        def emit(mat, sel, uv_of):
            if not sel.any():
                return
            p, q = a[sel], b[sel]
            v = np.stack([np.column_stack([p, np.full(len(p), z0)]), np.column_stack([q, np.full(len(q), z0)]), np.column_stack([q, np.full(len(q), z1)]), np.column_stack([p, np.full(len(p), z1)])], 1).reshape(-1, 3)
            k = np.arange(len(p))[:, None] * 4
            c = np.empty((len(v), 4), np.float32)
            c[:, :3] = col
            c[:, 3] = np.tile([ao0, ao0, ao1, ao1], len(p))
            m.add(mat, v, np.vstack([k + (0, 1, 2), k + (0, 2, 3)]), np.repeat(n3[sel], 4, 0), uv_of(l[sel]), c, (rnd, (z1 - z0) / 100))
        if size is None:
            emit(mat, np.ones(len(l), bool), lambda L: np.stack([np.stack([0 * L, L, L, 0 * L], 1).ravel(), np.tile([z0, z0, z1, z1], len(L))], 1) * 0.25)
            return
        bay, fl = size
        nf = floors or max(1, round((z1 - z0) / fl))
        shift, up = int(rnd * 4) / 4, int(rnd * 16) % 4 / 4
        full = l > bay * 0.55

        def uv(L):
            nb = np.maximum(1, np.round(L / bay))
            return np.stack([np.stack([0 * L, nb, nb, 0 * L], 1).ravel() / 4 + shift, np.tile([nf, nf, 0, 0], len(L)) / 4 + up], 1)
        emit(mat, full, uv)
        emit(blank, ~full, lambda L: np.stack([np.stack([0 * L, L, L, 0 * L], 1).ravel() / bay / 4, np.tile([nf, nf, 0, 0], len(L)) / 4], 1))

    def flat(self, mat, p, z, col, ao=1.0, up=True, mesh=None):
        for q in polys(p):
            v, t = tri(q)
            c = np.array([*col[:3], ao], np.float32)
            (mesh or self.B).add(mat, np.column_stack([v, np.full(len(v), z)]), t if up else t[:, ::-1], (0, 0, 1 if up else -1), v * 0.25, c)

    def block(self, mat, p, z0, z1, col, top=None, ao0=0.8, topmat="Roof", under=False, rnd=0.0):
        for q in polys(p):
            q = ccw(q)
            self.wall(mat, np.asarray(q.exterior.coords)[:-1], z0, z1, col, ao0, 1.0, rnd)
            for h in q.interiors:
                self.wall(mat, np.asarray(h.coords)[:-1], z0, z1, col, ao0, 1.0, rnd)
            self.flat(topmat, q, z1, top if top is not None else col)
            if under:
                self.flat(mat if mat not in SIZES else "Concrete", q, z0, col, 0.5, up=False)

    def post(self, x, y, z0, z1, sx, sy, col, mat="Concrete", ang=0.0):
        c, s = math.cos(ang), math.sin(ang)
        r = np.array([(-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)]) / 2 @ np.array([[c, s], [-s, c]]) + (x, y)
        self.wall(mat, r, z0, z1, col, 0.6, 0.85)

    def flat_roof(self, p, z, col, parapet, rich, rnd, ang):
        q = p.buffer(-0.28, join_style="mitre") if parapet else p
        if parapet and not q.is_empty and q.geom_type == "Polygon":
            rim = p.difference(q)
            self.flat("Roof", rim, z + 0.95, np.asarray(col) * 1.04)
            r = ccw(q)
            self.wall("Concrete", np.asarray(r.exterior.coords)[:-1][::-1], z, z + 0.95, np.asarray(col) * 0.94, 0.7, 1)
            for h in r.interiors:
                self.wall("Concrete", np.asarray(h.coords)[:-1], z, z + 0.95, np.asarray(col) * 0.94, 0.7, 1)
            self.flat("Roof", q, z, col, 0.9)
        else:
            self.flat("Roof", p, z, col)
        if rich and p.area > 140:
            c = p.representative_point()
            s = min(9.0, math.sqrt(p.area) * 0.32)
            u = np.array([math.cos(ang), math.sin(ang)])
            for k in range(1 + (p.area > 700)):
                o = np.array([c.x, c.y]) + u * (k * s * 2.2 - (s * 1.1 if p.area > 700 else 0))
                b = shapely.affinity.rotate(box(o[0] - s / 2, o[1] - s * 0.33, o[0] + s / 2, o[1] + s * 0.33), math.degrees(ang), origin=(o[0], o[1]))
                if p.contains(b):
                    self.block("Concrete", b, z, z + 2.6 + 1.6 * ((rnd * 7 + k) % 1), np.asarray(col) * 0.98, np.asarray(col) * 1.02)

    def pitched(self, p, z, col, wallcol, rnd, hip):
        """Hipped or gabled roof over a roughly rectangular footprint. Returns False if it doesn't fit."""
        r = p.minimum_rotated_rectangle
        if r.geom_type != "Polygon" or p.area < 0.74 * r.area:
            return False
        c = np.asarray(ccw(r).exterior.coords)[:4]
        if np.hypot(*(c[1] - c[0])) < np.hypot(*(c[2] - c[1])):
            c = np.roll(c, -1, 0)
        ax, ay = c[1] - c[0], c[3] - c[0]
        L, S = np.hypot(*ax), np.hypot(*ay)
        if S < 2.5 or S > 22:
            return False
        ax, ay = ax / L, ay / S
        e = 0.45
        o = c[0] - ax * e - ay * e
        L, S = L + 2 * e, S + 2 * e
        rise = S * 0.5 * 0.55
        inset = min(S / 2, L / 2 - 0.05) if hip else 0.0
        A, Bq, C, D = o, o + ax * L, o + ax * L + ay * S, o + ay * S
        R0, R1 = o + ax * inset + ay * S / 2, o + ax * (L - inset) + ay * S / 2
        lo, hi = z - 0.12, z + rise
        P = lambda q, h: np.array([q[0], q[1], h])

        def face(pts, mat, col, ao=1.0):
            pts = np.array(pts)
            n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            n /= max(1e-9, np.linalg.norm(n))
            t = [(0, 1, 2)] if len(pts) == 3 else [(0, 1, 2), (0, 2, 3)]
            uv = np.stack([(pts[:, :2] - o) @ ax, np.hypot(((pts[:, :2] - o) @ ay), pts[:, 2] - lo)], 1) * 0.5
            self.B.add(mat, pts, t, n, uv, np.array([*col[:3], ao], np.float32), (rnd, 0))
        face([P(A, lo), P(Bq, lo), P(R1, hi), P(R0, hi)], "Tile", col)
        face([P(C, lo), P(D, lo), P(R0, hi), P(R1, hi)], "Tile", col * 0.97)
        if hip:
            face([P(Bq, lo), P(C, lo), P(R1, hi)], "Tile", col * 0.95)
            face([P(D, lo), P(A, lo), P(R0, hi)], "Tile", col * 0.95)
        else:
            i0, i1 = o + ax * e, o + ax * (L - e)
            face([P(i1 + ay * e, z), P(i1 + ay * (S - e), z), P(i1 + ay * S / 2, hi - 0.25)], "HDB_End", wallcol)
            face([P(i0 + ay * (S - e), z), P(i0 + ay * e, z), P(i0 + ay * S / 2, hi - 0.25)], "HDB_End", wallcol)
        face([P(D, lo), P(C, lo), P(Bq, lo), P(A, lo)], "Concrete", np.array([.8, .77, .7]), 0.6)
        return True

    # -------------------------------------------------------------- buildings
    def buildings(self):
        for b in self.t.get("buildings", []):
            p = b["poly"].simplify(0.18)
            if p.geom_type != "Polygon" or p.area < 6 or not p.is_valid:
                p = b["poly"]
            self.building(b, ccw(p))

    def building(self, b, p):
        cls, rnd, t = b["cls"], b["rnd"], b["t"]
        base, h = b["g"], b["h"]
        low = b["g0"] - 0.6
        top = base + h
        z0 = base + b["z0"] if b["z0"] > 0.5 else low
        ring = np.asarray(p.exterior.coords)[:-1]
        cx, cy = b["c"]
        r = p.minimum_rotated_rectangle
        if r.geom_type == "Polygon":
            c = np.asarray(r.exterior.coords)[:4]
            e0, e1 = c[1] - c[0], c[2] - c[1]
            if np.hypot(*e0) < np.hypot(*e1):
                e0, e1 = e1, e0
            ang, aspect = math.atan2(e0[1], e0[0]), np.hypot(*e0) / max(1, np.hypot(*e1))
        else:
            ang, aspect = 0, 1
        street = t.get("addr:street", "") or f"{int(cx // 240)},{int(cy // 240)}"
        tone = seed(street)
        a0 = float(np.clip(self.ao(cx, cy) * 0.5 + 0.35, 0.35, 0.9))
        custom = self.colour(t.get("building:colour"))
        roofc = self.colour(t.get("roof:colour"))
        grey = lin(GREY[int(rnd * 97) % len(GREY)])

        if cls == "hdb":
            self.hdb(b, p, base, low, top, ang, aspect, HDB[int(tone * 1e4) % len(HDB)], a0)
            return
        if cls == "roof":
            zt = z0 + 3.0 if b["z0"] <= 0.5 else top - 0.35
            zt = max(zt, min(top, base + 6) - 0.3)
            col = roofc if roofc is not None else grey
            self.block("Concrete", p, zt, zt + 0.3, col, col, under=True)
            if b["z0"] <= 0.5:
                q = p.buffer(-0.5)
                for g in polys(q)[:1]:
                    L = g.exterior.length
                    for s in np.arange(0, L, max(5.0, L / 24)):
                        o = g.exterior.interpolate(s)
                        self.post(o.x, o.y, low, zt, 0.26, 0.26, (0.8, 0.78, 0.73))
            return
        if cls == "tank":
            col = lin("E9E6DC")
            self.block("Concrete", p, low, top, col, col * 0.96)
            return
        if cls == "station":
            self.station(b, p, base, low, top)
            return
        if cls == "site":
            gap = b.get("gap")
            # Across a road it's a station going up: the decks start above the traffic.
            for k in range(2 if gap is not None else 0, int(h // 3.2) + 1):
                self.block("Concrete", p, base + k * 3.2 - (0.5 if k == 0 else 0), base + k * 3.2 + 0.3, lin("BDB6A8"), under=k > 0)
            q = polys(p.buffer(-0.7))
            for g in q[:1]:
                L = g.exterior.length
                for s in np.arange(0, L, 7.5):
                    o = g.exterior.interpolate(s)
                    if gap is None or gap.distance(o) > 0.5:
                        self.post(o.x, o.y, low, top, 0.5, 0.5, lin("B3AB9C"))
            return
        mat = dict(condo="Condo", house="House", shophouse="Shophouse", office="Office", mall="Mall", industrial="Industrial", school="School", public="Public", carpark="Carpark", shop_block="HDB_Win", generic="Generic", row="House").get(cls, "Generic")
        if cls == "mall" and h > 26:
            mat = "Office" if rnd < 0.7 else "Condo"  # tall "commercial" buildings are office towers and hotels
        if cls == "house" or cls == "row":
            col = custom if custom is not None else lin(HOUSE[int(rnd * 997) % len(HOUSE)])
        elif cls == "shophouse":
            col = custom if custom is not None else lin(SHOP[int(rnd * 997) % len(SHOP)])
        elif cls == "office" or mat == "Office":
            col = custom if custom is not None else lin(["DDE6EA", "A9CBD6", "E6DCC8", "C4CCD2", "9FC4C2", "D8C6A8", "8FB0C4", "EDEFF0"][int(rnd * 97) % 8])
        elif cls == "school":
            col = custom if custom is not None else lin(["F5F0E4", "F3E8D5", "EEF0EC", "F6EBDD"][int(tone * 97) % 4])
        elif cls == "condo":
            col = custom if custom is not None else lin(["F1ECE1", "E7E2D8", "EDE5DB", "DFE3E3", "F3E9DC", "E3D9CC"][int(tone * 97) % 6])
        else:
            col = custom if custom is not None else grey * (0.96 + 0.08 * rnd)
        if h > 16 and mat == "Generic":
            mat = "Office" if rnd < 0.4 else "Condo"
        ground_shop = cls in ("shophouse", "shop_block") or (cls in ("mall", "office", "condo") and b["z0"] <= 0.5 and h > 14 and self.near_road(cx, cy))
        z_body = z0
        if ground_shop and h > 5 and b["z0"] <= 0.5:
            gh = 3.7
            self.wall("Shopfront", ring, low, base + gh, (1, 1, 1), a0 * 0.8, a0, rnd, 1)
            z_body = base + gh
        self.wall(mat, ring, z_body, top, col, a0, min(1, a0 + h / 40 + 0.1), rnd)
        for hole in p.interiors:
            self.wall(mat, np.asarray(hole.coords)[:-1], z0, top, col, a0 * 0.7, 1, rnd)
        if b["z0"] > 2:
            self.flat("Concrete", p, z0, col, 0.55, up=False)
        shape = t.get("roof:shape", "")
        if cls in ("house", "shophouse", "row") or shape in ("gabled", "hipped", "pyramidal", "half-hipped"):
            rc = roofc if roofc is not None else lin(TILES[int((tone * 0.6 + rnd * 0.4) * 997) % len(TILES)])
            if shape != "flat" and self.pitched(p, top, rc, col, rnd, hip=shape in ("hipped", "pyramidal") or (shape == "" and cls == "house" and aspect < 1.7)):
                return
            self.flat_roof(p, top, rc if roofc is not None else grey, False, False, rnd, ang)
            return
        rc = roofc if roofc is not None else (lin("8FA79A") if cls == "school" and tone < 0.4 else lin("B8B4AA") if cls == "industrial" else grey)
        if cls == "public" and shape in ("dome", "onion", "round") and p.area < 900:
            self.flat_roof(p, top, rc, False, False, rnd, ang)
            self.dome(p, top, rc if roofc is not None else lin("D9B15A"))
            return
        self.flat_roof(p, top, rc, h > 8 and p.area > 120, h > 11, rnd, ang)
        if cls == "industrial" and p.area > 900 and rnd < 0.6:
            self.solar(p, top + 0.5, ang, 0.5)
        if cls == "carpark":
            self.flat("Court", p.buffer(-2), top + 0.05, lin("7E9F63"))

    def dome(self, p, z, col):
        c = p.centroid
        R = math.sqrt(p.area / math.pi) * 0.8
        n, m = 20, 7
        V, T = [], []
        for a in range(m + 1):
            f = a / m * math.pi / 2
            for k in range(n):
                th = k * math.tau / n
                V.append((c.x + R * math.cos(f) * math.cos(th), c.y + R * math.cos(f) * math.sin(th), z + R * 1.05 * math.sin(f)))
        for a in range(m):
            for k in range(n):
                i, j = a * n + k, a * n + (k + 1) % n
                T += [(i, j, j + n), (i, j + n, i + n)]
        V = np.array(V)
        nrm = V - (c.x, c.y, z)
        self.B.add("Metal", V, T, nrm / np.maximum(1e-6, np.linalg.norm(nrm, axis=1, keepdims=True)), None, (*col[:3], 1))

    def solar(self, p, z, ang, share):
        """Rows of solar panels, as on many HDB and factory roofs."""
        q = p.buffer(-2.4)
        if q.is_empty:
            return
        c = q.centroid
        rot = shapely.affinity.rotate(q, -math.degrees(ang), origin=c)
        x0, y0, x1, y1 = rot.bounds
        for y in np.arange(y0 + 0.4, y1 - 2.0, 3.4):
            for x in np.arange(x0 + 0.4, x1 - 6, 7.2):
                if self.rng.random() > share:
                    continue
                b = box(x, y, x + 6.6, y + 2.2)
                if rot.contains(b):
                    v = np.asarray(shapely.affinity.rotate(b, math.degrees(ang), origin=c).exterior.coords)[:4]
                    if shapely.geometry.LinearRing(v).is_ccw is False:
                        v = v[::-1]
                    self.B.add("Solar", np.column_stack([v, [z, z, z + 0.45, z + 0.45] if True else z]), [(0, 1, 2), (0, 2, 3)], (0, -0.2, 0.98), [(0, 0), (3, 0), (3, 1), (0, 1)], (0.09, 0.14, 0.24, 1))

    def hdb(self, b, p, base, low, top, ang, aspect, scheme, a0):
        """A public housing block: open void deck, corridor side, window side, painted number."""
        rnd = b["rnd"]
        main, acc, acc2 = (lin(c) for c in scheme)
        deck = 3.6
        ring = np.asarray(p.exterior.coords)[:-1]
        tall = b["h"] > 12
        z1 = base + deck if tall else low
        if tall:
            core = p.buffer(-3.0, join_style="mitre")
            for q in polys(core):
                if q.area > 25:
                    self.wall("VoidDeck", np.asarray(ccw(q).exterior.coords)[:-1], low, z1, main * 0.97, 0.42, 0.5, rnd, 1)
            self.flat("Concrete", p, z1, main * 0.92, 0.5, up=False)
            L = p.exterior.length
            n = max(4, int(L / 6.6))
            inner = polys(p.buffer(-0.45))
            if inner:
                ex = inner[0].exterior
                for s in np.arange(n) * (ex.length / n):
                    o = ex.interpolate(s)
                    self.post(o.x, o.y, low, z1, 0.45, 0.75, main * 0.96, ang=ang)
        d = np.roll(ring, -1, 0) - ring
        l = np.hypot(d[:, 0], d[:, 1])
        rel = np.abs(np.sin(np.arctan2(d[:, 1], d[:, 0]) - ang))
        nx = d[:, 1] / np.maximum(l, 1e-6) * -math.sin(ang) + -d[:, 0] / np.maximum(l, 1e-6) * math.cos(ang)
        slab = aspect > 2.1
        nf = max(1, round((top - z1) / 2.8))
        band = min(nf - 1, 1 + int(rnd * 3)) if nf > 5 and seed(scheme[1], int(rnd * 5)) < 0.75 else 0
        zb = top - band * 2.8
        corr = 1 if rnd < 0.5 else -1
        end_paint = seed(scheme[0], b["t"].get("addr:street", "")) < 0.6
        style = int(seed(b["t"].get("addr:street", "") or f"{b['c'][0] // 300:.0f}", "bands") * 6)
        tint = main * 0.35 + acc2 * 0.65

        def painted(mat, seg, z_lo, z_hi, colour, ao0, ao1, nfl):
            """Long walls carry vertical bands of colour, the way repainted estates do."""
            L = float(np.hypot(*(seg[1] - seg[0])))
            nb = max(1, round(L / SIZES[mat][0])) if mat in SIZES else 1
            c = [colour] * nb
            if nb >= 4 and mat in ("HDB_Win", "HDB_Cor"):
                if style == 1:
                    c = [tint if k % 3 == 1 else colour for k in range(nb)]
                elif style == 2:
                    c[0] = c[-1] = acc
                elif style == 3:
                    m = max(1, nb // 5)
                    for k in range(nb // 2 - m // 2, nb // 2 - m // 2 + m):
                        c[k] = acc
                elif style == 4:
                    c = [tint if (k * 2 // nb) % 2 else colour for k in range(nb)]
                elif style == 5:
                    c = [acc if k % 6 == 2 else tint if k % 6 == 3 else colour for k in range(nb)]
            i = 0
            while i < nb:
                k = i
                while k < nb and c[k] is c[i]:
                    k += 1
                part = np.array([seg[0] + (seg[1] - seg[0]) * i / nb, seg[0] + (seg[1] - seg[0]) * k / nb])
                self.wall(mat, part, z_lo, z_hi, c[i], ao0, ao1, rnd, nfl, closed=False)
                i = k
        for i in range(len(ring)):
            seg = np.array([ring[i], ring[(i + 1) % len(ring)]])
            if l[i] < 0.05:
                continue
            end = slab and rel[i] > 0.8 and 4 < l[i] < 17
            mat = "HDB_End" if end or l[i] < 1.8 else ("HDB_Cor" if slab and nx[i] * corr > 0.5 and b["year"] < 1998 else "HDB_Win")
            c1 = acc if end and end_paint else tint if style in (1, 3, 5) and l[i] < 5 and not slab else main
            painted(mat, seg, z1, zb, c1, a0, min(1, a0 + (zb - z1) / 45 + 0.12), nf - band)
            if band:
                self.wall(mat, seg, zb, top, acc if not (end and end_paint) else acc2, 0.95, 1, rnd, band, closed=False)
        for hole in p.interiors:
            self.wall("HDB_Cor", np.asarray(hole.coords)[:-1], low, top, main, 0.4, 0.9, rnd)
        roof = lin(GREY[int(rnd * 97) % len(GREY)])
        self.flat_roof(p, top, roof, True, True, rnd, ang)
        if seed(b["t"].get("addr:street", ""), "pv") < 0.5:
            self.solar(p, top + 0.6, ang, 0.8)
        if b["blk"]:
            ends = [i for i in range(len(ring)) if (slab and rel[i] > 0.8 or not slab) and l[i] > 4.2]
            ends = sorted(ends, key=lambda i: -l[i])[:2]
            for i in ends:
                self.number(b["blk"], ring[i], ring[(i + 1) % len(ring)], top - 3.2 - 2.8 * band, (0.97, 0.96, 0.92, 1) if end_paint and slab else (*(acc * 0.75), 1))

    GLYPHS = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ-/ "

    def number(self, text, a, b, z, col):
        d = b - a
        L = np.hypot(*d)
        d = d / L
        n = np.array([d[1], -d[0]])
        h = min(4.2, (L - 0.8) / (len(text) * 0.62))
        w = h * 0.62
        o = a + d * (L / 2 - w * len(text) / 2) + n * 0.06
        V, U, T = [], [], []
        for k, ch in enumerate(text.upper()):
            g = self.GLYPHS.find(ch)
            if g < 0:
                continue
            u0, v0 = (g % 8) / 8, (g // 8) / 5
            pad = (1 - 0.62) / 2 / 8
            p0, p1 = o + d * (k * w), o + d * ((k + 1) * w)
            i = len(V)
            V += [(*p0, z - h), (*p1, z - h), (*p1, z), (*p0, z)]
            U += [(u0 + pad, v0 + .2), (u0 + 1 / 8 - pad, v0 + .2), (u0 + 1 / 8 - pad, v0), (u0 + pad, v0)]
            T += [(i, i + 1, i + 2), (i, i + 2, i + 3)]
        if V:
            self.M.add("Number", V, T, (*n, 0), U, col)

    def station(self, b, p, base, low, top):
        """MRT stations: raised ones become a platform with a light roof over the tracks."""
        z = 0
        for tr in self.t.get("tracks", []):
            if tr["z"].max() > 4 and LineString(tr["p"]).intersects(p):
                s = LineString(tr["p"])
                near = np.hypot(*(tr["p"] - np.array(b["c"])).T)
                z = max(z, tr["z"][int(np.argmin(near))])
        cream, teal = lin("EFEAE0"), lin("8FB6AE")
        if z > 4:
            self.block("Concrete", p, base + z - 1.3, base + z - 0.15, cream, lin("CFC8BA"), under=True)
            roof = p.buffer(1.4, join_style="mitre")
            self.block("Concrete", roof, base + z + 5.4, base + z + 5.9, lin("F3EFE6"), teal, under=True)
            for g in polys(p.buffer(-0.6))[:1]:
                for s in np.arange(0, g.exterior.length, 9):
                    o = g.exterior.interpolate(s)
                    self.post(o.x, o.y, base + z - 0.2, base + z + 5.4, 0.35, 0.35, cream)
            core = p.buffer(-5)
            if b.get("gap") is not None:
                core = core.difference(b["gap"])
            for q in polys(core):
                if q.area > 60:
                    self.block("Public", q, low, base + z - 1.3, cream, cream)
        else:
            self.wall("Public", np.asarray(p.exterior.coords)[:-1], low, top, cream, 0.7, 1, b["rnd"])
            self.flat_roof(p, top, teal, False, False, b["rnd"], 0)

    def near_road(self, x, y):
        px = int((x - self.x0) / 20)
        py = int((y - self.y0) / 20)
        g = self.roadmap
        return bool(g[max(0, py - 2):py + 3, max(0, px - 2):px + 3].any())

    @staticmethod
    def colour(v):
        if not v:
            return None
        names = dict(white="F2EFE8", grey="B9B6AF", gray="B9B6AF", brown="8A5F45", red="B94C3C", beige="E6D8BF", yellow="EACB73", green="7FA06E", blue="6F97B8", orange="DD8D50", black="4A4A4C", silver="C3C7C9", cream="F2E8D2", pink="E7B9B4", tan="CDB28C", maroon="7E3B3A", lightgrey="CFCCC4", darkgrey="7C7B78", lightblue="A9C6D6", purple="8C7AA3", gold="D3AE5B", teal="5C9C97", peach="F0CDB2", lightyellow="F3E6B4", darkred="8E3B32", darkgreen="4F6F4C")
        s = str(v).lower().strip().replace(" ", "")
        if s in names:
            return lin(names[s])
        if s.startswith("#") and len(s) == 7:
            try:
                c = lin(s[1:])
            except ValueError:
                return None
            return c * 0.82 + 0.12  # soften so mapped colours sit in the palette
        return None

    # -------------------------------------------------------------- bridges, viaducts, covered ways
    def deck(self, p, z, w, thick, col, top, rail=1.0, pillars=30.0, pier=(1.8, 1.0), railcol=None):
        """A raised strip: top, sides, underside, low walls, and pillars down to the ground."""
        if len(p) < 2:
            return
        s = along(p)
        n = max(2, int(s[-1] / 12) + 1)
        q = np.unique(np.concatenate([s, np.linspace(0, s[-1], n)]))
        q = q[np.concatenate([[True], np.diff(q) > 0.4])]
        if len(q) < 2:
            q = np.array([0, s[-1]])
        c, _ = at(p, s, q)
        h = np.interp(q, s, z)
        gz = self.g(c[:, 0], c[:, 1])
        L, R = side_points(c, w / 2), side_points(c, -w / 2)
        Z = gz + h
        rows = len(q)
        k = np.arange(rows - 1)[:, None]

        def strip(A, za, B_, zb, mat, colr, nrm, flip=False, ao=1.0):
            v = np.vstack([np.column_stack([A, za]), np.column_stack([B_, zb])])
            t = np.vstack([k + (0, rows, rows + 1), k + (0, rows + 1, 1)])
            uv = np.concatenate([np.stack([q * 0.25, np.zeros(rows)], 1), np.stack([q * 0.25, np.full(rows, w * 0.25)], 1)])
            self.B.add(mat, v, t[:, ::-1] if flip else t, nrm if np.ndim(nrm) == 1 else np.vstack([nrm, nrm]), uv, (*np.asarray(colr)[:3], ao))
        dirs = np.gradient(c, axis=0)
        dirs /= np.maximum(1e-6, np.hypot(dirs[:, 0], dirs[:, 1]))[:, None]
        nl = np.column_stack([-dirs[:, 1], dirs[:, 0], np.zeros(rows)])
        strip(L, Z, R, Z, top, col if top != "Deck" else (0.36, 0.37, 0.4), (0, 0, 1))
        bot = np.where(h < 3.0, gz - 0.4, Z - thick)
        rc = railcol if railcol is not None else col
        strip(L, bot, L, Z + rail, "Concrete", rc, nl, False, 0.92)
        strip(R, bot, R, Z + rail, "Concrete", rc, -nl, True, 0.92)
        if rail > 0.2:
            Li, Ri = side_points(c, w / 2 - 0.22), side_points(c, -w / 2 + 0.22)
            strip(Li, Z, Li, Z + rail, "Concrete", rc, -nl, True, 0.85)
            strip(Ri, Z, Ri, Z + rail, "Concrete", rc, nl, False, 0.85)
            strip(L, Z + rail, Li, Z + rail, "Concrete", rc, (0, 0, 1))
            strip(Ri, Z + rail, R, Z + rail, "Concrete", rc, (0, 0, 1))
        strip(L, bot, R, bot, "Concrete", np.asarray(col) * 0.9, (0, 0, -1), True, 0.45)
        if pillars and s[-1] > 8:
            for d in np.arange(pillars / 2, s[-1], pillars):
                o, dr = at(p, s, np.array([d]))
                hh = float(np.interp(d, s, z))
                if hh < 4:
                    continue
                x, y = o[0]
                if not self.box.contains(Point(x, y)) or shapely.contains_xy(self.Aprep, x, y):
                    continue
                key = (round(x / 9), round(y / 9))
                if key in self.piers:
                    continue
                self.piers.update((key[0] + a, key[1] + e) for a in (-1, 0, 1) for e in (-1, 0, 1))
                g0 = float(self.g(x, y))
                a = math.atan2(dr[0][1], dr[0][0])
                self.post(x, y, g0 - 1, g0 + hh - thick - 0.7, pier[1], pier[0], np.asarray(col) * 0.97, ang=a)
                self.post(x, y, g0 + hh - thick - 0.9, g0 + hh - thick + 0.05, pier[1] * 1.2, min(w * 0.9, pier[0] * 3.2), np.asarray(col) * 0.97, ang=a)

    def mine(self, p):
        m = p.mean(0)
        return self.x0 <= m[0] < self.x0 + TILE and self.y0 <= m[1] < self.y0 + TILE

    def raised(self):
        self.piers = set()
        self.Aprep = self.A
        shapely.prepare(self.Aprep)
        conc = lin("CFC9BC")
        for r, p, z, first, last in self.high:
            if self.mine(p):
                self.deck(p, z, r["w"] + 0.8, 1.5, conc, "Deck", 0.95, 32 if r["rank"] >= 5 else 24, (2.4, 1.4))
                if r["rank"] >= 5 and r["lanes"] > 1:
                    self.deck_lines(r, p, z)
        for w in self.t.get("paths", []):
            up = np.maximum(w["z"][:-1], w["z"][1:]) > 0.3
            i = 0
            while i < len(up):
                k = i
                while k < len(up) and up[k] == up[i]:
                    k += 1
                if up[i]:
                    p, z = w["p"][i:k + 1], w["z"][i:k + 1]
                    if self.mine(p):
                        self.deck(p, z, max(2.2, w["w"]) + 0.5, 0.6, lin("D8D2C5"), "Concrete", 1.05, 16, (0.7, 0.7), lin("9FB8AE"))
                        if z.max() > 3 and (w["covered"] or seed(w["name"], int(p[0][0])) < 0.6):
                            self.canopy(p, z + 2.7, max(2.2, w["w"]) + 1.0, lin("E5E0D4"), posts=True, base=z)
                i = k
        for tr in self.t.get("tracks", []):
            p, z = tr["p"], tr["z"]
            if not self.mine(p):
                if not (LineString(p).length > 900 and LineString(p).intersects(self.box)):
                    continue
                s = along(p)
                c = (p[:-1] + p[1:]) / 2
                ok = (c[:, 0] >= self.x0) & (c[:, 0] < self.x0 + TILE) & (c[:, 1] >= self.y0) & (c[:, 1] < self.y0 + TILE)
            elif LineString(p).length > 900:
                c = (p[:-1] + p[1:]) / 2
                ok = (c[:, 0] >= self.x0) & (c[:, 0] < self.x0 + TILE) & (c[:, 1] >= self.y0) & (c[:, 1] < self.y0 + TILE)
            else:
                ok = np.ones(len(p) - 1, bool)
            i = 0
            while i < len(ok):
                k = i
                while k < len(ok) and ok[k] == ok[i]:
                    k += 1
                if ok[i]:
                    q, zz = p[i:k + 1], z[i:k + 1]
                    if zz.max() > 0.5:
                        self.deck(q, np.maximum(zz, 0.25), 4.5, 1.7, lin("D3CDC0"), "Track", 1.1, 34, (2.0, 1.5))
                        self.rails(q, np.maximum(zz, 0.25) + 0.04)
                    else:
                        self.deck(q, np.full(len(q), 0.22), 3.6, 0.3, lin("A49A8A"), "Track", 0.0, 0)
                        self.rails(q, np.full(len(q), 0.28))
                i = k

    def deck_lines(self, r, p, z):
        s = along(p)
        if s[-1] < 10:
            return
        n, w = r["lanes"], r["w"]
        lw = (w - 0.9) / n
        cuts = np.arange(2, s[-1] - 3, 9.0)
        for k in range(1, n):
            q = side_points(p, w / 2 - 0.45 - k * lw)
            sq = along(q)
            f = sq[-1] / s[-1]
            a, b = at(q, sq, cuts * f)[0], at(q, sq, (cuts + 3) * f)[0]
            for u, v, d in zip(a, b, cuts):
                h0, h1 = np.interp(d, s, z), np.interp(d + 3, s, z)
                e = (v - u) / max(1e-6, np.hypot(*(v - u)))
                m = np.array([-e[1], e[0]]) * 0.065
                pts = np.array([u - m, v - m, v + m, u + m])
                zz = np.array([h0, h1, h1, h0]) + self.g(pts[:, 0], pts[:, 1]) * 0 + self.g([u[0], v[0], v[0], u[0]], [u[1], v[1], v[1], u[1]]) + 0.03
                self.M.add("Mark", np.column_stack([pts, zz]), [(0, 1, 2), (0, 2, 3)], (0, 0, 1), None, self.WHITE)

    def rails(self, p, z):
        s = along(p)
        for off in (-0.75, 0.75):
            q = side_points(p, off)
            a, b = side_points(p, off + 0.05), side_points(p, off - 0.05)
            Z = self.g(q[:, 0], q[:, 1]) + z + 0.14
            r = len(q)
            k = np.arange(r - 1)[:, None]
            v = np.vstack([np.column_stack([a, Z]), np.column_stack([b, Z])])
            self.B.add("Metal", v, np.vstack([k + (0, r, r + 1), k + (0, r + 1, 1)]), (0, 0, 1), None, (0.62, 0.6, 0.58, 1))

    def canopy(self, p, z, w, col, posts=True, base=None):
        """The roof of a covered walkway, following the path."""
        s = along(p)
        if s[-1] < 1.5:
            return
        n = max(2, int(s[-1] / 10) + 1)
        q = np.unique(np.concatenate([s, np.linspace(0, s[-1], n)]))
        c, _ = at(p, s, q)
        h = np.interp(q, s, z)
        Z = self.g(c[:, 0], c[:, 1]) + h
        L, R = side_points(c, w / 2), side_points(c, -w / 2)
        r = len(q)
        k = np.arange(r - 1)[:, None]
        t = np.vstack([k + (0, r, r + 1), k + (0, r + 1, 1)])
        mid = c
        for A, B_, za, zb, sg in ((L, mid, Z, Z + 0.22, 1), (mid, R, Z + 0.22, Z, 1)):
            v = np.vstack([np.column_stack([A, za]), np.column_stack([B_, zb])])
            self.B.add("Roof", v, t, (0, 0, 1), None, (*col, 1))
        v = np.vstack([np.column_stack([L, Z - 0.1]), np.column_stack([R, Z - 0.1])])
        self.B.add("Concrete", v, t[:, ::-1], (0, 0, -1), None, (*(np.asarray(col) * 0.95), 0.6))
        for A, sgn in ((L, 1), (R, -1)):
            v = np.vstack([np.column_stack([A, Z - 0.1]), np.column_stack([A, Z + 0.02])])
            e = np.gradient(A, axis=0)
            e /= np.maximum(1e-6, np.hypot(e[:, 0], e[:, 1]))[:, None]
            nn = np.column_stack([-e[:, 1], e[:, 0], np.zeros(r)]) * sgn
            self.B.add("Concrete", v, t if sgn > 0 else t[:, ::-1], np.vstack([nn, nn]), None, (*(np.asarray(col) * 0.97), 1))
        if posts:
            for d in np.arange(0.6, s[-1], 5.0):
                o, dr = at(p, s, np.array([d]))
                m = np.array([-dr[0][1], dr[0][0]]) * (w / 2 - 0.35)
                hz = float(np.interp(d, s, z))
                b0 = float(np.interp(d, s, base)) if base is not None else 0.0
                for sg in (-1, 1):
                    x, y = o[0] + m * sg
                    g = float(self.g(x, y))
                    self.post(x, y, g + b0, g + hz - 0.05, 0.13, 0.13, lin("8FA39C"), "Concrete")

    def covered_ways(self):
        for w in self.t.get("paths", []):
            if w["covered"] and w["z"].max() < 0.3 and self.mine(w["p"]):
                m = w["p"].mean(0)
                col = lin(["E8E3D7", "DAD6CC", "C9D6CD", "E3D3C1", "C7D3DA"][int(seed(int(m[0] // 500), int(m[1] // 500)) * 5)])
                self.canopy(w["p"], np.full(len(w["p"]), 2.65), w["w"] + 1.1, col)

    # -------------------------------------------------------------- picture and planting
    def picture(self):
        S = 2048
        im, d, xy = self.draw(S)
        d.rectangle((0, 0, S, S), fill=(150, 168, 118))
        zone = Image.new("L", (S // 2, S // 2), 0)
        dens = Image.new("L", (S // 2, S // 2), 10)
        dz, dd = ImageDraw.Draw(zone), ImageDraw.Draw(dens)
        half = lambda c: [(x / 2, y / 2) for x, y in xy(c)]
        items = [(ORDER.index(k), p, k) for p, tt in self.t.get("areas", []) if (k := area_kind(tt)) in ORDER]
        soil = Image.new("L", (S, S), 0)
        ds = ImageDraw.Draw(soil)
        for _, p, k in sorted(items, key=lambda e: (e[0], -e[1].area)):
            c, n, z = ZONES[k]
            rgb = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
            d.polygon(xy(p.exterior.coords), fill=rgb)
            ds.polygon(xy(p.exterior.coords), fill=255 if k in ("construction", "brownfield") else 0)
            dz.polygon(half(p.exterior.coords), fill=z)
            dd.polygon(half(p.exterior.coords), fill=n)
            if p.interiors and k in ("forest", "wood", "park", "golf_course", "grass", "nature_reserve"):
                pass  # inner rings are drawn by whatever fills them
        # Bare earth stops at the hoarding: the verges and medians of the roads past it are turfed.
        verge = Image.new("L", (S, S), 0)
        dv = ImageDraw.Draw(verge)
        for r, p, *_ in self.low:
            if r["rank"] >= 3 and not r["covered"]:
                dv.line(xy(p), fill=255, width=max(1, round((r["w"] + 18) * S / TILE)), joint="curve")
        im.paste(tuple(int(v * 255) for v in lin(ZONES["grass"][0])), mask=ImageChops.multiply(soil, verge))
        for p, col, _ in self.courts:
            d.polygon(xy(p.exterior.coords), fill=tuple(int(v * 255) for v in lin(col)))
        for g, col in ((self.P, (196, 187, 170)), (self.C, (176, 112, 92)), (self.A, (98, 99, 103)), (self.W, (52, 96, 92))):
            # Biggest first, so a path that loops round a lawn leaves the lawn alone.
            mask = Image.new("L", (S, S), 0)
            dm = ImageDraw.Draw(mask)
            for p in sorted(polys(both(g, self.box.buffer(20))), key=lambda q: -Polygon(q.exterior).area):
                dm.polygon(xy(p.exterior.coords), fill=255)
                for hole in p.interiors:
                    dm.polygon(xy(hole.coords), fill=0)
            im.paste(col, mask=mask)
        base = np.asarray(im.resize((1024, 1024), Image.BOX)).astype(np.float32) / 255
        n1 = ndi.gaussian_filter(self.rng.standard_normal((1024, 1024)).astype(np.float32), 3)
        n2 = ndi.gaussian_filter(self.rng.standard_normal((1024, 1024)).astype(np.float32), 22)
        v = 1 + 0.10 * n1 / np.abs(n1).max() + 0.13 * n2 / np.abs(n2).max()
        warm = 1 + 0.05 * n2 / np.abs(n2).max()
        base = np.clip(base * v[..., None] * np.stack([warm, np.ones_like(warm), 2 - warm], -1), 0, 1)
        m = self.svf_m // self.svf_r
        s = self.svf[m:m + 500, m:m + 500]
        s = ndi.zoom(s, 1024 / 500, order=1)
        s = np.clip(0.25 + 0.75 * s, 0, 1)
        Image.fromarray((np.dstack([base, s]) * 255 + .5).astype(np.uint8), "RGBA").save(self.out / f"G_{self.i}_{self.j}.png", compress_level=6)
        self.zone, self.dens = np.asarray(zone), np.asarray(dens).astype(np.float32) / 255

    def planting(self):
        S = 1000
        k = S / TILE
        im = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(im)
        xy = lambda c: [((x - self.x0) * k, S - (y - self.y0) * k) for x, y, *_ in c]
        for g in (self.A, self.P, self.C, self.W):
            for p in polys(both(g, self.box)):
                d.polygon(xy(p.exterior.coords), fill=1)
                for h in p.interiors:
                    d.polygon(xy(h.coords), fill=0)
        for g in (self.A, self.W):
            for p in polys(both(g, self.box)):
                d.line(xy(p.exterior.coords), fill=1, width=2)
        for p, *_ in self.courts:
            d.polygon(xy(p.exterior.coords), fill=1)
        for p in self.pools:
            d.polygon(xy(p.buffer(2).exterior.coords), fill=1)
        for p, h, z0, cls in self.t.get("foot", []):
            d.polygon(xy(p.exterior.coords), fill=1)
        for r, p, z, _, _ in self.high:
            d.line(xy(p), fill=1, width=max(2, int((r["w"] + 5) * k)))
        for tr in self.t.get("tracks", []):
            d.line(xy(tr["p"]), fill=1, width=4)
        blocked = np.asarray(im) > 0
        near = ndi.distance_transform_edt(~blocked) / k
        landm = Image.new("L", (S, S), 0)
        ld = ImageDraw.Draw(landm)
        for p in polys(both(self.land, self.box)):
            ld.polygon(xy(p.exterior.coords), fill=1)
        ok_land = ndi.binary_erosion(np.asarray(landm) > 0, iterations=2)
        kinds, X, Y, scale = [], [], [], []

        def put(x, y, kind, size, room):
            x, y = np.atleast_1d(x).astype(float), np.atleast_1d(y).astype(float)
            ix, iy = ((x - self.x0) * k).astype(int), (S - (y - self.y0) * k).astype(int)
            ok = (ix >= 0) & (ix < S) & (iy >= 0) & (iy < S)
            ok[ok] &= (near[iy[ok], ix[ok]] >= room) & ok_land[iy[ok], ix[ok]]
            kinds.append(np.broadcast_to(kind, len(x))[ok])
            scale.append(np.broadcast_to(size, len(x))[ok])
            X.append(x[ok])
            Y.append(y[ok])
        R = self.rng
        avenue = lambda name: seed(name or "x", "avenue")
        for r, p, z, _, _ in self.low:
            if r["rank"] < 3 or r["svc"] or r["cls"].endswith("_link") or r["covered"]:
                continue
            q = p[::-1] if r["rev"] else p
            s = along(q)
            big = r["rank"] >= 5
            gap = 17.0 if big else 14.0
            if s[-1] < gap * 0.6:
                continue
            sp = np.arange(R.random() * gap, s[-1], gap)
            c, dr = at(q, s, sp)
            nrm = np.stack([-dr[:, 1], dr[:, 0]], 1)
            a = avenue(r["name"])
            kind = R.choice([0, 1, 2], len(sp)) if big and a < 0.62 else R.choice([3, 4], len(sp)) if a < 0.8 else np.full(len(sp), VI["YellowFlame_A"]) if a < 0.9 else np.full(len(sp), VI["Tabebuia_A"]) if a < 0.95 else np.full(len(sp), VI["RoyalPalm_A"])
            size = R.uniform(0.62, 0.95, len(sp)) if big else R.uniform(0.42, 0.68, len(sp))
            for sd in ((1,) if r["one"] else (1, -1)):
                o = c + nrm * sd * (r["w"] / 2 + 2.3 + 2.0) + R.normal(0, 0.5, c.shape)
                put(o[:, 0], o[:, 1], kind, size, 1.2)
            if r["one"] and big:  # the planted strip between carriageways
                o = c - nrm * (r["w"] / 2 + 2.2)
                put(o[:, 0], o[:, 1], np.where(R.random(len(sp)) < 0.45, kind, VI["Shrub_B"]), size * 0.8, 1.0)
                sp2 = np.arange(0, s[-1], 4.0)
                c2, d2 = at(q, s, sp2)
                o = c2 - np.stack([-d2[:, 1], d2[:, 0]], 1) * (r["w"] / 2 + 1.2)
                put(o[:, 0], o[:, 1], R.choice([14, 15, 16], len(sp2)), R.uniform(0.7, 1.2, len(sp2)), 0.6)
        for x, y in self.t.get("trees", []):
            put(x, y, R.integers(0, 6), R.uniform(0.6, 0.95), 0.0)
        for pts in self.t.get("tree_rows", []):
            s = along(pts)
            if s[-1] > 4:
                c, _ = at(pts, s, np.arange(0, s[-1], 9.0))
                put(c[:, 0], c[:, 1], R.integers(0, 6), R.uniform(0.55, 0.85, len(c)), 0.0)
        G = 9.0
        gx, gy = np.meshgrid(np.arange(self.x0 + G / 2, self.x0 + TILE, G), np.arange(self.y0 + G / 2, self.y0 + TILE, G))
        gx, gy = (gx + R.uniform(-3.6, 3.6, gx.shape)).ravel(), (gy + R.uniform(-3.6, 3.6, gy.shape)).ravel()
        n = self.zone.shape[0]
        ix, iy = np.clip(((gx - self.x0) / TILE * n).astype(int), 0, n - 1), np.clip((n - (gy - self.y0) / TILE * n).astype(int), 0, n - 1)
        z, dn = self.zone[iy, ix], self.dens[iy, ix]
        clump = ndi.gaussian_filter(R.standard_normal((64, 64)), 2.2)
        clump = np.clip(clump / clump.std() * 0.5 + 1, 0.15, 2)
        cl = ndi.map_coordinates(clump, [(gy - self.y0) / TILE * 63, (gx - self.x0) / TILE * 63], order=1)
        go = R.random(len(gx)) < dn * np.where(z == 1, 1, cl)
        gx, gy, z = gx[go], gy[go], z[go]
        u = R.random(len(gx))
        for code, table in {1: [(10, .36, .8, 1.25), (11, .7, .8, 1.25), (12, .94, .8, 1.3), (0, 1, .7, 1)], 2: [(0, .14, .55, .95), (1, .26, .55, .95), (3, .42, .5, .85), (4, .54, .5, .85), (5, .62, .5, .8), (6, .68, .5, .8), (7, .74, .7, 1), (9, .8, .7, 1), (14, .87, .8, 1.4), (15, .94, .8, 1.4), (16, 1, .8, 1.4)],
                            3: [(0, .12, .45, .75), (3, .3, .45, .7), (4, .46, .45, .7), (5, .56, .45, .7), (7, .66, .6, .9), (8, .74, .6, .85), (14, .84, .7, 1.2), (15, .92, .7, 1.2), (16, 1, .7, 1.2)], 4: [(13, .85, .7, 1.2), (10, 1, .5, .8)], 5: [(9, .8, .8, 1.15), (14, 1, .7, 1.1)],
                            6: [(1, .3, .5, .8), (3, .6, .5, .8), (9, .7, .8, 1), (10, 1, .6, .9)], 0: [(3, .4, .45, .7), (14, .7, .7, 1.2), (15, 1, .7, 1.2)]}.items():
            lo = 0.0
            for kind, hi, s0, s1 in table:
                m = (z == code) & (u >= lo) & (u < hi)
                lo = hi
                if m.any():
                    tall = kind < 14
                    put(gx[m], gy[m], kind, R.uniform(s0, s1, m.sum()), (3.4 if kind < 6 else 2.2) if tall else 0.9)
        if not X:
            return 0
        kinds, X, Y, scale = np.concatenate(kinds), np.concatenate(X), np.concatenate(Y), np.concatenate(scale)
        out = np.zeros(len(X), dtype=[("k", "u1"), ("turn", "u1"), ("size", "u2"), ("x", "<f4"), ("y", "<f4"), ("z", "<f4")])
        out["k"], out["turn"], out["size"] = kinds, R.integers(0, 256, len(X)), (scale * 1000).astype(np.uint16)
        out["x"], out["y"], out["z"] = X, Y, self.g(X, Y)
        np.save(self.out / f"V_{self.i}_{self.j}.npy", out[np.argsort(out["k"], kind="stable")])
        return len(out)

    def keep(self, name, mesh):
        """Save a mesh, but leave the file alone if nothing changed, so it isn't imported again for nothing."""
        path = self.out / f"{name}_{self.i}_{self.j}.llm"
        if not mesh.count():
            path.unlink(missing_ok=True)
            return
        fresh = path.with_suffix(".new")
        mesh.save(fresh, self.x0, self.y0)
        fresh.unlink() if path.exists() and fresh.read_bytes() == path.read_bytes() else fresh.replace(path)

    def run(self):
        t0 = time.time()
        self.sky()
        self.split_roads()
        self.ground_shapes()
        rm = Image.new("L", (100, 100), 0)
        dr = ImageDraw.Draw(rm)
        for r, p, *_ in self.low:
            if r["rank"] >= 4:
                dr.line([((x - self.x0) / 20, (y - self.y0) / 20) for x, y in p], fill=1)
        self.roadmap = np.asarray(rm)
        if not WALLS_ONLY:
            self.build_ground()
        t1 = time.time()
        if GROUND_ONLY:
            self.picture()
            self.keep("G", self.G)
            return dict(tile=f"{self.i}_{self.j}", ground=self.G.count(), build=0, marks=0, trees=0, blocks=0, secs=(round(t1 - t0, 1), round(time.time() - t1, 1)))
        self.markings()
        self.buildings()
        self.raised()
        self.covered_ways()
        t2 = time.time()
        trees = 0
        if not WALLS_ONLY:
            self.picture()
            trees = self.planting()
        for name, m in (("G", self.G), ("B", self.B), ("M", self.M)):
            if not (WALLS_ONLY and name == "G"):
                self.keep(name, m)
        return dict(tile=f"{self.i}_{self.j}", ground=self.G.count(), build=self.B.count(), marks=self.M.count(), trees=trees, blocks=len(self.t.get("buildings", [])), secs=(round(t1 - t0, 1), round(t2 - t1, 1), round(time.time() - t2, 1)))


_ground = None


def work(args):
    global _ground
    path, terrain, out = args
    if _ground is None:
        _ground = Ground(terrain)
    try:
        return Tile(path, _ground, out).run()
    except Exception as e:
        import traceback
        return dict(tile=Path(path).stem, error=f"{e!r}\n{traceback.format_exc()[-900:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", type=Path, required=True)
    ap.add_argument("--terrain", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--walls-only", action="store_true", help="rebuild buildings and markings, keep the ground and trees")
    ap.add_argument("--ground-only", action="store_true", help="rebuild the ground and its picture, keep everything else")
    a = ap.parse_args()
    global WALLS_ONLY, GROUND_ONLY
    if a.ground_only:
        os.environ["LL_GROUND_ONLY"] = "1"
        GROUND_ONLY = True
    if a.walls_only:
        os.environ["LL_WALLS_ONLY"] = "1"
        WALLS_ONLY = True
    a.out.mkdir(parents=True, exist_ok=True)
    files = sorted(a.tiles.glob("t_*.pkl"), key=lambda f: -f.stat().st_size)
    if a.only:
        files = [f for f in files if f.stem[2:] in a.only]
    t0, total, bad = time.time(), dict(ground=0, build=0, marks=0, trees=0, blocks=0), 0
    jobs = [(str(f), a.terrain, str(a.out)) for f in files]
    runner = map(work, jobs) if a.workers < 2 else ProcessPoolExecutor(a.workers).map(work, jobs)
    for k, r in enumerate(runner):
        if "error" in r:
            bad += 1
            print("FAILED", r["tile"], r["error"], flush=True)
            continue
        for q in total:
            total[q] += r[q]
        if len(files) < 12 or k % 15 == 0:
            print(f"[{time.time() - t0:5.0f}s] {k + 1}/{len(files)}", r, flush=True)
    print(f"done in {time.time() - t0:.0f}s, {bad} failed; totals {total}; {sum(f.stat().st_size for f in a.out.iterdir()) / 1e9:.2f} GB")


if __name__ == "__main__":
    main()
