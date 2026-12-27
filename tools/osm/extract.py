#!/usr/bin/env python3
"""Step 1 of the map: read Singapore out of OpenStreetMap, in metres on Singapore's own survey grid.

    py tools\\osm\\extract.py --pbf Singapore.osm.pbf --out sg.pkl

Everything is projected to SVY21 (EPSG:3414) and shifted so its natural origin, 1 deg 22' N
103 deg 50' E, is (0, 0). x is metres east, y is metres north. Only things inside Singapore's
border are kept (the source file also covers Johor Bahru).

Map data (c) OpenStreetMap contributors, Open Database Licence.
"""
import argparse
import json
import pickle
import time

import numpy as np
import osmium
import pyproj
import shapely
import shapely.geometry
import shapely.wkb
from shapely.geometry import LineString, MultiPolygon, Point, Polygon

E0, N0 = 28001.642, 38744.572
TO_SVY21 = pyproj.Transformer.from_crs(4326, 3414, always_xy=True)
WKB = osmium.geom.WKBFactory()

BUILDING_KEYS = ("building", "building:levels", "height", "min_height", "building:min_level", "roof:shape", "roof:height", "roof:levels",
                 "roof:colour", "building:colour", "building:material", "name", "addr:housenumber", "addr:street", "addr:postcode",
                 "amenity", "shop", "office", "tourism", "religion", "residential", "building:part", "location", "layer", "historic", "operator")
ROAD_KEYS = ("highway", "lanes", "oneway", "bridge", "tunnel", "layer", "name", "covered", "width", "maxspeed", "service", "footway",
             "crossing", "surface", "junction", "lanes:bus", "busway", "access", "indoor", "ref", "sidewalk", "level", "cycleway", "foot", "bicycle")
RAIL_KEYS = ("railway", "bridge", "tunnel", "layer", "name", "service", "usage", "construction", "ref", "level", "line")
AREA_KEYS = ("landuse", "natural", "leisure", "amenity", "aeroway", "golf", "sport", "surface", "water", "man_made", "tourism", "name",
             "wetland", "place", "highway", "area:highway", "operator", "boundary", "admin_level", "isced:level", "school", "grades", "min_age", "max_age", "website",
             "parking", "building", "railway", "waterway")
POINT_KEYS = ("highway", "natural", "amenity", "railway", "name", "ref", "tourism", "leisure", "shop", "man_made", "crossing", "operator",
              "traffic_signals", "station", "network", "bus", "shelter", "public_transport", "place", "website", "isced:level", "species", "genus", "height", "office")


def project(lonlat):
    a = np.asarray(lonlat, dtype=np.float64)
    e, n = TO_SVY21.transform(a[:, 0], a[:, 1])
    return np.stack([e - E0, n - N0], 1)


def keep(tags, keys):
    return {k: tags[k] for k in keys if k in tags}


