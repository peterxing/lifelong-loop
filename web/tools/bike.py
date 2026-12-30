#!/usr/bin/env python3
"""Finds the island's cycling paths, and lays the ten rides by bike.

    py web\\tools\\bike.py [--osm ..\\_ll-cache\\osm] [--plot folder]

Reads the streets and paths that tools/osm/prepare.py made (which is what the squares are drawn from), the tags in sg.pkl and
the ten stops, and writes web/public/a/map:
  bike.json   the ten rides, and the named paths a free ride can start from
  cycle.z     every cycling path and shared path on the island, for the map and for the name of the path you're on

Where bikes may go follows the Land Transport Authority's rules: 25 km/h on cycling paths and shared paths, 10 km/h on footpaths,
the road's own limit on roads, and never on expressways, in tunnels or on steps. Each ride says which it's on, metre by metre.
--plot draws every ride on the ground from above, to look at.
"""
import argparse
import glob
import heapq
import json
import math
import pickle
import struct
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "osm"))
import ramps  # noqa: E402
from prepare import X0, Y0  # noqa: E402
from stops import every_stop  # noqa: E402

OUT = ROOT / "web" / "public" / "a" / "map"
FOOT, CYCLE, SHARED, ROAD = range(4)          # what the wheels are on
PLAZA = 12.0                                  # every stop has a round plaza this wide, and bikes are parked outside it

# Where each ride starts, chosen by eye with --plot, points it must go through, and how much of its beginning to leave off.
# road: the ride keeps to the road. short: park this far before the stop, so that nobody has to crawl along a footpath for long.
RIDES = {
    "preschool": dict(start=(7806, 4800), via=[(7852, 4930), (7957, 4835)], trim=42),  # beside Punggol Waterway, under a road bridge and through its park
    "primary": dict(start=(6780, 4525)),                          # beside Punggol Reservoir
    "secondary": dict(start=(1360, -2862)),                       # round the top of Toa Payoh
    "jc": dict(start=(9035, -5585)),                              # down the Siglap canal
    "polytechnic": dict(start=(11640, -2560)),                    # through Tampines
    "ite": dict(start=(2290, 655), short=85),                     # through Ang Mo Kio
    "university": dict(start=(-16420, -1560), road=True, trim=230),  # over the hill at NTU
    "research": dict(start=(-4960, -8060), trim=110),             # through one-north
    "alumni": dict(start=(2211, -9136), via=[(2347, -8810), (2354, -8652), (2394, -8587), (2386, -8534)], short=95),  # Fullerton Bay, the Merlion, Jubilee Bridge
    "adult": dict(start=(6158, -5958), via=[(6205, -5886)], trim=90, short=105),  # beside the Geylang River
    "overseas": dict(start=(14494, -2498)),                       # down beside Upper Changi Road, and in at the campus gate
}
# Names that don't say which path you're on, and trails for mountain bikes.
DULL = ("On-Road Cycling Lane", "Sunday Cycling Lane", "Park Connector", "Town Council Cycling Path", "Cycle Path Network", "Slope", "roundabout")
WILD = ("Grade Trail", "Biking Trail", "Bike Trail", "MTB", "Mountain Bik", "Pump Track", "Skills Park", "Diamond", "Black Crawler", "Imbiah", "Forest Walk", "Stagmont Ring", "Coast-to-Coast")


def tidy(name):
    """The same path is spelt in several ways on the map."""
    n = " ".join(name.replace("\ufffd", "'").replace("’", "'").split())
    return {"Play Corridor Park Connecto": "Play Corridor Park Connector", "Alexandra'Queensway Park Connector": "Alexandra-Queensway Park Connector"}.get(n, n)


