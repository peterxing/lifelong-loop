"""Look at built map tiles in Blender before they go to Unreal.

    blender -b --factory-startup --python tools\\blender\\preview_tile.py -- <city folder> <textures folder> <name> "17_11,18_11" x y z tx ty tz [lens] [hour]

x y z is the camera and tx ty tz the target, in map metres (z above the ground is up to you).
"""
import math
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import ll  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
city, tex, name, tiles = Path(a[0]), Path(a[1]), a[2], a[3].split(",")
cam, target = Vector(map(float, a[4:7])), Vector(map(float, a[7:10]))
lens = float(a[10]) if len(a) > 10 else 28
hour = float(a[11]) if len(a) > 11 else 16.0
X0, Y0, TILE = -26000, -18000, 2000
ll.reset()
C = bpy.context


def read(path):
    b = path.read_bytes()
    n, o = struct.unpack_from("<I", b, 4)[0], 8
    for _ in range(n):
        mat = b[o:o + 32].rstrip(b"\0").decode()
        nv, nt = struct.unpack_from("<II", b, o + 32)
        o += 40
        take = lambda t, k, w: np.frombuffer(b, t, k * w, o).reshape(k, w)
        p = take("<f4", nv, 3); o += nv * 12
        nr = take("i1", nv, 3); o += nv * 3
        u = take("<f4", nv, 2); o += nv * 8
        w = take("<f4", nv, 2); o += nv * 8
        c = take("u1", nv, 4); o += nv * 4
        t = take("<u4", nt, 3); o += nt * 12
        yield mat, p, nr / 127, u, c / 255, t


