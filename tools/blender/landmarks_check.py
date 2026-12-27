"""Check every landmark GLB against the art rules and against landmarks.json. Plain Python, no Blender: py tools/blender/landmarks_check.py

It looks for: only the shared materials, vertex colours (COLOR_0) on every surface, no textures or images, 5,000 to 150,000 triangles,
the separate parts the game needs, and heights, triangle counts, sentences and sources that agree with landmarks.json.
"""
import ast
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parents[1] / "Art" / "landmarks"
PARTS = {"singapore_flyer": ["wheel"], "supertree_grove": ["lights"], "merlion": ["water"], "jewel_changi": ["water"]}
ROOF_TREES = {"interlace"}   # the listed height is the building's; trees on its highest roof stand up to 5.5 m above that
ORDER = """marina_bay_sands esplanade singapore_flyer supertree_grove garden_domes merlion artscience the_hive adm_ntu utown lasalle fusionopolis
national_library moe_hq jewel_changi changi_tower national_stadium pinnacle_duxton sultan_mosque buddha_tooth national_gallery helix_bridge
henderson_waves interlace lifelong_learning""".split()


def allowed():
    """The material names in ll.py, read without importing it (it needs Blender)."""
    for node in ast.parse((HERE / "ll.py").read_text(encoding="utf8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "MATERIALS":
            return {k.value for k in node.value.keys}
    raise SystemExit("ll.py has no MATERIALS")


def read(path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data)
    size, kind = struct.unpack_from("<I4s", data, 12)
    if magic != b"glTF" or version != 2 or length != len(data) or kind != b"JSON":
        raise ValueError("not a sound GLB 2.0 file")
    return json.loads(data[20:20 + size])


def look(path, names):
    """(problems, triangles, lowest, highest, object names) for one file."""
    g, bad, tris, lo, hi = read(path), [], 0, 1e9, -1e9
    acc = g["accessors"]
    for what in ("textures", "images", "samplers", "animations", "skins"):
        if g.get(what):
            bad.append(f"has {what}")
    extra = {m["name"] for m in g.get("materials", [])} - names
    if extra:
        bad.append(f"materials not allowed: {sorted(extra)}")
    for node in g["nodes"]:
        if "mesh" not in node:
            bad.append(f"{node.get('name')} has no mesh")
            continue
        if node.get("rotation", [0, 0, 0, 1]) != [0, 0, 0, 1] or node.get("scale", [1, 1, 1]) != [1, 1, 1]:
            bad.append(f"{node['name']} is turned or scaled")
        up = node.get("translation", [0, 0, 0])[1]
        for p in g["meshes"][node["mesh"]]["primitives"]:
            a = p["attributes"]
            missing = {"POSITION", "NORMAL", "COLOR_0"} - set(a)
            if missing or "material" not in p or "indices" not in p:
                bad.append(f"{node['name']} lacks {sorted(missing) or 'a material or indices'}")
                continue
            if acc[a["COLOR_0"]]["type"] != "VEC4":
                bad.append(f"{node['name']} has no shading in its colour alpha")
            tris += acc[p["indices"]]["count"] // 3
            lo, hi = min(lo, acc[a["POSITION"]]["min"][1] + up), max(hi, acc[a["POSITION"]]["max"][1] + up)
    return bad, tris, lo, hi, [n["name"] for n in g["nodes"]]


def main():
    names, listed, failed = allowed(), json.loads((ART / "landmarks.json").read_text(encoding="utf8")), 0
    print(f"{'landmark':20}{'triangles':>10}{'MB':>7}{'height':>8}{'listed':>8}  objects")
    for key in ORDER + sorted(set(listed) - set(ORDER)):
        e = listed.get(key)
        path = ART / f"SM_LM_{key}.glb"
        if not e or not path.exists():
            print(f"{key:20} MISSING")
            failed += 1
            continue
        bad, tris, lo, hi, objects = look(path, names)
        want = [f"SM_LM_{key}", *PARTS.get(key, [])]
        bad += [f"no object called {n}" for n in want if n not in objects]
        if sorted(objects) != sorted([want[0], *e["parts"]]):
            bad.append(f"parts listed {e['parts']} but found {objects}")
        if not 5000 <= tris <= 150000:
            bad.append(f"{tris} triangles")
        if tris != e["triangles"]:
            bad.append(f"listed as {e['triangles']} triangles")
        slack = max(1.0, .02 * e["height"])
        if not e["height"] - slack <= hi <= e["height"] + (5.5 if key in ROOF_TREES else slack):
            bad.append(f"top is at {hi:.1f} m")
        if lo < -8:
            bad.append(f"reaches {-lo:.1f} m below the ground")
        if not 20 <= len(e["about"]) <= 160 or not e["source"].startswith("http") or e["file"] != path.name or len(e["origin"]) != 2:
            bad.append("the entry is not complete")
        if len(set(e["replaces"])) != len(e["replaces"]):
            bad.append("an id is listed twice")
        print(f"{key:20}{tris:>10,}{path.stat().st_size / 1e6:>7.1f}{hi:>8.1f}{e['height']:>8}  {', '.join(objects)}" + "".join(f"\n    PROBLEM: {b}" for b in bad))
        failed += bool(bad)
    stray = {p.stem[6:] for p in ART.glob("SM_LM_*.glb")} - set(listed)
    if stray:
        print("Files with no entry:", sorted(stray))
        failed += 1
    print("All good." if not failed else f"{failed} to fix.")
    sys.exit(bool(failed))


main()
