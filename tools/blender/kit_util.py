"""Extra helpers shared by the kit scripts (nature, street, school): soft boxes, painting, foliage, wrapped skins.

The palette, materials, basic shapes, ambient occlusion and export all come from ll.py. This file adds what a kit
of parts needs on top: edges that catch light at a low triangle count, colour that varies gently, leaf masses built
from lumps, and body panels drawn flat (like a blueprint) then wrapped onto a curved vehicle.
"""
import fnmatch
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, str(Path(__file__).parent))
import ll

ASSETS = {}
UP = Vector((0, 0, 1))


# ---------------------------------------------------------------- running

def asset(category, name, **options):
    """Register a function that builds one asset and returns its object, or a list of objects (moving parts)."""
    def wrap(fn):
        ASSETS[name] = (category, fn, options)
        return fn
    return wrap


def run(*categories):
    """Build every asset of these categories, or those named after `--`. Add --look for previews, --draft to skip slow steps, --parts to count triangles."""
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    flags = [a for a in args if a.startswith("--")]
    wanted = [a for a in args if not a.startswith("--")]
    if wanted:
        names = [n for n in ASSETS if any(fnmatch.fnmatch(n, w) or fnmatch.fnmatch(n, "SM_" + w) for w in wanted)]
    else:
        names = [n for n in ASSETS if not categories or ASSETS[n][0] in categories]
    if not names:
        sys.exit(f"No asset matches {wanted}")
    if "--parts" in flags:                                  # show where the triangles go
        join = ll.join

        def counted(name, objs):
            if name in ASSETS:
                report(objs, name, 24)
            return join(name, objs)
        ll.join = counted
    for name in names:
        category, fn, opt = ASSETS[name]
        start = time.time()
        ll.reset()
        random.seed(name)
        objs = fn()
        objs = list(objs) if isinstance(objs, (list, tuple)) else [objs]
        for o in objs:
            tidy(o)
        if "--draft" not in flags and opt.get("ao", True):
            for o in objs:
                ao(o, distance=opt.get("ao_distance"), samples=opt.get("ao_samples", 48), ground=opt.get("ground", True), floor=opt.get("ao_floor", 0.22))
        if opt.get("export", True):
            ll.export(objs, category, name)
        print(f"BUILT {name} in {time.time() - start:.1f}s", flush=True)
        if "--look" in flags:
            for i, view in enumerate(opt.get("views", [(32, 0.42, 1.0), (205, 0.30, 1.0)])):
                look(f"{name}_{'abcdef'[i]}", objs, *view, size=opt.get("size", (900, 640)))
    import kit_manifest
    for problem in kit_manifest.write(quiet=True):
        print("WARN", problem, flush=True)


def tidy(o):
    """Drop degenerate and doubled faces so every file is valid, keeping custom normals and colours."""
    me = o.data
    me.calc_loop_triangles()
    bad = [p.index for p in me.polygons if p.area < 1e-10]
    if bad:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in bad], context="FACES_ONLY")
        bm.to_mesh(me)
        bm.free()
    me.validate(clean_customdata=False)
    me.update()
    return o


def look(name, objs, angle=32, height=0.42, zoom=1.0, target=None, eye=None, size=(900, 640)):
    """ll.preview with the ground where the game has it (z = 0) and, if eye is given, a camera at that height above it."""
    (ll.PREVIEWS / "kit").mkdir(parents=True, exist_ok=True)
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    big = max((hi - lo).length, 0.02)
    s = big * 60
    floor = ll.mesh("_ground", [(-s, -s, -0.002), (s, -s, -0.002), (s, s, -0.002), (-s, s, -0.002)], [(0, 1, 2, 3)], "D9D3C4")
    mid = Vector(target) if target else (lo + hi) / 2
    if eye is not None:
        fov = 2 * math.atan(18 / 50 * min(1, size[1] / size[0]))
        away = big / 2 / math.sin(fov / 2) * 0.92 / zoom
        height = (eye - mid.z) / max(away, 0.1)
    ll.preview(f"kit/{name}", angle=angle, height=height, zoom=zoom, target=tuple(mid), size=size, objs=objs, floor=False)
    bpy.data.objects.remove(floor, do_unlink=True)


def ao(o, distance=None, samples=48, ground=True, floor=0.22):
    """ll.bake_ao, then average the noise between corners that share a point and keep the darkest creases readable."""
    if all(m.name == "LL_Leaf" for m in o.data.materials):
        return o
    ll.bake_ao(o, distance=distance, samples=samples, ground=ground)
    c, solid = rgba(o), ~leaf_mask(o)
    key = np.concatenate([corner_points(o), np.round(corner_normals(o) * 2)], axis=1)
    _, inv = np.unique(np.round(key, 4), axis=0, return_inverse=True)
    inv = inv.ravel()
    mean = np.bincount(inv, c[:, 3]) / np.maximum(np.bincount(inv), 1)
    c[solid, 3] = floor + (1 - floor) * np.clip(mean[inv][solid], 0, 1) ** 0.85
    c[face_mask(o, lambda p: o.data.materials[p.material_index].name in ("LL_Emit", "LL_Screen", "LL_GlassClear", "LL_Glass")), 3] = 1
    mark = o.data.attributes.get("clean")
    if mark:
        keep = np.array([d.value for d in mark.data]) > 0.5
        keep = face_mask(o, lambda p: keep[p.index])
        c[keep, 3] = np.maximum(c[keep, 3], 0.86)
        o.data.attributes.remove(o.data.attributes["clean"])
    set_rgba(o, c)
    return o


