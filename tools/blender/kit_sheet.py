"""Look closely at finished GLB files: close-ups of one asset, or tiles of many for a contact sheet.

    blender.exe -b --factory-startup --python kit_sheet.py -- close SM_LoopBus angle,height,zoom[,x,y,z[,eye]] ...
    blender.exe -b --factory-startup --python kit_sheet.py -- tiles SM_Bench SM_Bin ... [--back] [--top]
    blender.exe -b --factory-startup --python kit_sheet.py -- group sheetname angle,height,zoom gap SM_Bench SM_Bin ...

Tiles go to _ll-cache/previews/kit/tiles; `py kit_sheet.py paste kit_street_1 SM_Bench SM_Bin ...` lays them out on one
labelled sheet (that last step runs in ordinary Python, not Blender).
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
OUT = ROOT.parent / "_ll-cache" / "previews"


def paste(name, names, cols=4, views=("a",)):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("segoeui.ttf", 17)
    tiles = []
    for n in names:
        for v in views:
            p = OUT / "kit" / "tiles" / f"{n}_{v}.png"
            if p.exists():
                im = Image.open(p).convert("RGB")
                ImageDraw.Draw(im).text((10, 6), n.replace("SM_", "") + ("" if v == "a" else {"b": "  back", "t": "  above"}[v]), fill=(40, 46, 56), font=font)
                tiles.append(im)
    w, h = tiles[0].size
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * w + (cols + 1) * 6, rows * h + (rows + 1) * 6), (250, 248, 242))
    for i, t in enumerate(tiles):
        sheet.paste(t, (6 + (i % cols) * (w + 6), 6 + (i // cols) * (h + 6)))
    sheet.save(OUT / f"{name}.png")
    print("SHEET", OUT / f"{name}.png", sheet.size)


if len(sys.argv) > 1 and sys.argv[1] == "paste":
    args = sys.argv[2:]
    cols = next((int(a.split("=")[1]) for a in args if a.startswith("--cols=")), 4)
    views = next((a.split("=")[1] for a in args if a.startswith("--views=")), "a")
    args = [a for a in args if not a.startswith("--")]
    paste(args[0], args[1:], cols, views)
    sys.exit()

sys.path.insert(0, str(HERE))
import bpy
import kit_util as K
import ll
from mathutils import Matrix, Vector


def find(name):
    hits = [p for p in ll.ART.rglob(f"{name}.glb") if p.parent.name in ("nature", "street", "vehicles", "school", "sets")]
    if not hits:
        sys.exit(f"No GLB called {name}")
    return hits[0]


def load(name):
    """Import a finished GLB exactly as exported, with the preview materials put back."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(find(name)))
    objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    came = {m: m.name.split(".")[0] for o in objs for m in o.data.materials}
    for m, name in came.items():                            # step aside, or ll.material would hand the importer's version back
        m.name = f"file {name}"
    for o in objs:
        at = o.data.color_attributes[0]
        at.name = "Color"
        o.data.color_attributes.active_color = o.data.color_attributes["Color"]
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = ll.material(came[m])
    bpy.context.view_layer.update()
    return objs


def numbers(s):
    v = [None if x in ("", "-") else float(x) for x in s.split(",")]
    return v + [None] * (7 - len(v))


def fit(objs, angle, height, size, margin=0.90):
    """Zoom and target for K.look so that every point of the objects is inside the picture, centred."""
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    a = math.radians(angle)
    d = Vector((math.sin(a), -math.cos(a), height)).normalized()
    right = Vector((math.cos(a), math.sin(a), 0))
    up = d.cross(right)
    wide, tall = 0.36 * margin, 0.36 * size[1] / size[0] * margin        # half the picture at distance 1, for a 50 mm lens
    mid, far = (lo + hi) / 2, 1.0
    for _ in range(12):
        q = [((p - mid).dot(right), (p - mid).dot(up), (p - mid).dot(d)) for p in pts]
        far = max(z + max(abs(x) / wide, abs(y) / tall) for x, y, z in q)
        xs, ys = [x / (far - z) for x, _, z in q], [y / (far - z) for _, y, z in q]
        mid += (right * (min(xs) + max(xs)) + up * (min(ys) + max(ys))) / 2 * far
    corners = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in corners) for i in range(3)]) for f in (min, max))
    fov = 2 * math.atan(0.36 * size[1] / size[0])
    return max((hi - lo).length / 2, 0.01) / math.sin(fov / 2) * 0.92 / far, tuple(mid)


args = sys.argv[sys.argv.index("--") + 1:]
mode, args = args[0], args[1:]
flags = [a for a in args if a.startswith("--")]
args = [a for a in args if not a.startswith("--")]

if mode == "close":
    ll.reset()
    objs = load(args[0])
    for i, a in enumerate(args[1:]):
        angle, height, zoom, x, y, z, eye = numbers(a)
        K.look(f"{args[0]}_close{i + 1}", objs, angle, height or 0, zoom, None if x is None else (x, y, z), eye, size=(1100, 760))
elif mode == "tiles":
    size = (640, 490)
    for n in args:
        ll.reset()
        objs = load(n)
        views = [("a", -32 if "--left" in flags else 32, 0.40)] + [("b", 205, 0.40)] * ("--back" in flags) + [("t", 200, 1.6)] * ("--top" in flags)
        for tag, angle, height in views:
            zoom, target = fit(objs, angle, height, size)
            K.look(f"tiles/{n}_{tag}", objs, angle, height, zoom, target, size=size)
elif mode == "group":
    name, view, gap = args[0], numbers(args[1]), float(args[2])
    ll.reset()
    x, everything = 0.0, []
    for n in args[3:]:
        objs = load(n)
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        for o in objs:
            if o.parent is None:
                o.matrix_world = Matrix.Translation((x - x0, 0, 0)) @ o.matrix_world
        x += x1 - x0 + gap
        everything += objs
    bpy.context.view_layer.update()
    K.look(name, everything, view[0], view[1] or 0, view[2], None if view[3] is None else tuple(view[3:6]), view[6], size=(1500, 760))
