#!/usr/bin/env python3
"""Choose where each stage of the story sits on the real map.

    py tools\\osm\\find_places.py --tiles <folder> --world Content\\World

For each stage it takes a real bus stop beside the right kind of place, finds an earlier stop that
gives a pleasant drive of roughly 500 m to 1 km on ground-level roads, and looks for open ground
near the stop, clear of buildings, roads, water and rail, where the scenes can stand.
Writes Content/Data/stops.json.
"""
import argparse
import heapq
import json
import math
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).parent))

STAGES = [  # id, bus stop codes to try, hour, weather, music, ambience, crowd
    ("preschool", ["65351", "65359", "65099"], 8.9, "clear", "mus_preschool", "amb_estate_day", ["mdm_siti", "ah_ma", "wei_jie_30"]),
    ("primary", ["65349", "65341", "65431"], 10.2, "clear", "mus_school", "amb_school", ["nur_aisyah_10", "daniel_10", "priya_10"]),
    ("secondary", ["52191", "52199", "52231"], 15.6, "cloudy", "mus_school", "amb_school", ["nur_aisyah_15", "wei_jie_15", "daniel_15"]),
    ("jc", ["92151", "92159", "92141"], 17.6, "clear", "mus_campus", "amb_campus", ["priya_18", "hui_min"]),
    ("polytechnic", ["75239", "75231"], 11.4, "clear", "mus_campus", "amb_campus", ["nur_aisyah_18", "daniel_18", "arjun"]),
    ("ite", ["54481", "54489"], 9.4, "clear", "mus_campus", "amb_campus", ["wei_jie_18", "mdm_chua"]),
    ("university", ["27231", "27221", "27211", "27251"], 16.8, "clear", "mus_campus", "amb_campus", ["priya_21", "daniel_21", "arjun", "hui_min"]),
    ("research", ["18159", "18151", "18059"], 19.2, "clear", "mus_research", "amb_lab", ["arjun", "priya_30"]),
    ("alumni", ["02061", "02051", "02111", "02089", "02081", "02071", "02029", "02031", "02049", "02151", "02161", "03501", "03509", "03019", "03011", "02119", "04111", "04121", "03391", "03381", "03371"], 19.4, "clear", "mus_city", "amb_city", ["hui_min", "daniel_30", "nur_aisyah_30"]),
    ("adult", ["81111", "81119", "81101"], 19.0, "rain", "mus_city", "amb_city", ["daniel_42", "wei_jie_42"]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", type=Path, required=True)
    ap.add_argument("--world", type=Path, required=True)
    a = ap.parse_args()
    w = pickle.load(open(a.tiles / "world.pkl", "rb"))
    b = (a.world / "roads.bin").read_bytes()
    nn, ne, np_, _ = struct.unpack_from("<iiii", b, 4)
    at = 20
    N = np.frombuffer(b, "<f4", nn * 3, at).reshape(-1, 3); at += nn * 12
    P = np.frombuffer(b, "<f4", np_ * 3, at).reshape(-1, 3); at += np_ * 12
    E = []
    for k in range(ne):
        E.append(struct.unpack_from("<iiiiffBBBBi", b, at + k * 32))
    into = {}
    for k, e in enumerate(E):
        into.setdefault(e[1], []).append((k, True))
        if not e[8] & 1:
            into.setdefault(e[0], []).append((k, False))
    keep = [k for k, e in enumerate(E) if e[7] >= 3 and not e[8] & 4]
    lines = [LineString(P[E[k][2]:E[k][2] + E[k][3], :2]) for k in keep]
    tree = STRtree(lines)

    def locate(s):
        best = None
        for q in tree.query(Point(s["x"], s["y"]).buffer(12)):
            ln, e = lines[q], E[keep[q]]
            t = ln.project(Point(s["x"], s["y"]))
            c, d = ln.interpolate(max(0, t - 1)), ln.interpolate(min(ln.length, t + 1))
            v = np.array([d.x - c.x, d.y - c.y]); v /= max(1e-6, np.hypot(*v))
            dot = v @ (s["dx"], s["dy"])
            if e[8] & 1 and dot < 0.5:
                continue
            dist = ln.distance(Point(s["x"], s["y"])) + (1 - abs(dot)) * 6
            if best is None or dist < best[0]:
                best = (dist, keep[q], t, dot > 0)
        return best

    stops = {s["code"]: s for s in w["stops"]}
    where = {}
    for s in w["stops"]:
        r = locate(s)
        if r:
            where[s["code"]] = r
    on_edge = {}
    for c, (_, k, t, fwd) in where.items():
        on_edge.setdefault((k, fwd), []).append((t, c))
    direction = lambda k, fwd, end: (lambda q: (q[1] - q[0]) / max(1e-6, np.hypot(*(q[1] - q[0]))))((P[E[k][2]:E[k][2] + E[k][3], :2] if fwd else P[E[k][2]:E[k][2] + E[k][3], :2][::-1])[-2:] if end else (P[E[k][2]:E[k][2] + E[k][3], :2] if fwd else P[E[k][2]:E[k][2] + E[k][3], :2][::-1])[:2])

    blocks = [x["poly"] for x in w["buildings"]]
    btree = STRtree(blocks)
    roads = [shapely.buffer(LineString(r["p"]), r["w"] / 2) for r in w["roads"]]
    rtree = STRtree(roads)
    other = [shapely.buffer(LineString(t["p"]), 5) for t in w["tracks"]] + [p for p, t in w["areas"] if t.get("natural") == "water"]
    otree = STRtree(other)
    land = shapely.union_all(w["land"])
    shapely.prepare(land)

    def clearance(x, y, far=40):
        p = Point(x, y)
        d = far
        for tr, gs in ((btree, blocks), (rtree, roads), (otree, other)):
            for q in tr.query(p.buffer(d)):
                d = min(d, gs[q].distance(p))
                if d <= 0:
                    return 0
        return d if land.contains(p) else 0

    out = []
    for sid, codes, hour, weather, music, amb, crowd in STAGES:
        options = []
        for c in codes:
            if c not in where:
                continue
            s = stops[c]
            _, k0, t0, f0 = where[c]
            # Walk upstream from the stop, dearer for corners and small roads.
            L = E[k0][4]
            start = t0 if f0 else L - t0
            heap, seen, found = [(0.0, start, k0, f0, 0, 0.0)], set(), []
            for t, q in on_edge.get((k0, f0), []):
                d = (t0 - t) if f0 else (t - t0)
                if 420 < d < 1150:
                    found.append((d * 0.2, d, q, 0))
            while heap:
                cost, dist, k, fwd, turns, high = heapq.heappop(heap)
                if (k, fwd) in seen or dist > 1300:
                    continue
                seen.add((k, fwd))
                node = E[k][0] if fwd else E[k][1]
                head = direction(k, fwd, False)
                for j, jf in into.get(node, []):
                    if j == k or E[j][7] < 3 or E[j][8] & 4:
                        continue
                    dot = float(direction(j, jf, True) @ head)
                    if dot < -0.3:
                        continue
                    z = float(P[E[j][2]:E[j][2] + E[j][3], 2].max())
                    if z > 0.6:
                        continue
                    turn = dot < 0.72
                    nc = cost + E[j][4] * (0.2 if E[j][7] >= 5 else 0.3) + (70 if turn else 0)
                    for t, q in on_edge.get((j, jf), []):
                        d = dist + (E[j][4] - t if jf else t)
                        if 480 < d < 1150 and q != c and turns + turn <= 2:
                            # A corner or two makes a better drive than a straight line.
                            found.append((nc - (55 if turns + turn == 1 else 40 if turns + turn == 2 else 0) + abs(d - 760) * 0.12, d, q, turns + turn))
                    heapq.heappush(heap, (nc, dist + E[j][4], j, jf, turns + turn, max(high, z)))
            if not found:
                continue
            found.sort()
            # Open ground near the stop, on the stop's own side of the road if possible.
            left = np.array([-s["dy"], s["dx"]])
            best = None
            for dx in range(-150, 151, 6):
                for dy in range(-150, 151, 6):
                    x, y = s["x"] + dx, s["y"] + dy
                    r = math.hypot(dx, dy)
                    if r < 24 or r > 150:
                        continue
                    if best and r * 0.6 > best[0] + 60:
                        continue
                    c_ = clearance(x, y)
                    if c_ < 13:
                        continue
                    side = (np.array([dx, dy]) @ left) > 0
                    score = r * 0.6 + (0 if side else 45) - min(c_, 24) * 3.2
                    if best is None or score < best[0]:
                        best = (score, x, y, c_, r)
            if not best:
                continue
            f = found[0]
            options.append((f[0] * 0.3 + best[0], c, f, best))
        if not options:
            print(sid, "NOTHING FOUND")
            continue
        options.sort()
        _, c, f, g = options[0]
        s = stops[c]
        face = np.array([s["x"] - g[1], s["y"] - g[2]])
        face /= np.hypot(*face)
        out.append(dict(id=sid, **{"from": f[2]}, to=c, anchor=[round(g[1], 1), round(g[2], 1), round(float(face[0]), 3), round(float(face[1]), 3)], clear=round(float(g[3]), 1), hour=hour, weather=weather, music=music, ambience=amb, crowd=crowd))
        print(f"{sid:12} {stops[f[2]]['name'][:28]:28} -> {s['name'][:30]:30} {f[1]:5.0f} m, {f[3]} corners; open ground {g[4]:.0f} m away, {g[3]:.0f} m clear")
    dst = a.world.parent / "Data" / "stops.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(out, indent=1), encoding="utf8")
    print("wrote", dst)


if __name__ == "__main__":
    main()
