"""Shared Blender helpers for Lifelong Loop's art: one palette, one set of materials, one way to export.

Every model script imports this file:

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); import ll

Conventions (docs/ART.md has the reasons):
  * metres, Z up; the FRONT of an object faces -Y; its origin is on the ground at its centre
  * base colour lives in the colour attribute "Color"; alpha is ambient occlusion (1 = open sky),
    except on LL_Leaf, where alpha is how much the wind moves that point (0 = fixed)
  * only the material names in MATERIALS are allowed; the game swaps in its own materials by name
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "Art"
PREVIEWS = ROOT.parent / "_ll-cache" / "previews"

# name: (roughness, metallic, emission strength, alpha)
MATERIALS = {
    "LL_Paint": (0.65, 0.0, 0.0, 1), "LL_Gloss": (0.22, 0.0, 0.0, 1), "LL_Metal": (0.35, 1.0, 0.0, 1),
    "LL_Glass": (0.08, 0.0, 0.0, 1), "LL_GlassClear": (0.05, 0.0, 0.0, 0.25), "LL_Leaf": (0.7, 0.0, 0.0, 1),
    "LL_Emit": (0.5, 0.0, 4.0, 1), "LL_Water": (0.05, 0.0, 0.0, 1), "LL_Screen": (0.2, 0.0, 1.5, 1),
    "LL_Skin": (0.55, 0.0, 0.0, 1), "LL_Cloth": (0.85, 0.0, 0.0, 1), "LL_Hair": (0.5, 0.0, 0.0, 1), "LL_Eye": (0.08, 0.0, 0.0, 1),
    # Paint that the browser game recolours, so one plane can fly for several airlines: A is the tail, B the trim.
    "LL_LiveryA": (0.22, 0.0, 0.0, 1), "LL_LiveryB": (0.22, 0.0, 0.0, 1),
}

# The city's palette (sRGB hex). Warm light, clean pastels, deep tropical greens.
PALETTE = {
    "cream": "F6EBD3", "white": "F4F1EA", "warm_grey": "B9B2A7", "concrete": "C9C4B8", "asphalt": "4A4C52", "charcoal": "2E3138",
    "loop_green": "0F7C66", "loop_cream": "FBF1D8", "loop_yellow": "FFC53D", "coral": "F2785C", "terracotta": "C8583A", "brick": "A8482F",
    "sky": "8FC7E8", "sea": "2C8FA8", "navy": "24406B", "teal": "2BA6A0", "mint": "A8DCC5", "sage": "8DAA7B", "leaf_dark": "2F6B34", "leaf": "4C9A3F",
    "leaf_light": "86C24A", "leaf_yellow": "C5D24B", "bark": "7A5B43", "bark_dark": "57402F", "timber": "C39662", "timber_dark": "8B5E3C",
    "pink": "F3A6B4", "magenta": "D8437E", "lilac": "B9A5DD", "plum": "6D3F6E", "sun": "FFD66B", "orange": "F59A3E", "red": "D9412F", "steel": "9AA6AE", "glass": "2F4A5A",
}


def rgb(c):
    """Hex or palette name -> linear RGB."""
    if isinstance(c, str):
        c = PALETTE.get(c, c).lstrip("#")
        c = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    return tuple(c)[:3]


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.render.fps = 30


def material(name):
    if name not in MATERIALS:
        raise ValueError(f"{name} is not one of the allowed materials")
    m = bpy.data.materials.get(name)
    if m:
        return m
    rough, metal, emit, alpha = MATERIALS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = name not in ("LL_Leaf", "LL_Cloth")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if name == "LL_Leaf":
        nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Subsurface Weight"].default_value = 0.15
    else:
        ao = nt.nodes.new("ShaderNodeMix")
        ao.data_type, ao.blend_type = "RGBA", "MULTIPLY"
        ao.inputs["Factor"].default_value = 0.85
        nt.links.new(col.outputs["Color"], ao.inputs["A"])
        nt.links.new(col.outputs["Alpha"], ao.inputs["B"])
        nt.links.new(ao.outputs["Result"], b.inputs["Base Color"])
    if emit:
        nt.links.new(col.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def mesh(name, verts, faces, color="white", mat="LL_Paint", smooth=False):
    """Make an object from raw vertices and faces, one colour, one material."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(material(mat))
    paint(o, color)
    if smooth:
        shade(o)
    return o


