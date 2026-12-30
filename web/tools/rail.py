#!/usr/bin/env python3
"""Lays the railway for the web version: every MRT and LRT line, how high or deep it runs, its stations and their exits.

    py tools\\osm\\fetch_rail.py          today's lines from OpenStreetMap
    py web\\tools\\rail.py [--plot DIR]   writes web/public/a/map/rail.json and rail.z, and rail.pkl beside the map files
    py web\\tools\\map.py --rail          then draws the new viaducts and stations into the squares they cross

What's real: the path of every track, which stretches are raised or underground, the platforms' letters and sides, which carriage
is nearest the stairs, and the exits. What's worked out here: heights. OpenStreetMap says which level a track is on but not how
many metres that is, so the tracks get the smoothest profile that clears the roads below them and the ground above them.

rail.json   lines, services (one for each way a line runs) with their stops, and stations
rail.z      the points of every service, one after the other: x, y, height (cm) and whether it's covered
"""
import argparse
import json
import math
import pickle
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import pyproj
import shapely
from scipy import sparse
from scipy.ndimage import gaussian_filter1d
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "osm"))
from build_city import Ground  # noqa: E402

OUT = ROOT / "web" / "public" / "a" / "map"
E0, N0 = 28001.642, 38744.572
SVY21 = pyproj.Transformer.from_crs(4326, 3414, always_xy=True)

# car: metres from one car to the next. speed: km/h. every: seconds between trains by day. auto: nobody drives.
MRT = dict(kind="mrt", car=23.0, step=16.0, soft=11.0, speed=80, wave=1500.0, grade=0.032)
LRT = dict(kind="lrt", car=12.6, step=8.0, soft=5.0, speed=48, wave=620.0, grade=0.06)
LINES = [
    dict(id="NS", name="North-South Line", color="#d42e12", cars=6, every=240, auto=False, **MRT),
    dict(id="EW", name="East-West Line", color="#009645", cars=6, every=240, auto=False, **MRT),
    dict(id="NE", name="North East Line", color="#9900aa", cars=6, every=260, auto=True, **MRT),
    dict(id="CC", name="Circle Line", color="#fa9e0d", cars=3, every=300, auto=True, **MRT),
    dict(id="DT", name="Downtown Line", color="#005ec4", cars=3, every=270, auto=True, **MRT),
    dict(id="TE", name="Thomson-East Coast Line", color="#9d5b25", cars=4, every=300, auto=True, **MRT),
    dict(id="BP", name="Bukit Panjang LRT", color="#748477", cars=2, every=300, auto=True, **LRT),
    dict(id="SK", name="Sengkang LRT", color="#748477", cars=2, every=330, auto=True, **LRT),
    dict(id="PG", name="Punggol LRT", color="#748477", cars=2, every=330, auto=True, **LRT),
]
# Each way a line runs: its number in OpenStreetMap, and where the front of the train says it's going. The first of a line is
# the one the others follow up and down.
SERVICES = [
    ("NS", 2312797, "Marina South Pier"), ("NS", 445768, "Jurong East"),
    ("EW", 2312796, "Tuas Link"), ("EW", 445764, "Pasir Ris"), ("EW", 7981690, "Changi Airport"), ("EW", 7981691, "Tanah Merah"),
    ("NE", 2293545, "Punggol Coast"), ("NE", 7981648, "HarbourFront"),
    ("CC", 7981668, "Clockwise loop"), ("CC", 2076291, "Anticlockwise loop"), ("CC", 7981669, "Prince Edward Road"), ("CC", 7981667, "Dhoby Ghaut"),
    ("DT", 2313458, "Sungei Bedok"), ("DT", 7981642, "Bukit Panjang"),
    ("TE", 2383439, "Sungei Bedok"), ("TE", 9627856, "Woodlands North"),
    ("BP", 1159434, "Service A"), ("BP", 9664084, "Service B"),
    ("SK", 2312985, "East Loop"), ("SK", 9663107, "East Loop"), ("SK", 1146941, "West Loop"), ("SK", 9663108, "West Loop"),
    ("PG", 1146942, "East Loop"), ("PG", 9663919, "East Loop"), ("PG", 2312984, "West Loop"), ("PG", 9663920, "West Loop"),
]
CODES = {
    "NS": "1 Jurong East|2 Bukit Batok|3 Bukit Gombak|4 Choa Chu Kang|5 Yew Tee|7 Kranji|8 Marsiling|9 Woodlands|10 Admiralty|11 Sembawang|12 Canberra|13 Yishun|14 Khatib|15 Yio Chu Kang|16 Ang Mo Kio|17 Bishan|18 Braddell|19 Toa Payoh|20 Novena|21 Newton|22 Orchard|23 Somerset|24 Dhoby Ghaut|25 City Hall|26 Raffles Place|27 Marina Bay|28 Marina South Pier",
    "EW": "1 Pasir Ris|2 Tampines|3 Simei|4 Tanah Merah|5 Bedok|6 Kembangan|7 Eunos|8 Paya Lebar|9 Aljunied|10 Kallang|11 Lavender|12 Bugis|13 City Hall|14 Raffles Place|15 Tanjong Pagar|16 Outram Park|17 Tiong Bahru|18 Redhill|19 Queenstown|20 Commonwealth|21 Buona Vista|22 Dover|23 Clementi|24 Jurong East|25 Chinese Garden|26 Lakeside|27 Boon Lay|28 Pioneer|29 Joo Koon|30 Gul Circle|31 Tuas Crescent|32 Tuas West Road|33 Tuas Link",
    "CG": "1 Expo|2 Changi Airport",
    "NE": "1 HarbourFront|3 Outram Park|4 Chinatown|5 Clarke Quay|6 Dhoby Ghaut|7 Little India|8 Farrer Park|9 Boon Keng|10 Potong Pasir|11 Woodleigh|12 Serangoon|13 Kovan|14 Hougang|15 Buangkok|16 Sengkang|17 Punggol|18 Punggol Coast",
    "CC": "1 Dhoby Ghaut|2 Bras Basah|3 Esplanade|4 Promenade|5 Nicoll Highway|6 Stadium|7 Mountbatten|8 Dakota|9 Paya Lebar|10 MacPherson|11 Tai Seng|12 Bartley|13 Serangoon|14 Lorong Chuan|15 Bishan|16 Marymount|17 Caldecott|19 Botanic Gardens|20 Farrer Road|21 Holland Village|22 Buona Vista|23 one-north|24 Kent Ridge|25 Haw Par Villa|26 Pasir Panjang|27 Labrador Park|28 Telok Blangah|29 HarbourFront|30 Keppel|31 Cantonment|32 Prince Edward Road|33 Marina Bay|34 Bayfront",
    "DT": "1 Bukit Panjang|2 Cashew|3 Hillview|4 Hume|5 Beauty World|6 King Albert Park|7 Sixth Avenue|8 Tan Kah Kee|9 Botanic Gardens|10 Stevens|11 Newton|12 Little India|13 Rochor|14 Bugis|15 Promenade|16 Bayfront|17 Downtown|18 Telok Ayer|19 Chinatown|20 Fort Canning|21 Bencoolen|22 Jalan Besar|23 Bendemeer|24 Geylang Bahru|25 Mattar|26 MacPherson|27 Ubi|28 Kaki Bukit|29 Bedok North|30 Bedok Reservoir|31 Tampines West|32 Tampines|33 Tampines East|34 Upper Changi|35 Expo|36 Xilin|37 Sungei Bedok",
    "TE": "1 Woodlands North|2 Woodlands|3 Woodlands South|4 Springleaf|5 Lentor|6 Mayflower|7 Bright Hill|8 Upper Thomson|9 Caldecott|11 Stevens|12 Napier|13 Orchard Boulevard|14 Orchard|15 Great World|16 Havelock|17 Outram Park|18 Maxwell|19 Shenton Way|20 Marina Bay|22 Gardens by the Bay|23 Tanjong Rhu|24 Katong Park|25 Tanjong Katong|26 Marine Parade|27 Marine Terrace|28 Siglap|29 Bayshore|30 Bedok South|31 Sungei Bedok",
    "BP": "1 Choa Chu Kang|2 South View|3 Keat Hong|4 Teck Whye|5 Phoenix|6 Bukit Panjang|7 Petir|8 Pending|9 Bangkit|10 Fajar|11 Segar|12 Jelapang|13 Senja",
    "SK": "STC Sengkang|SE1 Compassvale|SE2 Rumbia|SE3 Bakau|SE4 Kangkar|SE5 Ranggung|SW1 Cheng Lim|SW2 Farmway|SW3 Kupang|SW4 Thanggam|SW5 Fernvale|SW6 Layar|SW7 Tongkang|SW8 Renjong",
    "PG": "PTC Punggol|PE1 Cove|PE2 Meridian|PE3 Coral Edge|PE4 Riviera|PE5 Kadaloor|PE6 Oasis|PE7 Damai|PW1 Sam Kee|PW2 Teck Lee|PW3 Punggol Point|PW4 Samudera|PW5 Nibong|PW6 Sumang|PW7 Soo Teck",
}
CODES = {k: {n: c if c[0].isalpha() else k + c for c, n in (q.split(" ", 1) for q in v.split("|"))} for k, v in CODES.items()}
# Stations too new for LTA's list of Chinese names, and Tamil names that are wrong or doubtful on the map ("" leaves them out).
NEW_ZH = {"Keppel": "吉宝", "Cantonment": "广东民", "Prince Edward Road": "爱德华太子路", "Xilin": "锡林", "Sungei Bedok": "双溪勿洛", "Bedok South": "勿洛南"}
TA = {"Tampines": "தெம்பினிஸ்", "Tanjong Pagar": "தஞ்சோங் பகார்", "Fernvale": "ஃபெர்ன்வேல்", "Cashew": "", "King Albert Park": "", "Shenton Way": ""}
DEPTH = {0: 9.0, -1: 11.0, -2: 14.5, -3: 18.5, -4: 23.0, -5: 28.0}
SKIN = 8.8         # from rail to the ground above it, at least, for a proper tunnel
RISE = 9.2         # how far above the ground a viaduct's rails usually are
CLEAR = 6.6        # and at the very least, so buses fit underneath


