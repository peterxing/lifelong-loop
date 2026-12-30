#!/usr/bin/env python3
"""Cuts the island into 1 km squares for the web version.

    py web\\tools\\map.py [--osm ..\\_ll-cache\\osm] [--only 14_4] [--workers 5]

Reads what tools/osm made (tile inputs, ground pictures, the game's World files) and writes web/public/a/map:
  island.json     which squares exist, the ten rides, and the landmarks
  terrain.z       heights every 50 m, for the whole island
  far.webp        the island from high up (alpha: 0 for water); far-small.webp for phones
  skyline.z       every building over 24 m as a plain box, for the horizon
  places.json     preschools, schools, campuses, libraries, towns
  c/x_y.z         one square: buildings, roads, paths, bridges, trees, stops, lights
  g/x_y.webp      its ground from above, 2 m to a pixel (alpha: 0 for water)
Everything ending in .z is deflated. x and y count kilometres from the south-west corner.
web/src/cell.js reads the squares.
"""
import argparse
import json
import math
import pickle
import struct
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "osm"))
import build_city as bc  # noqa: E402
import ramps  # noqa: E402
from prepare import X0, Y0, on_roads, pieces, seed  # noqa: E402
from stops import every_stop  # noqa: E402

OUT = ROOT / "web" / "public" / "a" / "map"
CELL, NX, NY = 1000, 56, 34
LAYERS = ["HDB_Win", "HDB_Cor", "HDB_End", "Condo", "House", "Shophouse", "Office", "Mall", "Industrial", "School", "Public", "Generic", "Carpark", "Shopfront", "VoidDeck"]
PLAIN = 15
SOLID, SLAB, HIP, GABLE, SHOP, HDB, BOXES, NUMBER = 1, 2, 4, 8, 16, 32, 64, 128


def deflate(b):
    return zlib.compress(b, 9)


def rgb(c):
    return bytes(int(min(max(v, 0), 1) * 255 + 0.5) for v in np.asarray(c, float)[:3])


def turn(a):
    return struct.pack("<b", int(round(((a + math.pi) % math.tau - math.pi) / math.pi * 127)))


class Cell:
    def __init__(self, x, y):
        self.x, self.y = X0 + x * CELL, Y0 + y * CELL
        self.build, self.roads, self.paths, self.decks, self.posts, self.areas, self.cross, self.stops, self.lights = ([] for _ in range(9))
        self.names, self.trees, self.rail = {}, np.zeros((0, 5)), None

    def pts(self, p, z=None):
        q = np.round((np.asarray(p, float)[:, :2] - (self.x, self.y)) * 10)
        assert np.abs(q).max() < 32700, "too far from its square"
        return (q if z is None else np.column_stack([q, np.round(np.asarray(z) * 100)])).astype("<i2").tobytes()

    def name(self, n):
        if n and n not in self.names and len(self.names) < 254:
            self.names[n] = len(self.names) + 1
        return self.names.get(n, 0)

    def save(self, path):
        t, groups = self.trees, (self.build, self.roads, self.paths, self.decks, self.posts, self.areas, self.cross, self.stops, self.lights)
        names = "\n".join(self.names).encode("utf8")
        out = [b"LLC1", struct.pack("<9HHI", *map(len, groups), len(names), len(t)), names]
        for rows in groups:
            out += rows
        # Trees column by column: they pack much smaller that way.
        out += [t[:, 0].astype("u1").tobytes(), t[:, 1].astype("u1").tobytes(), t[:, 2].astype("u1").tobytes(), t[:, 3].astype("<u2").tobytes(), t[:, 4].astype("<u2").tobytes()]
        if self.rail:
            out += [struct.pack("<5H", *map(len, self.rail))] + [r for rows in self.rail for r in rows]
        path.write_bytes(deflate(b"".join(out)))


