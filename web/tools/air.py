#!/usr/bin/env python3
"""Lays Changi Airport's runways, taxiways and stands for the web version, and finds the way from every runway to every gate.

    py web\\tools\\air.py [--osm ..\\_ll-cache\\osm] [--plot <folder>]

Reads the airports out of Singapore.osm.pbf (kept in aero.json, so it's only slow once) and writes
  web/public/a/map/air.json    runways, stands, gates, jet bridges, flights' routes on the ground, and lights
  web/public/a/map/air.z       the paving and its paint, cut along the folds of the ground so it lies flat on it
  ..\\_ll-cache\\osm\\air.pkl     what map.py needs: where no tree may stand, which buildings are terminals, and how level the ground is
Run it before map.py. web/src/airfield.js draws it, and web/src/planes.js drives on it.

What's real: where every runway, taxiway, stand, gate and jet bridge is, from OpenStreetMap.
What's ours: how wide the taxiways are, the paint, the lights, and which plane goes where.
"""
import argparse
import heapq
import json
import math
import pickle
import struct
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "osm"))
from prepare import X0, Y0  # noqa: E402

OUT = ROOT / "web" / "public" / "a" / "map"
CELL, FOLD = 1000, 50
CHANGI = box(15000, -6500, 22000, 3200)
SHOWN = [box(15000, -6500, 18950, 3200), box(2600, 4300, 4700, 6500)]  # where you can get close: the terminals' side of Changi, and Seletar. Elsewhere the paving is enough
APRON, SHOULDER, TAXI, RUNWAY, WHITE, YELLOW, RED, BLACK = range(8)
CIVIL = ("02L/20R", "02C/20C")                    # the runways planes use here
SPAN = dict(Twin=36, Wide=65, Deck=80)
rows = lambda g: [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if p.geom_type == "Polygon" and p.area > 0.02]
lines_of = lambda g: [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if p.geom_type == "LineString" and p.length > 0.5]
unit = lambda v: np.asarray(v, float) / (np.hypot(*v) or 1)
num = lambda v, d: float(v) if v and str(v).replace(".", "").isdigit() else d


def bend_of(u, v):
    """The angle between two directions, in degrees."""
    return abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))


def lengths(p):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


def along(p, d):
    s = lengths(p)
    return np.array([np.interp(d, s, p[:, 0]), np.interp(d, s, p[:, 1])])


def turn_at(a, b, room):
    """Joins two lines that meet at a corner with a rounded turn that starts and ends so many metres from it."""
    la, lb = lengths(a), lengths(b)
    t = min(room, la[-1] * 0.8, lb[-1] * 0.72)
    p, c, q = along(a, la[-1] - t), a[-1], along(b, t)
    k = np.linspace(0, 1, 15)[:, None]
    arc = (1 - k) ** 2 * p + 2 * k * (1 - k) * c + k ** 2 * q
    return np.vstack([a[la < la[-1] - t - 0.1], arc, b[lb > t + 0.1]])


def even(p, reach=3, step=6.0):
    """Evenly spaced points with the corners rounded a little more, then only as many as it takes to keep the shape."""
    s = lengths(p)
    n = max(2, int(round(s[-1] / step)) + 1)
    q = np.array([along(p, d) for d in np.linspace(0, s[-1], n)])
    r = q.copy()
    for k in range(1, n - 1):
        m = min(reach, k, n - 1 - k)
        r[k] = q[k - m:k + m + 1].mean(0)
    return np.asarray(LineString(r).simplify(0.1).coords)