class Net:
    """Streets and paths as one network. Nodes are OpenStreetMap's own, so a path meets the road where it really does."""

    def __init__(self, osm):
        sg = pickle.load(open(osm / "sg.pkl", "rb"))
        tags = {}
        for w in sg["roads"]:
            for a, b in zip(w[2][:-1], w[2][1:]):
                tags[(a, b)] = tags[(b, a)] = w[3]
        self.xy, self.z, self.adj, self.ways, self.walls, self.roads = {}, {}, defaultdict(list), [], [], []
        seen, met, mend = set(), set(), ramps.Mend(osm, print)
        for f in sorted(glob.glob(str(osm / "tiles" / "t_*.pkl"))):
            t = pickle.load(open(f, "rb"))
            for b in t.get("buildings", []):
                if b["z0"] <= 3 and not b["up"] and b["cls"] != "roof" and b["poly"].area >= 12:
                    self.walls.append(b["poly"])
            for kind in ("roads", "paths"):
                for w in t.get(kind, []):
                    P, R, Z = np.asarray(w["p"], float), w["n"], np.asarray(w["z"], float)
                    key = (kind, R[0], R[-1], len(R))
                    if len(R) < 2 or key in met:
                        continue
                    met.add(key)
                    real = [r for r in R if r > 0]
                    tg = next((tags[q] for q in zip(real[:-1], real[1:]) if q in tags), {})
                    way = dict(kind=kind, cls=w["cls"], name=tidy(w.get("name", "")), rank=w.get("rank", 0), one=w.get("one", False), rev=w.get("rev", False), w=w["w"], covered=w.get("covered", False), cross=w.get("crossing", False), t=tg, p=P, z=Z)
                    way["on"] = self.surface(way)
                    self.ways.append(way)
                    if kind == "roads":  # where map.py brings a road down to let a path across
                        Z = np.array([mend.now.get(r, z) for r, z in zip(R, Z)])
                    if kind == "roads" and way["rank"] >= 2 and not way["covered"]:
                        q, h = mend.changed.get(ramps.key_of(w), (P, Z))
                        up = np.maximum(h[:-1], h[1:]) > 0.3
                        self.roads += [(LineString(q[i:i + 2]), way) for i in range(len(q) - 1) if not up[i]]
                    for i in range(len(R) - 1):
                        a, b = R[i], R[i + 1]
                        if (a, b, kind) in seen:
                            continue
                        seen |= {(a, b, kind), (b, a, kind)}
                        self.xy[a], self.xy[b], self.z[a], self.z[b] = P[i], P[i + 1], Z[i], Z[i + 1]
                        L = float(np.hypot(*(P[i + 1] - P[i])))
                        self.adj[a].append((b, L, way, True))
                        self.adj[b].append((a, L, way, False))
        self.wall_tree, self.road_tree = STRtree(self.walls), STRtree([q for q, _ in self.roads])

    @staticmethod
    def surface(w):
        bike = w["t"].get("bicycle", "")
        if w["kind"] == "roads":
            return ROAD
        return CYCLE if w["cls"] == "cycleway" else SHARED if bike in ("designated", "yes") else FOOT

    @staticmethod
    def cost(w, along, road):
        """How much worse a metre of this is than a metre of cycling path. None: bikes can't or mustn't."""
        bike, shut = w["t"].get("bicycle", ""), w["t"].get("access") in ("private", "no")
        if bike in ("no", "dismount", "private") or shut or w["cls"] == "steps":
            return None
        if w["kind"] == "roads":
            if w["rank"] >= 8:
                return None
            k = 1.0 if road else {0: 2.8, 1: 2.6, 2: 2.0, 3: 2.4, 4: 3.4}.get(w["rank"], 5)
            return k * (6 if w["one"] and along == bool(w["rev"]) else 1)
        k = {CYCLE: 1.0, SHARED: 1.1, FOOT: 2.6}[w["on"]] * (4 if road else 1)
        return k * (1.5 if w["covered"] else 1) + (1.0 if w["cross"] else 0)

    def nearest(self, p, road=False, far=60):
        best, at = far, None
        for n, q in self.xy.items():
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d < best and any(self.cost(w, True, road) is not None and (not road or w["kind"] == "roads") for _, _, w, _ in self.adj[n]):
                best, at = d, n
        return at

    def way(self, a, b, road=False):
        """The kindest way from one node to another: [(node, the way that leads to the next one)]."""
        D, back, heap, done = {a: 0.0}, {}, [(0.0, a)], set()
        while heap:
            d, n = heapq.heappop(heap)
            if n in done:
                continue
            done.add(n)
            if n == b:
                break
            for q, L, w, along in self.adj[n]:
                k = self.cost(w, along, road)
                if k is None or q in done or d + k * L >= D.get(q, 1e18):
                    continue
                D[q], back[q] = d + k * L, (n, w)
                heapq.heappush(heap, (d + k * L, q))
        out, n = [(b, None)], b
        while n != a:
            n, w = back[n]
            out.append((n, w))
        return out[::-1]

    def clear(self, p, wall, road):
        """Is a spot this far from every wall, and this far from the edge of every road?"""
        o = Point(p)
        return not any(self.walls[k].distance(o) < wall for k in self.wall_tree.query(o.buffer(wall + 1))) and not any(self.roads[k][0].distance(o) < self.roads[k][1]["w"] / 2 + road for k in self.road_tree.query(o.buffer(road + 18)))

    def nudged(self, p, z, room=0.95):
        """The same line, kept this far from walls: some paths on the map run along under the upper floors of the shops."""
        for _ in range(4):
            moved, q = False, p.copy()
            for i, (x, y) in enumerate(p):
                if z[i] > 2:
                    continue
                o = Point(x, y)
                for k in self.wall_tree.query(o.buffer(room)):
                    w = self.walls[k]
                    if w.distance(o) >= room:
                        continue
                    e = w.exterior.interpolate(w.exterior.project(o))
                    v = np.array([x - e.x, y - e.y]) * (-1 if w.contains(o) else 1)
                    n = np.hypot(*v)
                    q[i], moved = np.array([e.x, e.y]) + (v / n if n > 1e-6 else np.zeros(2)) * (room + 0.1), True
            if not moved:
                break
            s = smoothed(q - p, 4)
            p = p + np.where(np.hypot(*(q - p).T)[:, None] > np.hypot(*s.T)[:, None], q - p, s)
        return smoothed(p, 1)


