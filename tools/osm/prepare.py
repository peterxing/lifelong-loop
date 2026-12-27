#!/usr/bin/env python3
"""Step 3 of the map: decide what everything is and how high it stands, then deal it out to tiles.

    py tools\\osm\\prepare.py --sg sg.pkl --terrain terrain.npz --hdb hdb.csv --landmarks landmarks.json --out <folder>

Writes one input file per 2 km tile for build_city.py, plus world.pkl with the road network,
bus stops and places that the game itself needs.
"""
import argparse
import csv
import hashlib
import heapq
import json
import math
import pickle
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree

X0, Y0, X1, Y1, TILE = -26000, -18000, 30000, 16000, 2000

# ---------------------------------------------------------------- roads
LANES = dict(motorway=4, trunk=3, primary=3, secondary=2, tertiary=2, unclassified=2, residential=2, living_street=1, service=1, busway=1,
             motorway_link=2, trunk_link=2, primary_link=1, secondary_link=1, tertiary_link=1, road=2)
RANK = dict(motorway=9, trunk=8, primary=7, secondary=6, tertiary=5, motorway_link=8, trunk_link=7, primary_link=6, secondary_link=5, tertiary_link=5, busway=5,
            unclassified=4, residential=3, living_street=2, road=3, service=1)
WALKS = ("footway", "path", "pedestrian", "steps", "cycleway", "track", "bridleway")
BIG = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "busway", "unclassified"}

ABBR = {"AVE": "AVENUE", "ST": "STREET", "RD": "ROAD", "DR": "DRIVE", "CRES": "CRESCENT", "CL": "CLOSE", "PL": "PLACE", "NTH": "NORTH", "STH": "SOUTH", "CTRL": "CENTRAL",
        "BT": "BUKIT", "JLN": "JALAN", "LOR": "LORONG", "TG": "TANJONG", "UPP": "UPPER", "KG": "KAMPONG", "GDNS": "GARDENS", "HTS": "HEIGHTS", "TER": "TERRACE", "PK": "PARK",
        "MKT": "MARKET", "C'WEALTH": "COMMONWEALTH", "ST.": "SAINT", "SQ": "SQUARE", "CTR": "CENTRE", "IND": "INDUSTRIAL", "EST": "ESTATE", "LN": "LANE", "WK": "WALK", "BLVD": "BOULEVARD"}


def num(v, default=None):
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(v)) if v is not None else None
    return float(m.group(1)) if m else default


def seed(*parts):
    return int.from_bytes(hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=4).digest(), "little") / 2 ** 32


class Ground:
    def __init__(self, path):
        z = np.load(path)
        self.h, self.x0, self.y0, self.c = z["h"], float(z["x0"]), float(z["y0"]), float(z["cell"])

    def __call__(self, x, y):
        """Height on the same triangles the terrain mesh uses (each cell split from SW to NE)."""
        fx = np.clip((np.asarray(x, float) - self.x0) / self.c, 0, self.h.shape[1] - 1.001)
        fy = np.clip((np.asarray(y, float) - self.y0) / self.c, 0, self.h.shape[0] - 1.001)
        i, j = fx.astype(int), fy.astype(int)
        u, v = fx - i, fy - j
        a, b, c, d = self.h[j, i], self.h[j, i + 1], self.h[j + 1, i], self.h[j + 1, i + 1]
        return np.where(u >= v, a + (b - a) * u + (d - b) * v, a + (d - c) * u + (c - a) * v)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def deck_heights(ways, is_up, level_of, ramp, may_ramp, reach):
    """How high each node of a network stands above the ground.

    ways: list of (points, node ids, tags). Bridges are lifted; the ways that lead up to them ramp
    gently until they meet a side street, or for `reach` metres. Returns {node id: metres}.
    """
    adj, touch = defaultdict(list), defaultdict(set)
    for w, (pts, refs, tags) in enumerate(ways):
        up = is_up(tags)
        seg = np.hypot(*np.diff(pts, axis=0).T)
        for i in range(len(refs) - 1):
            adj[refs[i]].append((refs[i + 1], float(seg[i]), w))
            adj[refs[i + 1]].append((refs[i], float(seg[i]), w))
        for r in refs:
            touch[r].add("up" if up else ("ramp" if may_ramp(tags) else "side"))
    want, count = defaultdict(float), Counter()
    for pts, refs, tags in ways:
        if is_up(tags):
            for r in refs:
                want[r] = max(want[r], level_of(tags))
    # Spread out from the bridges along ramp-able ways, up to `reach`.
    zone, heap = {}, [(0.0, r) for r in want]
    heapq.heapify(heap)
    while heap:
        d, r = heapq.heappop(heap)
        if r in zone:
            continue
        zone[r] = d
        if d > 0 and "side" in touch[r]:
            continue
        for q, l, w in adj[r]:
            if q not in zone and d + l <= reach and (is_up(ways[w][2]) or may_ramp(ways[w][2])):
                heapq.heappush(heap, (d + l, q))
    # Ground nodes: the outer edge of that zone, side streets, and free ends.
    base, heap = {}, []
    for r in zone:
        edge = any(q not in zone for q, _, _ in adj[r])
        if (zone[r] > 0 and ("side" in touch[r] or edge)) or (zone[r] == 0 and (edge or "side" in touch[r])):
            heap.append((0.0, r))
    heapq.heapify(heap)
    while heap:
        d, r = heapq.heappop(heap)
        if r in base:
            continue
        base[r] = d
        for q, l, w in adj[r]:
            if q in zone and q not in base:
                heapq.heappush(heap, (d + l, q))
    # Carry each bridge's level outwards, then ramp by distance from the ground.
    level, heap = {}, [(-v, r) for r, v in want.items()]
    heapq.heapify(heap)
    while heap:
        v, r = heapq.heappop(heap)
        if r in level:
            continue
        level[r] = -v
        for q, l, w in adj[r]:
            if q in zone and q not in level:
                heapq.heappush(heap, (v + l * 0.004, q))
    return {r: float(level.get(r, 0) * smooth(base.get(r, 1e9) / ramp)) for r in zone}


