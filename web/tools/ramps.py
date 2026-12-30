#!/usr/bin/env python3
"""Puts right the places where a path runs into the side of a raised road.

    py web\\tools\\ramps.py [--osm ..\\_ll-cache\\osm]      just prints what it would change

prepare.py lifts a road towards a bridge from a hundred metres away, and only brings it down for a side street. It takes no notice
of paths, so here and there people on foot or on a bike met a wall. map.py and bike.py call mend() to change that:
  where a path crosses the road, the road comes down to it, and climbs again on either side
  where a path goes under a bridge, the bridge is high enough to go under
Bridges are hollow wherever there's room to pass, with a wall where the solid ramp begins: see parts().
"""
import argparse
import glob
import heapq
import math
import pickle
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import LineString
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
REACH, FLAT = 84.0, 4.0            # how far along a road it takes to climb back, and how much of it stays level
HOLLOW, NEED, CLEAR = 2.3, 2.8, 3.85    # a bridge is hollow above this; high enough to ride under; and high enough to begin with
STEEP = 15.0                       # a bridge this close to the ground can't be raised, so the road comes down instead


def ease(t):
    """0 to 1, mostly at one slope, rounded at both ends."""
    t, e = min(max(t, 0.0), 1.0), 0.25
    m = 1 / (1 - e)
    return m * t * t / (2 * e) if t < e else 1 - m * (1 - t) ** 2 / (2 * e) if t > 1 - e else m * (t - e / 2)


def spread(adj, start, most, through=None):
    """Distances along the roads from some nodes."""
    out, heap = {}, [(d, n) for n, d in start.items()]
    heapq.heapify(heap)
    while heap:
        d, n = heapq.heappop(heap)
        if n in out or d > most:
            continue
        out[n] = d
        for q, L in adj[n]:
            if q not in out and (through is None or through(q)):
                heapq.heappush(heap, (d + L, q))
    return out


key_of = lambda r: (r["n"][0], r["n"][-1], len(r["n"]))