def image(f, data=False):
    im = bpy.data.images.load(str(f), check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    return im


def material(mat, tile):
    key = f"{mat}_{tile}" if mat == "Ground" else mat
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt, L = m.node_tree, m.node_tree.links
    bs = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"

    def mixn(kind, a_, b_, f):
        n = nt.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = kind
        for s, v in (("A", a_), ("B", b_), ("Factor", f)):
            i = n.inputs[s]
            if hasattr(v, "links"):
                L.new(v, i)
            else:
                i.default_value = v
        return n.outputs["Result"]
    bs.inputs["Roughness"].default_value = 0.75
    f = tex / f"T_{mat}_C.png"
    if f.exists():
        c = nt.nodes.new("ShaderNodeTexImage"); c.image = image(f)
        tinted = mixn("MULTIPLY", c.outputs["Color"], vc.outputs["Color"], c.outputs["Alpha"])
        ao = mixn("MULTIPLY", tinted, vc.outputs["Alpha"], 0.8)
        L.new(ao, bs.inputs["Base Color"])
        k = nt.nodes.new("ShaderNodeTexImage"); k.image = image(tex / f"T_{mat}_M.png", True)
        sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(k.outputs["Color"], sp.inputs["Color"]); L.new(sp.outputs["Red"], bs.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeTexImage"); nm.image = image(tex / f"T_{mat}_N.png", True)
        nn = nt.nodes.new("ShaderNodeNormalMap"); nn.inputs["Strength"].default_value = 0.8
        L.new(nm.outputs["Color"], nn.inputs["Color"])
        L.new(nn.outputs["Normal"], bs.inputs["Normal"])
    elif mat == "Ground":
        c = nt.nodes.new("ShaderNodeTexImage"); c.image = image(city / f"G_{tile}.png")
        sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(vc.outputs["Color"], sp.inputs["Color"])
        x = mixn("MIX", c.outputs["Color"], (*ll.rgb("5B5D62"), 1), sp.outputs["Red"])
        x = mixn("MIX", x, (*ll.rgb("C9C0AE"), 1), sp.outputs["Green"])
        x = mixn("MIX", x, (*ll.rgb("A9614C"), 1), mixn("MULTIPLY", sp.outputs["Green"], sp.outputs["Blue"], 1.0))
        L.new(mixn("MULTIPLY", x, c.outputs["Alpha"], 1.0), bs.inputs["Base Color"])
    elif mat == "Number":
        g = nt.nodes.new("ShaderNodeTexImage"); g.image = image(tex / "T_Number.png", True)
        L.new(vc.outputs["Color"], bs.inputs["Base Color"]); L.new(g.outputs["Color"], bs.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    else:
        L.new(mixn("MULTIPLY", vc.outputs["Color"], vc.outputs["Alpha"], 0.8), bs.inputs["Base Color"])
        if mat in ("Lake", "Pool"):
            bs.inputs["Roughness"].default_value = 0.08
            if mat == "Lake":
                bs.inputs["Base Color"].default_value = (*ll.rgb("2E6B70"), 1)
                for l in list(bs.inputs["Base Color"].links):
                    L.remove(l)
        if mat == "Metal":
            bs.inputs["Metallic"].default_value = 0.9; bs.inputs["Roughness"].default_value = 0.35
    return m


for tile in tiles:
    i, j = map(int, tile.split("_"))
    ox, oy = X0 + i * TILE, Y0 + j * TILE
    for kind in "GBM":
        path = city / f"{kind}_{tile}.llm"
        if not path.exists():
            continue
        for mat, p, nr, u, c, t in read(path):
            me = bpy.data.meshes.new(f"{kind}{tile}{mat}")
            me.vertices.add(len(p)); me.vertices.foreach_set("co", (p + np.array([ox, oy, 0], np.float32)).ravel())
            me.loops.add(len(t) * 3); me.loops.foreach_set("vertex_index", t.ravel())
            me.polygons.add(len(t)); me.polygons.foreach_set("loop_start", np.arange(len(t)) * 3)
            uv = me.uv_layers.new(name="UV")
            q = u[t.ravel()].copy(); q[:, 1] = 1 - q[:, 1]
            uv.data.foreach_set("uv", q.ravel())
            col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            cc = c.copy(); cc[:, :3] = np.where(cc[:, :3] <= 0.04045, cc[:, :3] / 12.92, ((cc[:, :3] + 0.055) / 1.055) ** 2.4)
            col.data.foreach_set("color", cc.astype(np.float32).ravel())
            me.update()
            me.normals_split_custom_set_from_vertices(nr.tolist())
            ob = bpy.data.objects.new(me.name, me)
            C.collection.objects.link(ob)
            me.materials.append(material(mat, tile))
    v = city / f"V_{tile}.npy"
    if v.exists():
        veg = np.load(v)
        blob = ll.sphere("_blob", 1, (0, 0, 0), "4C7F38", "LL_Leaf", detail=2)
        blob.location = (0, 0, -5000)
        pal = blob.data
        size = np.array([(10, 5, 9)] * 3 + [(7, 6, 8)] * 2 + [(6, 5, 7), (5, 4, 6), (3, 2.4, 3), (3, 3, 9), (4, 3, 9), (6, 8, 12), (6, 8, 13), (7, 9, 14), (4, 3, 3), (1, .8, .7), (1, .8, .7), (1, .8, .7), (1, .7, .6)])
        near = np.hypot(veg["x"] - cam.x, veg["y"] - cam.y)
        for r in veg[np.argsort(near)[:2600]]:
            o = bpy.data.objects.new("tree", pal)
            s = size[r["k"]] * r["size"] / 1000
            o.location, o.scale = (r["x"], r["y"], r["z"] + s[2]), (s[0], s[0], s[1])
            C.collection.objects.link(o)
sea = ll.mesh("_sea", [(-6e4, -6e4, 0), (6e4, -6e4, 0), (6e4, 6e4, 0), (-6e4, 6e4, 0)], [(0, 1, 2, 3)], "2F7F8E", "LL_Water")
cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.clip_end = 60000; cd.clip_start = 0.5
co = bpy.data.objects.new("cam", cd); C.collection.objects.link(co); co.location = cam; co.rotation_euler = (target - cam).to_track_quat("-Z", "Y").to_euler()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); C.collection.objects.link(sun)
sun.data.energy, sun.data.angle, sun.data.color = 4.5, 0.02, (1, 0.93, 0.82)
el = math.radians(max(6, 90 - abs(hour - 13) * 15))
sun.rotation_euler = (math.pi / 2 - el, 0, math.radians(-70 if hour > 13 else 110) + math.pi)
sc = C.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.65, 0.95, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
sc.camera = co; sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 1440, 810
sc.eevee.taa_render_samples = 24
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
ll.PREVIEWS.mkdir(parents=True, exist_ok=True)
sc.render.filepath = str(ll.PREVIEWS / f"{name}.png")
bpy.ops.render.render(write_still=True)
print("PREVIEW", sc.render.filepath)