# ---------------------------------------------------------------- buildings
def street_key(s):
    words = re.sub(r"[^A-Z0-9'. ]", " ", s.upper()).split()
    if words and words[0] == "ST" and len(words) > 1:
        words[0] = "SAINT"
    return " ".join(ABBR.get(w, w) for w in words).replace(".", "").replace("'", "")


def classify(t, area, hdb, zone):
    b = t.get("building", "yes")
    am = t.get("amenity", "")
    if hdb:
        if hdb["multistorey_carpark"] == "Y":
            return "carpark"
        if hdb["residential"] == "Y":
            return "hdb"
        return "shop_block" if hdb["commercial"] == "Y" or hdb["market_hawker"] == "Y" else "public"
    if b in ("house", "detached", "semidetached_house", "bungalow", "terrace", "villa", "farm"):
        return "house"
    if b in ("roof", "carport", "canopy", "shelter") or t.get("location") == "roof":
        return "roof"
    if b in ("school", "kindergarten", "college", "university") or am in ("school", "kindergarten", "college", "university", "childcare", "library") or zone in ("school", "college", "university", "kindergarten"):
        return "school"
    if b in ("industrial", "warehouse", "factory", "hangar", "manufacture", "data_center", "storage_tank", "utility", "substation"):
        return "tank" if b == "storage_tank" else "industrial"
    if b in ("office",) or t.get("office"):
        return "office"
    if b in ("retail", "supermarket", "mall", "commercial", "kiosk", "transportation", "train_station") or t.get("shop"):
        return "station" if b == "train_station" else "mall"
    if b in ("hotel", "dormitory"):
        return "condo"
    if b in ("parking", "garage", "garages"):
        return "carpark"
    if b in ("temple", "church", "mosque", "cathedral", "chapel", "shrine", "religious", "civic", "public", "hospital", "government", "museum", "community_centre") or am in ("place_of_worship", "hospital", "community_centre"):
        return "public"
    if b == "construction":
        return "site"
    if b in ("apartments", "residential"):
        return "condo" if area > 220 or num(t.get("building:levels"), 0) > 4 else "house"
    if zone == "industrial":
        return "industrial"
    if zone in ("commercial", "retail"):
        return "mall" if area > 900 else "shophouse"
    if zone == "residential":
        return "house" if area < 420 else "condo"
    return "generic"


FLOOR = dict(hdb=2.8, condo=3.1, house=3.2, shophouse=3.6, office=4.0, mall=4.6, industrial=5.0, school=3.6, public=4.0, carpark=2.9, shop_block=3.6, generic=3.3, station=5.0, roof=3.4, site=3.2, tank=12, row=3.6)