def clean(o):
    """Mark an object's faces as printed graphics: ambient occlusion shouldn't dirty them."""
    a = o.data.attributes.new("clean", "FLOAT", "FACE")
    a.data.foreach_set("value", [1.0] * len(o.data.polygons))
    return o


# ---------------------------------------------------------------- reading and writing colours in bulk

def rgba(o):
    at = o.data.color_attributes["Color"]
    a = np.empty(len(at.data) * 4, np.float32)
    at.data.foreach_get("color", a)
    return a.reshape(-1, 4)


def set_rgba(o, a):
    o.data.color_attributes["Color"].data.foreach_set("color", np.asarray(a, np.float32).ravel())
    o.data.update()


def corner_points(o):
    me = o.data
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)[vi]


def corner_normals(o):
    me = o.data
    n = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", n)
    return n.reshape(-1, 3)


def leaf_mask(o):
    """True for each corner whose face is LL_Leaf."""
    me = o.data
    leaf = np.array([bool(m and m.name == "LL_Leaf") for m in me.materials] or [False])
    mi = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mi)
    total = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", total)
    return np.repeat(leaf[np.minimum(mi, len(leaf) - 1)], total)


def face_mask(o, test):
    """True for each corner whose face passes test(polygon)."""
    out = np.zeros(len(o.data.loops), bool)
    for p in o.data.polygons:
        if test(p):
            out[p.loop_start:p.loop_start + p.loop_total] = True
    return out


def smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def tint(o, fn):
    """Recolour with fn(points, normals, colours) -> colours, all arrays of corners."""
    c = rgba(o)
    c[:, :3] = np.clip(fn(corner_points(o), corner_normals(o), c[:, :3].astype(np.float64)), 0, 1)
    set_rgba(o, c)
    return o


def grade(o, low=0.80, high=1.06, z0=None, z1=None, sky=0.05):
    """The kit's house style: a little darker at the foot, a little lighter on top."""
    def f(p, n, c):
        a = p[:, 2].min() if z0 is None else z0
        b = p[:, 2].max() if z1 is None else z1
        t = smooth01((p[:, 2] - a) / max(b - a, 1e-6))
        return c * (low + (high - low) * t + sky * n[:, 2])[:, None]
    return tint(o, f)


def mottle(o, amount=0.08, size=0.5, seed=0, warm=0.0):
    """Gentle uneven tone, like old paint, stone or bark."""
    off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))

    def f(p, n, c):
        cache = {}
        v = np.empty(len(p))
        for i, q in enumerate(map(tuple, p)):
            if q not in cache:
                cache[q] = noise.noise(Vector(q) / size + off)
            v[i] = cache[q]
        out = c * (1 + v * amount * 2)[:, None]
        if warm:
            out[:, 0] *= 1 + v * warm
            out[:, 2] *= 1 - v * warm
        return out
    return tint(o, f)


def vary(color, amount=0.06, rng=random):
    """The same colour, very slightly different: no two planks, bricks or books match exactly."""
    k = 1 + rng.uniform(-amount, amount)
    return tuple(max(0.0, min(1.0, x * k * (1 + rng.uniform(-amount, amount) * 0.4))) for x in ll.rgb(color))


def dim(color, k):
    return tuple(min(1.0, x * k) for x in ll.rgb(color))


# ---------------------------------------------------------------- shapes

def crisp(o, angle=50):
    """Smooth shading that leaves big faces flat and turns narrow bevels into soft highlights."""
    ll.shade(o, angle)
    m = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    m.mode, m.weight, m.keep_sharp = "FACE_AREA", 100, True
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def place(o, at=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Move, turn (degrees about x, y, z) and scale an object's points for good, about the world origin."""
    if not hasattr(scale, "__len__"):
        scale = (scale,) * 3
    r = Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")
    m = Matrix.Translation(Vector(at)) @ r @ Matrix.Diagonal((*scale, 1))
    o.data.transform(m)
    if m.determinant() < 0:
        o.data.flip_normals()
    o.data.update()
    return o


def slab(name, size, at=(0, 0, 0), color="white", mat="LL_Paint", r=0.02, rot=(0, 0, 0), taper=(1, 1), seg=1, cuts=None):
    """A soft-edged box standing on at. One chamfer with weighted normals reads as a round edge for 44 triangles.

    taper shrinks the top in x and y. cuts adds loops at given heights (0 to 1) so shading and AO have somewhere to sit.
    """
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    r = min(r, min(size) * 0.45)
    if r > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=seg, profile=0.5, affect="EDGES")
    for k in cuts or ():
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, (k - 0.5) * sz), plane_no=(0, 0, 1))
    for v in bm.verts:
        t = v.co.z / sz + 0.5
        v.co.x *= 1 + (taper[0] - 1) * t
        v.co.y *= 1 + (taper[1] - 1) * t
        v.co.z += sz / 2
    o = ll.from_bm(name, bm, color, mat)
    crisp(o)
    return place(o, at, rot)


