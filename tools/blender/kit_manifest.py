"""Check every GLB of the kit and list it in Art/kit.json.

    py tools\\blender\\kit_manifest.py            check everything, write Art/kit.json, print a summary

The kit scripts also call write() after each build, so the list is always up to date. Sizes, triangles and parts are read
from the GLB files. Facts a mesh cannot tell (seat heights, where to stand, which way a sign faces) are read from the
`extra={...}` of each @K.asset(...) in the kit_*.py scripts, so they live next to the shape they describe.
"""
import ast
import json
import math
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parents[1] / "Art"
OUT = ART / "kit.json"
KIT = ("nature", "street", "vehicles", "school", "sets")
ALLOWED = set(re.findall(r'"(LL_\w+)"', re.search(r"MATERIALS = \{.*?\n\}", (HERE / "ll.py").read_text(encoding="utf-8"), re.S).group(0)))

ABOUT = {
    "units": "metres; x to the right, y to the back, z up; the origin is on the ground at the middle of the footprint",
    "front": "every piece is modelled with its front facing -Y",
    "size": "[x, y, z] of the whole piece, moving parts included; min and max are the corners of the same box",
    "seat_z / top_z / floor_z": "height of the seat, of the table top or work surface, of the walking surface",
    "seats": "fixed places to sit: [x, y, z, yaw]; yaw turns someone who faces -Y, in degrees anticlockwise seen from above",
    "chairs": "where a loose chair goes: [x, y, yaw], same meaning of yaw",
    "stand": "where a person using it stands: [x, y, yaw]",
    "driver / standing": "in vehicles: the driver's seat [x, y, z, yaw] and places to stand on floor_z [x, y, yaw]",
    "lie": "where a person lies: [x, y, z, yaw]; the head is towards +Y when yaw is 0",
    "mount": "wall = hangs on a wall whose face is the plane y = 0 (origin on the floor below it)",
    "parts": "objects besides the main one: doors, wheels, lamps, screens; each has its origin on its hinge, axle or slide",
    "screens": "surfaces to draw on, UVs 0 to 1: [width, height] in metres",
}
# names people may look for, and the file that has it
ALIASES = {"SM_WorkBench": "SM_Workbench", "SM_LectureSeat_Row": "SM_LectureSeats_4", "SM_StoneTable": "SM_VoidDeckTable", "SM_Laptop": "SM_LaptopOpen", "SM_BookStack": "SM_BookPile_A"}


def matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    tx, ty, tz = node.get("translation", (0, 0, 0))
    return [[(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y - z * w) * sy, 2 * (x * z + y * w) * sz, tx],
            [2 * (x * y + z * w) * sx, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z - x * w) * sz, ty],
            [2 * (x * z - y * w) * sx, 2 * (y * z + x * w) * sy, (1 - 2 * (x * x + y * y)) * sz, tz], [0, 0, 0, 1]]


