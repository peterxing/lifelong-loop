#!/usr/bin/env python3
"""Drives all ten bus routes without starting the game, and says where a building is in the way.

    py tools\\osm\\drive_routes.py            the ten routes in Content\\Data\\stops.json
    py tools\\osm\\drive_routes.py --roads    every road on the island as well

It reads the same files as the game and copies its route finding, steering and bumping
(ULLWorld::RouteBetween, ALLBus::Step), so a route that arrives here arrives there.
Traffic and red lights are left out.
"""
import argparse
import heapq
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / "Content" / "World"
KINDS = ["generic", "hdb", "condo", "house", "shophouse", "office", "mall", "industrial", "school", "public", "carpark", "shop_block", "station", "site", "tank", "row"]
CELL = 60.0
FRONT, REAR, DOOR = 2.9, -3.1, 4.6


class Map:
    def __init__(self, folder=WORLD):
        b = (folder / "terrain.bin").read_bytes()
        self.nx, self.ny, self.x0, self.y0, self.c = struct.unpack_from("<iifff", b, 4)
        self.h = np.frombuffer(b, "<i2", self.nx * self.ny, 24).reshape(self.ny, self.nx)
        b = (folder / "roads.bin").read_bytes()
        nn, ne, np_, blob = struct.unpack_from("<iiii", b, 4)
        at = 20
        self.nodes = np.frombuffer(b, "<f4", nn * 3, at).reshape(-1, 3).astype(float)
        at += nn * 12
        self.pts = np.frombuffer(b, "<f4", np_ * 3, at).reshape(-1, 3).astype(float)
        at += np_ * 12
        self.edges = [struct.unpack_from("<iiiiffBBBBi", b, at + k * 32) for k in range(ne)]
        self.names = b[at + ne * 32:at + ne * 32 + blob].decode("utf8").split("\n")
        self.at_node = defaultdict(list)
        self.road_grid = defaultdict(list)
        for k, e in enumerate(self.edges):
            self.at_node[e[0]].append(k)
            if e[1] != e[0]:
                self.at_node[e[1]].append(k)
            for s in range(e[3] - 1):
                p, q = self.pts[e[2] + s], self.pts[e[2] + s + 1]
                for x in range(math.floor(min(p[0], q[0]) / 100), math.floor(max(p[0], q[0]) / 100) + 1):
                    for y in range(math.floor(min(p[1], q[1]) / 100), math.floor(max(p[1], q[1]) / 100) + 1):
                        self.road_grid[x, y].append((k, s))
        b = (folder / "blocks.bin").read_bytes()
        n, at = struct.unpack_from("<i", b, 4)[0], 8
        self.blocks, self.block_grid = [], defaultdict(list)
        for k in range(n):
            x, y, h, g, kind, num = struct.unpack_from("<ffffBB", b, at)
            at += 18
            c = np.frombuffer(b, "<u2", num * 2, at).reshape(-1, 2) * 0.1 + (x, y)
            at += num * 4
            self.blocks.append((c, h, g, kind))
            for gx in range(math.floor(c[:, 0].min() / CELL), math.floor(c[:, 0].max() / CELL) + 1):
                for gy in range(math.floor(c[:, 1].min() / CELL), math.floor(c[:, 1].max() / CELL) + 1):
                    self.block_grid[gx, gy].append(k)
        self.stops = {s["c"]: s for s in json.load(open(folder / "stops.json", encoding="utf8"))}

    def ground(self, x, y):
        fx, fy = min(max((x - self.x0) / self.c, 0), self.nx - 1.001), min(max((y - self.y0) / self.c, 0), self.ny - 1.001)
        i, j = int(fx), int(fy)
        u, v = fx - i, fy - j
        a, b, c, d = (float(self.h[j + q, i + p]) for q, p in ((0, 0), (0, 1), (1, 0), (1, 1)))
        return 0.05 * (a + (b - a) * u + (d - b) * v if u >= v else a + (d - c) * u + (c - a) * v)

    def nearest_road(self, p, rank, far):
        best = (far, None)
        r = math.ceil(far / 100)
        cx, cy = math.floor(p[0] / 100), math.floor(p[1] / 100)
        for x in range(cx - r, cx + r + 1):
            for y in range(cy - r, cy + r + 1):
                for k, s in self.road_grid.get((x, y), ()):
                    e = self.edges[k]
                    if e[7] < rank:
                        continue
                    a, b = self.pts[e[2] + s], self.pts[e[2] + s + 1]
                    d, t = seg(p, a, b)
                    if d < best[0]:
                        along = sum(math.dist(self.pts[e[2] + q][:2], self.pts[e[2] + q + 1][:2]) for q in range(s))
                        best = (d, (k, along + t * math.dist(a[:2], b[:2]), unit(b[:2] - a[:2]), a[2] + (b[2] - a[2]) * t))
        return best

    def surface(self, x, y, near):
        g = self.ground(x, y)
        best, gap = g, abs(near - g)
        for k, s in self.road_grid.get((math.floor(x / 100), math.floor(y / 100)), ()):
            e = self.edges[k]
            a, b = self.pts[e[2] + s], self.pts[e[2] + s + 1]
            if max(a[2], b[2]) < 0.05:
                continue
            d, t = seg((x, y), a, b)
            z = g + a[2] + (b[2] - a[2]) * t
            if d < e[5] / 2 + 0.6 and abs(z - near) < gap:
                best, gap = z, abs(z - near)
        return best

    def on_edge(self, k, along, side):
        e = self.edges[k]
        s = min(max(along, 0), e[4])
        for q in range(e[3] - 1):
            a, b = self.pts[e[2] + q], self.pts[e[2] + q + 1]
            ln = math.dist(a[:2], b[:2])
            if s <= ln or q + 2 == e[3]:
                d = unit(b[:2] - a[:2])
                return a[:2] + (b[:2] - a[:2]) * (min(s / ln, 1) if ln > 0.001 else 0) + np.array((-d[1], d[0])) * side
            s -= ln

    def lane_side(self, k, forward):
        e = self.edges[k]
        margin = 0.45 if e[7] >= 5 else 0.15
        if e[8] & 1:
            return e[5] / 2 - margin - (e[5] - 2 * margin) / e[6] * 0.5
        half = max(1, e[6] // 2)
        s = e[5] / 2 - margin - (e[5] / 2 - margin) / half * 0.5
        return s if forward else -s

    def route(self, a, b):
        """The road pieces and the points along the left-hand lane from one stop to another."""
        _, ha = self.nearest_road((a["x"], a["y"]), 3, 40)
        _, hb = self.nearest_road((b["x"], b["y"]), 3, 40)
        if not ha or not hb:
            return None, None
        E = self.edges
        fa = bool(E[ha[0]][8] & 1) or ha[2] @ (a["dx"], a["dy"]) >= 0
        fb = bool(E[hb[0]][8] & 1) or hb[2] @ (b["dx"], b["dy"]) >= 0
        start, goal = E[ha[0]][1 if fa else 0], E[hb[0]][0 if fb else 1]
        gx, gy = self.nodes[goal][:2]

        def guess(n):
            return math.hypot(self.nodes[n][0] - gx, self.nodes[n][1] - gy) * 0.8
        cost, came, heap = {start: 0.0}, {}, [(guess(start), start, ha[0])]
        while heap:
            c, n, via = heapq.heappop(heap)
            if n == goal:
                break
            base = cost[n]
            if c > base + guess(n) + 0.01:
                continue
            v = E[via]
            pa, pb = (v[2] + v[3] - 2, v[2] + v[3] - 1) if v[1] == n else (v[2] + 1, v[2])
            into = unit(self.pts[pb][:2] - self.pts[pa][:2])
            for k in self.at_node[n]:
                e = E[k]
                fwd = e[0] == n
                if (not fwd and e[8] & 1) or k == via or e[8] & 4:
                    continue
                qa, qb = (e[2], e[2] + 1) if fwd else (e[2] + e[3] - 1, e[2] + e[3] - 2)
                turn = into @ unit(self.pts[qb][:2] - self.pts[qa][:2])
                if turn < -0.75:
                    continue
                slow = 0.8 if e[7] >= 5 else 1.0 if e[7] >= 4 else 1.35 if e[7] >= 3 else 3.2
                nc = base + e[4] * slow + (45 if turn < 0.5 else 14 if turn < 0.85 else 0)
                m = e[1] if fwd else e[0]
                if nc < cost.get(m, 1e18):
                    cost[m], came[m] = nc, (k, n)
                    heapq.heappush(heap, (nc + guess(m), m, k))
        else:
            return None, None
        chain, n = [], goal
        while n != start:
            k, m = came[n]
            chain.insert(0, (k, E[k][1] == n and E[k][0] == m))
            n = m
        out = []

        def lay(k, fwd, s0, s1):
            side = self.lane_side(k, fwd)
            steps = max(1, math.ceil(abs(s1 - s0) / 4))
            for q in range(steps + 1):
                p = self.on_edge(k, s0 + (s1 - s0) * q / steps, side)
                if not out or math.dist(out[-1], p) > 1:
                    out.append(p)
        lay(ha[0], fa, ha[1], E[ha[0]][4] if fa else 0)
        for k, fwd in chain:
            ln = E[k][4]
            trim = min(6, ln * 0.3)
            lay(k, fwd, trim if fwd else ln - trim, ln - trim if fwd else trim)
        lay(hb[0], fb, 0 if fb else E[hb[0]][4], hb[1])
        for _ in range(5):
            for i in range(1, len(out) - 1):
                out[i] = out[i] * 0.5 + (out[i - 1] + out[i + 1]) * 0.25
        return [(ha[0], fa)] + chain + [(hb[0], fb)], np.array(out)

    def push_out(self, p, r, z):
        """Moves a circle out of any building it touches. Returns the new place and the buildings."""
        hit = []
        for _ in range(2):
            for gx in range(math.floor((p[0] - r) / CELL), math.floor((p[0] + r) / CELL) + 1):
                for gy in range(math.floor((p[1] - r) / CELL), math.floor((p[1] + r) / CELL) + 1):
                    for k in self.block_grid.get((gx, gy), ()):
                        c, h, g, _k = self.blocks[k]
                        if z > g + h or (p < c.min(0) - r).any() or (p > c.max(0) + r).any():
                            continue
                        inside, d, close = where(p, c)
                        if inside or d < r:
                            n = (p - close) * (-1 if inside else 1)
                            ln = math.hypot(*n)
                            n = n / ln if ln > 1e-6 else unit(p - (c.min(0) + c.max(0)) / 2)
                            p = close + n * (r + 0.01)
                            hit.append(k)
        return p, hit


def unit(v):
    n = math.hypot(v[0], v[1])
    return np.array((v[0] / n, v[1] / n)) if n > 1e-9 else np.zeros(2)


def seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = dx * dx + dy * dy
    t = min(max(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ln, 0), 1) if ln > 1e-9 else 0
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t), t