class Mend:
    def __init__(self, osm, say=lambda *a: None):
        roads, paths, others = {}, [], []
        for f in sorted(glob.glob(str(osm / "tiles" / "t_*.pkl"))):
            t = pickle.load(open(f, "rb"))
            for r in t.get("roads", []):
                if len(r["n"]) > 1:
                    roads.setdefault(key_of(r), dict(p=np.asarray(r["p"], float), n=list(r["n"]), z=np.asarray(r["z"], float), bridge=bool(r["bridge"]), rank=r["rank"], covered=r["covered"], name=r["name"] or r["cls"]))
            for w in t.get("paths", []):
                paths.append((np.asarray(w["p"], float), list(w["n"]), np.asarray(w["z"], float), w["cls"], w["name"] or w["cls"], w["w"]))
            for k in t.get("tracks", []):
                others.append((np.asarray(k["p"], float), np.asarray(k["z"], float), "rail"))
        self.roads, self.split, self.changed, self.points, self.kept = roads, {}, {}, np.zeros((0, 4)), []
        adj, z, segs = defaultdict(list), {}, []
        for k, r in roads.items():
            for i in range(len(r["n"]) - 1):
                a, b, L = r["n"][i], r["n"][i + 1], float(math.dist(r["p"][i], r["p"][i + 1]))
                adj[a].append((b, L)), adj[b].append((a, L))
                z[a], z[b] = float(r["z"][i]), float(r["z"][i + 1])
                if max(z[a], z[b]) > 0.3 and r["rank"] >= 1 and not r["covered"]:
                    segs.append((LineString([r["p"][i], r["p"][i + 1]]), a, b, L, r))
        tree, extra, seen = STRtree([s[0] for s in segs]), 0, set()
        down, under, high = {}, {}, {}                                      # nodes where the road comes down, where a path goes under it, and where one already fits, as long as the road stays up
        for P, N, Z, cls, *_ in paths:
            if cls == "steps":
                continue
            for i in range(len(N) - 1):
                if max(Z[i], Z[i + 1]) >= 0.3:
                    continue
                ln = LineString([P[i], P[i + 1]])
                for k in tree.query(ln, predicate="intersects"):
                    s, a, b, L, r = segs[k]
                    o = ln.intersection(s)
                    o = o if o.geom_type == "Point" else o.centroid
                    d = min(max(s.project(o), 0), L)
                    h = z[a] + (z[b] - z[a]) * d / max(L, 1e-6)
                    if h < 0.3:
                        continue
                    both = {N[i], N[i + 1]} & {a, b}
                    if both:
                        if not r["bridge"] or h < 1:
                            down.update((n, 0.0) for n in both if z[n] < CLEAR)
                            high.update((n, False) for n in both if z[n] >= CLEAR)
                        continue
                    if (spot := (round(o.x), round(o.y), a)) in seen:
                        continue
                    seen.add(spot)
                    extra += 1
                    m = 10 ** 15 + extra                                    # a node of our own, where they meet
                    self.split.setdefault((a, b), []).append((d, m))
                    z[m] = h
                    if h > CLEAR:
                        high[m] = r["bridge"]
                    else:
                        (under if r["bridge"] else down)[m] = 0.0
        for (a, b), at in self.split.items():
            at.sort()
            L = next(q for n, q in adj[a] if n == b)
            chain = [(0.0, a), *at, (L, b)]
            for (d, n), (e, m) in zip(chain[:-1], chain[1:]):
                adj[n].append((m, e - d)), adj[m].append((n, e - d))
        self.adj, self.z, self.raised = adj, z, {k: r for k, r in roads.items() if r["z"].max() > 0.02}
        solid = [(LineString(P[i:i + 2]), Z[i], Z[i + 1], kind, k) for P, Z, kind, k in [*((r["p"], r["z"], "road", k) for k, r in roads.items() if r["rank"] >= 1), *((P, Z, kind, None) for P, Z, kind in others), *((P, Z, "path", None) for P, _, Z, *_ in paths)] for i in range(len(P) - 1)]
        stree = STRtree([s[0] for s in solid])
        self.why, stay = [], set()
        fits = lambda m: NEED if high.get(m, True) else CLEAR - 0.1
        for turn in range(16):
            self.shape(down, under)
            low = [m for m in under if self.back(m) < STEEP and self.height_at(m) < HOLLOW + 0.3 and m not in down and m not in stay]
            sunk = [m for m in high if m not in down and m not in under and m not in stay and self.height_at(m) < fits(m)]  # came down with the road next to it
            bad = self.clashes(solid, stree)
            if not low and not sunk and not bad:
                break
            for m in low:
                down[m] = 0.0
            for m in sunk:
                (under if high[m] else down)[m] = 0.0
            gone = set()
            for x, y, *why in bad:                                          # leave the road up where something else needs it to be
                self.why.append((round(x), round(y), *why))
                at = sorted((math.dist(self.spot[n], (x, y)), n) for n in down if n in self.spot)[:1]
                gone |= {n for d, n in at if d < REACH + 10}
            for n in gone:
                self.kept.append((self.spot[n], round(z[n], 1)))
                stay.add(n)
                del down[n]
        self.down, self.under, self.paths = down, under, paths
        self.shut = [(self.spot[m], round(self.height_at(m), 1)) for m in {*down, *under, *high, *stay} if m in self.spot and 0.35 < self.height_at(m) < fits(m) - 0.15]
        say(f"{len(down)} places where a road comes down to a path ({len(self.kept)} more have to stay up), {sum(m not in down for m in under)} where a path goes under a bridge, {len(self.changed)} roads changed, {len(bad)} clashes left, {len(self.shut)} paths still blocked")

    # ------------------------------------------------------------ the new heights
    def back(self, n):
        return self.base.get(n, 1e9)

    def height_at(self, n):
        return self.now.get(n, self.z[n])

    def shape(self, down, under):
        z, adj = self.z, self.adj
        self.off = spread(adj, down, REACH + FLAT + 5, lambda n: z[n] > 0.02)
        one = lambda n: z[n] * ease((self.off.get(n, 1e9) - FLAT) / REACH)
        self.base = spread(adj, {n: 0.0 for n in z if one(n) < 0.02 and any(z[q] > 0.02 for q, _ in adj[n])}, 400, lambda n: one(n) >= 0.02)
        self.lifts = []
        for m in under:
            if m not in down and self.base.get(m, 0) >= STEEP and one(m) < NEED:
                self.lifts.append((self.base[m], spread(adj, {m: 0.0}, 160)))
        self.now, self.changed, self.spot = {}, {}, {}
        near = set(self.off) | {n for _, e in self.lifts for n in e}
        pts = []
        for k, r in self.raised.items():
            P, Q, Z, any_ = [r["p"][0]], [], [], False
            for i in range(len(r["n"]) - 1):
                a, b, p, q = r["n"][i], r["n"][i + 1], r["p"][i], r["p"][i + 1]
                L = float(math.dist(p, q))
                chain = [(0.0, a), *self.split.get((a, b), []), (L, b)]
                if (b, a) in self.split and (a, b) not in self.split:
                    chain = [(0.0, a), *((L - d, m) for d, m in self.split[b, a][::-1]), (L, b)]
                for d, n in chain:
                    self.spot[n] = tuple(p + (q - p) * d / max(L, 1e-9))
                for (d, n), (e, m) in zip(chain[:-1], chain[1:]):
                    s = e - d
                    count = max(1, math.ceil(s / 4)) if (n in near or m in near) and max(z[n], z[m]) > 0.02 else 1
                    for c in range(count + 1):
                        if c == 0 and Z:
                            continue
                        t = c / count
                        old, new = z[n] + (z[m] - z[n]) * t, self.height(n, m, s * t, s)
                        any_ |= abs(new - old) > 0.01
                        if c == 0:
                            Z.append(new), Q.append(old)
                            continue
                        P.append(p + (q - p) * (d + s * t) / max(L, 1e-9)), Z.append(new), Q.append(old)
                    self.now[n], self.now[m] = self.height(n, m, 0, s), self.height(n, m, s, s)
            if any_:
                P, Z, Q = np.array(P), np.array(Z), np.array(Q)
                keep = thin(P, Z)
                self.changed[k] = (P[keep], Z[keep])
                S = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
                w = np.unique(np.concatenate([S, np.arange(0, S[-1], 1.0)]))
                pts.append(np.column_stack([np.interp(w, S, v) for v in (P[:, 0], P[:, 1], Q, Z)]))
        self.points = np.vstack(pts) if pts else np.zeros((0, 4))

    def height(self, a, b, s, L):
        """How high the road is now, s metres along the stretch from a to b."""
        if max(self.z[a], self.z[b]) < 0.02:
            return 0.0
        z, far = self.z[a] + (self.z[b] - self.z[a]) * s / max(L, 1e-9), lambda D: min(D.get(a, 1e9) + s, D.get(b, 1e9) + L - s)
        z *= ease((far(self.off) - FLAT) / REACH)
        back = far(self.base)
        for full, near in self.lifts:
            d = far(near)
            if d < 160:
                z += (1 - ease((d - 70) / 80)) * max(0, NEED * ease(back / full) - z)
        return float(z)

    def clashes(self, solid, tree):
        """Where a road that has come down is now in the way of something that used to fit under it, or has left a footbridge hanging across it."""
        bad = []
        for k, (P, Z) in self.changed.items():
            r = self.roads[k]
            S = lambda P: np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
            s0, s1, whole = S(r["p"]), S(P), LineString(P)
            for j in tree.query(whole, predicate="crosses"):
                q, za, zb, kind, same = solid[j]
                if same == k:
                    continue
                o = whole.intersection(q)
                for o in getattr(o, "geoms", [o]):
                    if o.geom_type != "Point" or min(math.dist((o.x, o.y), c) for c in q.coords) < 0.3 and kind == "road":
                        continue
                    d, other = whole.project(o), za + (zb - za) * q.project(o) / max(q.length, 1e-9)
                    was, now = np.interp(d, s0, r["z"]) - other, np.interp(d, s1, Z) - other
                    room = 2.2 if kind == "path" else 4.6
                    if (kind != "path" and was > room - 0.4 and now < room - 0.4) or (other > 1.0 and -1.6 < was < 1.6 and now < -1.6) or (was < -room and now > -room and kind != "path"):
                        bad.append((o.x, o.y, kind, round(float(was), 1), round(float(now), 1), round(float(other), 1), r["name"]))
        return bad

    # ------------------------------------------------------------ for map.py and bike.py
    def road(self, r):
        """A road from one of prepare.py's tiles, mended in place."""
        if (new := self.changed.get(key_of(r))) is not None:
            r["p"], r["z"], r["n"] = new[0], new[1], [None] * len(new[0])
        return r

    def line(self, p, z):
        """The same roads from the game's own file, which has no node numbers: a line with its new heights."""
        from scipy.spatial import cKDTree
        if not len(self.points) or np.max(z) < 0.02:
            return p, z
        if not hasattr(self, "near"):
            self.near = cKDTree(self.points[:, :2])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        w = np.unique(np.concatenate([s, *(np.linspace(a, b, max(2, math.ceil((b - a) / 4) + 1)) for a, b in zip(s[:-1], s[1:]))]))
        q, old = np.column_stack([np.interp(w, s, p[:, 0]), np.interp(w, s, p[:, 1])]), np.interp(w, s, z)
        new = old.copy()
        for i, near in enumerate(self.near.query_ball_point(q, 0.9)):
            same = [k for k in near if abs(self.points[k, 2] - old[i]) < 0.3]
            if same:
                k = min(same, key=lambda k: math.dist(self.points[k, :2], q[i]))
                new[i] = max(0, old[i] + self.points[k, 3] - self.points[k, 2])
        if np.abs(new - old).max() < 0.01:
            return p, z
        keep = thin(q, new)
        return q[keep], new[keep]

    def ends(self):
        """Where hollow stretches of bridge end, and how many do: if it's only one, that's where the solid ramp begins."""
        n = Counter()
        for k, r in self.raised.items():
            P, Z = self.changed.get(k, (r["p"], r["z"]))
            if r["bridge"]:
                for p, z, hollow in parts(dict(p=P, z=Z, bridge=True), 0, len(P)):
                    if hollow:
                        n[spot(p[0])] += 1
                        n[spot(p[-1])] += 1
        return n