def height_of(cls, t, area, hdb, rnd):
    h = num(t.get("height"))
    if h and h > 1:
        return h
    lv = num(t.get("building:levels"))
    if hdb and num(hdb["max_floor_lvl"], 0) > 0:
        lv = num(hdb["max_floor_lvl"])
    if lv and lv > 0:
        return lv * FLOOR[cls] + (1.0 if cls == "hdb" else 0.4)
    guess = dict(hdb=12, condo=5 if area < 500 else 10, house=2 + (rnd > .55), shophouse=2 + (rnd > .5), office=8, mall=2 + (area > 2500), industrial=1.6 + 1.6 * (area > 2000) + rnd,
                 school=4 if area > 350 else 2, public=2.4, carpark=4 if area > 900 else 1, shop_block=2, generic=2 + (area > 1500), station=2, roof=1, site=2 + 4 * rnd, tank=1)[cls]
    return guess * FLOOR[cls]


def hold_up(items):
    """Some towers are mapped only from the tenth floor up. Bring anything that hangs in the air down to what's below it.

    A part is held up if something under it, or right beside it, stands on the ground and reaches its lowest floor.
    """
    tree = STRtree([b["poly"] for b in items])
    held = [b["z0"] < 2.5 for b in items]
    wait = sorted((k for k in range(len(items)) if not held[k]), key=lambda k: items[k]["z0"])
    near = {k: [int(q) for q in tree.query(items[k]["poly"].buffer(0.6), predicate="intersects") if q != k] for k in wait}
    moved = 0
    while wait:
        left = []
        for k in wait:
            z = items[k]["z0"]
            if any(held[q] and items[q]["z0"] < z + 0.5 and items[q]["h"] > z - 1.5 for q in near[k]):
                held[k] = True
            else:
                left.append(k)
        if len(left) == len(wait):
            k = left.pop(0)
            p = items[k]["poly"]
            under = [items[q]["h"] for q in near[k] if held[q] and items[q]["h"] < items[k]["z0"] and items[q]["poly"].intersection(p).area > 0.3 * p.area]
            items[k]["z0"] = max(under, default=0.0)
            held[k] = True
            moved += 1
        wait = left
    return moved


def low_roads(roads, rank=2):
    """Pieces of ordinary road at ground level, as (line, half the width, rank)."""
    out = []
    for r in roads:
        if r["rank"] >= rank and not r["covered"]:
            up = np.maximum(r["z"][:-1], r["z"][1:]) > 0.3
            out += [(LineString(r["p"][k:k + 2]), r["w"] / 2, r["rank"]) for k in range(len(up)) if not up[k]]
    return out


def on_roads(shapes, roads, room, rank=2):
    """For each shape that a road touches: the indexes of the road pieces. Also those pieces, as lines, strips and ranks."""
    low = low_roads(roads, rank)
    lines = np.array([ln for ln, *_ in low])
    strips = shapely.buffer(lines, np.array([h for _, h, _ in low]) + room, quad_segs=3)
    hit = defaultdict(list)
    for road, k in zip(*STRtree(shapes).query(strips, predicate="intersects")):
        hit[int(k)].append(int(road))
    return hit, lines, strips, np.array([k for *_, k in low])


def pieces(g, least=8):
    """The polygons in a shape, without slivers."""
    gs = [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]
    return [q for q in gs if q.area > least and not q.buffer(-0.6).is_empty]