def lengths(p):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


def spaced(p, step, *more):
    """Points this far apart along a line, and other values that go with them."""
    s = lengths(p)
    q = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.column_stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]), *[np.interp(q, s, m) for m in more]


def smoothed(v, n):
    k = np.hanning(2 * n + 3)[1:-1]
    k /= k.sum()
    pad = np.concatenate([np.repeat(v[:1], n, 0), v, np.repeat(v[-1:], n, 0)])
    return np.column_stack([np.convolve(c, k, "valid") for c in pad.T]) if v.ndim > 1 else np.convolve(pad, k, "valid")


def rounded(p, z, most=0.34):
    """Eases any corner on the ground that's too sharp to ride: most is one over its radius in metres."""
    for _ in range(40):
        d = np.gradient(p, axis=0)
        d2 = np.gradient(d, axis=0)
        bend = np.abs(d[:, 0] * d2[:, 1] - d[:, 1] * d2[:, 0]) / np.maximum(np.hypot(*d.T), 0.2) ** 3 * (z < 0.6)
        if bend.max() < most:
            break
        w = np.convolve(np.clip((bend - most * 0.7) / (most * 0.3), 0, 1), np.ones(9), "same").clip(0, 1)
        w[:3] = w[-3:] = 0
        p = p + (smoothed(p, 4) - p) * smoothed(w, 3)[:, None]
    return p


def left(p):
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    return np.column_stack([-d[:, 1], d[:, 0]]), d


def trees():
    """Where every tree stands, from the game's own list."""
    raw = (ROOT / "Content" / "World" / "trees.bin").read_bytes()
    n, total = struct.unpack_from("<ii", raw, 4)
    body = np.frombuffer(raw, dtype=[("k", "u1"), ("turn", "u1"), ("size", "<u2"), ("x", "<u2"), ("y", "<u2"), ("z", "<i2")], count=total, offset=12 + n * 16)
    out = []
    for q in range(n):
        i, j, a, c = struct.unpack_from("<iiii", raw, 12 + q * 16)
        b = body[a:a + c][body["k"][a:a + c] < 14]
        out.append(np.column_stack([X0 + i * 2000 + b["x"] / 32, Y0 + j * 2000 + b["y"] / 32]))
    return cKDTree(np.vstack(out))