def xy(lon, lat):
    e, n = SVY21.transform(np.asarray(lon, float), np.asarray(lat, float))
    return np.column_stack([e - E0, n - N0])


def clean(name):
    return re.sub(r"\s*(\(.*\)|- (East|West) Loop.*)$", "", name).strip()


class Service:
    """One way a line runs, as evenly spaced points."""

    def __init__(self, line, rel, to, E):
        self.line, self.to, self.rel = line, to, rel
        ways = [E["way", m["ref"]] for m in E["relation", rel]["members"] if m["type"] == "way" and not m["role"]]
        pts, seg, ids, at = [], [], [], None
        for k, w in enumerate(ways):
            n, g = w["nodes"], xy([q["lon"] for q in w["geometry"]], [q["lat"] for q in w["geometry"]])
            forward = n[0] == at if at is not None else n[-1] in (ways[k + 1]["nodes"][0], ways[k + 1]["nodes"][-1])
            if not forward:
                n, g = n[::-1], g[::-1]
            if at is not None and n[0] != at:
                raise SystemExit(f"{line['id']} to {to}: a gap at {at}")
            at, t = n[-1], w["tags"]
            state = (t.get("tunnel") not in (None, "no"), t.get("bridge") not in (None, "no"), int(float(t.get("layer", "0") or 0)))
            skip = 1 if pts else 0
            pts += list(g[skip:])
            ids += n[skip:]
            seg += [state] * (len(n) - 1)
        P = np.array(pts)
        self.loop = bool(ids[0] == ids[-1]) and line["id"] != "BP"
        members = [m for m in E["relation", rel]["members"] if m["type"] == "node"]
        def longer(P, ids, seg, m):
            """A few more metres before a stop at the end of the line, so the train's last carriage has somewhere to stand. Comes back turned round."""
            e = E["node", m["ref"]]
            here, s = xy([e["lon"]], [e["lat"]])[0], np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
            near = s < 400
            short = line["cars"] * line["car"] / 2 + 14 - LineString(P[near]).project(Point(here))
            if short > 0:
                away = P[0] - P[int(np.searchsorted(s, 25))]
                P, ids, seg = np.vstack([P[0] + away / np.hypot(*away) * short, P]), [None] + ids, [seg[0]] + seg
            return P[::-1], ids[::-1], seg[::-1]
        if not self.loop:
            P, ids, seg = longer(*longer(P, ids, seg, members[0]), members[-1])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        # A smooth line through the mapped points: they're joined by straight stretches, which would jerk a train round every bend.
        fine = np.arange(0, s[-1], 2.0)
        Q = np.column_stack([np.interp(fine, s, P[:, 0]), np.interp(fine, s, P[:, 1])])
        Q = gaussian_filter1d(Q, line["soft"] / 2.0, axis=0, mode="wrap" if self.loop else "nearest")
        if self.loop:
            Q = np.vstack([Q, Q[:1]])
            fine = np.append(fine, s[-1])
        q = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))])
        n = max(4, round(q[-1] / line["step"]))
        self.d = np.linspace(0, q[-1], n + 1)
        self.p = np.column_stack([np.interp(self.d, q, Q[:, 0]), np.interp(self.d, q, Q[:, 1])])
        self.length = q[-1]
        raw = np.interp(self.d, q, fine)
        k = np.clip(np.searchsorted(s, raw, "right") - 1, 0, len(seg) - 1)
        self.under, self.bridge, self.layer = (np.array([seg[i][j] for i in k]) for j in range(3))
        where = {i: s[j] for j, i in reversed(list(enumerate(ids)))}
        self.last = {i: s[j] for j, i in enumerate(ids)}
        self.stops = []
        for j, m in enumerate(members):
            e = E["node", m["ref"]]
            a = (self.last if self.loop and j + 1 == len(members) and j or line["id"] == "BP" and j + 1 == len(members) else where).get(m["ref"])
            here = xy([e["lon"]], [e["lat"]])[0]
            if a is None:  # beside the track rather than on it
                a = s[int(np.argmin(np.hypot(*(P - here).T)))]
            a = float(np.interp(a, fine, q))
            near = np.abs(self.d - a) < 80
            a = float(self.d[near][0] + LineString(self.p[near]).project(Point(here))) if near.sum() > 1 else a
            t = e.get("tags", {})
            gates = [[x for x in c.split(";") if x in ("stairs", "escalator", "lift", "flat")] for c in t.get("exit:carriages:forward", "").split("|")] if t.get("exit:carriages:forward") else []
            self.stops.append(dict(name=clean(t.get("name", "?")), d=a, side=t.get("side", ""), letter=t.get("local_ref", ""), gates=gates))
        # In a loop the last stop is the first one again.
        if self.loop and len(self.stops) > 2 and self.stops[0]["name"] == self.stops[-1]["name"]:
            self.stops.pop()
        # A few loops are listed from a stop that isn't where the track begins.
        self.stops.sort(key=lambda q: q["d"]) if self.loop else None
        for a, b in zip(self.stops, self.stops[1:]):
            if b["d"] <= a["d"]:
                raise SystemExit(f"{line['id']} to {to}: {b['name']} comes before {a['name']}")

    def flat(self):
        """Points beside a platform, where the track is level."""
        half = self.line["cars"] * self.line["car"] / 2 + 8
        m = np.zeros(len(self.d), bool)
        for q in self.stops:
            m |= np.abs(self.d - q["d"]) < half
        return m


