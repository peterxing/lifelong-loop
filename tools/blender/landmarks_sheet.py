"""Portraits and contact sheets of the finished landmarks, made from the exported GLB files themselves.

First, in Blender (through tools/slot.py):  blender -b --factory-startup --python tools/blender/landmarks_sheet.py -- [names]
Then, in plain Python:                      py tools/blender/landmarks_sheet.py
The pictures go to _ll-cache/previews: hero_<name>.png, and landmarks_1.png onwards with six landmarks on each.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parents[1] / "Art" / "landmarks"
OUT = HERE.parents[2] / "_ll-cache" / "previews"

# name: compass bearing the camera stands at, its height in degrees, lens, sun (bearing, height), and the part to fill the frame with (x0, x1, y0, y1, z0, z1)
VIEWS = {
    "marina_bay_sands": (300, 7, 50, (250, 42), (-90, 90, -150, 185, 0, 215)),
    "esplanade": (212, 15, 45, (240, 42), None),
    "singapore_flyer": (124, 3, 50, (165, 42), None),
    "supertree_grove": (222, 13, 45, (250, 42), None),
    "garden_domes": (152, 14, 45, (185, 42), None),
    "merlion": (152, 5, 60, (185, 45), (20, 36, 48, 62, 0, 12)),
    "artscience": (300, 9, 50, (250, 42), (-45, 45, -45, 45, 0, 62)),
    "the_hive": (201, 9, 45, (235, 42), None),
    "adm_ntu": (134, 27, 45, (190, 45), None),
    "utown": (232, 24, 45, (260, 45), (-135, 175, -190, 150, 0, 80)),
    "lasalle": (45, 24, 45, (90, 48), None),
    "fusionopolis": (188, 15, 50, (225, 42), None),
    "national_library": (318, 11, 50, (285, 42), None),
    "moe_hq": (172, 9, 50, (205, 44), None),
    "jewel_changi": (215, 27, 50, (150, 48), None),
    "changi_tower": (223, 3, 50, (255, 42), None),
    "national_stadium": (232, 21, 50, (265, 45), None),
    "pinnacle_duxton": (140, 9, 50, (175, 42), None),
    "sultan_mosque": (124, 10, 50, (155, 42), None),
    "buddha_tooth": (134, 12, 50, (160, 42), None),
    "national_gallery": (134, 13, 50, (165, 42), None),
    "helix_bridge": (300, 13, 60, (255, 42), (40, 82, -110, 10, -4, 14)),
    "henderson_waves": (208, 4, 60, (225, 42), (-70, 95, -60, 50, 12, 44)),
    "interlace": (228, 24, 50, (260, 45), None),
    "lifelong_learning": (306, 9, 45, (300, 42), None),
}
SIZE = (1200, 800)


def portraits(names, level=-.05, tag="hero"):
    """level: height of the ground in the picture; lower it to see how a model's foundations look where the real ground dips."""
    import math

    import bpy
    import numpy as np
    sys.path.insert(0, str(HERE))
    import ll
    import lm_kit as k
    for name in names:
        ll.reset()
        bpy.ops.import_scene.gltf(filepath=str(ART / f"SM_LM_{name}.glb"))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        brought = {m: m.name.split(".")[0] for m in bpy.data.materials}
        for m in brought:                                          # the game swaps materials by name, and so does this
            m.name = "_" + m.name
        points = []
        for o in objs:
            if "Color" not in o.data.color_attributes:
                raise ValueError(f"{name}: {o.name} came back without its colours")
            for s in o.material_slots:
                s.material = ll.material(brought[s.material])
            co = np.empty(len(o.data.vertices) * 3)
            o.data.vertices.foreach_get("co", co)
            points.append(np.c_[co.reshape(-1, 3), np.ones(len(co) // 3)] @ np.array(o.matrix_world).T[:, :3])
        P = np.vstack(points)
        bearing, lift, lens, sun, box = VIEWS[name]
        if box:
            P = P[np.all([(P[:, i] >= box[2 * i]) & (P[:, i] <= box[2 * i + 1]) for i in range(3)], axis=0)]
        else:
            P = P[P[:, 2] > -.5]                                   # leave out the foundations
        b, e = math.radians(bearing), math.radians(lift)
        out = np.array((math.sin(b) * math.cos(e), math.cos(b) * math.cos(e), math.sin(e)))
        right = np.cross(-out, (0, 0, 1))
        right /= np.linalg.norm(right)
        up = np.cross(right, -out)
        tx = 18 / lens * .93
        ty = tx * SIZE[1] / SIZE[0]
        c = (P.min(0) + P.max(0)) / 2
        for _ in range(20):                                        # step back until everything fits, and keep it in the middle
            q = P - c
            x, y, z = q @ right, q @ up, q @ out
            far = max((z + abs(x) / tx).max(), (z + abs(y) / ty).max())
            sx, sy = x / (far - z), y / (far - z)
            c = c + right * far * (sx.max() + sx.min()) / 2 + up * far * (sy.max() + sy.min()) / 2
        cam = c + out * far
        cam[2] = max(cam[2], 1.7)
        k.shot(f"{tag}_{name}", tuple(cam), tuple(c), lens, size=SIZE, sun=sun, samples=48, level=level)


def sheets():
    from PIL import Image, ImageDraw, ImageFont
    data, names = json.loads((ART / "landmarks.json").read_text(encoding="utf8")), list(VIEWS)
    w, h, bar, gap = 640, 427, 58, 14
    title, small = ImageFont.truetype("segoeuib.ttf", 22), ImageFont.truetype("segoeui.ttf", 16)
    for n in range(0, len(names), 6):
        six = names[n:n + 6]
        rows = (len(six) + 2) // 3
        sheet = Image.new("RGB", (3 * w + 4 * gap, rows * (h + bar) + (rows + 1) * gap), "#f6ebd3")
        dr = ImageDraw.Draw(sheet)
        for i, name in enumerate(six):
            x, y = gap + i % 3 * (w + gap), gap + i // 3 * (h + bar + gap)
            sheet.paste(Image.open(OUT / f"hero_{name}.png").convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
            e = data[name]
            dr.text((x + 4, y + h + 4), f"{n + i + 1}. {e['name']}", fill="#2e3138", font=title)
            dr.text((x + 4, y + h + 33), f"{e['height']:g} m high, {e['triangles']:,} triangles", fill="#6b645a", font=small)
        path = OUT / f"landmarks_{n // 6 + 1}.png"
        sheet.save(path)
        print(path, sheet.size)


if __name__ == "__main__":
    if "bpy" in sys.modules:
        portraits([a for a in sys.argv[sys.argv.index("--") + 1:] if a in VIEWS] if "--" in sys.argv and any(a in VIEWS for a in sys.argv) else list(VIEWS))
    else:
        sheets()