def lay(net, stop, how, say, wood=None):
    """One ride: from its start, along the paths, to a place to park beside the plaza."""
    ax, ay, fx, fy = stop["anchor"]
    c, f = np.array([ax, ay]), np.array([fx, fy]) / math.hypot(fx, fy)
    road = how.get("road", False)
    a, end = net.nearest(how["start"], road), None
    # the last bit of path: the one that passes closest to the front of the plaza
    front, best = c + f * 17, 1e9
    for n, q in net.xy.items():
        d = math.hypot(q[0] - front[0], q[1] - front[1])
        d += 25 * ((q - c) @ f < 0)
        if d < min(best, 45):  # a cycling path is worth a few metres more
            for _, _, w, _ in net.adj[n]:
                e = d + (12 if w["on"] == FOOT else 0)
                if e < best and net.cost(w, True, road) is not None and (w["kind"] == "roads") == road:
                    best, end = e, n
    steps, at = [], a
    for v in [net.nearest(q, road, 12) for q in how.get("via", [])] + [end]:
        steps, at = steps[:-1] + net.way(at, v, road), v
    P = np.array([net.xy[n] for n, _ in steps], float)
    Z = np.array([net.z[n] for n, _ in steps], float)
    ways = [w for _, w in steps[:-1]]
    s = lengths(P)
    # a point every metre, each knowing what it's on, how wide that is and what it's called
    q = np.arange(how.get("trim", 0), s[-1] - how.get("short", 0), 1.0)
    seg = np.clip(np.searchsorted(s, q, side="right") - 1, 0, len(ways) - 1)
    p = np.column_stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])])
    z = np.interp(q, s, Z)
    on, wide = np.array([ways[k]["on"] for k in seg]), np.array([ways[k]["w"] for k in seg])
    names = [ways[k]["name"] for k in seg]
    # keep left: a hand's breadth from the edge of a path, and near the kerb on a road
    off = np.where(on == ROAD, np.maximum(0, wide / 2 - 1.0), np.minimum(0.55, wide * 0.2))
    one = np.array([ways[k]["one"] for k in seg])
    off = np.where((on == ROAD) & one, wide / 2 - 1.0, off)
    p = smoothed(p, 6)  # corners as a rider takes them
    p = smoothed(p + left(p)[0] * smoothed(off, 9)[:, None], 2)
    p = net.nudged(rounded(p, z), z)

    # pull off beside the plaza, somewhere with room to park
    tl, td = left(p)
    side = np.sign((c - p[-1]) @ tl[-1]) or 1.0
    spots = []
    for i in range(max(0, len(p) - 46), len(p)):
        for ahead in (7.0, 9.0, 11.0):
            for out in (2.6, 3.4, 4.4, 5.6, 7.0, 9.0):
                b = p[i] + td[i] * ahead + tl[i] * side * out
                r = np.hypot(*(b - c))
                if r < PLAZA + 2.6 or (not how.get("short") and (r > 34 or (b - c) @ f < -2)):
                    continue
                tail = b - td[i] * 1.5
                if not (net.clear(b, 1.6, 1.0) and net.clear(tail, 1.6, 0.9) and net.clear(b + td[i] * 1.8, 1.4, 0.9)):
                    continue
                spots.append(((0 if how.get("short") else abs(r - 16.5)) + out * 0.5 + (len(p) - 1 - i) * 0.03, i, b, td[i]))
    if not spots:
        raise SystemExit(f"{stop['id']}: nowhere to park")
    _, i, b, d = min(spots, key=lambda t: t[0])
    # a gentle curve from the path into the box, then straight along it
    a0, m0, b0 = p[i], td[i], b - d * 1.6
    L = np.hypot(*(b0 - a0))
    t = np.linspace(0, 1, 12)[1:, None]
    curve = (1 - t) ** 3 * a0 + 3 * (1 - t) ** 2 * t * (a0 + m0 * L * 0.42) + 3 * (1 - t) * t * t * (b0 - d * L * 0.42) + t ** 3 * b0
    p = np.vstack([p[:i + 1], curve, b, b + d * 1.0])
    n = len(p) - (i + 1)
    z, on, names, wide = np.append(z[:i + 1], [0] * n), np.append(on[:i + 1], [on[i]] * n), names[:i + 1] + [names[i]] * n, np.append(wide[:i + 1], [2.4] * n)
    s = lengths(p)

    # roads it crosses: slow down and look before each one
    line, cross = LineString(p), []
    for k in net.road_tree.query(line.buffer(1)):
        ln, w = net.roads[k]
        if w["rank"] < 3 or not ln.intersects(line):
            continue
        o = ln.intersection(line)
        o = o if o.geom_type == "Point" else o.centroid
        at = line.project(o)
        j = min(len(p) - 1, int(np.searchsorted(s, at)))
        if on[max(0, j - 3)] == ROAD and on[min(len(on) - 1, j + 3)] == ROAD or z[j] > 0.5:
            continue
        cross.append([at - w["w"] / 2 - 0.5, at + w["w"] / 2 + 0.5])
    cross.sort()
    gates = []
    for a_, b_ in cross:
        if gates and a_ < gates[-1][1] + 22:  # both halves of a wide road, and a corner crossed twice, are one crossing
            gates[-1][1] = max(b_, gates[-1][1])
        else:
            gates.append([a_, b_])
    by, total = [], float(s[-1])
    for k in range(len(p) - 1):
        nm, L = names[k], float(s[k + 1] - s[k])
        if by and by[-1][0] == nm:
            by[-1][1] += L
        else:
            by.append([nm, L])
    share = {k: float(np.diff(s)[on[:-1] == k].sum() / total) for k in range(4)}
    bad = [k for k in range(len(p)) if not net.clear(p[k], 0.45, -99) and z[k] < 2]
    hit = sorted({round(float(s[k]) / 3) * 3 for k in range(len(p)) if wood is not None and z[k] < 1 and wood.query(p[k])[0] < 0.75})
    turn = np.abs(np.diff(np.unwrap(np.arctan2(*np.diff(p, axis=0).T[::-1]))))
    tight = [round(float(s[k + 1])) for k in range(len(turn)) if turn[k] / max(s[k + 2] - s[k], .1) * 2 > 0.5]
    say(f"{stop['id']:12} {total:5.0f} m  foot {share[0]:.0%} cycle {share[1]:.0%} shared {share[2]:.0%} road {share[3]:.0%}  crossings {[round(g[0]) for g in gates]}  top {z.max():.1f} m  " + (f"TIGHT at {tight}  " if tight else "") + (f"TREES at {hit}  " if hit else "") + (f"WALLS at {sorted({round(float(s[k]) / 5) * 5 for k in bad})}  " if bad else "") + " > ".join(f"{n or '-'} {L:.0f}" for n, L in by if L > 25))
    p, z = spaced(p, 2.5, z)
    on = on[np.clip(np.searchsorted(s, lengths(p) * s[-1] / lengths(p)[-1]), 0, len(on) - 1)]
    return dict(way=[[round(float(x), 1), round(float(y), 1), round(float(h), 1), int(k)] for (x, y), h, k in zip(p, z, on)], rack=[round(float(v), 2) for v in (*b, *d)], side=int(side), cross=[[round(float(v)) for v in g] for g in gates], by=[[n, round(L)] for n, L in by if n and L > 40])