def railway(rail):
    """The railway that rail.py laid, cut into pieces for the squares they lie in: decks, rails, posts and station halls."""
    cells = {}

    def put(group, mid, head, *columns):
        """columns: x and y pairs, or heights. They're stored point by point, in 1/20 m from the square's corner and in cm."""
        k = (int((mid[0] - X0) // CELL), int((mid[1] - Y0) // CELL))
        o = (X0 + k[0] * CELL, Y0 + k[1] * CELL)
        body = np.column_stack([np.round((np.asarray(c) - o) * 20) if np.ndim(c) == 2 else np.round(np.asarray(c) * 100) for c in columns])
        assert np.abs(body).max() < 32700, "too far from its square"
        cells.setdefault(k, ([], [], [], [], []))[group].append(head + body.astype("<i2").tobytes())

    def parts(p, most):
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        n = max(1, round(s[-1] / most), math.ceil(len(p) / 200))
        cut = np.unique(np.searchsorted(s, np.linspace(0, s[-1], n + 1)).clip(0, len(p) - 1))
        return [slice(a, b + 1) for a, b in zip(cut[:-1], cut[1:])]
    for q in rail["decks"]:
        mid, all_ = (q["l"] + q["r"]) / 2, parts((q["l"] + q["r"]) / 2, 130)
        for n, w in enumerate(all_):
            put(0, mid[w].mean(0), bytes([(q["kind"] == "lrt") | (n == 0 and q["start"]) << 1 | (n + 1 == len(all_) and q["end"]) << 2, w.stop - w.start]), q["l"][w], q["r"][w], q["z"][w])
    for q in rail["tracks"]:
        for w in parts(q["p"], 130):
            put(1, q["p"][w].mean(0), bytes([q["kind"] == "lrt", w.stop - w.start]), q["p"][w], q["z"][w])
    for x, y, ang, z, wide, kind in rail["posts"]:
        put(2, (x, y), bytes([kind == "lrt", min(255, round(wide * 5))]) + turn(ang), [(x, y)], [z])
    for h in rail["halls"]:
        mid, n = ((h["l"] + h["r"]) / 2).mean(0), len(h["z"])
        put(3, mid, bytes([h["kind"] == "lrt", n, len(h["plats"]), int(seed(h["name"], "roof") * 255)] + [g for g, _, _ in h["plats"]]), h["l"], h["r"], h["z"], *(c for _, a, b in h["plats"] for c in (a, b)))
    for q in rail["boxes"]:  # these run on from where they start, so they stay in one piece
        put(4, q["l"][0], bytes([q["kind"] == "lrt", len(q["z"])]), q["l"], q["r"], q["z"])
    return cells


def dress(b, near):
    """Layer, flags, wall colour and roof colour of a building: the same choices as Tile.building in build_city.py."""
    cls, rnd, t, h = b["cls"], b["rnd"], b["t"], b["h"]
    cx, cy = b["c"]
    street = t.get("addr:street", "") or f"{int(cx // 240)},{int(cy // 240)}"
    tone, pick = seed(street), lambda a, v: bc.lin(a[int(v) % len(a)])
    own, roof = bc.Tile.colour(t.get("building:colour")), bc.Tile.colour(t.get("roof:colour"))
    grey = pick(bc.GREY, rnd * 97)
    if cls == "hdb":
        return LAYERS.index("HDB_Win"), HDB, bc.lin(bc.HDB[int(tone * 1e4) % len(bc.HDB)][0]), grey
    if cls in ("site", "tank"):
        return (LAYERS.index("Carpark") if cls == "site" else PLAIN), 0, bc.lin("BDB6A8" if cls == "site" else "E9E6DC"), grey
    mat = dict(condo="Condo", house="House", shophouse="Shophouse", office="Office", mall="Mall", industrial="Industrial", school="School", public="Public", station="Public", carpark="Carpark", shop_block="HDB_Win", row="House").get(cls, "Generic")
    if cls == "mall" and h > 26:
        mat = "Office" if rnd < 0.7 else "Condo"
    if cls in ("house", "row"):
        col = pick(bc.HOUSE, rnd * 997)
    elif cls == "shophouse":
        col = pick(bc.SHOP, rnd * 997)
    elif cls == "station":
        col = bc.lin("EFEAE0")
    elif mat == "Office":
        col = pick(["DDE6EA", "A9CBD6", "E6DCC8", "C4CCD2", "9FC4C2", "D8C6A8", "8FB0C4", "EDEFF0"], rnd * 97)
    elif cls == "school":
        col = pick(["F5F0E4", "F3E8D5", "EEF0EC", "F6EBDD"], tone * 97)
    elif cls == "condo":
        col = pick(["F1ECE1", "E7E2D8", "EDE5DB", "DFE3E3", "F3E9DC", "E3D9CC"], tone * 97)
    else:
        col = grey * (0.96 + 0.08 * rnd)
    if h > 16 and mat == "Generic":
        mat = "Office" if rnd < 0.4 else "Condo"
    flags = SHOP if h > 5 and b["z0"] <= 0.5 and (cls in ("shophouse", "shop_block") or cls in ("mall", "office", "condo") and h > 14 and near) else 0
    shape = t.get("roof:shape", "")
    if cls in ("house", "shophouse", "row") or shape in ("gabled", "hipped", "pyramidal", "half-hipped"):
        if shape != "flat":
            flags |= HIP if shape in ("hipped", "pyramidal") or (shape == "" and cls == "house") else GABLE
        rc = roof if roof is not None else pick(bc.TILES, (tone * 0.6 + rnd * 0.4) * 997)
    else:
        rc = roof if roof is not None else bc.lin("8FA79A") if cls == "school" and tone < 0.4 or cls == "station" else bc.lin("B8B4AA") if cls == "industrial" else grey
    return LAYERS.index(mat), flags, own if own is not None else col, rc


def long_box(p):
    """The smallest box round an outline, long side first: corners, lengths, angle. Also whether the outline fills it."""
    r = p.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return None
    c = np.asarray(bc.ccw(r).exterior.coords)[:4]
    if np.hypot(*(c[1] - c[0])) < np.hypot(*(c[2] - c[1])):
        c = np.roll(c, -1, 0)
    u, v = c[1] - c[0], c[2] - c[1]
    return c, np.hypot(*u), np.hypot(*v), math.atan2(u[1], u[0]), p.area >= 0.74 * r.area


def building(cell, b, p, flags, layer, col, roof, z0, h):
    p = p.simplify(0.35)
    if p.geom_type != "Polygon" or p.is_empty or p.area < 5:
        return
    p = bc.ccw(p)
    rings = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in p.interiors if Polygon(r).area > 12]
    if not 3 <= len(rings[0]) <= 250:
        return
    fit = long_box(p)
    c, L, S, ang, full = fit if fit else (None, 0, 0, 0, False)
    if flags & (HIP | GABLE) and not (full and 2.5 <= S <= 22):
        flags &= ~(HIP | GABLE)
    if flags & HIP and b["cls"] == "house" and not b["t"].get("roof:shape") and L > 1.7 * S:
        flags += GABLE - HIP
    text = b["blk"].encode("ascii", "ignore")[:6] if flags & HDB and flags & SOLID else b""
    flags |= NUMBER if text else 0
    # lift motor rooms and tanks on the roofs of taller blocks
    tops = []
    if flags & SOLID and not flags & (HIP | GABLE) and h > 11 and p.area > 140 and b["cls"] not in ("site", "tank", "station"):
        o, s, u = p.representative_point(), min(9.0, math.sqrt(p.area) * 0.32), np.array([math.cos(ang), math.sin(ang)])
        for k in range(1 + (p.area > 700)):
            q = np.array([o.x, o.y]) + u * (k * s * 2.2 - (s * 1.1 if p.area > 700 else 0))
            if p.contains(shapely.affinity.rotate(box(q[0] - s / 2, q[1] - s * 0.33, q[0] + s / 2, q[1] + s * 0.33), math.degrees(ang), origin=(q[0], q[1]))):
                tops.append(cell.pts([q]) + struct.pack("<BBB", round(s * 5), round(s * 3.3), round((2.6 + 1.6 * ((b["rnd"] * 7 + k) % 1)) * 10)))
    flags |= BOXES if tops else 0
    out = [struct.pack("<BBBB", layer, flags, int(b["rnd"] * 255), int(b["shade"] * 255)), turn(ang), struct.pack("<HHhh", round(h * 10), round(max(0, z0) * 10), round(b["g"] * 20), round(b["g0"] * 20)), rgb(col), rgb(roof)]
    if flags & HDB:
        t = b["t"]
        scheme, street = bc.HDB[int(seed(t.get("addr:street", "") or f"{int(b['c'][0] // 240)},{int(b['c'][1] // 240)}") * 1e4) % len(bc.HDB)], t.get("addr:street", "")
        nf = max(1, round((h - (3.6 if h > 12 else 0)) / 2.8))
        band = min(nf - 1, 1 + int(b["rnd"] * 3)) if nf > 5 and seed(scheme[1], int(b["rnd"] * 5)) < 0.75 else 0
        style = int(seed(street or f"{b['c'][0] // 300:.0f}", "bands") * 6)
        out += [rgb(bc.lin(scheme[1])), rgb(bc.lin(scheme[2])), struct.pack("<H", style | band << 3 | (L > 2.1 * S) << 5 | (b["year"] < 1998) << 6 | (seed(scheme[0], street) < 0.6) << 7 | (seed(street, "pv") < 0.5) << 8)]
        # the lift lobbies in the middle of the void deck
        core = max(bc.polys(p.buffer(-3, join_style="mitre").simplify(0.3)), key=lambda q: q.area, default=None) if h > 12 else None
        ring = np.asarray(bc.ccw(core).exterior.coords)[:-1] if core is not None and core.area > 25 else []
        out.append(bytes([len(ring)]) + cell.pts(ring) if 3 <= len(ring) <= 250 else b"\0")
    if text:
        out.append(bytes([len(text)]) + text)
    if flags & (HIP | GABLE):
        out.append(cell.pts(c))
    if tops:
        out.append(bytes([len(tops)]) + b"".join(tops))
    out.append(bytes([min(len(rings), 8)]))
    for r in rings[:8]:
        out += [bytes([min(len(r), 250)]), cell.pts(r[:250])]
    cell.build.append(b"".join(out))


def runs(flag):
    i = 0
    while i < len(flag):
        k = i
        while k < len(flag) and flag[k] == flag[i]:
            k += 1
        yield i, k, bool(flag[i])
        i = k


def chop(p, z, most=450):
    """Cuts a long line into pieces of at most so many metres and 200 points. They share their end points."""
    p, z = np.asarray(p, float)[:, :2], np.asarray(z, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    n = max(1, math.ceil(s[-1] / most), math.ceil((len(p) - 1) / 150))
    cuts = np.linspace(0, s[-1], n + 1)
    for a, b in zip(cuts[:-1], cuts[1:]):
        q = np.unique(np.concatenate([[a], s[(s > a + 0.05) & (s < b - 0.05)], [b]]))
        for k in range(0, len(q) - 1, 199):
            r = q[k:k + 200]
            yield np.column_stack([np.interp(r, s, p[:, 0]), np.interp(r, s, p[:, 1])]), np.interp(r, s, z)


def strip(home, group, kind, width, p, z=None):
    """A ribbon, handed out in pieces to the squares they lie in."""
    if len(p) < 2:
        return
    line = list(chop(p, np.zeros(len(p)) if z is None else z))
    for n, (q, h) in enumerate(line):
        c = home(*q.mean(0))
        k = kind if kind < HOLLOW_DECK else HOLLOW_DECK + (kind - HOLLOW_DECK & (n == 0) + 2 * (n + 1 == len(line)))  # its end walls belong to the first and last pieces
        if c is not None:
            getattr(c, group).append(struct.pack("<BBB", k, min(255, round(width * 10)), len(q)) + c.pts(q, None if z is None else h))


ROAD_DECK, PATH_DECK, RAIL_DECK, RAIL_BED, CANOPY, PATH_DECK_ROOFED, HOLLOW_DECK = range(7)  # hollow: a road you can pass under. Add 1 for a wall where it starts, 2 for one where it ends
PIER = {ROAD_DECK: (32, 1.5, 1), PATH_DECK: (16, 0.6, 2), PATH_DECK_ROOFED: (16, 0.6, 2), RAIL_DECK: (34, 1.7, 3), **{HOLLOW_DECK + k: (32, 1.5, 1) for k in range(4)}}  # spacing, thickness, kind of post
_air = None


class Airfield:
    """What air.py found: where the paving lies, and what has to make way for it."""

    def __init__(self, path):
        d = pickle.load(open(path, "rb"))
        self.__dict__.update({k: d[k] for k in ("apron", "shoulder", "taxi", "run", "all", "clear", "term")})
        self.rise, self.x0, self.y0, self.c = d["rise"], *d["grid"]
        self.arms = STRtree([LineString(p).buffer(2.5) for p in d["arms"]])
        for g in (self.all, self.clear, self.term):
            shapely.prepare(g)

    def near(self, x, y, size, d=260):
        return self.clear.intersects(box(x - d, y - d, x + size + d, y + size + d))

    def raised(self, x, y):
        """How far the ground at a spot went up when it was made level."""
        fx, fy = (x - self.x0) / self.c, (y - self.y0) / self.c
        i, j = int(fx), int(fy)
        u, v, h = fx - i, fy - j, self.rise
        a, b, c, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
        return float(a + (b - a) * u + (d - b) * v if u >= v else a + (d - c) * u + (c - a) * v)

    def terminal(self, b, p):
        """A terminal is a tall hall with lower piers. The map gives both one height. Nothing for what isn't one, and an empty list for what's inside one."""
        if p.intersection(self.term).area < 0.6 * p.area:
            return None
        if p.area < 20000 or "Terminal" not in b["t"].get("name", "") and b["z0"] <= 3:
            return []
        hall = p.buffer(-34, join_style="mitre").buffer(34.5, join_style="mitre").intersection(p)
        return [(q, 23.5) for q in bc.polys(hall) if q.area > 60] + [(q, 14.5) for q in bc.polys(p.difference(hall.buffer(0.05))) if q.area > 60]


def doubled(all_b):
    """Some buildings are on the map twice, once whole and once in parts, and their walls flicker through each other.
    Gives the raised parts to leave out, because another building fills their place already, and how far to set back the rest."""
    P = [max(bc.polys(b["poly"] if b["poly"].is_valid else b["poly"].buffer(0)), key=lambda q: q.area, default=Polygon()) for b in all_b]
    tree, clash, out, back = STRtree(P), {}, set(), {}
    for i, b in enumerate(all_b):
        if b["z0"] <= 3 or b["cls"] == "roof" or P[i].is_empty:
            continue
        for k in tree.query(P[i], predicate="intersects"):
            c = all_b[k]
            if k == i or k in out or c["cls"] == "roof" or c["cls"] == "station" and c["up"] or min(b["h"], c["h"]) - max(b["z0"], c["z0"]) < 1:
                continue
            both = P[i].intersection(P[k]).area
            hidden = c["z0"] < b["z0"] + 0.5 and c["h"] > b["h"] - 0.5
            same = c["z0"] <= 3 and both > 0.94 * P[k].area and c["h"] > 0.6 * b["h"] or c["cls"] == "hdb" and b["z0"] < 5
            if both > 0.96 * P[i].area and (hidden or same):
                out.add(i)
                break
            if both > 0.15 * min(P[i].area, P[k].area) and P[i].exterior.intersection(P[k].exterior.buffer(0.12)).length > 3:
                clash.setdefault(i, []).append(k)
    for i in sorted(clash.keys() - out, key=lambda i: -P[i].area):  # the widest stays where it is, and the others stand behind it one by one
        behind = [back.get(k, 0) for k in clash[i] if k not in out and (all_b[k]["z0"] <= 3 or k in back)]
        back[i] = max(behind, default=-0.15) + 0.15
    return out, back


def tile(args):
    global _air
    path, osm, edges, lights, stops, trees, over, mended, walls, rail, laid, under = args
    _air = _air or Airfield(osm / "air.pkl")
    t = pickle.load(open(path, "rb"))
    i, j = t["ij"]
    air = _air if _air.near(X0 + i * 2000, Y0 + j * 2000, 2000) else None
    cells = {(x, y): Cell(x, y) for x in (2 * i, 2 * i + 1) for y in (2 * j, 2 * j + 1)}
    for k, v in rail.items():
        cells[k].rail = v
    home = lambda x, y: cells.get((int((x - X0) // CELL), int((y - Y0) // CELL)))

    # the picture of the ground also says how much sky each spot sees
    above = np.asarray(Image.open(osm / "city" / f"G_{i}_{j}.png")).astype(np.float32)

    def shade(b):
        """How light it is at the foot of a building, 0 to 1: less between tall neighbours."""
        x, y = int((b["c"][0] - X0 - i * 2000) * 0.512), int((2000 - (b["c"][1] - Y0 - j * 2000)) * 0.512)
        s = (above[min(max(y, 0), 1023), min(max(x, 0), 1023), 3] / 255 - 0.25) / 0.75
        return float(np.clip(s * 0.5 + 0.35, 0.35, 0.9))

    # buildings, trimmed clear of the road so the bus never meets a wall in its lane
    roads, all_b = t.get("roads", []), t.get("buildings", [])
    for r in roads:
        if (new := mended.get(ramps.key_of(r))) is not None:
            r["p"], r["z"], r["n"] = *new, None
    for b in all_b:
        b["shade"] = shade(b)
        if air:  # the ground is level now, so whatever stands on it moves with it
            up = air.raised(*b["c"])
            b["g"] += up
            b["g0"] += up
    big = [LineString(r["p"]) for r in roads if r["rank"] >= 4 and len(r["p"]) > 1]
    near = STRtree(big) if big else None
    hit, _, strips, _ = on_roads([b["poly"] for b in all_b], roads, 0.7) if roads and all_b else ({}, None, None, None)
    up_tracks = [(LineString(k["p"]), k) for k in t.get("tracks", []) if len(k["p"]) > 1 and k["z"].max() > 4]
    slots = [q[:2] for q in under if len(q) == 3]
    stree, under = STRtree([q for q, _ in slots]) if slots else None, [q for q in under if len(q) == 2]
    out, back = doubled(all_b)
    for n, b in enumerate(all_b):
        c = home(*b["c"])
        if c is None or n in out:
            continue
        p = b["poly"] if b["poly"].is_valid else b["poly"].buffer(0)
        if back.get(n):
            p = p.buffer(-back[n], join_style="mitre")
        if p.geom_type != "Polygon":
            p = max(bc.polys(p), key=lambda q: q.area, default=None)
        if p is None or p.is_empty:
            continue
        close = near is not None and len(near.query(Point(b["c"]).buffer(40), predicate="intersects")) > 0
        layer, flags, col, roof = dress(b, close)
        if air and (parts := air.terminal(b, p)) is not None:
            for q, h in parts:
                building(c, b, q, SOLID, LAYERS.index("Office"), bc.lin("CFE3E4"), bc.lin("E9E7DF"), 0, h)
            continue
        gap = shapely.union_all(strips[hit[n]]) if n in hit else None
        if stree is not None and not (b["cls"] == "station" and b["up"]):  # let the trains through anything that stands in their way
            cut = [slots[k][0] for k in stree.query(p, predicate="intersects") if b["g"] + b["h"] > slots[k][1] - 2.7 and b["g"] + b["z0"] < slots[k][1] + 4.5]
            if cut:
                p = max(bc.polys(p.difference(shapely.union_all(cut))), key=lambda q: q.area, default=None)
                if p is None or p.area < 12:
                    continue
        if b["cls"] == "roof":
            top = max(3.0, min(b["h"], 6) - 0.3) if b["z0"] <= 0.5 else b["h"] - 0.35
            building(c, b, p, SLAB, PLAIN, roof, roof, top, top + 0.3)
            if b["z0"] <= 0.5:
                for q in bc.polys(p.buffer(-0.5))[:1]:
                    for s in np.arange(0, q.exterior.length, max(5.0, q.exterior.length / 24)):
                        o = q.exterior.interpolate(s)
                        if gap is None or not gap.contains(o):
                            c.posts.append(c.pts([(o.x, o.y)]) + struct.pack("<HBbB", round(top * 10), 0, 0, 0))
        elif b["cls"] == "station" and b["up"]:
            rails = [z for q, z in under if q.intersects(p)]
            if rails:  # one of rail.py's: it has its own platforms and roof, so only the ground floor is left to build
                z = min(rails) - b["g"] - 2.6
            else:
                z = max((k["z"][int(np.argmin(np.hypot(*(k["p"] - np.array(b["c"])).T)))] for ln, k in up_tracks if ln.intersects(p)), default=9.5)
                building(c, b, p, SLAB, PLAIN, col, bc.lin("CFC8BA"), z - 1.3, z - 0.15)
                building(c, b, p.buffer(1.4, join_style="mitre"), SLAB, PLAIN, bc.lin("F3EFE6"), bc.lin("8FB6AE"), z + 5.4, z + 5.9)
                z -= 1.3
            foot = p.buffer(-5)
            for q in pieces(foot.difference(gap) if gap is not None else foot, 60) if z > 2.6 else ():
                building(c, b, q, SOLID, layer, col, col, 0, z)
        else:
            solid = b["z0"] <= 3 and p.area >= 12 and not b["up"]
            for q in pieces(p.difference(gap), 6) if gap is not None and solid else [p]:
                building(c, b, q, flags | (SOLID if solid else 0) | (SLAB if b["z0"] > 2 else 0), layer, col, roof, b["z0"], b["h"])

    # roads: the game's own pieces, so traffic can find its way from one to the next
    for e in edges:
        c = home(*e["mid"])
        if c is None:
            continue
        c.roads.append(struct.pack("<BBBBBBBIIB", e["rank"], e["flags"], e["lanes"], min(255, round(e["w"] * 10)), c.name(e["name"]), *e["trim"], e["a"], e["b"], len(e["p"])) + c.pts(e["p"], e["z"]))

    # bridges, viaducts and the posts that hold them up, kept off the roads below
    low = [(LineString(r["p"][a:k + 1]), r["w"] / 2) for r in roads for a, k, up in runs(np.maximum(r["z"][:-1], r["z"][1:]) > 0.28) if not up and r["rank"] >= 1 and k > a]
    ltree = STRtree([ln for ln, _ in low]) if low else None
    taken = set()

    def deck(kind, width, p, z, gap=None):
        strip(home, "decks", kind, width, p, z)
        if kind not in PIER:
            return
        every, thick, post = PIER[kind]
        ln = LineString(p)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        for d in np.arange((gap or every) / 2, ln.length, gap or every):
            h = float(np.interp(d, s, z))
            if h < 4:
                continue
            o, q = ln.interpolate(d), ln.interpolate(min(ln.length, d + 1))
            v = ln.interpolate(max(0, d - 1))
            key = (round(o.x / 9), round(o.y / 9))
            if key in taken or ltree is not None and any(low[k][0].distance(o) < low[k][1] + 0.9 for k in ltree.query(o.buffer(14))):
                continue
            taken.update((key[0] + a, key[1] + e) for a in (-1, 0, 1) for e in (-1, 0, 1))
            c = home(o.x, o.y)
            if c is not None:
                c.posts.append(c.pts([(o.x, o.y)]) + struct.pack("<HB", round((h - thick) * 10), post) + turn(math.atan2(q.y - v.y, q.x - v.x)) + bytes([min(255, round(width * 5))]))

    for r in roads:
        for a, k, up in runs(np.maximum(r["z"][:-1], r["z"][1:]) > 0.28):
            if up:
                for p, z, hollow in ramps.parts(r, a, k + 1):
                    shut = [h < 3.05 and ramps.spot(q) in walls for q, h in ((p[0], z[0]), (p[-1], z[-1]))]
                    deck(HOLLOW_DECK + shut[0] + 2 * shut[1] if hollow else ROAD_DECK, r["w"] + 0.8, p, z, 32 if r["rank"] >= 5 else 24)
            elif r["svc"] in ("parking_aisle", "driveway", "drive-through") and not r["covered"]:
                strip(home, "paths", 3, r["w"], r["p"][a:k + 1])  # no traffic goes there, so the game's roads leave them out
    # drains: too narrow for the picture of the ground, so they're laid like paths
    for pts, kind, w in t.get("waterlines", []):
        if 2.5 <= w < 6 and kind not in ("river",) and len(pts) > 1:
            dry = LineString(pts).difference(air.all.buffer(1.5)) if air else None  # under the runways, not over them
            for q in [np.asarray(p.coords) for p in getattr(dry, "geoms", [dry]) if p.length > 3] if air else [pts]:
                strip(home, "paths", 2, w, q)
    for w in t.get("paths", []):
        if len(w["p"]) < 2 or air and len(air.arms.query(LineString(w["p"]), predicate="contains")) + len(air.arms.query(LineString(w["p"]), predicate="within")):
            continue  # jet bridges are drawn with the planes
        for a, k, up in runs(np.maximum(w["z"][:-1], w["z"][1:]) > 0.3):
            q, z = w["p"][a:k + 1], w["z"][a:k + 1]
            if up:
                roofed = z.max() > 3 and (w["covered"] or seed(w["name"], int(q[0][0])) < 0.6)
                deck(PATH_DECK_ROOFED if roofed else PATH_DECK, max(2.2, w["w"]) + 0.5, q, z)
            else:
                strip(home, "paths", 1 if w["cls"] == "cycleway" else 0, w["w"], q)
                if w["covered"] and w["z"].max() < 0.3:
                    strip(home, "decks", CANOPY, w["w"] + 1.1, q, np.full(len(q), 2.65))
    for k, c in cells.items():
        for kind, w, q in over.get(k, []):
            c.paths.append(struct.pack("<BBB", kind, min(255, round(w * 10)), len(q)) + c.pts(q))
    # depots, the monorail and the rest: whatever rail.py hasn't laid
    new = cKDTree(laid) if len(laid) else None
    for k in t.get("tracks", []):
        p, z = k["p"], k["z"]
        if new is not None and len(p) > 1:
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
            q = np.unique(np.concatenate([s, np.arange(0, s[-1], 10.0)]))
            p, z = np.column_stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]), np.interp(q, s, z)
            far = new.query(p)[0] > 3.4
            left = [(a, e) for a, e, on in runs(far) if on and e - a > 4]
        else:
            left = [(0, len(p))]
        for u, w in left:
            for a, e, up in runs(np.maximum(z[u:w - 1], z[u + 1:w]) > 0.5):
                deck(RAIL_DECK if up else RAIL_BED, 4.5 if up else 3.6, p[u + a:u + e + 1], np.maximum(z[u + a:u + e + 1], 0.25))

    # squares and courts, cut along the folds of the ground so they lie flat on it
    for p, tt in t.get("areas", []):
        kind = bc.area_kind(tt)
        if tt.get("leisure") == "pitch":
            sport, top = tt.get("sport", "").split(";")[0], tt.get("surface", "")
            col = "7FB24B" if "grass" in top or "turf" in top or (sport in ("", "multi") and not top and p.area > 1200) else bc.COURT.get(sport, "B4704F")
        elif tt.get("leisure") == "swimming_pool":
            col = "59CCDB"
        elif kind in ("pedestrian", "marketplace", "parking", "playground"):
            col = bc.ZONES[kind][0]
        else:
            continue
        c = home(p.centroid.x, p.centroid.y)
        if c is None or p.area > 40000:
            continue
        for q in bc.polys(p.intersection(box(c.x - 900, c.y - 900, c.x + 1900, c.y + 1900)).simplify(0.3)):
            x0, y0, x1, y1 = q.bounds
            for gx in range(math.floor(x0 / 50), math.floor(x1 / 50) + 1):
                for gy in range(math.floor(y0 / 50), math.floor(y1 / 50) + 1):
                    sq = [((gx + u) * 50, (gy + v) * 50) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                    for half in (Polygon([sq[0], sq[1], sq[2]]), Polygon([sq[0], sq[2], sq[3]])):
                        for part in bc.polys(q.intersection(half)):
                            r = np.asarray(bc.ccw(part).exterior.coords)[:-1]
                            if part.area > 1 and len(r) <= 250:
                                c.areas.append(rgb(bc.lin(col)) + bytes([len(r)]) + c.pts(r))

    lines = [(LineString(r["p"]), r) for r in roads if 3 <= r["rank"] <= 8 and len(r["p"]) > 1 and not r["covered"]]
    tree = STRtree([ln for ln, _ in lines]) if lines else None
    for x, y, kind in t.get("crossings", []):
        c = home(x, y)
        if c is None or tree is None:
            continue
        ln, r = lines[int(tree.nearest(Point(x, y)))]
        if ln.distance(Point(x, y)) > 2.5:
            continue
        s = ln.project(Point(x, y))
        a, o, b = (ln.interpolate(v) for v in (max(0, s - 1), s, min(ln.length, s + 1)))
        zebra = kind in ("zebra", "uncontrolled", "marked", "unmarked") or r["rank"] <= 4
        c.cross.append(c.pts([(o.x, o.y)]) + turn(math.atan2(b.y - a.y, b.x - a.x)) + struct.pack("<BB", min(255, round(r["w"] * 5)), (1 if zebra else 0) | (2 if r["one"] else 0) | (4 if r["rev"] else 0)))
    for s in stops:
        c = home(s["x"], s["y"])
        if c is not None:
            n = s["n"].encode("utf8")[:60]
            c.stops.append(c.pts([(s["x"], s["y"])]) + turn(math.atan2(s["dy"], s["dx"])) + struct.pack("<BB", min(255, round(s["h"] * 10)), s["s"]) + s["c"].encode("ascii").ljust(5)[:5] + bytes([len(n)]) + n)
    for x, y, dx, dy, half in lights:
        c = home(x, y)
        if c is not None:
            c.lights.append(c.pts([(x, y)]) + turn(math.atan2(dy, dx)) + bytes([min(255, round(half * 10))]))

    # trees: kind, turn, size, x, y
    if len(trees) and air:  # none on an airfield, except along the roads to it
        x, y = X0 + i * 2000 + trees["x"] / 32.0, Y0 + j * 2000 + trees["y"] / 32.0
        streets = shapely.union_all([LineString(r["p"]).buffer(r["w"] / 2 + 16) for r in roads if r["rank"] >= 3 and len(r["p"]) > 1])
        trees = trees[~shapely.contains_xy(air.clear.difference(streets.difference(air.all.buffer(14))), x, y)]
    if len(trees):
        x, y = trees["x"] / 32.0, trees["y"] / 32.0
        for (cx, cy), c in cells.items():
            a, b = (cx - 2 * i) * CELL, (cy - 2 * j) * CELL
            m = (x >= a) & (x < a + CELL) & (y >= b) & (y < b + CELL)
            v = np.column_stack([trees["k"][m], trees["turn"][m], np.minimum(trees["size"][m] / 10.0, 255).round(), np.floor((x[m] - a) * 64), np.floor((y[m] - b) * 64)])
            c.trees = v[np.lexsort((v[:, 3], v[:, 0]))]

    # the ground from above
    colour = above[..., :3] * (0.58 + 0.42 * above[..., 3:] / 255)
    S = 1024
    mask = Image.new("L", (S * 2, S * 2), 0)
    d = ImageDraw.Draw(mask)
    ox, oy = X0 + i * 2000, Y0 + j * 2000
    xy = lambda c: [((x - ox) * S / 1000, (2000 - (y - oy)) * S / 1000) for x, y, *_ in c]

    def fill(g, v):
        for p in bc.polys(g):
            d.polygon(xy(p.exterior.coords), fill=v)
            for h in p.interiors:
                d.polygon(xy(h.coords), fill=255 - v)
    fill(t["land"], 255)
    for p, tt in t.get("areas", []):
        if tt.get("natural") == "water" or tt.get("waterway") in ("riverbank", "dock"):
            fill(p, 0)
    for pts, kind, w in t.get("waterlines", []):
        if (kind in ("river", "canal") or w >= 3) and len(pts) > 1 and (w >= 6 or kind == "river"):
            fill(LineString(pts).buffer(w / 2, cap_style="flat"), 0)
    alpha = np.asarray(mask.resize((S, S), Image.BOX))
    if air:
        for shape, tone in ((air.shoulder, (128, 129, 128)), (air.apron, (181, 178, 170)), (air.taxi, (110, 111, 116)), (air.run, (92, 93, 99))):
            m = Image.new("L", (S * 2, S * 2), 0)
            d = ImageDraw.Draw(m)
            for p in bc.polys(shape.intersection(box(ox - 20, oy - 20, ox + 2020, oy + 2020))):
                d.polygon(xy(p.exterior.coords), fill=255)
                for h in p.interiors:
                    d.polygon(xy(h.coords), fill=0)
            k = np.asarray(m.resize((S, S), Image.BOX))[..., None] / 255.0
            colour = colour * (1 - k) + np.array(tone, np.float32) * k
            alpha = np.maximum(alpha, (k[..., 0] * 255).astype(np.uint8))
    full = Image.fromarray(np.dstack([np.clip(colour, 0, 255), alpha]).astype(np.uint8), "RGBA")
    made = []
    for (cx, cy), c in cells.items():
        x, y = (cx - 2 * i) * 512, (1 - (cy - 2 * j)) * 512
        piece = full.crop((x, y, x + 512, y + 512))
        if np.asarray(piece)[..., 3].max() < 128 and not c.decks and not c.roads and not c.rail:
            continue  # nothing but sea
        piece.save(OUT / "g" / f"{cx}_{cy}.webp", quality=74, method=5, exact=True)
        c.save(OUT / "c" / f"{cx}_{cy}.z")
        made.append((f"{cx}_{cy}", len(c.build), len(c.trees), bool(np.asarray(piece)[..., 3].min() < 128)))

    # and what the horizon needs
    boxes = []
    for b in all_b:
        if b["h"] < 24 or b["up"]:
            continue
        fit = long_box(b["poly"])
        if fit and fit[1] * fit[2] > 60:
            c, L, W, ang, _ = fit
            m, k = c.mean(0), math.sqrt(min(1, b["poly"].area / (L * W)))
            boxes.append(struct.pack("<hhhBBB", round(m[0] - 2000), round(m[1] + 1000), round(b["g"] * 10), min(255, round(L * k)), min(255, round(W * k)), min(255, round(b["h"] * 0.85))) + turn(ang) + rgb(dress(b, False)[2]))
    return (i, j), made, np.asarray(full.resize((128, 128), Image.BOX)), boxes


def next_door(paths):
    """A path belongs to the square its middle is in, but it may run on into others. They need to know, so that no tree or pillar is put on it there.
    5 is a footpath, 6 a cycling path and 7 a footbridge."""
    over, cell = {}, lambda x, y: (int((x - X0) // CELL), int((y - Y0) // CELL))
    for p, _, z, cls, _, w in paths:
        if len(p) < 2:
            continue
        for a, k, up in runs(np.maximum(z[:-1], z[1:]) > 0.3):
            kind, wide = (7, max(2.2, w)) if up else (6 if cls == "cycleway" else 5, w)
            for q, _ in chop(p[a:k + 1], np.zeros(k + 1 - a)):
                own, last = cell(*q.mean(0)), {}
                for i in range(len(q) - 1):
                    (x0, y0), (x1, y1) = cell(*(q[i:i + 2].min(0) - 3)), cell(*(q[i:i + 2].max(0) + 3))
                    for c in ((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)):
                        if c == own:
                            continue
                        if c in last and last[c][1] == i:
                            last[c][1] = i + 1
                        else:
                            last[c] = [i, i + 1]
                            over.setdefault(c, []).append((kind, wide, q, last[c]))
    return {c: [(kind, wide, q[a:b + 1]) for kind, wide, q, (a, b) in v] for c, v in over.items()}


def bus_rides(m):
    """The way the bus goes to each stop. The road from the airport is long, so the middle of it is left out: skip says which points to jump between."""
    rides = {}
    for s in every_stop():
        f, to = m.stops[s["from"]], m.stops[s["to"]]
        chain, way = m.route(f, to)
        streets = list(dict.fromkeys(q for k, _ in chain if (q := m.names[m.edges[k][10]])))
        rides[s["id"]] = dict(way=[[round(float(v), 1) for v in p] for p in way], streets=streets, x=to["x"], y=to["y"], dx=to["dx"], dy=to["dy"], half=to["h"], name=to["n"], code=to["c"], start=f["n"])
        if "skip" in s:
            far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(way)[:, :2], axis=0).T))])
            rides[s["id"]]["skip"] = [int(np.searchsorted(far, s["skip"][0])), int(np.searchsorted(far, far[-1] - s["skip"][1]))]
    return rides


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--rail", action="store_true", help="only the squares the railway crosses, when only the railway has changed")
    ap.add_argument("--air", action="store_true", help="only the squares round the airfields, when only air.py has changed")
    ap.add_argument("--rides", action="store_true", help="no squares at all: only find the bus's way to each stop again")
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    for d in ("c", "g"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    from drive_routes import Map
    world = ROOT / "Content" / "World"
    m = Map(world)
    if a.rides:
        d = json.loads((OUT / "island.json").read_text(encoding="utf8"))
        d["rides"] = bus_rides(m)
        (OUT / "island.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        return print({k: f"{sum(math.dist(p, q) for p, q in zip(v['way'], v['way'][1:])):.0f} m" for k, v in d["rides"].items()})
    mend = ramps.Mend(a.osm, print)
    walls = {q for q, n in mend.ends().items() if n == 1}
    over = next_door(mend.paths)

    # road pieces, and how much of each end to leave bare for the junction
    wide = {}
    for k, e in enumerate(m.edges):
        for n in (e[0], e[1]):
            wide.setdefault(n, []).append((k, e[5] / 2, e[7]))

    def trim(n, k):
        others = [w for q, w, r in wide[n] if q != k and r >= 2]
        return min(255, round((max(others) + 3) * 10)) if len(others) >= 2 else 0
    by_tile, by_stop, by_light, extra = {}, {}, {}, len(m.nodes)
    at = lambda x, y: (int((x - X0) // 2000), int((y - Y0) // 2000))
    for k, e in enumerate(m.edges):
        q = m.pts[e[2]:e[2] + e[3]]
        parts = list(chop(*mend.line(q[:, :2], q[:, 2])))
        for n, (p, z) in enumerate(parts):  # a long road is several pieces, joined at junctions of its own
            first, last, mid = n == 0, n + 1 == len(parts), p.mean(0)
            by_tile.setdefault(at(*mid), []).append(dict(p=p, z=z, mid=mid, rank=e[7], flags=e[8], lanes=e[6], w=e[5], a=e[0] if first else extra - 1, b=e[1] if last else extra, name=m.names[e[10]], trim=(trim(e[0], k) if first else 0, trim(e[1], k) if last else 0)))
            extra += not last
    for s in m.stops.values():
        by_stop.setdefault(at(s["x"], s["y"]), []).append(s)
    for s in json.load(open(world / "signals.json")):
        by_light.setdefault(at(s[0], s[1]), []).append(s)
    raw = (world / "trees.bin").read_bytes()
    nt, total = struct.unpack_from("<ii", raw, 4)
    body = np.frombuffer(raw, dtype=[("k", "u1"), ("turn", "u1"), ("size", "<u2"), ("x", "<u2"), ("y", "<u2"), ("z", "<i2")], count=total, offset=12 + nt * 16)
    trees = {(i, j): body[f:f + n] for i, j, f, n in (struct.unpack_from("<iiii", raw, 12 + q * 16) for q in range(nt))}

    files = sorted((a.osm / "tiles").glob("t_*.pkl"), key=lambda f: -f.stat().st_size)
    ij = lambda f: tuple(int(v) for v in f.stem[2:].split("_"))

    # the railway: what rail.py laid, and where the old one has to make way for it
    rail = pickle.load(open(a.osm / "rail.pkl", "rb"))
    by_rail, laid = railway(rail), []
    for q in rail["tracks"]:
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q["p"], axis=0).T))])
        w = np.arange(0, s[-1], 4.0)
        laid.append(np.column_stack([np.interp(w, s, q["p"][:, 0]), np.interp(w, s, q["p"][:, 1])]))
    laid = np.vstack(laid)
    under = [(Polygon(np.vstack([h["l"], h["r"][::-1]])).buffer(2), float(h["z"].min())) for h in rail["halls"]]
    for h in rail["halls"]:  # platforms too: some stations stand inside a mall
        under.append((Polygon(np.vstack([h["l"], h["r"][::-1]])).buffer(0.4), float(h["z"].min()), True))
    for q in rail["decks"] + rail["boxes"]:  # and the space the trains themselves need
        for w in range(0, len(q["z"]) - 1, 6):
            p = Polygon(np.vstack([q["l"][w:w + 7], q["r"][w:w + 7][::-1]])).buffer(0)
            under.append((p, float(q["z"][w:w + 7].min()), True))

    def near(i, j, d=300):
        x, y = X0 + i * 2000, Y0 + j * 2000
        m = (laid[:, 0] > x - d) & (laid[:, 0] < x + 2000 + d) & (laid[:, 1] > y - d) & (laid[:, 1] < y + 2000 + d)
        return ({k: v for k, v in by_rail.items() if k[0] // 2 == i and k[1] // 2 == j}, laid[m], [q for q in under if q[0].intersects(box(x - d, y - d, x + 2000 + d, y + 2000 + d))])

    def ramp(i, j, d=60):
        x, y = X0 + i * 2000, Y0 + j * 2000
        close = lambda p: (p[:, 0] > x - d).any() and (p[:, 0] < x + 2000 + d).any() and (p[:, 1] > y - d).any() and (p[:, 1] < y + 2000 + d).any()
        return {k: v for k, v in mend.changed.items() if close(v[0])}, {q for q in walls if x - 2000 < q[0] < x + 4000 and y - 2000 < q[1] < y + 4000}
    if a.rail:
        files = [f for f in files if near(*ij(f), 0)[0] or len(near(*ij(f), 0)[1])]
    if a.only:
        files = [f for f in files if f.stem[2:] in a.only]
    airfield = Airfield(a.osm / "air.pkl")
    if a.air:
        files = [f for f in files if airfield.near(X0 + ij(f)[0] * 2000, Y0 + ij(f)[1] * 2000, 2000)]
    beside = lambda i, j: {(x, y): over[x, y] for x in (2 * i, 2 * i + 1) for y in (2 * j, 2 * j + 1) if (x, y) in over}
    jobs = [(f, a.osm, by_tile.get(ij(f), []), by_light.get(ij(f), []), by_stop.get(ij(f), []), trees.get(ij(f), body[:0]), beside(*ij(f)), *ramp(*ij(f)), *near(*ij(f))) for f in files]
    part = a.only or a.rail or a.air
    far = np.zeros((NY // 2 * 128, NX // 2 * 128, 4), np.uint8)
    far[..., :3] = (52, 96, 92)
    if part and (OUT / "far.webp").exists():
        far = np.array(Image.open(OUT / "far.webp").convert("RGBA"))
    cells, boxes = {}, []
    with ProcessPoolExecutor(a.workers) as pool:
        for n, ((i, j), made, small, bx) in enumerate(pool.map(tile, jobs)):
            y = (NY // 2 - 1 - j) * 128
            far[y:y + 128, i * 128:i * 128 + 128] = small
            cells.update({k: (b, t, w) for k, b, t, w in made})
            boxes += bx
            if n % 40 == 0:
                print(f"{n + 1}/{len(jobs)} tiles, {len(cells)} squares", flush=True)
    size = lambda g: sum(f.stat().st_size for f in OUT.glob(g)) / 1e6
    im = Image.fromarray(far, "RGBA")
    im.save(OUT / "far.webp", quality=76, method=6, exact=True)
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(OUT / "far-small.webp", quality=74, method=6, exact=True)
    h = m.h.astype(np.int32) + np.round(airfield.rise / 0.05).astype(np.int32)  # level under the runways
    delta = np.diff(h, axis=1, prepend=0).astype("<i2")
    (OUT / "terrain.z").write_bytes(deflate(struct.pack("<iifff", m.nx, m.ny, m.x0, m.y0, m.c) + delta.tobytes()))
    if part:
        return print("partial run:", len(cells), "squares", {k: (OUT / "c" / f"{k}.z").stat().st_size for k in list(cells)[:12]})
    (OUT / "skyline.z").write_bytes(deflate(b"".join(boxes)))
    rides = bus_rides(m)
    marks = [dict(id=q["id"], name=q["name"], file=q["file"].replace("SM_LM_", "").replace(".glb", ""), x=q["origin"][0], y=q["origin"][1], h=q["height"], about=q["about"], **({"axis": q["wheel_axis"]} if "wheel_axis" in q else {})) for q in json.load(open(ROOT / "Content" / "Data" / "landmarks.json", encoding="utf8"))]
    json.dump(dict(x0=X0, y0=Y0, cell=CELL, nx=NX, ny=NY, cells=sorted(cells), wet=sorted(k for k, v in cells.items() if v[2]), rides=rides, landmarks=marks), open(OUT / "island.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(json.load(open(world / "places.json", encoding="utf8")), open(OUT / "places.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(cells)} squares, {sum(v[0] for v in cells.values())} buildings, {sum(v[1] for v in cells.values())} trees, {len(boxes)} boxes on the horizon")
    print({g: f"{size(g):.1f} MB" for g in ("c/*.z", "g/*.webp", "*.z", "*.webp", "*.json")}, "largest squares", sorted(((f.stat().st_size, f.name) for f in (OUT / "c").glob("*.z")), reverse=True)[:4])


if __name__ == "__main__":
    main()