def spans(flag):
    i = 0
    while i < len(flag):
        k = i
        while k < len(flag) and flag[k] == flag[i]:
            k += 1
        yield i, k, bool(flag[i])
        i = k


def profile(v, ground, done, low, high):
    """The smoothest heights that keep to the limits. done: tracks already laid, which this one runs beside."""
    L, n = v.line, len(v.d)
    h = v.d[1]
    g = np.asarray(ground(v.p[:, 0], v.p[:, 1]), float)
    # A short covered stretch between open ones is a road or a hill going over the top, not a tunnel to dive into.
    under = v.under.copy()
    for a, b, on in list(spans(under)):
        if on and (b - a) * h < 260 and a and b < n:
            under[a:b] = False
    v.dig = under
    edge = np.nonzero(np.diff(under.astype(int)))[0]
    away = np.min(np.abs(np.arange(n)[:, None] - edge[None]), axis=1) * h if len(edge) else np.full(n, 1e9)
    raised = v.bridge & ~under
    t, w = g + 0.7, np.full(n, 1.0)
    lo, hi = g + 0.35, np.full(n, 1e9)
    # A viaduct starts at the ground, so near its ends it can't be high up yet.
    ends = np.nonzero(~raised)[0]
    climb = np.min(np.abs(np.arange(n)[:, None] - ends[None]), axis=1) * h if len(ends) else np.full(n, 1e9)
    t[raised] = (g + np.minimum(RISE, 0.7 + climb * 0.034))[raised]
    lo[raised] = (g + np.minimum(CLEAR, 0.35 + climb * 0.026))[raised]
    depth = np.array([DEPTH.get(max(-5, min(0, int(q))), 18.0) for q in v.layer])
    t[under], w[under] = (g - depth)[under], 0.02
    lo[under], hi[under] = -1e9, (g - SKIN)[under]
    # Near a tunnel's mouth the track is on its way down, so nothing is fixed.
    ramp = (away < 330) if len(edge) else np.zeros(n, bool)
    w[ramp & ~under] = 1e-4
    lo[ramp & ~under & raised], hi[ramp & under] = (g + 0.35)[ramp & ~under & raised], 1e9
    flat = v.flat()
    w[flat & under] = 0.4
    # follow the track alongside
    if done:
        tree = cKDTree(np.vstack([q.p for q in done]))
        z, dig = np.concatenate([q.z for q in done]), np.concatenate([q.dig for q in done])
        far, k = tree.query(v.p, distance_upper_bound=46)
        near = np.isfinite(far) & (far < np.where(under, 46, 24))
        k = np.where(near, k, 0)
        near &= dig[k] == under
        # Read the height between the two nearest points, so it doesn't step.
        P, Z = tree.data, z
        for i in np.nonzero(near)[0]:
            j = k[i]
            best = (far[i], Z[j])
            for a in (j - 1, j):
                if 0 <= a < len(P) - 1 and np.hypot(*(P[a + 1] - P[a])) < 40:
                    d = P[a + 1] - P[a]
                    u = min(1, max(0, float((v.p[i] - P[a]) @ d / (d @ d))))
                    e = np.hypot(*(P[a] + d * u - v.p[i]))
                    if e <= best[0] + 1e-9:
                        best = (e, Z[a] + (Z[a + 1] - Z[a]) * u)
            t[i], w[i] = best[1], 60.0
            lo[i], hi[i] = -1e9, 1e9
        v.beside = near
    for d, up, half in low.get(id(v), []):
        lo[np.abs(v.d - d) < half] = np.maximum(lo[np.abs(v.d - d) < half], up)
    for d, down, half in high.get(id(v), []):
        hi[np.abs(v.d - d) < half] = np.minimum(hi[np.abs(v.d - d) < half], down)
    hi = np.where(under, hi, np.maximum(hi, lo + 0.1))  # the ground itself has the last word
    one = np.ones(n)
    D2 = sparse.diags([one[:-2], -2 * one[:-2], one[:-2]], [0, 1, 2], (n - 2, n)) / h**2
    D1 = sparse.diags([-one[:-1], one[:-1]], [0, 1], (n - 1, n)) / h
    level = (flat[1:] & flat[:-1]).astype(float) * 4e7
    steep = np.zeros(n - 1)
    stiff = (L["wave"] / math.tau) ** 4
    extra, aim = np.zeros(n), np.zeros(n)
    K = stiff * (D2.T @ D2)
    for turn in range(60):
        A = K + sparse.diags(w + extra) + D1.T @ sparse.diags(level + steep) @ D1
        z = spsolve(A.tocsc(), w * t + extra * aim)
        bad_lo, bad_hi, grade = z < lo - 0.03, z > hi + 0.03, np.abs(np.diff(z) / h)
        if not bad_lo.any() and not bad_hi.any() and grade.max() < L["grade"] * 1.04:
            break
        extra[bad_lo] = np.maximum(extra[bad_lo] * 2, 5)
        aim[bad_lo] = lo[bad_lo] + 0.05
        extra[bad_hi] = np.maximum(extra[bad_hi] * 2, 5)
        aim[bad_hi] = hi[bad_hi] - 0.05
        extra = np.minimum(extra, 4000)
        steep += np.where(grade > L["grade"], 3e4 * (grade / L["grade"]) ** 2, 0)
    v.z, v.g = z, g
    v.worst = (float(np.abs(np.diff(z) / h).max()), float(np.maximum(lo - z, 0).max()), float(np.maximum(z - hi, 0).max()), turn)


