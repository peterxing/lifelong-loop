"""Built-in pieces shared by the room sets: soft furnishings, views from windows, bottles, tools and plants."""
import math
import random

import kit_art as A
import kit_util as K
import ll
from mathutils import Matrix, Vector

GLASS = ll.mix("sky", "white", 0.45)


def quads(name, items, mat="LL_Paint"):
    """One light mesh from [(four corners, colour), ...]."""
    vs, fs = [], []
    for q, _ in items:
        k = len(vs)
        vs += [tuple(p) for p in q]
        fs.append((k, k + 1, k + 2, k + 3))
    o = ll.mesh(name, vs, fs, "white", mat)
    at = o.data.color_attributes["Color"]
    for p, (_, c) in zip(o.data.polygons, items):
        for li in p.loop_indices:
            at.data[li].color = (*ll.rgb(c), 1)
    return o


def rect(x0, z0, x1, z1, y=0.0):
    """Corners of an upright rectangle facing -Y."""
    return (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)


def curtain(x0, x1, z0, z1, color, folds=6, depth=0.05, y=-0.075, gather=0.0):
    """A hanging curtain in soft folds; gather pulls it in at the waist (positive to the left, negative to the right)."""
    n = folds * 2
    rows = [z1, z0 + (z1 - z0) * 0.42, z0]
    vs, fs = [], []
    for r, z in enumerate(rows):
        for i in range(n + 1):
            t = i / n
            x = x0 + (x1 - x0) * t
            if gather and r == 1:
                x = (x0 if gather > 0 else x1) + (x - (x0 if gather > 0 else x1)) * (1 - abs(gather))
            vs.append((x, y + depth * (0.35 if r == 0 else 0.5) * (1 if i % 2 else -1), z))
    for r in range(2):
        for i in range(n):
            a = r * (n + 1) + i
            fs.append((a, a + n + 1, a + n + 2, a + 1))
    return ll.mesh("curtain", vs, fs, color, "LL_Cloth", smooth=True)


def rod(x0, x1, z, y=-0.075, color="bark"):
    return [ll.tube("rod", [(x0, y, z), (x1, y, z)], 0.014, color, "LL_Gloss", sides=6)] + [ll.sphere("finial", 0.026, (x, y, z), color, "LL_Gloss", detail=1) for x in (x0, x1)]


def skyline(w, h, night=False, seed=1):
    """What you see from the window: slab blocks and towers over trees, by day or by night. Centred, facing -Y."""
    rng = random.Random(seed)
    items = []
    sky = ("1D2C52", "28396A", "3B4C80") if night else (ll.mix("sky", "white", 0.10), ll.mix("sky", "white", 0.38), ll.mix("sky", "cream", 0.75))
    for i, c in enumerate(sky):
        z1, z0 = h / 2 - i * h / 3, h / 2 - (i + 1) * h / 3
        items.append((rect(-w / 2, z0, w / 2, z1), c))
    lit = []
    far, near = (("2C3B68", "33437A", "273562"), ("1A2444", "202C52", "17203E")) if night else ((ll.mix("sky", "steel", 0.35), ll.mix("sky", "white", 0.25), ll.mix("sky", "steel", 0.20)), ("cream", ll.mix("coral", "cream", 0.6), ll.mix("mint", "white", 0.3), ll.mix("sun", "cream", 0.6)))
    x = -w / 2
    while x < w / 2 - 0.05:
        b = min(rng.uniform(0.10, 0.26), w / 2 - x)
        items.append((rect(x, -h / 2, x + b, -h / 2 + h * rng.uniform(0.38, 0.78), -0.006), rng.choice(far)))
        x += b
    x = -w / 2 + 0.03
    while x < w / 2 - 0.2:
        b = min(rng.uniform(0.34, 0.60), w / 2 - x)
        t = h * rng.uniform(0.30, 0.58)
        c = rng.choice(near)
        items.append((rect(x, -h / 2, x + b, -h / 2 + t, -0.012), c))
        cols, rows = max(3, int(b / 0.085)), int(t / 0.085)
        for i in range(cols):
            for j in range(1, rows):
                cx, cz = x + b * (i + 0.5) / cols, -h / 2 + t * (j + 0.4) / rows
                q = rect(cx - 0.018, cz - 0.015, cx + 0.018, cz + 0.015, -0.015)
                if night:
                    if rng.random() < 0.42:
                        lit.append((q, rng.choice(("sun", ll.mix("sun", "white", 0.4), "orange"))))
                elif rng.random() < 0.85:
                    items.append((q, K.dim(ll.mix(c, "glass", 0.55), 0.95)))
        x += b + rng.uniform(0.03, 0.16)
    p = [quads("vista", items)]
    if lit:
        p.append(quads("lit", lit, "LL_Emit"))
    tone = "14301F" if night else "leaf_dark"
    top = [(w / 2 * (1 - 2 * k / 18), -h / 2 + h * (0.10 + 0.07 * abs(math.sin(k * 1.9 + seed)))) for k in range(19)]
    p.append(K.decal("trees", [(-w / 2, -h / 2), (w / 2, -h / 2)] + top, (0, -0.020, 0), tone))
    if night:
        p.append(K.decal("moon", K.circle(h * 0.085, 14, (w * 0.22, h * 0.31)), (0, -0.004, 0), ll.mix("sun", "white", 0.6), mat="LL_Emit"))
    return K.clean(ll.join("vista", p)) if not p[-1].data.attributes.get("clean") else ll.join("vista", p)