def decal(name, outline, at=(0, 0, 0), color="white", rot=(90, 0, 0), mat="LL_Paint", holes=()):
    """A flat printed shape, drawn as (x, z) and facing -Y. Costs only its triangles."""
    loops = [ccw(outline)] + [ccw(h)[::-1] for h in holes]
    first = [sum(len(l) for l in loops[:i]) for i in range(len(loops))]
    o = ll.mesh(name, [(p[0], p[1], 0) for l in loops for p in l], [tuple(first[l] + i for l, i in t) for t in fill(loops)], color, mat)
    return clean(place(o, at, rot))


def double(o):
    """Give a flat sheet a second side, so it can be seen from both."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    back = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])["geom"]
    bmesh.ops.reverse_faces(bm, faces=[f for f in back if isinstance(f, bmesh.types.BMFace)])
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o


def report(parts, title="parts", top=14):
    """Print where the triangles go, by part name."""
    count = {}
    for o in parts:
        n = o.name.split(".")[0]
        a, b = count.get(n, (0, 0))
        count[n] = (a + ll.tris(o), b + 1)
    rows = sorted(count.items(), key=lambda q: -q[1][0])[:top]
    print("NOTE", title, sum(a for a, _ in count.values()), "|", ", ".join(f"{n} {a} ({b})" for n, (a, b) in rows))


def ribbon(name, points, width, at=(0, 0, 0), color="white", rot=(90, 0, 0), closed=False, mat="LL_Paint"):
    """A flat printed line of even width through (x, z) points, facing -Y."""
    pts = ccw(points) if closed else list(points)
    a, b = offset_loop(pts, width / 2, closed), offset_loop(pts, -width / 2, closed)
    n = len(pts)
    vs = [(x, y, 0) for x, y in a + b]
    fs = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        fs.append((i, j, n + j, n + i))
    return clean(place(ll.mesh(name, vs, fs, color, mat), at, rot))


def lathe(name, profile, at=(0, 0, 0), color="white", mat="LL_Paint", sides=16, rot=(0, 0, 0), angle=42, colors=None):
    """Turn a profile [(radius, height), ...] around Z. colors gives one colour per band of the profile."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(k * math.tau / sides), r * math.sin(k * math.tau / sides), z)) for k in range(sides)])
    band = {}
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for k in range(sides):
            j = (k + 1) % sides
            quad = [a[k % len(a)], a[j % len(a)], b[j % len(b)], b[k % len(b)]]
            quad = list(dict.fromkeys(quad))
            if len(quad) > 2:
                band[bm.faces.new(quad)] = i
    bm.faces.ensure_lookup_table()
    order = [band[f] for f in bm.faces]
    o = ll.from_bm(name, bm, color, mat)
    if colors:
        at_ = o.data.color_attributes["Color"]
        for p in o.data.polygons:
            c = colors[order[p.index] % len(colors)]
            if c is not None:
                for li in p.loop_indices:
                    at_.data[li].color = (*ll.rgb(c), 1)
    # the profile runs upwards on the outside, so faces already point outwards
    crisp(o, angle)
    return place(o, at, rot)