def crossings(tracks):
    """Where one open track passes over another: (upper, its metres along, lower, its metres along)."""
    lines, own = [], []
    for v in tracks:
        for a, b, on in spans(~v.dig):
            if on and b - a > 2:
                lines.append(LineString(v.p[a:b]))
                own.append((v, a))
    tree, out = STRtree(lines), []
    for i, ln in enumerate(lines):
        for j in tree.query(ln, predicate="intersects"):
            if j <= i or own[i][0].line is own[j][0].line:
                continue
            for q in getattr(ln.intersection(lines[j]), "geoms", [ln.intersection(lines[j])]):
                if q.geom_type != "Point":
                    continue
                (u, a), (v, b) = own[i], own[j]
                du, dv = u.d[a] + ln.project(q), v.d[b] + lines[j].project(q)
                lu, lv = u.layer[int(du / u.d[1])], v.layer[int(dv / v.d[1])]
                out.append((u, du, v, dv) if lu >= lv else (v, dv, u, du))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    ap.add_argument("--plot", type=Path)
    ap.add_argument("--rides", action="store_true", help="only find the story's trains again")
    a = ap.parse_args()
    if a.rides:
        d = json.loads((OUT / "rail.json").read_text(encoding="utf8"))
        was, d["rides"] = d["rides"], train_rides(d["services"], [s["n"] for s in d["stations"]])
        (OUT / "rail.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        return print("changed or new:", {k: v for k, v in d["rides"].items() if was.get(k) != v})
    d = json.load(open(a.osm / "rail.json", encoding="utf8"))
    E = {(e["type"], e["id"]): e for e in d["elements"]}
    ground = Ground(a.osm / "terrain.npz")
    lines = {q["id"]: q for q in LINES}
    S = [Service(lines[q], rel, to, E) for q, rel, to in SERVICES]
    for v in S:
        v.codes = CODES[v.line["id"]]
        for q in v.stops:
            if q["name"] not in v.codes and not (v.line["id"] == "EW" and q["name"] in CODES["CG"]):
                raise SystemExit(f"{v.line['id']} to {v.to}: which station is {q['name']}?")
    print(len(S), "services,", round(sum(v.length for v in S) / 1000), "km of track,", len({q["name"] for v in S for q in v.stops}), "stations")

    # roads that pass over or under the open tracks
    roads = {}
    for f in (a.osm / "tiles").glob("t_*.pkl"):
        for r in pickle.load(open(f, "rb")).get("roads", []):
            if len(r["p"]) > 1:
                roads[tuple(r["n"])] = r
    roads = list(roads.values())
    rlines = [LineString(r["p"]) for r in roads]
    rtree = STRtree(rlines)
    low, high, notes = {}, {}, []
    for v in S:
        half = {}
        for i, k, on in spans(~v.under):
            if not on or k - i < 2:
                continue
            ln = LineString(v.p[i:k])
            for j in rtree.query(ln, predicate="intersects"):
                r = roads[j]
                if r["z"].max() < 1.0 or r["rank"] < 1:
                    continue
                for q in getattr(ln.intersection(rlines[j]), "geoms", [ln.intersection(rlines[j])]):
                    if q.geom_type != "Point":
                        continue
                    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(r["p"], axis=0).T))])
                    top = float(np.interp(rlines[j].project(q), s, r["z"])) + float(ground(np.array([q.x]), np.array([q.y]))[0])
                    d0 = v.d[i] + ln.project(q)
                    rise = top - float(ground(np.array([q.x]), np.array([q.y]))[0])
                    if rise < 1.0:
                        continue
                    if rise > 9.5 or not v.bridge[int(d0 / v.d[1])]:
                        half.setdefault("high", []).append((d0, top - 1.5 - 4.4, r["w"] / 2 + 6))
                    else:
                        half.setdefault("low", []).append((d0, top + 5.2 + 1.9, r["w"] / 2 + 8))
        if "low" in half:
            low[id(v)] = half["low"]
        if "high" in half:
            high[id(v)] = half["high"]
        notes.append((v.line["id"], v.to, {k: len(q) for k, q in half.items()}))
    print("raised roads met:", [n for n in notes if n[2]])

    def lay():
        done = {}
        for v in S:
            mates = done.setdefault(v.line["id"], [])
            profile(v, ground, mates, low, high)
            mates.append(v)
    lay()
    over = crossings(S)
    print("open tracks crossing:", [(u.line["id"], round(du), v.line["id"], round(dv), round(float(np.interp(du, u.d, u.z) - np.interp(dv, v.d, v.z)), 1)) for u, du, v, dv in over])
    again = False
    for u, du, v, dv in over:
        need = float(np.interp(dv, v.d, v.z)) + 7.4
        if np.interp(du, u.d, u.z) < need - 0.2:
            low.setdefault(id(u), []).append((du, need, 34))
            again = True
    if again:
        lay()
        print("after lifting:", [(u.line["id"], round(du), v.line["id"], round(float(np.interp(du, u.d, u.z) - np.interp(dv, v.d, v.z)), 1)) for u, du, v, dv in over])
    for v in S:
        up = v.z - v.g
        print(f"{v.line['id']:>2} to {v.to:<20} {v.length / 1000:5.1f} km, {len(v.stops)} stops, steepest {v.worst[0] * 100:.1f}%, misses {v.worst[1]:.1f} {v.worst[2]:.1f} m after {v.worst[3]} turns, open {up[~v.dig].min() if (~v.dig).any() else 0:.1f} to {up[~v.dig].max() if (~v.dig).any() else 0:.1f} m, tunnel {up[v.dig].min() if v.dig.any() else 0:.1f} m")
    if a.plot:
        plot(S, a.plot)
    mouths(S)
    old = {}
    for f in (a.osm / "tiles").glob("t_*.pkl"):
        for k in pickle.load(open(f, "rb")).get("tracks", []):
            old[tuple(k["n"])] = k
    built = structures(S, list(old.values()), roads, ground)
    stations = stops(S, E, ground, a.osm, built["tracks"])
    pickle.dump(dict(built, halls=halls(S), boxes=boxes(S), stations=stations), open(a.osm / "rail.pkl", "wb"))
    write(S, stations, d["osm3s"]["timestamp_osm_base"][:10])