def vista(room, wall, u, z, w, h, thick, night=False, seed=1, depth=0.20, shell=None):
    """A shallow box behind a window holding a painted view, open to the sun by day and closed by night."""
    shell = shell or room.outside
    W2, H2 = w + 0.24, h + 0.22
    y = thick + depth
    p = [K.place(skyline(W2, H2, night, seed), (0, y - 0.012, 0))]
    x0, x1, z0, z1 = -W2 / 2, W2 / 2, -H2 / 2, H2 / 2
    p.append(K.slab("vista_back", (W2 + 0.04, 0.02, H2 + 0.02), (0, y + 0.002, z0 - 0.02), shell, r=0.004))
    for s in (-1, 1):
        p.append(K.slab("vista_side", (0.02, depth, H2 + 0.02), (s * (W2 / 2 + 0.01), thick + depth / 2, z0 - 0.02), shell, r=0))
    p.append(K.slab("vista_sill", (W2 + 0.04, depth, 0.02), (0, thick + depth / 2, z0 - 0.02), shell, r=0))
    if night:
        p.append(K.slab("vista_lid", (W2 + 0.04, depth + 0.02, 0.02), (0, thick + depth / 2, z1), shell, r=0))
    room.add(p, wall=wall, u=u, z=z + h / 2)


def armchair(color, legs="timber", at=(0, 0, 0), turn=0.0, cushion=None):
    """A small, kind armchair facing -Y."""
    p = [K.slab("base", (0.66, 0.60, 0.20), (0, 0, 0.17), color, "LL_Cloth", r=0.045), K.slab("cushion", (0.50, 0.54, 0.13), (0, -0.035, 0.345), ll.mix(color, "white", 0.14), "LL_Cloth", r=0.045),
         K.slab("back", (0.66, 0.17, 0.56), (0, 0.235, 0.30), color, "LL_Cloth", r=0.065, rot=(-7, 0, 0), taper=(0.88, 0.8))]
    p += [K.slab("arm", (0.115, 0.56, 0.40), (s * 0.305, -0.02, 0.18), color, "LL_Cloth", r=0.048, taper=(1, 0.94)) for s in (-1, 1)]
    p += [ll.tube("leg", [(x, y, 0.19), (x * 1.10, y * 1.10, 0)], [0.024, 0.014], legs, sides=6) for x in (-0.26, 0.26) for y in (-0.23, 0.23)]
    if cushion:
        p.append(pillow((0.02, 0.10, 0.60), cushion, 0.34, (68, 0, 8)))
    return K.place(ll.join("armchair", p), at, (0, 0, turn))


def pillow(at, color, size=0.36, rot=(66, 0, 0), deep=None):
    s, d = size / 2, deep or size * 0.15
    o = K.stack("pillow", K.rrect(-s, -s, s, s, size * 0.12, 1), [(size * 0.14, -d), (0.0, 0.0), (size * 0.14, d)], color, "LL_Cloth", angle=75)
    return K.place(o, at, rot)