def paint(o, color, alpha=1.0, where=None):
    """Colour an object, or only the faces for which where(center, normal) is true.

    color may be a colour, or a function of the vertex position returning a colour.
    """
    me = o.data
    at = me.color_attributes.get("Color") or me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = at
    fixed = None if callable(color) else (*rgb(color), alpha)
    for p in me.polygons:
        if where and not where(p.center, p.normal):
            continue
        for li in p.loop_indices:
            if fixed:
                at.data[li].color = fixed
            else:
                at.data[li].color = (*rgb(color(me.vertices[me.loops[li].vertex_index].co)), alpha)
    return o


def wind(o, fn):
    """Set LL_Leaf wind weight (alpha) from a function of the vertex position."""
    at = o.data.color_attributes["Color"]
    for l in o.data.loops:
        c = at.data[l.index].color
        at.data[l.index].color = (c[0], c[1], c[2], max(0.0, min(1.0, fn(o.data.vertices[l.vertex_index].co))))


def shade(o, angle=35):
    """Smooth shading that keeps edges sharper than `angle` degrees."""
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    return o


def from_bm(name, bm, color="white", mat="LL_Paint", smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(material(mat))
    paint(o, color)
    if smooth:
        shade(o)
    return o


def box(name, size, at=(0, 0, 0), color="white", mat="LL_Paint", bevel=0.0, segments=2, rot=0.0):
    """A box sitting on z = at.z. size = (x, y, z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=min(bevel, min(size) * 0.49), segments=segments, profile=0.5, affect="EDGES")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(at) + Vector((0, 0, size[2] / 2))) @ Matrix.Rotation(rot, 4, "Z"), verts=bm.verts)
    return from_bm(name, bm, color, mat, smooth=bool(bevel))


def cylinder(name, r, h, at=(0, 0, 0), color="white", mat="LL_Paint", sides=20, r2=None, caps=True, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h)
    if bevel:
        rim = [e for e in bm.edges if e.is_manifold and abs(e.calc_face_angle(0)) > 1.0]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, segments=2, profile=0.5, affect="EDGES")
    bmesh.ops.translate(bm, vec=Vector(at) + Vector((0, 0, h / 2)), verts=bm.verts)
    return from_bm(name, bm, color, mat, smooth=True)


def sphere(name, r, at=(0, 0, 0), color="white", mat="LL_Paint", scale=(1, 1, 1), detail=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bmesh.ops.translate(bm, vec=at, verts=bm.verts)
    return from_bm(name, bm, color, mat, smooth=True)


def tube(name, points, radius, color="white", mat="LL_Paint", sides=8, closed=False, caps=True):
    """A pipe along points. radius may be a number or one value per point."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    rad = radius if hasattr(radius, "__len__") else [radius] * n
    bm, rings, up = bmesh.new(), [], None
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if (i or closed) else p
        b = pts[(i + 1) % n] if (i < n - 1 or closed) else p
        d = (b - a).normalized()
        if up is None:
            up = d.orthogonal().normalized()
        up = (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        rings.append([bm.verts.new(p + (up * math.cos(t) + side * math.sin(t)) * rad[i]) for t in (k * math.tau / sides for k in range(sides))])
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    if caps and not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bm(name, bm, color, mat, smooth=True)


def prism(name, outline, z0, z1, color="white", mat="LL_Paint", holes=(), top=None):
    """Extrude a footprint (list of x, y) from z0 to z1. top recolours the roof."""
    from mathutils.geometry import tessellate_polygon
    loops = [list(outline)] + [list(h) for h in holes]
    area = lambda l: sum(l[i - 1][0] * l[i][1] - l[i][0] * l[i - 1][1] for i in range(len(l)))
    loops = [l if (area(l) > 0) == (i == 0) else l[::-1] for i, l in enumerate(loops)]
    flat = [p for l in loops for p in l]
    n = len(flat)
    verts = [(x, y, z0) for x, y in flat] + [(x, y, z1) for x, y in flat]
    faces, k = [], 0
    for l in loops:
        for i in range(len(l)):
            j = (i + 1) % len(l)
            faces.append((k + i, k + j, n + k + j, n + k + i))
        k += len(l)
    for t in tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops]):
        a, b, c = (Vector((*flat[i], 0)) for i in t)
        t = t if (b - a).cross(c - a).z > 0 else t[::-1]
        faces.append(tuple(n + i for i in t))
    o = mesh(name, verts, faces, color, mat)
    if top is not None:
        paint(o, top, where=lambda c, nrm: nrm.z > 0.9)
    return o


