#!/usr/bin/env python3
"""Step 5 of the map: the compact files the game reads while it runs.

    py tools\\osm\\export_world.py --tiles <folder> --terrain terrain.npz --preschools centres.csv --older preschools.geojson --schools schools.csv --city <folder> --out Content\\World

  terrain.bin   50 m height grid
  roads.bin     junctions and road pieces, with lanes, widths and heights: for driving, traffic and routes
  blocks.bin    building outlines and heights: for bumping into, and for the map
  walks.bin     footpaths and squares, for standing at the right height; and bridges, for keeping the camera out of them
  stops.json    bus stops: code, name, place, direction
  places.json   every preschool, school, college, campus, library and landmark, with its stage
  trees.bin     every tree and shrub, by tile
"""
import argparse
import csv
import json
import math
import pickle
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyproj
import shapely
from shapely.geometry import Point
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).parent))
from prepare import TILE, X0, Y0, Ground, num, on_roads, pieces, street_key  # noqa: E402

E0, N0 = 28001.642, 38744.572
SMALL = {"and", "of", "the", "at", "for", "in"}
KEEP = {"PCF", "MOE", "CC", "DS", "KN", "EYC", "ITE", "NUS", "NTU", "SMU", "SIT", "SUTD", "SUSS", "NTUC", "YMCA", "YWCA", "AWWA", "SPCA", "APSN", "MINDS", "SAVH", "HDB", "LLP", "II", "III", "IV", "MK", "CHIJ", "SJI", "ACS", "TK", "PLMGS", "SCGS", "SPD", "CPAS", "KK", "NCC", "MPS", "SA"}


def nice(s):
    """'ADMIRALTY PRIMARY SCHOOL' -> 'Admiralty Primary School'."""
    s = re.sub(r"\s+", " ", s.strip())
    if s != s.upper():
        return s
    out = []
    for k, w in enumerate(s.split(" ")):
        core = re.sub(r"[^A-Z0-9']", "", w)
        if core in KEEP:
            out.append(w)
        elif w.lower() in SMALL and k:
            out.append(w.lower())
        else:
            out.append(re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), w))
    return " ".join(out)


def key(s):
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("saint", "st").replace("&", "and"))
    return " ".join(w for w in s.split() if w not in ("the", "school", "singapore"))