def bottle(at, r, h, color, cap="white", kind="reagent", sides=7, mat="LL_Gloss"):
    """Lab glass: reagent bottle, flask or beaker, tinted by what's inside."""
    if kind == "flask":
        prof, tones = [(r, 0), (r * 0.98, h * 0.08), (r * 0.60, h * 0.45), (r * 0.27, h * 0.72), (r * 0.25, h * 0.96), (r * 0.32, h), (0, h * 0.99)], [color, color, ll.mix(color, "white", 0.65), GLASS, GLASS, GLASS]
    elif kind == "beaker":
        prof, tones = [(r, 0), (r, h * 0.55), (r, h), (r * 0.92, h), (r * 0.90, h * 0.56), (0, h * 0.55)], [color, GLASS, GLASS, GLASS, color]
    else:
        prof, tones = [(r, 0), (r, h * 0.62), (r * 0.42, h * 0.78), (r * 0.52, h * 0.80), (r * 0.52, h), (0, h)], [color, color, cap, cap, cap]
    return K.lathe("bottle", prof, at, color, mat, sides=sides, colors=tones)


def mini_mug(at, color, turn=0.0, hang=False):
    o = ll.join("mug", [K.lathe("mug", [(0.038, 0), (0.040, 0.088), (0.034, 0.088), (0, 0.040)], color=color, mat="LL_Gloss", sides=8, colors=[color, color, "cream"]),
                        ll.tube("handle", [(0.038, 0, 0.070), (0.066, 0, 0.060), (0.066, 0, 0.030), (0.038, 0, 0.020)], 0.006, color, "LL_Gloss", sides=3, caps=False)])
    return K.place(o, at, (0, -96 if hang else 0, turn))


def kettle(at, color="steel", turn=0.0):
    p = [K.lathe("kettle", [(0.085, 0), (0.085, 0.02), (0.078, 0.03), (0.080, 0.05), (0.058, 0.20), (0.050, 0.215), (0.018, 0.222), (0.016, 0.240), (0, 0.242)], color=color, mat="LL_Metal", sides=12, colors=["charcoal", "charcoal", "charcoal", color, color, "charcoal", "charcoal", "charcoal"]),
         ll.tube("handle", [(0.055, 0, 0.205), (0.120, 0, 0.200), (0.130, 0, 0.13), (0.085, 0, 0.055)], 0.011, "charcoal", "LL_Gloss", sides=6), ll.tube("spout", [(-0.055, 0, 0.17), (-0.090, 0, 0.205)], [0.018, 0.010], color, "LL_Metal", sides=6)]
    return K.place(ll.join("kettle", p), at, (0, 0, turn))


def fridge(w=0.60, d=0.62, h=1.62, color="white"):
    p = [K.slab("fridge", (w, d - 0.05, h), (0, -(d - 0.05) / 2, 0), color, "LL_Gloss", r=0.018)]
    for z, dh in ((0.05, h * 0.62 - 0.05), (h * 0.62 + 0.008, h * 0.38 - 0.014)):
        p.append(K.slab("door", (w - 0.004, 0.05, dh), (0, -d + 0.022, z), color, "LL_Gloss", r=0.014))
        p.append(ll.tube("handle", [(-w / 2 + 0.06, -d - 0.028, z + dh * 0.45), (-w / 2 + 0.06, -d - 0.028, z + dh * 0.85)], 0.010, "steel", "LL_Metal", sides=6))
    rng = random.Random(4)
    for i in range(6):
        p.append(K.decal("magnet", K.rrect(-0.025, -0.02, 0.025, 0.02, 0.008, 1), (rng.uniform(-0.05, 0.22), -d - 0.005, h * rng.uniform(0.68, 0.94)), rng.choice(("coral", "teal", "loop_yellow", "leaf", "sea"))))
    p.append(K.place(A.child_art("house", 0.17, 0.12, 2, tape=False), (0.10, -d - 0.004, h * 0.48)))
    return ll.join("fridge", p)


# ---------------------------------------------------------------- tools for a pegboard: outlines in metres, hanging from (0, 0)