def where(p, c):
    a, b = c, np.roll(c, 1, 0)
    cross = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]
    d = b - a
    t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    q = a + d * t[:, None]
    far = np.hypot(*(p - q).T)
    k = int(far.argmin())
    return bool((cross & (p[0] < x)).sum() % 2), float(far[k]), q[k]


def drive(m, way, stop, limit=1500):
    """ALLBus::Step with steering help, and the robot's right foot. Returns arrived, seconds, touches."""
    P = np.array((stop["x"], stop["y"]))
    sd = unit((stop["dx"], stop["dy"]))
    pos, head = way[0].copy(), math.atan2(*(way[min(3, len(way) - 1)] - way[0])[::-1])
    speed = wheel = t = 0.0
    near, dt, still = 0, 1 / 60, 0.0
    height, touch, worst = m.ground(*pos), {}, 0.0
    tail = np.concatenate([np.cumsum(np.hypot(*np.diff(way, axis=0).T)[::-1])[::-1], [0]])
    while t < limit:
        t += dt
        f = np.array((math.cos(head), math.sin(head)))
        mid = pos + f * REAR
        while near + 1 < len(way) - 1 and ((way[near + 1] - mid) ** 2).sum() <= ((way[near] - mid) ** 2).sum():
            near += 1
        rd = unit(way[min(near + 1, len(way) - 1)] - way[max(0, near - 1)])
        worst = max(worst, abs((mid - way[near]) @ (-rd[1], rd[0])))
        look, s, i = 6.5 + abs(speed) * 0.85, 0.0, near
        while i + 1 < len(way) and s < look:
            s += math.dist(way[i], way[i + 1])
            i += 1
        aim = way[i] + (rd * (look - s) if i + 1 == len(way) and s < look else 0)
        to = aim - mid
        al = math.atan2(f[0] * to[1] - f[1] * to[0], f @ to)
        want = math.atan2(2 * (FRONT - REAR) * math.sin(al), max(4, math.hypot(*to)))
        wheel += (min(max(want, -0.733), 0.733) - wheel) * min(1, dt * 5.5)
        left = tail[near] - (pos - way[near]) @ rd
        a = way[min(i + 1, len(way) - 1)] - way[max(0, i - 1)]
        turn = math.asin(min(max(f[0] * unit(a)[1] - f[1] * unit(a)[0], -1), 1))
        goal = min(11.5, math.sqrt(max(0, 2.6 * (left - 0.4))), 11.5 - 7.5 * min(abs(turn) * 1.4, 1))
        speed += (2.3 * (1 - min(speed / 16.7, 1) ** 2) if speed < goal else -min(max((speed - goal) * 0.5, 0), 1) * 4.6 - 0.1) * dt
        speed = max(speed, 0)
        d, _ = m.nearest_road(pos, 1, 24)
        rear = mid + f * speed * dt
        head += speed / (FRONT - REAR) * math.tan(wheel) * dt
        f = np.array((math.cos(head), math.sin(head)))
        pos = rear - f * REAR
        hit = False
        for o in (4.6, 0, -4.6):
            c = pos + f * o
            q, ks = m.push_out(c, 1.3, height + 1)
            if ks:
                hit = True
                push = q - c
                pos = pos + push
                if o:
                    arm = f * o
                    head += (arm[0] * push[1] - arm[1] * push[0]) / max(8, o * o) * 0.4
                    f = np.array((math.cos(head), math.sin(head)))
                for k in ks:
                    touch.setdefault(k, (round(left), tuple(np.round(c, 1))))
        if hit:
            speed *= 0.08 ** dt
        height += (0.5 * (m.surface(*(pos + f * FRONT), height) + m.surface(*(pos + f * REAR), height)) - height) * min(1, dt * 14)
        still = still + dt if speed < 0.3 else 0
        door = pos + f * DOOR - (P + sd * 4.5)
        if abs(door @ sd) < 4.5 and math.dist(pos, P) < 25 and speed < 0.4:
            return True, t, touch, worst, left
        if still > 12:
            break
    return False, t, touch, worst, left