def centres(path, older, addresses, schools, to):
    """Every preschool that's open, from ECDA's list. It gives addresses but no positions, so each is placed by its
    postal code, then its block and street, then an older ECDA map, then its host school, then the nearest number in the street."""
    post, street = addresses
    old = {}
    if older:
        for f in json.load(open(older, encoding="utf8"))["features"]:
            e, n = to.transform(*f["geometry"]["coordinates"][:2])
            old[re.search(r"CENTRE_CODE</th> <td>(.*?)</td>", f["properties"]["Description"]).group(1)] = (e - E0, n - N0)
    out, how, lost = [], Counter(), []
    tidy = lambda s: re.sub(r"[\s,]*\(?\b(Pte\.?\s*Ltd\.?|Private Limited|Limited|Llp|Ltd)\b\.?\)?\s*$", "", s, flags=re.I).strip(" ,.")
    for r in csv.DictReader(open(path, encoding="utf8")):
        if r["centre_name"] in ("", "na") or r["estimated_commencement_quarter"] not in ("", "na"):
            continue  # planned, not open yet
        part = [q.strip() for q in r["centre_address"].split(",")]
        number, road = part[0].upper().replace("BLK", "").strip(), part[1] if len(part) > 1 else ""
        near = street.get(street_key(road), {})
        host = re.search(r"@\s*(.+)$", r["centre_name"])
        host = schools.get(key(host.group(1) + " primary school")) if host and r["organisation_description"] == "MOE Kindergarten" else None
        digits = lambda s: int(re.match(r"\d+", s).group(0)) if re.match(r"\d+", s) else None
        beside = min(((abs(digits(h) - digits(number)), q) for h, q in near.items() if digits(h) is not None), default=None) if digits(number) is not None else None
        ways = (("postal code", post.get(r["postal_code"])), ("address", near.get(number)), ("older map", old.get(r["centre_code"])), ("host school", host and (host["x"], host["y"])), ("nearest number", beside[1] if beside and beside[0] <= 20 else None))
        at = next(((k, p) for k, p in ways if p), None)
        n = re.sub(r"\((Cc|Ds|Kn|Eyc|Eyc-Ds)\)", lambda m: m.group(0).upper(), tidy(nice(r["centre_name"])))
        how[at[0] if at else "nowhere"] += 1
        if not at:
            lost.append(f"{n}, {r['centre_address']}")
            continue
        group = tidy(r["organisation_description"].replace("Preschool Limited", "").replace("First Campus Co-Operative Ltd", "First Campus"))
        web = next((q.strip() for q in (r["centre_website"], r["website_lifesg"]) if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?", q.strip())), "")
        out.append(dict(n=n, s="preschool", x=at[1][0], y=at[1][1], o="" if group in ("na", "Private Operators", "Not-for-Profit Organisation", "Workplace") else group, w=web, t=f"{number} {nice(road.upper())}".strip()))
    print("preschools", len(out), "placed by", dict(how), "; not placed:", lost[:12])
    return out


def moe_schools(path, w):
    """Every MOE school, from its directory, placed where the map has a school of that name, or at its postal code."""
    osm, post = {}, w["addresses"][0]
    for p in w["places"]:
        if p["kind"] in ("school", "college", "university", "kindergarten"):
            k = key(p["name"])
            if k not in osm or p["area"] > osm[k]["area"]:
                osm[k] = p
    miss, places = [], []
    # The same schools under other spellings on the map, and four found there by postcode.
    spelt = {"bukit panjang govt high": "bukit panjang government high", "chij primary toa payoh": "chij toa payoh primary", "chij secondary toa payoh": "chij toa payoh secondary", "chua chu kang secondary": "chua chu kang secondary main campus", "kuo chuan presbyterian secondary": "kuo chuan presybterian secondary",
             "haig girls": "haig girl s", "lianhua primary": "lian hua primary", "montfort secondary": "monfort secondary", "northoaks primary": "northoarks primary", "park view primary": "parkview primary", "seng kang secondary": "sengkang secondary"}
    by_post = {"canberra primary": (-1975, 9324), "crescent girls": (-1732, -8086), "xinmin primary": (5533, 523), "xinmin secondary": (5516, 650)}
    level = {"PRIMARY": "primary", "SECONDARY": "secondary", "JUNIOR COLLEGE": "jc", "CENTRALISED INSTITUTE": "jc", "MIXED LEVELS": "secondary"}
    for r in csv.DictReader(open(path, encoding="utf8")):
        k = " ".join(key(r["school_name"]).split())
        p = osm.get(k) or osm.get(spelt.get(k))
        if p is None and (at := post.get(r["postal_code"].zfill(6))):
            p = dict(x=at[0], y=at[1])
        # last, a name that's nearly the same. Not a very short one: a place that's only called "School" is like all of them.
        p = p or next((v for q, v in osm.items() if min(len(k), len(q)) > 6 and (q.startswith(k) or k.startswith(q)) and abs(len(q) - len(k)) < 12), None)
        at = next((v for q, v in by_post.items() if k.startswith(q)), None)
        if p is None and at:
            p = dict(x=at[0], y=at[1])
        if p is None:
            miss.append(nice(r["school_name"]))
            continue
        places.append(dict(n=nice(r["school_name"]), s=level.get(r["mainlevel_code"], "secondary"), x=p["x"], y=p["y"], o=nice(r["type_code"]), w=r["url_address"] if r["url_address"] != "na" else "", t=nice(r["dgp_code"]), m=nice(r["mrt_desc"]).split(",")[0] if r["mrt_desc"] != "na" else ""))
    print(f"MOE schools placed {len(places)}, not on the map under that name {len(miss)}: {miss[:14]}")
    return places


def main():
    ap = argparse.ArgumentParser()
    for k in ("tiles", "terrain", "preschools", "schools", "city", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--older", help="ECDA's older map of preschools, for any the addresses can't place")
    a = ap.parse_args()
    out, city = Path(a.out), Path(a.city)
    out.mkdir(parents=True, exist_ok=True)
    w = pickle.load(open(Path(a.tiles) / "world.pkl", "rb"))
    g = Ground(a.terrain)

    # terrain: decimetres in 16 bits
    h = np.round(g.h * 20).astype("<i2")
    (out / "terrain.bin").write_bytes(b"LLT1" + struct.pack("<iifff", h.shape[1], h.shape[0], g.x0, g.y0, g.c) + h.tobytes())

    # roads: split at junctions
    use = [r for r in w["roads"] if r["rank"] >= 1 and not (r["cls"] == "service" and r["svc"] in ("parking_aisle", "driveway", "drive-through"))]
    seen = Counter()
    for r in use:
        for k, n in enumerate(r["n"]):
            seen[n] += 2 if k in (0, len(r["n"]) - 1) else 1
    nodes, node_xy, edges, pts = {}, [], [], []
    names, name_id = [""], {"": 0}

    def node(n, p, z):
        if n not in nodes:
            nodes[n] = len(node_xy)
            node_xy.append((p[0], p[1], z))
        return nodes[n]
    for r in use:
        n, p, z = r["n"], r["p"], r["z"]
        if r["rev"]:
            n, p, z = n[::-1], p[::-1], z[::-1]
        if r["name"] not in name_id:
            name_id[r["name"]] = len(names)
            names.append(r["name"])
        i = 0
        while i < len(n) - 1:
            k = i + 1
            while k < len(n) - 1 and seen[n[k]] < 2:
                k += 1
            q = p[i:k + 1]
            length = float(np.hypot(*np.diff(q, axis=0).T).sum())
            if length > 0.3:
                edges.append((node(n[i], q[0], z[i]), node(n[k], q[-1], z[k]), len(pts), k + 1 - i, length, r["w"], r["lanes"], r["rank"], (1 if r["one"] else 0) | (2 if r["bridge"] else 0) | (4 if r["covered"] else 0), int(r["speed"] or 50), name_id[r["name"]]))
                pts += [(x, y, v) for (x, y), v in zip(q, z[i:k + 1])]
            i = k
    P = np.array(pts, np.float32)
    N = np.array(node_xy, np.float32)
    blob = "\n".join(names).encode("utf8")
    with open(out / "roads.bin", "wb") as f:
        f.write(b"LLR1" + struct.pack("<iiii", len(N), len(edges), len(P), len(blob)))
        f.write(N.tobytes())
        f.write(P.tobytes())
        for e in edges:
            f.write(struct.pack("<iiiiffBBBBi", e[0], e[1], e[2], e[3], e[4], e[5], e[6], e[7], e[8], min(e[9], 255), e[10]))
        f.write(blob)

    # buildings: simplified outlines. Whatever leans over a road is trimmed, so the bus never meets a wall in its lane.
    rows = []

    def outline(p, height, b):
        q = p.simplify(0.5)
        c = np.asarray(q.exterior.coords)[:-1] if q.geom_type == "Polygon" and not q.is_empty else np.asarray(p.exterior.coords)[:-1]
        if 3 <= len(c) <= 250:
            rows.append((c, height, b["g"], b["cls"], b["blk"]))
    solid = [b for b in w["buildings"] if b["cls"] != "roof" and b["z0"] <= 3 and b["poly"].area >= 12]
    hit, _, strips, _ = on_roads([b["poly"] for b in solid], w["roads"], 0.7)  # more than the outline can move when it's simplified
    for k, b in enumerate(solid):
        gap = shapely.union_all(strips[hit[k]]) if k in hit else None
        if b["up"]:
            outline(b["poly"], -3, b)  # overhead: drawn on the map, but anyone can pass underneath
            foot = [q for q in pieces(b["poly"].buffer(-5), 60)] if b["cls"] == "station" else []
        else:
            foot = [b["poly"]]
        for p in foot:
            for q in pieces(p.difference(gap)) if gap is not None else [p]:
                outline(q, b["h"], b)
    kinds = ["generic", "hdb", "condo", "house", "shophouse", "office", "mall", "industrial", "school", "public", "carpark", "shop_block", "station", "site", "tank", "row"]
    with open(out / "blocks.bin", "wb") as f:
        f.write(b"LLB1" + struct.pack("<i", len(rows)))
        for c, hh, gg, cls, blk in rows:
            o = c.min(0)
            rel = np.clip(np.round((c - o) * 10), 0, 65535).astype("<u2")
            f.write(struct.pack("<ffffBB", o[0], o[1], hh, gg, kinds.index(cls) if cls in kinds else 0, len(c)) + rel.tobytes())

    # footpaths and squares on the ground: people's feet stand a kerb higher there
    walks, count = [], Counter()

    def walkway(c, width):
        for k in range(0, max(1, len(c) - 1), 120):
            q = c[k:k + 121]
            o = q.min(0)
            walks.append(struct.pack("<fffH", o[0], o[1], width, len(q)) + np.clip(np.round((q - o) * 10), 0, 65535).astype("<u2").tobytes())
            count["squares" if width == 0 else "paths"] += 1
    for p in w["paths"]:
        up = np.maximum(p["z"][:-1], p["z"][1:]) > 0.3
        if p["cls"] == "cycleway" or up.all():
            continue
        i = 0
        while i < len(up):
            k = i
            while k < len(up) and up[k] == up[i]:
                k += 1
            if not up[i]:
                walkway(np.asarray(p["p"][i:k + 1], float), p["w"])
            i = k
    for q in w["squares"]:
        c = np.asarray(q.simplify(0.4).exterior.coords, float)
        if 4 <= len(c) <= 120:
            walkway(c, 0)
    # and the bridges a tall camera could run into: each piece, half its width, and how high its underside hangs
    decks = []
    for seq, thick, extra in ((w["paths"], 0.6, 0.5), (w["roads"], 1.5, 0.8)):
        for p in seq:
            half = (max(2.2, p["w"]) + extra) / 2
            for k in range(len(p["p"]) - 1):
                lo, hi = sorted(p["z"][k:k + 2])
                if hi > 3.2 and lo < 8.4:
                    decks.append(struct.pack("<6f", *p["p"][k], *p["p"][k + 1], half, lo - thick))
    (out / "walks.bin").write_bytes(b"LLW2" + struct.pack("<i", len(walks)) + b"".join(walks) + struct.pack("<i", len(decks)) + b"".join(decks))
    print("walkways", dict(count), "bridge pieces", len(decks))

    stops = [dict(c=s["code"], n=s["name"], x=round(s["x"], 1), y=round(s["y"], 1), dx=round(s["dx"], 3), dy=round(s["dy"], 3), h=round(s["half"], 1), s=int(s["shelter"])) for s in w["stops"]]
    json.dump(stops, open(out / "stops.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))

    # traffic lights: which way each one faces, from the road it stands on
    big = [k for k, e in enumerate(edges) if e[7] >= 3 and e[4] > 8]
    lines = [shapely.LineString(P[edges[k][2]:edges[k][2] + edges[k][3], :2]) for k in big]
    tree, ends = STRtree(lines), defaultdict(list)
    for q, k in enumerate(big):
        ends[edges[k][0]].append((q, 0))
        ends[edges[k][1]].append((q, 1))
    ntree = STRtree([Point(x, y) for x, y, _ in N])
    lights, taken = [], set()

    def light(q, s, forward):
        ln, e = lines[q], edges[big[q]]
        if s < 0 or s > ln.length or (e[8] & 1 and not forward):
            return
        a_, b_ = ln.interpolate(max(0, s - 1)), ln.interpolate(min(ln.length, s + 1))
        o = ln.interpolate(s)
        v = np.array([b_.x - a_.x, b_.y - a_.y]) * (1 if forward else -1)
        v /= max(1e-6, np.hypot(*v))
        tag = (round(o.x / 9), round(o.y / 9), round(math.atan2(v[1], v[0]) / 0.8))
        if tag not in taken:
            taken.add(tag)
            lights.append([round(o.x, 1), round(o.y, 1), round(float(v[0]), 3), round(float(v[1]), 3), round(e[5] / 2, 1)])
    for x, y in w["signals"]:
        pt = Point(x, y)
        k = int(ntree.nearest(pt))
        if np.hypot(N[k][0] - x, N[k][1] - y) < 0.6 and len(ends[k]) > 2:
            for q, end in ends[k]:
                L = lines[q].length
                light(q, L - 9 if end else 9, bool(end))
            continue
        q = int(tree.nearest(pt))
        if lines[q].distance(pt) < 3:
            s = lines[q].project(pt)
            light(q, s, True if edges[big[q]][8] & 1 else s > lines[q].length / 2)
    json.dump(lights, open(out / "signals.json", "w"), separators=(",", ":"))
    print("traffic lights", len(lights))

    # ------------ places of learning
    to = pyproj.Transformer.from_crs(4326, 3414, always_xy=True)
    places = moe_schools(a.schools, w)
    places += centres(a.preschools, a.older, w["addresses"], {key(p["n"]): p for p in places}, to)
    HIGH = [("polytechnic", "Singapore Polytechnic", "https://www.sp.edu.sg"), ("polytechnic", "Ngee Ann Polytechnic", "https://www.np.edu.sg"), ("polytechnic", "Temasek Polytechnic", "https://www.tp.edu.sg"), ("polytechnic", "Nanyang Polytechnic", "https://www.nyp.edu.sg"), ("polytechnic", "Republic Polytechnic", "https://www.rp.edu.sg"),
            ("ite", "ITE College Central", "https://www.ite.edu.sg"), ("ite", "ITE College East", "https://www.ite.edu.sg"), ("ite", "ITE College West", "https://www.ite.edu.sg"),
            ("university", "National University of Singapore", "https://www.nus.edu.sg"), ("university", "Nanyang Technological University", "https://www.ntu.edu.sg"), ("university", "Singapore Management University", "https://www.smu.edu.sg"),
            ("university", "Singapore University of Technology and Design Campus", "https://www.sutd.edu.sg"), ("university", "Singapore Institute of Technology", "https://www.singaporetech.edu.sg"), ("university", "Singapore University of Social Sciences", "https://www.suss.edu.sg"),
            ("university", "Lasalle College of the Arts (McNally Campus)", "https://www.uas.edu.sg")]
    everything = {p["name"].lower(): p for p in sorted(w["places"], key=lambda p: p["area"])}
    for s, n, web in HIGH:
        p = everything.get(n.lower())
        if p:
            places.append(dict(n=n.replace(" Campus", "").replace(" (McNally)", ""), s=s, x=p["x"], y=p["y"], o="", w=web))
        else:
            print("campus not found:", n)
    extra = {"library": "library", "museum": "sight", "attraction": "sight", "viewpoint": "sight", "stadium": "sight", "zoo": "sight", "theme_park": "sight", "park": "park", "nature_reserve": "park", "suburb": "town", "quarter": "town"}
    got = set()
    for p in sorted(w["places"], key=lambda p: -p["area"]):
        s = extra.get(p["kind"])
        if s and (s != "park" or p["area"] > 60000) and (p["name"], s) not in got:
            got.add((p["name"], s))
            places.append(dict(n=p["name"], s=s, x=p["x"], y=p["y"], o="", w=p["web"] if p["web"].startswith("https") else ""))
    lli = next((p for p in w["places"] if p["name"] == "Lifelong Learning Institute"), None)
    if lli:
        places.append(dict(n="Lifelong Learning Institute", s="adult", x=lli["x"], y=lli["y"], o="", w="https://www.lli.sg"))
    for p in places:
        p["x"], p["y"] = round(p["x"], 1), round(p["y"], 1)
        for k in ("o", "w", "t", "m"):
            if k in p and not p[k]:
                del p[k]
    json.dump(places, open(out / "places.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    print("places", Counter(p["s"] for p in places), "PCF", sum(p.get("o") == "PCF Sparkletots" for p in places))

    # ------------ stations and lines, for the map
    st = []
    for n, v in w["stations"].items():
        x, y = np.mean([(p[0], p[1]) for p in v], 0)
        if re.search(r"[A-Za-z]", n) and not re.match(r"^(Platform|Stop)", n):
            st.append(dict(n=n, x=round(float(x)), y=round(float(y))))
    json.dump(st, open(out / "stations.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))

    # ------------ trees
    # Deep forest reads the same with fewer, bigger crowns; so do hedges. Street trees all stay.
    keep = np.ones(18)
    grow = np.ones(18)
    keep[10:13], grow[10:13] = 0.5, 1.26
    keep[14:17], grow[14:17] = 0.65, 1.12
    dice = np.random.default_rng(7)
    head, body = [], []
    n = 0
    for f in sorted(city.glob("V_*.npy")):
        _, i, j = f.stem.split("_")
        v = np.load(f)
        v = v[dice.random(len(v)) < keep[v["k"]]]
        ox, oy = X0 + int(i) * TILE, Y0 + int(j) * TILE
        rec = np.zeros(len(v), dtype=[("k", "u1"), ("turn", "u1"), ("size", "<u2"), ("x", "<u2"), ("y", "<u2"), ("z", "<i2")])
        rec["k"], rec["turn"], rec["size"] = v["k"], v["turn"], np.minimum(v["size"] * grow[v["k"]], 65535)
        rec["x"], rec["y"] = np.clip((v["x"] - ox) * 32, 0, 65535), np.clip((v["y"] - oy) * 32, 0, 65535)
        rec["z"] = np.round(v["z"] * 50)
        head.append((int(i), int(j), n, len(v)))
        body.append(rec.tobytes())
        n += len(v)
    with open(out / "trees.bin", "wb") as f:
        f.write(b"LLV1" + struct.pack("<ii", len(head), n) + b"".join(struct.pack("<iiii", *q) for q in head) + b"".join(body))
    print(f"roads {len(edges)} pieces, {len(N)} junctions; buildings {len(rows)}; stops {len(stops)}; stations {len(st)}; trees {n}")
    print({f.name: f"{f.stat().st_size / 1e6:.1f} MB" for f in out.iterdir()})


if __name__ == "__main__":
    main()