def tool(kind, L=0.24, color="coral", y=-0.014, shadow=None):
    """A hand tool on a wall: (parts, silhouette)."""
    s = L
    metal, wood = "steel", "timber"
    P = lambda pts, c, m, t=0.010, y0=y: K.plate("tool", [(x * s, z * s) for x, z in pts], -y0, -y0 + t, c, m, r=0, rot=(90, 0, 0))
    if kind == "wrench":
        pts = [(-0.05, -0.92), (0.0, -1.0), (0.05, -0.92), (0.045, -0.30), (0.12, -0.20), (0.12, -0.05), (0.055, 0.0), (0.055, -0.14), (-0.055, -0.14), (-0.055, 0.0), (-0.12, -0.05), (-0.12, -0.20), (-0.045, -0.30)]
        parts = [P(pts, metal, "LL_Metal")]
    elif kind == "hammer":
        pts = [(-0.20, -0.02), (-0.20, -0.16), (0.12, -0.16), (0.26, -0.10), (0.12, -0.02)]
        parts = [P(pts, "steel", "LL_Metal", 0.026), P([(-0.045, -1.0), (0.045, -1.0), (0.035, -0.14), (-0.035, -0.14)], wood, "LL_Paint", 0.018)]
        pts = [(-0.045, -1.0), (0.045, -1.0), (0.035, -0.16), (0.12, -0.16), (0.26, -0.10), (0.12, -0.02), (-0.20, -0.02), (-0.20, -0.16), (-0.035, -0.16)]
    elif kind == "driver":
        pts = [(-0.06, 0.0), (-0.075, -0.20), (-0.05, -0.42), (-0.016, -0.46), (-0.016, -0.98), (0.016, -0.98), (0.016, -0.46), (0.05, -0.42), (0.075, -0.20), (0.06, 0.0)]
        parts = [P([(-0.06, 0.0), (-0.075, -0.20), (-0.05, -0.42), (0.05, -0.42), (0.075, -0.20), (0.06, 0.0)], color, "LL_Gloss", 0.024), P([(-0.016, -0.42), (-0.016, -0.98), (0.016, -0.98), (0.016, -0.42)], metal, "LL_Metal", 0.008, y - 0.008)]
    elif kind == "pliers":
        pts = [(-0.06, 0.0), (0.06, 0.0), (0.09, -0.22), (0.06, -0.36), (0.16, -0.62), (0.15, -1.0), (0.09, -1.0), (0.08, -0.62), (0.0, -0.42), (-0.08, -0.62), (-0.09, -1.0), (-0.15, -1.0), (-0.16, -0.62), (-0.06, -0.36), (-0.09, -0.22)]
        parts = [P([(-0.06, 0.0), (0.06, 0.0), (0.09, -0.22), (0.06, -0.38), (-0.06, -0.38), (-0.09, -0.22)], metal, "LL_Metal", 0.016)] + [P([(q * 0.02, -0.36), (q * 0.06, -0.34), (q * 0.16, -0.62), (q * 0.15, -1.0), (q * 0.09, -1.0), (q * 0.08, -0.62)], color, "LL_Gloss", 0.018) for q in (-1, 1)]
    elif kind == "saw":
        pts = [(-0.02, -0.02), (0.18, -0.06), (0.16, -0.32), (0.07, -1.0), (-0.03, -1.0), (-0.10, -0.30), (-0.10, -0.06)]
        parts = [P([(0.14, -0.26), (0.07, -1.0), (-0.03, -1.0), (-0.08, -0.26)], metal, "LL_Metal", 0.004), P([(-0.02, -0.02), (0.18, -0.06), (0.17, -0.30), (-0.10, -0.30), (-0.12, -0.12)], wood, "LL_Paint", 0.020)]
    elif kind == "square":
        pts = [(0.0, 0.0), (0.12, 0.0), (0.12, -0.62), (0.62, -0.62), (0.62, -0.74), (0.0, -0.74)]
        parts = [P(pts, metal, "LL_Metal", 0.006)]
    elif kind == "clamp":
        pts = [(-0.10, 0.0), (0.34, 0.0), (0.34, -0.14), (0.04, -0.14), (0.04, -0.62), (0.34, -0.62), (0.34, -0.76), (-0.10, -0.76)]
        parts = [P(pts, color, "LL_Gloss", 0.018), ll.tube("screw", [(0.27 * s, y - 0.010, -0.30 * s), (0.27 * s, y - 0.010, -1.0 * s)], 0.014 * s * 2, metal, "LL_Metal", sides=5), ll.tube("bar", [(0.15 * s, y - 0.010, -0.95 * s), (0.39 * s, y - 0.010, -0.95 * s)], 0.008, metal, "LL_Metal", sides=4)]
    else:                                                                                   # a steel ruler
        pts = [(-0.045, 0.0), (0.045, 0.0), (0.045, -1.0), (-0.045, -1.0)]
        parts = [P(pts, metal, "LL_Metal", 0.003)]
    o = ll.join("tool", parts)
    if shadow:
        sil = K.decal("silhouette", K.offset_loop(K.ccw([(x * s, z * s) for x, z in pts]), 0.007), (0, y + 0.0105, 0), shadow)
        o = ll.join("tool", [o, sil])
    return o