def loft(name, rings, color="white", mat="LL_Paint", closed=True, caps=(True, True), angle=40):
    """Skin over a list of rings, each with the same number of points."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n if closed else n - 1):
            j = (k + 1) % n
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if closed and caps[0]:
        bm.faces.new(vs[0][::-1])
    if closed and caps[1]:
        bm.faces.new(vs[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if closed and all(caps):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = ll.from_bm(name, bm, color, mat)
    return crisp(o, angle)


def plate(name, outline, z0, z1, color="white", mat="LL_Paint", r=0.015, holes=(), top=None, at=(0, 0, 0), rot=(0, 0, 0), seg=1):
    """A flat shape cut from sheet, thickness z0..z1, with softened top and bottom edges."""
    loops = [ccw(outline)] + [ccw(h)[::-1] for h in holes]
    r = min(r, (z1 - z0) * 0.45)
    levels = [(z0, r), (z0 + r, 0), (z1 - r, 0), (z1, r)] if r > 0 else [(z0, 0), (z1, 0)]
    if seg > 1 and r > 0:
        quarter = [i * math.pi / 2 / seg for i in range(seg + 1)]
        levels = [(z0 + r - r * math.cos(a), r - r * math.sin(a)) for a in quarter] + [(z1 - r + r * math.sin(a), r - r * math.cos(a)) for a in quarter]
    verts, faces = [], []
    ends = {0: [], len(levels) - 1: []}
    for loop in loops:
        base = len(verts)
        n = len(loop)
        for i, (z, inset) in enumerate(levels):
            ring = offset_loop(loop, -inset) if inset else loop
            verts += [(x, y, z) for x, y in ring]
            if i in ends:
                ends[i].append((ring, base + i * n))
        for i in range(len(levels) - 1):
            for k in range(n):
                j = (k + 1) % n
                faces.append((base + i * n + k, base + i * n + j, base + (i + 1) * n + j, base + (i + 1) * n + k))
    for i, rings in ends.items():
        for tri in fill([ring for ring, _ in rings]):
            idx = []
            for li, vi in tri:
                idx.append(rings[li][1] + vi)
            faces.append(tuple(idx if i else idx[::-1]))
    o = ll.mesh(name, verts, faces, color, mat)
    if top is not None:
        ll.paint(o, top, where=lambda c, nrm: nrm.z > 0.9)
    crisp(o)
    return place(o, at, rot)


def stack(name, outline, rings, color="white", mat="LL_Paint", at=(0, 0, 0), rot=(0, 0, 0), angle=42, colors=None):
    """A soft shape from one outline at several levels: rings = [(inset, height), ...] going up the outside and in over the top.

    Good for cushions, moulded seats, trays, keys and lids. The first and last rings are closed.
    """
    outline = ccw(outline)
    verts, faces, band = [], [], []
    n = len(outline)
    x0, x1 = min(p[0] for p in outline), max(p[0] for p in outline)
    y0, y1 = min(p[1] for p in outline), max(p[1] for p in outline)
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    for inset, z in rings:
        kx, ky = max(0.02, 1 - inset / hx), max(0.02, 1 - inset / hy)
        verts += [(cx + (x - cx) * kx, cy + (y - cy) * ky, z) for x, y in outline]
    for i in range(len(rings) - 1):
        for k in range(n):
            j = (k + 1) % n
            faces.append((i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k))
            band.append(i)
    for end, flip in ((0, True), (len(rings) - 1, False)):
        for tri in fill([[v[:2] for v in verts[end * n:end * n + n]]]):
            ids = [end * n + v for _, v in tri]
            faces.append(tuple(ids[::-1] if flip else ids))
            band.append(0 if flip else len(rings) - 2)
    o = ll.mesh(name, verts, faces, color, mat)
    if colors:
        at_ = o.data.color_attributes["Color"]
        for p in o.data.polygons:
            c = colors[band[p.index] % len(colors)]
            if c is not None:
                for li in p.loop_indices:
                    at_.data[li].color = (*ll.rgb(c), 1)
    crisp(o, angle)
    return place(o, at, rot)


def profile_x(name, outline, x0, x1, color="white", mat="LL_Paint", r=0.01, cuts=(), angle=40, seg=1):
    """A side view, drawn as (y, z) points, pushed out along x from x0 to x1. cuts adds loops at given x positions."""
    o = plate(name, outline, x0, x1, color, mat, r=r, seg=seg)
    # plate builds in (x, y) and rises in z: turn that into (y, z) and x
    o.data.transform(Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    o.data.update()
    if cuts:
        slice_at(o, "x", cuts)
    return crisp(o, angle)


def slice_at(o, axis, positions):
    """Add edge loops where flat planes cross an object, so ambient occlusion and colour have points to sit on."""
    k = "xyz".index(axis)
    no = [0, 0, 0]
    no[k] = 1
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for p in positions:
        co = [0, 0, 0]
        co[k] = p
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=co, plane_no=no)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o


def pipe(name, points, r, color="steel", mat="LL_Metal", sides=8, bend=0.0, seg=3, caps=True, closed=False):
    """A tube through corner points, with bends of radius `bend` rounded like real bent pipe."""
    pts = [Vector(p) for p in points]
    if bend and len(pts) > 2:
        out = []
        n = len(pts)
        for i, b in enumerate(pts):
            if not closed and i in (0, n - 1):
                out.append(b)
                continue
            a, c = pts[i - 1], pts[(i + 1) % n]
            u, v = (a - b), (c - b)
            lu, lv = u.length, v.length
            u.normalize(), v.normalize()
            ang = u.angle(v)
            if ang > math.pi - 0.03:
                out.append(b)
                continue
            d = min(bend / math.tan(ang / 2), lu * 0.49, lv * 0.49)
            q = d * math.tan(ang / 2)
            centre = b + (u + v).normalized() * (q / math.sin(ang / 2))
            s, e = b + u * d - centre, b + v * d - centre
            e1 = s.normalized()
            e2 = (e - e1 * e.dot(e1)).normalized()
            for k in range(seg + 1):
                t = (math.pi - ang) * k / seg
                out.append(centre + (e1 * math.cos(t) + e2 * math.sin(t)) * q)
        pts = out
    return ll.tube(name, pts, r, color, mat, sides=sides, closed=closed, caps=caps)


def fill(loops):
    """Triangles filling an outline (first loop) minus holes. Returns ((loop, vertex), ...) triples, facing up."""
    pts, own, edges = [], [], []
    for li, loop in enumerate(loops):
        k = len(pts)
        pts += [Vector((p[0], p[1])) for p in loop]
        own += [(li, i) for i in range(len(loop))]
        edges += [(k + i, k + (i + 1) % len(loop)) for i in range(len(loop))]
    vs, _, fs, origin, _, _ = delaunay_2d_cdt(pts, edges, [], 0, 1e-7)
    out = []
    for f in fs:
        c = sum((vs[i] for i in f), Vector((0, 0))) / 3
        if not inside(c, loops[0]) or any(inside(c, h) for h in loops[1:]):
            continue
        if any(not origin[i] for i in f):
            continue
        a, b, d = (vs[i] for i in f)
        t = f if (b - a).cross(d - a) > 0 else f[::-1]
        out.append(tuple(own[origin[i][0]] for i in t))
    return out


# ---------------------------------------------------------------- flat outlines

def ccw(loop):
    area = sum(loop[i - 1][0] * loop[i][1] - loop[i][0] * loop[i - 1][1] for i in range(len(loop)))
    return list(loop) if area > 0 else list(loop)[::-1]


def inside(p, loop):
    x, y, hit = p[0], p[1], False
    for i in range(len(loop)):
        (x1, y1), (x2, y2) = loop[i - 1][:2], loop[i][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def rrect(x0, y0, x1, y1, r=0.05, seg=3):
    """A rectangle with round corners. r may be one radius or four (from bottom left, anticlockwise)."""
    rs = r if hasattr(r, "__len__") else (r,) * 4
    m = min(x1 - x0, y1 - y0) / 2 * 0.999
    out = []
    for (cx, cy, sx, sy, a0), q in zip(((x0, y0, 1, 1, 180), (x1, y0, -1, 1, 270), (x1, y1, -1, -1, 0), (x0, y1, 1, -1, 90)), rs):
        q = min(q, m)
        if q <= 1e-5:
            out.append((cx, cy))
            continue
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            out.append((cx + sx * q + q * math.cos(a), cy + sy * q + q * math.sin(a)))
    return out


def circle(r, n=16, at=(0, 0), ry=None, start=0.0):
    return [(at[0] + r * math.cos(start + k * math.tau / n), at[1] + (ry or r) * math.sin(start + k * math.tau / n)) for k in range(n)]


def round_poly(points, r=0.05, seg=3):
    """Round the corners of any outline. A point may carry its own radius as a third value."""
    out, n = [], len(points)
    for i, p in enumerate(points):
        q = p[2] if len(p) > 2 else r
        a, b, c = Vector(points[i - 1][:2]), Vector(p[:2]), Vector(points[(i + 1) % n][:2])
        u, v = (a - b), (c - b)
        lu, lv = u.length, v.length
        u, v = u / lu, v / lv
        ang = math.acos(max(-1, min(1, u.dot(v))))
        if q <= 1e-5 or ang > math.pi - 0.02:
            out.append((b.x, b.y))
            continue
        d = min(q / math.tan(ang / 2), lu * 0.49, lv * 0.49)
        q = d * math.tan(ang / 2)
        centre = b + (u + v).normalized() * (q / math.sin(ang / 2))
        s, e = b + u * d - centre, b + v * d - centre
        a0 = math.atan2(s.y, s.x)
        da = (math.atan2(e.y, e.x) - a0 + math.pi) % math.tau - math.pi
        for k in range(seg + 1):
            t = a0 + da * k / seg
            out.append((centre.x + q * math.cos(t), centre.y + q * math.sin(t)))
    return out


def offset_loop(loop, d, closed=True):
    """Grow (d > 0) or shrink an anticlockwise outline."""
    n, out = len(loop), []
    for i in range(n):
        p = Vector(loop[i][:2])
        a = Vector(loop[i - 1][:2]) if (i or closed) else None
        b = Vector(loop[(i + 1) % n][:2]) if (i < n - 1 or closed) else None
        e1 = (p - a).normalized() if a is not None and (p - a).length > 1e-9 else None
        e2 = (b - p).normalized() if b is not None and (b - p).length > 1e-9 else None
        e1, e2 = e1 or e2, e2 or e1
        n1, n2 = Vector((e1.y, -e1.x)), Vector((e2.y, -e2.x))
        m = n1 + n2
        m = m.normalized() if m.length > 1e-6 else n1
        k = d / max(0.35, m.dot(n1))
        out.append((p.x + m.x * k, p.y + m.y * k))
    return out


def spline(points, step=8, closed=False):
    """A smooth curve through points of any dimension (centripetal-ish Catmull-Rom)."""
    pts = [np.array(p, float) for p in points]
    n = len(pts)
    out = []
    for i in range(n if closed else n - 1):
        p1, p2 = pts[i], pts[(i + 1) % n]
        p0 = pts[i - 1] if (i or closed) else 2 * p1 - p2
        p3 = pts[(i + 2) % n] if (i + 2 < n or closed) else 2 * p2 - p1
        for k in range(step):
            t = k / step
            out.append(tuple(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


# ---------------------------------------------------------------- parts that move, and screens

def pivot(o, point, name=None):
    """Move an object's origin to a hinge, axle or slide without moving the object."""
    p = Vector(point)
    o.data.transform(Matrix.Translation(-p))
    o.location = p
    if name:
        o.name = o.data.name = name
    return o