# ------------------------------------------------------------------ tunnels, viaducts and the posts under them
HALF = dict(mrt=2.35, lrt=1.75)    # from the middle of a track to the edge of the deck that carries it
EDGE = dict(mrt=1.68, lrt=1.45)    # and to the edge of a platform


def mouths(S):
    """Where the cover over each tunnel begins: as soon as the rails are down at the level of the ground."""
    for v in S:
        up, c = v.z - v.g, v.dig.copy()
        for a, b, on in list(spans(v.dig)):
            if not on:
                continue
            i, k = a, b - 1
            if a:
                while i < k and up[i] > 0.7:
                    c[i] = False
                    i += 1
                while i > 0 and up[i - 1] < 0.7:
                    i -= 1
                    c[i] = True
            if b < len(c):
                while k > i and up[k] > 0.7:
                    c[k] = False
                    k -= 1
                while k + 1 < len(c) and up[k + 1] < 0.7:
                    k += 1
                    c[k] = True
        v.cover = c


class Track:
    """An open track to build: points, heights, and whose it is."""

    def __init__(self, p, z, kind, main):
        self.p, self.z, self.kind, self.main = p, z, kind, main
        self.d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        t = np.gradient(p, axis=0)
        t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        self.left = np.column_stack([-t[:, 1], t[:, 0]])


def structures(S, old, roads, ground):
    """Every open track once, then the decks that carry them: tracks side by side share one."""
    T, have = [], []

    def add(p, z, kind, main):
        """Adds the parts of a track that aren't there yet."""
        fresh = np.ones(len(p), bool)
        if have:
            far, _ = cKDTree(np.vstack(have)).query(p, distance_upper_bound=1.2)
            fresh = ~np.isfinite(far)
        for a, b, on in spans(fresh):
            if on and b - a > 2:
                a, b = max(0, a - 1), min(len(p), b + 1)
                T.append(Track(p[a:b], z[a:b], kind, main))
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        q = np.arange(0, s[-1], 1.0)
        have.append(np.column_stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]))
    for v in S:
        for a, b, on in spans(~v.cover):
            if on and b - a > 2:
                b = min(len(v.d), b + 1)
                add(v.p[max(0, a - 1):b], v.z[max(0, a - 1):b], v.line["kind"], True)
    mains = np.vstack([t.p for t in T])
    high = np.concatenate([t.z for t in T])
    tree = cKDTree(mains)
    extra = 0
    for k in old:  # sidings and crossovers between the main tracks sit at the same height as they do
        if k["yard"] and k["name"] == "" and k["z"].max() < 3 or k["kind"] not in ("subway", "light_rail", "monorail"):
            continue
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(k["p"], axis=0).T))])
        if s[-1] < 30:
            continue
        q = np.linspace(0, s[-1], max(4, round(s[-1] / 12)) + 1)
        p = np.column_stack([np.interp(q, s, k["p"][:, 0]), np.interp(q, s, k["p"][:, 1])])
        far, i = tree.query(p)
        if np.mean(far < 14) > 0.85:
            before = len(T)
            add(p, high[i], "mrt" if k["kind"] == "subway" else "lrt", False)
            extra += len(T) - before
    print("open tracks:", len(T), "of which sidings", extra, round(sum(t.d[-1] for t in T) / 1000, 1), "km")

    # A section across the line at every point: which tracks lie beside this one, near enough to share a deck?
    P, Z = np.vstack([t.p for t in T]), np.concatenate([t.z for t in T])
    own, idx = np.concatenate([np.full(len(t.p), i) for i, t in enumerate(T)]), np.concatenate([np.arange(len(t.p)) for t in T])
    tree, decks = cKDTree(P), []
    for i, t in enumerate(T):
        h, rows = HALF[t.kind], []
        for j in range(len(t.p)):
            o, n = t.p[j], t.left[j]
            tan = np.array([n[1], -n[0]])
            off = {i: 0.0}
            for k in tree.query_ball_point(o, 30):
                q = own[k]
                if q == i or q in off or abs(Z[k] - t.z[j]) > 2.5:
                    continue
                u, m = T[q], idx[k]
                for a in (m - 1, m):  # where this other track crosses the line across ours
                    if 0 <= a < len(u.p) - 1:
                        e, f = (u.p[a] - o) @ tan, (u.p[a + 1] - o) @ tan
                        if (e <= 0) != (f <= 0):
                            c = u.p[a] + (u.p[a + 1] - u.p[a]) * (e / (e - f))
                            off[q] = float((c - o) @ n)
                            break
            order = sorted((w, q) for q, w in off.items())
            at = next(k for k, (_, q) in enumerate(order) if q == i)
            a = b = at
            while a > 0 and order[a][0] - order[a - 1][0] < 7.2:
                a -= 1
            while b + 1 < len(order) and order[b + 1][0] - order[b][0] < 7.2:
                b += 1
            group = tuple(sorted(q for _, q in order[a:b + 1]))
            rows.append((group, order[b][0] + h, order[a][0] - h))
        j = 0
        while j < len(rows):
            k = j
            while k + 1 < len(rows) and rows[k + 1][0] == rows[j][0]:
                k += 1
            if min(rows[j][0]) == i:  # the first of the tracks sharing a deck builds it
                e = min(len(rows) - 1, k + 1)
                r = list(range(max(0, j), e + 1))
                L = np.array([t.p[m] + t.left[m] * (rows[m][1] if m <= k else rows[k][1]) for m in r])
                R = np.array([t.p[m] + t.left[m] * (rows[m][2] if m <= k else rows[k][2]) for m in r])
                if len(r) > 1:
                    decks.append(dict(l=L, r=R, z=t.z[r], kind=t.kind, start=j == 0, end=k == len(rows) - 1))
            j = k + 1
    # posts, kept off the roads
    low = [(LineString(r["p"]), r["w"] / 2) for r in roads if r["rank"] >= 1 and r["z"].max() < 1.5]
    ltree, posts, lost = STRtree([ln for ln, _ in low]), [], 0
    for q in decks:
        mid = (q["l"] + q["r"]) / 2
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(mid, axis=0).T))])
        every = 34.0 if q["kind"] == "mrt" else 26.0
        n = max(1, round(s[-1] / every))
        for d in (np.arange(n) + 0.5) * s[-1] / n:
            for nudge in (0, 3, -3, 6, -6, 9, -9, 12, -12):
                e = d + nudge
                if not 0 <= e <= s[-1]:
                    continue
                x, y, z = np.interp(e, s, mid[:, 0]), np.interp(e, s, mid[:, 1]), np.interp(e, s, q["z"])
                o = Point(x, y)
                if not any(low[k][0].distance(o) < low[k][1] + 1.6 for k in ltree.query(o.buffer(20))):
                    break
            else:
                lost += 1
                continue
            if z - float(ground(np.array([x]), np.array([y]))[0]) < 4.2:
                continue
            k = min(len(mid) - 2, int(np.searchsorted(s, e, "right")) - 1)
            t = mid[k + 1] - mid[k]
            wide = float(np.interp(e, s, np.hypot(*(q["l"] - q["r"]).T)))
            posts.append((x, y, math.atan2(t[1], t[0]), z, wide, q["kind"]))
    print(f"decks: {len(decks)}, {sum(np.hypot(*np.diff((q['l'] + q['r']) / 2, axis=0).T).sum() for q in decks) / 1000:.1f} km, widest {max(np.hypot(*(q['l'] - q['r']).T).max() for q in decks):.1f} m; posts {len(posts)}, {lost} left out over wide roads")
    return dict(decks=decks, tracks=[dict(p=t.p, z=t.z, kind=t.kind, main=t.main) for t in T], posts=posts)