# ------------------------------------------------------------------ out of the map file
def read(osm):
    """Every aeroway in the file, in the game's metres."""
    pbf, kept = osm / "Singapore.osm.pbf", osm / "aero.json"
    if kept.exists() and kept.stat().st_mtime > pbf.stat().st_mtime:
        return json.loads(kept.read_text(encoding="utf8"))
    import osmium
    from extract import project

    class Reader(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.ways, self.nodes = [], []

        def node(self, n):
            if "aeroway" in n.tags:
                self.nodes.append((n.id, (n.location.lon, n.location.lat), dict(n.tags)))

        def way(self, w):
            if "aeroway" in w.tags:
                p = [(n.lon, n.lat, n.ref) for n in w.nodes if n.location.valid()]
                if len(p) > 1:
                    self.ways.append((w.id, [q[:2] for q in p], [q[2] for q in p], dict(w.tags)))
    r = Reader()
    r.apply_file(str(pbf), locations=True)
    d = dict(ways=[(i, project(p).round(2).tolist(), refs, t) for i, p, refs, t in r.ways], nodes=[(i, *project([p])[0].round(2).tolist(), t) for i, p, t in r.nodes])
    kept.write_text(json.dumps(d, ensure_ascii=False), encoding="utf8")
    return d


class Airport:
    def __init__(self, osm):
        d = read(osm)
        self.ways = [(np.asarray(p, float), refs, t) for _, p, refs, t in d["ways"]]
        self.points = [(x, y, t) for _, x, y, t in d["nodes"]]
        kind = lambda *k: [w for w in self.ways if w[2].get("aeroway") in k and "disused:aeroway" not in w[2] and "construction" not in w[2]]
        self.runways, self.taxi, self.stands = kind("runway"), kind("taxiway", "taxilane"), kind("parking_position")
        self.shapes = [(Polygon(p), t) for p, refs, t in kind("apron") if refs[0] == refs[-1] and len(p) > 3]
        self.terminals = [Polygon(p).buffer(0) for p, refs, t in kind("terminal") if refs[0] == refs[-1] and len(p) > 3 and t.get("building") != "construction"]
        self.arms = [p for p, _, t in self.ways if t.get("aeroway") == "jet_bridge"]
        self.home = lambda p: CHANGI.contains(Point(p[0]))
        self.pave()
        self.lifts()

    # -------------------------------------------------------------- what's paved
    def pave(self):
        wide = lambda w: num(w[2].get("width"), 45) / 2
        line = lambda w: LineString(w[0])
        small = lambda w: 9 if 2500 < w[0][0][0] < 4800 and w[0][0][1] > 4000 else 12.5 if self.home(w[0]) else 11
        clean = lambda g, r: g.buffer(r, join_style="round").buffer(-2 * r).buffer(r)
        self.run = shapely.union_all([line(w).buffer(wide(w), cap_style="flat") for w in self.runways if w[2].get("surface") != "grass"])
        lanes = shapely.union_all([line(w).simplify(0.2).buffer(small(w), quad_segs=3) for w in self.taxi])
        self.lanes = lanes.buffer(7, quad_segs=4).buffer(-7, quad_segs=4).simplify(0.45)  # rounds off the inside of every turn
        leads = shapely.union_all([line(w).buffer(24 if self.home(w[0]) else 12, cap_style="flat") for w in self.stands])
        spots = shapely.union_all([p.buffer(5) for p, _ in self.shapes])
        term = shapely.union_all(self.terminals)
        close = shapely.union_all([spots, leads])
        near = lanes.intersection(close.buffer(30)).buffer(9)                        # the taxiways among the stands are concrete too
        a = shapely.union_all([close, near])
        a = shapely.union_all([a, term]).buffer(24, join_style="mitre").buffer(-24, join_style="mitre").difference(term.buffer(0.3))
        self.apron = shapely.union_all([p for p in rows(a.buffer(-2).buffer(2)) if p.area > 2500]).difference(self.run.buffer(8)).simplify(0.6)
        self.shoulder = shapely.union_all([self.lanes.buffer(7, quad_segs=2), self.run.buffer(7.5, join_style="mitre")]).difference(self.apron).intersection(shapely.union_all(SHOWN)).simplify(0.6)
        self.lanes = self.lanes.difference(self.run)
        self.all = shapely.union_all([self.apron, self.shoulder, self.lanes, self.run])
        self.term = term

    # -------------------------------------------------------------- over the road
    def lifts(self):
        """Taxiways R and S cross Airport Boulevard. The road dips in real life; our ground can't, so here the taxiways rise over it."""
        self.over, top = [], 5.9
        for ref in ("R", "S"):
            bridge = next(w for w in self.taxi if w[2].get("ref") == ref and w[2].get("bridge"))
            a, b = bridge[0][0], bridge[0][-1]
            if a[0] > b[0]:
                a, b = b, a
            d = unit(b - a)
            mid = (a + b) / 2
            # the straight stretch either side of the bridge, from one crossing of taxiways to the next
            on = [q for w in self.taxi for q in w[0] if abs((q - mid) @ np.array([-d[1], d[0]])) < 1.2 and abs((q - mid) @ d) < 480]
            s = np.array([(q - mid) @ d for q in on])
            self.over.append(dict(ref=ref, mid=mid, d=d, back=float(max(s.min(), -400)), fore=float(min(s.max(), 400)), half=float(np.hypot(*(b - a)) / 2), top=top))

    def lift(self, x, y):
        """How high the paving is above the ground at a spot. Nothing, except on the way over the road."""
        for o in self.over:
            q = np.array([x, y]) - o["mid"]
            s, t = q @ o["d"], q @ np.array([-o["d"][1], o["d"][0]])
            if abs(t) > 24 or not o["back"] < s < o["fore"]:
                continue
            end = o["back"] if s < 0 else o["fore"]
            k = min(max((abs(end) - abs(s)) / (abs(end) - 34), 0), 1)
            return o["top"] * k * k * (3 - 2 * k)
        return 0.0

    # -------------------------------------------------------------- level ground
    def level(self, h, x0, y0, c):
        """The island's heights come from a coarse survey, and runways would roll with it. This smooths the ground under the paving.
        Gives how far each spot goes up or down, in metres."""
        ny, nx = h.shape
        keep = np.zeros(h.shape)
        for g in rows(self.all.buffer(260)):
            i0, j0, i1, j1 = (int(v) for v in ((g.bounds[0] - x0) // c, (g.bounds[1] - y0) // c, (g.bounds[2] - x0) // c + 2, (g.bounds[3] - y0) // c + 2))
            gx, gy = np.meshgrid(x0 + np.arange(i0, i1) * c, y0 + np.arange(j0, j1) * c)
            far = shapely.distance(shapely.points(gx, gy), self.all.intersection(g))
            keep[j0:j1, i0:i1] = np.maximum(keep[j0:j1, i0:i1], np.clip(1 - (far - 45) / 170, 0, 1))
        z = was = h.astype(float)
        inside = keep > 0
        for _ in range(700):
            m = z.copy()
            m[1:-1, 1:-1] = (z[:-2, 1:-1] + z[2:, 1:-1] + z[1:-1, :-2] + z[1:-1, 2:]) / 4
            z = np.where(inside, was + (m - was) * keep ** 0.4, was)
        return (z - was).astype(np.float32)

    # -------------------------------------------------------------- stands and gates
    def find_stands(self):
        on = {r for w in self.taxi for r in w[1]}
        gates = [(x, y, t.get("ref", "")) for x, y, t in self.points if t.get("aeroway") == "gate" and t.get("ref") and CHANGI.contains(Point(x, y))]
        shape = STRtree([p for p, _ in self.shapes])
        found = []
        for p, refs, t in self.stands:
            if not self.home(p) or not t.get("ref"):
                continue
            a, b = refs[0] in on, refs[-1] in on
            if not (a or b):
                continue
            if b and not a:
                p, refs = p[::-1], refs[::-1]
            if a and b and self.term.distance(Point(p[0])) < self.term.distance(Point(p[-1])):
                p, refs = p[::-1], refs[::-1]
            d = unit(p[-1] - p[-2]) if np.hypot(*(p[-1] - p[-2])) > 3 else unit(p[-1] - p[max(0, len(p) - 3)])
            long = LineString(p).length
            own = [self.shapes[k][0] for k in shape.query(Point(p[-1] - d * 12), predicate="intersects")]
            wide = 0
            for q in own:
                c = np.asarray(q.exterior.coords) - p[-1]
                v = c @ np.array([-d[1], d[0]])
                wide = max(wide, 2 * min(v.max(), -v.min()))
            if long < 30 or long > 420:
                continue
            found.append(dict(ref=t["ref"], p=p, refs=refs, at=p[-1], d=d, wide=wide, long=long))
        # Lines for big and small planes share a stand: keep the one in the middle.
        found.sort(key=lambda s: (s["ref"][-1] in "LR", -s["wide"], len(s["ref"])))
        kept = []
        for s in found:
            if all(np.hypot(*(s["at"] - q["at"])) > max(26, 0.42 * (s["wide"] + q["wide"])) for q in kept):
                kept.append(s)
        arms = [p for p in self.arms if self.home(p)]
        for s in kept:
            s["kind"] = "Deck" if s["wide"] > 74 else "Wide" if s["wide"] > 56 else "Twin"
            wall = self.term.distance(Point(s["at"]))
            s["gate"] = ""
            near = sorted((np.hypot(x - s["at"][0], y - s["at"][1]), r) for x, y, r in gates)
            if near and near[0][0] < 95 and wall < 70:
                s["gate"] = s["ref"] if any(r == s["ref"] for _, r in near[:6]) else near[0][1]
            s["terminal"] = {"A": 3, "B": 3, "C": 1, "D": 1, "E": 2, "F": 2, "G": 4}.get(s["gate"][:1] if s["gate"] else s["ref"][:1], 0)
            left = np.array([-s["d"][1], s["d"][0]])
            door = s["at"] + left * 4                                                # near the front left door
            best = None
            for p in arms:
                ends = sorted((p[0], p[-1]), key=lambda q: self.term.distance(Point(q)))
                hub, tip = ends[0], ends[1]
                far = np.hypot(*(tip - door))
                if self.term.distance(Point(hub)) < 12 and far < 34 and (tip - s["at"]) @ left > -6 and (best is None or far < best[0]):
                    best = (far, hub, p)
            if best is None and s["gate"] and wall < 60:                              # not on the map: from the nearest wall
                wallp = self.term.boundary.interpolate(self.term.boundary.project(Point(door + left * 14)))
                best = (0, np.array(wallp.coords[0]), None)
            s["hub"] = best[1] if best else None
        return kept

    # -------------------------------------------------------------- the way from here to there
    def network(self):
        """The taxiways as a graph you can drive: nodes are OpenStreetMap's own, so a stand joins its taxiway where it really does."""
        self.xy, self.near = {}, defaultdict(set)
        self.strip = {}                                                               # nodes on a runway, and how far along
        for p, refs, _ in self.taxi:
            if self.home(p):
                for a, b, r, q in zip(p[:-1], p[1:], refs[:-1], refs[1:]):
                    self.xy[r], self.xy[q] = a, b
                    self.near[r].add(q)
                    self.near[q].add(r)
        self.main = {}
        for p, refs, t in self.runways:
            if t.get("ref") not in CIVIL:
                continue
            if p[0][1] > p[-1][1]:
                p, refs = p[::-1], refs[::-1]                                       # from the south, the way they land
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
            self.main[t["ref"]] = dict(p=p, s=s, refs=refs, d=unit(p[-1] - p[0]), wide=num(t.get("width"), 60))
            for r, q, v in zip(refs, p, s):
                self.xy[r] = q
                self.strip[r] = (t["ref"], v)
            for a, b in zip(refs[:-1], refs[1:]):
                self.near[a].add(b)
                self.near[b].add(a)

    def way(self, start, done, bar=()):
        """The cheapest drive with no sharp corners. start: [(node before, node, cost)]. done says when we're there."""
        heap, came = [(c, k, a, b, None) for k, (a, b, c) in enumerate(start)], {}
        heapq.heapify(heap)
        tick = len(heap)
        while heap:
            cost, _, a, b, last = heapq.heappop(heap)
            if (a, b) in came:
                continue
            came[(a, b)] = last
            if done(a, b):
                out, k = [], (a, b)
                while k:
                    out.append(k[1])
                    k, first = came[k], k[0]
                return [first] + out[::-1], cost
            u = self.xy[b] - self.xy[a]
            for c in self.near[b]:
                if c == a or (b, c) in came or (b, c) in bar:
                    continue
                v = self.xy[c] - self.xy[b]
                far, bend = float(np.hypot(*v)), bend_of(u, v)
                if far < 0.05 or bend > 62:
                    continue
                strip = b in self.strip and c in self.strip and self.strip[b][0] == self.strip[c][0]
                tick += 1
                heapq.heappush(heap, (cost + far * (1.4 if strip else 1) + (bend / 14) ** 2 * 6, tick, b, c, (a, b)))
        return None, 1e18

    def routes(self, stands, plan):
        """For each flight: the way in from its runway, how it's pushed back from its stand, and the way out again.
        All three are for the nose wheel, or the main wheels while it's being pushed."""
        self.network()
        out = []
        for ref, land, leave in plan:
            s = next(q for q in stands if q["ref"] == ref)
            for r, q in zip(s["refs"], s["p"]):
                self.xy[r] = q
            on = [i for i, r in enumerate(s["refs"][:-1]) if self.near.get(r)]
            lead = s["refs"][max(on, default=0):]                                      # from the last place where the stand's line is still on a taxiway
            J, inn = lead[0], self.xy[lead[1]] - self.xy[lead[0]]
            room = 46 if s["kind"] != "Twin" else 34
            # in: slow down along the runway, and turn off once it's slow enough
            R = self.main[land]
            start = [(a, b, (v - 1250) * 0.35) for a, b, v in zip(R["refs"][:-1], R["refs"][1:], R["s"]) if 1250 < v < 3300]
            way, _ = self.way(start, lambda a, b: b == J and bend_of(self.xy[b] - self.xy[a], inn) < 118, {(b, a) for a, b in zip(R["refs"][:-1], R["refs"][1:])})
            # out: pushed back on to the taxiway, then away, whichever way round is shorter
            L = self.main[leave]
            low = {r: v for r, v in zip(L["refs"], L["s"])}
            off, _ = self.way([(J, n, 0) for n in self.near[J] if n not in lead], lambda a, b: a in low and b in low and low[b] > low[a] and low[a] < 620, {(b, a) for a, b in zip(L["refs"][:-1], L["refs"][1:])})
            if way is None or off is None:
                print("  no way", "in to" if way is None else "out from", ref, "for", land if way is None else leave)
                continue
            P = lambda refs: np.array([self.xy[r] for r in refs])
            into = turn_at(P(way), P(lead), room)
            d = along(P(off), 25) - self.xy[J]
            d = unit(d)
            back = next((v for v in (95, 85, 75, 65, 55) if self.all.contains(Point(self.xy[J] - d * v))), 50)
            push = turn_at(P(lead)[::-1], np.array([self.xy[J], self.xy[J] - d * back]), room)
            away = np.vstack([[self.xy[J] - d * back], P(off)])
            out.append(dict(ref=ref, land=land, leave=leave, into=even(into), push=even(push, 0), away=even(away)))
        return out

    # -------------------------------------------------------------- paint
    def paint(self, stands):
        """Lines and numbers, as thin polygons: (which colour, polygon)."""
        out = []
        add = lambda k, g: out.extend((k, p) for p in rows(g))
        stripe = lambda p, w: LineString(p).buffer(w / 2, cap_style="flat", join_style="mitre")
        glyphs = {"0": [[(-1, 0), (1, 0), (1, 3), (-1, 3), (-1, 0)]], "2": [[(-1, 3), (1, 3), (1, 1.5), (-1, 1.5), (-1, 0), (1, 0)]], "3": [[(-1, 3), (1, 3), (1, 0), (-1, 0)], [(-0.4, 1.5), (1, 1.5)]], "1": [[(0, 0), (0, 3)]], "8": [[(-1, 0), (1, 0), (1, 3), (-1, 3), (-1, 0)], [(-1, 1.5), (1, 1.5)]],
                  "6": [[(1, 3), (-1, 3), (-1, 0), (1, 0), (1, 1.5), (-1, 1.5)]], "4": [[(-1, 3), (-1, 1.3), (1, 1.3)], [(0.6, 3), (0.6, 0)]], "5": [[(1, 3), (-1, 3), (-1, 1.5), (1, 1.5), (1, 0), (-1, 0)]],
                  "L": [[(-1, 3), (-1, 0), (1, 0)]], "R": [[(-1, 0), (-1, 3), (1, 3), (1, 1.5), (-1, 1.5)], [(0, 1.5), (1, 0)]], "C": [[(1, 3), (-1, 3), (-1, 0), (1, 0)]]}
        for p, _, t in self.runways:
            if t.get("surface") == "grass" or "ref" not in t:
                continue
            w, a, b = num(t.get("width"), 45), p[0], p[-1]
            south, north = (a, b) if a[1] < b[1] else (b, a)
            d, long = unit(north - south), float(np.hypot(*(north - south)))
            n = np.array([-d[1], d[0]])
            names = t["ref"].split("/")
            low = min(names, key=lambda q: int("".join(c for c in q if c.isdigit()) or 0))
            high = names[1 - names.index(low)] if len(names) > 1 else ""
            at = lambda s, o: south + d * s + n * o
            bar = lambda s0, s1, o, wide: Polygon([at(s0, o - wide / 2), at(s1, o - wide / 2), at(s1, o + wide / 2), at(s0, o + wide / 2)])
            edge = w / 2 - 1.6
            for o in (-edge, edge):
                add(WHITE, bar(0, long, o, 0.9))
            for s in np.arange(110, long - 140, 60):
                add(WHITE, bar(s, s + 34, 0, 0.9))
            for end, name in ((0, low), (1, high)):
                S = (lambda s: s) if not end else (lambda s: long - s)
                B = lambda s0, s1, o, wide: bar(*sorted((S(s0), S(s1))), o, wide)
                count = 8 if w > 50 else 6 if w > 40 else 4
                for k in range(count):
                    for m in (-1, 1):
                        add(WHITE, B(6, 36, m * (2.4 + k * (edge - 3.2) / count), 1.8))
                if long > 2000 and w > 40:
                    for m in (-1, 1):
                        add(WHITE, B(400, 460, m * 14, 8))
                        for s, c in ((150, 3), (300, 3), (600, 2), (750, 1), (900, 1)):
                            for k in range(c):
                                add(WHITE, B(s, s + 22.5, m * (11 + 3.2 * k), 1.8))
                digits, letter = "".join(c for c in name if c.isdigit()), "".join(c for c in name if c.isalpha())
                m, big = -1 if end else 1, 1 if w > 40 else 0.6
                put = lambda g, s0, o0, k: [LineString([at(S(s0 + y * 4.6 * k), m * (o0 - x * 2.6 * k)) for x, y in q]).buffer(0.95 * k, cap_style="square", join_style="mitre") for q in glyphs.get(g, [])]
                for i, g in enumerate(digits):
                    for q in put(g, 66 if letter else 50, 4.6 * big - i * 9.2 * big, big):
                        add(WHITE, q)
                for g in letter:
                    for q in put(g, 46, 0, big):
                        add(WHITE, q)
        for ln in lines_of(shapely.line_merge(shapely.union_all([LineString(p) for p, _, _ in self.taxi]))):
            add(YELLOW, stripe(ln.simplify(0.25), 0.42).difference(self.run.buffer(-1)).intersection(shapely.union_all(SHOWN)))
        for s in stands:
            add(YELLOW, stripe(s["p"], 0.42))
            side = np.array([-s["d"][1], s["d"][0]])
            add(YELLOW, stripe([s["at"] - side * 3, s["at"] + side * 3], 0.5))
        for p, _ in self.shapes:
            if p.within(self.apron.buffer(12)) and p.intersects(SHOWN[0]):
                add(RED, p.simplify(0.4).exterior.buffer(0.22, cap_style="flat", join_style="mitre"))
        # where planes wait before a runway: two solid lines and two broken ones
        lines = [LineString(p) for p, _, _ in self.taxi]
        tree = STRtree(lines)
        self.holds = []
        for x, y, t in self.points:
            if t.get("aeroway") != "holding_position" or self.run.distance(Point(x, y)) > 140 or not SHOWN[0].contains(Point(x, y)):
                continue
            ln = lines[int(tree.nearest(Point(x, y)))]
            if ln.distance(Point(x, y)) > 3:
                continue
            s = ln.project(Point(x, y))
            a, b = ln.interpolate(max(0, s - 2)), ln.interpolate(min(ln.length, s + 2))
            d = unit((b.x - a.x, b.y - a.y))
            o = np.array([x, y])
            q = self.run.boundary.interpolate(self.run.boundary.project(Point(x, y)))
            if (np.array([q.x, q.y]) - o) @ d < 0:
                d = -d                                                              # towards the runway
            n = np.array([-d[1], d[0]])
            self.holds.append((x, y, math.atan2(d[1], d[0])))
            add(BLACK, stripe([o - n * 12.4 - d * 0.2, o + n * 12.4 - d * 0.2], 2.9))
            for k in (0, 1):
                add(YELLOW, stripe([o - n * 12 - d * (1.3 - k * 0.65), o + n * 12 - d * (1.3 - k * 0.65)], 0.3))
                for u in np.arange(-12, 12, 3.6):
                    c = o + n * u + d * (0.15 + k * 0.65)
                    add(YELLOW, stripe([c, c + n * 2.2], 0.3))
        return out

    # -------------------------------------------------------------- lights
    def lights(self):
        """Every lamp set in the ground: x, y and which kind. 0 white, 1 green, 2 red, 3 blue, 4 amber, 5 bright white (the approach)."""
        out = []
        for p, _, t in self.runways:
            if not self.home(p) or t.get("ref") not in (*CIVIL, "02R/20L"):
                continue
            south, north = (p[0], p[-1]) if p[0][1] < p[-1][1] else (p[-1], p[0])
            d, long, w = unit(north - south), float(np.hypot(*(north - south))), num(t.get("width"), 60)
            n = np.array([-d[1], d[0]])
            put = lambda s, o, k: out.append((*(south + d * s + n * o), k))
            for s in np.arange(0, long + 1, 60):
                for o in (-w / 2 - 1.5, w / 2 + 1.5):
                    put(s, o, 4 if s > long - 600 else 0)
            for s in np.arange(30, long, 30):
                put(s, 0, 2 if s > long - 300 or (s > long - 900 and int(s / 30) % 2) else 0)
            for o in np.arange(-w / 2, w / 2 + 1, 3):
                put(-2, o, 1)
            for o in np.arange(-w / 2, w / 2 + 1, 6):
                put(long + 2, o, 2)
            for s in np.arange(60, 900, 30):
                for m in (-1, 1):
                    for k in range(3):
                        put(s, m * (9 + 1.5 * k), 0)
            for s in np.arange(30, 900, 30):                                          # the lights that lead in, before the runway begins
                for k in ((-2, -1, 0, 1, 2) if s != 300 else range(-9, 10)):
                    put(-s, k * 1.4, 5)
                if s <= 270:
                    for m in (-1, 1):
                        for k in range(3):
                            put(-s, m * (9 + 1.5 * k), 2)
        seen = set()
        for p, _, t in self.taxi:
            if not self.home(p) or p[0][0] > 19000 or self.run.contains(Point(p.mean(0))):
                continue
            ln = LineString(p)
            for s in np.arange(8, ln.length, 22):
                q = ln.interpolate(s)
                k = (round(q.x / 9), round(q.y / 9))
                if k not in seen:
                    seen.add(k)
                    out.append((q.x, q.y, 1))
        rim = self.lanes.difference(self.apron.buffer(3)).intersection(box(15000, -6500, 19000, 3200))
        for g in rows(rim):
            for ring in (g.exterior, *g.interiors):
                for s in np.arange(0, ring.length, 48):
                    q = ring.interpolate(s)
                    if self.run.distance(q) > 12:
                        out.append((q.x, q.y, 3))
        return out


# ------------------------------------------------------------------ on to the folds of the ground
def folded(layers):
    """Cuts polygons along the triangles of the ground (50 m squares, split from south-west to north-east) and into triangles.
    Gives, for each 1 km square, the corners and triangles of each layer."""
    cells = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for kind, polys in layers.items():
        polys = [q for p in polys for q in rows(p)]
        tris, owner = [], []
        for p in polys:
            x0, y0, x1, y1 = p.bounds
            for i in range(math.floor((x0 - X0) / FOLD), math.floor((x1 - X0) / FOLD) + 1):
                for j in range(math.floor((y0 - Y0) / FOLD), math.floor((y1 - Y0) / FOLD) + 1):
                    a, b = X0 + i * FOLD, Y0 + j * FOLD
                    tris += [((a, b), (a + FOLD, b), (a + FOLD, b + FOLD)), ((a, b), (a + FOLD, b + FOLD), (a, b + FOLD))]
                    owner += [p, p]
        if not tris:
            continue
        T, P = shapely.polygons(np.array(tris, float)), np.array(owner, dtype=object)
        shapely.prepare(np.unique(np.array(polys, dtype=object)) if False else P)
        hit = shapely.intersects(P, T)
        T, P = T[hit], P[hit]
        got = shapely.intersection(P, T)
        for g in got:
            for q in rows(g):
                q = shapely.geometry.polygon.orient(q)
                c = q.centroid
                k = (math.floor((c.x - X0) / CELL), math.floor((c.y - Y0) / CELL))
                rings = [np.asarray(q.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in q.interiors]
                v = np.vstack(rings)
                f = earcut.triangulate_float64(v, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3)
                if not len(f):
                    continue
                V, F = cells[k][kind]
                n = sum(len(x) for x in V)
                V.append(v)
                F.append(f + n)
    return {k: {kind: (np.vstack(V), np.vstack(F)) for kind, (V, F) in v.items()} for k, v in cells.items()}


def pack(cells, port):
    """air.z: for each square, its corner, then each layer: kind, corners (x, y in 1/20 m, height above the ground in cm) and triangles."""
    out, n = [], 0
    for (i, j), v in sorted(cells.items()):
        body = []
        for kind, (V, F) in sorted(v.items()):
            q = np.round((V - (X0 + i * CELL, Y0 + j * CELL)) * 20).astype(int)
            u, back = np.unique(q, axis=0, return_inverse=True)
            F = back.reshape(-1)[F]
            F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
            up = np.array([round(port.lift(X0 + i * CELL + a / 20, Y0 + j * CELL + b / 20) * 100) for a, b in u]) if port.over else np.zeros(len(u))
            assert len(u) < 65536, "too many corners"
            # Neighbours close together pack better.
            order = np.lexsort((u[:, 0], u[:, 1] // 200))
            new = np.empty(len(u), int)
            new[order] = np.arange(len(u))
            u, up, F = u[order], up[order], new[F]
            d = np.diff(u, axis=0, prepend=0).astype("<i2")
            body.append(struct.pack("<BHI", kind, len(u), len(F) * 3) + d[:, 0].tobytes() + d[:, 1].tobytes() + up.astype("<i2").tobytes() + np.diff(F.reshape(-1), prepend=0).astype("<i2").tobytes())
            n += len(F)
        out.append(struct.pack("<hhB", i, j, len(body)) + b"".join(body))
    return zlib.compress(struct.pack("<H", len(out)) + b"".join(out), 9), n


# Which flights come and go, in the order they land: stand, the runway they land on, and the one they leave from. The others stay parked.
# A few change sides, so that planes cross over Airport Boulevard.
WANT = [("B", "02L/20R", "02L/20R"), ("E", "02C/20C", "02C/20C"), ("C", "02L/20R", "02L/20R"), ("F", "02C/20C", "02L/20R"), ("A", "02L/20R", "02L/20R"), ("G", "02C/20C", "02C/20C"), ("D", "02C/20C", "02C/20C"), ("B", "02L/20R", "02C/20C"),
        ("F", "02C/20C", "02C/20C"), ("A", "02L/20R", "02C/20C"), ("G", "02C/20C", "02L/20R"), ("C", "02L/20R", "02L/20R"), ("E", "02C/20C", "02C/20C"), ("B", "02L/20R", "02L/20R"), ("D", "02C/20C", "02C/20C"), ("A", "02L/20R", "02L/20R"), ("G", "02C/20C", "02C/20C"), ("C", "02L/20R", "02L/20R")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--osm", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    ap.add_argument("--plot", type=Path)
    a = ap.parse_args()
    port = Airport(a.osm)
    stands = port.find_stands()
    print(len(stands), "stands:", {k: sum(s["kind"] == k for s in stands) for k in SPAN}, sum(s["hub"] is not None for s in stands), "with a jet bridge")

    # a stand for each flight: at a gate, and spread along the piers
    taken, plan = set(), []
    for letter, land, leave in WANT:
        ok = [s for s in stands if s["gate"].startswith(letter) and s["hub"] is not None and s["ref"] not in taken]
        if not ok:
            print("  no gate left at", letter)
            continue
        mine = [np.array(s["at"]) for s in stands if s["ref"] in taken]
        s = max(ok, key=lambda s: min([np.hypot(*(s["at"] - q)) for q in mine], default=0) - (0 if s["kind"] != "Twin" else 25))
        taken.add(s["ref"])
        plan.append((s["ref"], land, leave))
    ways = port.routes(stands, plan)
    print(len(ways), "flights have a way in and out")

    paint = port.paint(stands)
    layers = {APRON: rows(port.apron), SHOULDER: rows(port.shoulder), TAXI: rows(port.lanes.difference(port.apron)), RUNWAY: rows(port.run)}
    for k in (WHITE, YELLOW, RED, BLACK):
        layers[k] = [p for q, p in paint if q == k]
    cells = folded(layers)
    body, tris = pack(cells, port)
    print("triangles:", {n: sum(len(v[k][1]) for v in cells.values() if k in v) for k, n in enumerate("apron shoulder taxi runway white yellow red black".split())})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "air.z").write_bytes(body)
    lamps = port.lights()

    r1 = lambda v: [round(float(x), 1) for x in v]
    flat = lambda p: [int(round(v)) for v in np.diff(np.round(np.asarray(p) * 10).astype(int), axis=0, prepend=0).reshape(-1)]
    runways = []
    for p, _, t in port.runways:
        if "ref" not in t or t.get("surface") == "grass":
            continue
        south, north = (p[0], p[-1]) if p[0][1] < p[-1][1] else (p[-1], p[0])
        runways.append(dict(id=t["ref"], a=r1(south), b=r1(north), w=num(t.get("width"), 45), home=bool(port.home(p)), use=t["ref"] in CIVIL))
    data = dict(
        runways=runways,
        stands=[dict(n=s["ref"], x=round(float(s["at"][0]), 1), y=round(float(s["at"][1]), 1), a=round(math.atan2(s["d"][1], s["d"][0]), 4), k=s["kind"], w=round(s["wide"]), **({"g": s["gate"]} if s["gate"] else {}), **({"t": s["terminal"]} if s["terminal"] else {}), **({"hub": r1(s["hub"])} if s["hub"] is not None else {})) for s in stands],
        flights=[dict(stand=f["ref"], land=f["land"], leave=f["leave"], into=flat(f["into"]), push=flat(f["push"]), away=flat(f["away"])) for f in ways],
        over=[dict(x=round(float(o["mid"][0]), 1), y=round(float(o["mid"][1]), 1), dx=round(float(o["d"][0]), 5), dy=round(float(o["d"][1]), 5), back=round(o["back"], 1), fore=round(o["fore"], 1), half=round(o["half"], 1), top=o["top"]) for o in port.over],
        lamps=flat([(x, y) for x, y, _ in sorted(lamps, key=lambda q: (q[2], round(q[1] / 100), q[0]))]), kinds=[sum(k == q[2] for q in lamps) for k in range(6)],
    )
    (OUT / "air.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    lead_in = [LineString([q, q + unit(q - o) * 1000]).buffer(70, cap_style="flat") for p, _, t in port.runways if t.get("ref") in CIVIL for q, o in ((p[0], p[-1]), (p[-1], p[0]))]
    clear = shapely.union_all([shapely.union_all([port.run, port.lanes]).buffer(130), port.apron.buffer(30), *lead_in])
    from drive_routes import Map
    m = Map(ROOT / "Content" / "World")
    rise = port.level(m.h * 0.05, m.x0, m.y0, m.c)
    for r in runways:
        q = np.linspace(r["a"], r["b"], 60)
        z = np.array([m.ground(*p) for p in q])
        i, j = ((q - (m.x0, m.y0)) / m.c).T.round().astype(int)
        print(f"  {r['id']}: the ground rose and fell {z.max() - z.min():.1f} m, now {np.ptp(z + rise[j, i]):.1f} m")
    pickle.dump(dict(apron=port.apron, shoulder=port.shoulder, taxi=port.lanes, run=port.run, all=port.all, clear=clear, term=port.term, arms=port.arms, rise=rise, grid=(m.x0, m.y0, m.c)), open(a.osm / "air.pkl", "wb"))
    print(f"{tris} triangles in {len(cells)} squares, {len(lamps)} lamps, air.z {len(body) / 1024:.0f} KB, air.json {(OUT / 'air.json').stat().st_size / 1024:.0f} KB")
    if a.plot:
        plot(port, stands, ways, a.plot)


def plot(port, stands, ways, folder):
    from PIL import Image, ImageDraw
    folder.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1, s = 15600, -5200, 18900, 2300, 0.32
    im = Image.new("RGB", (int((x1 - x0) * s), int((y1 - y0) * s)), "#a8c288")
    P = lambda c: [((x - x0) * s, (y1 - y) * s) for x, y in np.asarray(c)[:, :2]]
    for shape, col in ((port.shoulder, "#75757a"), (port.apron, "#c6c2b8"), (port.lanes, "#55565c"), (port.run, "#3a3b40"), (port.term, "#8fa6bb")):
        m = Image.new("L", im.size, 0)
        g = ImageDraw.Draw(m)
        for p in rows(shape):
            g.polygon(P(p.exterior.coords), fill=255)
            for h in p.interiors:
                g.polygon(P(h.coords), fill=0)
        im.paste(Image.new("RGB", im.size, col), mask=m)
    g = ImageDraw.Draw(im)
    for s_ in stands:
        half = SPAN[s_["kind"]] / 2
        c, d = s_["at"], s_["d"]
        n = np.array([-d[1], d[0]])
        long = dict(Twin=38, Wide=67, Deck=73)[s_["kind"]]
        g.line(P([c, c - d * long]), fill="#ffffff", width=2)
        g.line(P([c - d * long * 0.45 - n * half, c - d * long * 0.45 + n * half]), fill="#ffffff", width=2)
        if s_["hub"] is not None:
            g.line(P([s_["hub"], c + n * 4]), fill="#2040ff", width=2)
    for k, w in enumerate(ways):
        col = ["#ff3030", "#ff9500", "#ffe000", "#30ff60", "#30e0ff", "#4060ff", "#c040ff", "#ff40b0"][k % 8]
        g.line(P(w["into"]), fill=col, width=3)
        g.line(P(w["push"]), fill="#ffffff", width=2)
        g.line(P(w["away"]), fill=col, width=1)
        g.text(P([w["into"][-1]])[0], w["ref"], fill="#000000")
    im.save(folder / "airfield.png")
    print("drew", folder / "airfield.png")


if __name__ == "__main__":
    main()