class Reader(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.areas, self.buildings, self.parts = [], [], []
        self.roads, self.rails, self.points, self.coast, self.waterlines, self.tree_rows, self.barriers = [], [], [], [], [], [], []
        self.border = None
        self.routes = []

    def node(self, n):
        t = n.tags
        if any(k in t for k in ("highway", "natural", "amenity", "railway", "tourism", "leisure", "public_transport", "place", "man_made", "office")):
            self.points.append((n.id, n.location.lon, n.location.lat, keep(t, POINT_KEYS)))

    def way(self, w):
        t = w.tags
        line = "highway" in t or "railway" in t or t.get("natural") in ("coastline", "tree_row") or "waterway" in t
        if not line:
            return
        try:
            pts = [(n.lon, n.lat) for n in w.nodes]
            refs = [n.ref for n in w.nodes]
        except osmium.InvalidLocationError:
            pts, refs = [], []
            for n in w.nodes:
                if n.location.valid():
                    pts.append((n.lon, n.lat))
                    refs.append(n.ref)
        if len(pts) < 2:
            return
        if t.get("natural") == "coastline":
            self.coast.append((w.id, pts))
        elif t.get("natural") == "tree_row":
            self.tree_rows.append((w.id, pts))
        elif "highway" in t and t.get("area") != "yes":
            self.roads.append((w.id, pts, refs, keep(t, ROAD_KEYS)))
        elif "railway" in t:
            self.rails.append((w.id, pts, refs, keep(t, RAIL_KEYS)))
        elif "waterway" in t:
            self.waterlines.append((w.id, pts, keep(t, ("waterway", "width", "name", "tunnel", "layer"))))

    def relation(self, r):
        t = r.tags
        if t.get("type") == "route" and t.get("route") in ("bus", "subway", "light_rail", "monorail"):
            self.routes.append((r.id, keep(t, ("route", "ref", "name", "from", "to", "network", "operator", "colour")), [(m.type, m.ref, m.role) for m in r.members]))

    def area(self, a):
        t = a.tags
        is_b = "building" in t and t["building"] != "no"
        is_p = "building:part" in t and t["building:part"] != "no"
        is_border = t.get("boundary") == "administrative" and t.get("admin_level") == "2"
        is_a = any(k in t for k in ("landuse", "natural", "leisure", "aeroway", "golf", "water", "area:highway")) or t.get("amenity") in (
            "school", "kindergarten", "college", "university", "childcare", "hospital", "parking", "library", "community_centre", "food_court", "marketplace", "place_of_worship") \
            or (t.get("highway") in ("pedestrian", "footway", "service") and True) or t.get("man_made") in ("pier", "breakwater", "bridge") or t.get("tourism") in ("attraction", "theme_park", "zoo", "museum") \
            or t.get("place") in ("island", "islet") or t.get("waterway") in ("riverbank", "dock")
        if not (is_b or is_p or is_a or is_border):
            return
        try:
            g = shapely.wkb.loads(WKB.create_multipolygon(a), hex=True)
        except Exception:
            return
        oid = ("w" if a.from_way() else "r") + str(a.orig_id())
        if is_border and t.get("name", "") == "Singapore":
            self.border = g
        if is_b:
            self.buildings.append((oid, g, keep(t, BUILDING_KEYS)))
        elif is_p:
            self.parts.append((oid, g, keep(t, BUILDING_KEYS)))
        if is_a:
            self.areas.append((oid, g, keep(t, AREA_KEYS)))


def to_xy(g):
    """Project a WGS84 (multi)polygon to a list of local-metre polygons."""
    out = []
    for p in (g.geoms if isinstance(g, MultiPolygon) else [g]):
        if len(p.exterior.coords) < 4:
            continue
        q = Polygon(project(p.exterior.coords), [project(h.coords) for h in p.interiors if len(h.coords) >= 4])
        if not q.is_valid:
            q = shapely.make_valid(q)
        for r in (q.geoms if hasattr(q, "geoms") else [q]):
            if r.geom_type == "Polygon" and r.area > 0.5:
                out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--border", help="GeoJSON of Singapore's border (OSM relation 536780), for source files that cut it off")
    ap.add_argument("--coast", help="extra shoreline from fetch_coast.py, for source files that cut it off")
    a = ap.parse_args()
    t0 = time.time()
    r = Reader()
    if a.border:
        r.border = shapely.geometry.shape(json.load(open(a.border, encoding="utf8"))["features"][0]["geometry"])
    r.apply_file(a.pbf, locations=True, idx="flex_mem")
    print(f"read {time.time() - t0:.0f}s: {len(r.buildings)} buildings, {len(r.parts)} parts, {len(r.roads)} roads, {len(r.rails)} rails, {len(r.areas)} areas, {len(r.points)} points, {len(r.coast)} coast ways; border {'found' if r.border else 'MISSING'}")

    border = shapely.union_all(to_xy(r.border)) if r.border else None
    if border is None:
        raise SystemExit("Singapore's border is missing from the source file.")
    shapely.prepare(border)
    bbox = border.bounds
    print("border bounds (m)", [round(b) for b in bbox], "area km2", round(border.area / 1e6))

    # Land: join the coastline into rings, then keep the parts inside the border.
    coast = {i: p for i, p in r.coast}
    if a.coast:
        coast.update({w["id"]: w["pts"] for w in json.load(open(a.coast))})
    lines = [LineString(project(p)) for p in coast.values()]
    merged = shapely.line_merge(shapely.union_all(lines))
    rings = [g for g in (merged.geoms if hasattr(merged, "geoms") else [merged])]
    # A ring that is open by less than a kilometre was only clipped by the source file: close it.
    rings = [LineString([*g.coords, g.coords[0]]) if not g.is_ring and Point(g.coords[0]).distance(Point(g.coords[-1])) < 1000 and g.length > 20000 else g for g in rings]
    closed = [Polygon(g.coords) for g in rings if g.is_ring]
    open_ = [g for g in rings if not g.is_ring]
    land = [p if p.is_valid else p.buffer(0) for p in closed]
    land = [p for p in land if border.intersects(p) and p.representative_point().within(border)]
    print(f"coast: {len(closed)} closed rings, {len(open_)} open; land pieces in Singapore {len(land)}, area {sum(p.area for p in land) / 1e6:.1f} km2, largest {max(p.area for p in land) / 1e6:.1f}")

    def inside(x, y):
        return shapely.contains_xy(border, x, y)

    def pick(items):
        out = []
        for oid, g, t in items:
            c = g.representative_point()
            x, y = project([(c.x, c.y)])[0]
            if inside(x, y):
                polys = to_xy(g)
                if polys:
                    out.append((oid, polys, t))
        return out

    buildings, parts, areas = pick(r.buildings), pick(r.parts), pick(r.areas)

    def lines_in(items, tag_at):
        out = []
        for it in items:
            xy = project(it[1])
            if inside(xy[:, 0], xy[:, 1]).any():
                out.append((it[0], xy.astype(np.float32), *it[2:]))
        return out

    roads, rails = lines_in(r.roads, 3), lines_in(r.rails, 3)
    waterlines, tree_rows = lines_in(r.waterlines, 2), lines_in(r.tree_rows, 2)
    pts = np.array([(p[1], p[2]) for p in r.points])
    pxy = project(pts)
    ok = inside(pxy[:, 0], pxy[:, 1])
    points = [(r.points[i][0], float(pxy[i, 0]), float(pxy[i, 1]), r.points[i][3]) for i in np.nonzero(ok)[0]]
    road_ids = {w[0] for w in roads}
    routes = [(i, t, m) for i, t, m in r.routes if any(k == "w" and ref in road_ids for k, ref, _ in m) or t.get("route") != "bus"]

    data = dict(border=border, land=land, buildings=buildings, parts=parts, areas=areas, roads=roads, rails=rails, waterlines=waterlines,
                tree_rows=tree_rows, points=points, routes=routes, origin=(E0, N0))
    with open(a.out, "wb") as f:
        pickle.dump(data, f, protocol=5)
    print({k: len(v) for k, v in data.items() if isinstance(v, list)}, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