# ------------------------------------------------------------------ stations
def stops(S, E, ground, osm, tracks):
    """One entry for each station name, however many lines meet there."""
    middle = STRtree([LineString(k["p"]) for k in tracks])
    names, st = {}, {}
    for (kind, _), e in E.items():
        t = e.get("tags", {})
        if kind == "node" and t.get("railway") in ("station", "stop") and t.get("name") and (t.get("name:ta") or t.get("name:tam")):
            w = re.sub(r"\s*[（(].*[)）]", "", t.get("name:ta") or t["name:tam"]).strip()
            q = names.setdefault(clean(t["name"]), {})
            q[w] = q.get(w, 0) + 1
    for v in S:
        for q in v.stops:
            i = min(len(v.d) - 1, round(q["d"] / v.d[1]))
            s = st.setdefault(q["name"], dict(name=q["name"], at=[], lines=[], exits=[]))
            code = v.codes.get(q["name"]) if not (v.line["id"] == "EW" and "Changi" in (v.to + v.stops[0]["name"]) and q["name"] in CODES["CG"]) else CODES["CG"][q["name"]]
            q.update(i=i, code=code, up=not v.cover[i], p=v.p[i], z=float(v.z[i]))
            s["at"].append(v.p[i])
            if code not in s["lines"]:
                s["lines"].append(code)
    order = [q["id"] for q in LINES] + ["CG", "ST", "SE", "SW", "PT", "PE", "PW"]
    said_ = json.load(open(osm / "station-names.json", encoding="utf8"))
    wiki = {re.sub(r"\s+(MRT|LRT|MRT/LRT)?\s*(interchange )?station.*$", "", k, flags=re.I).lower(): re.sub(r"\s*(தொடருந்து|தொடர்வண்டி|ரயில்|ரெயில்|எம்ஆர்டி|இலகு கடவு)[^,]*நிலையம்$|\s*நிலையம்$", "", w).strip() for k, w in said_["ta"].items() if re.search(r"\b(MRT|LRT)\b|^Marina Bay ", k)}
    for n, s in st.items():
        s["x"], s["y"] = (float(c) for c in np.mean(s["at"], axis=0))
        s["codes"] = sorted(s.pop("lines"), key=lambda c: order.index(c[:2]))
        s["zh"] = next((said_["zh"][c] for c in s["codes"] if said_["zh"].get(c)), NEW_ZH.get(n, ""))
        w = names.get(n)
        s["ta"] = TA[n] if n in TA else max(w, key=w.get) if w else wiki.get(n.lower(), "")
    # exits: LTA's own list, and the map's for stations too new to be on it. They belong to the station they name.
    P = [(np.array(s["at"]), s) for s in st.values()]
    upper = {re.sub(r"[^A-Z0-9]", "", n.upper()): n for n in st} | {c: n for n, s in st.items() for c in s["codes"]}
    found = []
    for f in json.load(open(osm / "exits.geojson", encoding="utf8"))["features"]:
        t, (lon, lat, *_) = f["properties"], f["geometry"]["coordinates"]
        label = re.sub(r" (MRT|LRT) STATION.*$", "", t["STATION_NA"]).strip()
        n = upper.get(re.sub(r"[^A-Z0-9]", "", label)) or next((upper[c] for c in re.findall(r"[A-Z]{2}\d+", label) if c in upper), None)
        found.append((int("LRT" in t["STATION_NA"]), t["EXIT_CODE"].replace("Exit", "").strip(), xy([lon], [lat])[0], n, t["STATION_NA"]))
    for (kind, _), e in E.items():
        t = e.get("tags", {})
        if kind == "node" and t.get("railway") == "subway_entrance" and t.get("ref") and "construction" not in t:
            found.append((2, t["ref"], xy([e["lon"]], [e["lat"]])[0], next((n for n in st if t.get("name", "").startswith(n)), None), t.get("name", "")))
    lost = set()
    for kind, ref, o, said, label in sorted(found, key=lambda q: q[0]):
        d, n = min((float(np.min(np.hypot(*(p - o).T))), s["name"]) for p, s in P)
        if said and float(np.min(np.hypot(*(np.array(st[said]["at"]) - o).T))) < 700:
            n = said
        elif kind != 2 or d > 300:
            lost.add(label)
            continue
        have = st[n]["exits"]
        if not (kind == 2 and any(x[3] != 2 for x in have)) and not any(x[0] == ref for x in have):
            have.append([ref, round(float(o[0]), 1), round(float(o[1]), 1), kind])
    print("exits that fit no station:", sorted(lost)[:12])
    for s in st.values():
        s["exits"] = [x[:3] for x in sorted(s["exits"], key=lambda x: (x[0].isdigit(), int(x[0]) if x[0].isdigit() else 0, x[0]))]
    # platforms: which side of each track, how wide, and which track shares it
    for v in S:
        for q in v.stops:
            i = q["i"]
            t = v.p[min(len(v.p) - 1, i + 1)] - v.p[max(0, i - 1)]
            t = t / np.hypot(*t)
            left = np.array([-t[1], t[0]])
            best = None
            for n, u in enumerate(S):
                if u is v or u.line is not v.line:
                    continue
                for r in u.stops:
                    if r["name"] == q["name"]:
                        off = float((r["p"] - q["p"]) @ left)
                        between = LineString([q["p"] + (r["p"] - q["p"]) * c for c in (0.2, 0.8)])  # a third track in the middle makes it two platforms
                        if 3.0 < abs(off) < (26 if len(middle.query(between, predicate="intersects")) else 34) and abs(r["z"] - q["z"]) < 3 and (best is None or abs(off) < abs(best[0])):
                            best = (off, n, r)
            side = {"left": 1, "right": -1}.get(q["side"].split(";")[0], 0)
            if not side:  # not mapped: an island if there's room for one between the tracks. On their own, most open on the right
                side = -1 if not best else (1 if best[0] > 0 else -1) * (1 if abs(best[0]) > 7 else -1)
            q["way"] = side
            shared = best and abs(best[0]) > 6.5 and (best[0] > 0) == (side > 0)
            q["mate"], q["wide"] = (best[1], abs(best[0]) - 2 * EDGE[v.line["kind"]]) if shared else (-1, 5.0 if best else 7.0)
            q["mateD"] = best[2]["d"] if shared else 0.0
            q["pass"] = round(best[0], 1) if best else 0.0  # where the other track is, if there's one alongside
    worst = (0, "")
    for v in S:  # both sides of an island have to agree that it is one
        for q in v.stops:
            if q["mate"] >= 0:
                r = min((r for r in S[q["mate"]].stops if r["name"] == q["name"]), key=lambda r: abs(r["d"] - q["mateD"]))
                q["wide"] = max(3.0, q["wide"])
                if r["mate"] < 0:
                    q["mate"], q["wide"] = -1, min(6.0, q["wide"] - 0.2)
                    continue
                # Trains stop opposite each other: meet halfway if the map has them apart.
                u, i = S[q["mate"]], min(len(v.p) - 2, q["i"])
                t = v.p[i + 1] - v.p[i]
                j = min(len(u.p) - 2, r["i"])
                where = lambda w, d: np.array([np.interp(d % w.length if w.loop else d, w.d, c) for c in w.p.T])
                e = float((where(u, r["d"]) - where(v, q["d"])) @ t / np.hypot(*t))
                way = 1 if (u.p[j + 1] - u.p[j]) @ t > 0 else -1
                worst = max(worst, (abs(e), q["name"]))
                if 1 < abs(e) < 130:
                    q["d"] = (q["d"] + e / 2) % v.length
                    r["d"] = (r["d"] - way * e / 2) % u.length
    for v in S:
        for q in v.stops:
            if q["mate"] >= 0:
                q["mateD"] = min((r["d"] for r in S[q["mate"]].stops if r["name"] == q["name"]), key=lambda d: abs(d - q["mateD"]))
    print("stops opposite each other were at most this far apart:", worst)
    kinds = {}
    for v in S:
        for q in v.stops:
            k = ("up" if q["up"] else "under", "island" if q["mate"] >= 0 else "side")
            kinds[k] = kinds.get(k, 0) + 1
    print(len(st), "stations", kinds, "| exits", sum(len(s["exits"]) for s in st.values()), "| none at", [n for n, s in st.items() if not s["exits"]][:40])
    print("no Chinese name:", [n for n, s in st.items() if not s["zh"]], "| no Tamil:", [n for n, s in st.items() if not s["ta"]])
    print("sides mapped:", sum(bool(q["side"]) for v in S for q in v.stops), "of", sum(len(v.stops) for v in S))
    return list(st.values())