def times(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def read(path):
    """Everything worth knowing about one GLB, and a list of what is wrong with it."""
    wrong = []
    with path.open("rb") as f:
        magic, _, _ = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF":
            return None, ["not a GLB"]
        size, kind = struct.unpack("<I4s", f.read(8))
        g = json.loads(f.read(size))
        rest = f.read(8)
        blob = f.read(struct.unpack("<I4s", rest)[0]) if len(rest) == 8 else b""
    if g.get("images") or g.get("textures"):
        wrong.append("has textures")
    names = [m.get("name", "?") for m in g.get("materials", [])]
    wrong += [f"material {n} is not allowed" for n in names if n not in ALLOWED]
    acc, tris, parts, used, screens = g.get("accessors", []), 0, {}, set(), {}
    lo, hi = [math.inf] * 3, [-math.inf] * 3

    def floats(i):
        """The numbers behind one accessor, as tuples."""
        a = acc[i]
        view, n = g["bufferViews"][a["bufferView"]], {"VEC2": 2, "VEC3": 3}[a["type"]]
        start, step = view.get("byteOffset", 0) + a.get("byteOffset", 0), view.get("byteStride", 4 * n)
        return [struct.unpack_from(f"<{n}f", blob, start + step * k) for k in range(a["count"])]

    def spans(at):
        """Real width and height of something with UVs 0 to 1: compare corners that share a row or a column."""
        ps, uvs, out = floats(at["POSITION"]), floats(at["TEXCOORD_0"]), []
        for k in (0, 1):
            pairs = [(abs(uvs[i][k] - uvs[j][k]), math.dist(ps[i], ps[j])) for i in range(len(ps)) for j in range(i) if abs(uvs[i][1 - k] - uvs[j][1 - k]) < 1e-3]
            d, length = max(pairs, default=(0, 0))
            out.append(round(length / d, 3) if d else 0)
        return out

    def visit(i, parent):
        nonlocal tris
        node = g["nodes"][i]
        m = times(parent, matrix(node))
        if "mesh" in node:
            here = 0
            for p in g["meshes"][node["mesh"]]["primitives"]:
                at = p["attributes"]
                n = acc[p["indices"]]["count"] if "indices" in p else acc[at["POSITION"]]["count"]
                here += n // 3
                mat = names[p["material"]] if "material" in p else "none"
                used.add(mat)
                if "COLOR_0" not in at:
                    wrong.append(f"{node.get('name')}: no COLOR_0")
                if mat == "none":
                    wrong.append(f"{node.get('name')}: no material")
                if mat == "LL_Screen" and "TEXCOORD_0" not in at:
                    wrong.append(f"{node.get('name')}: LL_Screen without UVs")
                if "TEXCOORD_0" in at and (mat == "LL_Screen" or node.get("name") == "face"):
                    screens[node.get("name")] = spans(at)
                a, b = acc[at["POSITION"]]["min"], acc[at["POSITION"]]["max"]
                for k in range(8):
                    q = [(a if k >> c & 1 else b)[c] for c in range(3)] + [1]
                    w = [sum(m[r][c] * q[c] for c in range(4)) for r in range(3)]
                    w = (w[0], -w[2], w[1])                  # GLB is y-up; the kit is z-up
                    for c in range(3):
                        lo[c], hi[c] = min(lo[c], w[c]), max(hi[c], w[c])
            tris += here
            t = [row[3] for row in m[:3]]
            parts[node.get("name", "?")] = {"triangles": here, "origin": [round(t[0], 3), round(-t[2], 3), round(t[1], 3)]}
        for c in node.get("children", []):
            visit(c, m)
    unit = [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]
    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        visit(i, unit)
    if path.stem not in parts:
        wrong.append(f"no object called {path.stem}")
    main = parts.pop(path.stem, None)
    info = {"size": [round(b - a, 3) for a, b in zip(lo, hi)], "min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi], "triangles": tris, "materials": sorted(used)}
    if main and any(abs(v) > 1e-3 for v in main["origin"]):
        wrong.append(f"main object is not at the origin: {main['origin']}")
    if parts:
        info["parts"] = {n: p["origin"] for n, p in sorted(parts.items())}
    if screens:
        info["screens"] = dict(sorted(screens.items()))
    return info, wrong


def facts():
    """{name: extra} read from the decorators in the kit scripts, without running them."""
    out = {}
    for path in sorted(HERE.glob("kit_*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as e:                            # someone is halfway through an edit: list what we can
            print(f"WARN {path.name}: {e}")
            continue
        ns = {"math": math, "round": round, "range": range, "len": len, "max": max, "min": min}

        def value(node):                                    # names go in as globals so comprehensions can see them
            return eval(compile(ast.Expression(node), str(path), "eval"), {"__builtins__": {}, **ns})
        for node in [n for s in tree.body for n in (s.body if isinstance(s, ast.If) else [s])]:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                try:
                    v = value(node.value)
                except Exception:
                    continue
                if isinstance(node.targets[0], ast.Name):
                    ns[node.targets[0].id] = v
                elif isinstance(node.targets[0], ast.Tuple):
                    ns.update({t.id: q for t, q in zip(node.targets[0].elts, v) if isinstance(t, ast.Name)})
            for d in getattr(node, "decorator_list", []):
                if not isinstance(d, ast.Call):
                    continue
                kind = d.func.attr if isinstance(d.func, ast.Attribute) else getattr(d.func, "id", "")
                if kind not in ("asset", "room_asset"):
                    continue
                name = value(d.args[-1])
                e = {"floor_z": 0.25} if kind == "room_asset" else {}
                for k in d.keywords:
                    if k.arg == "extra":
                        try:
                            e.update(value(k.value))
                        except Exception as err:
                            print(f"WARN {path.name}: extra of {name} could not be read ({err})")
                out[name] = e
    return out


def write(quiet=False):
    extra, assets, bad = facts(), [], []
    for cat in KIT:
        for path in sorted((ART / cat).glob("SM_*.glb")):
            try:
                info, wrong = read(path)
            except Exception as e:
                info, wrong = None, [f"unreadable: {e}"]
            bad += [f"{cat}/{path.stem}: {w}" for w in wrong]
            if info:
                assets.append({"name": path.stem, "category": cat, "file": f"{cat}/{path.name}", "front": "-Y", **info, **extra.get(path.stem, {})})
    names = {a["name"] for a in assets}
    doc = {"about": ABOUT, "aliases": {a: b for a, b in ALIASES.items() if b in names}, "assets": assets}
    lines = ["{", f' "about": {json.dumps(doc["about"], indent=2)},', f' "aliases": {json.dumps(doc["aliases"])},', ' "assets": [']
    lines += ["  " + json.dumps(a) + ("," if i < len(assets) - 1 else "") for i, a in enumerate(assets)] + [" ]", "}"]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json.loads(OUT.read_text(encoding="utf-8"))
    if not quiet:
        for cat in KIT:
            q = [a for a in assets if a["category"] == cat]
            print(f"{cat:9} {len(q):3} files {sum(a['triangles'] for a in q):8,} triangles")
        print(f"{'all':9} {len(assets):3} files {sum(a['triangles'] for a in assets):8,} triangles -> {OUT}")
        print("\n".join(bad) if bad else "Every file passed: allowed materials only, COLOR_0 everywhere, no textures, screens have UVs.")
    return bad


if __name__ == "__main__":
    sys.exit(1 if write() else 0)