def screen(name, w, h, at=(0, 0, 0), rot=(0, 0, 0), color="navy", mat="LL_Screen"):
    """A flat screen centred on `at`, facing -Y, with UVs 0 to 1 for the game to draw on."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(ll.material(mat))
    ll.paint(o, color)
    place(o, (0, 0, 0), rot)
    o.location = at
    return o


# ---------------------------------------------------------------- leaves

def lumps(p, size, seed=0.0):
    """Rounded bumps with creases between them. Returns (height 0..1, a random number that is the same across a bump)."""
    d, where = noise.voronoi(Vector(p) / size + Vector((seed, seed * 1.7, seed * 0.6)))
    k = noise.noise(where[0] * 3.7 + Vector((9.1, 2.2, 4.4)))
    return max(0.0, 1 - d[0] * d[0] * 1.55), k


def leaf_mass(name, blobs, tris, voxel=0.3, lump=(0.45, 1.7), fine=(0.0, 0.7), seed=1.0, flat_under=0.0):
    """One continuous, lumpy canopy grown over a set of ellipsoids [(centre, (rx, ry, rz), turn), ...].

    The overlapping blobs are fused, so no triangles are wasted inside the crown, then pushed into bumps and
    thinned to the budget.
    """
    bm = bmesh.new()
    for b in blobs:
        c, r, turn = (*b, 0.0)[:3]
        r = r if hasattr(r, "__len__") else (r, r, r)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        turn = turn.to_4x4() if hasattr(turn, "to_4x4") else Matrix.Rotation(turn, 4, "Z")
        m = Matrix.Translation(Vector(c)) @ turn @ Matrix.Diagonal((*r, 1))
        bmesh.ops.transform(bm, matrix=m, verts=ret["verts"])
        if flat_under:
            for v in ret["verts"]:
                dz = v.co.z - c[2]
                if dz < 0:
                    v.co.z = c[2] + dz * (1 - flat_under)
    o = ll.from_bm(name, bm, "leaf", "LL_Leaf")
    m = o.modifiers.new("fuse", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    me = o.data
    me.update()
    normals = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, normals):
        push = (lumps(v.co, lump[1], seed)[0] - 0.55) * lump[0]
        if fine[0]:
            push += (lumps(v.co, fine[1], seed + 3)[0] - 0.55) * fine[0]
        v.co += n * push
    thin(o, tris)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    at = o.data.color_attributes.get("Color")
    if at:
        o.data.color_attributes.remove(at)
    ll.paint(o, "leaf")
    return o


def thin(o, tris):
    """Reduce an object to about this many triangles."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    now = len(o.data.polygons)
    if now > tris:
        m = o.modifiers.new("thin", "DECIMATE")
        m.ratio = tris / now
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def tree_of(objs):
    """A ray-casting tree over several objects, in world space."""
    vs, fs = [], []
    for o in objs:
        k = len(vs)
        vs += [o.matrix_world @ v.co for v in o.data.vertices]
        fs += [tuple(k + i for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def sky_dirs(n=40):
    out = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a = i * 2.399963
        r = math.sqrt(1 - z * z)
        out.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    return out


def daylight(o, blockers=None, reach=6.0, rays=44, under=0.30):
    """How much daylight each vertex gets, 0 to 1: open sky from above counts most, bounced light from below a little."""
    bvh = tree_of(blockers or [o])
    dirs = [(d, (under + (1 - under) * max(0.0, d.z))) for d in sky_dirs(rays)]
    best = sum(w * max(0.0, d.z) for d, w in dirs)
    o.data.update()
    out = np.empty(len(o.data.vertices))
    for v in o.data.vertices:
        n, got = v.normal, 0.0
        p = v.co + n * 0.04
        for d, w in dirs:
            k = d.dot(n)
            if k > 0.02:
                hit = bvh.ray_cast(p, d, reach)[3]
                got += w * k * (1.0 if hit is None else (hit / reach) ** 2 * 0.6)
        out[v.index] = got / best
    return np.clip(out, 0, 1)


def ramp(stops, t):
    """Colours along a list of (position, colour) stops."""
    t = np.asarray(t, float)
    xs = [s[0] for s in stops]
    cs = np.array([ll.rgb(s[1]) for s in stops])
    return np.stack([np.interp(t, xs, cs[:, i]) for i in range(3)], axis=-1)


def set_vertex_colors(o, rgb, alpha):
    """Write one colour and alpha per vertex."""
    vi = np.empty(len(o.data.loops), np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    set_rgba(o, np.concatenate([np.asarray(rgb)[vi], np.asarray(alpha, float)[vi][:, None]], axis=1))
    return o


def leaf_colors(o, stops, light, seed=1.0, lump=1.7, patch=(0.10, 5.0), hue=0.10, crease=0.35):
    """Paint a leaf mass from its daylight, with each lump a slightly different green."""
    out = np.empty((len(o.data.vertices), 3))
    base = ramp(stops, light)
    for v in o.data.vertices:
        h, k = lumps(v.co, lump, seed)
        broad = noise.noise(v.co / patch[1] + Vector((seed, 4, 2)))
        s = (1 - crease * (1 - h) ** 1.5) * (1 + broad * patch[0] * 2 + k * hue)
        c = base[v.index] * s
        c[0] *= 1 + k * hue * 1.6 + broad * patch[0]
        out[v.index] = c
    return np.clip(out, 0, 1)


def shingle(mass, color, alpha, lift=(0.10, 0.38), grow=1.16, seed=1, vary_by=0.13, soft=0.72):
    """Break a smooth leaf mass into overlapping leaf facets: same triangle count, but the surface now reads as foliage.

    Every triangle becomes its own leaf, slightly enlarged and with one corner lifted, shaded mostly like the mass it
    came from so the whole crown still looks soft.
    """
    rng = random.Random(seed)
    me = mass.data
    me.calc_loop_triangles()
    vs, fs, cols, wind, nrm = [], [], [], [], []
    for t in me.loop_triangles:
        ids = list(t.vertices)
        p = [me.vertices[i].co.copy() for i in ids]
        n = [me.vertices[i].normal.copy() for i in ids]
        mid = (p[0] + p[1] + p[2]) / 3
        size = math.sqrt(max(t.area, 1e-6))
        up = rng.randrange(3)
        j = 1 + rng.uniform(-vary_by, vary_by)
        warm = 1 + rng.uniform(-0.5, 0.8) * vary_by
        k = len(vs)
        q = [mid + (a - mid) * grow for a in p]
        q[up] += n[up] * rng.uniform(*lift) * min(1.6, size) + (q[up] - mid) * 0.12
        face = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
        for i in range(3):
            tone = 1.13 if i == up else 0.90
            c = np.array(color[ids[i]]) * tone * j
            c[0] *= warm
            vs.append(q[i])
            cols.append(c)
            wind.append(alpha[ids[i]])
            nrm.append((n[i] * soft + face * (1 - soft)).normalized())
        fs.append((k, k + 1, k + 2))
    name = mass.name
    bpy.data.objects.remove(mass, do_unlink=True)
    o = ll.mesh(name, vs, fs, "leaf", "LL_Leaf")
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    set_vertex_colors(o, np.clip(np.array(cols), 0, 1), wind)
    o.data.normals_split_custom_set_from_vertices([tuple(n) for n in nrm])
    return o


def sprays(name, mass, light, stops, count, length=(0.5, 0.9), width=0.42, sway=None, seed=1, lift=0.55, droop=0.10, bright=1.12, pick=None, leaves=1, hang=0.0, sink=0.08, spread=0.75, vary_by=0.12):
    """Small leaf shapes growing out of a leaf mass, so its outline breaks into foliage instead of smooth bumps.

    Each leaf is a folded diamond of two triangles whose shading follows the mass beneath it. Clusters are spaced out
    evenly (spread is the share of the ideal even spacing that is enforced).
    """
    rng = random.Random(seed)
    me = mass.data
    me.calc_loop_triangles()
    tris = [t for t in me.loop_triangles]
    if pick:
        tris = [t for t in tris if pick(sum((me.vertices[i].co for i in t.vertices), Vector()) / 3, t.normal)]
    cum, total = [], 0.0
    for t in tris:
        total += t.area
        cum.append(total)
    import bisect
    gap = spread * math.sqrt(total / max(count, 1))
    taken = {}

    def crowded(p):
        c = tuple(int(math.floor(x / gap)) for x in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q in taken.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if (q - p).length < gap:
                            return True
        taken.setdefault(c, []).append(p)
        return False

    vs, fs, cols, wind, nrm = [], [], [], [], []
    done = tries = 0
    while done < count and tries < count * 40:
        tries += 1
        t = tris[min(len(tris) - 1, bisect.bisect(cum, rng.random() * total))]
        a, b = sorted((rng.random(), rng.random()))
        w = (a, b - a, 1 - b)
        ids = t.vertices
        p = sum((me.vertices[i].co * k for i, k in zip(ids, w)), Vector())
        if gap > 0 and crowded(p):
            if tries % (count * 6) == 0:
                gap *= 0.85
                taken = {}
            continue
        done += 1
        n = sum((me.vertices[i].normal * k for i, k in zip(ids, w)), Vector()).normalized()
        lit = sum(light[i] * k for i, k in zip(ids, w))
        turn = rng.random() * math.tau
        for leaf in range(leaves):
            side = n.orthogonal().normalized()
            ang = turn + leaf * (math.tau / leaves if leaves > 2 else 0.8) + rng.uniform(-0.3, 0.3)
            out = side * math.cos(ang) + n.cross(side) * math.sin(ang)
            d = (out * (1 - lift) + n * lift + UP * (-droop) + Vector((0, 0, -hang))).normalized()
            across = d.cross(n)
            across = across.normalized() if across.length > 1e-4 else side
            L = rng.uniform(*length)
            W = L * width * rng.uniform(0.8, 1.2)
            base = p - n * sink
            k = len(vs)
            mid = base + d * L * 0.45 + n * L * 0.10
            tip = base + d * L - UP * L * droop
            vs += [base, mid - across * W, tip, mid + across * W]
            face = (mid + across * W - base).cross(mid - across * W - base)
            fs += [(k, k + 1, k + 2), (k, k + 2, k + 3)] if face.dot(n) < 0 else [(k, k + 2, k + 1), (k, k + 3, k + 2)]
            c = ramp(stops, min(1.0, lit * bright))
            j = 1 + rng.uniform(-vary_by, vary_by)
            c = c * np.array([j * (1 + rng.uniform(-0.5, 0.9) * vary_by), j, j * 0.95])
            cols += [c * 0.72, c * 0.97, c * 1.18, c * 0.97]
            nrm += [n] * 4
    o = ll.mesh(name, vs, fs, "leaf", "LL_Leaf")
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    alpha = [sway(v) if sway else 0.6 for v in vs]
    set_vertex_colors(o, np.clip(np.array(cols), 0, 1), alpha)
    o.data.normals_split_custom_set_from_vertices([tuple(n) for n in nrm])
    return o


def blade(vs, fs, cols, sway, base, heading, length, width, rise, bend, colors, segs=4, fold=0.0, wide_at=0.45, tip=0.06, stiff=1.4):
    """Append one strap leaf (grass, fern, palm leaflet, heliconia) to shared lists. rise is its first angle above flat."""
    h = Vector((math.cos(heading), math.sin(heading), 0))
    side = Vector((-h.y, h.x, 0))
    p, a = Vector(base), rise
    k0 = len(vs)
    for i in range(segs + 1):
        t = i / segs
        prof = (min(1, t / wide_at) ** 0.7 if t < wide_at else 1 - ((t - wide_at) / (1 - wide_at)) ** 1.8)
        w = width * max(tip, 0.25 + 0.75 * prof if t < wide_at else prof)
        c = np.array(ll.rgb(colors[0])) * (1 - t) + np.array(ll.rgb(colors[1])) * t
        if i == segs:
            vs.append(p.copy())
            cols.append(c)
            sway.append(min(1, t ** stiff))
        else:
            up = Vector((0, 0, fold * w))
            vs += [p - side * w / 2 + up, p + side * w / 2 + up]
            cols += [c * 0.96, c]
            sway += [min(1, t ** stiff)] * 2
        step = length / segs
        p = p + (h * math.cos(a) + UP * math.sin(a)) * step
        a -= bend / segs * (0.6 + 0.8 * t)
    for i in range(segs):
        a0 = k0 + 2 * i
        if i == segs - 1:
            fs.append((a0, a0 + 1, a0 + 2))
        else:
            fs.append((a0, a0 + 1, a0 + 3, a0 + 2))


def leaf_object(name, vs, fs, cols, sway, soften=None):
    """Turn blade() lists into an LL_Leaf object. soften blends the shading towards 'up' so thin leaves don't flicker."""
    o = ll.mesh(name, vs, fs, "leaf", "LL_Leaf")
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    set_vertex_colors(o, np.clip(np.array([ll.rgb(c) if isinstance(c, str) else c for c in cols]), 0, 1), sway)
    if soften:
        o.data.update()
        o.data.normals_split_custom_set_from_vertices([tuple((v.normal * (1 if v.normal.z >= 0 else -1) * (1 - soften) + UP * soften).normalized()) for v in o.data.vertices])
    return o


# ---------------------------------------------------------------- wood

def wood(name, limbs, tris, voxel=0.12, sides=10, smooth=6, knots=0.05, seed=0):
    """Fuse tapering limbs [(points, radii), ...] into one trunk with natural, flowing forks."""
    parts = [ll.tube("limb", pts, rad, "bark", sides=sides) for pts, rad in limbs]
    o = ll.join(name, parts)
    m = o.modifiers.new("fuse", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for _ in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    if knots:
        ns = [v.normal.copy() for v in o.data.vertices]
        for v, n in zip(o.data.vertices, ns):
            q = Vector((v.co.x * 1.5, v.co.y * 1.5, v.co.z * 0.5)) + Vector((seed, seed, 0))
            v.co += n * noise.noise(q) * knots * 2
    thin(o, tris)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    at = o.data.color_attributes.get("Color")
    if at:
        o.data.color_attributes.remove(at)
    ll.paint(o, "bark")
    return o


def bark(o, light="bark", dark="bark_dark", moss=None, moss_top=0.5, streak=0.35, seed=0, moss_z=4.0):
    """Bark: streaks that run up the trunk, darker undersides, moss on shoulders and near the foot."""
    lc, dc = np.array(ll.rgb(light)), np.array(ll.rgb(dark))
    mc = np.array(ll.rgb(moss)) if moss else None

    def f(p, n, c):
        v = np.array([noise.noise(Vector((q[0] * 2.6 + seed, q[1] * 2.6, q[2] * 0.45))) for q in p])
        w = np.array([noise.noise(Vector((q[0] * 0.9, q[1] * 0.9 + seed, q[2] * 0.6 + 7))) for q in p])
        t = np.clip(0.5 + v * streak * 2 + n[:, 2] * 0.22, 0, 1)[:, None]
        out = dc * (1 - t) + lc * t
        if mc is not None:
            m = smooth01((n[:, 2] - 0.15) * 1.2 + w * 0.6) * moss_top + smooth01(1 - p[:, 2] / moss_z) * smooth01(0.45 + w * 1.4) * 0.50
            m = np.clip(m, 0, 0.70)[:, None]
            out = out * (1 - m) + mc * m
        return out
    return tint(o, f)