# ---------------------------------------------------------------- planting

def tuft(at, count, length, width, tones, seed=1, rise=(40, 80), bend=(30, 80), spread=0.04, segs=2, wide_at=0.45, sway=0.5):
    """A cluster of strap leaves from one point: vegetables, herbs, grasses."""
    rng = random.Random(seed)
    vs, fs, cols, sw = [], [], [], []
    for i in range(count):
        a = i * 2.39996 + rng.uniform(-0.2, 0.2)
        k = rng.random()
        K.blade(vs, fs, cols, sw, Vector(at) + Vector((math.cos(a), math.sin(a), 0)) * spread * k, a, length * rng.uniform(0.7, 1.1), width * rng.uniform(0.8, 1.15), math.radians(rng.uniform(*rise)), math.radians(rng.uniform(*bend)), tones, segs=segs, wide_at=wide_at)
    return K.leaf_object("tuft", vs, fs, cols, [s * sway for s in sw], soften=0.4)


def climbers(points, count, size, tones, seed=1, jitter=0.06, face=Vector((0, -1, 0)), sway=0.35):
    """Leaves scattered along paths on a wall or trellis, facing outwards."""
    rng = random.Random(seed)
    vs, fs, cols, sw, nrm = [], [], [], [], []
    face = Vector(face).normalized()
    side = face.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(face).normalized()
    for _ in range(count):
        path = rng.choice(points)
        k = rng.random() * (len(path) - 1)
        i = min(len(path) - 2, int(k))
        p = Vector(path[i]).lerp(Vector(path[i + 1]), k - i) + side * rng.uniform(-jitter, jitter) + up * rng.uniform(-jitter, jitter) + face * rng.uniform(0.01, 0.06)
        a = rng.uniform(-2.6, -0.5) if rng.random() < 0.8 else rng.uniform(0.3, 2.8)
        d = (side * math.cos(a) + up * math.sin(a) + face * rng.uniform(0.15, 0.6)).normalized()
        across = d.cross(face).normalized()
        L = size * rng.uniform(0.7, 1.2)
        w = L * 0.36
        b = len(vs)
        mid = p + d * L * 0.42 + face * L * 0.10
        vs += [p, mid - across * w, p + d * L, mid + across * w]
        q = [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        n = (vs[b + 1] - p).cross(vs[b + 2] - p)
        fs += q if n.dot(face) > 0 else [t[::-1] for t in q]
        c = Vector(ll.rgb(ll.mix(tones[0], tones[1], rng.random()))) * rng.uniform(0.85, 1.12)
        cols += [c * 0.75, c, c * 1.15, c]
        sw += [0.0, sway * 0.6, sway, sway * 0.6]
        nrm += [(face * 0.6 + up * 0.5 + d * 0.2).normalized()] * 4
    o = ll.mesh("climber", vs, fs, "leaf", "LL_Leaf")
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    K.set_vertex_colors(o, [tuple(min(1, max(0, x)) for x in c) for c in cols], sw)
    o.data.normals_split_custom_set_from_vertices([tuple(n) for n in nrm])
    return o


def fruit(at, r, color, mat="LL_Gloss", scale=(1, 1, 1)):
    return ll.sphere("fruit", r, at, color, mat, scale=scale, detail=1)


def books_flat(at, tones, w=0.20, d=0.27, turn=0.0, seed=1):
    """A short pile of books lying flat: 10 triangles each."""
    rng = random.Random(seed)
    p, z = [], at[2]
    for c in tones:
        h = rng.uniform(0.018, 0.035)
        o = K.slab("pile", (w * rng.uniform(0.85, 1.0), d * rng.uniform(0.85, 1.0), h), (0, 0, 0), c, r=0)
        ll.paint(o, ll.mix("cream", "white", 0.4), where=lambda q, n: n.x > 0.9)
        p.append(K.place(o, (at[0], at[1], z), (0, 0, turn + rng.uniform(-8, 8))))
        z += h
    return ll.join("pile", p)