def over_roads(m):
    """Buildings that stand on the lane of an ordinary road at road level."""
    from shapely import LineString, Polygon, STRtree
    polys = [Polygon(b[0]).buffer(0) for b in m.blocks]
    tree = STRtree(polys)
    bad = defaultdict(set)
    for k, e in enumerate(m.edges):
        if e[7] < 2 or e[8] & 4:
            continue
        q = m.pts[e[2]:e[2] + e[3]]
        ln = LineString(q[:, :2])
        for i in tree.query(ln):
            part = ln.intersection(polys[i])
            if part.length > 1:
                c = part.centroid
                s = ln.project(c)
                z = np.interp(s, np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]), q[:, 2])
                if m.ground(c.x, c.y) + z + 1 < m.blocks[i][1] + m.blocks[i][2]:
                    bad[int(i)].add(k)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roads", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    m = Map()
    fail = 0
    for s in json.load(open(ROOT / "Content" / "Data" / "stops.json", encoding="utf8")):
        if a.only and s["id"] not in a.only.split(","):
            continue
        chain, way = m.route(m.stops[s["from"]], m.stops[s["to"]])
        if chain is None:
            print(f"{s['id']:12} NO ROUTE")
            fail += 1
            continue
        ok, t, touch, worst, left = drive(m, way, m.stops[s["to"]])
        length = np.hypot(*np.diff(way, axis=0).T).sum()
        names = list(dict.fromkeys(m.names[m.edges[k][10]] or "(no name)" for k, _ in chain))
        print(f"{s['id']:12} {'arrives' if ok else 'STUCK %d m short' % left} after {t:.0f} s, {length:.0f} m, at most {worst:.1f} m off the line, {len(touch)} buildings touched | {' > '.join(names)}")
        for k, (far, at) in touch.items():
            c, h, g, kind = m.blocks[k]
            print(f"             building {k} ({KINDS[kind]}, {h:.0f} m tall, {np.ptp(c, 0).round()}) {far} m before the stop, at {at}")
        fail += not ok or bool(touch)
    if a.roads:
        bad = over_roads(m)
        print(f"{len(bad)} of {len(m.blocks)} buildings stand on a road:", Counter(KINDS[m.blocks[k][3]] for k in bad).most_common())
        for k in list(bad)[:20]:
            c, h, g, kind = m.blocks[k]
            print(f"             building {k} ({KINDS[kind]}, {h:.0f} m tall) at {c.mean(0).round()} on {sorted({m.names[m.edges[e][10]] or '(no name)' for e in bad[k]})}, {max(m.pts[m.edges[e][2]:m.edges[e][2] + m.edges[e][3], 2].max() for e in bad[k]):.1f} m up")
    return fail


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