def boxes(S):
    """The concrete covers over the first stretch of each tunnel, from its mouth until it's under the ground."""
    out, seen = [], []
    for v in S:
        step = v.d[1]
        for a, b, on in spans(v.cover):
            for i, way in ((a, 1), (b - 1, -1)) if on else ():
                if not 0 < i < len(v.d) - 1 or any(np.hypot(*(v.p[i] - q)) < 3 for q in seen):
                    continue
                k = i
                while a <= k < b and v.z[k] + 5.7 > v.g[k] - 0.3 and abs(k - i) * step < 420:
                    k += way
                k = min(max(k, a), b - 1)
                r = np.arange(i, k + way, way)
                if len(r) < 2:
                    continue
                seen.append(v.p[i])
                p = v.p[r]
                t = np.gradient(p, axis=0)
                t /= np.hypot(*t.T)[:, None]
                left = np.column_stack([-t[:, 1], t[:, 0]])
                half = 2.75 if v.line["kind"] == "mrt" else 2.1
                out.append(dict(kind=v.line["kind"], l=p + left * half, r=p - left * half, z=v.z[r]))
                print(f"tunnel mouth: {v.line['id']} to {v.to} at {v.d[i]:.0f} m, {min(v.stops, key=lambda q: abs(q['d'] - v.d[i]))['name']}, box {len(r) * step:.0f} m, x {v.p[i][0]:.0f} y {v.p[i][1]:.0f}")
    return out