def make_way(items, roads, tracks):
    """Open up the buildings that stand across a street.

    Stations and malls really do bridge the road, but the map often has a single outline for the lot, which would
    put a wall across it. So the ground floor gets a gap for the road, and the floors above stay. Where a wall only
    leans into a main road, the road's guessed width is at fault, and the wall moves back.
    """
    raised = [LineString(t["p"]) for t in tracks if len(t["p"]) > 1 and t["z"].max() > 4]
    rails = STRtree(raised)
    for b in items:
        b["up"] = b["cls"] == "station" and len(rails.query(b["poly"], predicate="intersects")) > 0
    hit, lines, strips, rank = on_roads([b["poly"] for b in items], roads, 0.5)
    out, n = [], Counter()
    for k, b in enumerate(items):
        p, on = b["poly"], hit.get(k)
        if not on or b["cls"] == "roof" or b["z0"] > 4.4:
            out.append(b)
            continue
        p = p if p.is_valid else p.buffer(0)
        gap = shapely.union_all(strips[on])
        through = shapely.length(shapely.intersection(lines[on], p)).sum() > 3
        if through:
            gap = gap.buffer(1.2, quad_segs=2)  # room for a long bus to swing
        if b["up"]:
            b["gap"] = gap  # the platform is overhead already; only its foot has to move
            n["raised stations"] += 1
        elif through and b["cls"] == "station":
            n["underground stations left out"] += 1
            continue
        elif through and b["cls"] == "site":
            b["gap"], b["up"], b["h"] = gap, True, max(b["h"], 12.9)
            n["building sites put on stilts"] += 1
        elif through or (rank[on].max() >= 5 and p.intersection(gap).area > 12):
            out += [dict(b, poly=q) for q in pieces(p.difference(gap))]
            if through and b["h"] > 7.5 and b["z0"] < 1:
                out += [dict(b, poly=q, z0=5.2, cls="condo" if b["cls"] == "hdb" else b["cls"], blk="") for q in pieces(p.intersection(gap))]
            n["opened for a road" if through else "walls moved back"] += 1
            continue
        out.append(b)
    return out, dict(n)