spot = lambda p: (round(float(p[0])), round(float(p[1])))


def thin(p, z, off=0.02):
    """Which points a line needs: the corners, and enough of the rest to keep its heights."""
    s, keep = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]), {0, len(p) - 1}
    for i in range(1, len(p) - 1):
        a, b = p[i] - p[i - 1], p[i + 1] - p[i]
        if abs(a[0] * b[1] - a[1] * b[0]) > 1e-3 * max(np.hypot(*a) * np.hypot(*b), 1e-9):
            keep.add(i)
    todo = list(zip(sorted(keep)[:-1], sorted(keep)[1:]))
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        e = np.abs(z[a:b + 1] - np.interp(s[a:b + 1], [s[a], s[b]], [z[a], z[b]]))
        k = int(e.argmax())
        if e[k] > off:
            keep.add(a + k)
            todo += [(a, a + k), (a + k, b)]
    return sorted(keep)


def parts(r, a, b):
    """A raised stretch of road (points a to b) as pieces: points, heights, and whether there's room underneath."""
    p, z = np.asarray(r["p"][a:b], float), np.asarray(r["z"][a:b], float)
    if not r["bridge"] or z.max() <= HOLLOW:
        return [(p, z, False)]
    P, Z = [p[0]], [z[0]]
    for i in range(1, len(p)):
        if (z[i - 1] - HOLLOW) * (z[i] - HOLLOW) < 0:
            t = (HOLLOW - z[i - 1]) / (z[i] - z[i - 1])
            if 0.02 < t < 0.98:
                P.append(p[i - 1] + (p[i] - p[i - 1]) * t), Z.append(HOLLOW)
        P.append(p[i]), Z.append(z[i])
    P, Z = np.array(P), np.array(Z)
    high = np.minimum(Z[:-1], Z[1:]) >= HOLLOW - 0.06
    out, i = [], 0
    while i < len(high):
        k = i
        while k < len(high) and high[k] == high[i]:
            k += 1
        out.append((P[i:k + 1], Z[i:k + 1], bool(high[i])))
        i = k
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    m = Mend(ap.parse_args().osm, print)
    print(f"{len({(int((x + 26000) // 2000), int((y + 18000) // 2000)) for x, y, *_ in m.points})} tiles touched, {sum(v == 1 for v in m.ends().values())} walls where a ramp begins")