def routes(net):
    """The named paths long enough for a ride of their own: where to start, and which way to set off."""
    groups = defaultdict(list)
    for w in net.ways:
        if w["kind"] == "paths" and w["on"] in (CYCLE, SHARED) and w["cls"] != "steps" and len(w["name"]) > 3 and w["name"] not in DULL and not any(k in w["name"] for k in WILD):
            groups[w["name"]].append(w)
    out = []
    for name, ws in groups.items():
        # both ways of a split path count once
        lines = [LineString(w["p"]) for w in ws]
        tree, km = STRtree(lines), 0.0
        for i, ln in enumerate(lines):
            twin = 0.0
            for k in tree.query(ln.buffer(7)):
                if k != i:
                    twin = max(twin, ln.intersection(lines[k].buffer(7)).length / max(ln.length, 1) * (0.5 if k > i or lines[k].length > 0 else 0))
            km += ln.length * (1 - min(0.5, twin))
        # the longest run without a gap
        ends = defaultdict(list)
        for i, w in enumerate(ws):
            for e in (0, -1):
                ends[tuple(np.round(w["p"][e]).astype(int))].append((i, e))
        seen, best = set(), []
        for i in sorted(range(len(ws)), key=lambda k: -lines[k].length):
            if i in seen:
                continue
            seen.add(i)
            run = [ws[i]["p"]]
            for tail in (True, False):
                while True:
                    at = tuple(np.round(run[-1][-1] if tail else run[0][0]).astype(int))
                    nxt = [(k, e) for k, e in ends[at] if k not in seen]
                    if not nxt:
                        break
                    k, e = max(nxt, key=lambda t: lines[t[0]].length)
                    seen.add(k)
                    q = ws[k]["p"] if (e == 0) == tail else ws[k]["p"][::-1]
                    run.append(q) if tail else run.insert(0, q)
            run = np.vstack(run)
            if lengths(run)[-1] > (lengths(best)[-1] if len(best) else 0):
                best = run
        L = lengths(best)[-1]
        if km < 900 or L < 450:
            continue
        p, = spaced(best, 5.0)
        ok = [k for k in range(2, max(3, len(p) // 2)) if net.clear(p[k], 1.2, -99)]
        k = ok[min(len(ok) - 1, 2)] if ok else 2
        d = p[min(k + 3, len(p) - 1)] - p[k]
        d /= max(np.hypot(*d), 1e-9)
        out.append(dict(n=name, km=round(km / 1000, 1), x=round(float(p[k][0]), 1), y=round(float(p[k][1]), 1), dx=round(float(d[0]), 3), dy=round(float(d[1]), 3)))
    return sorted(out, key=lambda r: r["n"])


def network(net, path):
    """Every cycling path and shared path: its name, its kind and its line, to the nearest metre. Where one goes right through a building, there's a gap."""
    names, body, count, points, metres, lost = {"": 0}, [], 0, 0, 0.0, 0.0
    for w in net.ways:
        if w["kind"] != "paths" or w["on"] not in (CYCLE, SHARED) or w["cls"] == "steps":
            continue
        whole = LineString(w["p"])
        deep = [q for k in net.wall_tree.query(whole, predicate="intersects") if (q := net.walls[k].buffer(-2.5)).intersects(whole)]
        rest = whole.difference(unary_union(deep)) if deep else whole
        lost += whole.length - rest.length
        for ln in getattr(rest, "geoms", [rest]):
            if ln.length < 4:
                continue
            q = np.asarray(ln.simplify(1.2).coords)
            metres += ln.length
            for a in range(0, len(q) - 1, 250):
                r = np.round(q[a:a + 251] - (X0, Y0)).astype(int)
                if r.min() < 0 or r.max() > 65535:
                    continue
                body.append(struct.pack("<HBB", names.setdefault(w["name"], len(names)), w["on"], len(r)) + r.astype("<u2").tobytes())
                count += 1
                points += len(r)
    print(f"{lost / 1000:.1f} km of path is inside buildings, and left out")
    head = json.dumps(list(names), ensure_ascii=False).encode("utf8")
    path.write_bytes(zlib.compress(struct.pack("<II", count, len(head)) + head + b"".join(body), 9))
    return count, points, metres


def plot(net, stop, ride, folder):
    from PIL import Image, ImageDraw
    p = np.array([q[:2] for q in ride["way"]])
    on = [q[3] for q in ride["way"]]
    lo, hi = p.min(0) - 60, p.max(0) + 60
    half = max(hi - lo) / 2
    cx, cy = (lo + hi) / 2
    px = 1500
    s = px / (2 * half)
    im = Image.new("RGB", (px, px), (70, 140, 160))
    for i in range(math.floor((cx - half - X0) / 1000), math.floor((cx + half - X0) / 1000) + 1):
        for j in range(math.floor((cy - half - Y0) / 1000), math.floor((cy + half - Y0) / 1000) + 1):
            f = OUT / "g" / f"{i}_{j}.webp"
            if f.exists():
                n = round(1000 * s) + 1
                t = Image.open(f).convert("RGBA").resize((n, n))
                im.paste(t, (round((X0 + i * 1000 - cx + half) * s), round((cy + half - Y0 - (j + 1) * 1000) * s)), t.getchannel("A"))
    d, at = ImageDraw.Draw(im), lambda q: ((q[0] - cx + half) * s, (cy + half - q[1]) * s)
    for w in net.ways:
        a, b = w["p"].min(0), w["p"].max(0)
        if b[0] < cx - half or a[0] > cx + half or b[1] < cy - half or a[1] > cy + half:
            continue
        col = (250, 250, 250) if w["kind"] == "roads" else (215, 60, 45) if w["on"] == CYCLE else (255, 150, 0) if w["on"] == SHARED else (130, 120, 100)
        d.line([at(q) for q in w["p"]], fill=col, width=max(1, round(w["w"] * s * 0.8)))
    for w in net.walls:
        a = w.bounds
        if a[2] > cx - half and a[0] < cx + half and a[3] > cy - half and a[1] < cy + half:
            d.polygon([at(q) for q in w.exterior.coords], outline=(40, 40, 40), fill=(205, 200, 190))
    for k in range(len(p) - 1):
        d.line([at(p[k]), at(p[k + 1])], fill=[(90, 90, 255), (0, 90, 60), (0, 160, 190), (190, 0, 190)][on[k]], width=4)
    ax, ay, fx, fy = stop["anchor"]
    x, y = at((ax, ay))
    d.ellipse([x - PLAZA * s, y - PLAZA * s, x + PLAZA * s, y + PLAZA * s], outline=(255, 220, 0), width=4)
    bx, by, dx, dy = ride["rack"]
    box = [(bx + dx * u - dy * v, by + dy * u + dx * v) for u, v in ((-1.9, -1), (1.9, -1), (1.9, 1), (-1.9, 1))]
    d.polygon([at(q) for q in box], outline=(255, 230, 0), width=4)
    L = lengths(p)
    for a, b in ride["cross"]:
        for q in (a, b):
            k = min(len(p) - 1, int(np.searchsorted(L, q)))
            x, y = at(p[k])
            d.ellipse([x - 6, y - 6, x + 6, y + 6], outline=(255, 0, 0), width=3)
    im.save(folder / f"ride-{stop['id']}.jpg", quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    ap.add_argument("--plot", type=Path, help="a folder for pictures of the rides")
    ap.add_argument("--only", nargs="*", help="only lay these rides, to try things out: nothing is saved")
    a = ap.parse_args()
    net = Net(a.osm)
    print(f"{len(net.xy)} nodes, {sum(float(lengths(w['p'])[-1]) for w in net.ways if w['on'] == CYCLE) / 1000:.0f} km of cycling path")
    rides, wood = {}, trees()
    for stop in every_stop():
        if a.only and stop["id"] not in a.only:
            continue
        ride = rides[stop["id"]] = lay(net, stop, RIDES[stop["id"]], print, wood)
        if a.plot:
            a.plot.mkdir(parents=True, exist_ok=True)
            plot(net, stop, ride, a.plot)
    if a.only:
        return
    paths = routes(net)
    out = OUT / "bike.json"
    out.write_text(json.dumps(dict(rides=rides, paths=paths), ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    count, points, metres = network(net, OUT / "cycle.z")
    print(f"{len(paths)} named paths; bike.json {out.stat().st_size / 1000:.0f} kB; cycle.z {(OUT / 'cycle.z').stat().st_size / 1000:.0f} kB, {count} lines, {points} points, {metres / 1000:.0f} km")
    print(", ".join(f"{r['n']} {r['km']}" for r in sorted(paths, key=lambda r: -r["km"])[:60]))


if __name__ == "__main__":
    main()