def main():
    ap = argparse.ArgumentParser()
    for k in ("sg", "terrain", "hdb", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--landmarks")
    ap.add_argument("--preschools")
    ap.add_argument("--schools")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    d = pickle.load(open(a.sg, "rb"))
    ground = Ground(a.terrain)
    say = lambda *m: print(f"[{time.time() - t0:5.0f}s]", *m, flush=True)

    # ------------ roads: heights above ground
    uid = [-1]

    def dense(ways, test, step):
        """Add points along straight stretches, so a bridge can rise and fall between mapped points."""
        res = []
        for pts, refs, t in ways:
            if not test(t):
                res.append((pts, refs, t))
                continue
            P, R = [pts[0]], [refs[0]]
            for k in range(len(refs) - 1):
                n = int(math.hypot(*(pts[k + 1] - pts[k])) // step)
                for m in range(1, n + 1):
                    P.append(pts[k] + (pts[k + 1] - pts[k]) * m / (n + 1))
                    R.append(uid[0])
                    uid[0] -= 1
                P.append(pts[k + 1])
                R.append(refs[k + 1])
            res.append((np.array(P), R, t))
        return res

    def settle(ways, thick, z):
        """Keep the extra points only on ways that really leave the ground."""
        return [b if any(z.get(r, 0) > 0.25 for r in b[1]) else a for a, b in zip(ways, thick)]

    # Anything modelled by hand as a landmark is left out here, so the two don't overlap.
    replaced = set()
    if a.landmarks and Path(a.landmarks).exists():
        marks = json.load(open(a.landmarks, encoding="utf8"))
        for m in marks.values() if isinstance(marks, dict) else marks:
            replaced |= set(m.get("replaces", []))
    drive = [(w[1].astype(float), w[2], w[3]) for w in d["roads"] if w[3]["highway"] in LANES and w[3].get("tunnel") in (None, "no", "building_passage") and num(w[3].get("layer"), 0) >= 0 and w[3].get("indoor") != "yes"]
    lift = lambda t: 6.6 * max(1.0, num(t.get("layer"), 1) or 1)
    is_bridge = lambda t: t.get("bridge") not in (None, "no")
    thick = dense(drive, lambda t: is_bridge(t) or t["highway"] in BIG, 16)
    zr = deck_heights(thick, is_bridge, lambda t: min(lift(t), 22), 95, lambda t: t["highway"] in BIG, 130)
    drive = settle(drive, thick, zr)
    walk = [(w[1].astype(float), w[2], w[3]) for w in d["roads"] if w[3]["highway"] in WALKS and f"w{str(w[0]).lstrip('w')}" not in replaced and w[3].get("tunnel") in (None, "no", "building_passage", "covered") and num(w[3].get("layer"), 0) >= 0 and w[3].get("indoor") != "yes" and not (num(w[3].get("level"), 0) or 0) < 0]
    thick = dense(walk, lambda t: is_bridge(t) or t["highway"] == "steps", 6)
    zw = deck_heights(thick, is_bridge, lambda t: 5.6 if t["highway"] != "track" else 4, 26, lambda t: t["highway"] == "steps", 40)
    walk = settle(walk, thick, zw)
    rails = [(w[1].astype(float), w[2], w[3]) for w in d["rails"] if w[3]["railway"] in ("subway", "light_rail", "monorail", "rail") and w[3].get("tunnel") in (None, "no", "building_passage") and num(w[3].get("layer"), 0) >= 0]
    thick = dense(rails, lambda t: True, 25)
    zt = deck_heights(thick, is_bridge, lambda t: 9.5 if num(t.get("layer"), 1) < 2 else 13, 240, lambda t: True, 260)
    rails = settle(rails, thick, zt)
    say(f"roads {len(drive)}, paths {len(walk)}, rail {len(rails)}; raised nodes {sum(v > .3 for v in zr.values())} road, {sum(v > .3 for v in zw.values())} path, {sum(v > .3 for v in zt.values())} rail")

    def lanes_of(t):
        n = num(t.get("lanes"))
        return int(max(1, min(n or LANES[t["highway"]] * (1 if t.get("oneway") == "yes" or t["highway"] not in ("primary", "secondary", "trunk") else 1.4), 8)))

    roads = []
    for pts, refs, t in drive:
        hw, n = t["highway"], lanes_of(t)
        w = num(t.get("width")) or (n * (3.35 if RANK[hw] >= 5 else 3.1) + (0.9 if RANK[hw] >= 5 else 0.3) if hw != "service" else max(3.6, n * 3.0))
        z = np.array([zr.get(r, 0.0) for r in refs])
        roads.append(dict(p=pts, n=refs, z=z, w=min(w, 32), lanes=n, cls=hw, rank=RANK[hw], one=t.get("oneway") in ("yes", "1", "-1") or t.get("junction") == "roundabout" or hw.startswith("motorway"), rev=t.get("oneway") == "-1",
                          name=t.get("name", ""), bridge=is_bridge(t), bus=t.get("lanes:bus") or t.get("busway"), speed=num(t.get("maxspeed"), 50 if RANK[hw] > 2 else 30), svc=t.get("service", ""), covered=t.get("covered") == "yes" or t.get("tunnel") == "building_passage"))
    paths = []
    for pts, refs, t in walk:
        paths.append(dict(p=pts, n=refs, z=np.array([zw.get(r, 0.0) for r in refs]), w=min(num(t.get("width")) or dict(cycleway=2.4, track=3.0, pedestrian=4.0, steps=2.0).get(t["highway"], 1.8), 12), cls=t["highway"], covered=t.get("covered") == "yes",
                          crossing=t.get("footway") == "crossing" or t.get("cycleway") == "crossing", bridge=is_bridge(t), name=t.get("name", "")))
    tracks = [dict(p=p, n=r, z=np.array([zt.get(q, 0.0) for q in r]), kind=t["railway"], name=t.get("name", ""), yard=t.get("service") in ("yard", "siding", "spur"), bridge=is_bridge(t)) for p, r, t in rails]
    tunnels = [dict(p=w[1].astype(float), kind=w[3]["railway"], name=w[3].get("name", "")) for w in d["rails"] if w[3]["railway"] in ("subway", "light_rail", "monorail") and w[3].get("tunnel") not in (None, "no", "building_passage")]

    # ------------ buildings
    hdb_rows = {}
    for r in csv.DictReader(open(a.hdb, encoding="utf8")):
        hdb_rows[(r["blk_no"].upper(), street_key(r["street"]))] = r
    zones, zkind = [], []
    for oid, polys, t in d["areas"]:
        k = t.get("amenity") if t.get("amenity") in ("school", "college", "university", "kindergarten") else t.get("landuse") if t.get("landuse") in ("residential", "industrial", "commercial", "retail", "military") else None
        if k:
            for p in polys:
                zones.append(p)
                zkind.append((k, p.area, t.get("name", "")))
    ztree = STRtree(zones)
    parts_poly = [(oid, p, t) for oid, ps, t in d["parts"] for p in ps]
    ptree = STRtree([p for _, p, _ in parts_poly])
    items, matched = [], set()
    allb = [(oid, p, t) for oid, ps, t in d["buildings"] for p in ps if p.area > 6]
    reps = shapely.point_on_surface(np.array([p for _, p, _ in allb]))
    bi, zi = ztree.query(reps, predicate="within")
    zone_of = {}
    for i, z in zip(bi, zi):
        k = zkind[z]
        if i not in zone_of or (k[0] in ("school", "college", "university", "kindergarten")) > (zone_of[i][0] in ("school", "college", "university", "kindergarten")) or (k[1] < zone_of[i][1] and (zone_of[i][0] not in ("school", "college", "university"))):
            zone_of[i] = k
    covered_by_parts = 0
    for i, (oid, p, t) in enumerate(allb):
        if oid in replaced or t.get("building") in ("bridge",) or num(t.get("layer"), 0) < 0 or t.get("location") == "underground":
            continue
        near = [k for k in ptree.query(p) if parts_poly[k][1].centroid.within(p)]
        if near and sum(parts_poly[k][1].area for k in near) > 0.45 * p.area:
            covered_by_parts += 1
            continue
        hdb = None
        if "addr:housenumber" in t and "addr:street" in t:
            key = (t["addr:housenumber"].upper().replace("BLK ", "").replace("BLOCK ", "").strip(), street_key(t["addr:street"]))
            hdb = hdb_rows.get(key)
            if hdb:
                matched.add(key)
        zone = zone_of.get(i, (None,))[0]
        cls = classify(t, p.area, hdb, zone)
        rnd = seed(oid)
        items.append(dict(id=oid, poly=p, cls=cls, h=height_of(cls, t, p.area, hdb, rnd), z0=0.0, t={k: t[k] for k in ("name", "addr:housenumber", "addr:street", "roof:shape", "building:colour", "roof:colour", "building") if k in t},
                          year=int(num(hdb["year_completed"], 0)) if hdb else 0, rnd=rnd, blk=hdb["blk_no"] if hdb else "", part=False))
    n_plain = len(items)
    for oid, p, t in parts_poly:
        if oid in replaced or p.area < 4:
            continue
        sized = lambda t: "height" in t or "building:levels" in t
        if not sized(t) and sum(parts_poly[k][1].intersection(p).area for k in ptree.query(p) if sized(parts_poly[k][2])) > 0.6 * p.area:
            continue  # the whole building again, with nothing said about it: the other parts have the detail
        h = num(t.get("height")) or (num(t.get("building:levels"), 0) or 0) * 3.4 or 8
        z0 = num(t.get("min_height")) or (num(t.get("building:min_level"), 0) or 0) * 3.4
        if h - z0 < 0.4:
            continue
        kind = t.get("building:part", "yes")
        cls = "roof" if kind == "roof" else "office" if h > 45 else "condo" if kind in ("apartments", "residential") else "mall" if h < 20 and p.area > 900 else "public"
        items.append(dict(id=oid, poly=p, cls=cls, h=h, z0=z0, t={k: t[k] for k in ("name", "roof:shape", "building:colour", "roof:colour") if k in t}, year=0, rnd=seed(oid), blk="", part=True))
    say(f"buildings {n_plain} + parts {len(items) - n_plain} (outlines replaced by their parts: {covered_by_parts}; landmarks leave out {len(replaced)}); HDB records matched {len(matched)} of {len(hdb_rows)}")
    say("classes", dict(Counter(b["cls"] for b in items)))
    say("building parts that hung in the air, brought down:", hold_up(items))
    items, opened = make_way(items, roads, tracks)
    say("buildings standing on roads:", opened)

    # Rows of narrow houses with little gardens are terraces; rows near the old town are shophouses.
    core = Point(1700, -8600)
    for b in items:
        c = b["poly"].centroid
        if b["cls"] in ("house", "generic") and not b["part"] and c.distance(core) < 2300 and b["poly"].area < 420 and b["h"] < 16:
            b["cls"] = "shophouse"
        b["c"] = (c.x, c.y)
        g = ground(*np.asarray(b["poly"].exterior.coords.xy))
        b["g"], b["g0"] = float(np.mean(g)), float(np.min(g))

    # ------------ stops, lights, crossings, trees, places
    sidx = [i for i, r in enumerate(roads) if r["rank"] >= 1]
    lines = [LineString(roads[i]["p"]) for i in sidx]
    rtree = STRtree(lines)
    bigidx = [i for i in sidx if roads[i]["rank"] >= 3]
    btree = STRtree([LineString(roads[i]["p"]) for i in bigidx])
    stops = []
    for pid, x, y, t in d["points"]:
        if t.get("highway") == "bus_stop" and t.get("ref", "").isdigit():
            pt = Point(x, y)
            best = None
            for k in btree.query(pt.buffer(45)):
                r = roads[bigidx[k]]
                ln = LineString(r["p"])
                dist = ln.distance(pt)
                if best is None or dist < best[0]:
                    best = (dist, bigidx[k], ln)
            if not best:
                continue
            _, ri, ln = best
            s = ln.project(pt)
            q, q2 = ln.interpolate(s), ln.interpolate(min(ln.length, s + 1))
            if s + 1 > ln.length:
                q, q2 = ln.interpolate(max(0, s - 1)), ln.interpolate(s)
            ux, uy = q2.x - q.x, q2.y - q.y
            m = math.hypot(ux, uy) or 1
            ux, uy = ux / m, uy / m
            left = (x - q.x) * -uy + (y - q.y) * ux
            r = roads[ri]
            if r["one"] and r["rev"] or (not r["one"] and left < 0):
                ux, uy = -ux, -uy  # Singapore drives on the left: the stop is on the bus's left side.
            stops.append(dict(code=t["ref"], name=t.get("name", ""), x=float(q.x), y=float(q.y), dx=ux, dy=uy, half=r["w"] / 2, road=ri, shelter=t.get("shelter") != "no", px=x, py=y))
    say("bus stops placed", len(stops))
    signals = [(x, y) for _, x, y, t in d["points"] if t.get("highway") == "traffic_signals"]
    crossings = [(x, y, t.get("crossing", "")) for _, x, y, t in d["points"] if t.get("highway") == "crossing"]
    trees = [(x, y) for _, x, y, t in d["points"] if t.get("natural") == "tree"]
    entrances = [(x, y, t.get("name", ""), t.get("ref", "")) for _, x, y, t in d["points"] if t.get("railway") == "subway_entrance"]
    stations = {}
    for _, x, y, t in d["points"]:
        if t.get("railway") in ("station", "stop") and t.get("name"):
            stations.setdefault(t["name"].split("(")[0].strip(), []).append((x, y, t.get("ref", ""), t.get("railway")))

    places = []
    for oid, polys, t in d["areas"]:
        n = t.get("name")
        if n and (t.get("amenity") in ("school", "college", "university", "kindergarten", "childcare", "library", "hospital", "community_centre") or t.get("leisure") in ("park", "stadium", "nature_reserve") or t.get("tourism") in ("attraction", "zoo", "museum", "theme_park")):
            p = max(polys, key=lambda q: q.area)
            c = p.representative_point()
            places.append(dict(name=n, kind=t.get("amenity") or t.get("leisure") or t.get("tourism"), x=c.x, y=c.y, area=p.area, web=t.get("website", ""), id=oid))
    for pid, x, y, t in d["points"]:
        n = t.get("name")
        if n and (t.get("amenity") in ("school", "college", "university", "kindergarten", "childcare", "library", "community_centre") or t.get("tourism") in ("attraction", "museum", "viewpoint") or t.get("office") == "educational_institution" or t.get("place") in ("suburb", "neighbourhood", "island", "quarter")):
            places.append(dict(name=n, kind=t.get("amenity") or t.get("tourism") or t.get("office") or t.get("place"), x=x, y=y, area=0, web=t.get("website", ""), id=f"n{pid}"))

    # ------------ deal out to tiles
    nx, ny = (X1 - X0) // TILE, (Y1 - Y0) // TILE
    tiles = defaultdict(lambda: defaultdict(list))

    def tiles_of(b, m):
        for i in range(max(0, int((b[0] - m - X0) // TILE)), min(nx - 1, int((b[2] + m - X0) // TILE)) + 1):
            for j in range(max(0, int((b[1] - m - Y0) // TILE)), min(ny - 1, int((b[3] + m - Y0) // TILE)) + 1):
                yield i, j

    for key, seq, margin in (("roads", roads, 24), ("paths", paths, 12), ("tracks", tracks, 12)):
        for it in seq:
            lo, hi = it["p"].min(0), it["p"].max(0)
            for ij in tiles_of((*lo, *hi), margin):
                tiles[ij][key].append(it)
    for b in items:
        c = b["c"]
        ij = (int((c[0] - X0) // TILE), int((c[1] - Y0) // TILE))
        if 0 <= ij[0] < nx and 0 <= ij[1] < ny:
            tiles[ij]["buildings"].append(b)
    footprints = STRtree([b["poly"] for b in items])
    for ij in list(tiles):
        bx = box(X0 + ij[0] * TILE - 30, Y0 + ij[1] * TILE - 30, X0 + (ij[0] + 1) * TILE + 30, Y0 + (ij[1] + 1) * TILE + 30)
        tiles[ij]["foot"] = [(items[k]["poly"], items[k]["h"], items[k]["z0"], items[k]["cls"]) for k in footprints.query(bx)]
    keep_area = ("landuse", "natural", "leisure", "amenity", "golf", "sport", "surface", "water", "highway", "aeroway", "man_made", "wetland", "area:highway", "parking", "tourism", "waterway")
    for oid, polys, t in d["areas"]:
        tt = {k: t[k] for k in keep_area if k in t}
        for p in polys:
            for ij in tiles_of(p.bounds, 4):
                tiles[ij]["areas"].append((p, tt))
    for w in d["waterlines"]:
        if w[2].get("tunnel") in (None, "no") and w[2].get("waterway") in ("river", "canal", "drain", "stream"):
            for ij in tiles_of((*w[1].min(0), *w[1].max(0)), 12):
                tiles[ij]["waterlines"].append((w[1].astype(float), w[2]["waterway"], num(w[2].get("width")) or dict(river=14, canal=8, drain=3, stream=3)[w[2]["waterway"]]))
    for key, seq in (("signals", signals), ("crossings", crossings), ("trees", trees), ("stops", [(s["x"], s["y"], s) for s in stops])):
        for it in seq:
            ij = (int((it[0] - X0) // TILE), int((it[1] - Y0) // TILE))
            tiles[ij][key].append(it)
    for _, pts in [(w[0], w[1]) for w in d["tree_rows"]]:
        for ij in tiles_of((*pts.min(0), *pts.max(0)), 0):
            tiles[ij]["tree_rows"].append(pts.astype(float))
    land = STRtree(d["land"])
    made = 0
    for i in range(nx):
        for j in range(ny):
            bx = box(X0 + i * TILE, Y0 + j * TILE, X0 + (i + 1) * TILE, Y0 + (j + 1) * TILE)
            hit = [d["land"][k] for k in land.query(bx, predicate="intersects")]
            if not hit:
                continue
            tl = shapely.union_all([shapely.intersection(p, bx.buffer(40, join_style="mitre")) for p in hit])
            if tl.area < 200:
                continue
            t = dict(tiles[(i, j)])
            t["land"], t["ij"] = tl, (i, j)
            pickle.dump(t, open(out / f"t_{i}_{j}.pkl", "wb"), protocol=5)
            made += 1
    # Addresses, to place anything that comes with one.
    post, street = {}, {}
    for t, x, y in [(t, *max(ps, key=lambda q: q.area).representative_point().coords[0]) for _, ps, t in d["buildings"] if "addr:postcode" in t or "addr:street" in t] + [(t, x, y) for _, x, y, t in d["points"] if "addr:postcode" in t]:
        if "addr:postcode" in t:
            post.setdefault(t["addr:postcode"].strip(), (x, y))
        if "addr:housenumber" in t and "addr:street" in t:
            for h in re.split(r"[;,/]", t["addr:housenumber"].upper()):
                street.setdefault(street_key(t["addr:street"]), {}).setdefault(h.replace("BLK", "").strip(), (x, y))
    pickle.dump(dict(roads=roads, paths=paths, tracks=tracks, tunnels=tunnels, stops=stops, signals=signals, places=places, stations=stations, entrances=entrances, land=d["land"], routes=d["routes"], addresses=(post, street),
                     buildings=[dict(id=b["id"], poly=b["poly"], h=b["h"], z0=b["z0"], g=b["g"], cls=b["cls"], blk=b["blk"], up=b["up"], name=b["t"].get("name", "")) for b in items],
                     squares=[p for _, ps, t in d["areas"] for p in ps if t.get("highway") in ("pedestrian", "footway") or t.get("area:highway") in ("footway", "pedestrian")],
                     areas=[(p, t) for _, ps, t in d["areas"] for p in ps if t.get("natural") == "water" or t.get("leisure") in ("park", "nature_reserve") or t.get("natural") == "wood" or t.get("landuse") in ("forest", "residential", "industrial") or t.get("amenity") in ("school", "college", "university")]),
                open(out / "world.pkl", "wb"), protocol=5)
    say(f"{made} tiles with land written to {out}")


if __name__ == "__main__":
    main()
