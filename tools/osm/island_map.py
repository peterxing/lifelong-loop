#!/usr/bin/env python3
"""Draw the island map used on the map screen, from the same data as the 3D city.

    py tools\\osm\\island_map.py --sg _ll-cache\\osm\\sg.pkl --out Art\\textures

It covers x -26000..30000 and y -18000..16000 in map metres, the same as the city builder.
"""
import argparse
import pickle
from pathlib import Path

from PIL import Image, ImageDraw

X0, Y0, X1, Y1 = -26000, -18000, 30000, 16000
W, SS = 4096, 2

SEA, LAND, WATER = "BFE0E0", "F4EBD2", "A9D3D6"
FILL = [("forest", "B9D19C"), ("wood", "B9D19C"), ("nature_reserve", "BCD3A0"), ("scrub", "C9DAAC"), ("wetland", "BFD3AE"), ("park", "CBDDAA"), ("garden", "CBDDAA"), ("golf_course", "D3E2B0"), ("recreation_ground", "D3E2B0"), ("grass", "D9E5BC"), ("grassland", "D9E5BC"), ("cemetery", "D3DDBB"),
        ("military", "E3DEC3"), ("industrial", "E6DCC6"), ("aerodrome", "E3DDCC"), ("residential", "F1E4C4"), ("commercial", "F0DCC0"), ("retail", "F0DCC0"), ("school", "F3D9A8"), ("college", "F3D9A8"), ("university", "F3D9A8"), ("beach", "F6E9BF"), ("sand", "F6E9BF")]
COLOUR = dict(FILL)
ORDER = ["residential", "industrial", "commercial", "retail", "military", "aerodrome", "golf_course", "nature_reserve", "park", "recreation_ground", "cemetery", "scrub", "forest", "wood", "wetland", "garden", "grass", "grassland", "beach", "sand", "school", "college", "university"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sg", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    sg = pickle.load(open(a.sg, "rb"))
    k = W * SS / (X1 - X0)
    size = (W * SS, round((Y1 - Y0) * k))
    im = Image.new("RGB", size, "#" + SEA)
    d = ImageDraw.Draw(im)
    xy = lambda c: [((p[0] - X0) * k, (Y1 - p[1]) * k) for p in c]

    def shape(g, fill, hole=None):
        for p in ([g] if g.geom_type == "Polygon" else getattr(g, "geoms", [])):
            if p.geom_type != "Polygon" or len(p.exterior.coords) < 3:
                continue
            if p.interiors and p.area > 4e4:
                # Cut holes out properly, so a ring of forest doesn't cover the lake inside it.
                b = p.bounds
                x0, y0 = max(0, int((b[0] - X0) * k)), max(0, int((Y1 - b[3]) * k))
                x1, y1 = min(size[0], int((b[2] - X0) * k) + 2), min(size[1], int((Y1 - b[1]) * k) + 2)
                if x1 <= x0 or y1 <= y0:
                    continue
                m = Image.new("L", (x1 - x0, y1 - y0), 0)
                md = ImageDraw.Draw(m)
                off = lambda c: [(u - x0, v - y0) for u, v in xy(c)]
                md.polygon(off(p.exterior.coords), fill=255)
                for h in p.interiors:
                    if len(h.coords) > 3:
                        md.polygon(off(h.coords), fill=0)
                im.paste(fill, (x0, y0), m)
            else:
                d.polygon(xy(p.exterior.coords), fill=fill)

    land = sg["land"]
    for g in (land if isinstance(land, (list, tuple)) else [land]):
        shape(g, "#" + LAND)
    todo = {o: [] for o in ORDER}
    water = []
    for _, gs, t in sg["areas"]:
        kinds = [t.get(q) for q in ("landuse", "leisure", "natural", "amenity", "aeroway")]
        if t.get("natural") == "water" or t.get("waterway") in ("riverbank", "dock"):
            water.append(gs)
            continue
        for o in kinds:
            if o in todo:
                todo[o].append(gs)
                break
    for o in ORDER:
        for gs in todo[o]:
            for g in gs if isinstance(gs, list) else [gs]:
                shape(g, "#" + COLOUR[o])
    for gs in water:
        for g in gs if isinstance(gs, list) else [gs]:
            shape(g, "#" + WATER)

    roads = pickle.load(open(a.sg.parent / "tiles" / "world.pkl", "rb"))["roads"]
    for lo, hi, w, c in ((2, 3, 1.4, "FFFDF5"), (4, 4, 2.2, "FFFFFF"), (5, 5, 3.0, "FFFFFF"), (6, 9, 4.6, "FFE3A0")):
        for r in roads:
            if lo <= r["rank"] <= hi and len(r["p"]) > 1:
                d.line(xy(r["p"]), fill="#" + c, width=max(1, round(w)), joint="curve")
    for x in sg["rails"]:
        line = next((q for q in x if hasattr(q, "coords") or (hasattr(q, "__len__") and not isinstance(q, (str, dict)) and len(q) and hasattr(q[0], "__len__"))), None)
        if line is None:
            continue
        c = list(line.coords) if hasattr(line, "coords") else list(line)
        if len(c) > 1:
            d.line(xy(c), fill="#8FB7A6", width=2)
    a.out.mkdir(parents=True, exist_ok=True)
    im = im.resize((W, round(size[1] / SS)), Image.LANCZOS)
    # Unreal likes multiples of four for compressed textures.
    im = im.resize((W, im.height // 4 * 4), Image.LANCZOS)
    im.save(a.out / "T_Island_C.png")
    print("island map", im.size, f"{(a.out / 'T_Island_C.png').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