def join(name, objs):
    """Join objects into one, keeping materials and colours."""
    objs = [o for o in objs if o]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        for m in list(o.modifiers):
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = o.data.name = name
    return o


def copy(o, at=(0, 0, 0), rot=0.0, scale=1.0):
    c = o.copy()
    c.data = o.data.copy()
    c.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Scale(scale, 4) @ o.matrix_world
    bpy.context.collection.objects.link(c)
    return c


def bake_ao(o, distance=None, samples=24, ground=True):
    """Bake ambient occlusion into the alpha of "Color" (not for LL_Leaf parts)."""
    sc = bpy.context.scene
    old = sc.render.engine
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    size = max(o.dimensions)
    sc.world.light_settings.distance = distance or max(0.3, size * 0.25)
    floor = None
    if ground:
        s = size * 4
        floor = mesh("_floor", [(-s, -s, -0.002), (s, -s, -0.002), (s, s, -0.002), (-s, s, -0.002)], [(0, 1, 2, 3)])
    me = o.data
    ao = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = ao
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    col, ao = me.color_attributes["Color"], me.color_attributes["AO"]
    leaf = {i for i, m in enumerate(me.materials) if m and m.name == "LL_Leaf"}
    for p in me.polygons:
        if p.material_index in leaf:
            continue
        for li in p.loop_indices:
            c = col.data[li].color
            col.data[li].color = (c[0], c[1], c[2], ao.data[li].color[0])
    me.color_attributes.remove(ao)
    me.color_attributes.active_color = me.color_attributes["Color"]
    if floor:
        bpy.data.objects.remove(floor, do_unlink=True)
    sc.render.engine = old
    return o


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def export(objs, category, name):
    """Write Art/<category>/<name>.glb. Several objects stay separate nodes (doors, wheels)."""
    objs = objs if isinstance(objs, (list, tuple)) else [objs]
    path = ART / category / f"{name}.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    for o in objs:
        for m in o.data.materials:
            if m is None or m.name not in MATERIALS:
                raise ValueError(f"{o.name} uses {m and m.name}, which isn't an allowed material")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True, export_tangents=False,
                              export_materials="EXPORT", export_vertex_color="ACTIVE", export_animations=False, export_cameras=False, export_lights=False)
    print(f"EXPORT {category}/{name}: {sum(tris(o) for o in objs)} triangles, {path.stat().st_size / 1024:.0f} KB")
    return path


def preview(name, angle=35, height=0.45, size=(960, 640), zoom=1.0, target=None, hour=16.0, objs=None, floor=True, engine="BLENDER_EEVEE"):
    """Render a quick look to _ll-cache/previews/<name>.png. angle is degrees from the front (-Y)."""
    sc = bpy.context.scene
    objs = objs or [o for o in sc.objects if o.type == "MESH" and not o.hide_render and not o.name.startswith("_")]
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    mid = Vector(target) if target else (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.01)
    made = []
    if floor:
        s = radius * 14
        made.append(mesh("_floor", [(-s, -s, lo.z - 0.002), (s, -s, lo.z - 0.002), (s, s, lo.z - 0.002), (-s, s, lo.z - 0.002)], [(0, 1, 2, 3)], "D9D3C4"))
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    cam.data.lens = 50
    cam.data.clip_end = radius * 60 + 100
    a = math.radians(angle)
    d = Vector((math.sin(a), -math.cos(a), height)).normalized()
    fov = 2 * math.atan(18 / 50 * min(1, size[1] / size[0] * 1.0))
    cam.location = mid + d * (radius / math.sin(fov / 2) * 0.92 / zoom)
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 4.2, math.radians(2.5), (1.0, 0.93, 0.82)
    sun.rotation_euler = (math.radians(48), math.radians(8), math.radians(38))
    for o in (cam, sun):
        bpy.context.collection.objects.link(o)
        made.append(o)
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.55, 0.74, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.75
    sc.camera = cam
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(PREVIEWS / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    for o in made:
        bpy.data.objects.remove(o, do_unlink=True)
    print("PREVIEW", sc.render.filepath)