def halls(S):
    """The platforms and roofs of the stations in the open. Tracks that run side by side through a station share a roof."""
    groups = {}
    for n, v in enumerate(S):
        for q in v.stops:
            if q["up"]:
                groups.setdefault(q["name"], []).append((v, q))
    out = []
    for name, rest in groups.items():
        while rest:
            v, q = rest.pop(0)
            half = v.line["cars"] * v.line["car"] / 2 + 2.5
            s = np.linspace(q["d"] - half, q["d"] + half, max(4, round(half / 4)) + 1)
            at = lambda u, d: np.column_stack([np.interp(np.mod(d, u.length) if u.loop else d, u.d, c) for c in (u.p[:, 0], u.p[:, 1], u.z)])
            o = at(v, s)
            t = np.gradient(o[:, :2], axis=0)
            t /= np.hypot(*t.T)[:, None]
            left = np.column_stack([-t[:, 1], t[:, 0]])

            def beside(u, r):
                """How far to the left another track runs, all along this one."""
                w = at(u, np.linspace(r["d"] - half - 14, r["d"] + half + 14, 120))
                off = []
                for k in range(len(o)):
                    e = (w[:, :2] - o[k, :2]) @ t[k]
                    j = np.nonzero(np.diff(np.sign(e)))[0]
                    if not len(j):
                        off.append(np.nan)
                        continue
                    a = w[j[0], :2] + (w[j[0] + 1, :2] - w[j[0], :2]) * (e[j[0]] / (e[j[0]] - e[j[0] + 1]))
                    off.append(float((a - o[k, :2]) @ left[k]))
                off = np.array(off)
                good = np.isfinite(off)
                return np.interp(s, s[good], off[good]) if good.sum() > 2 else None
            here, tracks = [(v, q, np.zeros(len(s)), 1)], [np.zeros(len(s))]
            for u, r in list(rest):
                if abs(r["z"] - q["z"]) > 3 or np.hypot(*(r["p"] - q["p"])) > 60:
                    continue
                off = beside(u, r)
                if off is None or np.abs(off).max() > 34:
                    continue
                k = min(len(u.p) - 2, r["i"])
                here.append((u, r, off, 1 if (u.p[k + 1] - u.p[k]) @ t[len(t) // 2] > 0 else -1))
                rest.remove((u, r))
                if min(np.abs(w - off).mean() for w in tracks) > 1.5:
                    tracks.append(off)
            edge, plats = EDGE[v.line["kind"]], []
            for u, r, off, way in here:
                side = r["way"] * way  # which side of the first track's direction
                a = off + side * edge
                mate = next((w for x, y, w, _ in here if r["mate"] >= 0 and x is S[r["mate"]]), None)
                b = mate - side * edge if mate is not None else off + side * (edge + r["wide"])
                L, R, gates = (b, a, 2) if side > 0 else (a, b, 1)
                gates = 3 if mate is not None else gates
                same = next((p for p in plats if np.abs(p[1] - L).mean() < 1.5 and np.abs(p[2] - R).mean() < 1.5), None)
                if same:
                    same[0] |= gates
                elif (L - R).min() > 1.5:
                    plats.append([gates, L, R])
            top = np.max([w + 2.6 for w in tracks] + [p[1] + 0.8 for p in plats], axis=0)
            low = np.min([w - 2.6 for w in tracks] + [p[2] - 0.8 for p in plats], axis=0)
            on = lambda w: o[:, :2] + left * w[:, None]
            out.append(dict(name=name, kind=v.line["kind"], z=o[:, 2], l=on(top), r=on(low), plats=[(g, on(L), on(R)) for g, L, R in plats], tracks=len(tracks)))
    print("raised halls:", len(out), "| widest", sorted(((round(float(np.hypot(*(h["l"] - h["r"]).T).max()), 1), h["name"], h["tracks"], [p[0] for p in h["plats"]]) for h in out), reverse=True)[:14])
    return out


# The ten stops of the journey: the train that gets there, and the last stretch of it.
RIDES = {
    "preschool": ("NE", "Punggol Coast", "Sengkang", "Punggol"), "primary": ("PG", "West Loop", "Punggol", "Soo Teck"), "secondary": ("NS", "Marina South Pier", "Bishan", "Toa Payoh"),
    "jc": ("TE", "Woodlands North", "Bayshore", "Siglap"), "polytechnic": ("DT", "Sungei Bedok", "Bedok North", "Bedok Reservoir"), "ite": ("NS", "Marina South Pier", "Yio Chu Kang", "Ang Mo Kio"),
    "university": ("EW", "Tuas Link", "Boon Lay", "Pioneer"), "research": ("CC", "Clockwise loop", "Kent Ridge", "one-north"), "alumni": ("CC", "Prince Edward Road", "Dhoby Ghaut", "Esplanade"), "adult": ("EW", "Pasir Ris", "Aljunied", "Paya Lebar"),
    "overseas": ("EW", "Tanah Merah", "Changi Airport", "Expo"),  # after flying in
}


def train_rides(services, stations):
    """Which service each ride of the story takes, and where on it you get on and off."""
    rides = {}
    for k, (line, to, a, b) in RIDES.items():
        for n, v in enumerate(services):
            names = [stations[s[0]] for s in v["stops"]]
            if v["line"] == line and v["to"] == to and a in names and b in names and 0 < (names.index(b) - names.index(a)) % len(names) < 3:
                rides[k] = [n, names.index(a), names.index(b)]
                break
        else:
            raise SystemExit(f"{k}: no train from {a} to {b}")
    return rides


def write(S, stations, day):
    index = {s["name"]: i for i, s in enumerate(stations)}
    services, body = [], []
    for v in S:
        q = np.column_stack([np.round(v.p * 100), np.round(v.z * 100), np.round(v.g * 100)]).astype(np.int64)
        assert len(q) < 65535
        # What changes from one step to the next hardly changes itself, so that packs small.
        step = np.diff(q, axis=0)
        bend = np.diff(step, axis=0, prepend=0)
        assert np.abs(bend).max() < 32767
        body.append(struct.pack("<4i", *q[0]) + bend.astype("<i2").T.tobytes() + np.packbits(v.cover, bitorder="little").tobytes())
        services.append(dict(line=v.line["id"], to=v.to, n=len(q), step=round(float(v.d[1]), 5), loop=v.loop, stops=[
            [index[r["name"]], r["code"], round(r["d"], 1), r["way"], r["letter"], round(r["wide"], 1), r["mate"], round(r["mateD"], 1), r["pass"], int(r["up"]), "|".join("".join({"stairs": "s", "escalator": "e", "lift": "l"}.get(x, "") for x in g) for g in r["gates"])] for r in v.stops]))
    rides = train_rides(services, [s["name"] for s in stations])
    out = dict(asOf=day, lines=[{k: q[k] for k in ("id", "name", "color", "cars", "every", "auto", "kind", "car", "speed")} for q in LINES], services=services, rides=rides,
               stations=[dict(n=s["name"], zh=s["zh"], ta=s["ta"], c=s["codes"], x=round(s["x"], 1), y=round(s["y"], 1), e=s["exits"]) for s in stations])
    (OUT / "rail.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    (OUT / "rail.z").write_bytes(zlib.compress(b"".join(body), 9))
    print("rides:", {k: f"{S[n].line['id']} {S[n].stops[i]['name']} to {S[n].stops[j]['name']}, {(S[n].stops[j]['d'] - S[n].stops[i]['d']) % S[n].length:.0f} m" for k, (n, i, j) in rides.items()})
    print("rail.json", round((OUT / "rail.json").stat().st_size / 1000), "kB, rail.z", round((OUT / "rail.z").stat().st_size / 1000), "kB, as of", day)


def plot(S, out):
    from PIL import Image, ImageDraw
    out.mkdir(parents=True, exist_ok=True)
    for v in S:
        W, H, k = 2400, 420, 4.0
        im = Image.new("RGB", (W, H), "white")
        dr = ImageDraw.Draw(im)
        X, base = lambda d: 10 + d / v.length * (W - 20), 260
        Y = lambda z: base - z * k
        for z in range(-40, 61, 10):
            dr.line([(0, Y(z)), (W, Y(z))], fill="#eee")
        dr.line([(X(q), Y(z)) for q, z in zip(v.d, v.g)], fill="#7a9a5a", width=2)
        for i, j, on in spans(v.dig):
            dr.line([(X(q), Y(z)) for q, z in zip(v.d[i:j + 1], v.z[i:j + 1])], fill="#884422" if on else "#1060c0", width=3)
        for n, q in enumerate(v.stops):
            dr.line([(X(q["d"]), 0), (X(q["d"]), H)], fill="#ddb")
            dr.text((X(q["d"]) + 2, 4 + 11 * (n % 3)), q["name"], fill="black")
        dr.text((10, H - 14), f"{v.line['id']} to {v.to}", fill="black")
        im.save(out / f"{v.line['id']}-{v.to.replace(' ', '')}-{v.rel}.png")


if __name__ == "__main__":
    main()
